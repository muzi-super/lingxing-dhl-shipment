import bcrypt
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Any

from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError

from core.config import settings
from core.logger import get_logger

logger = get_logger(__name__)

# HTTPBearer(auto_error=True)：请求未携带 Bearer token 时，
# FastAPI 直接返回 403，不再进入后续依赖。该实例作为可复用的 Security 依赖。
# HTTPBearer(auto_error=False)：不携带/格式错误的 Authorization 头时，
# 交给 get_claims 手动抛 401，与"token 无效/过期"保持同一状态码。
bearer = HTTPBearer(auto_error=False)


# ===========================================================================
# 1. 密码处理
def hash_pw(passwd: str) -> str:
    """
    明文密码 -> bcrypt 哈希字符串（自带 salt，结果形如 $2b$12$...）。
    存储到 DB ，不存明文。
    """
    return bcrypt.hashpw(passwd.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_pw(plain: str, hashed: str) -> bool:
    """
    校验明文与存储的哈希是否匹配。
    bcrypt.checkpw 使用恒定时间比较，可抵御时序攻击（timing attack）。
    """
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))


# ===========================================================================
# 2. JWT 处理
def create_access_token(sub: str, uid: int, perms: List[str]) -> str:
    """
    创建访问令牌（Access Token）
    短期，默认见 settings.ACCESS_TOKEN_EXPIRE_MINUTES
    :param sub:   subject，通常放登录名 / 用户名
    :param uid:   用户 id，业务层可直接取用，避免再次查库
    :param perms: 该用户的 permission_key 列表 —— 行级权限的核心载荷
    """
    utc_now = datetime.now(timezone.utc)
    expire = utc_now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload: Dict[str, Any] = {
        "iss": settings.APP_NAME,  # issuer 签发者, RFC 7519 标准: 标准注册声明
        "sub": sub,  # subject 用户名, RFC 7519 标准: 标准注册声明
        "uid": uid,  # 用户 id, RFC 7519 标准: 自定义声明
        "perms": perms,  # 行级权限, RFC 7519 标准: 自定义声明
        "iat": utc_now,  # issued at 签发时间, RFC 7519 标准: 标准注册声明
        "exp": expire,  # 过期时间, RFC 7519 标准: 标准注册声明
        "type": "access",   # token 类型：access, RFC 7519 标准: 自定义声明
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(sub: str, uid: int) -> str:
    """
    创建刷新令牌（Refresh Token）
    长期，默认见 settings.REFRESH_TOKEN_EXPIRE_DAYS
    客户端用它换新的 access token
    """
    utc_now = datetime.now(timezone.utc)
    expire = utc_now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    payload: Dict[str, Any] = {
        "sub": sub,  # subject，通常放登录名 / 用户名
        "uid": uid,  # 用户 id，业务层可直接取用，避免再次查库
        "exp": expire,
        "type": "refresh",
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


# ===========================================================================
# 3. JWT 解析 / FastAPI 依赖注入
def decode_token(token: str) -> Dict[str, Any]:
    """
    解析 JWT 令牌，返回 payload
        过期 (exp 超期) / 签名错误 (secret 不符) / 被篡改 都会触发 JWTError，统一抛 401。
    :param token:
    :return:
    """
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        return payload
    except JWTError:
        raise HTTPException(status_code=401, detail="invalid or expired token")


def get_claims(credentials: HTTPAuthorizationCredentials = Depends(bearer)) -> Dict[str, Any]:
    """
    从请求头取 Bearer token -> 解码 -> 确认是 access 类型
    :return: 已解码的 JWT payload
    """
    if credentials is None:
        raise HTTPException(status_code=401, detail="not authenticated")
    payload = decode_token(credentials.credentials)
    if payload.get("type") != "access":
        raise HTTPException(status_code=401, detail="invalid token type")
    return payload


def get_current_user(claims: Dict[str, Any] = Depends(get_claims)) -> str:
    """
    返回当前登录用户的 sub（登录名）
    路由里这样用：
        @app.get("/me")
        def me(user: str = Depends(get_current_user)):
    """
    return claims["sub"]


def require_perm(permission_key: str):
    """
    依赖注入，权限检查
    """

    def checker(claims: Dict[str, Any] = Depends(get_claims)) -> Dict[str, Any]:
        """
        权限检查
        :param claims: JWT payload
        :return: JWT payload
        用法一（整路由拦截）：
            @app.get("/ship", dependencies=[Depends(require_perm("shipment:ship"))])
            def ship():

        用法二（需要 claims 继续用）：
            def handler(claims=Depends(require_perm("shipment:ship"))):

        用户 JWT 的 perms 里没有该 key -> 记 warning 日志并返回 403。
        permission_key 缺失时不会进到下一步，天然实现「白名单式」权限控制。
        """
        if permission_key not in claims.get("perms", []):
            logger.warning(f"权限拒绝: user={claims.get('sub')}, required={permission_key}")
            raise HTTPException(status_code=403, detail=f"missing permission: {permission_key}")
        return claims

    return checker
