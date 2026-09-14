from core.db_client import db
from core.worker_loop import worker_loop
from core.config import settings
from typing import Union, List, Optional, Dict, Any

INSERT_RETURN_INTO = """
INSERT INTO
    return_labels (
        order_id,
        receiver_id,
        tracking_no,
        platform_order_id,
        label_status,
        validation_messages,
        label_base64,
        qr_label_base64,
        created_by,
        raw_json
    )
VALUES
    (
        :order_id,
        :receiver_id,
        :tracking_no,
        :platform_order_id,
        :label_status,
        :validation_messages,
        :label_base64,
        :qr_label_base64,
        :created_by,
        :raw_json
    )
"""

SELECT_ORDER_ONE = """
SELECT
    id,
    order_no,
    platform_order_id,
    store_name,
    receiver_name,
    receiver_email,
    receiver_country_code,
    receiver_city,
    receiver_address_line1,
    receiver_address_line2,
    receiver_address_line3,
    postal_code,
    doorplate_no,
    updated_by
FROM
    ship_orders
WHERE
    id = :order_id
"""

UPDATE_ORDER_ONE = """
UPDATE
    ship_orders
SET
    {set_clause}
WHERE
    id = :order_id
"""

EXISTS_RETURN_LABEL = """
SELECT COUNT(1) AS cnt
FROM return_labels
WHERE order_id = :order_id
"""

UPDATE_ORDER_IDS = """
UPDATE
    ship_orders
SET
    {set_clause}
WHERE 
    id IN ({placeholders})
"""

SELECT_RETURN_ORDER_INFO = """
SELECT
    id,
    order_no,
    platform_order_id,
    store_name,
    receiver_name,
    receiver_email,
    receiver_country_code,
    receiver_city,
    receiver_address_line1,
    receiver_address_line2,
    receiver_address_line3,
    postal_code,
    doorplate_no,
    updated_by
FROM
    ship_orders
WHERE
    order_status = :status

"""

SELECT_RETURN_LABEL = """
SELECT
    order_id,
    platform_order_id,
    label_base64, 
    qr_label_base64, 
    tracking_no
FROM 
    return_labels
WHERE 
    order_id IN ({placeholders})
"""


