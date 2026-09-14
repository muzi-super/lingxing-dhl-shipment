import asyncio
import threading

from core.db_client import DBClient
from core.http_client import _build_client
from core.logger import get_logger

logger = get_logger(__name__)


class WorkerLoop:
    """
    常驻事件循环：跑在独立线程，专门承载定时任务。

    为什么需要它：asyncmy / httpx 的连接池都会绑定"创建它的 event loop"，
    跨 loop 复用会报 "Future attached to a different loop"。
    因此脱离 FastAPI 主 loop 的后台任务必须在一个【长期存活的 loop】里执行，
    并用【独立的 DB 引擎 + HTTP 客户端】——本类在 start() 时于该 loop 内初始化，
    保证它们始终绑定这个常驻 loop。
    """

    def __init__(self):
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self.worker_db = DBClient()          # 独立 DB 连接池，仅常驻 loop 内使用
        self.http_client = _build_client()   # 独立 HTTP 客户端，仅常驻 loop 内使用

    def _run(self):
        asyncio.set_event_loop(self._loop)
        # loop 一启动就初始化（懒加载 get_engine 会在此 loop 内建连接池），
        # 从而把 worker_db 连接池绑定到这个常驻 loop。httpx 客户端首次请求时绑 loop。
        self._loop.run_until_complete(self._init_resources())
        logger.info("WorkerLoop 已启动，worker_db 引擎已绑定常驻 loop")
        self._loop.run_forever()

    async def _init_resources(self):
        # 触发 DB 引擎创建（第一次 get_engine 建连接池，绑定当前 loop）
        self.worker_db.get_engine()

    def start(self):
        if not self._thread.is_alive():
            self._thread.start()

    def submit(self, coro):
        """
        把协程投递到常驻 loop 上执行（线程安全）。返回 concurrent.futures.Future。
        可以使用 future.result() 阻塞获取结果
        await asyncio.wrap_future(future)  在 event loop中等待结果，
            把 concurrent future 包成 asyncio future,await 不阻塞 loop
        eg:
            async def _sync_to_lx():
                return await lx_sdk.request(
                    route_name="/pb/mp/order/v2/list",     # 换成你的实际领星同步接口
                    method="POST",
                    req_body={
                        "offset": 0,
                        "length": 1,
                        "platform_code": ["10025"],
                        # ... 你的同步参数
                    },
                    loop=True,
                )

            # 跨线程投递到 worker loop,不阻塞主 loop 地等结果
            future = submit(_sync_to_lx(), worker_loop.loop)
            lx_resp = await asyncio.wrap_future(future)
            # 3. 合并结果,一次性返回前端
            return {
                "code": 200,
                "data": {
                    "dhl": dhl_result,
                    "lingxing": lx_resp.json() if hasattr(lx_resp, "json") else lx_resp,
                },
            }
        """
        return asyncio.run_coroutine_threadsafe(coro, self._loop)

    def stop(self):
        """停止常驻 loop，并释放资源（必须在它自己的 loop 内 dispose）。"""

        async def _shutdown():
            await self.worker_db.dispose()
            await self.http_client.aclose()
            logger.info("worker_db 引擎与 worker http 客户端已释放")

        try:
            future = asyncio.run_coroutine_threadsafe(_shutdown(), self._loop)
            future.result(timeout=10)
        except Exception as e:
            logger.error(f"WorkerLoop 关闭时释放资源失败: {e}")
        self._loop.call_soon_threadsafe(self._loop.stop)


worker_loop = WorkerLoop()

