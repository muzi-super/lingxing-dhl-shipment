

# 订单履约 API (Order Fulfillment API)

## 项目简介

本项目是一个基于 FastAPI 的订单履约管理系统，提供订单查询、退货处理、物流标签下载等功能。项目集成了 DHL 物流接口和凌兴（ Lingxing ）电商平台 API，支持批量操作和异步任务处理。

## 主要功能

### 1. 订单管理
- **订单查询**：支持按多种条件筛选查询订单列表
- **订单同步**：自动同步最近 30 天的订单数据

### 2. 退货处理
- **创建退货单**：支持单个和批量创建 DHL 退货单
- **下载退货标签**：支持单个和批量下载退货物流标签
- **退货状态跟踪**：查询退货单状态和物流信息

### 3. 系统管理
- **用户认证**：JWT Token 登录和刷新机制
- **权限控制**：基于角色的权限管理（RBAC）
- **菜单管理**：动态生成用户可访问的菜单列表
- **用户管理**：系统用户信息查询和密码更新

## 技术栈

| 类别 | 技术选型 |
|------|----------|
| 后端框架 | FastAPI + Pydantic |
| 异步支持 | asyncio + asyncpg |
| 数据库 | PostgreSQL (asyncpg 异步驱动) |
| 认证 | JWT (Python-JWT) |
| 任务调度 | APScheduler |
| HTTP 客户端 | httpx (异步) |
| 日志 | logging |

## 项目结构

```
order-fulfillment-api/
├── main.py                    # 应用入口
├── core/                      # 核心模块
│   ├── config.py             # 配置管理 (Settings)
│   ├── db_client.py          # 数据库连接管理
│   ├── http_client.py        # HTTP 客户端封装
│   ├── logger.py             # 日志配置
│   ├── rate_limit.py         # 速率限制装饰器
│   ├── security.py           # JWT 认证和权限
│   ├── token_store.py        # Token 存储管理
│   ├── worker_loop.py        # 异步工作循环
│   └── download_zip.py       # ZIP 文件生成
├── SDK/                       # 第三方 SDK
│   ├── dhl_sdk.py           # DHL API SDK
│   └── lx_sdk.py            # 凌兴 API SDK
├── clients/                   # 业务客户端
│   ├── dhl.py               # DHL 退货处理
│   ├── dhl_base_id.py       # DHL 基础数据查询
│   ├── dhl_db.py            # DHL 订单数据库操作
│   ├── lx_db.py             # 凌兴订单数据库操作
│   └── user_db.py           # 用户数据库操作
├── models/                    # 数据模型
│   ├── exc_handler.py       # 异常处理
│   ├── menus.py             # 菜单模型
│   ├── order.py             # 订单模型
│   ├── return_labels.py     # 退货标签模型
│   └── systems.py           # 系统用户模型
├── routers/                   # API 路由
│   ├── auth.py              # 认证接口
│   ├── orders.py            # 订单接口
│   ├── returns_labels.py    # 退货标签接口
│   ├── system_user.py       # 系统用户接口
│   └── systems.py           # 系统菜单接口
├── services/                  # 业务服务
│   ├── order_sync.py        # 订单同步服务
│   ├── return_download.py   # 退货标签下载服务
│   └── return_shipment.py   # 退货单创建服务
├── system/                    # 系统功能
│   ├── system_menus.py      # 菜单树构建
│   └── system_user.py       # 系统用户管理
├── tasks/                     # 定时任务
│   └── scheduler.py         # 任务调度器
└── requirements.txt          # 依赖列表
```

## API 接口

### 认证模块

| 接口 | 方法 | 说明 |
|------|------|------|
| `/auth/login` | POST | 用户登录 |
| `/auth/refresh` | POST | 刷新 Token |

### 订单模块

| 接口 | 方法 | 说明 | 权限 |
|------|------|------|------|
| `/orders/list` | POST | 查询订单列表 | `order:view` |

### 退货标签模块

