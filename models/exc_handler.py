from fastapi import Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

from core.logger import get_logger

logger = get_logger(__name__)


async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """
    覆盖请求校验异常处理器, 对请求参数校验失败进行处理
    :param request:
    :param exc:
    :return:
    """
    logger.warning(f"{request.url.path}, {exc.errors()}")
    return JSONResponse(
        status_code=422,
        content={"status_code": 422, "message": "Unprocessable entity", "details": exc.errors()},
    )