class DhlDb:
    # 允许更新的列白名单：列名直接进 SQL，必须受控，防注入/防拼错
    _UPDATABLE_COLUMNS = {"order_status", "updated_by", "error_message"}

    # IN 查询单批最大元素数：防止 SQL 过长 / 触发 max_allowed_packet / 执行计划劣化
    _IN_CHUNK_SIZE = settings.DB_IN_CHUNK_SIZE

    def __init__(self):
        self.db = db

    def _db(self, loop: bool = False):
        """按 loop 选择 DB 客户端：定时任务(worker loop)用独立引擎，实时请求(主 loop)用全局引擎。"""
        return worker_loop.worker_db if loop else self.db

    async def get_order_info(self, order_id: str, loop: bool = False) -> Optional[dict]:
        result = await self._db(loop).query_one(SELECT_ORDER_ONE, {"order_id": order_id})
        return result if result else None

    async def update_order_ids(self, order_nos: Union[List[int | str], tuple],
                               fields: Dict[str, Any],
                               loop: bool = False) -> int:
        """
        按订单号批量更新订单字段（列名走白名单，值走绑定参数）。
        - 防注入：列名受 _UPDATABLE_COLUMNS 白名单控制；IN 占位符由代码按整数下标生成，值全部绑定
        - 防性能问题：去重 + 分批 IN，避免超长 SQL
        :param order_nos: 订单号列表/元组
        :param fields:    待更新字段，如 {"order_status": "S04", "updated_by": "admin"}
        :param loop:      True 时走 worker loop 独立引擎
        :return: 累计受影响行数
        """
        if not order_nos:
            return 0
        if not fields:
            raise ValueError("更新字段不能为空")

        # 列名白名单校验 + 构造 SET 子句（列名受控，值走绑定参数）
        set_parts: List[str] = []
        base_params: Dict[str, Any] = {}
        for col, value in fields.items():
            if col not in self._UPDATABLE_COLUMNS:
                raise ValueError(f"不允许更新的列: {col}")
            set_parts.append(f"{col} = :{col}")
            base_params[col] = value
        set_clause = ", ".join(set_parts)

        # 去重且保持顺序，减少无效更新
        unique_nos = list(dict.fromkeys(order_nos))

        target = self._db(loop)
        update_count = 0
        for i in range(0, len(unique_nos), self._IN_CHUNK_SIZE):
            chunk = unique_nos[i:i + self._IN_CHUNK_SIZE]
            placeholders = ", ".join(f":order_no_{idx}" for idx in range(len(chunk)))
            sql = UPDATE_ORDER_IDS.format(set_clause=set_clause, placeholders=placeholders)
            params = {**base_params, **{f"order_no_{idx}": no for idx, no in enumerate(chunk)}}
            update_count += await target.execute(sql, params)

        return update_count

    async def has_return_label(self, order_id: str, loop: bool = False) -> bool:
        """
        退货单是否已入库。
        供定时任务补偿 S04 前做幂等判断：已存在则只补状态、绝不重复调 DHL。
        """
        row = await self._db(loop).query_one(EXISTS_RETURN_LABEL, {"order_id": order_id})
        return bool(row and row["cnt"] > 0)

    async def insert_return_info(self, order_info: Union[Dict[str, Any], List[Dict[str, Any]]],
                                 loop: bool = False) -> int:
        """
        插入退货信息到数据库
        :param order_info:
        :param loop: True 时走 worker loop 独立引擎
        :return:
        """
        return await self._db(loop).execute(INSERT_RETURN_INTO, order_info)

    async def update_order_status(self, order_id: str, fields: Dict[str, Any], loop: bool = False) -> int:
        """
        动态更新订单字段（列名走白名单，值走绑定参数）
        :param order_id: 订单数据库ID
        :param fields:   待更新字段，如 {"order_status": "S04", "updated_by": "admin"}
        :param loop:     True 时走 worker loop 独立引擎
        :return: 受影响行数
        """
        if not fields:
            raise ValueError("更新字段不能为空")

        set_parts: List[str] = []
        params: Dict[str, Any] = {"order_id": order_id}
        for col, value in fields.items():
            if col not in self._UPDATABLE_COLUMNS:
                raise ValueError(f"不允许更新的列: {col}")
            set_parts.append(f"{col} = :{col}")
            params[col] = value

        update_sql = UPDATE_ORDER_ONE.format(set_clause=", ".join(set_parts))
        return await self._db(loop).execute(update_sql, params)

    async def get_return_order_info(self, status: str, loop: bool = False) -> List[Dict[str, Any]]:
        return await self._db(loop).query(SELECT_RETURN_ORDER_INFO, {"status": status})

    async def get_return_label_info(self, order_ids: list | str, loop: bool = False) -> Optional[List[Dict[str, Any]]]:
        if isinstance(order_ids, str):
            order_ids = [order_ids]

        # 去重且保持顺序，避免重复ID查出重复面单记录
        unique_ids = list(dict.fromkeys(order_ids))

        results: List[Dict[str, Any]] = []
        for i in range(0, len(unique_ids), self._IN_CHUNK_SIZE):
            chunk = unique_ids[i:i + self._IN_CHUNK_SIZE]
            placeholders = ", ".join(f":order_no_{idx}" for idx in range(len(chunk)))
            sql = SELECT_RETURN_LABEL.format(placeholders=placeholders)
            params = {f"order_no_{idx}": no for idx, no in enumerate(chunk)}
            rows = await self._db(loop).query(sql, params)
            if rows:
                results.extend(rows)
        return results


dhl_db = DhlDb()
