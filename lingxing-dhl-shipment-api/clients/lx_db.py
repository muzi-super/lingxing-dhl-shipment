from core.db_client import db
from core.worker_loop import worker_loop
from datetime import datetime
from typing import Union, List, Optional

SELECT_LX_ORDER = """
SELECT
	id,
	order_no,
	store_name,
	platform,
	platform_order_id,
	order_status,
	ship_date,
	seller_name,
	seller_street,
	seller_house,
	seller_postal,
	seller_city,
	seller_country,
	seller_contact,
	seller_email,
	receiver_name,
	receiver_mobile,
	receiver_email,
	receiver_country_code,
	receiver_city,
	receiver_state_or_region,
	receiver_address_line1,
	receiver_address_line2,
	receiver_address_line3,
	receiver_district,
	postal_code,
	doorplate_no,
	company_name,
	address_type,
	pkg_dim_height,
	pkg_dim_length,
	pkg_dim_width,
	pkg_weight_value,
	error_message,
	created_by,
	created_at,
	updated_by,
	updated_at
FROM
    ship_orders
    """

INSERT_LX_ORDER = """
INSERT IGNORE INTO ship_orders (
	order_no,
	store_id,
	store_name,
	platform,
	platform_order_id,
	order_status,
	ship_date,
	seller_name,
	seller_street,
	seller_house,
	seller_postal,
	seller_city,
	seller_country,
	seller_contact,
	seller_email,
	receiver_name,
	receiver_mobile,
	receiver_email,
	receiver_country_code,
	receiver_city,
	receiver_state_or_region,
	receiver_address_line1,
	receiver_address_line2,
	receiver_address_line3,
	receiver_district,
	postal_code,
	doorplate_no,
	company_name,
	address_type,
	pkg_dim_height,
	pkg_dim_length,
	pkg_dim_width,
	pkg_weight_value,
	created_by,
	raw_json)
    VALUES (
	:order_no,
	:store_id,
	:store_name,
	:platform,
	:platform_order_id,
	:order_status,
	:ship_date,
	:seller_name,
	:seller_street,
	:seller_house,
	:seller_postal,
	:seller_city,
	:seller_country,
	:seller_contact,
	:seller_email,
	:receiver_name,
	:receiver_mobile,
	:receiver_email,
	:receiver_country_code,
	:receiver_city,
	:receiver_state_or_region,
	:receiver_address_line1,
	:receiver_address_line2,
	:receiver_address_line3,
	:receiver_district,
	:postal_code,
	:doorplate_no,
	:company_name,
	:address_type,
	:pkg_dim_height,
	:pkg_dim_length,
	:pkg_dim_width,
	:pkg_weight_value,
	:created_by,
	:raw_json)
    """

UPDATE_ORDER_INFO = """
UPDATE
    ship_orders
SET
    store_id = :store_id,
    store_name = :store_name,
    platform = :platform,
    platform_order_id = :platform_order_id,
    ship_date = :ship_date,
    seller_name = :seller_name,
    seller_street = :seller_street,
    seller_house = :seller_house,
    seller_postal = :seller_postal,
    seller_city = :seller_city,
    seller_country = :seller_country,
    seller_contact = :seller_contact,
    seller_email = :seller_email,
    receiver_name = :receiver_name,
    receiver_mobile = :receiver_mobile,
    receiver_email = :receiver_email,
    receiver_country_code = :receiver_country_code,
    receiver_city = :receiver_city,
    receiver_state_or_region = :receiver_state_or_region,
    receiver_address_line1 = :receiver_address_line1,
    receiver_address_line2 = :receiver_address_line2,
    receiver_address_line3 = :receiver_address_line3,
    receiver_district = :receiver_district,
    postal_code = :postal_code,
    doorplate_no = :doorplate_no,
    company_name = :company_name,
    address_type = :address_type,
    pkg_dim_height = :pkg_dim_height,
    pkg_dim_length = :pkg_dim_length,
    pkg_dim_width = :pkg_dim_width,
    pkg_weight_value = :pkg_weight_value,
    created_by = :created_by,
    raw_json = :raw_json
WHERE
    order_no = :order_no
"""


