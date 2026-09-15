from fastapi import APIRouter, Depends, HTTPException, Body
from typing import Annotated, Any

from models.systems import SystemUser, UpdateSystemUser, SystemUserList, SystemUserFilter
from core.security import require_perm
from core.logger import get_logger
from core.security import hash_pw, verify_pw
from clients.user_db import user_db

logger = get_logger(__name__)

router = APIRouter(prefix="/system", tags=["systems"])


@router.get("/user",
            summary="获取系统用户信息",
            description="# 获取系统用户信息",
            response_model=SystemUser)
async def get_system_user(claims: Annotated[Any, Depends(require_perm("system:setting"))]):
    logger.info(f"获取系统用户: user={claims['sub']}")

    return {
        "code": 200,
        "id": claims["uid"],
        "user": claims["sub"],
        "passwd": "*" * 10
    }


@router.post("/user/update",
             summary="更新系统用户密码",
             description="# 更新系统用户密码")
async def update_system_user(user_data: UpdateSystemUser,
                             claims: Annotated[Any, Depends(require_perm("system:setting"))]):
    """
    更新系统用户密码
    :param user_data: 前端发送的用户数据
    :param claims: TOKEN中携带的信息
    :return:
    """
    logger.info(f"更新系统用户: user={claims['sub']}")

    if not user_data.passwd:
        raise HTTPException(status_code=400, detail="更新失败，传入密码为空")

    if "system:admin" in claims.get("perms", []):
        if not user_data.user_id:
            raise HTTPException(status_code=400, detail="更新失败，管理员更改密码必须指定 [user_id]")
        user_cache = user_data.user_id
    else:
        user_cache = claims["uid"]

    sql_info = await user_db.get_user_info(user_id=user_cache)

    if not sql_info:
        raise HTTPException(status_code=404, detail="更新失败，查询用户不存在")

    if verify_pw(user_data.passwd, sql_info["passwd"]):
        raise HTTPException(status_code=400, detail="更新失败，新密码不能与旧密码相同")

    hash_passwd = hash_pw(user_data.passwd)

    user_count = await user_db.update_user(user_id=user_cache, passwd=hash_passwd)

    if user_count == 0:
        raise HTTPException(status_code=404, detail="更新失败，查询用户不存在")

    return {"code": 200, "message": "更新成功"}


@router.post("/user/list",
             summary="获取系统用户列表",
             description="# 获取系统用户列表",
             dependencies=[Depends(require_perm("system:admin"))],
             response_model=SystemUserList)
async def get_system_user_list(user_filter: Annotated[SystemUserFilter, Body(description="系统用户过滤参数")]):
    logger.info(f"获取系统用户列表: {user_filter}")

    response_data = []

    result, total = await user_db.get_user_list(user_filter.model_dump())

    for item in result:
        item["permission_keys"] = item["permission_keys"].split(",")
        response_data.append(item)

    return {"code": 200, "total": total, "data": response_data}
