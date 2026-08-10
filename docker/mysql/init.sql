-- MySQL init script for zhishu_dev
CREATE DATABASE IF NOT EXISTS zhishu_dev CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
GRANT ALL PRIVILEGES ON zhishu_dev.* TO 'zhishu_dev'@'%';
FLUSH PRIVILEGES;
