from clients.dhl import create_dhl_return, update_dhl_return_batch

from fastapi import APIRouter, Depends, Path, Body, Response
from typing import Annotated, Any, Dict, List

from models.return_labels import ReturnLabels, ReturnLabelsBatch, ReturnBatchUpdate, ReturnLabelBatchDownload
from core.security import require_perm
from core.logger import get_logger
from services.return_download import download_dhl_return

logger = get_logger(__name__)

router = APIRouter(prefix="/returns", tags=["returns_labels"])


@router.post("/{order_id}/return",
             summary="创建退货单",
             description="# 根据订单数据库ID，创建退货单，并返回结果给前端",
             response_model=ReturnLabels)
async def create_return_shipment(order_id: Annotated[str, Path(description="订单数据库ID")],
                                 claims: Annotated[Dict[str, Any],
                                 Depends(require_perm("return:create"))]):
    logger.info(f"创建退货单: order_id={order_id}, operator={claims['sub']}")
    return await create_dhl_return(order_id, claims['sub'])


@router.post("/orders/batch",
             summary="批量创建退货单",
             description="# 根据订单数据库ID列表，创建退货单，并返回结果给前端",
             response_model=ReturnLabelsBatch)
async def create_return_shipments(order_ids: Annotated[ReturnBatchUpdate, Body(description="订单数据库ID列表")],
                                  claims: Annotated[Dict[str, Any],
                                  Depends(require_perm("return:create"))]):
    logger.info(f"创建退货单: operator={claims['sub']}, 订单数={len(order_ids.order_ids)}")
    return await update_dhl_return_batch(order_ids.order_ids, claims['sub'])


@router.post("/{order_id}/download",
             summary="下载退货单",
             description="# 根据订单数据库ID，下载退货单，并返回结果给前端",)
async def download_return_label(order_id: Annotated[str, Path(description="订单数据库ID")],
                                claims: Annotated[Dict[str, Any],
                                Depends(require_perm("qr:download"))]):
    logger.info(f"下载退货单: order_id={order_id}, operator={claims['sub']}")
    zip_file_bytes = await download_dhl_return(order_id, claims['sub'])

    return Response(content=zip_file_bytes,
                    media_type="application/zip",
                    headers={
                        "Content-Disposition": f"attachment; filename={order_id}_return_labels.zip"})


@router.post("/download/batch",
             summary="批量下载退货单",
             description="# 根据订单数据库ID列表，下载退货单，并返回结果给前端",)
async def download_return_label_batch(order_ids: Annotated[ReturnLabelBatchDownload, Body(description="订单数据库ID")],
                                      claims: Annotated[Dict[str, Any],
                                      Depends(require_perm("qr:download"))]):
    logger.info(f"下载退货单: order_ids={order_ids.order_ids}, operator={claims['sub']}")
    zip_file_bytes = await download_dhl_return(order_ids.order_ids, claims['sub'])

    return Response(content=zip_file_bytes,
                    media_type="application/zip",
                    headers={
                        "Content-Disposition": f"attachment; filename=batch_return_labels.zip"})
