import json

from core.logger import get_logger
from core.rate_limit import rate_limit_wait
from SDK.dhl_sdk import dh_client
from clients.dhl_db import dhl_db
from clients.dhl_base_id import get_receiver_id

from fastapi import HTTPException

logger = get_logger(__name__)


class ReceiverNotConfiguredError(Exception):
    """store_name → receiver_id 映射缺失（业务数据错误，非 HTTP 语义）。"""


async def _build_return_body(order_info: dict) -> tuple[str, dict]:
    """
    根据数据库订单数据构造 DHL 退货请求体。
    :param order_info: ship_orders 表一行（dict）
    :return: (receiver_id, dhl_return_body)
    """
    receiver_id = get_receiver_id(order_info["store_name"])

    if not receiver_id:
        error_message = (f"订单ID: {order_info['id']} 的国家 {order_info['receiver_country_code']} "
                         f"不存在, 请联系管理员修改 dhl_base_id")
        # logger.error(error_message)
        raise ReceiverNotConfiguredError(error_message)

    body = {
        "receiverId": receiver_id,
        "customerReference": order_info["platform_order_id"] + "_RETURN",
        "shipper": {
            "name1": order_info["receiver_name"],
            "addressStreet": order_info["receiver_address_line1"],
            "addressHouse": order_info["doorplate_no"],
            "postalCode": order_info["postal_code"],
            "city": order_info["receiver_city"],
            "email": order_info["receiver_email"],
        },
    }
    return receiver_id, body


@rate_limit_wait(4, 2, "dhl_create_return")
async def _create_return_once(body: dict) -> dict:
    """单次创建 DHL 退货单（每次调用扣一个限流令牌，批量循环里复用）。"""
    return await dh_client.create_return(body, loop=True)


async def create_dhl_return_batch():
    """
    创建DHL退货订单批量（定时任务入口，worker loop）。
    从 DB 查 order_status='S04' 的待退货订单，逐个调 DHL 创建退货单并回写。
    :return:
    """
    logger.info("DHL退货订单批量创建开始")
    order_infos = await dhl_db.get_return_order_info(status="S04", loop=True)

    results = {"code": 200, "total": len(order_infos), "success": 0, "failed": 0, "errors": []}

    if not order_infos:
        logger.info("DHL退货订单批量创建完成, 无待处理订单")
        return results

    for order_info in order_infos:
        oid = order_info["id"]
        try:
            # 幂等保护：return_labels 已存在则说明此前已成功创建过退货单，
            # 只补置状态、绝不重复调 DHL（避免中断后重跑产生重复退货单/重复扣费）
            if await dhl_db.has_return_label(oid, loop=True):
                await dhl_db.update_order_status(oid, {"order_status": "S05", "updated_by": "SYSTEM_SYNC"}, loop=True)
                results["success"] += 1
                logger.info(f"DHL退货订单已存在, 跳过重复创建, 订单ID: {oid}")
                continue

            # 构造退货请求体（receiver 无效时抛 ReceiverNotConfiguredError，走 except 分支置 S09）
            receiver_id, body = await _build_return_body(order_info)

            # 置 S04（退货处理中）
            await dhl_db.update_order_status(oid, {"order_status": "S04", "updated_by": "SYSTEM_SYNC"}, loop=True)

            # 调 DHL 创建退货单（worker loop 独立连接池，每次调用扣限流令牌）
            return_data = await _create_return_once(body)

            # 回写退货单数据
            await dhl_db.insert_return_info({
                "order_id": oid,
                "receiver_id": receiver_id,
                "tracking_no": return_data["shipmentNo"],
                "platform_order_id": order_info["platform_order_id"],
                "label_status": "R01",
                "validation_messages": json.dumps(return_data.get("validationMessages", [])),
                "label_base64": return_data["label"]["b64"],
                "qr_label_base64": return_data["qrLabel"]["b64"],
                "created_by": "SYSTEM_SYNC",
                "raw_json": json.dumps(return_data, ensure_ascii=False),
            }, loop=True)

            # 置 S05（退货单已获取）
            await dhl_db.update_order_status(oid, {"order_status": "S05", "updated_by": "SYSTEM_SYNC"}, loop=True)

            results["success"] += 1
            logger.info(f"DHL退货订单创建成功, 订单ID: {oid}")
        except Exception as e:
            # 失败置 S09 并记录错误
            detail = e.detail if isinstance(e, HTTPException) else str(e)
            await dhl_db.update_order_status(oid,
                                             {"order_status": "S09", "updated_by": "SYSTEM_SYNC",
                                              "error_message": detail}, loop=True)
            results["failed"] += 1
            results["errors"].append({"order_id": oid, "error": detail})
            logger.error(f"DHL退货订单创建失败, 订单ID: {oid}, 错误: {detail}")

    logger.info(f"DHL退货订单批量创建完成, 结果: 成功 {results['success']}, 失败 {results['failed']}")
    return results
