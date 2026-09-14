from fastapi import APIRouter, Depends
from typing import Annotated, Any

from models.menus import Menus
from core.security import get_claims
from core.logger import get_logger

from system.system_menus import get_menus

logger = get_logger(__name__)

router = APIRouter(prefix="/menus", tags=["systems"])


@router.get("/list",
            summary="获取菜单列表",
            description="# 获取菜单列表",
            response_model=Menus)
async def get_menus_list(claims: Annotated[Any, Depends(get_claims)]):
    logger.info(f"获取菜单列表: user={claims['sub']}")
    return await get_menus(claims)
