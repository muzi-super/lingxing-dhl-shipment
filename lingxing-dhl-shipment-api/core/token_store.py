import threading
import time
from typing import Optional, Dict, Any


class TokenStore:
    """
    进程级统一的第三方平台 token 存储（跨 event loop 共享）。

    只存 token 数据（纯字符串），刷新动作仍由各 SDK 在各自 loop 里完成：
    - worker loop 里用 worker_loop.http_client 刷新
    - 主 loop 里用 http_client 刷新

    因此 token 数据可安全跨 loop 读写（加锁保证线程安全），
    而刷新用的 HTTP 连接池仍各自隔离，不会触发 "different loop"。
    """

    def __init__(self):
        self._lock = threading.Lock()
        # 结构: {platform: {"access_token": str, "refresh_token": str|None,
        #                   "expires_in": int, "obtained_at": float}}
        self._tokens: Dict[str, Dict[str, Any]] = {}

    def get(self, platform: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            return self._tokens.get(platform)

    def set(self, platform: str, **fields) -> None:
        with self._lock:
            self._tokens[platform] = fields

    def is_expired(self, platform: str, buffer_sec: int = 300) -> bool:
        """判断 token 是否缺失或即将过期（提前 buffer_sec 视为过期）。"""
        with self._lock:
            t = self._tokens.get(platform)
            if not t or not t.get("access_token"):
                return True
            obtained = t.get("obtained_at", 0)
            expires = t.get("expires_in", 0)
            if not obtained or not expires:
                return True
            return (obtained + expires - buffer_sec) < time.time()


token_store = TokenStore()
