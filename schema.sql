-- ============================================================
-- AML 反洗钱系统 - 数据库表结构
-- ============================================================

-- 创建数据库（根据你的实际情况修改数据库名）
CREATE DATABASE IF NOT EXISTS aml_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE aml_db;

-- 交易记录表
DROP TABLE IF EXISTS transactions;
CREATE TABLE transactions (
    id              INT PRIMARY KEY AUTO_INCREMENT,
    transaction_id  VARCHAR(100) UNIQUE NOT NULL,
    user_id         VARCHAR(50) NOT NULL,
    amount          DECIMAL(15,2) NOT NULL,
    transaction_type VARCHAR(50),
    from_account    VARCHAR(50),
    to_account      VARCHAR(50),
    timestamp       DATETIME NOT NULL,
    location        VARCHAR(100),
    ip_address      VARCHAR(50),
    device_id       VARCHAR(100),
    status          VARCHAR(20) DEFAULT 'normal'
);

-- 创建索引（提高查询速度）
CREATE INDEX idx_user_id ON transactions(user_id);
CREATE INDEX idx_timestamp ON transactions(timestamp);
CREATE INDEX idx_status ON transactions(status);

-- ============================================================
-- 测试数据（可选）
-- ============================================================

-- 插入测试用户数据（根据你的实际数据修改）
INSERT INTO transactions (transaction_id, user_id, amount, transaction_type, from_account, to_account, timestamp, location, status) VALUES
('test_001', 'USER_001', 100000.00, 'transfer', 'EXT_ACC_001', 'ACC_001', NOW(), '上海', 'normal'),
('test_002', 'USER_001', 98000.00, 'transfer', 'ACC_001', 'EXT_ACC_002', DATE_ADD(NOW(), INTERVAL 25 MINUTE), '上海', 'normal');

-- 查看数据
SELECT * FROM transactions LIMIT 10;