from fastapi import HTTPException
from typing import Optional, List

from clients.dhl_db import dhl_db
from core.logger import get_logger
from core.download_zip import create_zip

logger = get_logger(__name__)


async def download_dhl_return(order_ids: Optional[List[str | int] | str], username):
    logger.info(f"用户{username}申请下载DHL退货单: {order_ids}")
    sql_info = await dhl_db.get_return_label_info(order_ids, loop=False)
    if not sql_info:
        logger.error(f"用户{username}申请下载DHL退货单，但未找到相关文件: {order_ids}")
        raise HTTPException(status_code=404, detail="未找到相关文件")
    file_names = []
    base64_files = []
    for info in sql_info:
        base64_files.append(info['label_base64'])
        file_names.append(f"{info['platform_order_id']}_{info['tracking_no']}_label.pdf")
        base64_files.append(info['qr_label_base64'])
        file_names.append(f"{info['platform_order_id']}_{info['tracking_no']}_qr.png")

    if base64_files:
        zip_bytes = await create_zip(base64_files, file_names)
        logger.info(f"用户{username}申请下载DHL退货单成功: {order_ids}")
        if not zip_bytes:
            logger.error(f"用户{username}申请下载DHL退货单，但未找到相关文件: {order_ids}")
            raise HTTPException(status_code=404, detail="未找到相关文件")
        return zip_bytes
    else:
        logger.error(f"用户{username}申请下载DHL退货单，但未找到相关文件: {order_ids}")
        raise HTTPException(status_code=404, detail="未找到相关文件")
