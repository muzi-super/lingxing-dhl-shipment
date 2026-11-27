import base64
import copy
import functools
import hashlib
import orjson
import time

from typing import Optional, Union

from Crypto.Cipher import AES

from core.config import settings
from core.logger import get_logger
from core.rate_limit import rate_limit_wait
from core.worker_loop import worker_loop
from core.token_store import token_store
from core.http_client import http_client

logger = get_logger(__name__)

BLOCK_SIZE = 16  # Bytes


def _do_pad(text):
    return text + (BLOCK_SIZE - len(text) % BLOCK_SIZE) * \
        chr(BLOCK_SIZE - len(text) % BLOCK_SIZE)


def _aes_encrypt(key, data):
    """
    AES的ECB模式加密方法
    :param key: 密钥
    :param data:被加密字符串（明文）
    :return:密文
    """
    key = key.encode('utf-8')
    # 字符串补位
    data = _do_pad(data)
    cipher = AES.new(key, AES.MODE_ECB)
    # 加密后得到的是bytes类型的数据，使用Base64进行编码,返回byte字符串
    result = cipher.encrypt(data.encode())
    encode_str = base64.b64encode(result)
    enc_text = encode_str.decode('utf-8')
    return enc_text


def _md5_encrypt(text: str):
    md = hashlib.md5()
    md.update(text.encode('utf-8'))
    return md.hexdigest()


def check_token(func):
    """
    检查 token 装饰器：每次请求前校验领星 token，过期则刷新/重新获取。
    与 DHL 的 check_dhl_token 对称：token 获取/刷新失败时重试一次，仍失败则抛出，
    避免用失效 token 继续打业务接口（也避免静默吞错导致下游拿到无效 token）。
    """

    @functools.wraps(func)
    async def wrapper(self, *args, **kwargs):
        loop = kwargs.get("loop", False)
        if token_store.is_expired("lx", buffer_sec=300):
            # 有 refresh_token 则优先刷新，刷新失败（refresh_token 可能已失效）再重新获取
            if self.refresh_token:
                try:
                    await self.update_access_token(loop=loop)
                except Exception as e:
                    logger.error(f"更新访问令牌失败, 重新获取: {e}")
                    await self._get_token_with_retry(loop=loop)
            else:
                await self._get_token_with_retry(loop=loop)
        return await func(self, *args, **kwargs)

    return wrapper