| 接口 | 方法 | 说明 | 权限 |
|------|------|------|------|
| `/{order_id}/return` | POST | 创建单个退货单 | `return:create` |
| `/orders/batch` | POST | 批量创建退货单 | `return:create` |
| `/{order_id}/download` | POST | 下载退货单 | `qr:download` |
| `/download/batch` | POST | 批量下载退货单 | `qr:download` |

### 系统用户模块

| 接口 | 方法 | 说明 | 权限 |
|------|------|------|------|
| `/system/user` | GET | 获取用户信息 | `system:setting` |
| `/system/user/update` | POST | 更新用户密码 | `system:setting` |
| `/system/user/list` | POST | 获取用户列表 | `system:admin` |
| `/systems/list` | GET | 获取菜单列表 | - |

## 安装部署

### 环境要求

- Python 3.8+
- PostgreSQL 12+
- 依赖包：`pip install -r requirements.txt`

### 配置说明

项目使用 Pydantic Settings 进行配置管理，主要配置项包括：

```python
# 核心配置 (core/config.py)
class Settings(BaseSettings):
    # 数据库配置
    DATABASE_URL: str = "postgresql://user:pass@localhost/db"
    
    # JWT 配置
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # DHL API 配置
    DHL_API_KEY: str
    DHL_API_SECRET: str
    DHL_BASE_URL: str = "https://api.dhl.com"
    
    # 凌兴 API 配置
    LX_APP_ID: str
    LX_APP_SECRET: str
    LX_BASE_URL: str = "https://openapi.lingxing.com"
```

### 启动服务

```bash
# 启动服务 (默认端口 8000)
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

## 核心功能说明

### 1. 速率限制

项目实现了基于令牌桶的速率限制机制：

```python
@rate_limit_wait(rate, capacity, key)
```

参数说明：
- `rate`：速率（每秒）
- `capacity`：桶容量
- `key`：限制分组标识

不同接口的速率限制配置：
- DHL Token 获取：`rate=1, capacity=1`
- 凌兴 Token 获取：`rate=1, capacity=1`
- DHL 退货单创建：`rate=4, capacity=2`
- 凌兴订单同步：`rate=5, capacity=5`

### 2. Token 管理

使用 `TokenStore` 类统一管理各平台 Access Token：

```python
# 获取 Token
token_data = token_store.get("dhl")

# 设置 Token
token_store.set("dhl", access_token="xxx", expires_at=1234567890)

# 检查是否过期 (默认 300 秒缓冲)
is_expired = token_store.is_expired("dhl")
```

SDK 内部实现了自动 Token 刷新机制，当 Token 即将过期时会自动调用更新接口。

### 3. 异步任务调度

使用 `WorkerLoop` 管理异步任务生命周期：

```python
worker = WorkerLoop()
worker.start()
worker.submit(async_function())
worker.stop()
```

WorkerLoop 在启动时自动初始化数据库连接池，确保异步任务能够高效执行数据库操作。

### 4. 定时任务

支持 Cron 表达式的定时任务配置：

```python
scheduler = CronScheduler()  # 默认使用 Asia/Shanghai 时区
scheduler.add("0 2 * * *", sync_orders)  # 每天凌晨 2 点执行
scheduler.start()
```

定时任务默认使用中国时区（Asia/Shanghai），避免时间差导致的业务问题。

### 5. 数据库操作

项目提供 `DBClient` 封装，简化异步数据库操作：

```python
# 查询多条记录
result = await db.query("SELECT * FROM orders WHERE id > :id", {"id": 0})

# 查询单条记录
record = await db.query_one("SELECT * FROM orders WHERE id = :id", {"id": order_id})

# 执行增删改
affected = await db.execute("UPDATE orders SET status = :status WHERE id = :id", 
                           {"status": "completed", "id": order_id})
```

### 6. 批量下载

支持将多个退货标签打包为 ZIP 文件下载：

```python
# 将 base64 编码的文件打包为 ZIP
zip_bytes = await create_zip(base64_files, file_names)
```

## 许可证

本项目遵循项目仓库中指定的许可证协议。