from fastapi import HTTPException

from core.logger import get_logger
from core.db_client import db
from core.http_client import http_client
from core.worker_loop import worker_loop

logger = get_logger(__name__)

UPDATE_USER_SQL = """
UPDATE users
SET passwd = :passwd
WHERE id = :id
and is_delete = 0
"""

SELECT_USER_SQL = """
SELECT id, username, passwd
FROM users
WHERE id = :id AND is_delete = 0
"""


class UserDB:
    def __init__(self):
        self.db = db
        self.httpx_client = http_client

    def _db(self, loop: bool = False):
        """按 loop 选择 DB 客户端：定时任务(worker loop)用独立引擎，实时请求(主 loop)用全局引擎。"""
        return worker_loop.worker_db if loop else self.db

    def _httpx_client(self, loop: bool = False):
        """按 loop 选择 HTTPX 客户端：定时任务(worker loop)用独立客户端，实时请求(主 loop)用全局客户端。"""
        return worker_loop.http_client if loop else self.httpx_client

    async def update_user(self, user_id: int, passwd: str, loop: bool = False) -> int:
        """更新用户密码"""
        update_count = await self._db(loop).execute(UPDATE_USER_SQL, {"id": user_id, "passwd": passwd})

        return update_count

    async def get_user_info(self, user_id: int, loop: bool = False) -> dict:
        """获取用户信息"""
        user_info = await self._db(loop).query_one(SELECT_USER_SQL, {"id": user_id})

        return user_info

    async def get_user_list(self, user_filter: dict, loop: bool = False) -> tuple[list, int]:
        """获取用户列表（含分页 + 按用户名模糊过滤）"""
        where_clause = ""
        params = {}

        # 按用户名模糊过滤
        if user_filter.get("username"):
            where_clause = "AND username LIKE :username"
            params["username"] = f"%{user_filter['username']}%"

        # 1) 总数（复用同一 db 客户端）
        count_row = await self._db(loop).query_one(
            f"SELECT COUNT(1) AS total FROM users WHERE is_delete = 0 {where_clause}",
            params,
        )
        total = int(count_row["total"]) if count_row else 0

        # 2) 分页列表
        page = int(user_filter.get("page", 1))
        page_size = int(user_filter.get("page_size", 10))
        offset = (page - 1) * page_size

        list_sql = (
            "SELECT u.id, u.username, u.passwd,"
            "GROUP_CONCAT(up.permission_key SEPARATOR ',') AS permission_keys,"
            "u.created_at, u.updated_at "
            "FROM users u LEFT JOIN user_permissions up ON u.id = up.user_id "
            "WHERE u.is_delete = 0 "
            f"{where_clause} "
            "GROUP BY u.id, u.username, u.passwd, u.created_at, u.updated_at "
            "ORDER BY u.id DESC "
            "LIMIT :limit OFFSET :offset"
        )

        user_list = await self._db(loop).query(
            list_sql,
            {"limit": page_size, "offset": offset, **params},
        )

        return user_list, total


user_db = UserDB()
