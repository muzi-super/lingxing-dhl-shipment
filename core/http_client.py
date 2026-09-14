import httpx

from core.config import settings


def _build_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=httpx.Timeout(
            connect=settings.HTTP_CONNECT_TIMEOUT,
            read=settings.HTTP_READ_TIMEOUT,
            write=settings.HTTP_WRITE_TIMEOUT,
            pool=settings.HTTP_POOL_TIMEOUT,
        ),
        follow_redirects=True,
    )


# 全项目唯一的异步 HTTP 客户端（连接池复用，不阻塞事件循环）。
# 仅服务 FastAPI 主 loop（如 DHL 接口）。定时任务侧请用 worker_loop.http_client。
# 生命周期：main.py 的 lifespan 关闭时调用 await http_client.aclose() 释放连接。
http_client = _build_client()

