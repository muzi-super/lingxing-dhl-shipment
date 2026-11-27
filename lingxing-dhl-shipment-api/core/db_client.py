from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional, AsyncIterator, Union

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    AsyncEngine,
    AsyncConnection,
    AsyncSession,
    async_sessionmaker,
)

from core.config import settings


class DBClient:
    """
    异步数据库客户端（SQLAlchemy 2.0 + asyncmy 驱动）。
    全项目唯一的 DB 入口，提供 query / query_one / execute 三个常用方法，
    均返回可 await 的协程，不阻塞事件循环。
    """

    def __init__(self):
        self.host = settings.DB_HOST
        self.port = settings.DB_PORT
        self.user = settings.DB_USER
        self.password = settings.DB_PASSWORD
        self.db = settings.DB_NAME

        self._build_url = (
            f"mysql+asyncmy://{self.user}:{self.password}"
            f"@{self.host}:{self.port}/{self.db}?charset=utf8mb4"
        )

        self._engine: Optional[AsyncEngine] = None

    def get_engine(self) -> AsyncEngine:
        """
        ── 连接池：懒加载，全进程只建一次 ──
        :return:
        """
        if self._engine is None:
            self._engine = create_async_engine(
                self._build_url,
                pool_size=settings.POOL_SIZE,  # 常驻连接
                max_overflow=settings.MAX_OVERFLOW,  # 峰值额外（上限 30）
                pool_recycle=settings.POOL_RECYCLE,  # 1h 回收，防 MySQL 8h 断连
                pool_pre_ping=settings.POOL_PRE_PING,  # 取连前探活，死连自动重连
            )

        return self._engine

    @asynccontextmanager
    async def get_conn(self) -> AsyncIterator[AsyncConnection]:
        """
        ── 取连：用完自动还池（不是物理关闭）──
        :return:
        """
        async with self.get_engine().connect() as conn:
            yield conn

    def get_session(self) -> AsyncSession:
        """
        ── 取一个 ORM 会话（需要 ORM 场景时使用）──
        :return:
        """
        factory = async_sessionmaker(self.get_engine(), expire_on_commit=False)
        return factory()

    async def dispose(self) -> None:
        """
        ── 关闭引擎，释放连接池。应用关闭时调用 ──
        :return:
        """
        if self._engine is not None:
            await self._engine.dispose()
            self._engine = None

    async def query(self, sql: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """
        ── 查询多条：用完自动还池（不是物理关闭）──
        :param sql:
        :param params:
        :return:
        """
        async with self.get_conn() as conn:
            result = await conn.execute(text(sql), params or {})
            rows = result.mappings().all()
            return [dict(r) for r in rows]

    async def query_one(self, sql: str, params: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        """
        ── 查询一条：用完自动还池（不是物理关闭）──
        :return:
        """
        async with self.get_conn() as conn:
            result = await conn.execute(text(sql), params or {})
            row = result.mappings().fetchone()
            return dict(row) if row else None

    async def execute(self, sql: str, params: Optional[Union[Dict[str, Any], List[Dict[str, Any]]]] = None) -> int:
        """
        ── 执行：用完自动提交（不是物理关闭）──
        :return: 受影响行数
        """
        async with self.get_conn() as conn:
            r = await conn.execute(text(sql), params or {})
            await conn.commit()
            return r.rowcount

    async def transaction(
            self,
            statements: List[tuple[str, Optional[Dict[str, Any]]]],
    ) -> List[int]:
        """
        ── 多 SQL 事务执行器：同一连接内顺序执行，全部成功才 commit，任一失败自动 rollback ──
        :param statements: [(sql, params), (sql, params), ...] 有序列表
        :return: 每条 SQL 受影响行数列表（顺序与入参一致）
        :raises: 任一条 SQL 异常时，整个事务回滚并原样抛出
        """
        if not statements:
            return []

        row_counts: List[int] = []
        async with self.get_conn() as conn:
            # 显式开启事务（不依赖 autocommit）
            trans = await conn.begin()
            try:
                for sql, params in statements:
                    r = await conn.execute(text(sql), params or {})
                    row_counts.append(r.rowcount)
                await trans.commit()
            except BaseException:
                await trans.rollback()
                raise
        return row_counts


db = DBClient()
