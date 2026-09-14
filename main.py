from contextlib import asynccontextmanager

from core.config import settings
from core.logger import get_logger

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware

from services.order_sync import sync_orders
from services.return_shipment import create_dhl_return_batch
from tasks.scheduler import CronScheduler

from models.exc_handler import validation_exception_handler

from core.db_client import db
from core.http_client import http_client
from core.worker_loop import worker_loop

from routers.orders import router as order_router
from routers.returns_labels import router as return_router
from routers.auth import router as auth_router
from routers.systems import router as system_router
from routers.system_user import router as system_router_user

# 测试
# from test_api.test01 import router as test_router

logger = get_logger(__name__)
logger.info("Starting up...")

# 全局唯一的定时调度器（时区按上海，避免 APScheduler 默认 UTC 差 8 小时）
scheduler = CronScheduler(timezone="Asia/Shanghai")


@asynccontextmanager
async def lifespan(app_lifespan: FastAPI):
    # ── 启动阶段：先启动常驻 worker loop（会在其内部初始化 worker_db 引擎），
    #     再注册定时任务并启动调度器 ──
    worker_loop.start()
    # "0 2 * * *" = 每天凌晨 02:00 执行一次订单同步
    scheduler.add(settings.ORDER_SYNC_CRON, sync_orders, job_id="sync_orders")
    scheduler.add(settings.DHL_SYNC_CRON, create_dhl_return_batch, job_id="create_dhl_return_batch")
    scheduler.start()
    logger.info(
        f"定时调度器已启动，已注册任务: "
        f"领星订单同步任务 - sync_orders({settings.ORDER_SYNC_CRON}), "
        f"DHL退货订单批量创建任务 - create_dhl_return_batch({settings.DHL_SYNC_CRON})"
    )

    yield  # ← 应用在这里正常运行

    # ── 关闭阶段：停止调度器，等待正在执行的任务结束 ──
    scheduler.shutdown(wait=True)
    logger.info("定时调度器已关闭")

    # ── 停止常驻 worker loop（内部会释放 worker_db 引擎）──
    worker_loop.stop()

    # ── 释放异步资源：HTTP 连接池 + 网站 DB 连接池 ──
    await http_client.aclose()
    await db.dispose()
    logger.info("异步资源已释放")


app = FastAPI(
    version=settings.APP_VERSION,
    title=settings.APP_NAME,
    description=settings.APP_DESCRIPTION,
    lifespan=lifespan,
    docs_url=settings.API_PREFIX + "/docs",  # Docs文档地址
    redoc_url=settings.API_PREFIX + "/redoc",  # ReDoc地址
    openapi_url=settings.API_PREFIX + "/openapi.json",  # OpenAPI地址
    # 屏蔽文档地址
    # docs_url=None,
    # redoc_url=None,
    # openapi_url=None,
)

# app.include_router(test_router, prefix=settings.API_PREFIX, tags=["test"])

app.include_router(order_router, prefix=settings.API_PREFIX, tags=["orders"])
app.include_router(return_router, prefix=settings.API_PREFIX, tags=["returns_labels"])
app.include_router(auth_router, prefix=settings.API_PREFIX, tags=["auth"])
app.include_router(system_router, prefix=settings.API_PREFIX, tags=["systems"])
app.include_router(system_router_user, prefix=settings.API_PREFIX, tags=["systems"])


app.add_exception_handler(RequestValidationError, validation_exception_handler)

# 跨域配置
# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=[o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()],
#     allow_credentials=True,
#     allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],  # 生产只放开实际用到的方法
#     allow_headers=["Authorization", "Content-Type"],  # 生产只放开实际用到的请求头
# )
