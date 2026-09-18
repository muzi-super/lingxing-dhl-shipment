CREATE DATABASE `shipment_service` /*!40100 DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci */ /*!80016 DEFAULT ENCRYPTION='N' */;


-- shipment_service.return_labels 定义

CREATE TABLE `return_labels` (
  `id` bigint unsigned NOT NULL AUTO_INCREMENT COMMENT '退货面单主键',
  `order_id` bigint unsigned NOT NULL COMMENT '关联主表 orders.id（不设 DB 外键,逻辑关联）',
  `receiver_id` varchar(32) NOT NULL COMMENT '退货接收方标识(如 deu)',
  `tracking_no` varchar(64) DEFAULT NULL COMMENT '退货运单号(回填)',
  `platform_order_id` varchar(64) NOT NULL COMMENT '平台单号',
  `label_status` varchar(32) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL DEFAULT 'R01' COMMENT '状态: R01-新建',
  `validation_messages` longtext COMMENT 'DHL 返回报错信息(validationMessages)',
  `label_base64` mediumtext COMMENT 'DHL 返回退货面单 PDF 的 BASE64',
  `qr_label_base64` mediumtext COMMENT '退货二维码 BASE64(退货专用)',
  `raw_json` json DEFAULT NULL COMMENT '调用 DHL 退货接口的原始报文(请求/响应)',
  `created_by` varchar(64) DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_by` varchar(64) DEFAULT NULL,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_return_order` (`order_id`),
  KEY `idx_tracking` (`tracking_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='退货快递面单子表(含退货二维码)';

-- shipment_service.ship_orders 定义

CREATE TABLE `ship_orders` (
  `id` bigint unsigned NOT NULL AUTO_INCREMENT COMMENT '订单主键',
  `order_no` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '领星订单号(领星唯一,去重键,UPSERT 依据)',
  `store_id` varchar(32) DEFAULT NULL COMMENT '店铺ID(多店铺区分,可选)',
  `store_name` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL COMMENT '店铺名称(多店铺区分,可选)',
  `platform` varchar(16) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL DEFAULT '10025' COMMENT '来源平台码: 10025=otto / 10036=kaufland / 10003=ebay / 10002=Shopify 等(领星多平台字段,见 apidoc.lingxing.com#/docs/MultiPlatform/V2/MultiPlatOrderV2)',
  `platform_order_id` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '平台原始订单号(溯源/对账用,非唯一约束)',
  `order_status` varchar(32) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL DEFAULT 'S01' COMMENT '状态: S01-新建，S02-获取面单，S03-已获取面单，S04获取退货单，S05已获取退货单，S06完成，S09-失败',
  `ship_date` date DEFAULT NULL COMMENT '发货日期(不能为过去)',
  `seller_name` varchar(128) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL COMMENT '卖家名称 (shipper.name1)',
  `seller_street` varchar(128) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL COMMENT '卖家街道',
  `seller_house` varchar(16) DEFAULT NULL COMMENT '卖家门牌号(允许 1a)',
  `seller_postal` varchar(16) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL COMMENT '卖家邮编',
  `seller_city` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL COMMENT '卖家城市',
  `seller_country` varchar(16) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT 'DE' COMMENT '卖家国家 ISO-3',
  `seller_contact` varchar(128) DEFAULT NULL COMMENT '卖家联系人',
  `seller_email` varchar(128) DEFAULT NULL COMMENT '卖家邮箱',
  `receiver_name` varchar(128) NOT NULL COMMENT '买家姓名',
  `receiver_mobile` varchar(128) NOT NULL COMMENT '电话',
  `receiver_email` varchar(128) NOT NULL COMMENT '买家邮箱',
  `receiver_country_code` varchar(16) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL DEFAULT 'DE' COMMENT '买家国家 ISO-3',
  `receiver_city` varchar(64) NOT NULL COMMENT '买家城市',
  `receiver_state_or_region` varchar(128) NOT NULL COMMENT '买家州或地区',
  `receiver_address_line1` varchar(128) NOT NULL COMMENT '地址行1',
  `receiver_address_line2` varchar(128) NOT NULL COMMENT '地址行2',
  `receiver_address_line3` varchar(128) DEFAULT NULL COMMENT '地址行3',
  `receiver_district` varchar(32) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL COMMENT '买家地区',
  `postal_code` varchar(128) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL COMMENT '买家邮编',
  `doorplate_no` varchar(128) DEFAULT NULL COMMENT '买家门牌号',
  `company_name` varchar(128) DEFAULT NULL COMMENT '公司名称',
  `address_type` varchar(128) DEFAULT NULL COMMENT '地址类型',
  `pkg_dim_height` decimal(8,2) DEFAULT NULL COMMENT '高(cm)',
  `pkg_dim_length` decimal(8,2) DEFAULT NULL COMMENT '长(cm)',
  `pkg_dim_width` decimal(8,2) DEFAULT NULL COMMENT '宽(cm)',
  `pkg_weight_value` decimal(10,3) DEFAULT NULL COMMENT '重量值 g',
  `raw_json` json DEFAULT NULL COMMENT '订单原始报文(领星返回,应用层写入)',
  `error_message` text COMMENT '退货处理失败时的报错信息, 供前端展示(S04 重试中/S09 终态时显示)',
  `created_by` varchar(64) DEFAULT NULL COMMENT '更新用户',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_by` varchar(64) DEFAULT NULL COMMENT '更新用户',
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_order_no` (`order_no`),
  KEY `idx_platform_order_id` (`platform_order_id`),
  KEY `idx_status_created` (`order_status`,`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='订单主表(集中卖家/买家/包裹信息，子表零冗余)';

-- shipment_service.shipment_labels 定义

CREATE TABLE `shipment_labels` (
  `id` bigint unsigned NOT NULL AUTO_INCREMENT COMMENT '面单主键',
  `order_id` bigint unsigned NOT NULL COMMENT '关联主表 orders.id（不设 DB 外键,逻辑关联）',
  `product` varchar(16) NOT NULL COMMENT '产品代码: V01PAK(国内)/V53WPAK(国际)',
  `billing_number` varchar(20) NOT NULL COMMENT '计费号 14位 = EKP(10)+Verfahren(2)+Teilnahme(2)',
  `tracking_no` varchar(64) DEFAULT NULL COMMENT '运单号(创建后回填)',
  `platform_order_id` varchar(64) NOT NULL COMMENT '平台单号',
  `label_status` varchar(32) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL DEFAULT 'L01' COMMENT '状态: L01-新建',
  `validation_messages` longtext COMMENT 'DHL 返回报错信息(validationMessages)',
  `label_base64` mediumtext COMMENT 'DHL 返回面单 PDF 的 BASE64',
  `raw_json` json DEFAULT NULL COMMENT '调用 DHL 发货接口的原始报文(请求/响应)',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `created_by` varchar(64) DEFAULT NULL,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `updated_by` varchar(64) DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_ship_order` (`order_id`),
  KEY `idx_billing` (`billing_number`),
  KEY `idx_tracking` (`tracking_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='发货快递面单子表(1:N,支持拆单)';

-- shipment_service.sys_menus 定义

CREATE TABLE `sys_menus` (
  `id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `parent_id` bigint unsigned NOT NULL DEFAULT '0' COMMENT '0=顶级(对应前端 parentId:0)',
  `name` varchar(64) NOT NULL COMMENT '路由 name，如 OrderList',
  `path` varchar(128) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '路由本身：URL #/system 能访问，靠它配置',
  `component` varchar(128) DEFAULT NULL COMMENT '组件串 order_page/OrderList，仅叶子有',
  `redirect` varchar(128) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL COMMENT '是"重定向"​：当你访问 #/system（一个目录节点，没有 component、没有页面可渲染）时，vue-router 会自动跳转到 redirect 指向的地址（/system/user/list）',
  `permission_key` varchar(40) DEFAULT NULL COMMENT '绑定的权限key；目录节点可NULL',
  `meta_title` varchar(64) NOT NULL COMMENT '对应 meta.title',
  `meta_icon` varchar(32) DEFAULT NULL COMMENT '对应 meta.icon',
  `sort` int NOT NULL DEFAULT '0' COMMENT '同级排序，升序',
  `hidden` tinyint(1) NOT NULL DEFAULT '0' COMMENT '1=侧边栏隐藏',
  PRIMARY KEY (`id`),
  KEY `idx_parent` (`parent_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='菜单树(后端下发，前端动态路由+排序)';

-- 基础菜单数据
INSERT INTO sys_menus (parent_id,name,`path`,component,redirect,permission_key,meta_title,meta_icon,sort,hidden) VALUES
	 (0,'Shipment','/shipment',NULL,'/shipment/orders',NULL,'订单管理','Message',10,0),
	 (0,'System','/system','',NULL,'system:admin','系统管理','Tools',90,0),
	 (0,'Settings','/settings','',NULL,'system:setting','设置','Setting',95,0),
	 (0,'Test','/test_api','',NULL,NULL,'测试无子集','Message',15,1),
	 (1,'OrderList','orders','order_page/OrderList',NULL,'order:view','订单列表','Document',10,0),
	 (1,'LabelPrint','labels','labels_print/LabelsPrint',NULL,'label:download','面单打印','Printer',20,0),
	 (0,'UserManage','/user',NULL,NULL,NULL,'用户管理','User',80,0),
	 (7,'UserList','list','system/user/UserList',NULL,'system:user:view','用户列表','List',10,0),
	 (7,'UserManages','name',NULL,NULL,NULL,'用户名称','User',20,1),
	 (0,'Profile','/profile','settings/Profile',NULL,'settings:profile:view','个人中心','UserFilled',99,1);


-- shipment_service.user_permissions 定义

CREATE TABLE `user_permissions` (
  `id` bigint unsigned NOT NULL AUTO_INCREMENT COMMENT '权限行主键',
  `user_id` bigint unsigned NOT NULL COMMENT '逻辑关联 users.id',
  `permission_key` varchar(40) NOT NULL COMMENT '权限标识',
  `granted` tinyint(1) NOT NULL DEFAULT '1' COMMENT '1=有权 0=无',
  `remark` varchar(256) NOT NULL COMMENT '备注',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_user_perm` (`user_id`,`permission_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='用户权限表';

-- 基础权限数据
INSERT INTO user_permissions (user_id,permission_key,`granted`,remark,created_at) VALUES
	 (0,'label:download',1,'批量下载/下载发货单','2026-09-14 09:19:38'),
	 (0,'order:view',1,'订单列表','2026-09-14 09:19:38'),
	 (0,'qr:download',1,'批量下载/下载退货单','2026-09-14 09:19:38'),
	 (0,'return:batch',1,'批量创建退货单','2026-09-14 09:19:38'),
	 (0,'return:create',1,'创建退货单','2026-09-14 09:19:38'),
	 (0,'settings:profile:view',1,'个人中心/修改密码界面','2026-09-16 11:13:40'),
	 (0,'ship:batch',1,'批量创建发货单','2026-09-14 09:19:38'),
	 (0,'ship:create',1,'创建发货单','2026-09-14 09:19:38'),
	 (0,'system:admin',1,'用户列表API/用户修改密码/修改权限/删除用户','2026-09-14 09:19:38'),
	 (0,'system:setting',1,'设置','2026-09-14 09:19:38'),
	 (0,'system:user:add',1,'用户列表添加按钮','2026-09-15 14:27:46'),
	 (0,'system:user:delete',1,'用户列表删除按钮','2026-09-15 14:27:46'),
	 (0,'system:user:update',1,'用户列表更新按钮','2026-09-15 14:27:46'),
	 (0,'system:user:view',1,'用户列表','2026-09-14 09:19:38');


-- shipment_service.users 定义

CREATE TABLE `users` (
  `id` bigint unsigned NOT NULL AUTO_INCREMENT COMMENT '用户主键',
  `username` varchar(64) NOT NULL COMMENT '登录用户名(唯一)',
  `passwd` varchar(256) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT 'bcrypt 哈希+盐',
  `is_delete` tinyint(1) NOT NULL DEFAULT '0' COMMENT '软删除: 0=正常 1=已删',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_username` (`username`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='系统用户表(软删除)';
