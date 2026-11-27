from typing import Optional
from datetime import datetime
from pydantic import BaseModel, Field


class SystemUser(BaseModel):
    code: int = Field(default=200, description="状态码")
    id: int = Field(description="用户ID")
    user: str = Field(description="用户名称")
    passwd: str = Field(default="**********", description="密码")


class UpdateSystemUser(BaseModel):
    user_id: Optional[int] = Field(default=None, description="用户ID")
    passwd: Optional[str] = Field(default=None, description="密码")
    permission_keys: Optional[list] = Field(default=[], description="权限键列表")


class SystemUserFilter(BaseModel):
    username: Optional[str] = Field(default=None, description="用户名称")
    page_no: int = Field(default=1, description="页码")
    page_size: int = Field(default=10, description="每页数量")


class SystemUserItem(BaseModel):
    id: int = Field(description="用户ID")
    username: str = Field(description="用户名称")
    passwd: Optional[str] = Field(default="*" * 10, description="密码")
    permission_keys: Optional[list] = Field(default=[], description="权限键列表")
    created_at: Optional[datetime] = Field(default=None, description="创建时间")
    updated_at: Optional[datetime] = Field(default=None, description="更新时间")


class SystemUserList(BaseModel):
    code: int = Field(default=200, description="状态码")
    total: int = Field(description="用户总数")
    data: list[SystemUserItem] = Field(description="用户列表")


class SystemPermission(BaseModel):
    code: int = Field(default=200, description="状态码")
    data: list[str] = Field(description="权限键列表")


class SystemUserDelete(BaseModel):
    ids: list[int] = Field(description="用户ID列表")


class SystemUserAdd(BaseModel):
    username: str = Field(description="用户名称")
    passwd: str = Field(description="密码")
    permission_keys: list[str] = Field(description="权限键列表")
