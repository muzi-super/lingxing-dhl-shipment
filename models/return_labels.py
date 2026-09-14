from typing import List, Optional

from pydantic import BaseModel, Field


class ReturnLabels(BaseModel):
    code: Optional[int] = Field(default=200, description="状态码")
    created_count: Optional[int] = Field(default=0, description="退货单创建数量")


class ReturnBatchUpdate(BaseModel):
    order_ids: List[int | str] = Field(min_length=1, description="订单数据库ID列表（非空）")


class ReturnLabelsBatch(BaseModel):
    code: Optional[int] = Field(default=200, description="状态码")
    total: Optional[int] = Field(default=0, description="退货单创建数量")
    success: Optional[int] = Field(default=0, description="退货单成功数量")
    failed: Optional[int] = Field(default=0, description="退货单失败数量")
    errors: Optional[List[str]] = Field(default=[], description="错误信息")


class ReturnLabelBatchDownload(BaseModel):
    order_ids: List[int | str] = Field(min_length=1, description="订单数据库ID列表（非空）")
