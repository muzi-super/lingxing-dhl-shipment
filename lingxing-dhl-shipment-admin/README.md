

# Order Fulfillment Vue System

## 项目简介

这是一个基于 Vue 3 + TypeScript + Vite 构建的订单履约管理系统的前端应用。该系统提供了完整的订单管理、用户管理、标签打印等功能，适用于中小型电商或仓储物流企业的日常运营管理。

## 技术栈

- **前端框架**: Vue 3 (使用 `<script setup>` 语法)
- **语言**: TypeScript
- **构建工具**: Vite
- **路由**: Vue Router (动态路由加载)
- **样式**: CSS (自定义样式系统)

## 项目结构

```
order-fulfillment-vue/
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

## 许可证

本项目基于 [MIT License](LICENSE) 开源协议。

## 贡献指南

1. Fork 本仓库
2. 创建功能分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 发起 Pull Request

## 联系方式

如有问题或建议，请通过 Gitee 仓库提交 Issue 或直接联系项目维护者。