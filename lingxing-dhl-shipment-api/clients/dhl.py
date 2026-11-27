import json

from fastapi import HTTPException

from core.logger import get_logger
from core.rate_limit import rate_limit_wait
from clients.dhl_db import dhl_db
from clients.dhl_base_id import get_receiver_id, get_country_id
from SDK.dhl_sdk import dh_client

logger = get_logger(__name__)


async def _match_dhl_order(order_id: str, username: str, loop: bool = False):
    """
    匹配DHL订单
    :param order_id:
    :param username:
    :param loop: True 时 DB 操作走 worker loop 独立引擎
    :return:
    """
    sql_data = await dhl_db.get_order_info(order_id=order_id, loop=loop)

    if not sql_data:
        logger.error(f"订单ID: {order_id} 不存在")
        raise HTTPException(status_code=404, detail=f"订单ID: {order_id} 不存在")

    receiver_id = get_receiver_id(sql_data["store_name"])

    # shipper_country = get_country_id(sql_data["receiver_country_code"])

    platform_order_id = sql_data["platform_order_id"]

    if not receiver_id:
        error_message = f"订单ID: {order_id} 的国家 {sql_data['receiver_country_code']} 不存在,请联系管理员修改dhl_base_id"
        logger.error(error_message)
        await dhl_db.update_order_status(order_id,
                                         {"order_status": "S09", "updated_by": username,
                                          "error_message": error_message},
                                         loop=loop)
        raise HTTPException(status_code=422, detail=error_message)

    # receiver 有效，再置为 S04（避免中间异常导致状态停在 S04）
    await dhl_db.update_order_status(order_id, {"order_status": "S04", "updated_by": username}, loop=loop)

    order_info = {  # 来自 /locations 接口中的配置）
        "receiverId": receiver_id,
        # "shipperCountry": shipper_country,
        "customerReference": platform_order_id + "_RETURN",
        "shipper": {
            "name1": sql_data["receiver_name"],
            "addressStreet": sql_data["receiver_address_line1"],
            "addressHouse": sql_data["doorplate_no"],
            "postalCode": sql_data["postal_code"],
            "city": sql_data["receiver_city"],
            "email": sql_data["receiver_email"]
        }
    }

    return receiver_id, platform_order_id, order_info


async def _insert_return_info(order_id: str, receiver_id: str, platform_order_id: str, return_data: dict, username: str,
                              loop: bool = False):
    """
    插入DHL退货订单信息
    :param order_id: 订单ID
    :param receiver_id: 收件人ID
    :param return_data: 退货数据
    :param username: 用户名
    :param loop: True 时 DB 操作走 worker loop 独立引擎
    :return:
    """
    return_write = {
        "order_id": order_id,
        "receiver_id": receiver_id,
        "tracking_no": return_data["shipmentNo"],
        "platform_order_id": platform_order_id,
        "label_status": "R01",
        "validation_messages": json.dumps(return_data.get("validationMessages", [])),
        "label_base64": return_data["label"]["b64"],
        "qr_label_base64": return_data["qrLabel"]["b64"],
        "created_by": username,
        "raw_json": json.dumps(return_data, ensure_ascii=False)
    }

    logger.info(f"订单ID: {order_id} 的DHL退货订单创建成功, 追加退货单数据: {return_write}")

    try:
        insert_count = await dhl_db.insert_return_info(return_write, loop=loop)
        logger.info(f"订单ID: {order_id} 的DHL退货订单数据插入成功")
        await dhl_db.update_order_status(order_id, {"order_status": "S05",
                                                    "updated_by": username,
                                                    "error_message": None},
                                         loop=loop)

        return insert_count
    except Exception as e:
        logger.error(f"订单ID: {order_id} 的DHL退货订单数据插入失败")
        await dhl_db.update_order_status(order_id,
                                         {"order_status": "S09", "updated_by": username,
                                          "error_message": f"DHL退货订单数据插入失败: {e}"},
                                         loop=loop)
        raise HTTPException(status_code=422, detail=f"DHL退货订单数据插入失败: {e}")


@rate_limit_wait(4, 2, "dhl_create_return")
async def create_dhl_return(order_id: str, username: str):
    """
    创建DHL退货订单（实时请求，主 loop）
    :param username: 用户名称
    :param order_id: 订单ID列表
    :return:
    """
    receiver_id, platform_order_id, order_info = await _match_dhl_order(order_id, username, loop=False)

    try:
        return_data = await dh_client.create_return(order_info, loop=False)
    except Exception as e:
        logger.error(f"订单ID: {order_id} 的DHL退货订单创建失败")
        await dhl_db.update_order_status(order_id,
                                         {"order_status": "S09", "updated_by": username,
                                          "error_message": f"DHL退货订单创建失败: {e}"})
        raise HTTPException(status_code=422, detail=f"DHL退货订单创建失败: {e}")

    insert_count = await _insert_return_info(order_id,
                                             receiver_id,
                                             platform_order_id,
                                             return_data,
                                             username,
                                             loop=False)

    return {"code": 200, "created_count": insert_count}


async def update_dhl_return_batch(order_ids: list, username: str):
    """
    更新DHL退货订单批量
    :param username: 用户名称
    :param order_ids: 订单ID列表
    :return:
    """
    logger.info(f"开始更新DHL退货订单批量, 订单ID列表: {order_ids}")

    fields = {"order_status": "S04", "updated_by": username}
    results = {"code": 200, "total": len(order_ids), "success": await dhl_db.update_order_ids(order_ids, fields),
               "failed": 0, "errors": []}

    logger.info(f"订单ID: {order_ids} 的DHL退货订单状态更新成功, 成功数量: {results['success']}")

    if results["success"] != len(order_ids):
        results["failed"] += len(order_ids) - results["success"]
        results["errors"].append("订单状态更新失败")
        logger.error(f"订单ID: {order_ids} 的DHL退货订单状态更新失败, 失败数量: {len(order_ids) - results['success']}")

    return results
