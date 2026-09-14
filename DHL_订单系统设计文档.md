# DHL 多平台订单发货/退货系统设计文档

> 版本：v1.3　日期：2026-09-02　**状态：v1.2 基础上新增 §14.6.4.1（从 token 获取操作人账号名 + 数据更新时写入审计字段 `updated_by`）**  
> 范围：后端定时从领星 ERP 拉取 **OTTO** 平台订单 → 前端触发 DHL 发货/退货/面单/二维码（含批量）  
> 项目名：数据库 `shipment_service` ｜ 后端 `shipment-api` ｜ 前端 `shipment-admin`

---

## 1. 背景与目标

- 业务在 **OTTO**（德国市场）销售，订单分散在领星 ERP 多平台管理系统中。
- 需要一个系统：**拉取 OTTO 订单 → 落库 → 在前端按单/批量调用 DHL 生成发货面单与退货面单 → 前端下载面单 PDF 与退货二维码**。
- 发货、退货均走 **DHL Geschäftskunden API**（国内 `V01PAK` / 国际 `V53WPAK`）。
- 批量操作必须**分批次**处理，避免触发 DHL / 领星限流。

---

## 2. 整体架构

```
┌─────────────┐   定时任务     ┌────────────────────┐
│  领星 ERP   │ ───────────▶  │  后端 (FastAPI)     │
│ /pb/mp/     │  POST 拉订单   │  - Scheduler        │
│  order/v2/  │  (OTTO 过滤)  │  - 领星 Adapter     │
│   list      │               │  - DHL Client       │
└─────────────┘               │  - 订单/面单 Service│
                              └─────────┬──────────┘
                                       │ CRUD
                              ┌────────▼──────────┐
                              │  MySQL (3 表)      │
                              │  orders            │
                              │  shipment_labels  │ (1:N)
                              │  return_labels     │ (1:N)
                              └────────┬──────────┘
                                       │ 查 label_base64 / qr
                              ┌────────▼──────────┐
                              │  Vue3 前端         │
                              │  发货/退货/面单/QR │
                              └───────────────────┘
```

---

## 3. 项目结构（文件树）

### 3.1 命名约定

| 项    | 名称                 | 风格                                                   |
| ---- | ------------------ | ---------------------------------------------------- |
| 数据库  | `shipment_service` | snake_case，全小写（MySQL 库名不用连字符）                        |
| 后端仓库 | `shipment-api`     | kebab-case；Python 包名 `shipment_api`（下划线，pip 包不能含连字符） |
| 前端仓库 | `shipment-admin`   | kebab-case                                           |

### 3.2 后端 `shipment-api/`（FastAPI）

```
shipment-api/
├── pyproject.toml                 # 依赖: fastapi, sqlalchemy[async], asyncmy, apscheduler, redis, httpx, pyjwt, passlib[bcrypt]
├── .env.example                    # DB/Redis/DHL/领星 凭证（不进仓库）
├── alembic/                       # 表迁移（基于 dhl_tables.sql）
├── shipment_api/                  # Python 包（snake_case）
│   ├── main.py                    # FastAPI 入口 + lifespan：init_redis / 启 scheduler
│   ├── core/
│   │   ├── config.py              # Settings：DB_URL, REDIS_*, DHL_BILLING, LINGXING_*
│   │   ├── db.py                  # SQLAlchemy async engine + AsyncSession
│   │   ├── security.py            # JWT 鉴权依赖（前端接口前置）
│   │   └── cache.py               # cache_it 装饰器（防击穿锁）
│   ├── models/
│   │   ├── order.py               # ORM: Order / ShipmentLabel / ReturnLabel（对应三表）
│   │   └── schemas.py             # Pydantic 出参（OrderOut 等，camelCase 别名）
│   ├── clients/
│   │   ├── lingxing.py            # 领星适配器：get_otto_orders() 拉单+签名+分页
│   │   └── dhl.py                 # DHLClient：create_shipment / create_return_order
│   ├── services/
│   │   ├── order_sync.py          # 定时增量落库（UPSERT by order_no）
│   │   ├── shipment.py            # 发货 / batch_ship（分批次 BATCH_SIZE=10）
│   │   └── return_shipment.py     # 退货 / batch_return + 写 qr_label_base64
│   ├── routers/
│   │   ├── orders.py              # GET  /api/orders（列表+筛选）
│   │   └── labels.py              # 8 个端点（见 §3.4）
│   └── tasks/
│       └── scheduler.py           # APScheduler 每 5min 触发 order_sync
└── tests/
```

### 3.3 前端 `shipment-admin/`（Vue3 + TS + Vite）

```
shipment-admin/
├── package.json
├── vite.config.ts
├── tsconfig.json
├── index.html
├── src/
│   ├── main.ts
│   ├── App.vue
│   ├── api/
│   │   ├── http.ts                # axios 实例 + JWT 拦截
│   │   ├── order.ts               # getOrders/ship/return/label/qr/batch*
│   │   └── types.ts               # OrderRow / LabelOut / BatchResult（PascalCase）
│   ├── composables/
│   │   ├── useOrderApi.ts         # 封装上面的 api 调用
│   │   └── useBase64File.ts       # base64ToBlob → 下载/iframe 预览
│   ├── stores/
│   │   └── order.ts               # Pinia：订单列表 + 选中态（勾选 N 条）
│   ├── views/
│   │   └── OrderList.vue          # 主页面：表格 + 行操作 + 批量工具条
│   ├── components/
│   │   ├── OrderTable.vue         # 列表 + 勾选框 + 行内「发货/退货/下载」
│   │   ├── BatchToolbar.vue        # 批量发货/退货/面单/二维码 4 按钮
│   │   ├── LabelPreview.vue        # <iframe> 全屏预览面单
│   │   └── QrPreview.vue           # 退货二维码展示/下载
│   ├── router/index.ts
│   └── styles/
│       └── base.css               # 全局 html,body{margin:0}（修复 100vw 溢出根因）
└── tests/
```

### 3.4 端点 / 按钮 → 文件映射

**后端 `routers/labels.py` 对应 8 个按钮：**

```
POST /api/orders/{id}/ship          # 发货
POST /api/orders/{id}/return        # 退货
GET  /api/orders/{id}/label         # 下载面单
GET  /api/orders/{id}/qr            # 下载二维码
POST /api/orders/batch-ship         # 批量发货
POST /api/orders/batch-return       # 批量退货
POST /api/orders/batch-label        # 批量面单（ZIP）
POST /api/orders/batch-qr           # 批量二维码（ZIP）
```

**前端按钮 → 组件/调用：**

