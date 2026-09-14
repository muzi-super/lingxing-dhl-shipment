from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class OrderFilter(BaseModel):
    order_status: Optional[str] = Field(default=None,
                                        description="订单状态筛选条件，状态: S01-新建，S02-获取面单，S03-已获取面单，S04获取退货单，S05已获取退货单，S06"
                                                    "完成，S09失败")
    order_time: Optional[str] = Field(default=None,
                                      description="订单订购开始时间筛选条件，结束时间默认当前，格式: 2023-01-01 00:00:00")
    order_no: Optional[str] = Field(default=None, description="订单编号筛选条件")
    platform_order_id: Optional[str] = Field(default=None, description="平台订单编号筛选条件")
    store_name: Optional[str] = Field(default=None, description="店铺名称筛选条件")
    page_no: int = Field(default=1, description="页码")
    page_size: int = Field(default=20, description="每页数量")


class OrderDetail(BaseModel):
    """单条订单数据（对应 ship_orders 表一行）"""
    id: int = Field(description="主键ID")
    order_no: Optional[str] = Field(default=None, description="系统单号")
    store_name: Optional[str] = Field(default=None, description="店铺名称")
    platform: Optional[str] = Field(default=None, description="来源平台码")
    platform_order_id: Optional[str] = Field(default=None, description="平台单号")
    order_status: Optional[str] = Field(default=None, description="订单状态")
    ship_date: Optional[datetime] = Field(default=None, description="发货日期")
    seller_name: Optional[str] = Field(default=None, description="卖家名称")
    seller_street: Optional[str] = Field(default=None, description="卖家街道")
    seller_house: Optional[str] = Field(default=None, description="卖家门牌号")
    seller_postal: Optional[str] = Field(default=None, description="卖家邮政码")
    seller_city: Optional[str] = Field(default=None, description="卖家城市")
    seller_country: Optional[str] = Field(default=None, description="卖家国家")
    seller_contact: Optional[str] = Field(default=None, description="卖家联系人")
    seller_email: Optional[str] = Field(default=None, description="卖家邮箱")
    receiver_name: Optional[str] = Field(default=None, description="收件人姓名")
    receiver_mobile: Optional[str] = Field(default=None, description="收件人手机")
    receiver_email: Optional[str] = Field(default=None, description="收件人邮箱")
    receiver_country_code: Optional[str] = Field(default=None, description="收件人国家码")
    receiver_city: Optional[str] = Field(default=None, description="收件人城市")
    receiver_state_or_region: Optional[str] = Field(default=None, description="收件人州/省")
    receiver_address_line1: Optional[str] = Field(default=None, description="收件地址1")
    receiver_address_line2: Optional[str] = Field(default=None, description="收件地址2")
    receiver_address_line3: Optional[str] = Field(default=None, description="收件地址3")
    receiver_district: Optional[str] = Field(default=None, description="收件人区")
    postal_code: Optional[str] = Field(default=None, description="邮编")
    doorplate_no: Optional[str] = Field(default=None, description="门牌号")
    company_name: Optional[str] = Field(default=None, description="公司名称")
    address_type: Optional[str] = Field(default=None, description="地址类型")
    pkg_dim_height: Optional[float] = Field(default=None, description="包装高度(cm)")
    pkg_dim_length: Optional[float] = Field(default=None, description="包装长度(cm)")
    pkg_dim_width: Optional[float] = Field(default=None, description="包装宽度(cm)")
    pkg_weight_value: Optional[float] = Field(default=None, description="包装重量(g)")
    error_message: Optional[str] = Field(default=None, description="错误信息")
    created_by: Optional[str] = Field(default=None, description="创建人")
    created_at: Optional[datetime] = Field(default=None, description="创建时间")
    updated_by: Optional[str] = Field(default=None, description="更新人")
    updated_at: Optional[datetime] = Field(default=None, description="更新时间")


class OrderList(BaseModel):
    code: Optional[int] = Field(default=200, description="状态码")
    total: Optional[int] = Field(default=0, description="订单总数")
    data: List[OrderDetail] = Field(description="订单数据列表")
