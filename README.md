# 领星 DHL 订单履约系统

前后端分离的订单履约系统：从领星（Lingxing）ERP 拉取订单，调用 DHL 接口获取面单与退货标签，并将结果回写领星。

- **后端** `lingxing-dhl-shipment-api/`：基于 FastAPI 的订单履约 API
- **前端** `lingxing-dhl-shipment-admin/`：基于 Vue 3 + TypeScript + Vite 的管理后台

## 业务链路

```
领星 ERP 订单  →  后端同步订单  →  DHL 获取面单/退货标签  →  结果回写领星
```

## 功能概览

| 模块 | 功能 |
|---|---|
| 订单管理 | 多条件查询、自动同步最近 30 天订单 |
| 退货处理 | 单个/批量创建 DHL 退货单、下载退货标签、状态跟踪 |
| 系统管理 | JWT 认证、RBAC 权限、动态菜单、用户管理 |
| 前端应用 | 订单列表、标签打印、用户登录、权限路由 |

---

# 后端 API（lingxing-dhl-shipment-api）

基于 FastAPI 的订单履约管理系统，集成 DHL 物流接口与领星电商平台 API，支持批量操作和异步任务处理。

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
lingxing-dhl-shipment-api/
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
│   └── lx_sdk.py            # 领星 API SDK
├── clients/                   # 业务客户端
│   ├── dhl.py               # DHL 退货处理
│   ├── dhl_base_id.py       # DHL 基础数据查询
│   ├── dhl_db.py            # DHL 订单数据库操作
│   ├── lx_db.py             # 领星订单数据库操作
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
    
    # 领星 API 配置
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
- 领星 Token 获取：`rate=1, capacity=1`
- DHL 退货单创建：`rate=4, capacity=2`
- 领星订单同步：`rate=5, capacity=5`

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

---

# 前端管理后台（lingxing-dhl-shipment-admin）

基于 Vue 3 + TypeScript + Vite 构建的订单履约管理系统前端应用，提供订单管理、用户管理、标签打印等功能，适用于中小型电商或仓储物流企业的日常运营管理。

## 技术栈

- **前端框架**: Vue 3 (使用 `<script setup>` 语法)
- **语言**: TypeScript
- **构建工具**: Vite
- **路由**: Vue Router (动态路由加载)
- **样式**: CSS (自定义样式系统)

## 项目结构

```
lingxing-dhl-shipment-admin/
├── public/                    # 静态资源
│   ├── favicon.svg           # 网站图标
│   └── icons.svg             # 图标资源
├── src/
│   ├── assets/               # 资源文件 (图片、图标等)
│   ├── components/           # 公共组件
│   │   └── system_components/  # 系统级组件
│   │       ├── menu/          # 菜单组件
│   │       │   ├── MenuTree.vue
│   │       │   └── MenuTreeItem.vue
│   │       └── title/         # 标题组件
│   │           └── TitleTool.vue
│   ├── mock/                 # Mock 数据
│   │   └── menu.ts           # 菜单模拟数据
│   ├── router/               # 路由配置
│   │   └── index.ts          # 路由入口
│   ├── utils/                # 工具函数
│   │   ├── download.ts       # 文件下载工具
│   │   ├── menu.ts           # 菜单数据管理
│   │   ├── permission.ts     # 权限管理
│   │   ├── request.ts        # HTTP 请求封装
│   │   └── token.ts          # Token 管理
│   ├── views/                # 页面视图
│   │   ├── error/           # 错误页面
│   │   │   └── 404.vue      # 404 页面
│   │   ├── labels_print/    # 标签打印模块
│   │   │   └── LabelsPrint.vue
│   │   ├── login/           # 登录模块
│   │   │   └── Login.vue
│   │   ├── order_page/      # 订单管理模块
│   │   │   └── OrderList.vue
│   │   ├── settings/        # 系统设置
│   │   │   └── Profile.vue
│   │   └── system/user/     # 用户管理模块
│   │       ├── UserList.vue
│   │       ├── UserLists.vue
│   │       ├── UserManage.vue
│   │       └── UserManages.vue
│   ├── App.vue              # 根组件
│   ├── main.ts              # 应用入口
│   ├── env.d.ts             # 类型声明
│   └── style.css            # 全局样式
├── index.html               # HTML 入口
├── package.json             # 项目配置
├── vite.config.ts           # Vite 配置
└── tsconfig.json            # TypeScript 配置
```

## 核心功能模块

### 1. 用户认证模块
- **登录页面** (`src/views/login/Login.vue`)
  - 用户身份验证
  - Token 管理 (Access Token / Refresh Token)
  - 自动登录状态维护

### 2. 订单管理模块
- **订单列表** (`src/views/order_page/OrderList.vue`)
  - 订单查询与浏览
  - 订单状态跟踪
  - 订单操作处理

### 3. 标签打印模块
- **标签打印** (`src/views/labels_print/LabelsPrint.vue`)
  - 物流标签生成
  - 批量打印支持
  - 自定义打印格式

### 4. 用户管理模块
- 用户列表管理
- 用户权限分配
- 用户信息维护

### 5. 系统设置
- **个人中心** (`src/views/settings/Profile.vue`)
  - 个人信息修改
  - 账户安全设置

## 系统特性

### 动态路由系统
系统采用动态路由加载机制，支持根据用户权限动态生成菜单和路由配置，提供灵活的权限控制能力。

### Token 管理
- `ACCESS_KEY`: 访问令牌存储键
- `REFRESH_KEY`: 刷新令牌存储键
- `USERNAME_KEY`: 用户名存储键
- 自动令牌刷新机制
- 请求拦截与响应处理

### HTTP 请求封装
- 统一的请求响应处理
- 401 自动跳转登录
- 令牌自动附加到请求头

### 菜单系统
- 树形菜单结构
- 动态菜单加载
- 菜单图标支持
- 页面标题自动映射

## 环境要求

- Node.js 16.x 或更高版本
- npm 或 yarn 包管理器

## 安装与运行

1. **安装依赖**
   ```bash
   npm install
   ```

2. **开发模式运行**
   ```bash
   npm run dev
   ```

3. **生产环境构建**
   ```bash
   npm run build
   ```

4. **类型检查**
   ```bash
   npm run type-check
   ```

5. **代码格式化**
   ```bash
   npm run format
   ```

## 开发指南

### 添加新页面

1. 在 `src/views/` 目录下创建新的页面组件
2. 在对应的模块目录下添加视图文件
3. 路由会自动根据文件结构动态加载

### 添加菜单项

在 `src/mock/menu.ts` 中添加菜单配置，系统会自动生成相应的菜单和路由。

### API 请求

使用 `src/utils/request.ts` 封装的请求方法：

```typescript
import request from '@/utils/request'

// GET 请求
request.get('/api/orders')

// POST 请求
request.post('/api/orders', data)

// 带认证的请求
// Token 会自动附加到请求头
```

### 文件下载

使用 `src/utils/download.ts` 提供的下载功能：

```typescript
import { fetchBlob, toBlob } from '@/utils/download'

// 下载文件
const blob = await fetchBlob('get', '/api/download/file-id')
const file = toBlob(blob)
```

---

## License

MIT License，详见 [LICENSE](./LICENSE)。
