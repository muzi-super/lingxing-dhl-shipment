import time
import asyncio
import functools
import threading

from typing import Optional


class RateLimiter:
    """
        客户端出站限流（令牌桶·等待型）：限制自己调第三方接口的频率。
        超频时自动 sleep 排队，不丢请求、平滑不突刺。
        :param rate:     令牌补充速率（个/秒）= 允许的 QPS
        :param capacity: 桶容量（允许的最大突发次数）
        :param key:      限流维度（默认按函数名独立；传固定串让多个调用共享额度，如 "dhl_api"）
        """

    # 限流桶与锁必须所有 @rate_limit_wait 装饰器共享同一份，
    # 否则每次调用 rate_limit_wait() 都会新建独立桶，导致相同 key 的限流失效。
    _buckets: dict = {}
    # 多线程安全
    _lock = threading.Lock()
    # key -> (rate, capacity)，仅用于装饰期查冲突
    _key_config: dict = {}

    def __init__(self, rate: float, capacity: int = 1, key: Optional[str] = None):
        if rate <= 0:
            raise ValueError(f"rate 必须 > 0，当前 {rate}")
        if capacity < 1:
            raise ValueError(f"capacity 必须 >= 1，当前 {capacity}")
        # 同 key 配置一致性校验（fail-fast）
        if key is not None:
            cur = (float(rate), float(capacity))
            prev = self._key_config.get(key)
            if prev is not None and prev != cur:
                raise ValueError(f"限流 key={key!r} 配置冲突：已有 {prev}，当前 {cur}")
            self._key_config[key] = cur
        self.rate = rate
        self.capacity = capacity
        self.key = key

    def _acquire(self, rate_key: str) -> float:
        now = time.monotonic()
        with self._lock:
            b = self._buckets.get(rate_key)
            if b is None:
                # 首次建桶：把 rate/capacity 锁进桶，避免共享 key 时各实例速率冲突
                b = self._buckets[rate_key] = {
                    "tokens": float(self.capacity),
                    "last": now,
                    "rate": self.rate,
                    "capacity": float(self.capacity),
                }
            cap = b["capacity"]
            rate = b["rate"]
            # 按时间补充令牌
            b["tokens"] = min(cap, b["tokens"] + (now - b["last"]) * rate)
            b["last"] = now
            # 先扣 1 个（可成负数=欠债），杜绝超额放行
            b["tokens"] -= 1.0
            if b["tokens"] >= 0:
                return 0.0
            # 欠债按速率换算成等待秒数
            return -b["tokens"] / rate

    def __call__(self, func):
        func_key = self.key or f"{func.__module__}.{func.__qualname__}"

        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            wait = self._acquire(func_key)
            if wait > 0:
                time.sleep(wait)
            return func(*args, **kwargs)

        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            wait = self._acquire(func_key)
            if wait > 0:
                await asyncio.sleep(wait)  # async 下让出事件循环，不阻塞
            return await func(*args, **kwargs)

        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper


rate_limit_wait = RateLimiter
