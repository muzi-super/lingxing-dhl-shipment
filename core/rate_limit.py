import time
import asyncio
import functools
import threading

from typing import Optional

# 限流桶与锁必须在模块级：所有 @rate_limit_wait 装饰器共享同一份，
# 否则每次调用 rate_limit_wait() 都会新建独立桶，导致相同 key 的限流失效。
_buckets: dict = {}
_lock = threading.Lock()  # 多线程安全


def rate_limit_wait(rate: float, capacity: int = 1, key: Optional[str] = None):
    """
    客户端出站限流（令牌桶·等待型）：限制自己调第三方接口的频率。
    超频时自动 sleep 排队，不丢请求、平滑不突刺。
    :param rate:     令牌补充速率（个/秒）= 允许的 QPS
    :param capacity: 桶容量（允许的最大突发次数）
    :param key:      限流维度（默认按函数名独立；传固定串让多个调用共享额度，如 "dhl_api"）
    """

    def _acquire(rate_key: str) -> float:
        """
        获取令牌，不足则等待。
        :param rate_key: 限流键
        :return:
        """
        # 单调时钟，系统时间被改也不影响限流
        now = time.monotonic()
        with _lock:
            # 补充令牌+扣令牌原子化
            b = _buckets.get(rate_key)
            if b is None:
                # 首次：桶满
                b = _buckets[rate_key] = {"tokens": float(capacity), "last": now}
            # 按时间补充令牌
            b["tokens"] = min(float(capacity), b["tokens"] + (now - b["last"]) * rate)
            # 更新最后补充时刻
            b["last"] = now
            if b["tokens"] >= 1.0:
                b["tokens"] -= 1.0
                # 有令牌，直接放行
                return 0.0
            # 没令牌，等待
            return (1.0 - b["tokens"]) / rate  # 需等待的秒数

    def decorator(func):
        func_key = key or f"{func.__module__}.{func.__qualname__}"

        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            wait = _acquire(func_key)
            if wait > 0:
                time.sleep(wait)
            return func(*args, **kwargs)

        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            wait = _acquire(func_key)
            if wait > 0:
                await asyncio.sleep(wait)  # async 下让出事件循环，不阻塞
            return await func(*args, **kwargs)

        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper

    return decorator
