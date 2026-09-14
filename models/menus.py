from typing import List, Optional
from pydantic import BaseModel, Field


class MenuMeta(BaseModel):
    title: str = Field(default="", description="菜单标题")
    icon: str = Field(default="", description="菜单图标")


class MenuItem(BaseModel):
    id: int = Field(description="菜单ID")
    parentId: int = Field(default=0, description="父级菜单ID")
    name: str = Field(description="路由/组件名")
    path: str = Field(description="菜单路径")
    component: Optional[str] = Field(default=None, description="页面组件路径（仅叶子节点有）")
    redirect: Optional[str] = Field(default=None, description="目录重定向地址")
    meta: MenuMeta = Field(description="菜单展示信息")
    sort: int = Field(default=0, description="菜单排序")
    hidden: bool = Field(default=False, description="菜单是否隐藏")
    children: Optional[List["MenuItem"]] = Field(default=[], description="子菜单，仅目录节点存在")


class Menus(BaseModel):
    code: int = Field(default=200, description="状态码")
    data: List[MenuItem] = Field(default=[], description="菜单数据（顶层数组）")


MenuItem.model_rebuild()
