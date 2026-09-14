import functools
import time

from core.config import settings
from core.logger import get_logger
from core.rate_limit import rate_limit_wait
from core.http_client import http_client
from core.token_store import token_store
from core.worker_loop import worker_loop

logger = get_logger(__name__)


def check_dhl_token(func):
    """
    检查 token 装饰器：每次请求前校验 DHL token，过期则重新获取。
    DHL 无 refresh_token，过期（或即将过期）直接重新获取。
    与领星 check_token 对称，挂在 SDK 方法上，保证所有出站请求前 token 有效。
    """

    @functools.wraps(func)
    async def wrapper(self, *args, **kwargs):
        loop = kwargs.get("loop", False)
        if token_store.is_expired("dhl", buffer_sec=300):
            try:
                await self.get_access_token(loop=loop)
            except Exception as e:
                logger.error(f"DHL 访问令牌获取失败, 重试一次: {e}")
                try:
                    await self.get_access_token(loop=loop)
                except Exception as e2:
                    logger.error(f"DHL 访问令牌重试仍失败: {e2}")
                    raise
        return await func(self, *args, **kwargs)

    return wrapper


class DhlSDK:
    def __init__(self):
        self.api_key = settings.DHL_API_KEY
        self.api_secret = settings.DHL_API_SECRET
        self.api_url = settings.DHL_API_URL

    def client(self, loop: bool = False):
        """按 loop 选择 HTTP 客户端：定时任务(worker loop)用独立连接池，实时请求(主 loop)用全局池。"""
        return worker_loop.http_client if loop else http_client

    @property
    def access_token(self):
        t = token_store.get("dhl")
        return t["access_token"] if t else None

    @rate_limit_wait(1, 1, "dhl_token")
    async def get_access_token(self, loop=False):
        """
        获取DHL的访问token（单独限流，防止 token 过期瞬间并发刷新突刺）
        :return:
        """
        req_data = {
            "grant_type": "password",
            "username": settings.DHL_USERNAME,
            # 替换为实际的用户名，sandbox 固定测试密码  user-valid, 业务账号: 2222222222_customer
            "password": settings.DHL_PASSWORD,
            # 替换为实际的密码，sandbox 固定测试密码 SandboxPasswort2023!, 业务账号密码: uBQbZ62!ZiBiVVbhc
            "client_id": self.api_key,  # 替换为实际的 API 用户ID
            "client_secret": self.api_secret,  # 替换为实际的 API 密钥
        }

        r = await self.client(loop).post(
            f"{self.api_url}/parcel/de/account/auth/ropc/v1/token", data=req_data, )

        logger.info(f"dhl-get-token-request -> {r.request.method} {r.request.url} | data={r.request.content}")
        logger.info(f"dhl-get-token-status_code -> {r.text}")
        r.raise_for_status()
        token_store.set(
            "dhl",
            access_token=r.json()["access_token"],
            expires_in=r.json()["expires_in"],
            obtained_at=time.time(),
        )

        return self.access_token

    @check_dhl_token
    async def get_locations(self, loop: bool = False) -> dict:
        """
        获取DHL的退货地点信息
            创建退货订单的参数receiverId需要从该接口获取receiverId
        """
        r = await self.client(loop).get(
            f"{self.api_url}/parcel/de/shipping/returns/v1/locations",
            headers={
                "Authorization": f"Bearer {self.access_token}",  # 替换为实际的访问令牌
                # "dhl-api-key": API_KEY,  # 替换为实际的 API 密钥
                "Content-Type": "application/json",  # 替换为实际的 Content-Type
                "Accept-Language": "de-DE",
                # 替换为实际的 Accept-Language,值：en-US、de-DE，说明：English (en-US) and german (de-DE)
            }
        )
        logger.info(f"dhl-get-locations-request -> {r.request.method} {r.request.url} | data={r.request.content}")
        logger.info(f"dhl-get-locations-response -> {r.text}")

        return r.json()

    @check_dhl_token
    async def create_shipment(self, order: list, loop: bool = False) -> dict:
        """
        创建DHL发货订单
            url参数：?validate=True 相当于一个 "草稿预览" 功能——让你在不产生实际运单的情况下，提前知道请求数据有没有问题。调试阶段可以用来排查地址、字段等问题，但要获取面单就必须去掉这个参数。
        """
        r = await self.client(loop).post(
            f"{self.api_url}/parcel/de/shipping/v2/orders",
            headers={
                "Authorization": f"Bearer {self.access_token}",  # 替换为实际的访问令牌
                # "dhl-api-key": API_KEY,  # 替换为实际的 API 密钥
                "Content-Type": "application/json",  # 替换为实际的 Content-Type
                "Accept-Language": "de-DE",
                # 替换为实际的 Accept-Language,值：en-US、de-DE，说明：English (en-US) and german (de-DE)
            },
            json={
                "profile": "STANDARD_GRUPPENPROFIL",
                "shipments": order
            },
        )
        logger.info(f"dhl-create-shipment-request -> {r.request.method} {r.request.url} | data={r.request.content}")
        logger.info(f"dhl-create-shipment-response -> {r.text}")

        r.raise_for_status()

        return r.json()

    @check_dhl_token
    async def create_return(self, body, loop: bool = False):
        """
        创建DHL退货订单
            ?labelType=SHIPMENT_LABEL  # PDF 纸质退货标签（可打印贴在包裹上）
                labelType 取值：SHIPMENT_LABEL（PDF 标签） / QR_CODE（二维码） / BOTH（两者都要，你代码里用的就是 BOTH）
            :param body:
            :param loop: True 时走 worker loop 独立连接池（定时任务场景），False 走主 loop（实时请求）
        """
        r = await self.client(loop).post(
            f"{self.api_url}/parcel/de/shipping/returns/v1/orders?labelType=BOTH",
            headers={
                "Authorization": f"Bearer {self.access_token}",
                # "dhl-api-key": API_KEY,
                "Content-Type": "application/json",
                "Accept-Language": "de"},
            json=body)
        logger.info(f"dhl-create-return-request -> {r.request.method} {r.request.url} | data={r.request.content}")
        logger.info(f"dhl-create-return-response -> {r.text}")

        r.raise_for_status()

        return r.json()


# 全项目唯一的 DHL SDK 单例（与 lx_sdk 风格一致）
dh_client = DhlSDK()
