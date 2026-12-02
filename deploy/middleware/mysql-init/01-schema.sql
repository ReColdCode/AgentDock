-- AgentDock 阶段0 数据库结构
-- 依据：item-service Item.java 翻译 + Seata AT 每业务库 undo_log
-- 注意：本文件只在 MySQL 数据卷为空的【首次启动】自动执行（按文件名字典序）

CREATE DATABASE IF NOT EXISTS `hm-item`  DEFAULT CHARACTER SET utf8mb4;
CREATE DATABASE IF NOT EXISTS `hm-user`  DEFAULT CHARACTER SET utf8mb4;
CREATE DATABASE IF NOT EXISTS `hm-cart`  DEFAULT CHARACTER SET utf8mb4;
CREATE DATABASE IF NOT EXISTS `hm-trade` DEFAULT CHARACTER SET utf8mb4;
CREATE DATABASE IF NOT EXISTS `hm-pay`   DEFAULT CHARACTER SET utf8mb4;

-- ============ 商品表（对应 item-service Item.java） ============
USE `hm-item`;
CREATE TABLE `item` (
  `id`            BIGINT       NOT NULL AUTO_INCREMENT COMMENT '商品id',
  `name`          VARCHAR(256) NOT NULL                COMMENT 'SKU名称',
  `price`         INT          NOT NULL                COMMENT '价格（分）',
  `stock`         INT          NOT NULL DEFAULT 0      COMMENT '库存数量',
  `image`         VARCHAR(512) DEFAULT ''              COMMENT '商品图片',
  `category`      VARCHAR(64)  DEFAULT ''              COMMENT '类目名称',
  `brand`         VARCHAR(64)  DEFAULT ''              COMMENT '品牌名称',
  `spec`          VARCHAR(512) DEFAULT ''              COMMENT '规格',
  `sold`          INT          NOT NULL DEFAULT 0      COMMENT '销量',
  `comment_count` INT          NOT NULL DEFAULT 0      COMMENT '评论数',
  `isAD`          TINYINT(1)   NOT NULL DEFAULT 0      COMMENT '是否推广广告（PO显式列名，照抄）',
  `status`        INT          NOT NULL DEFAULT 1      COMMENT '商品状态 1-正常 2-下架 3-删除',
  `create_time`   DATETIME     DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `update_time`   DATETIME     DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `creater`       BIGINT       DEFAULT NULL            COMMENT '创建人',
  `updater`       BIGINT       DEFAULT NULL            COMMENT '修改人',
  PRIMARY KEY (`id`),
  KEY `idx_update_time` (`update_time`)  -- 分页接口默认按 update_time 排序
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='商品表';

-- ============ Seata AT undo_log（每业务库一份，结构相同） ============
CREATE TABLE `hm-item`.`undo_log` (
  `branch_id`     BIGINT      NOT NULL,
  `xid`           VARCHAR(128) NOT NULL,
  `context`       VARCHAR(128) NOT NULL,
  `rollback_info` LONGBLOB    NOT NULL,
  `log_status`    INT         NOT NULL,
  `log_created`   DATETIME(6) NOT NULL,
  `log_modified`  DATETIME(6) NOT NULL,
  UNIQUE KEY `ux_undo_log` (`xid`, `branch_id`)
) ENGINE=InnoDB COMMENT='seata AT 反向补偿日志';

CREATE TABLE `hm-user`.`undo_log` (
  `branch_id`     BIGINT      NOT NULL,
  `xid`           VARCHAR(128) NOT NULL,
  `context`       VARCHAR(128) NOT NULL,
  `rollback_info` LONGBLOB    NOT NULL,
  `log_status`    INT         NOT NULL,
  `log_created`   DATETIME(6) NOT NULL,
  `log_modified`  DATETIME(6) NOT NULL,
  UNIQUE KEY `ux_undo_log` (`xid`, `branch_id`)
) ENGINE=InnoDB COMMENT='seata AT 反向补偿日志';

CREATE TABLE `hm-cart`.`undo_log` (
  `branch_id`     BIGINT      NOT NULL,
  `xid`           VARCHAR(128) NOT NULL,
  `context`       VARCHAR(128) NOT NULL,
  `rollback_info` LONGBLOB    NOT NULL,
  `log_status`    INT         NOT NULL,
  `log_created`   DATETIME(6) NOT NULL,
  `log_modified`  DATETIME(6) NOT NULL,
  UNIQUE KEY `ux_undo_log` (`xid`, `branch_id`)
) ENGINE=InnoDB COMMENT='seata AT 反向补偿日志';

CREATE TABLE `hm-trade`.`undo_log` (
  `branch_id`     BIGINT      NOT NULL,
  `xid`           VARCHAR(128) NOT NULL,
  `context`       VARCHAR(128) NOT NULL,
  `rollback_info` LONGBLOB    NOT NULL,
  `log_status`    INT         NOT NULL,
  `log_created`   DATETIME(6) NOT NULL,
  `log_modified`  DATETIME(6) NOT NULL,
  UNIQUE KEY `ux_undo_log` (`xid`, `branch_id`)
) ENGINE=InnoDB COMMENT='seata AT 反向补偿日志';

CREATE TABLE `hm-pay`.`undo_log` (
  `branch_id`     BIGINT      NOT NULL,
  `xid`           VARCHAR(128) NOT NULL,
  `context`       VARCHAR(128) NOT NULL,
  `rollback_info` LONGBLOB    NOT NULL,
  `log_status`    INT         NOT NULL,
  `log_created`   DATETIME(6) NOT NULL,
  `log_modified`  DATETIME(6) NOT NULL,
  UNIQUE KEY `ux_undo_log` (`xid`, `branch_id`)
) ENGINE=InnoDB COMMENT='seata AT 反向补偿日志';
