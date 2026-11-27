from fastapi import APIRouter, Depends, HTTPException, Body
from typing import Annotated, Any, List

from models.systems import (SystemUser, UpdateSystemUser,
                            SystemUserList, SystemUserFilter,
                            SystemPermission, SystemUserAdd, SystemUserDelete)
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
async def get_system_user(claims: Annotated[Any, Depends(require_perm("settings:profile:view"))]):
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
                             claims: Annotated[Any, Depends(require_perm("settings:profile:view"))]):
    """
    更新系统用户密码
    :param user_data: 前端发送的用户数据
    :param claims: TOKEN中携带的信息
    :return:
    """
    if "system:admin" in claims.get("perms", []):
        logger.info(
            f"{claims['sub']} 更新系统用户权限: user_id={user_data.user_id}, permission_keys={user_data.permission_keys}")
        if not user_data.user_id:
            raise HTTPException(status_code=400, detail="更新失败，管理员更改用户信息必须指定 [user_id]")
        user_cache = user_data.user_id
        # 校验目标用户存在（软删未删），防越权改不存在的用户
        target_user = await user_db.get_user_info(user_id=user_cache)
        if not target_user:
            raise HTTPException(status_code=404, detail="更新失败，目标用户不存在")
        await user_db.update_permission(user_id=user_cache, permission_keys=user_data.permission_keys)
    else:
        user_cache = claims["uid"]

    if user_data.passwd:
        logger.info(f"{claims['sub']} 更新系统用户密码: user_id={user_cache}, new_passwd={user_data.passwd}")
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
        # 无权限用户 GROUP_CONCAT 结果为 None，需判空兜底为 []
        item["permission_keys"] = (item["permission_keys"] or "").split(",") if item["permission_keys"] else []
        response_data.append(item)

    return {"code": 200, "total": total, "data": response_data}


@router.get("/permission/list",
            summary="获取系统用户权限",
            description="# 获取系统用户权限",
            response_model=SystemPermission,
            dependencies=[Depends(require_perm("system:admin"))])
async def get_system_permission():
    logger.info("获取系统用户权限")

    permission_keys = await user_db.get_permission_list()

    permission_key_list = [item["permission_key"] for item in permission_keys]

    return {"code": 200, "data": permission_key_list}


@router.post("/user/delete",
             summary="删除系统用户",
             description="# 删除系统用户", )
async def delete_system_user(user_data: Annotated[SystemUserDelete, Body(description="用户ID")],
                             claims: Annotated[Any, Depends(require_perm("system:admin"))]):
    """
    删除系统用户
    """
    if claims["uid"] in user_data.ids:
        raise HTTPException(status_code=400, detail="删除失败，不能删除当前登录用户")

    logger.info(f"{claims['sub']} 删除系统用户: user_id={user_data.ids}")

    if not user_data.ids:
        raise HTTPException(status_code=400, detail="删除失败，用户ID不能为空")

    delete_count = await user_db.delete_user(ids=user_data.ids)
    if delete_count == 0:
        raise HTTPException(status_code=404, detail="删除失败，查询用户不存在")

    return {"code": 200, "message": f"成功删除{delete_count}个用户"}


@router.post("/user/add",
             summary="添加系统用户",
             description="# 添加系统用户",
             dependencies=[Depends(require_perm("system:admin"))])
async def add_system_user(user_data: Annotated[SystemUserAdd, Body(description="系统用户添加参数")]):
    """
    添加系统用户
    :param user_data: 前端发送的用户数据
    :return:
    """
    logger.info(f"添加系统用户: {user_data}")

    add_count = await user_db.add_user_info(username=user_data.username, passwd=hash_pw(user_data.passwd),
                                            permission_keys=user_data.permission_keys)

    if add_count == 0:
        raise HTTPException(status_code=400, detail="添加失败，用户已存在")

    return {"code": 200, "message": f"用户[{user_data.username}]添加成功"}