| 操作             | 组件                                              | 调 api                              |          |
| -------------- | ----------------------------------------------- | ---------------------------------- | -------- |
| 行内 发货/退货       | `OrderTable.vue`                                | \`order.ts → /api/orders/{id}/ship | return\` |
| 行内 下载面单/二维码    | `OrderTable.vue` + `LabelPreview` / `QrPreview` | \`/api/orders/{id}/label           | qr\`     |
| 批量发货/退货/面单/二维码 | `BatchToolbar.vue`                              | `/api/orders/batch-*`              |          |
| 面单预览/下载        | `useBase64File.ts`                              | base64 → Blob                      |          |

---

## 4. 数据模型（基于 dhl_tables.sql）

| 表                 | 角色     | 关联                                      | 关键字段                                                                                                         |
| ----------------- | ------ | --------------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| `orders`          | 主表     | 主键 `id`                                 | `order_no`(领星唯一,去重键)、`platform`/`platform_order_id`(溯源)、双方地址、包裹尺寸重量、退货申报价值、`raw_json`                        |
| `shipment_labels` | 发货面单子表 | `order_id`→`orders.id`（**1:N**,支持拆单多包裹） | `product`/`billing_number`/`tracking_no`/`label_status`/`validation_messages`/`label_base64`/`raw_json`      |
| `return_labels`   | 退货面单子表 | `order_id`→`orders.id`（1:N）             | `receiver_id`/`tracking_no`/`label_status`/`validation_messages`/`label_base64`/`qr_label_base64`/`raw_json` |

**设计要点**

- 卖家/买家/包裹/退货申报价值全部集中在 `orders`，子表零冗余，只留 `order_id` 关联。
- 三表均含 `raw_json`（DHL 原始报文）；两张子表含 `label_base64`；退货表额外含 `qr_label_base64`。
- `validation_messages` 用 `LONGTEXT` 接 DHL 报错（长度未知可能很长，不截断）。
- 状态：`orders.order_status`（created→shipped/delivered/return_requested→returned）、`*_labels.label_status`（pending→created/failed）。

**多平台溯源（不做联合唯一校验）**

- `order_no` 是领星返回的唯一订单号，直接作为 `orders` 表去重键（`uk_order_no` 唯一约束），UPSERT 按它做。
- `platform` + `platform_order_id` 仅作**溯源/对账**，**不做唯一约束**（因 `order_no` 在领星已唯一，加平台维度联合唯一属冗余且会误拦拆单）。
- `platform` 默认值为领星 Otto 平台码 `10025`（多平台扩展改值即可，表结构不变）。

**拆单处理策略**

- 一个 `orders` 行 = 一个领星订单（`order_no` 唯一，UPSERT 不重复插入）。
- DHL 侧**拆单**（一单多包裹）时，同一订单可创建**多个** shipment，故 `shipment_labels` 设计为 **1:N**（无 `order_id` 唯一约束）；`return_labels` 同样 1:N。
- 不再对 `order_no` 或平台维度做"一单一面单"的额外校验，避免拆单场景被误拦。

### 4.1 建表 DDL（dhl_tables.sql）

完整 MySQL DDL，可直接在 MySQL 8.x / InnoDB（utf8mb4）执行。依赖 MySQL 5.7.8+ 原生 `JSON` 类型；更低版本请将 `raw_json` 改为 `LONGTEXT` 并在应用层解析。

```sql
-- =============================================================
-- DHL 订单 / 发货面单 / 退货面单 三表结构 (MySQL 8.x / InnoDB)
-- 设计原则：
--   1) 卖家(发货方)与买家(收件方)信息、包裹尺寸重量、退货申报价值
--      全部集中在主表 orders，子表零冗余，只通过 order_id 关联。
--   2) 三张表均含 raw_json(JSON 类型)，保存调用 DHL 的原始报文。
--   3) 两张面单子表均含 label_base64(MEDIUMTEXT) 存返回面单 BASE64；
--      退货子表额外含 qr_label_base64 存退货二维码。
--   4) order_no 为领星唯一订单号(去重键)；shipment_labels 1:N 支持拆单。
-- 字符集 utf8mb4；国家 ISO-3166 alpha-3 (DEU/USA/GBR...)
-- 依赖：MySQL 5.7.8+（原生 JSON 类型）。若低于此版本，将 raw_json 改为
--       LONGTEXT 并在应用层解析 JSON。
-- =============================================================

