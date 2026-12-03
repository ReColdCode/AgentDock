-- AgentDock P1：平台库 + 专用账号（服务器手动灌入，同 03/04 模式）
-- 最小权限：agentdock_app 只授 agentdock.*（平台应用不裸奔 root）
-- 密码占位符 SET_ME_IN_ENV 由服务器侧 sed 替换（与 LITELLM_MASTER_KEY 同法，不进 git）
CREATE DATABASE IF NOT EXISTS `agentdock` DEFAULT CHARACTER SET utf8mb4;

CREATE USER IF NOT EXISTS 'agentdock_app'@'%' IDENTIFIED BY 'SET_ME_IN_ENV';
GRANT SELECT, INSERT, UPDATE, DELETE ON `agentdock`.* TO 'agentdock_app'@'%';
FLUSH PRIVILEGES;

-- 表结构由 platform 的 SQLAlchemy create_all 启动时创建（init_models）