class LxSDK:
    """
    领星ERP SDK
    初始化
        :param app_id: 应用的 app_id
        :param app_secret: 应用的 app_secret
        :param base_url: 领星开放平台的地址
    """

    def __init__(self, app_id: str, app_secret: str, base_url: str = "https://openapi.lingxing.com"):
        self.base_url = base_url
        self.app_id = app_id
        self.app_secret = app_secret

    @property
    def access_token(self):
        t = token_store.get("lx")
        return t["access_token"] if t else None

    """
    sdk.access_token, 只读属性, 调用方就不能 sdk.access_token = "xxx" 随便改, 
    调用的时候等价于调用 sdk.access_token() 但写法更干净, 
    @access_token.setter, 上面的装饰器后可以更改
    """

    @property
    def refresh_token(self):
        t = token_store.get("lx")
        return t["refresh_token"] if t else None

    def _client(self, loop: bool = False):
        """按 loop 选择 HTTP 客户端：定时任务(worker loop)用独立连接池，实时请求(主 loop)用全局池。"""
        return worker_loop.http_client if loop else http_client

    @staticmethod
    def _extract_access_token(response) -> str:
        """解析领星 token 响应，写入全局 token_store，返回 access_token。不依赖任何实例状态。"""
        if response.status_code != 200:
            raise Exception(response.text)
        payload = response.json()
        data = payload.get("data")
        # 领星接口 HTTP 200 但业务失败时 data 为 None（appId/secret 无效、refresh_token 失效等），
        # 直接 .get 会崩 'NoneType' object has no attribute 'get'，这里先判空并抛出带业务信息的异常
        if not data or not data.get("access_token"):
            raise Exception(f"领星 token 响应异常: {payload}")
        # refresh_token 仅在返回非空时更新：refresh 接口可能不回传 refresh_token，
        # 若用 None 覆盖会误清空仍有效的 refresh_token，导致之后只能走 appId/secret 重新获取
        new_refresh = data.get("refresh_token")
        if not new_refresh:
            old = token_store.get("lx")
            new_refresh = old.get("refresh_token") if old else None
        token_store.set(
            "lx",
            access_token=data.get("access_token"),
            refresh_token=new_refresh,
            expires_in=data.get("expires_in"),
            obtained_at=time.time(),
        )
        return data.get("access_token")

    async def _get_token_with_retry(self, loop: bool = False) -> str:
        """重新获取 access_token，失败重试一次，仍失败则抛出（对齐 DHL check_dhl_token 的重试兜底）。"""
        try:
            return await self.get_access_token(loop=loop)
        except Exception as e:
            logger.error(f"领星访问令牌获取失败, 重试一次: {e}")
            try:
                return await self.get_access_token(loop=loop)
            except Exception as e2:
                logger.error(f"领星访问令牌重试仍失败: {e2}")
                raise

    @rate_limit_wait(1, 1, "lx_token")
    async def get_access_token(self, loop: bool = False) -> str:
        """
        获取 access_token（单独限流，防止 token 过期瞬间并发刷新突刺）
        """
        url = f"{self.base_url}/api/auth-server/oauth/access-token"
        params = {
            "appId": self.app_id,
            "appSecret": self.app_secret
        }

        response = await self._client(loop).post(url, params=params)

        return LxSDK._extract_access_token(response)

    @rate_limit_wait(1, 1, "lx_token")
    async def update_access_token(self, loop: bool = False) -> str:
        """
        更新 access_token（单独限流，与 get_access_token 共享 lx_token 桶）
        """
        url = f"{self.base_url}/api/auth-server/oauth/refresh"
        params = {
            "appId": self.app_id,
            "refreshToken": self.refresh_token
        }

        response = await self._client(loop).post(url, params=params)

        return LxSDK._extract_access_token(response)

    def _format_params(self, timestamp: int, request_params: Union[None, dict] = None) -> str:
        """
        格式化 params 为字符串
        """
        if not request_params or not isinstance(request_params, dict):
            return ''
        request_params.update({
            "app_key": self.app_id,
            "access_token": self.access_token,
            "timestamp": timestamp
        })

        canonical_strs = []
        sort_keys = sorted(request_params.keys())
        for k in sort_keys:
            v = request_params[k]
            if v == "":
                continue
            elif isinstance(v, (dict, list)):
                # 如果直接使用 json, 则必须使用separators=(',',':'), 去除序列化后的空格, 否则 json中带空格就导致签名异常
                # 使用 option=orjson.OPT_SORT_KEYS 保证dict进行有序 序列化(因为最终要转换为 str进行签名计算, 需要保证有序)
                canonical_strs.append(f"{k}={orjson.dumps(v, option=orjson.OPT_SORT_KEYS).decode()}")
            else:
                canonical_strs.append(f"{k}={v}")
        return "&".join(canonical_strs)

    def get_sign(self, timestamp: int, params: dict):
        """
        获取签名
        """
        canonical_querystring = self._format_params(timestamp, params)
        md5_str = _md5_encrypt(canonical_querystring).upper()
        sign = _aes_encrypt(self.app_id, md5_str)
        return sign

    @check_token
    async def request(self, route_name: str, method: str,
                      req_params: Optional[dict] = None, req_body: Optional[dict] = None,
                      loop: bool = False):
        """
        领星通用请求（带 token 自动刷新 + 签名）
        :param route_name: 请求路径
        :param method: GET/POST/PUT,etc
        :param req_params: query参数放这里, 没有则不传
        :param req_body: 请求体参数放这里, 没有则不传
        :param loop: True 走 worker loop 独立连接池（定时任务），False 走主 loop（实时请求）
        :return:
        """
        headers = {}
        req_url = self.base_url + route_name

        req_params = req_params or {}
        gen_sign_params = copy.deepcopy(req_body) if req_body else {}
        if req_params:
            gen_sign_params.update(req_params)

        time_stamp = int(time.time())
        sign_params = {
            "app_key": self.app_id,
            "access_token": self.access_token,
            "timestamp": f'{time_stamp}',
        }
        gen_sign_params.update(sign_params)
        sign = self.get_sign(time_stamp, gen_sign_params)
        sign_params["sign"] = sign
        req_params.update(sign_params)

        # 对于带有请求体的, 需要设置默认的Content-Type
        if req_body and 'Content-Type' not in headers:
            headers['Content-Type'] = 'application/json'
        return await self._client(loop).request(method, req_url, params=req_params, headers=headers, json=req_body)


lx_sdk = LxSDK(app_id=settings.LX_APP_ID, app_secret=settings.LX_APP_SECRET)
