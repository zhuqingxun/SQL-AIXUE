-- 班级表
CREATE TABLE IF NOT EXISTS classes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(50) NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    deleted_at DATETIME NULL,
    UNIQUE KEY uk_classes_name_active (name, deleted_at)
) COMMENT='班级' DEFAULT CHARACTER SET utf8mb4;

-- 用户表(学生 + 管理员统一)
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    role ENUM('student', 'admin') NOT NULL DEFAULT 'student',
    sno VARCHAR(32) NULL COMMENT '学号(学生登录名)',
    username VARCHAR(32) NULL COMMENT '管理员用户名',
    sname VARCHAR(50) NULL COMMENT '姓名',
    password_hash VARCHAR(72) NOT NULL,
    must_change_password TINYINT(1) NOT NULL DEFAULT 0,
    class_id INT NULL,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    login_count INT NOT NULL DEFAULT 0,
    session_count INT NOT NULL DEFAULT 0,
    total_questions INT NOT NULL DEFAULT 0,
    correct_count INT NOT NULL DEFAULT 0,
    last_active_at DATETIME NULL,
    token_invalidate_at DATETIME NULL COMMENT 'token 失效截点',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_users_sno (sno),
    UNIQUE KEY uk_users_username (username),
    KEY idx_users_class (class_id),
    KEY idx_users_last_active (last_active_at),
    CONSTRAINT fk_users_class FOREIGN KEY (class_id) REFERENCES classes(id) ON DELETE SET NULL
) COMMENT='用户(学生 + 管理员)' DEFAULT CHARACTER SET utf8mb4;

-- 练习会话表
CREATE TABLE IF NOT EXISTS practice_session (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_uuid VARCHAR(36) NOT NULL,
    user_id INT NULL COMMENT 'NULL 匿名(不落库,仅 DDL 允许)',
    started_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    ended_at DATETIME NULL,
    status ENUM('in_progress', 'completed', 'abandoned') NOT NULL DEFAULT 'in_progress',
    score INT NULL,
    total INT NOT NULL DEFAULT 5,
    duration_seconds INT NULL,
    UNIQUE KEY uk_session_uuid (session_uuid),
    KEY idx_session_user_started (user_id, started_at),
    CONSTRAINT fk_session_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT
) COMMENT='练习会话' DEFAULT CHARACTER SET utf8mb4;

-- 每题作答记录
CREATE TABLE IF NOT EXISTS question_attempt (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_id INT NOT NULL,
    question_id VARCHAR(16) NOT NULL,
    question_title VARCHAR(200) NOT NULL,
    difficulty VARCHAR(16) NOT NULL,
    entered_at DATETIME NULL,
    submitted_at DATETIME NULL,
    student_sql MEDIUMTEXT NULL,
    is_correct TINYINT(1) NOT NULL DEFAULT 0,
    ai_analysis MEDIUMTEXT NULL,
    mysql_error TEXT NULL,
    attempts_used INT NOT NULL DEFAULT 0,
    duration_seconds INT NULL,
    KEY idx_attempt_session (session_id),
    KEY idx_attempt_question_submitted (question_id, submitted_at),
    CONSTRAINT fk_attempt_session FOREIGN KEY (session_id) REFERENCES practice_session(id) ON DELETE CASCADE
) COMMENT='每题作答记录' DEFAULT CHARACTER SET utf8mb4;

-- 初始化默认"未知班"
INSERT IGNORE INTO classes (id, name) VALUES (1, '未知班');
