from typing import List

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

SELECT_PERMISSION_SQL = """
SELECT id, permission_key
FROM user_permissions
WHERE granted = :granted 
AND user_id = :user_id
"""

UPDATE_PERMISSION_SQL = """
UPDATE user_permissions
SET granted = :granted
WHERE user_id = :user_id
AND permission_key IN ({permission_keys})
"""

UPDATE_NOT_PERMISSION_SQL = """
UPDATE user_permissions
SET granted = :granted
WHERE user_id = :user_id
AND permission_key NOT IN ({permission_keys})
"""

INSERT_PERMISSION_SQL = """
INSERT IGNORE INTO user_permissions (user_id, permission_key, granted) VALUES
(:user_id, :permission_key, :granted)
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
        page = int(user_filter.get("page_no", 1))
        page_size = int(user_filter.get("page_size", 10))
        offset = (page - 1) * page_size

        list_sql = (
            "SELECT u.id, u.username,"
            "GROUP_CONCAT(up.permission_key SEPARATOR ',') AS permission_keys,"
            "u.created_at, u.updated_at "
            "FROM users u LEFT JOIN user_permissions up "
            "ON u.id = up.user_id AND up.granted = 1 "
            "WHERE u.is_delete = 0 "
            f"{where_clause} "
            "GROUP BY u.id, u.username, u.passwd, u.created_at, u.updated_at "
            "ORDER BY u.id ASC "
            "LIMIT :limit OFFSET :offset"
        )

        user_list = await self._db(loop).query(
            list_sql,
            {"limit": page_size, "offset": offset, **params},
        )

        return user_list, total

    async def get_permission_list(self, user_id: int = 0, loop: bool = False) -> list:
        """获取权限列表"""
        permission_list = await self._db(loop).query(SELECT_PERMISSION_SQL, {"user_id": user_id, "granted": 1})

        return permission_list

    async def update_permission(self, user_id: int, permission_keys: List[str], loop: bool = False) -> int:
        """
        全量同步用户权限（单事务）：
          - permission_keys 里的 → 先 INSERT IGNORE 保行存在，再置 granted=1
          - 不在 permission_keys 里的 → 置 granted=0（回收）
          空数组 = 回收该用户全部权限（不再短路 return 0）
        """
        statements: List[tuple[str, dict]] = []

        if permission_keys:
            # 1) 保行存在：多值 INSERT IGNORE
            val_cols = ", ".join(f"(:user_id, :pk_{i}, 1)" for i in range(len(permission_keys)))
            insert_sql = (
                    "INSERT IGNORE INTO user_permissions (user_id, permission_key, granted) VALUES " + val_cols
            )
            insert_params = {"user_id": user_id}
            insert_params.update({f"pk_{i}": pk for i, pk in enumerate(permission_keys)})
            statements.append((insert_sql, insert_params))

            # 2) 构造 IN 占位符
            placeholders = ", ".join(f":pk_{i}" for i in range(len(permission_keys)))
            pk_params = {f"pk_{i}": pk for i, pk in enumerate(permission_keys)}

            # 3) 命中 → granted=1
            set_sql = UPDATE_PERMISSION_SQL.format(permission_keys=placeholders)
            statements.append((set_sql, {"user_id": user_id, "granted": 1, **pk_params}))

            # 4) 未命中 → granted=0（回收）
            unset_sql = UPDATE_NOT_PERMISSION_SQL.format(permission_keys=placeholders)
            statements.append((unset_sql, {"user_id": user_id, "granted": 0, **pk_params}))
        else:
            # 空数组：回收该用户全部权限
            statements.append((
                "UPDATE user_permissions SET granted = 0 WHERE user_id = :user_id",
                {"user_id": user_id},
            ))

        row_counts = await self._db(loop).transaction(statements)
        logger.info(f"更新权限: user_id={user_id}, keys={permission_keys}, 各步影响行数: {row_counts}")

        return len(permission_keys)

    async def delete_user(self, ids: List[int], loop: bool = False) -> int:
        """
        软删用户 + 清理其权限行（单事务）。
        :param loop:
        :param ids: 用户 id 列表
        :return: users 表受影响行数
        """
        if not ids:
            return 0

        # 构造 IN (:id_0, :id_1, ...) 命名占位符与参数字典
        placeholders = ", ".join(f":id_{i}" for i in range(len(ids)))
        id_params = {f"id_{i}": int(uid) for i, uid in enumerate(ids)}

        statements = [
            # 1) users 软删除（表里有 is_delete 字段）
            (f"UPDATE users SET is_delete = 1 WHERE is_delete = 0 AND id IN ({placeholders})", id_params),
            # 2) user_permissions 表没有 is_delete 字段，直接物理删除对应行
            (f"DELETE FROM user_permissions WHERE user_id IN ({placeholders})", id_params),
        ]

        row_counts = await self._db(loop).transaction(statements)
        logger.info(f"删除用户: ids={ids}, users影响行数={row_counts[0]}, 权限影响行数={row_counts[1]}")

        return row_counts[0]

    async def add_user_info(self, username: str, passwd: str, permission_keys: List[str], loop: bool = False):
        """添加用户信息"""
        add_count = await self._db(loop).execute(
            "INSERT IGNORE INTO users (username, passwd) VALUES (:username, :passwd)",
            {"username": username, "passwd": passwd},
        )
        logger.info(f"添加用户: username={username}, 影响行数: {add_count}")

        if add_count > 0:
            user_id = await self._db(loop).query_one("SELECT id FROM users WHERE username = :username",
                                                     {"username": username})

            logger.info(f"添加用户权限: user_id={user_id}, keys={permission_keys}, 影响行数: {add_count}")
            await self.update_permission(user_id["id"], permission_keys, loop)

        return add_count


user_db = UserDB()