class LxDB:
    def __init__(self):
        self.db = db

    def _db(self, loop: bool = False):
        """按 loop 选择 DB 客户端：定时任务(worker loop)用独立引擎，实时请求(主 loop)用全局引擎。"""
        return worker_loop.worker_db if loop else self.db

    async def insert_order(self, order: Union[dict, List[dict]], loop: bool = False) -> int:
        """
        插入订单数据到数据库
        :param order:
            [{
                "order_no": "1234567891",  # 系统单号，唯一, 必填
                "store_id": "1",        # 店铺ID
                "platform": "test",     # 来源平台码, 必填
                "platform_order_id": "1234567891",     # 平台单号，可能会有多个拆单
                "order_status": "created",     # 订单状态，自定状态: created/shipped/delivered/return_requested/returned
                "ship_date": "2020-01-01",     # 发货日期
                "seller_name": "test",     # 卖家名称
                "seller_street": "test",    # 卖家街道
                "seller_house": "test",     # 卖家门牌号
                "seller_postal": "test",     # 卖家邮政码
                "seller_city": "test",       # 卖家城市
                "seller_country": "DEU",     # 卖家国家
                "seller_contact": "test",     # 卖家联系人
                "seller_email": "test",       # 卖家邮箱
                "customer_name": "test",     # 买家名称, 必填
                "customer_street": "test",    # 买家街道, 必填
                "customer_house": "test",     # 买家门牌号
                "customer_postal": "test",     # 买家邮政码, 必填
                "customer_city": "test",       # 买家城市, 必填
                "customer_country": "DEU",     # 买家国家, 必填
                "customer_contact": "test",     # 买家联系人
                "customer_phone": "test",       # 买家电话
                "customer_email": "test",       # 买家邮箱
                "pkg_dim_height": 10.2,     # 包装高度, 单位 cm
                "pkg_dim_length": 11.2,     # 包装长度, 单位 cm
                "pkg_dim_width": 12.2,      # 包装宽度, 单位 cm
                "pkg_weight_value": 120.02, # 包装重量值, 单位 g
                "raw_json": "{}"    # 原始json数据
                    }, {
                        ...
                    }
            ]
        :param loop: True 走 worker loop 独立引擎，False 走全局引擎
        :return:
        """
        return await self._db(loop).execute(INSERT_LX_ORDER, order)

    async def select_order(self, filters: Optional[List[dict]] = None, loop: bool = False) -> tuple[int, List[dict]]:
        """
        按条件查询订单列表，条件可有可无、可多个组合，并分页。
        :param filters: Order 模型 dump 出来的字典，字段为空则不参与筛选
        :param loop: True 走 worker loop 独立引擎
        :return:
        """
        filters = filters or {}
        conditions: List[str] = []
        params: dict = {}

        # —— 每个条件：有值才拼，且条件与占位符成对添加 ——
        if filters.get("order_status"):
            conditions.append("order_status = :order_status")
            params["order_status"] = filters["order_status"]

        if filters.get("order_no"):
            conditions.append("order_no = :order_no")
            params["order_no"] = filters["order_no"]

        if filters.get("platform_order_id"):
            conditions.append("platform_order_id = :platform_order_id")
            params["platform_order_id"] = filters["platform_order_id"]

        if filters.get("store_name"):
            conditions.append("store_name = :store_name")
            params["store_name"] = filters["store_name"]

        # 注意：这里用 created_at 作为时间列，请按你表里真实的下单时间列调整
        if filters.get("order_time"):
            conditions.append("created_at >= :order_time_start AND created_at <= :order_time_end")
            params["order_time_start"] = filters["order_time"]
            params["order_time_end"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        where_sql = ("WHERE " + " AND ".join(conditions)) if conditions else ""

        target = self._db(loop)

        # —— 统计总数：复用相同 where 条件与 params，但不带分页 ——
        count_sql = f"SELECT COUNT(1) AS total FROM ship_orders {where_sql}"
        count_row = await target.query_one(count_sql, dict(params))
        order_total = int(count_row["total"]) if count_row else 0

        # —— 分页：LIMIT/OFFSET 同样用绑定参数，避免注入 ——
        page_no = max(int(filters.get("page_no") or 1), 1)
        page_size = max(int(filters.get("page_size") or 20), 1)
        params["page_size"] = page_size
        params["offset"] = (page_no - 1) * page_size

        sql = f"{SELECT_LX_ORDER} {where_sql} ORDER BY id DESC LIMIT :page_size OFFSET :offset"

        order_list = await target.query(sql, params)

        return order_total, order_list

    async def get_sql_order(self, start_time: str, end_time: str, loop: bool = False) -> List[dict]:
        """查库里 S01 订单的 order_no + 用于差异比对的地址/物流字段。"""

        select_order_no = f"""
            SELECT order_no,
                   receiver_name, receiver_mobile, receiver_email,
                   receiver_country_code, receiver_city, receiver_state_or_region,
                   receiver_address_line1, receiver_address_line2, receiver_address_line3,
                   receiver_district, postal_code, doorplate_no, company_name, address_type,
                   pkg_dim_height, pkg_dim_length, pkg_dim_width, pkg_weight_value
            FROM ship_orders
            WHERE order_status = 'S01' AND created_at BETWEEN '{start_time}' AND '{end_time}'
        """

        order_no_list = await self._db(loop).query(select_order_no)

        return order_no_list

    async def update_order_info(self, order_info: dict, loop: bool = False):

        await self._db(loop).execute(UPDATE_ORDER_INFO, order_info)


lx_db = LxDB()
