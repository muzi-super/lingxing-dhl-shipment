from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import model_validator


class Settings(BaseSettings):
    """
    Application settings，配置读取.env文件

    pydantic-settings 读取配置的优先级是
        系统环境变量（最高优先级）
        .env 文件（需要显式配置 env_file）
        类中的默认值（最低优先级）
    """
    model_config = SettingsConfigDict(env_file=".env",
                                      env_file_encoding="utf-8",
                                      env_prefix="TEST_",
                                      case_sensitive=True,
                                      extra="ignore", )

    # 应用配置
    APP_NAME: str = "**** · 多平台订单履约系统"
    APP_DESCRIPTION: str = "**** · 多平台订单履约系统-后端API"
    APP_VERSION: str = "0.0.1-beta"

    # 数据库配置
    DB_HOST: str = "localhost"
    DB_PORT: int = 3306
    DB_USER: str = "Your_DB_USER"
    DB_PASSWORD: str = "Your_DB_PASSWORD"
    DB_NAME: str = "Your_DB_NAME"
    API_PREFIX: str = "/api/v1"
    POOL_SIZE: int = 10  # 常驻连接
    MAX_OVERFLOW: int = 20  # 峰值额外（上限 30）
    POOL_RECYCLE: int = 3600  # 1h 回收，防 MySQL 8h 断连
    POOL_PRE_PING: bool = True  # 取连前探活，死连自动重连
    FUTURE: bool = True

    # 领星配置
    LX_APP_ID: str = "Your_LX_APPID"
    LX_APP_SECRET: str = "Your_LX_APPSECRET"

    # 日志配置
    LOG_LEVEL: str = "INFO"  # 日志级别
    LOG_DIR: str = "logs"  # 日志目录
    LOG_FILE: str = "app.log"  # 日志文件
    LOG_WHEN: str = "MIDNIGHT"  # 日志保存时间
    LOG_BACKUP_COUNT: int = 7  # 日志保存数量
    LOG_ENCODING: str = "utf-8"
    LOG_FORMAT: str = "%(asctime)s.%(msecs)03d | %(levelname)-8s | PID:%(process)d TID:%(thread)d[%(name)s:%(lineno)d] | %(message)s"
    LOG_DATE_FORMAT: str = "%Y-%m-%d %H:%M:%S"

    # 订单同步间隔
    ORDER_SYNC_CRON: str = "*/30 * * * *"
    # DHL 创建退货单间隔
    DHL_SYNC_CRON: str = "*/30 * * * *"

    # DHL 配置
    DHL_API_KEY: str = "Your_DHL_API_KEY"
    DHL_API_SECRET: str = "Your_DHL_API_SECRET"
    DHL_USERNAME: str = "Your_DHL_USERNAME"
    DHL_PASSWORD: str = "Your_DHL_PASSWORD"
    DHL_API_URL: str = "https://api.dhl.com"
    DHL_PRODUCT: str = "V01PAK"

    # 数据同步查询配置, 数据库查询分块大小
    DB_IN_CHUNK_SIZE: int = 500

    # JWT 鉴权配置
    JWT_SECRET: str = "CHANGE_ME_TO_A_RANDOM_SECRET"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # 登录限流配置
    LOGIN_MAX_FAILS: int = 5        # 连续失败 N 次后锁定
    LOGIN_LOCKOUT_SECONDS: int = 300  # 锁定秒数

    @model_validator(mode="after")
    def _check_secret(self) -> "Settings":
        """
        生产防护：禁止用弱默认 JWT 密钥启动，防止伪造任意用户 token。
        model_validator 是 Pydantic 在「校验模型」时自动调用的钩子
            mode="after"：意思是所有字段都各自校验通过之后，再跑这个整体校验。此时 self.JWT_SECRET 已经可用
            mode="before"：字段还没解析，拿到的是原始输入字典
        """
        if self.JWT_SECRET in ("", "CHANGE_ME_TO_A_RANDOM_SECRET"):
            raise ValueError(
                "JWT_SECRET 未配置或仍为默认值，请在 .env 中设置 TEST_JWT_SECRET "
                "(建议 openssl rand -hex 32 生成)"
            )
        return self

    # 跨域配置
    # CORS_ORIGINS: str = "http://localhost:5173"

    # HTTP 客户端超时配置（秒）
    HTTP_CONNECT_TIMEOUT: float = 10.0
    HTTP_READ_TIMEOUT: float = 30.0
    HTTP_WRITE_TIMEOUT: float = 30.0
    HTTP_POOL_TIMEOUT: float = 30.0


settings = Settings()
