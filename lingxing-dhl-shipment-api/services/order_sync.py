import json
from decimal import Decimal, InvalidOperation

from clients.lx_db import lx_db
from SDK.lx_sdk import lx_sdk
from core.logger import get_logger
from core.rate_limit import rate_limit_wait
from datetime import datetime, timedelta

logger = get_logger(__name__)

# 需要做「变化检测」的字段：收货地址 + 包裹重量/尺寸（运营可能在领星编辑、会变）
CHANGABLE_FIELDS = [
    "receiver_name", "receiver_mobile", "receiver_email",
    "receiver_country_code", "receiver_city", "receiver_state_or_region",
    "receiver_address_line1", "receiver_address_line2", "receiver_address_line3",
    "receiver_district", "postal_code", "doorplate_no",
    "company_name", "address_type",
    "pkg_dim_height", "pkg_dim_length", "pkg_dim_width", "pkg_weight_value",
]

# 数字字段：需转 Decimal 再比，避免 "125" vs Decimal("125.000") 误判为变化
NUMERIC_FIELDS = {"pkg_dim_height", "pkg_dim_length", "pkg_dim_width", "pkg_weight_value"}


def _norm(field: str, value):
    """类型归一化：数字转 Decimal，文本 strip，None 保持 None。"""
    if value is None:
        return None
    if field in NUMERIC_FIELDS:
        try:
            return Decimal(str(value))
        except (InvalidOperation, ValueError):
            return str(value).strip()
    return str(value).strip()


def _changed(old: dict, new: dict) -> bool:
    """任一可比对字段发生变化则返回 True。"""
    return any(_norm(f, old.get(f)) != _norm(f, new.get(f)) for f in CHANGABLE_FIELDS)


@rate_limit_wait(5, 5, "lx_orders")
async def get_orders(request_body: dict) -> tuple[list, int]:
    lx_res = await lx_sdk.request(route_name="/pb/mp/order/v2/list", method="POST",
                                  req_body=request_body, loop=True)

    logger.info(f"order request -> {lx_res.request.method} {lx_res.request.url} | data={lx_res.request.content}")

    # lx_res.encoding = 'utf-8'     # 设置编码
    lx_res = lx_res.json()
    logger.info(f"lx_orders response -> {lx_res}")

    if lx_res["code"] != 0 or not lx_res["data"]:
        logger.error(f"get_orders error -> {lx_res['message']}")
        return [], 0

    insert_orders = []
    for order in lx_res["data"]["list"]:
        if int(order["status"]) != 4 or int(order["status_sub"]) == 5:
            continue
        # logger.info(f"lx_order: {order}")
        insert_orders.append({
            "order_no": order["global_order_no"],
            "store_id": order["store_id"],
            "store_name": order["store_name"],
            "platform": order["platform_info"][0]["platform_code"],
            "platform_order_id": order["platform_info"][0]["platform_order_no"],
            "order_status": "S01",
            "ship_date": None,
            "seller_name": None,
            "seller_street": None,
            "seller_house": None,
            "seller_postal": None,
            "seller_city": None,
            "seller_country": None,
            "seller_contact": None,
            "seller_email": None,
            "receiver_name": order["address_info"]["receiver_name"],
            "receiver_mobile": order["address_info"]["receiver_mobile"],
            "receiver_email": order["buyers_info"]["buyer_email"],
            "receiver_country_code": order["address_info"]["receiver_country_code"],
            "receiver_city": order["address_info"]["city"],
            "receiver_state_or_region": order["address_info"]["state_or_region"],
            "receiver_address_line1": order["address_info"]["address_line1"],
            "receiver_address_line2": order["address_info"]["address_line2"],
            "receiver_address_line3": order["address_info"]["address_line3"],
            "receiver_district": order["address_info"]["district"],
            "postal_code": order["address_info"]["postal_code"],
            "doorplate_no": order["address_info"]["doorplate_no"],
            "company_name": order["address_info"]["company_name"],
            "address_type": order["address_info"]["address_type"],
            "pkg_dim_height": order["logistics_info"]["pre_pkg_height"],
            "pkg_dim_length": order["logistics_info"]["pre_pkg_length"],
            "pkg_dim_width": order["logistics_info"]["pre_pkg_width"],
            "pkg_weight_value": order["logistics_info"]["pre_weight"],
            "created_by": "SYSTEM_SYNC",
            "raw_json": json.dumps(order, ensure_ascii=False)
        })

    return insert_orders, int(lx_res["data"]["total"])


def split_order(existing_map: dict, lx_orders: list) -> tuple[list[dict], list[dict]]:
    """按「库里是否有 + 地址/物流是否变化」分流：库没有→插入；有且变→更新；有但没变→丢弃。"""
    update_orders: list[dict] = []
    insert_orders: list[dict] = []
    for order in lx_orders:
        old = existing_map.get(order["order_no"])
        if old is None:
            insert_orders.append(order)
        elif _changed(old, order):
            update_orders.append(order)
    logger.info(f"待更新订单 {len(update_orders)} 单，待插入订单 {len(insert_orders)} 单")
    return update_orders, insert_orders


async def sync_orders():
    # —— 查最近 30 天订单：从 30 天前的 00:00:00 到当前23:59:59 ——
    today_end = datetime.now().replace(hour=23, minute=59, second=59, microsecond=0)
    range_start = (today_end - timedelta(days=30)).replace(hour=0, minute=0, second=0, microsecond=0)
    start_sec = int(range_start.timestamp())  # 开始时间：30 天前 00:00:00
    end_sec = int(today_end.timestamp())  # 结束时间：今天 23:59:59（允许未来）
    offset = 0
    batch_size = 100

    sql_rows = await lx_db.get_sql_order(range_start.strftime("%Y-%m-%d %H:%M:%S"),
                                         today_end.strftime("%Y-%m-%d %H:%M:%S"), loop=True)
    # order_no -> 库里该行的旧值字典（含地址/物流字段，供差异检测比对）
    existing_map = {row["order_no"]: row for row in sql_rows}

    while True:
        request_body = {
            "offset": offset,
            "length": batch_size,
            "platform_code": ["10025"],
            "order_status": 4,
            "date_type": "global_purchase_time",
            "start_time": start_sec,
            "end_time": end_sec
        }

        lx_orders, total = await get_orders(request_body)

        update_orders, insert_orders = split_order(existing_map, lx_orders)

        if insert_orders:
            # 单次批量插入数量，根据实际情况调整
            insert_batch_size = 50
            # 订单总数
            insert_total = len(insert_orders)
            # 批次总数
            batch_count = (insert_total + insert_batch_size - 1) // insert_batch_size  # 向上取整算批次
            logger.info(f"共 {insert_total} 行数据，分 {batch_count} 批插入")

            for i in range(0, insert_total, insert_batch_size):
                # 单次插入数据
                batch = insert_orders[i:i + insert_batch_size]
                # 走常驻 worker loop 的独立引擎，避免跨 loop 复用连接池
                inserted = await lx_db.insert_order(batch, loop=True)

                logger.info(
                    f"批次插入订单 {i // insert_batch_size + 1}/{batch_count}，本批 {len(batch)} 行，影响行数 {inserted}")

        if update_orders:
            logger.info(f"共 {len(update_orders)} 行数据，开始更新")
            for update_order in update_orders:
                await lx_db.update_order_info(update_order, loop=True)

        offset += batch_size

        if total < batch_size or total == 0 or offset >= total:
            logger.info("无更多数据，结束同步")
            break
