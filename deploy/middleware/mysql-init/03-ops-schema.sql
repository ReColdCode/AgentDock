-- AgentDock 阶段1 Task5：运营域四库业务表（按各服务 PO 逐字段翻译）
-- 库归属（DB-per-service）：hm-user=user/address  hm-cart=cart
--                          hm-trade=order/order_detail/order_logistics  hm-pay=pay_order
-- 注意：本目录只在数据卷【首次启动】时自动执行；本文件需手动灌入：
--   docker exec -i agentdock-mysql sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" \
--     --default-character-set=utf8mb4' < 03-ops-schema.sql   （编码教训见 docs/notes/02）
SET NAMES utf8mb4;

-- ============ hm-user（User.java / Address.java） ============
USE `hm-user`;

CREATE TABLE IF NOT EXISTS `user` (
  `id`          BIGINT       NOT NULL AUTO_INCREMENT COMMENT '用户id',
  `username`    VARCHAR(48)  NOT NULL                COMMENT '用户名',
  `password`    VARCHAR(64)  NOT NULL                COMMENT '密码（BCrypt hash，60字符）',
  `phone`       VARCHAR(32)  DEFAULT ''              COMMENT '注册手机号',
  `balance`     INT          NOT NULL DEFAULT 0      COMMENT '账户余额（分）',
  `status`      TINYINT      NOT NULL DEFAULT 1      COMMENT '状态 @EnumValue：0冻结 1正常',
  `create_time` DATETIME     DEFAULT CURRENT_TIMESTAMP,
  `update_time` DATETIME     DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_username` (`username`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户表（User.java）';

-- Address.java 无时间戳字段，照实不加（MyBatis-Plus 只映射 PO 声明的列）
CREATE TABLE IF NOT EXISTS `address` (
  `id`         BIGINT       NOT NULL AUTO_INCREMENT,
  `user_id`    BIGINT       NOT NULL COMMENT '用户ID',
  `province`   VARCHAR(64)  DEFAULT '' COMMENT '省',
  `city`       VARCHAR(64)  DEFAULT '' COMMENT '市',
  `town`       VARCHAR(64)  DEFAULT '' COMMENT '县/区',
  `street`     VARCHAR(128) DEFAULT '' COMMENT '详细地址',
  `contact`    VARCHAR(32)  DEFAULT '' COMMENT '联系人',
  `mobile`     VARCHAR(32)  DEFAULT '' COMMENT '手机',
  `is_default` TINYINT      NOT NULL DEFAULT 0 COMMENT '1默认 0否',
  `notes`      VARCHAR(256) DEFAULT '' COMMENT '备注',
  PRIMARY KEY (`id`),
  KEY `idx_user` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='收货地址表（Address.java）';

-- ============ hm-cart（Cart.java） ============
USE `hm-cart`;

-- name/spec/price/image 是下单时刻的商品快照，不回查商品表（防改价/改名影响历史记录）
CREATE TABLE IF NOT EXISTS `cart` (
  `id`          BIGINT       NOT NULL AUTO_INCREMENT COMMENT '购物车条目id',
  `user_id`     BIGINT       NOT NULL COMMENT '用户id',
  `item_id`     BIGINT       NOT NULL COMMENT 'sku商品id',
  `num`         INT          NOT NULL DEFAULT 1 COMMENT '购买数量',
  `name`        VARCHAR(256) DEFAULT '' COMMENT '商品标题（快照）',
  `spec`        VARCHAR(512) DEFAULT '' COMMENT '规格（快照）',
  `price`       INT          NOT NULL DEFAULT 0 COMMENT '价格，单位分（快照）',
  `image`       VARCHAR(512) DEFAULT '' COMMENT '商品图片（快照）',
  `create_time` DATETIME     DEFAULT CURRENT_TIMESTAMP,
  `update_time` DATETIME     DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_user` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='购物车表（Cart.java）';

-- ============ hm-trade（Order.java / OrderDetail.java / OrderLogistics.java） ============
USE `hm-trade`;

-- `order` 是 MySQL 关键字，必须反引号（PO @TableName("`order`") 同理）
-- id 为 IdType.ASSIGN_ID：应用侧雪花算法生成，DB 不设 AUTO_INCREMENT（分布式 ID，分库下自增会冲突）
CREATE TABLE IF NOT EXISTS `order` (
  `id`           BIGINT   NOT NULL COMMENT '订单id（雪花算法，应用生成）',
  `total_fee`    INT      NOT NULL DEFAULT 0 COMMENT '总金额（分）',
  `payment_type` TINYINT  NOT NULL DEFAULT 1 COMMENT '支付类型 1支付宝 2微信 3扣减余额',
  `user_id`      BIGINT   NOT NULL COMMENT '用户id',
  `status`       TINYINT  NOT NULL DEFAULT 1 COMMENT '1未付款 2已付款未发货 3已发货 4交易成功 5交易取消 6已评价',
  `create_time`  DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '下单时间',
  `pay_time`     DATETIME DEFAULT NULL COMMENT '支付时间',
  `consign_time` DATETIME DEFAULT NULL COMMENT '发货时间',
  `end_time`     DATETIME DEFAULT NULL COMMENT '交易完成时间',
  `close_time`   DATETIME DEFAULT NULL COMMENT '交易关闭时间',
  `comment_time` DATETIME DEFAULT NULL COMMENT '评价时间',
  `update_time`  DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_user` (`user_id`),
  KEY `idx_status` (`status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='订单表（Order.java）';

CREATE TABLE IF NOT EXISTS `order_detail` (
  `id`          BIGINT       NOT NULL AUTO_INCREMENT,
  `order_id`    BIGINT       NOT NULL COMMENT '订单id',
  `item_id`     BIGINT       NOT NULL COMMENT 'sku商品id',
  `num`         INT          NOT NULL DEFAULT 1 COMMENT '购买数量',
  `name`        VARCHAR(256) DEFAULT '' COMMENT '商品标题（快照）',
  `spec`        VARCHAR(512) DEFAULT '' COMMENT '规格（快照）',
  `price`       INT          NOT NULL DEFAULT 0 COMMENT '成交单价，分（快照）',
  `image`       VARCHAR(512) DEFAULT '' COMMENT '商品图片（快照）',
  `create_time` DATETIME     DEFAULT CURRENT_TIMESTAMP,
  `update_time` DATETIME     DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_order` (`order_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='订单详情表（OrderDetail.java）';

CREATE TABLE IF NOT EXISTS `order_logistics` (
  `order_id`         BIGINT       NOT NULL COMMENT '订单id（一对一，IdType.INPUT 由应用写入）',
  `logistics_number` VARCHAR(64)  DEFAULT '' COMMENT '物流单号',
  `logistics_company` VARCHAR(64) DEFAULT '' COMMENT '物流公司名称',
  `contact`          VARCHAR(32)  DEFAULT '' COMMENT '收件人',
  `mobile`           VARCHAR(32)  DEFAULT '' COMMENT '收件人手机号',
  `province`         VARCHAR(64)  DEFAULT '' COMMENT '省',
  `city`             VARCHAR(64)  DEFAULT '' COMMENT '市',
  `town`             VARCHAR(64)  DEFAULT '' COMMENT '区',
  `street`           VARCHAR(128) DEFAULT '' COMMENT '街道',
  `create_time` DATETIME DEFAULT CURRENT_TIMESTAMP,
  `update_time` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`order_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='订单物流表（OrderLogistics.java）';

-- ============ hm-pay（PayOrder.java） ============
USE `hm-pay`;

CREATE TABLE IF NOT EXISTS `pay_order` (
  `id`              BIGINT        NOT NULL COMMENT '支付单id（雪花算法，应用生成）',
  `biz_order_no`    BIGINT        DEFAULT NULL COMMENT '业务订单号（hm-trade.order.id）',
  `pay_order_no`    BIGINT        DEFAULT NULL COMMENT '支付单号',
  `biz_user_id`     BIGINT        DEFAULT NULL COMMENT '支付用户id',
  `pay_channel_code` VARCHAR(32)  DEFAULT '' COMMENT '支付渠道编码',
  `amount`          INT           NOT NULL DEFAULT 0 COMMENT '支付金额（分）',
  `pay_type`        TINYINT       DEFAULT NULL COMMENT '1h5 2小程序 3公众号 4扫码 5余额支付',
  `status`          TINYINT       NOT NULL DEFAULT 1 COMMENT '0待提交 1待支付 2超时/取消 3支付成功',
  `expand_json`     VARCHAR(1024) DEFAULT NULL COMMENT '渠道扩展字段',
  `result_code`     VARCHAR(64)   DEFAULT NULL COMMENT '第三方业务码',
  `result_msg`      VARCHAR(128)  DEFAULT NULL COMMENT '第三方提示信息',
  `pay_success_time` DATETIME     DEFAULT NULL COMMENT '支付成功时间',
  `pay_over_time`   DATETIME     DEFAULT NULL COMMENT '支付超时时间',
  `qr_code_url`     VARCHAR(512)  DEFAULT NULL COMMENT '支付二维码链接',
  `create_time` DATETIME DEFAULT CURRENT_TIMESTAMP,
  `update_time` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `creater`    BIGINT DEFAULT NULL COMMENT '创建人',
  `updater`    BIGINT DEFAULT NULL COMMENT '更新人',
  `is_delete`  TINYINT(1) NOT NULL DEFAULT 0 COMMENT '逻辑删除',
  PRIMARY KEY (`id`),
  KEY `idx_biz_order_no` (`biz_order_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='支付订单表（PayOrder.java）';