-- -------------------- 1) 主表：订单（集中所有双方 + 包裹信息） --------------------
CREATE TABLE `orders` (
  `id` bigint unsigned NOT NULL AUTO_INCREMENT COMMENT '订单主键',
  `order_no` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '领星订单号(领星唯一,去重键,UPSERT 依据)',
  `store_id` varchar(16) DEFAULT NULL COMMENT '店铺ID(多店铺区分,可选)',
  `platform` varchar(16) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL DEFAULT '10025' COMMENT '来源平台码: 10025=otto / 10036=kaufland / 10003=ebay / 10002=Shopify 等(领星多平台字段,见 apidoc.lingxing.com#/docs/MultiPlatform/V2/MultiPlatOrderV2)',
  `platform_order_id` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL COMMENT '平台原始订单号(溯源/对账用,非唯一约束)',
  `order_status` varchar(32) NOT NULL DEFAULT 'created' COMMENT '状态: created/shipped/delivered/return_requested/returned',
  `ship_date` date DEFAULT NULL COMMENT '发货日期(不能为过去)',
  `seller_name` varchar(128) NOT NULL COMMENT '卖家名称 (shipper.name1)',
  `seller_street` varchar(128) NOT NULL COMMENT '卖家街道',
  `seller_house` varchar(16) DEFAULT NULL COMMENT '卖家门牌号(允许 1a)',
  `seller_postal` varchar(16) NOT NULL COMMENT '卖家邮编',
  `seller_city` varchar(64) NOT NULL COMMENT '卖家城市',
  `seller_country` char(3) NOT NULL DEFAULT 'DEU' COMMENT '卖家国家 ISO-3',
  `seller_contact` varchar(128) DEFAULT NULL COMMENT '卖家联系人',
  `seller_email` varchar(128) DEFAULT NULL COMMENT '卖家邮箱',
  `customer_name` varchar(128) NOT NULL COMMENT '买家姓名 (consignee.name1)',
  `customer_street` varchar(128) NOT NULL COMMENT '买家街道',
  `customer_house` varchar(16) DEFAULT NULL COMMENT '买家门牌号(允许 1a)',
  `customer_postal` varchar(16) NOT NULL COMMENT '买家邮编',
  `customer_city` varchar(64) NOT NULL COMMENT '买家城市',
  `customer_country` char(3) NOT NULL DEFAULT 'DEU' COMMENT '买家国家 ISO-3',
  `customer_contact` varchar(128) DEFAULT NULL COMMENT '买家联系人',
  `customer_phone` varchar(32) DEFAULT NULL COMMENT '买家电话',
  `customer_email` varchar(128) DEFAULT NULL COMMENT '买家邮箱',
  `pkg_dim_uom` varchar(8) NOT NULL DEFAULT 'cm' COMMENT '尺寸单位',
  `pkg_dim_height` decimal(8,2) DEFAULT NULL COMMENT '高(cm)',
  `pkg_dim_length` decimal(8,2) DEFAULT NULL COMMENT '长(cm)',
  `pkg_dim_width` decimal(8,2) DEFAULT NULL COMMENT '宽(cm)',
  `pkg_weight_uom` varchar(4) NOT NULL DEFAULT 'g' COMMENT '重量单位 g/kg',
  `pkg_weight_value` decimal(10,3) DEFAULT NULL COMMENT '重量值',
  `return_weight_uom` varchar(8) DEFAULT 'kg' COMMENT '退货重量单位',
  `return_weight_value` decimal(10,3) DEFAULT NULL COMMENT '退货重量',
  `return_value_currency` varchar(3) DEFAULT 'EUR' COMMENT '退货申报币种',
  `return_value` decimal(10,2) DEFAULT NULL COMMENT '退货申报价值',
  `raw_json` json DEFAULT NULL COMMENT '订单原始报文(领星返回,应用层写入)',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_order_no` (`order_no`),
  KEY `idx_ship_date` (`ship_date`),
  KEY `idx_platform_order` (`platform`, `platform_order_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='订单主表(集中卖家/买家/包裹信息，子表零冗余)';

-- -------------------- 2) 子表：发货快递面单（仅 DHL 标识 + 响应 + 面单二进制） --------------------
CREATE TABLE `shipment_labels` (
  `id` bigint unsigned NOT NULL AUTO_INCREMENT COMMENT '面单主键',
  `order_id` bigint unsigned NOT NULL COMMENT '关联主表 orders.id（不设 DB 外键,逻辑关联）',
  `product` varchar(16) NOT NULL COMMENT '产品代码: V01PAK(国内)/V53WPAK(国际)',
  `billing_number` varchar(20) NOT NULL COMMENT '计费号 14位 = EKP(10)+Verfahren(2)+Teilnahme(2)',
  `tracking_no` varchar(64) DEFAULT NULL COMMENT '运单号(创建后回填)',
  `label_status` varchar(32) NOT NULL DEFAULT 'pending' COMMENT '状态: pending/created/failed',
  `validation_messages` longtext COMMENT 'DHL 返回报错信息(validationMessages)',
  `label_base64` mediumtext COMMENT 'DHL 返回面单 PDF 的 BASE64',
  `raw_json` json DEFAULT NULL COMMENT '调用 DHL 发货接口的原始报文(请求/响应)',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_ship_order` (`order_id`),          -- 1:N：支持拆单一单多面单
  KEY `idx_billing` (`billing_number`),
  KEY `idx_tracking` (`tracking_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='发货快递面单子表(1:N,支持拆单)';

-- -------------------- 3) 子表：退货快递面单（含退货二维码） --------------------
CREATE TABLE `return_labels` (
  `id` bigint unsigned NOT NULL AUTO_INCREMENT COMMENT '退货面单主键',
  `order_id` bigint unsigned NOT NULL COMMENT '关联主表 orders.id（不设 DB 外键,逻辑关联）',
  `receiver_id` varchar(32) NOT NULL COMMENT '退货接收方标识(如 deu)',
  `tracking_no` varchar(64) DEFAULT NULL COMMENT '退货运单号(回填)',
  `label_status` varchar(32) NOT NULL DEFAULT 'pending' COMMENT '状态: pending/created/failed',
  `validation_messages` longtext COMMENT 'DHL 返回报错信息(validationMessages)',
  `label_base64` mediumtext COMMENT 'DHL 返回退货面单 PDF 的 BASE64',
  `qr_label_base64` mediumtext COMMENT '退货二维码 BASE64(退货专用)',
  `raw_json` json DEFAULT NULL COMMENT '调用 DHL 退货接口的原始报文(请求/响应)',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_return_order` (`order_id`),
  KEY `idx_tracking` (`tracking_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='退货快递面单子表(含退货二维码)';
```

---

## 5. 领星订单拉取（OTTO）

### 5.1 接口

```
POST https://openapi.lingxing.com/pb/mp/order/v2/list
Headers: app_key / access_token / timestamp / sign   (签名见 apidoc.lingxing.com)
Body: {
  "offset": 0,
  "length": 500,                 // 上限 500
  "date_type": "update_time",    // 增量游标字段
  "platform": "10025",           // OTTO 平台码(领星多平台字段,默认值见 orders.platform)
  "start_date": "...",
  "end_date": "..."
}
限流：QPS = 10
```

### 5.2 定时任务策略

- 调度：每 5 分钟一次（可配 `cron`）。
- 增量：`date_type=update_time`，游标存 `orders.updated_at` 或独立 `sync_cursor` 表，下次拉 `start_date = 上次最大 update_time`。
- 分页：`offset += length` 直到返回 `list` 数 < `length`。
- 落库：按 `order_no`（领星唯一订单号）**UPSERT**；OTTO 平台字段映射到 `orders` 表（卖家固定为本司 DHL 账号，买家为 OTTO 收件人）。
- `raw_json` 存领星返回的原始订单报文，便于后续对账/重放。

> ⚠️ OTTO 的 `platform` 平台码默认值已置为 `10025`（见 DDL `orders.platform`）；若领星后台返回不同码，以领星实际为准，改 Adapter 配置项即可，无需改表结构。

---

## 6. DHL 报文映射（orders → DHL 请求）

### 6.1 发货（createShipment）

来源 `orders` 行：

```
product        = 国内 'V01PAK' / 跨境 'V53WPAK'   (按 customer_country 判定)
billingNumber  = 配置项 (EKP 14位)
refNo          = orders.order_no
shipDate       = orders.ship_date (今天或未来)
shipper.*      = orders.seller_*
consignee.*    = orders.customer_*
details.dim    = orders.pkg_dim_*
details.weight = orders.pkg_weight_*
```

调用成功 → 写 `shipment_labels`：`tracking_no` / `label_base64` / `label_status='created'` / `raw_json`；失败 → `label_status='failed'` + `validation_messages`。

> DHL 返回面单结构为 `{"label": {"b64": "<BASE64>"}}`，写入时映射 `row.label_base64 = resp["label"]["b64"]`（退货二维码同理 `resp["qr"]["b64"]` → `qr_label_base64`，具体 key 以 DHL 实际返回为准）。

### 6.2 退货（createReturnOrder）

来源 `orders` 行：

```
receiverId    = 配置项 (Gruppenprofile，如 'deu')
customerReference = orders.order_no
shipper.*     = orders.customer_*   (买家寄回，故退货面单 shipper=买家；地址从 orders 主表取，子表零冗余)
itemWeight    = orders.return_weight_*
itemValue     = orders.return_value_*
```

调用成功 → 写 `return_labels`：`tracking_no` / `label_base64` / `qr_label_base64` / `label_status='created'`。

---

## 7. 后端 API 设计

### 7.1 单条操作

| 方法     | 路径                        | 说明                           | 落库                |
| ------ | ------------------------- | ---------------------------- | ----------------- |
| `POST` | `/api/orders/{id}/ship`   | 发货：调 DHL 建发货面单               | `shipment_labels` |
| `POST` | `/api/orders/{id}/return` | 退货：调 DHL 建退货面单+二维码           | `return_labels`   |
| `GET`  | `/api/orders/{id}/label`  | 下载面单 PDF（取 `label_base64`）   | 只读                |
| `GET`  | `/api/orders/{id}/qr`     | 下载退货二维码（取 `qr_label_base64`） | 只读                |

> 面单/二维码下载：后端把 `label_base64` 转 Blob 返回 `application/pdf`/`image/png`；或前端直接拿 base64 自己转（沿用已跑通的 base64ToBlob 方案）。

### 7.2 批量操作（分批次）

| 方法     | 路径                         | 说明                                            |
| ------ | -------------------------- | --------------------------------------------- |
| `POST` | `/api/orders/batch-ship`   | 批量发货，body `{ids:[...]}`                       |
| `POST` | `/api/orders/batch-return` | 批量退货，body `{ids:[...]}`                       |
| `POST` | `/api/orders/batch-label`  | 批量面单，body `{ids:[...]}`，返回 **ZIP**（多张 PDF 合并） |
| `POST` | `/api/orders/batch-qr`     | 批量二维码，body `{ids:[...]}`，返回 **ZIP**           |

**分批次核心逻辑（伪代码）**

```python
BATCH_SIZE   = 10        # 每批订单数，可配
BATCH_PAUSE  = 1.0       # 批间休眠(秒)，避让 DHL 限流(业务接口 QPS≈1)
SHIP_TIMEOUT = 8         # 单笔 DHL 超时(秒)，须 < 锁 TTL

def process_batch(ids, action):
    results = []
    for chunk in chunked(ids, BATCH_SIZE):        # 分批次
        for oid in chunk:
            try:
                r = action(oid)                    # ship / return，内部带防击穿锁
                results.append((oid, "ok", r))
            except DHLValidationError as e:
                # 写 validation_messages，标记 failed，不中断整批
                results.append((oid, "failed", e.messages))
            except Exception as e:
                results.append((oid, "error", str(e)))
        time.sleep(BATCH_PAUSE)                    # 批间停顿
    return BatchResult(all=len(ids), ok=..., failed=..., detail=results)
```

- 失败**不中断整批**：逐单记录 `label_status='failed'` + `validation_messages`，前端可展示失败明细并重试。
- 批量面单/二维码：先逐单建面单（分批次），再把成功单的 `label_base64` 打包成 ZIP 流式返回。

---

## 8. 前端 Vue3 交互

页面 = OTTO 订单列表（带勾选框 + 行操作按钮）：

| 前端动作              | 调后端                             | 说明                    |
| ----------------- | ------------------------------- | --------------------- |
| 行内「发货」            | `POST /api/orders/{id}/ship`    | 单条                    |
| 行内「退货」            | `POST /api/orders/{id}/return`  | 单条                    |
| 行内「下载面单」          | `GET /api/orders/{id}/label`    | base64→Blob→iframe/下载 |
| 行内「下载二维码」         | `GET /api/orders/{id}/qr`       | 仅退货单可点                |
| 勾选 N 条 +「批量发货」    | `POST /api/orders/batch-ship`   | 展示进度 + 失败明细           |
| 勾选 N 条 +「批量退货」    | `POST /api/orders/batch-return` | 同上                    |
| 勾选 N 条 +「批量面单」    | `POST /api/orders/batch-label`  | 返回 ZIP 自动下载           |
| 勾选 N 条 +「批量下载二维码」 | `POST /api/orders/batch-qr`     | 返回 ZIP 自动下载           |

**状态反馈**

- 列表行显示 `order_status` 与对应 `label_status`（pending/created/failed）。
- 批量操作异步：后端返回 `BatchResult`，前端用进度条 + 失败清单（订单号 + `validation_messages` 摘要）。
- 面单预览沿用既有方案：`base64ToBlob` → `URL.createObjectURL` → `<iframe>` 全屏预览；下载用 `<a download>`。

---

## 9. 状态机

```
orders.order_status:
  created ──ship──▶ shipped ──return_requested──▶ returned

shipment_labels.label_status:   return_labels.label_status:
  pending ──DHL ok──▶ created      pending ──DHL ok──▶ created
  pending ──DHL fail─▶ failed       pending ──DHL fail─▶ failed
  failed  ──retry──▶ pending        failed  ──retry──▶ pending
```

---

## 10. 异常处理与重试

- DHL 返回结构含 `validationMessages` → 落到 `validation_messages`，前端展示，支持「重试」重置为 `pending`。
- DHL 限流/网络错 → 后端退避重试（最多 3 次，指数退避）；仍失败标记 `failed`。
- 防击穿：DHL Client 用 `SET NX` 锁（同已有的 `cache_it` 改造思路），热点单重复点击只算一次。
- 领星拉取失败 → 记录同步日志，下次增量游标不变，重跑不丢单。

---

## 11. 安全 / 凭证

- 领星 `app_key` / `app_secret` / `sign` 密钥、**DHL** `billingNumber` / API Token：全部服务端环境变量或密钥管理，**不进前端、不进仓库**。
- OTTO `platform` 平台码、DHL `receiver_id`：配置项（见 §5.1 / §6.2）。
- 领星调用走 **IP 白名单**；DHL 调用走 HTTPS + Bearer Token。
- 面单 `label_base64` 含收件人地址等 PII，DB 连接加密、接口鉴权（JWT）前置。

---

## 12. 待确认项

1. DHL `billingNumber` / `receiver_id` 真实值（Adapter 配置项）。
2. 批量 `BATCH_SIZE` / `BATCH_PAUSE` 取值（取决于 DHL 实际 QPS 上限，当前为 `10 / 1.0s` 估计值）。
3. 面单下载走「后端 Blob 直返」还是「前端 base64 自转」（两种都支持，建议前端自转减少带宽）。
4. DHL 返回的 `label` / `qr` 实际 JSON key 名（本文档按 `{"label":{"b64":...}}` / `{"qr":{"b64":...}}` 假设，联调时确认）。

---

## 13. 预计开发周期

> 估算基于本设计文档覆盖范围（领星定时拉 OTTO 单 + DHL 发货/退货 + 面单/二维码 + 批量分批次 + Vue3 管理前端）。

### 13.1 总体结论

| 团队配置                    | 预计工期                   | 前提                   |
| ----------------------- | ---------------------- | -------------------- |
| 单人全栈（熟悉 FastAPI + Vue3） | **24–32 人天 ≈ 5–6.5 周** | DHL / 领星接口已联调通、配置项已知 |
| 前后端并行（后端 1 + 前端 1）      | **约 2.5–3.5 周**        | 同上                   |
| 接口细节需现摸索（无联调环境）         | 整体 **+1~2 周**          | 签名 / QPS / 平台码未知     |

### 13.2 分阶段拆解（按 ROI 排序）

| 阶段     | 内容                                                                           | 单人(人天) | 关键依赖                 |
| ------ | ---------------------------------------------------------------------------- | ------ | -------------------- |
| 1 基建   | DB 建表迁移、项目脚手架、`config/db/security/cache`、领星 + DHL 凭证打通                       | 3–4    | 凭证 / IP 白名单就绪        |
| 2 数据接入 | `lingxing` client + `order_sync` 定时增量落库 + `order_no` 去重                      | 3–4    | 领星 `platform` 码、签名算法 |
| 3 履约核心 | `dhl` client（`V01PAK`/`V53WPAK` 选择）+ 发货/退货 service + **批量分批次 + 失败标记**        | 5–7    | DHL 真实 QPS 上限        |
| 4 后端接口 | `routers` 8 端点 + Pydantic 出参(camelCase) + JWT                                | 3–4    | —                    |
| 5 前端   | `api` 层 + `composables` + `stores` + `OrderList` + 4 组件（含 base64→Blob 预览/下载） | 6–8    | 后端接口稳定               |
| 6 联调测试 | 端到端、批量边界、异常重试、限流验证                                                           | 4–5    | 前 5 阶段完成             |

> 工期占比最大为 **阶段 3（履约核心）与阶段 5（前端）**，合计约一半——批量分批次、失败不中断、base64→Blob 预览下载均落在这两阶段。

### 13.3 会拖周期的风险点

1. **DHL 签名 / Token 细节未确认**（见 §12.1）→ 阶段 3 可能 +2~3 天摸索试错。
2. **DHL 真实 QPS 上限未知** → `BATCH_SIZE`/`BATCH_PAUSE` 若估错，批量逻辑可能返工（阶段 3/6）。
3. **坚持 PDF.js 去浏览器侧栏** → 阶段 5 +1~2 天（用 `<iframe>` 可省，但有侧栏）。
4. **多平台扩展不在本期**（当前仅 OTTO）→ 加平台 = 加一个 adapter，约 +2~3 天/平台。

### 13.4 建议的压缩路径

优先跑通 **阶段 1 + 2 + 3 的最小闭环**（领星拉单 → 单条发货拿面单），再补批量与前端。这样第 1 周即可验证核心链路是否通，避免末期才发现 DHL 接口卡住，同时提前排掉 §13.3 的风险点 1 与 2。

---

## 14. 安全与部署（登录鉴权 + 内网 HTTPS）

> 凭证保管见 §11。本章覆盖：**登录加密算法（bcrypt + JWT）**、**内网自签证书 HTTPS 部署**、**后端在 TLS 终止后收到的明文边界**。

### 14.1 登录鉴权加密算法

**三层防护模型**

| 层  | 算法                   | 作用                       | 落在哪           |
| -- | -------------------- | ------------------------ | ------------- |
| 传输 | **HTTPS / TLS 1.2+** | 账号密码在网络上加密，明文不裸奔         | 反向代理（见 §14.2） |
| 存储 | **bcrypt**（已选型）      | DB 只存哈希+盐，永不存明文 / 可逆密文   | 后端 `users` 表  |
| 会话 | **JWT（HS256）**       | 登录后无状态鉴权，前端每请求带 `Bearer` | 后端签发 + 前端携带   |

**算法选型依据**

- 密码哈希**已确认用 bcrypt**（成熟通用，久经考验；注意输入上限 **72 字节**，超长会静默截断）。对比：Argon2id 更强但较新、PBKDF2 仅 FIPS 合规时用。
- bcrypt 自动生成随机 salt 并内置进哈希串（`$2b$12$...`），无需自己管盐。
- JWT 签名：本系统为**单体 `shipment-api`**，用 **HS256**（对称密钥，服务端保管）即可；多服务解耦验签才需 RS256。令牌时效：`access` 15 min + `refresh` 7 d。

**后端示例（FastAPI + `passlib[bcrypt]` + `python-jose`，AsyncSession）**

```python
# shipment_api/core/security.py
from passlib.context import CryptContext
from datetime import datetime, timedelta, timezone
from jose import jwt
from sqlalchemy import select
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer

pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/login")
SECRET = settings.JWT_SECRET        # 服务端环境变量，绝不进前端/仓库
ALGO, ACCESS_TTL = "HS256", 15      # 分钟

def hash_pw(p: str) -> str:
    return pwd_ctx.hash(p)
def verify_pw(plain: str, h: str) -> bool:
    return pwd_ctx.verify(plain, h)   # passlib 封装(解析 salt→重算哈希→常量时间比较)

def make_jwt(sub: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TTL)
    return jwt.encode({"sub": sub, "exp": exp}, SECRET, algorithm=ALGO)

# 登录：统一返回 401，不区分"用户不存在/密码错"（防用户枚举）
@app.post("/api/auth/login")
async def login(form: OAuth2PasswordRequestForm = Depends(), db = Depends(get_db)):
    res = await db.execute(select(User).where(User.username == form.username))
    user = res.scalar_one_or_none()
    if not user or not verify_pw(form.password, user.pw_hash):
        raise HTTPException(401, "invalid credentials")
    return {"access_token": make_jwt(user.username), "token_type": "bearer"}

# 路由依赖：放在需要鉴权的接口上
def get_current_user(token: str = Depends(oauth2)) -> str:
    try:
        return jwt.decode(token, SECRET, algorithms=[ALGO])["sub"]
    except Exception:
        raise HTTPException(401, "invalid token")
```

**前端示例（Vue3 + axios 拦截器）**

```ts
// shipment-admin/src/api/http.ts
const http = axios.create({ baseURL: '/api' })
http.interceptors.request.use(cfg => {
  const t = useAuthStore().accessToken
  if (t) cfg.headers.Authorization = `Bearer ${t}`
  return cfg
})
http.interceptors.response.use(r => r, async err => {
  if (err.response?.status === 401) await useAuthStore().refresh()  // 用 refresh 换 access
  return Promise.reject(err)
})

// 登录（明文传，TLS 保护；切勿前端预哈希再传）
await http.post('/auth/login', new URLSearchParams({ username, password }))
```

- **Token 存储**：`access` 存 Pinia 内存（刷新页面丢，配 refresh 续）；`refresh` 存 **httpOnly cookie**（JS 读不到，防 XSS 偷 token）。
- ⚠️ 前端**不要**对密码做"预哈希再传"——那是误区：TLS 已加密传输，且后端必须拿到明文才能 `bcrypt.checkpw`；预哈希只会把哈希值变成新明文凭证。

### 14.2 HTTPS 部署（内网 + 自签证书）

**部署架构**

```
浏览器(内网) ──[HTTPS :443]──▶ [Caddy/Nginx]  ← 终止 TLS、做 HTTPS、托管前端静态
                                    ├─ /       → 静态文件  /var/www/shipment-admin/dist
                                    └─ /api/*   → 反代    http://127.0.0.1:8000 (uvicorn)
```

- **不要在 uvicorn 直跑 HTTPS**：缺自动续期、HSTS、安全头；标准做法是代理在边缘终止 TLS，uvicorn 监听 `127.0.0.1:8000` 内网 http。
- 本系统为**内网访问 + 自签证书**（无需公网域名，Let's Encrypt 不支持裸 IP）。

**自签证书三种方案（任选）**

| 方案                              | 命令 / 配置                                                                             | 浏览器信任                       | 适用                    |
| ------------------------------- | ----------------------------------------------------------------------------------- | --------------------------- | --------------------- |
| **A. Caddy `tls internal`（最省）** | Caddyfile 写 `tls internal`                                                          | Caddy 内置本地 CA，本机自动信任        | 内网最快上线                |
| **B. mkcert**                   | `mkcert shipment.internal 192.168.1.100` → 生成 `shipment.internal.pem`+`.key`        | 装 `mkcert -install` 后本机自动信任 | 想给 Nginx/Caddy 用受信任自签 |
| **C. openssl 兜底**               | `openssl req -x509 -newkey rsa:2048 -nodes -keyout key.pem -out cert.pem -days 365` | 需手动导入证书到系统/浏览器信任库           | 无 mkcert 环境           |

**方案 A — Caddyfile（内网自签，零证书管理）**

```
shipment.internal {
    tls internal                       # 自动用 Caddy 本地 CA 签发并信任
    root * /var/www/shipment-admin/dist
    file_server
    encode gzip
    try_files {path} /index.html       # Vue history 路由兜底
    reverse_proxy /api/* 127.0.0.1:8000
}
```

**方案 B — Nginx + mkcert 证书**

```nginx
server {
    listen 443 ssl;
    server_name shipment.internal;
    root /var/www/shipment-admin/dist;
    ssl_certificate     /etc/ssl/shipment.internal.pem;   # mkcert 生成
    ssl_certificate_key /etc/ssl/shipment.internal-key.pem;
    location / { try_files $uri $uri/ /index.html; }
    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;   # 后端读原始协议用
    }
}
```

**后端 systemd 守护（片段）**

```ini
# /etc/systemd/system/shipment-api.service
[Service]
ExecStart=/path/venv/bin/uvicorn shipment_api.main:app --host 127.0.0.1 --port 8000
Restart=always
```

### 14.3 后端收到的请求内容（明文边界）

**结论：HTTPS 传入的 JSON，后端 `request.json()` 拿到的是明文原始内容（含明文密码）。这是标准且安全的。**

```
浏览器 ──[HTTPS 加密]──▶ 反向代理
                          │  TLS 在此"终止"，数据已解密
                          └──[HTTP 明文, 127.0.0.1]──▶ uvicorn → request.json() = 明文
```

- TLS 加密**只覆盖"浏览器 ↔ 代理"这段公网/内网不可信链路**；代理解密后，用**本机回环（127.0.0.1）HTTP 明文**转发给 uvicorn。
- 回环明文**不经过任何外部网卡**，外部抓包只能看到代理外侧的密文；能读回环明文的人已能进服务器（代理层也能抓解密后流量），TLS 同样救不了——所以内网回环明文是行业通用做法。
- 密码仅在校验一瞬存于内存，`bcrypt.checkpw` 后不落库（DB 只存哈希），日志切勿打印明文。

### 14.4 部署步骤清单（按 ROI 排序）

1. 确定内网访问地址（IP 或 `.internal` 域名，如 `shipment.internal` / `192.168.1.100`）。
2. 服务器装 **Caddy**（或 Nginx + mkcert）。
3. 生成自签证书（Caddy `tls internal` 自动 / `mkcert` 生成本机信任 / `openssl` 兜底并手动信任）。
4. 后端起服务（systemd 守护，监听 `127.0.0.1:8000`）。
5. 前端构建 + 上传：`cd shipment-admin && npm run build && scp -r dist/* user@server:/var/www/shipment-admin/`。
6. 写 Caddyfile / Nginx conf → 重启代理，验证锁标、SPA 路由、`/api` 反代。

### 14.5 安全注意事项汇总

- **日志脱敏**：中间件/异常栈勿打印请求体或密码（登录接口明文 JSON 会进 `request.json()`）。
- **`X-Forwarded-Proto` 透传**：FastAPI 需信任代理（`uvicorn --forwarded-allow-ips` 或 `ProxyHeadersMiddleware`），否则生成的回调/DHL 地址会误判为 http。
- **密钥不落库/不进前端**：`JWT_SECRET`、领星/DHL 凭证均服务端环境变量（见 §11）。
- **多机部署例外**：若代理与 uvicorn 不在同机（无回环），"代理→后端"走真实网络，须加 **mTLS / 内网 TLS / VPN**，不能裸 HTTP。
- **登录限流**：连续失败 N 次锁账号/加延迟，防爆破（与领星 QPS 限流思路一致）。
- **只开 443**：纯内网可不开 80；若开 80 仅做 301 重定向到 443。

---

### 14.6 用户与权限表设计（前端页面可见性控制）

本章补充**系统登录账号与权限**的数据模型与鉴权流程，与 §14.1（加密算法）、§14.2（HTTPS 部署）共同构成完整安全方案。目标：后端按权限校验接口、前端按权限渲染菜单/页面。

#### 14.6.1 表结构（DDL）

用户表与权限表采用**逻辑关联**（不设 DB 外键，与 §4 设计原则一致）。权限表采用**行级 `permission_key` 方案**，加页面只插数据、不改表结构。

```sql
-- 4) 鉴权：用户表
CREATE TABLE `users` (
  `id`           bigint unsigned NOT NULL AUTO_INCREMENT COMMENT '用户主键',
  `username`     varchar(64)  NOT NULL COMMENT '登录用户名(唯一)',
  `passwd`       varchar(80)  NOT NULL COMMENT 'bcrypt 哈希(固定60字符,非明文/非可逆密文)',
  `is_delete`    tinyint(1)   NOT NULL DEFAULT 0 COMMENT '软删除: 0=正常 1=已删',
  `created_at`   datetime     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at`   datetime     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_username` (`username`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='系统用户表(软删除)';

-- 5) 鉴权：用户权限表（一行 = 一个用户拥有的一项权限）
CREATE TABLE `user_permissions` (
  `id`            bigint unsigned NOT NULL AUTO_INCREMENT COMMENT '权限行主键',
  `user_id`       bigint unsigned NOT NULL COMMENT '逻辑关联 users.id(不设 DB 外键)',
  `permission_key` varchar(40)  NOT NULL COMMENT '权限标识: order:view/ship:create/return:create/ship:batch/return:batch/label:download/qr:download',
  `granted`       tinyint(1)   NOT NULL DEFAULT 1 COMMENT '1=有权 0=无',
  `created_at`    datetime     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_user_perm` (`user_id`, `permission_key`)   -- 防同一权限重复插
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户权限表(一行一权限,加页面不动表结构)';
```

**字段说明**

- `users.passwd`：存 bcrypt 哈希（§14.1），`VARCHAR(80)` 因 bcrypt 哈希固定 60 字符、留余量；不要用 `TEXT`，且列名 `passwd` 避开 MySQL 保留字 `password`。
- `users.is_delete`：软删除（0/1）。⚠️ 注意与 `uk_username` 唯一键的冲突——软删后该行仍占用户名，重建同名用户会报 `Duplicate entry`；解决见 §14.6.7。
- `user_permissions.permission_key`：权限代号，采用 `resource:action` 分层命名，扩平台不混。
- 两表**不设 DB 外键**，仅逻辑关联 `users.id`（与 §4 一致，删除策略由应用层控制）。

#### 14.6.2 数据示例

```sql
-- 管理员(1号) 拥有全部权限
INSERT INTO user_permissions (user_id, permission_key) VALUES
 (1,'order:view'),(1,'ship:create'),(1,'return:create'),
 (1,'ship:batch'),(1,'return:batch'),(1,'label:download'),(1,'qr:download');

-- 客服(2号) 只能看订单 + 下载面单，不能发货/退货
INSERT INTO user_permissions (user_id, permission_key) VALUES
 (2,'order:view'),(2,'label:download');
```

查询某用户权限（`WHERE user_id=? AND granted=1`）：

```sql
SELECT permission_key FROM user_permissions WHERE user_id = :uid AND granted = 1;
-- 返回 ['order:view','label:download']
```

#### 14.6.3 后端：登录时将权限装入 JWT

密码校验通过后，查出权限列表塞进 token payload；后续请求直接读 JWT，不再查库（与 §14.1 的 `AsyncSession` 风格一致）。

```python
from jose import jwt
from sqlalchemy import select

async def login(form, db: AsyncSession):
    user = (await db.execute(
        select(User).where(User.username == form.username, User.is_delete == 0)
    )).scalar_one_or_none()
    if not user or not pwd_ctx.verify(form.password, user.passwd):
        raise HTTPException(401, "invalid credentials")   # 统一 401 防枚举

    perms = (await db.execute(
        select(UserPermission.permission_key)
        .where(UserPermission.user_id == user.id, UserPermission.granted == 1)
    )).scalars().all()

    token = jwt.encode(
        {"sub": user.username, "uid": user.id, "perms": list(perms)},
        SECRET, algorithm="HS256"
    )
    return {"access_token": token, "token_type": "bearer"}
```

#### 14.6.4 后端：路由按权限拦截（安全红线）

前端隐藏菜单只是 UX，**真拦人在后端**——否则拿 token 直接 `curl` 即可绕过。用依赖注入：

```python
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer

oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

def get_claims(token: str = Depends(oauth2)) -> dict:
    try:
        return jwt.decode(token, SECRET, algorithms=["HS256"])
    except Exception:
        raise HTTPException(401, "invalid token")

def require_perm(key: str):
    def checker(claims: dict = Depends(get_claims)):
        if key not in claims.get("perms", []):
            raise HTTPException(403, f"missing permission: {key}")
        return claims
    return checker

# 没有 ship:create 直接 403
@router.post("/api/orders/{oid}/ship",
             dependencies=[Depends(require_perm("ship:create"))])
async def ship_order(oid: int, db=Depends(get_db)):
    ...
```

#### 14.6.4.1 从 token 获取操作人账号名（数据更新时写入）

登录签发的 JWT payload 含 `sub`（账号名）、`uid`（用户ID）、`perms`（权限），其中 **`sub` 即登录用户名**（见 §14.1 `make_jwt` 与 §14.6.3 登录装 payload）。前端每次请求通过 `Authorization: Bearer <token>` 头携带（axios 拦截器见 §14.1），后端用 §14.6.4 的 `get_claims` 依赖解码即可拿到，**无需额外查库**。

路由里注入 `get_claims`，取 `sub` 即账号名：

```python
from fastapi import Depends

@router.post("/api/orders/{oid}/ship",
             dependencies=[Depends(require_perm("ship:create"))])
async def ship_order(oid: int,
                     claims: dict = Depends(get_claims),
                     db = Depends(get_db)):
    operator = claims["sub"]      # ✅ 操作人账号名
    uid = claims.get("uid")       # 操作人ID（需查 users 表时用）
    ...
```

若需完整用户对象（邮箱/角色等），用 `uid` 查一次 `users` 表，不要把什么都塞进 JWT。

**数据更新时同步写入操作人（审计字段）**

所有业务表（`orders` / `shipment_labels` / `return_labels`）的写操作，应同时把当前操作人账号名写入审计字段，便于追溯"谁改的"。约定：

- 相关表增加 `updated_by VARCHAR(64) COMMENT '操作人账号名'`、`updated_at DATETIME COMMENT '更新时间'`（`updated_at` 由 DB `ON UPDATE CURRENT_TIMESTAMP` 或代码维护）；
- 发货 / 退货 / 改状态等业务接口，从 token 取 `claims["sub"]` 一并 `UPDATE` 进 `updated_by`；
- 领星拉单落库（建单）时 `created_by` 可置系统账号（如 `lingxing_sync`）或操作人，按业务定。

示例（更新订单时带操作人）：

```python
# 更新履约状态的同时写入操作人账号名
await db.execute(text(
    "UPDATE orders SET status = :s, updated_by = :u, updated_at = NOW() "
    "WHERE id = :id"
), {"s": status, "u": claims["sub"], "id": oid})
```

> ⚠️ **红线**：`updated_by` 的值必须来自 token 解码的 `sub`，**绝不能信任前端 body / query 里传来的 username**（可被伪造）。鉴权身份只认 token。

#### 14.6.5 前端：路由 meta + 菜单过滤（体验层）

路由配 `meta.permission`，登录后把后端 JWT 里的 `perms` 存 Pinia，**路由守卫按 `perms` 拦截**；**菜单数据由后端下发（见 §14.6.6 `/api/auth/menus`），前端只渲染、不硬编码**：

```ts
// router/index.ts —— 静态注册全部路由，meta.permission 仅作兜底描述
[
  { path: '/orders', component: OrderList, meta: { permission: 'order:view' } },
  { path: '/ship',   component: ShipView,  meta: { permission: 'ship:create' } },
  { path: '/return', component: ReturnView, meta: { permission: 'return:create' } },
]

// 路由守卫：无权限直接拦（perms 来自后端 JWT；可访问路径也可由后端菜单收敛，见 §14.6.6）
router.beforeEach((to) => {
  const perms = useAuthStore().perms
  if (to.meta.permission && !perms.includes(to.meta.permission as string))
    return '/403'
})
```

> 菜单不再在前端写死——`SideMenu.vue` 直接遍历后端返回的 `menus` 渲染（§14.6.6），前后端权限映射只有后端一份，杜绝漂移。

#### 14.6.6 后端下发菜单权限数据（前端动态渲染）

> 前端**不硬编码**菜单与可见页面——登录后由后端按该用户 `perms` 过滤，返回**菜单树**，前端只负责渲染。这样既保证"看得到/点得到"一致由权限驱动，又避免前后端各维护一份权限映射导致漂移。

**后端：菜单定义 + 按权限过滤接口**

菜单树在后端集中维护（每个节点绑定一个 `permission_key`，可嵌套 `children`）。`/api/auth/menus` 从 JWT 读 `perms`，递归过滤后返回：

```python
# shipment_api/core/menu.py —— 菜单树（后端唯一权威来源）
MENU_TREE = [
    {
        "key": "order:view", "title": "订单管理", "path": "/orders",
        "icon": "list",
        "children": [
            {"key": "label:download", "title": "面单下载",   "path": "/orders/label", "icon": "file"},
            {"key": "qr:download",    "title": "退货二维码", "path": "/orders/qr",    "icon": "qrcode"},
        ],
    },
    {"key": "ship:create",   "title": "发货",     "path": "/ship",        "icon": "truck"},
    {"key": "return:create", "title": "退货",     "path": "/return",      "icon": "undo"},
    {"key": "ship:batch",    "title": "批量发货", "path": "/batch-ship",  "icon": "layers"},
    {"key": "return:batch",  "title": "批量退货", "path": "/batch-return","icon": "layers"},
]

def filter_menu(tree, perms: set) -> list:
    """递归保留：节点 key 在 perms 内；父节点仅在有子项被保留时才保留 children。"""
    out = []
    for item in tree:
        if item["key"] not in perms:
            continue
        node = {k: v for k, v in item.items() if k != "children"}
        if "children" in item:
            kids = filter_menu(item["children"], perms)
            if kids:                      # 子项全无权限则父菜单也不展示
                node["children"] = kids
        out.append(node)
    return out
```

```python
# shipment_api/routers/auth.py
@router.get("/api/auth/menus")
async def get_menus(claims: dict = Depends(get_claims)):
    perms = set(claims.get("perms", []))
    return filter_menu(MENU_TREE, perms)
```

**返回示例（管理员，7 项权限全有）**

```json
[
  {"key":"order:view","title":"订单管理","path":"/orders","icon":"list",
   "children":[
     {"key":"label:download","title":"面单下载","path":"/orders/label","icon":"file"},
     {"key":"qr:download","title":"退货二维码","path":"/orders/qr","icon":"qrcode"}
   ]},
  {"key":"ship:create","title":"发货","path":"/ship","icon":"truck"},
  {"key":"return:create","title":"退货","path":"/return","icon":"undo"},
  {"key":"ship:batch","title":"批量发货","path":"/batch-ship","icon":"layers"},
  {"key":"return:batch","title":"批量退货","path":"/batch-return","icon":"layers"}
]
```

**返回示例（客服，仅 `order:view` + `label:download`）**

```json
[
  {"key":"order:view","title":"订单管理","path":"/orders","icon":"list",
   "children":[
     {"key":"label:download","title":"面单下载","path":"/orders/label","icon":"file"}
   ]}
]
```

> 客服无 `qr:download` → 子项"退货二维码"被过滤；无 `ship:*`/`return:*`/`*batch` → 对应菜单**整项不出现**。

**前端：拉菜单 → 渲染侧边栏 + 路由守卫**

```ts
// stores/auth.ts
interface MenuItem { key:string; title:string; path:string; icon:string; children?: MenuItem[] }
export const useAuthStore = defineStore('auth', {
  state: () => ({ perms: [] as string[], menus: [] as MenuItem[] }),
  actions: {
    async loadMenus() {
      const { data } = await http.get('/auth/menus')
      this.menus = data                      // 后端下发的菜单树
    }
  }
})

// 登录成功：loadMenus()
await login(); await useAuthStore().loadMenus()

// components/SideMenu.vue —— 完全由 menus 渲染，无硬编码
<template>
  <nav>
    <div v-for="m in auth.menus" :key="m.path" class="menu-item">
      <span :class="'icon-' + m.icon"></span> {{ m.title }}
      <div v-for="c in (m.children ?? [])" :key="c.path" class="menu-sub">
        {{ c.title }}
      </div>
    </div>
  </nav>
</template>

// router/index.ts —— 静态注册全部路由，运行时按后端菜单收敛可访问范围
const allowedPaths = computed(() =>
  auth.menus.flatMap(m => [m.path, ...(m.children ?? []).map(c => c.path)]))

router.beforeEach((to) => {
  if (!allowedPaths.value.includes(to.path) && to.path !== '/403')
    return '/403'                         // 后端没下发的菜单，前端也进不去
})
```

> 红线提醒：前端菜单只是 UX，**接口仍由后端 `require_perm` 拦截（§14.6.4）**。即使有人手改 `menus` 伪造菜单项，点到 `/api/orders/{id}/ship` 仍会被 403。

#### 14.6.7 加新页面的流程（行级方案优势）

采用**行级 `permission_key` 方案**（全文统一采用）——加页面不动表结构，后端插一行 `user_permissions` 数据即可，前端/后端都无需改表。

采用该方案后，新增「报表」页面只需：

1. **后端**：`MENU_TREE` 加一个节点 `{"key":"report:view","title":"报表","path":"/report","icon":"chart"}`，并补 `user_permissions` 数据行（`INSERT` 给相应用户）；**表结构不动**。
2. **前端**：`router/index.ts` 注册 `/report` 路由、`SideMenu` 自动因后端下发而出现，**无需改硬编码菜单**。
3. **接口**：`/api/report` 加 `dependencies=[Depends(require_perm("report:view"))]` 红线拦截。

方案把"权限"变成**数据**而非**结构**，新增功能零结构风险。

#### 14.6.8 注意事项与升级路径

- **软删除 + 唯一键冲突**：`is_delete=1` 后 `uk_username` 仍占用户名，重建同名用户报 `Duplicate entry`。解法三选一：① 物理 `DELETE`（丢审计）；② 唯一键改 `(username, is_delete)` 组合、软删时把 `is_delete` 置随机值破冲突；③ "删用户=禁用"（`is_delete=1` 且不再允许同名重建，内部系统常用）。
- **RBAC 升级（当前不必做）**：现 `users → user_permissions` 直接关联。用户增多（20+ 人、角色固定）时，可加 `roles` 中间表升级为标准 RBAC（`users → user_roles → roles → role_permissions → permissions`）。小团队直接关联足够，勿过度设计。
- **权限是数据不是结构**：所有页面/操作权限通过 `user_permissions` 行维护，禁止在代码里硬编码"某用户能看到某页"。

---

## 14.7 动态菜单下发（数据库 `menus` 表 + 排序 + 前端 `addRoute`）

> 本节是 §14.6.6「后端下发菜单权限数据」的**升级版**：原文采用 Python 常量 `MENU_TREE`（仅 key/title/path/icon），适用于"前端静态注册全部路由 + 菜单只管侧边栏渲染"模式。当前端改为**动态路由**（`import.meta.glob` + `flatten` + `router.addRoute`，组件由菜单 `component` 字段动态解析）时，菜单必须**携带 `component`/`name`/`redirect`**，且最好落库以便后台管理与排序。鉴权内核（行级 `permission_key`、JWT 装权限、后端 `require_perm` 红线）完全沿用 §14.6，本节只扩展"菜单数据源 + 排序"。

### 14.7.1 `menus` 表（DDL）

```sql
CREATE TABLE `menus` (
  `id`             bigint unsigned NOT NULL AUTO_INCREMENT,
  `parent_id`      bigint unsigned NOT NULL DEFAULT 0 COMMENT '0=顶级(对应前端 parentId:0)',
  `name`           varchar(64)  NOT NULL COMMENT '路由 name，如 OrderList',
  `path`           varchar(128) NOT NULL COMMENT '顶级 /shipment，子级 orders(相对父级)',
  `component`      varchar(128) DEFAULT NULL COMMENT '组件串 order_page/OrderList，仅叶子有',
  `redirect`       varchar(128) DEFAULT NULL COMMENT '目录节点重定向',
  `permission_key` varchar(40)  DEFAULT NULL COMMENT '绑定的权限key；目录节点可NULL',
  `meta_title`     varchar(64)  NOT NULL COMMENT '对应 meta.title',
  `meta_icon`      varchar(32)  DEFAULT NULL COMMENT '对应 meta.icon',
  `sort`           int          NOT NULL DEFAULT 0 COMMENT '同级排序，升序',
  `hidden`         tinyint(1)   NOT NULL DEFAULT 0 COMMENT '1=侧边栏隐藏',
  PRIMARY KEY (`id`),
  KEY `idx_parent` (`parent_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='菜单树(后端下发，前端动态路由+排序)';
```

**字段对齐前端 `flatten`**：返回 JSON 键为 `id/parentId/name/path/component/redirect/meta{title,icon}/sort`，与 §3.3 前端路由代码中的 `mockMenus` 结构一致，前端 `flatten()` 零改动。

### 14.7.2 数据示例

```sql
INSERT INTO menus (id, parent_id, name, path, component, redirect, permission_key, meta_title, meta_icon, sort) VALUES
-- 顶级（排序 10/20/30/15）
 (1, 0, 'Shipment', '/shipment',  NULL, '/shipment/orders',  NULL, '发货管理', 'Message', 10),
 (2, 0, 'System',   '/system',    NULL, '/system/user/list', NULL, '系统管理', 'Tools',    20),
 (3, 0, 'Settings', '/settings',  NULL, '/settings/profile', NULL, '设置',     'Setting',  30),
 (4, 0, 'Test',     '/test_api',      NULL, '/test_api',             NULL, '测试无子集', 'Message', 15),
-- Shipment 子项
 (11, 1, 'OrderList',  'orders', 'order_page/OrderList',       NULL, 'order:view',       '订单列表', 'Document', 10),
 (12, 1, 'LabelPrint', 'labels', 'labels_print/LabelsPrint',  NULL, 'label:download',   '面单打印', 'Printer',  20),
-- System 子项（多级嵌套）
 (21, 2, 'UserManage', 'user',  NULL, '/system/user/list', NULL, '用户管理', 'User', 10),
 (211,21, 'UserList',  'list',  'system/user/UserList',  NULL, 'system:user:view',  '用户列表',  'List', 10),
 (212,21, 'UserLists', 'lists', 'system/user/UserLists', NULL, 'system:user:view2', '用户列表s', 'List', 20),
 (22, 2, 'UserManages','users', NULL, '/system/users',    NULL, '用户名称', 'User', 20),
-- Settings 子项（单二级）
 (31, 3, 'Profile', 'profile', 'settings/Profile', NULL, 'settings:profile:view', '个人中心', 'UserFilled', 10);
```

> ⚠️ 原始需求示例中 `System` 下两个节点都写作 `id:21`（UserManage / UserManages），真实数据 `id` 必须全局唯一（PK），否则树会错乱——此为示例笔误，上表已修正为 `21/22`。

### 14.7.3 后端 `/api/auth/menus`（查库版，带排序 + component）

查询按 `parent_id, sort, id` 统一排序后拼树，再用 §14.6.6 的 `filter_menu` 思路按 `perms` 过滤（扩展支持 `component`/`name`/`redirect`）：

```python
# shipment_api/routers/auth.py
@router.get("/api/auth/menus")
async def get_menus(claims: dict = Depends(get_claims), db = Depends(get_db)):
    perms = set(claims.get("perms", []))
    rows = (await db.execute(
        select(Menu).order_by(Menu.parent_id, Menu.sort, Menu.id)
    )).scalars().all()
    tree = build_tree(rows)          # parent_id 分组拼嵌套，同级已按 sort 有序
    return filter_menu(tree, perms)  # 复用 §14.6.6 的递归过滤（扩展字段）
```

`build_tree` 将扁平行按 `parent_id` 挂成 `children`；因 `rows` 已排序，`children` 天然有序。`filter_menu` 逻辑见 §14.6.6：目录节点（`permission_key` 为 NULL 且无自身操作）仅在有子项被保留时才保留。

返回示例（管理员，字段与前端 `flatten` 兼容）：

```json
[
  {"id":1,"parentId":0,"name":"Shipment","path":"/shipment","redirect":"/shipment/orders",
   "meta":{"title":"发货管理","icon":"Message"},"sort":10,
   "children":[
     {"id":11,"parentId":1,"name":"OrderList","path":"orders","component":"order_page/OrderList",
      "meta":{"title":"订单列表","icon":"Document"},"sort":10}
   ]},
  {"id":4,"parentId":0,"name":"Test","path":"/test_api","redirect":"/test_api",
   "meta":{"title":"测试无子集","icon":"Message"},"sort":15},
  {"id":2,"parentId":0,"name":"System","path":"/system","redirect":"/system/user/list",
   "meta":{"title":"系统管理","icon":"Tools"},"sort":20,
   "children":[
     {"id":21,"parentId":2,"name":"UserManage","path":"user","redirect":"/system/user/list",
      "meta":{"title":"用户管理","icon":"User"},"sort":10,
      "children":[
        {"id":211,"parentId":21,"name":"UserList","path":"list","component":"system/user/UserList",
         "meta":{"title":"用户列表","icon":"List"},"sort":10}
      ]}
   ]}
]
```

### 14.7.4 前端对接（替换 `mockMenus`）

登录成功后拉菜单 → `flatten` → `addRoute`；前端 `flatten()` / `resolve()` / `import.meta.glob` 那段**零改动**（字段已对齐）：

```ts
// 登录成功后
const { data } = await http.get('/auth/menus')
const routes = flatten(data)            // 复用 §前端路由代码的 flatten()
routes.forEach(r => router.addRoute(r))  // 动态挂载
useAuthStore().menus = data             // 侧边栏渲染（替代 mockMenus）
```

路由守卫（§14.6.5/6 思路，按后端下发菜单收敛可访问路径）：

```ts
const allowedPaths = computed(() =>
  auth.menus.flatMap(m => [m.path, ...(m.children ?? []).map(c => c.path)]))
router.beforeEach((to) => {
  if (!allowedPaths.value.includes(to.path) && to.path !== '/403') return '/403'
})
```

### 14.7.5 排序实现

- **单一数据源**：排序在**后端** `ORDER BY parent_id, sort, id` 一次性排好下发，前端直接按数组顺序渲染，**不在前端二次排序**（避免前后端各排一份导致不一致）。这与 §14.6「权限是数据不是结构、前后端单一权威源」理念一致。
- **sort 取值约定**：同级用 `10/20/30…` 步进（不要 `1/2/3` 连续），中间插入新菜单给 `15` 即可，无需改动其他行。
- **前端兜底（可选）**：若担心来源顺序被打乱，渲染前可对 `children` 按 `sort` 升序兜底排序（后端已排，通常可省）。
- **后台拖拽排序（可选升级）**：新增更新 `sort` 的接口，拖拽后把新 `sort` 传回，排序变成纯数据操作（与 §14.6.8「权限是数据不是结构」原则一致）：

```python
@router.put("/api/menus/{menu_id}")
async def update_menu(menu_id: int, body: dict, db = Depends(get_db)):
    await db.execute(update(Menu).where(Menu.id == menu_id).values(sort=body["sort"]))
    await db.commit()
    return {"ok": True}
```

### 14.7.6 与 §14.6 的衔接 / 红线

- **权限模型不变**：仍 `users + user_permissions` 行级方案（§14.6.1 / §14.6.8），**不做 RBAC roles 表**。新增菜单节点只需插入 `menus` 行 + 给相应用户插 `user_permissions` 行（如 `system:user:view`），表结构不动。
- **接口红线仍在后端**：8 个业务动作端口挂 `require_perm`（§14.6.4），与菜单可见性解耦：

```python
@router.post("/api/orders/{oid}/ship",     dependencies=[Depends(require_perm("ship:create"))])
@router.post("/api/orders/{oid}/return",   dependencies=[Depends(require_perm("return:create"))])
@router.get ("/api/orders/{oid}/label",    dependencies=[Depends(require_perm("label:download"))])
@router.get ("/api/orders/{oid}/qr",       dependencies=[Depends(require_perm("qr:download"))])
@router.post("/api/orders/batch-ship",     dependencies=[Depends(require_perm("ship:batch"))])
@router.post("/api/orders/batch-return",   dependencies=[Depends(require_perm("return:batch"))])
@router.post("/api/orders/batch-label",    dependencies=[Depends(require_perm("label:download"))])
@router.post("/api/orders/batch-qr",       dependencies=[Depends(require_perm("qr:download"))])
```

- **前端菜单只是 UX**：即使有人手改 `menus` 伪造出无权菜单项，点到对应 `/api/...` 仍被后端 403 拦截（与 §14.6.6 红线提醒一致）。
