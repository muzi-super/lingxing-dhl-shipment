from core.logger import get_logger
from fastapi import APIRouter, Body, Depends
from typing import Annotated

from clients.lx_db import lx_db
from models.order import OrderFilter, OrderList
from core.security import require_perm

logger = get_logger(__name__)

router = APIRouter(prefix="/orders", tags=["orders"])


@router.post("/list",
             response_model=OrderList,
             summary="查询订单列表",
             description="# 根据请求参数，查询订单列表，并返回结果给前端",
             dependencies=[Depends(require_perm("order:view"))])
async def list_orders(order_filter: Annotated[OrderFilter, Body(description="订单过滤参数")]):
    """
    # 根据请求参数，查询订单列表，并返回结果给前端
    :return:
    """
    total, result = await lx_db.select_order(filters=order_filter.model_dump())
    return {"code": 200, "total": total, "data": result}
