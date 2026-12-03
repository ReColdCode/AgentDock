-- AgentDock 阶段1 Task5 种子数据：运营域用户/地址/购物车
-- 手动灌入（同 03）：SET NAMES 必须有（entrypoint 客户端默认 latin1，见 docs/notes/02）
SET NAMES utf8mb4;

-- 种子用户：密码统一 agent123（BCrypt $2a$，Spring Security PasswordEncoder.matches 可验）
-- hash 由本地 python bcrypt 生成，明文不入 git 之外的任何库表
USE `hm-user`;
TRUNCATE TABLE `user`;
TRUNCATE TABLE `address`;
INSERT INTO `user` (`id`, `username`, `password`, `phone`, `balance`, `status`) VALUES
(1, 'jack', '$2a$10$nwotY9Lg6GQn8C434l4iAOjezWMAbahrWy19b8BKwfwI27Hs/CNaO', '13800000001', 10000000, 1),
(2, 'ops',  '$2a$10$nwotY9Lg6GQn8C434l4iAOjezWMAbahrWy19b8BKwfwI27Hs/CNaO', '13800000002', 0, 1);

INSERT INTO `address` (`id`, `user_id`, `province`, `city`, `town`, `street`, `contact`, `mobile`, `is_default`, `notes`) VALUES
(1, 1, '北京市', '北京市', '海淀区', '学院路37号 北门', '李杰', '13800000001', 1, '工作日可收'),
(2, 1, '广东省', '深圳市', '南山区', '科技园南路 深圳湾科技生态园', '李杰', '13800000001', 0, '');

-- jack 的购物车（快照字段取自 02-seed 的 item 1/9；item 表 TRUNCATE 后 id 从 1 起）
USE `hm-cart`;
TRUNCATE TABLE `cart`;
INSERT INTO `cart` (`user_id`, `item_id`, `num`, `name`, `spec`, `price`, `image`) VALUES
(1, 1, 2, '小米 Redmi Buds6 悦耳版 蓝牙耳机', '白色 入耳式',   19900, ''),
(1, 9, 1, '罗技 MX Keys S 键盘',             '无线 石墨黑',    79900, '');

-- 订单/支付单不种子：让 mall-user-assistant 的 order.create 真实生成第一单（Task5 验收素材）
