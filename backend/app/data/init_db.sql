-- 创建数据库
CREATE DATABASE IF NOT EXISTS sql_aixue DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE sql_aixue;

-- 学生表
CREATE TABLE IF NOT EXISTS student (
    sno CHAR(8) PRIMARY KEY COMMENT '学号',
    sname VARCHAR(20) NOT NULL COMMENT '姓名',
    ssex CHAR(2) DEFAULT '男' COMMENT '性别',
    sage INT COMMENT '年龄',
    sdept VARCHAR(20) COMMENT '所在院系'
) COMMENT='学生表';

-- 课程表
CREATE TABLE IF NOT EXISTS course (
    cno CHAR(4) PRIMARY KEY COMMENT '课程号',
    cname VARCHAR(40) NOT NULL COMMENT '课程名',
    cpno CHAR(4) COMMENT '先行课号',
    ccredit INT COMMENT '学分'
) COMMENT='课程表';

-- 选课表
CREATE TABLE IF NOT EXISTS sc (
    sno CHAR(8) COMMENT '学号',
    cno CHAR(4) COMMENT '课程号',
    grade DECIMAL(5,1) COMMENT '成绩',
    PRIMARY KEY (sno, cno),
    FOREIGN KEY (sno) REFERENCES student(sno),
    FOREIGN KEY (cno) REFERENCES course(cno)
) COMMENT='选课表';

-- 插入学生数据
INSERT INTO student VALUES
('20180001', '李勇', '男', 20, '计算机科学'),
('20180002', '刘晨', '女', 19, '计算机科学'),
('20180003', '王敏', '女', 18, '数学'),
('20180004', '张立', '男', 19, '信息管理'),
('20180005', '陈新奇', '男', 21, '计算机科学'),
('20180006', '赵芳', '女', 20, '数学'),
('20180007', '周武', '男', 19, '信息管理'),
('20180008', '林小红', '女', 20, '计算机科学'),
('20180009', '孙磊', '男', 22, '数学'),
('20180010', '吴丽', '女', 18, '信息管理');

-- 插入课程数据
INSERT INTO course VALUES
('C001', '数据库原理', NULL, 4),
('C002', '高等数学', NULL, 2),
('C003', '信息系统导论', 'C001', 4),
('C004', '操作系统', 'C006', 3),
('C005', '数据结构', 'C007', 4),
('C006', '计算机网络', NULL, 2),
('C007', 'C语言程序设计', NULL, 4);

-- 插入选课数据
INSERT INTO sc VALUES
('20180001', 'C001', 92.0),
('20180001', 'C002', 85.0),
('20180001', 'C005', 88.0),
('20180002', 'C001', 90.0),
('20180002', 'C002', 80.0),
('20180003', 'C001', 65.0),
('20180003', 'C002', 95.0),
('20180004', 'C001', 78.0),
('20180004', 'C003', 82.0),
('20180005', 'C001', 45.0),
('20180005', 'C002', 55.0),
('20180005', 'C005', 70.0),
('20180006', 'C002', 88.0),
('20180006', 'C007', 72.0),
('20180007', 'C001', 56.0),
('20180007', 'C004', 68.0),
('20180008', 'C001', 95.0),
('20180008', 'C005', 91.0),
('20180009', 'C002', 76.0),
('20180009', 'C007', 83.0),
('20180010', 'C001', 60.0),
('20180010', 'C003', 75.0);

-- 创建只读用户（用于学生 SQL 执行）
-- 注意：需要 root 权限执行
-- CREATE USER IF NOT EXISTS 'sql_aixue_readonly'@'%' IDENTIFIED BY 'readonly_password';
-- GRANT SELECT ON sql_aixue.* TO 'sql_aixue_readonly'@'%';
-- FLUSH PRIVILEGES;
