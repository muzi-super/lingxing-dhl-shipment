from typing import Dict, Any, List
import time
import threading

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from core.db_client import db
from core.config import settings
from core.logger import get_logger
from core.security import (
    verify_pw,
    create_access_token,
    create_refresh_token,
    decode_token,
)

logger = get_logger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])

# ===== 登录限流：按 (ip, username) 计数，防爆破 =====
_LOGIN_FAILS: Dict[tuple, List[float]] = {}   # {(ip, username): [失败时间戳...]}
_LOGIN_LOCK = threading.Lock()

SELECT_USER_SQL = """
SELECT id, username, passwd
FROM users
WHERE username = :username AND is_delete = 0
"""

SELECT_PERMS_SQL = """
SELECT permission_key
FROM user_permissions
WHERE user_id = :uid AND granted = 1
"""


class TokenResponse(BaseModel):
    code: int = Field(default=200, description="状态码")
    access_token: str = Field(description="访问令牌")
    refresh_token: str = Field(description="刷新令牌")
    token_type: str = Field(default="bearer", description="令牌类型")
    perms: List[str] = Field(default=[], description="权限key列表(前端按钮级显隐用)")


class LoginRequest(BaseModel):
    username: str = Field(description="登录用户名")
    password: str = Field(description="登录密码(明文，仅传输用，不落库)")


class RefreshRequest(BaseModel):
    refresh_token: str = Field(description="刷新令牌")


@router.post("/login",
             response_model=TokenResponse,
             summary="用户登录",
             description="# 用户登录接口")
async def login(body: LoginRequest, request: Request) -> Dict[str, Any]:
    ip = request.client.host if request.client else "unknown"
    key = (ip, body.username)

    # 锁定检查：连续失败超阈值且仍在锁定期内 → 429
    with _LOGIN_LOCK:
        fails = _LOGIN_FAILS.get(key, [])
        if len(fails) >= settings.LOGIN_MAX_FAILS and time.time() - fails[-1] < settings.LOGIN_LOCKOUT_SECONDS:
            raise HTTPException(status_code=429, detail="尝试次数过多，请稍后再试")

    user = await db.query_one(SELECT_USER_SQL, {"username": body.username})
    if not user or not verify_pw(body.password, user["passwd"]):
        # 记录失败时间（清理锁定窗口外的旧记录）
        with _LOGIN_LOCK:
            now = time.time()
            fails = [t for t in _LOGIN_FAILS.get(key, []) if now - t < settings.LOGIN_LOCKOUT_SECONDS]
            fails.append(now)
            _LOGIN_FAILS[key] = fails
        logger.info(f"登录失败: username={body.username}")
        raise HTTPException(status_code=401, detail="invalid credentials")

    # 登录成功：清除该 key 的失败记录
    with _LOGIN_LOCK:
        _LOGIN_FAILS.pop(key, None)

    perms_rows: List[Dict[str, Any]] = await db.query(SELECT_PERMS_SQL, {"uid": user["id"]})
    perms: List[str] = [r["permission_key"] for r in perms_rows]

    access_token = create_access_token(sub=user["username"], uid=user["id"], perms=perms)
    refresh_token = create_refresh_token(sub=user["username"], uid=user["id"])

    logger.info(f"登录成功: username={body.username}")
    return {
        "code": 200,
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "perms": perms,
    }


@router.post("/refresh",
             response_model=TokenResponse,
             summary="刷新令牌",
             description="# 刷新令牌接口")
async def refresh(body: RefreshRequest) -> Dict[str, Any]:
    payload = decode_token(body.refresh_token)
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="invalid token type")

    username: str = payload["sub"]
    uid: int = payload["uid"]

    user = await db.query_one(SELECT_USER_SQL, {"username": username})
    if not user:
        raise HTTPException(status_code=401, detail="user not found")

    perms_rows: List[Dict[str, Any]] = await db.query(SELECT_PERMS_SQL, {"uid": uid})
    perms: List[str] = [r["permission_key"] for r in perms_rows]

    access_token = create_access_token(sub=username, uid=uid, perms=perms)
    refresh_token = create_refresh_token(sub=username, uid=uid)

    return {
        "code": 200,
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "perms": perms,
    }
