---
description: "功能实施计划: 用户账号管理与学情追踪"
status: archived
created_at: 2026-04-11T23:30:00
updated_at: 2026-04-12T00:35:00
archived_at: 2026-04-12T00:35:00
related_files:
  - rpiv/requirements/prd-user-accounts.md
  - rpiv/research-user-accounts.md
  - rpiv/brainstorm-summary-user-accounts.md
---

# 功能:用户账号管理与学情追踪

## 功能描述

在现有匿名 SQL 练习平台基础上增加账号体系。老师通过单管理员账号管理班级和学生,批量导入名单,查看每位学生的完整做题轨迹(含 SQL 原文、AI 解析、耗时);学生使用学号+密码登录后,每次做题自动记录,可在个人中心回顾历次练习并获取动态错题本。**现有匿名练习流程完整保留**,游客模式与登录态并存。

## 用户故事

作为数据库课程的学生,我想要用学号登录做题并自动生成错题本,以便在期末复习时集中攻克薄弱点。

作为数据库课程的老师,我想要批量导入班级名单并查看每位学生的每题 SQL 与 AI 解析,以便定位班级共性问题、提供针对性辅导。

## 问题陈述

当前 SQL-AIXUE 是纯匿名练习平台,老师无法追踪班级学情,学生没有错题本和历次练习记录。学期数据每次关闭浏览器就丢失,无法支撑一个学期的教学闭环。

## 解决方案陈述

新增四张核心表(`classes`/`users`/`practice_session`/`question_attempt`),引入 FastAPI OAuth2PasswordBearer + JWT + bcrypt 的认证体系,新增三组路由(`auth`/`me`/`admin`),改造现有 `practice` 路由为"登录态落库 + 匿名不落库"双分支,前端扩展为多视图单页应用(hash 路由)。启动时自动运行版本化 SQL 迁移,Railway 部署零停机升级。

## 功能元数据

- **功能类型**: 新功能
- **估计复杂度**: 高
- **主要受影响的系统**: 后端认证、数据库 schema、练习会话、前端路由、Railway 部署
- **依赖项**: `bcrypt>=4.2.0`、`python-jose[cryptography]>=3.3.0`(新增两个 Python 依赖)
- **隔离开发**: 否 — 采用单分支直接实施,通过严格的阶段验证保证每一步可独立回滚

---

## 代码库分析

### 现有架构概览

**后端** (`backend/app/`)
- `main.py` — FastAPI 入口,`lifespan` 串行初始化 `load_questions() → init_client() → create_pool()`,挂载 `practice_router` 到 `/api`,最后以 `NoCacheStaticFiles` 挂载 `frontend/` 到根路径
- `config.py` — 从 `.env` 读取配置的 `Settings` 单例,当前字段: DB_*, DEEPSEEK_*, APP_*, SQL_TIMEOUT_MS
- `models.py` — Pydantic 请求/响应模型(8 个类)
- `deps.py` — **不存在**,本次新增
- `routers/practice.py` — 单一练习路由,5 个端点,内存 `sessions: dict[str, dict]` 存储会话状态
- `services/database.py` — asyncmy 连接池 `create_pool/close_pool/get_pool`,`autocommit=True`
- `services/sql_executor.py` — SQL 沙箱(只允许 SELECT)、执行、结果集对比
- `services/question_bank.py` — 题库 JSON 加载与随机抽题
- `services/ai_analyzer.py` — DeepSeek 直连 API,三个 AI 分析函数
- `data/questions.json` — 15 题固定题库
- `data/init_db.sql` — 教学数据初始化(`student/course/sc`)
- `startup.py` — Railway 启动脚本,等待 MySQL → 检测 `student` 表 → 全文件执行 `init_db.sql`

**前端** (`frontend/`)
- `index.html` — 三段 section(start/practice/summary),纯结构
- `js/app.js` — 绑定事件 + 控制 section 切换 + 调用 API
- `js/api.js` — 5 个 fetch 封装,无认证头
- `js/editor.js` — CodeMirror 6 初始化
- `css/style.css` — 简洁卡片设计

**部署** (`Dockerfile`)
- `CMD cd /app/backend && uv run python startup.py && uv run uvicorn app.main:app --host 0.0.0.0 --port $PORT`

**测试** (`backend/tests/`)
- 现有 49 个 pytest 用例(来自 CLAUDE.md)
- 需补测: 认证、班级、CSV 导入、me 路由、admin 路由、练习追踪

### 本次改动涉及的文件

**后端修改**
| 文件 | 改动 | 说明 |
|------|------|------|
| `backend/pyproject.toml` | 新增依赖 | 加 `bcrypt>=4.2.0` + `python-jose[cryptography]>=3.3.0` |
| `backend/.env.example` | 新增字段 | 加 `JWT_SECRET` / `ADMIN_USERNAME` / `ADMIN_DEFAULT_PASSWORD` |
| `backend/app/config.py` | 新增字段 | `Settings` 加 `JWT_SECRET` / `ADMIN_USERNAME` / `ADMIN_DEFAULT_PASSWORD` / `TOKEN_TIMEZONE` |
| `backend/app/main.py` | 注册新路由 + 初始化 | 挂载 `auth_router/me_router/admin_router`,`lifespan` 调用 `seed_admin()` |
| `backend/app/models.py` | 大量新增 | 加 20+ 个 auth/me/admin 相关 Pydantic 模型 |
| `backend/app/services/database.py` | 新增 `transaction` | 追加 `@asynccontextmanager async def transaction()` |
| `backend/app/routers/practice.py` | 改造为可选鉴权 | `start/submit/skip/summary` 加 `Depends(get_optional_user)`,登录态分支走事务落库 |
| `backend/startup.py` | 改造为版本化迁移 | 扩展 `run_migrations()`,扫描 `migrations/` 目录,读 `schema_migrations` 元表 |
| `backend/app/data/init_db.sql` | 保持不变 | 作为兼容目标,老部署已执行过 |

**后端新增**
| 新文件 | 用途 |
|-------|------|
| `backend/app/deps.py` | `get_optional_user` / `require_student` / `require_admin` 依赖注入函数 |
| `backend/app/services/auth.py` | JWT 编解码 + `oauth2_scheme` |
| `backend/app/services/password.py` | bcrypt 哈希/验证(带 72 字节校验) |
| `backend/app/services/admin_seed.py` | 启动时初始化管理员账号 |
| `backend/app/services/csv_import.py` | CSV 解析(UTF-8-sig 优先,多编码兜底) |
| `backend/app/services/user_stats.py` | 用户预聚合统计(总题数/正确数/最后活跃)更新逻辑 |
| `backend/app/routers/auth.py` | 注册/登录/登出/改密/me |
| `backend/app/routers/me.py` | 学生个人中心(历次练习/错题本/会话详情) |
| `backend/app/routers/admin.py` | 班级 CRUD/学生管理/CSV 导入/看板/详情 |
| `backend/app/data/migrations/001_initial.sql` | **由** 现有 `init_db.sql` **内容复制**,首次迁移 |
| `backend/app/data/migrations/002_user_accounts.sql` | 本次四张新表 + 默认"未知班"插入 |

**前端修改**
| 文件 | 改动 |
|------|------|
| `frontend/index.html` | 扩展多 section(login/register/force-change-pwd/me/admin/student-detail),加顶部导航栏 |
| `frontend/js/app.js` | 重构为 hash 路由,分派到各视图控制器 |
| `frontend/js/api.js` | 所有请求加 `Authorization: Bearer`,新增 auth/me/admin API 封装 |
| `frontend/css/style.css` | 扩展后台样式(深蓝顶栏、表格、模态框) |

**前端新增**
| 新文件 | 用途 |
|-------|------|
| `frontend/js/auth.js` | localStorage token 存取 + JWT exp 校验 + 路由守卫 |
| `frontend/js/views/login.js` | 登录表单控制器 |
| `frontend/js/views/register.js` | 注册表单控制器 |
| `frontend/js/views/change-password.js` | 强制/普通改密表单控制器 |
| `frontend/js/views/me.js` | 学生个人中心控制器(历次练习/错题本) |
| `frontend/js/views/admin.js` | 管理员后台控制器(班级 + 学生详情) |

**测试新增**
| 新文件 | 用途 |
|-------|------|
| `backend/tests/conftest.py` | 扩展 fixtures: `anonymous_client`, `student_client`, `admin_client` |
| `backend/tests/test_auth.py` | 注册/登录/改密/token 过期 |
| `backend/tests/test_password.py` | bcrypt 哈希/校验/72 字节边界 |
| `backend/tests/test_migrations.py` | 幂等迁移 + 元表一致性 |
| `backend/tests/test_classes.py` | 班级 CRUD + 软删除 + "未知班"保护 |
| `backend/tests/test_csv_import.py` | CSV 导入多场景 |
| `backend/tests/test_practice_tracking.py` | 匿名 vs 登录态的 practice 分支 |
| `backend/tests/test_me_routes.py` | 个人中心 + 错题本 |
| `backend/tests/test_admin_routes.py` | 班级看板 + 学生详情 + 重置密码 |

---

## 数据库迁移

### 迁移目录结构

```
backend/app/data/migrations/
├── 001_initial.sql        ← 从现有 init_db.sql 复制,**不修改现有 init_db.sql 文件**以保持向后兼容
└── 002_user_accounts.sql  ← 本次新增
```

**向后兼容策略**(由 `startup.py` 实现):

1. 若库中**不存在** `schema_migrations` 表 → 建表
2. 若库中**已存在** `student` 表(老部署) → 无条件 `INSERT IGNORE INTO schema_migrations VALUES ('001')` 标记为已应用
3. 扫描 `migrations/*.sql` 文件,按文件名前缀数字排序,未在元表中的执行
4. 每个迁移文件执行后立即 INSERT 元表,单独事务(DDL 隐式 commit 的限制)

### 迁移元表

```sql
CREATE TABLE IF NOT EXISTS schema_migrations (
    version VARCHAR(20) PRIMARY KEY,
    applied_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

### 002_user_accounts.sql 内容

```sql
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
    token_invalidate_at DATETIME NULL COMMENT 'token 失效截点(重置密码/停用时更新)',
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
    user_id INT NULL COMMENT 'NULL=匿名(不落库,仅 DDL 允许)',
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
```

**决策说明**:

- `users` 表合并学生与管理员,`role` 字段区分;`sno` 和 `username` 分别唯一(互斥填写)
- `class_id ON DELETE SET NULL`: 班级软删除时不影响历史,但硬删(未来可能)时学生班级变为 NULL
- `user_id ON DELETE RESTRICT`: 会话禁止级联删,保护老师审计数据
- `token_invalidate_at`: 实现"重置密码立即失效所有 token" — 每次 token 验证时比较 iat 与此字段;若 iat < token_invalidate_at 则拒绝
- 索引 `(user_id, started_at)`: 个人中心和老师学生详情均按时间倒序分页
- 索引 `(question_id, submitted_at)`: 错题本窗口函数需要
- `question_attempt.session_id ON DELETE CASCADE`: 会话被删(硬删,不会发生)时同步清理
- `users.total_questions/correct_count/session_count/last_active_at`: 预聚合字段避免班级看板全表扫描

---

## 上下文参考

### 相关代码库文件 — 实施前必读

- `backend/app/routers/practice.py` (第 1-255 行) — 原因: **必须改造**为可选鉴权双分支,所有新逻辑要通过内存 sessions 加字段方式扩展,不能破坏现有 API 兼容
- `backend/app/main.py` (第 25-44 行) — 原因: 新路由注册模式和 lifespan 初始化参考
- `backend/app/services/database.py` (第 1-33 行) — 原因: 连接池使用模式,事务封装要基于此扩展
- `backend/startup.py` (第 27-61 行) — 原因: 现有初始化逻辑要改造为迁移管理器,要保持向后兼容
- `backend/app/data/init_db.sql` (第 1-85 行) — 原因: 001_initial.sql 的内容来源,教学数据布局参考
- `backend/app/models.py` (第 1-78 行) — 原因: Pydantic 模型风格参考
- `backend/app/services/sql_executor.py` (第 56-76 行) — 原因: 不改动,但要确认 `execute_sql` 返回格式用于兼容
- `backend/app/services/ai_analyzer.py` (第 25-50 行) — 原因: 不改动,但要确认 `analyze_wrong_answer` 返回的文本存入 `question_attempt.ai_analysis`
- `frontend/index.html` (第 1-72 行) — 原因: 扩展为多 section,保持现有 `start/practice/summary` 不变
- `frontend/js/app.js` (第 1-100 行) — 原因: 重构为 hash 路由,现有 `handleStart` 逻辑移至 practice view
- `frontend/js/api.js` (第 1-43 行) — 原因: 添加认证头封装,其他函数保持 API 签名
- `Dockerfile` — 原因: 确认 `startup.py` 执行位置(`CMD cd /app/backend && uv run python startup.py && ...`)

### 新文件清单(按实施顺序)

1. `backend/app/data/migrations/001_initial.sql` (复制 init_db.sql 内容)
2. `backend/app/data/migrations/002_user_accounts.sql` (本次新表)
3. `backend/app/services/password.py` (bcrypt 封装)
4. `backend/app/services/auth.py` (JWT + oauth2_scheme)
5. `backend/app/deps.py` (依赖函数)
6. `backend/app/services/admin_seed.py` (管理员初始化)
7. `backend/app/services/csv_import.py` (CSV 解析)
8. `backend/app/services/user_stats.py` (统计聚合更新)
9. `backend/app/routers/auth.py`
10. `backend/app/routers/me.py`
11. `backend/app/routers/admin.py`
12. `frontend/js/auth.js`
13. `frontend/js/views/login.js`
14. `frontend/js/views/register.js`
15. `frontend/js/views/change-password.js`
16. `frontend/js/views/me.js`
17. `frontend/js/views/admin.js`

### 相关文档

- [FastAPI OAuth2PasswordBearer](https://fastapi.tiangolo.com/tutorial/security/simple-oauth2/) — 认证流程
- [FastAPI Dependencies](https://fastapi.tiangolo.com/tutorial/dependencies/) — 依赖注入
- [python-jose](https://github.com/mpdavis/python-jose) — JWT 编解码
- [bcrypt](https://pypi.org/project/bcrypt/) — 密码哈希
- [MySQL 8 Window Functions](https://dev.mysql.com/doc/refman/8.0/en/window-functions.html) — 错题本查询使用 ROW_NUMBER

### 要遵循的模式

**命名约定** (来自现有代码):
- 函数: `snake_case`
- 类: `PascalCase`
- Pydantic 模型: `{Name}Request` / `{Name}Response`
- 路由路径: kebab-case(如 `/api/admin/reset-password`)

**错误处理** (来自 `practice.py:60-78`):
```python
raise HTTPException(status_code=404, detail="xxx not found")
```

**日志模式** (来自 `practice.py:17`):
```python
logger = logging.getLogger(__name__)
logger.exception("上下文信息: %s", value)
```

**数据库访问** (来自 `practice.py:96` 和 `sql_executor.py:59`):
```python
pool = get_pool()
async with pool.acquire() as conn:
    async with conn.cursor() as cur:
        await cur.execute("SQL", args)
```

**依赖注入链** (新模式,本次建立):
```python
from fastapi import Depends
from app.deps import require_admin

@router.get("/classes", dependencies=[Depends(require_admin)])
# 或
@router.get("/classes")
async def list_classes(user = Depends(require_admin)):
    ...
```

---

## Dev 分工建议

**单 Dev 顺序实施**(推荐):

本次功能虽然范围大,但涉及的核心认证和数据模型是基石,**前后端强耦合**(前端路由守卫需要后端 401 返回协议,表单 schema 需要后端 Pydantic 模型),拆两 Dev 并行会频繁互相阻塞。建议:

- **Phase 1-2 (后端基础 + 核心业务)**: 1 个 Dev 连续完成
- **Phase 3 (前端整合)**: 同一个 Dev 或切到前端 Dev 均可,但必须在 Phase 2 全部后端 API 完成并可通过 curl 验证后进入
- **Phase 4 (测试 + 部署)**: 同一个 Dev 完成

**总预计时长**: 3-5 个 Dev-Day(经验值)

**禁止并行的任务**: 认证服务、deps.py、practice.py 改造、models.py 扩展 — 这些文件会被多个路由共同修改,并行会触发大量 merge conflict

---

## 实施计划

### 阶段 1: 基础建设

**目标**: 数据库迁移 + 依赖 + 认证服务 + 管理员种子账号可用

**任务**: T1-T11(见下文逐步任务)

**验证**: 新鲜 MySQL 库执行迁移 → 四张表存在 + `schema_migrations` 有 001/002 记录 → 启动应用 → 日志显示"管理员账号已初始化" → `curl POST /api/auth/login -d '{"username":"admin","password":"admin"}'` → 返回 JWT token + `must_change_password=true`

### 阶段 2: 核心业务

**目标**: 注册 + 班级 CRUD + CSV 导入 + 练习追踪改造全部后端 API 可用

**任务**: T12-T22

**验证**: `curl` 串起整条链路 — 注册 → 登录 → 改密 → 做一组练习 → 查个人中心 → 登出 → 管理员登录 → 建班 → CSV 导入 → 重置密码

### 阶段 3: 前端整合

**目标**: 所有页面实现 + 路由守卫 + 交互闭环

**任务**: T23-T30

**验证**: 浏览器手动走通 PRD 的 10 个用户故事

### 阶段 4: 测试与部署

**目标**: 自动化测试全绿 + Railway 生产部署验证

**任务**: T31-T34

**验证**: `uv run python -m pytest tests/ -v` 通过;Railway 生产环境烟雾测试通过

---

## 逐步任务

按顺序执行,标记了 `DEPENDS_ON` 的任务之间无依赖可并行(本次因前后端强耦合建议顺序执行)。

### 任务 1: CREATE backend/app/data/migrations/001_initial.sql

- **DEPENDS_ON**: 无
- **IMPLEMENT**:
  - 将现有 `backend/app/data/init_db.sql` 的全部内容(去掉 `CREATE DATABASE` 和 `USE` 行)复制到新文件
  - 所有 `INSERT INTO` 改为 `INSERT IGNORE INTO`,保证重复执行时幂等
- **PATTERN**: 直接参考 `backend/app/data/init_db.sql:1-85`
- **GOTCHA**: **不要**删除或修改原 `init_db.sql`(老部署可能仍依赖)。向后兼容策略: startup.py 检测 `student` 表已存在时直接 mark 001 已应用
- **VALIDATE**: `ls backend/app/data/migrations/001_initial.sql` 存在

### 任务 2: CREATE backend/app/data/migrations/002_user_accounts.sql

- **DEPENDS_ON**: T1
- **IMPLEMENT**: 完整复制本文档"数据库迁移 → 002_user_accounts.sql 内容"章节的 DDL
- **GOTCHA**:
  - 表名单数形式(`classes`/`users`/`practice_session`/`question_attempt`),与现有 `student/course/sc` 风格一致
  - `CREATE TABLE IF NOT EXISTS` + `INSERT IGNORE` 保证幂等
  - 所有表显式加 `DEFAULT CHARACTER SET utf8mb4`
  - `FOREIGN KEY` 放在 `CONSTRAINT` 子句里,命名 `fk_<table>_<col>`
- **VALIDATE**: `ls backend/app/data/migrations/002_user_accounts.sql` 存在,文件大小 > 1000 字节

### 任务 3: UPDATE backend/pyproject.toml

- **DEPENDS_ON**: 无
- **IMPLEMENT**: 在 `dependencies` 列表里追加两项
  ```toml
  "bcrypt>=4.2.0",
  "python-jose[cryptography]>=3.3.0",
  ```
- **GOTCHA**: `python-jose[cryptography]` 的 extras 括号必须保留,否则装成 pycryptodome 后端会与 passlib 有兼容问题
- **VALIDATE**: `cd backend && uv sync --no-install-project` 成功,`uv run python -c "import bcrypt; from jose import jwt; print('ok')"` 输出 `ok`

### 任务 4: UPDATE backend/app/config.py

- **DEPENDS_ON**: 无
- **IMPLEMENT**: 在 `Settings` 类里追加四个字段
  ```python
  # 认证
  JWT_SECRET: str = os.getenv("JWT_SECRET", "")
  JWT_ALGORITHM: str = "HS256"

  # 管理员初始账号
  ADMIN_USERNAME: str = os.getenv("ADMIN_USERNAME", "admin")
  ADMIN_DEFAULT_PASSWORD: str = os.getenv("ADMIN_DEFAULT_PASSWORD", "admin")
  ```
- **GOTCHA**: `JWT_SECRET` 空字符串默认值在启动时必须校验 — 若空则 `raise RuntimeError`,不要用默认值跑生产
- **VALIDATE**: `uv run python -c "from app.config import settings; print(settings.JWT_ALGORITHM)"` 输出 `HS256`

### 任务 5: UPDATE backend/.env.example

- **DEPENDS_ON**: T4
- **IMPLEMENT**: 追加
  ```
  # 认证
  JWT_SECRET=<请用 openssl rand -hex 32 生成>
  ADMIN_USERNAME=admin
  ADMIN_DEFAULT_PASSWORD=admin
  ```
- **VALIDATE**: `grep JWT_SECRET backend/.env.example` 有输出

### 任务 6: CREATE backend/app/services/password.py

- **DEPENDS_ON**: T3
- **IMPLEMENT**:
  ```python
  import bcrypt

  MAX_PASSWORD_BYTES = 72  # bcrypt 硬限制

  def hash_password(plain: str) -> str:
      if len(plain.encode("utf-8")) > MAX_PASSWORD_BYTES:
          raise ValueError("密码过长(最多 72 字节)")
      return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")

  def verify_password(plain: str, hashed: str) -> bool:
      try:
          return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
      except ValueError:
          return False
  ```
- **GOTCHA**: `checkpw` 对非 bcrypt 哈希会抛 `ValueError`,要捕获
- **VALIDATE**: `uv run python -c "from app.services.password import hash_password, verify_password; h = hash_password('test123'); assert verify_password('test123', h); assert not verify_password('wrong', h); print('ok')"` 输出 `ok`

### 任务 7: CREATE backend/app/services/auth.py

- **DEPENDS_ON**: T3, T4
- **IMPLEMENT**:
  ```python
  from datetime import datetime, time, timedelta, timezone
  from fastapi.security import OAuth2PasswordBearer
  from jose import jwt, JWTError
  from app.config import settings

  oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)

  def _next_midnight_utc() -> datetime:
      now = datetime.now(timezone.utc)
      return datetime.combine((now + timedelta(days=1)).date(), time.min, tzinfo=timezone.utc)

  def create_token(user_id: int, role: str) -> tuple[str, datetime]:
      exp = _next_midnight_utc()
      iat = datetime.now(timezone.utc)
      payload = {
          "sub": str(user_id),
          "role": role,
          "exp": int(exp.timestamp()),
          "iat": int(iat.timestamp()),
      }
      token = jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
      return token, exp

  def decode_token(token: str) -> dict:
      try:
          return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
      except JWTError as e:
          raise ValueError(f"invalid token: {e}")
  ```
- **GOTCHA**:
  - `auto_error=False` 必须设置,允许匿名访问 `/api/practice/*`
  - `iat` 必须记录,用于与 `users.token_invalidate_at` 比较实现"重置密码立即失效所有 token"
  - 时区统一用 UTC,避免前后端漂移
- **VALIDATE**: `uv run python -c "from app.services.auth import create_token, decode_token; t, exp = create_token(1, 'student'); print(decode_token(t))"` 输出含 `sub`/`role`/`exp`/`iat` 的字典

### 任务 8: CREATE backend/app/deps.py

- **DEPENDS_ON**: T7
- **IMPLEMENT**:
  ```python
  from datetime import datetime, timezone
  from fastapi import Depends, HTTPException, status
  from app.services.auth import oauth2_scheme, decode_token
  from app.services.database import get_pool

  async def _load_user(user_id: int) -> dict | None:
      pool = get_pool()
      async with pool.acquire() as conn:
          async with conn.cursor() as cur:
              await cur.execute(
                  "SELECT id, role, sno, username, sname, class_id, must_change_password, "
                  "is_active, token_invalidate_at FROM users WHERE id=%s",
                  (user_id,)
              )
              row = await cur.fetchone()
      if not row:
          return None
      return {
          "id": row[0], "role": row[1], "sno": row[2], "username": row[3],
          "sname": row[4], "class_id": row[5], "must_change_password": bool(row[6]),
          "is_active": bool(row[7]), "token_invalidate_at": row[8],
      }

  async def get_optional_user(token: str | None = Depends(oauth2_scheme)) -> dict | None:
      if not token:
          return None
      try:
          payload = decode_token(token)
      except ValueError:
          raise HTTPException(status_code=401, detail="token 无效或已过期")
      user = await _load_user(int(payload["sub"]))
      if not user or not user["is_active"]:
          raise HTTPException(status_code=401, detail="账号不存在或已停用")
      iat = payload.get("iat", 0)
      if user["token_invalidate_at"]:
          invalidate_ts = user["token_invalidate_at"].replace(tzinfo=timezone.utc).timestamp()
          if iat < invalidate_ts:
              raise HTTPException(status_code=401, detail="token 已失效,请重新登录")
      return user

  async def require_user(user=Depends(get_optional_user)) -> dict:
      if not user:
          raise HTTPException(status_code=401, detail="请先登录")
      if user["must_change_password"]:
          raise HTTPException(status_code=403, detail="must_change_password")
      return user

  async def require_student(user=Depends(require_user)) -> dict:
      if user["role"] != "student":
          raise HTTPException(status_code=403, detail="仅限学生访问")
      return user

  async def require_admin(user=Depends(require_user)) -> dict:
      if user["role"] != "admin":
          raise HTTPException(status_code=403, detail="仅限管理员访问")
      return user
  ```
- **GOTCHA**:
  - `require_user` 先拒绝 `must_change_password=True` 的用户(除 `/api/auth/*` 外),这一点在 auth.py 路由里要用 `get_optional_user` 而非 `require_user`
  - `token_invalidate_at` 来自 MySQL 无时区信息,假定存储为 UTC(与 `iat` 对齐)
- **VALIDATE**: 无独立单元(依赖 DB 和请求);T9 完成后 `curl` 测试

### 任务 9: CREATE backend/app/services/admin_seed.py

- **DEPENDS_ON**: T6
- **IMPLEMENT**:
  ```python
  import logging
  from app.config import settings
  from app.services.database import get_pool
  from app.services.password import hash_password

  logger = logging.getLogger(__name__)

  async def seed_admin():
      if not settings.ADMIN_USERNAME or not settings.ADMIN_DEFAULT_PASSWORD:
          logger.warning("未配置 ADMIN_USERNAME/ADMIN_DEFAULT_PASSWORD,跳过管理员初始化")
          return
      pool = get_pool()
      async with pool.acquire() as conn:
          async with conn.cursor() as cur:
              await cur.execute(
                  "SELECT id FROM users WHERE role='admin' AND username=%s",
                  (settings.ADMIN_USERNAME,)
              )
              if await cur.fetchone():
                  logger.info("管理员账号已存在,跳过初始化")
                  return
              await cur.execute(
                  "INSERT INTO users (role, username, password_hash, must_change_password) "
                  "VALUES ('admin', %s, %s, 1)",
                  (settings.ADMIN_USERNAME, hash_password(settings.ADMIN_DEFAULT_PASSWORD))
              )
          await conn.commit()
      logger.info("管理员账号 %s 已初始化", settings.ADMIN_USERNAME)
  ```
- **GOTCHA**: 绝不覆盖已存在的管理员记录,即使密码被改了也不重置
- **VALIDATE**: 由 T11 `main.py lifespan` 集成后一起验证

### 任务 10: UPDATE backend/app/services/database.py 添加 transaction 上下文

- **DEPENDS_ON**: 无
- **IMPLEMENT**: 在文件末尾追加
  ```python
  from contextlib import asynccontextmanager

  @asynccontextmanager
  async def transaction():
      async with pool.acquire() as conn:
          await conn.begin()
          try:
              yield conn
              await conn.commit()
          except Exception:
              await conn.rollback()
              raise
  ```
- **GOTCHA**:
  - 使用全局 `pool` 模块变量,不要改接口
  - begin/commit/rollback 是 asyncmy 原生支持(调研 #3 已验证)
- **VALIDATE**: `uv run python -c "from app.services.database import transaction; print('ok')"` 无导入错误

### 任务 11: UPDATE backend/startup.py 改为版本化迁移管理器

- **DEPENDS_ON**: T1, T2
- **IMPLEMENT**: 重写 `init_db_if_needed` 为 `run_migrations`:
  ```python
  async def run_migrations(host, port, user, password, db):
      import asyncmy
      conn = await asyncmy.connect(host=host, port=port, user=user, password=password, db=db)
      try:
          # 1. 确保元表存在
          async with conn.cursor() as cur:
              await cur.execute(
                  "CREATE TABLE IF NOT EXISTS schema_migrations ("
                  "version VARCHAR(20) PRIMARY KEY, "
                  "applied_at DATETIME DEFAULT CURRENT_TIMESTAMP)"
              )
          await conn.commit()

          # 2. 向后兼容: student 表已存在则 mark 001 已应用
          async with conn.cursor() as cur:
              await cur.execute("SHOW TABLES LIKE 'student'")
              has_student = bool(await cur.fetchone())
              await cur.execute("SELECT version FROM schema_migrations")
              applied = {row[0] for row in await cur.fetchall()}
              if has_student and "001" not in applied:
                  await cur.execute(
                      "INSERT IGNORE INTO schema_migrations (version) VALUES ('001')"
                  )
                  applied.add("001")
          await conn.commit()

          # 3. 扫描 migrations/ 目录
          migrations_dir = Path(__file__).parent / "app" / "data" / "migrations"
          files = sorted(migrations_dir.glob("*.sql"))
          for f in files:
              version = f.stem.split("_")[0]
              if version in applied:
                  log.info(f"迁移 {f.name} 已应用,跳过")
                  continue
              log.info(f"应用迁移 {f.name}...")
              raw = f.read_text(encoding="utf-8")
              lines = [l for l in raw.splitlines()
                       if l.strip() and not l.strip().startswith("--")
                       and not l.strip().upper().startswith("CREATE DATABASE")
                       and not l.strip().upper().startswith("USE ")]
              statements = [s.strip() for s in " ".join(lines).split(";") if s.strip()]
              async with conn.cursor() as cur:
                  for stmt in statements:
                      await cur.execute(stmt)
                  await cur.execute(
                      "INSERT INTO schema_migrations (version) VALUES (%s)", (version,)
                  )
              await conn.commit()
              log.info(f"迁移 {f.name} 完成")
      finally:
          await conn.ensure_closed()
  ```
  并修改 `main()` 调用 `run_migrations` 替代 `init_db_if_needed`。
- **GOTCHA**:
  - SQL 语句按 `;` 分割会破坏含分号的 COMMENT 字符串 — 本次所有 DDL 的 COMMENT 文本都不含分号,安全
  - DDL 会隐式 commit,无法在一个事务里包多个 CREATE TABLE,上面循环里每执行完 n 条 DDL 后单独 INSERT 元表并 commit
  - 迁移失败会导致 startup.py 异常退出,Railway 健康检查失败 — **期望行为**,强制运维处理
- **VALIDATE**:
  - 空库(本地 `docker run -e MYSQL_ROOT_PASSWORD=... mysql:8.0`)启动 → 日志显示"迁移 001_initial.sql 完成"和"迁移 002_user_accounts.sql 完成"
  - 再次启动 → 日志显示"迁移 001_initial.sql 已应用,跳过"/"002... 已应用,跳过"
  - `mysql -e "SELECT * FROM schema_migrations"` 有两行

### 任务 12: UPDATE backend/app/main.py 注册新路由 + 调用 seed_admin

- **DEPENDS_ON**: T8, T9, T10, T11
- **IMPLEMENT**:
  ```python
  from app.services.admin_seed import seed_admin
  from app.routers.auth import router as auth_router
  from app.routers.me import router as me_router
  from app.routers.admin import router as admin_router

  @asynccontextmanager
  async def lifespan(app):
      load_questions()
      init_client()
      await create_pool()
      await seed_admin()  # 新增
      yield
      await close_pool()

  # ...
  app.include_router(auth_router, prefix="/api")
  app.include_router(me_router, prefix="/api")
  app.include_router(admin_router, prefix="/api")
  app.include_router(practice_router, prefix="/api")
  ```
- **GOTCHA**: `seed_admin` 必须在 `create_pool` 之后调用,它依赖 `get_pool()`
- **VALIDATE**: 本地启动 → 日志显示"管理员账号 admin 已初始化"

### 任务 13: CREATE backend/app/routers/auth.py

- **DEPENDS_ON**: T6, T7, T8, T12
- **IMPLEMENT**:
  - `POST /auth/register` — 学生注册(Pydantic 校验 sno/sname/password/class_id + 查 classes 存在 + 查 users 冲突 + 插入 users,must_change_password=0 因为是用户自选密码)
  - `POST /auth/login` — OAuth2PasswordRequestForm 或自定义 JSON body(简化用 JSON):查 users → verify_password → create_token → 更新 login_count/last_active_at → 返回 `{token, token_type:"bearer", role, must_change_password, ...}`
  - `POST /auth/logout` — 更新 users.token_invalidate_at = now(utc) 使当前及历史 token 失效(影响所有该用户 token,但需求单实例单终端场景下可接受)
  - `POST /auth/change-password` — 验证 old_password → hash new_password → 更新 password_hash + must_change_password=0,不触发 token_invalidate_at(让当前 token 继续可用)
  - `GET /auth/me` — 返回当前用户信息(依赖 `Depends(get_optional_user)`,若 None 返回 401)

  **关键代码骨架**:
  ```python
  from datetime import datetime, timezone
  from fastapi import APIRouter, Depends, HTTPException
  from app.models import (LoginRequest, LoginResponse, RegisterRequest,
                          RegisterResponse, ChangePasswordRequest, UserInfoResponse)
  from app.services.database import transaction, get_pool
  from app.services.password import hash_password, verify_password
  from app.services.auth import create_token
  from app.deps import get_optional_user

  router = APIRouter(prefix="/auth", tags=["auth"])

  @router.post("/register", response_model=RegisterResponse)
  async def register(req: RegisterRequest):
      if len(req.password) < 6:
          raise HTTPException(400, "密码最少 6 位")
      async with transaction() as conn:
          async with conn.cursor() as cur:
              # 检查班级
              await cur.execute(
                  "SELECT name FROM classes WHERE id=%s AND deleted_at IS NULL",
                  (req.class_id,)
              )
              row = await cur.fetchone()
              if not row:
                  raise HTTPException(404, "班级不存在或已删除")
              class_name = row[0]
              # 检查学号冲突
              await cur.execute("SELECT id FROM users WHERE sno=%s", (req.sno,))
              if await cur.fetchone():
                  raise HTTPException(409, "已注册,请直接登录")
              # 插入
              await cur.execute(
                  "INSERT INTO users (role, sno, sname, password_hash, class_id) "
                  "VALUES ('student', %s, %s, %s, %s)",
                  (req.sno, req.sname, hash_password(req.password), req.class_id)
              )
      return RegisterResponse(sno=req.sno, sname=req.sname, class_id=req.class_id, class_name=class_name)

  @router.post("/login", response_model=LoginResponse)
  async def login(req: LoginRequest):
      pool = get_pool()
      async with pool.acquire() as conn:
          async with conn.cursor() as cur:
              # 按 sno 或 username 查
              await cur.execute(
                  "SELECT id, role, password_hash, sname, class_id, must_change_password, is_active "
                  "FROM users WHERE sno=%s OR username=%s",
                  (req.username, req.username)
              )
              row = await cur.fetchone()
      if not row or not verify_password(req.password, row[2]):
          raise HTTPException(401, "学号或密码错误")
      if not row[6]:
          raise HTTPException(403, "账号已停用")
      user_id, role = row[0], row[1]
      token, exp = create_token(user_id, role)
      # 更新 login_count 和 last_active_at
      async with transaction() as conn:
          async with conn.cursor() as cur:
              await cur.execute(
                  "UPDATE users SET login_count=login_count+1, last_active_at=NOW() "
                  "WHERE id=%s",
                  (user_id,)
              )
      return LoginResponse(
          token=token, token_type="bearer", role=role,
          must_change_password=bool(row[5]), expires_at=exp.isoformat(),
          sno=req.username if role == "student" else None,
          sname=row[3],
      )

  @router.post("/change-password")
  async def change_password(req: ChangePasswordRequest, user=Depends(get_optional_user)):
      if not user:
          raise HTTPException(401, "请先登录")
      if len(req.new_password) < 6:
          raise HTTPException(400, "新密码最少 6 位")
      pool = get_pool()
      async with pool.acquire() as conn:
          async with conn.cursor() as cur:
              await cur.execute("SELECT password_hash FROM users WHERE id=%s", (user["id"],))
              row = await cur.fetchone()
      if not row or not verify_password(req.old_password, row[0]):
          raise HTTPException(401, "旧密码错误")
      async with transaction() as conn:
          async with conn.cursor() as cur:
              await cur.execute(
                  "UPDATE users SET password_hash=%s, must_change_password=0 WHERE id=%s",
                  (hash_password(req.new_password), user["id"])
              )
      return {"ok": True, "must_change_password": False}

  @router.post("/logout")
  async def logout(user=Depends(get_optional_user)):
      if not user:
          return {"ok": True}
      async with transaction() as conn:
          async with conn.cursor() as cur:
              await cur.execute(
                  "UPDATE users SET token_invalidate_at=UTC_TIMESTAMP() WHERE id=%s",
                  (user["id"],)
              )
      return {"ok": True}

  @router.get("/me", response_model=UserInfoResponse)
  async def get_me(user=Depends(get_optional_user)):
      if not user:
          raise HTTPException(401, "请先登录")
      # 查班级名
      class_name = None
      if user["class_id"]:
          pool = get_pool()
          async with pool.acquire() as conn:
              async with conn.cursor() as cur:
                  await cur.execute("SELECT name FROM classes WHERE id=%s", (user["class_id"],))
                  row = await cur.fetchone()
                  class_name = row[0] if row else None
      return UserInfoResponse(**user, class_name=class_name)
  ```
- **IMPORTS**: FastAPI APIRouter/Depends/HTTPException, 上述模型, 上述服务
- **GOTCHA**:
  - `change-password` 和 `logout` 不能用 `require_user`(它会拒绝 `must_change_password=True` 的用户),必须手写 `get_optional_user` + None 判断
  - `logout` 更新 `token_invalidate_at` 会使该用户所有 token 失效,符合"登出当前 token"的近似语义(单实例单端场景可接受)
  - `UTC_TIMESTAMP()` 是 MySQL 内置函数,避免 Python 侧时区转换
- **VALIDATE**:
  - `curl -X POST /api/auth/login -H "Content-Type: application/json" -d '{"username":"admin","password":"admin"}'` → 返回 token + `must_change_password: true`
  - 用该 token 调 `curl -H "Authorization: Bearer <token>" /api/auth/me` → 返回 admin 信息
  - `curl -X POST /api/auth/change-password -H "Authorization: Bearer <token>" -H "Content-Type: application/json" -d '{"old_password":"admin","new_password":"newpass"}'` → 成功

### 任务 14: UPDATE backend/app/models.py 新增认证相关模型

- **DEPENDS_ON**: 无
- **IMPLEMENT**: 在文件末尾追加
  ```python
  # --- 认证 ---
  class LoginRequest(BaseModel):
      username: str  # 学生填 sno,管理员填 username
      password: str

  class LoginResponse(BaseModel):
      token: str
      token_type: str = "bearer"
      role: str
      sno: str | None = None
      sname: str | None = None
      must_change_password: bool
      expires_at: str

  class RegisterRequest(BaseModel):
      sno: str
      sname: str
      password: str
      class_id: int

  class RegisterResponse(BaseModel):
      sno: str
      sname: str
      class_id: int
      class_name: str

  class ChangePasswordRequest(BaseModel):
      old_password: str
      new_password: str

  class UserInfoResponse(BaseModel):
      id: int
      role: str
      sno: str | None = None
      username: str | None = None
      sname: str | None = None
      class_id: int | None = None
      class_name: str | None = None
      must_change_password: bool
      is_active: bool

  # --- 个人中心 ---
  class SessionListItem(BaseModel):
      id: int
      started_at: str
      ended_at: str | None
      duration_seconds: int | None
      score: int | None
      total: int
      status: str

  class SessionListResponse(BaseModel):
      total: int
      items: list[SessionListItem]

  class AttemptDetail(BaseModel):
      question_id: str
      question_title: str
      difficulty: str
      is_correct: bool
      student_sql: str | None
      ai_analysis: str | None
      attempts_used: int
      duration_seconds: int | None

  class SessionDetailResponse(BaseModel):
      session: SessionListItem
      attempts: list[AttemptDetail]

  class WrongQuestionItem(BaseModel):
      question_id: str
      question_title: str
      difficulty: str
      last_submitted_at: str
      last_student_sql: str | None
      last_ai_analysis: str | None

  class WrongQuestionsResponse(BaseModel):
      items: list[WrongQuestionItem]

  # --- 管理员 ---
  class ClassItem(BaseModel):
      id: int
      name: str
      student_count: int
      deletable: bool

  class ClassListResponse(BaseModel):
      items: list[ClassItem]

  class ClassCreateRequest(BaseModel):
      name: str

  class ClassUpdateRequest(BaseModel):
      name: str

  class StudentInClass(BaseModel):
      sno: str
      sname: str
      login_count: int
      session_count: int
      total_questions: int
      correct_count: int
      accuracy: float
      last_active_at: str | None
      is_active: bool

  class ClassStudentsResponse(BaseModel):
      class_id: int
      class_name: str
      items: list[StudentInClass]

  class CsvImportSkipped(BaseModel):
      row: int
      sno: str
      reason: str

  class CsvImportResponse(BaseModel):
      total_rows: int
      imported: int
      skipped: list[CsvImportSkipped]

  class StudentCreateRequest(BaseModel):
      sno: str
      sname: str

  class StudentUpdateRequest(BaseModel):
      class_id: int | None = None
      is_active: bool | None = None
      sname: str | None = None

  class StudentDetailResponse(BaseModel):
      sno: str
      sname: str
      class_id: int | None
      class_name: str | None
      is_active: bool
      login_count: int
      session_count: int
      total_questions: int
      correct_count: int
      accuracy: float
      last_active_at: str | None

  class ResetPasswordResponse(BaseModel):
      ok: bool
      new_password: str
  ```
- **GOTCHA**: Pydantic v2 的 `str | None = None` 语法要求 Python 3.10+,项目要求 3.11 没问题
- **VALIDATE**: `uv run python -c "from app.models import LoginRequest, RegisterRequest, ClassItem; print('ok')"` 输出 `ok`

### 任务 15: CREATE backend/app/services/csv_import.py

- **DEPENDS_ON**: T6
- **IMPLEMENT**:
  ```python
  import csv
  import io
  import re
  from dataclasses import dataclass

  SNO_PATTERN = re.compile(r"^\d{4,32}$")  # 宽松学号格式(4-32 位数字)

  @dataclass
  class CsvRow:
      row_no: int
      sno: str
      sname: str

  @dataclass
  class CsvParseResult:
      total_rows: int
      valid: list[CsvRow]
      skipped: list[dict]  # [{row, sno, reason}]

  def parse_student_csv(raw: bytes) -> CsvParseResult:
      text = None
      for encoding in ("utf-8-sig", "utf-8", "gbk"):
          try:
              text = raw.decode(encoding)
              break
          except UnicodeDecodeError:
              continue
      if text is None:
          return CsvParseResult(0, [], [{"row": 0, "sno": "", "reason": "编码无法识别"}])

      reader = csv.reader(io.StringIO(text))
      rows = list(reader)
      skipped = []
      valid = []

      # 跳过表头(宽松判断)
      start_idx = 0
      if rows and len(rows[0]) >= 2 and not SNO_PATTERN.match((rows[0][0] or "").strip()):
          start_idx = 1

      for i, row in enumerate(rows[start_idx:], start=start_idx + 1):
          if len(row) < 2:
              skipped.append({"row": i, "sno": "", "reason": "列数不足"})
              continue
          sno = (row[0] or "").strip()
          sname = (row[1] or "").strip()
          if not sno or not sname:
              skipped.append({"row": i, "sno": sno, "reason": "学号或姓名为空"})
              continue
          if not SNO_PATTERN.match(sno):
              skipped.append({"row": i, "sno": sno, "reason": "学号格式无效"})
              continue
          valid.append(CsvRow(row_no=i, sno=sno, sname=sname))

      return CsvParseResult(total_rows=len(rows) - start_idx, valid=valid, skipped=skipped)
  ```
- **GOTCHA**:
  - 必须用 `utf-8-sig` 优先(剥 BOM)
  - 表头检测用 `SNO_PATTERN.match` 判断第一列是否像学号,不像则是表头
  - 不在解析阶段查 DB,返回 `valid` 列表由路由层在事务中批量插入
- **VALIDATE**:
  ```bash
  uv run python -c "
  from app.services.csv_import import parse_student_csv
  r = parse_student_csv(b'sno,sname\n20260001,\u5f20\u4e09\n20260002,\u674e\u56db\n')
  assert len(r.valid) == 2
  assert r.valid[0].sno == '20260001'
  print('ok')
  "
  ```

### 任务 16: CREATE backend/app/services/user_stats.py

- **DEPENDS_ON**: 无
- **IMPLEMENT**:
  ```python
  async def finalize_session_stats(conn, user_id: int, correct_count: int, total: int):
      """会话 finalize 时更新用户预聚合字段"""
      async with conn.cursor() as cur:
          await cur.execute(
              "UPDATE users SET "
              "session_count=session_count+1, "
              "total_questions=total_questions+%s, "
              "correct_count=correct_count+%s, "
              "last_active_at=NOW() "
              "WHERE id=%s",
              (total, correct_count, user_id)
          )
  ```
- **VALIDATE**: 由 T17 `practice.py` 改造后集成验证

### 任务 17: UPDATE backend/app/routers/practice.py 改造为可选鉴权 + 事务落库

- **DEPENDS_ON**: T8, T10, T16
- **IMPLEMENT**: 在所有 5 个端点加 `Depends(get_optional_user)`,扩展内存 session 字段与登录态分支

  **关键改动**(相对现有代码):

  **1. start 端点**:
  ```python
  from datetime import datetime
  from app.deps import get_optional_user

  @router.post("/practice/start", response_model=StartResponse)
  async def start_practice(user=Depends(get_optional_user)):
      session_id = str(uuid.uuid4())
      questions = draw_questions(easy_count=3, medium_count=2)
      now = datetime.now()
      session = {
          "session_id": session_id,
          "user_id": user["id"] if user else None,
          "questions": questions,
          "results": {},
          "attempts": [],  # 每次 submit/skip 的流水
          "question_enter_time": {q["id"]: now for q in questions},  # 简化:所有题起点相同
          "created_at": now,
      }
      sessions[session_id] = session
      # ... question_infos 构造逻辑不变 ...
      return StartResponse(session_id=session_id, questions=question_infos)
  ```

  **2. submit 端点**:
  - 在 `q_result["correct"] = True` 分支前追加记录 attempt 流水
  - 在所有错误分支(forbidden/syntax_error/wrong_answer)同样记录 attempt
  - 不要在 submit 里写 DB,只更新内存

  关键代码片段(插入到 submit 函数末尾,return 前):
  ```python
  # 记录流水(内存)
  attempt_record = {
      "question_id": req.question_id,
      "question_title": question["title"],
      "difficulty": question["difficulty"],
      "student_sql": req.student_sql,
      "is_correct": bool(q_result["correct"]),
      "ai_analysis": resp.ai_analysis if hasattr(resp, 'ai_analysis') else None,
      "mysql_error": resp.mysql_error if hasattr(resp, 'mysql_error') else None,
      "entered_at": session["question_enter_time"].get(req.question_id),
      "submitted_at": datetime.now(),
      "attempts_used": attempts_used,
  }
  session["attempts"].append(attempt_record)
  ```

  **3. skip 端点**:
  ```python
  attempt_record = {
      "question_id": req.question_id,
      "question_title": question["title"],
      "difficulty": question["difficulty"],
      "student_sql": None,
      "is_correct": False,
      "ai_analysis": None,
      "mysql_error": None,
      "entered_at": session["question_enter_time"].get(req.question_id),
      "submitted_at": datetime.now(),
      "attempts_used": 0,
  }
  session["attempts"].append(attempt_record)
  ```

  **4. summary 端点**:
  ```python
  from app.services.database import transaction
  from app.services.user_stats import finalize_session_stats

  @router.post("/practice/summary", response_model=SummaryResponse)
  async def get_summary(req: SummaryRequest):
      session = sessions.get(req.session_id)
      if not session:
          raise HTTPException(status_code=404, detail="Session not found")

      # ... 现有 details/score/ai_suggestion 计算逻辑不变 ...

      # 新增: 登录态落库
      if session["user_id"] is not None:
          now = datetime.now()
          duration = int((now - session["created_at"]).total_seconds())
          async with transaction() as conn:
              async with conn.cursor() as cur:
                  await cur.execute(
                      "INSERT INTO practice_session "
                      "(session_uuid, user_id, started_at, ended_at, status, score, total, duration_seconds) "
                      "VALUES (%s, %s, %s, %s, 'completed', %s, %s, %s)",
                      (session["session_id"], session["user_id"],
                       session["created_at"], now, score, len(details), duration)
                  )
                  ps_id = cur.lastrowid
                  # 去重:每题只存最后一次作答
                  last_attempt_per_q = {}
                  for att in session["attempts"]:
                      last_attempt_per_q[att["question_id"]] = att
                  for att in last_attempt_per_q.values():
                      duration_sec = None
                      if att["entered_at"] and att["submitted_at"]:
                          duration_sec = int((att["submitted_at"] - att["entered_at"]).total_seconds())
                      await cur.execute(
                          "INSERT INTO question_attempt "
                          "(session_id, question_id, question_title, difficulty, "
                          "entered_at, submitted_at, student_sql, is_correct, ai_analysis, "
                          "mysql_error, attempts_used, duration_seconds) "
                          "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                          (ps_id, att["question_id"], att["question_title"], att["difficulty"],
                           att["entered_at"], att["submitted_at"], att["student_sql"],
                           int(att["is_correct"]), att["ai_analysis"], att["mysql_error"],
                           att["attempts_used"], duration_sec)
                      )
              await finalize_session_stats(conn, session["user_id"], score, len(details))

      del sessions[req.session_id]
      return SummaryResponse(...)
  ```
- **GOTCHA**:
  - 匿名分支行为必须与现有 **100% 相同**,不得有任何副作用
  - 事务失败不应阻塞返回 summary(老师做题过程中 DB 异常不能影响用户体验) — **决策**: 事务失败时 `logger.exception` 记录,把该 session 丢进一个"待重写"内存列表(P1 处理)或直接吞异常。MVP 采用**丢异常让前端重试**方案,避免数据不一致
  - **修订**: 上面代码保持事务异常向上抛,前端 summary 阶段显示"记录保存失败,请刷新重试"
  - `question_attempt` 每题只存最后一次作答,不保留中间错误记录(减少数据量,与需求"最近一次状态"对齐)
  - `session["user_id"]` 在 start 时固定,后续如果 token 在做题中途过期不会影响本次记录
- **VALIDATE**:
  - 匿名流程: `curl -X POST /api/practice/start` → 不传 Authorization → 完成做题流程,查库 `SELECT COUNT(*) FROM practice_session` = 0
  - 登录态: 带 token 走一轮 → 查库 `SELECT * FROM practice_session ORDER BY id DESC LIMIT 1` 有一行,`SELECT COUNT(*) FROM question_attempt WHERE session_id=?` = 5

### 任务 18: CREATE backend/app/routers/me.py

- **DEPENDS_ON**: T8, T14
- **IMPLEMENT**:
  - `GET /me/sessions?page=1&size=20` — 查 `practice_session WHERE user_id=? ORDER BY started_at DESC LIMIT ?, ?`,返回 `SessionListResponse`
  - `GET /me/sessions/{session_id}` — owner 校验 + 查 `practice_session` + 查 `question_attempt`
  - `GET /me/wrong-questions` — 用 CTE + ROW_NUMBER 取每题最近一次,筛选 `is_correct=0`

  **关键代码**:
  ```python
  from fastapi import APIRouter, Depends, HTTPException
  from app.deps import require_student
  from app.services.database import get_pool
  from app.models import (SessionListResponse, SessionListItem, SessionDetailResponse,
                          AttemptDetail, WrongQuestionsResponse, WrongQuestionItem)

  router = APIRouter(prefix="/me", tags=["me"])

  @router.get("/sessions", response_model=SessionListResponse)
  async def list_my_sessions(page: int = 1, size: int = 20, user=Depends(require_student)):
      offset = (page - 1) * size
      pool = get_pool()
      async with pool.acquire() as conn:
          async with conn.cursor() as cur:
              await cur.execute(
                  "SELECT COUNT(*) FROM practice_session WHERE user_id=%s", (user["id"],)
              )
              total = (await cur.fetchone())[0]
              await cur.execute(
                  "SELECT id, started_at, ended_at, status, score, total, duration_seconds "
                  "FROM practice_session WHERE user_id=%s ORDER BY started_at DESC LIMIT %s OFFSET %s",
                  (user["id"], size, offset)
              )
              rows = await cur.fetchall()
      items = [
          SessionListItem(
              id=r[0], started_at=r[1].isoformat() if r[1] else "",
              ended_at=r[2].isoformat() if r[2] else None,
              status=r[3], score=r[4], total=r[5], duration_seconds=r[6]
          ) for r in rows
      ]
      return SessionListResponse(total=total, items=items)

  @router.get("/sessions/{session_id}", response_model=SessionDetailResponse)
  async def get_my_session(session_id: int, user=Depends(require_student)):
      pool = get_pool()
      async with pool.acquire() as conn:
          async with conn.cursor() as cur:
              await cur.execute(
                  "SELECT id, started_at, ended_at, status, score, total, duration_seconds, user_id "
                  "FROM practice_session WHERE id=%s", (session_id,)
              )
              row = await cur.fetchone()
              if not row or row[7] != user["id"]:
                  raise HTTPException(404, "会话不存在")
              session_item = SessionListItem(
                  id=row[0], started_at=row[1].isoformat(),
                  ended_at=row[2].isoformat() if row[2] else None,
                  status=row[3], score=row[4], total=row[5], duration_seconds=row[6]
              )
              await cur.execute(
                  "SELECT question_id, question_title, difficulty, is_correct, student_sql, "
                  "ai_analysis, attempts_used, duration_seconds "
                  "FROM question_attempt WHERE session_id=%s ORDER BY id ASC",
                  (session_id,)
              )
              attempt_rows = await cur.fetchall()
      attempts = [
          AttemptDetail(
              question_id=r[0], question_title=r[1], difficulty=r[2],
              is_correct=bool(r[3]), student_sql=r[4], ai_analysis=r[5],
              attempts_used=r[6], duration_seconds=r[7]
          ) for r in attempt_rows
      ]
      return SessionDetailResponse(session=session_item, attempts=attempts)

  @router.get("/wrong-questions", response_model=WrongQuestionsResponse)
  async def get_wrong_questions(user=Depends(require_student)):
      pool = get_pool()
      async with pool.acquire() as conn:
          async with conn.cursor() as cur:
              await cur.execute(
                  """
                  WITH latest AS (
                      SELECT qa.*,
                             ROW_NUMBER() OVER (PARTITION BY qa.question_id
                                                ORDER BY qa.submitted_at DESC, qa.id DESC) AS rn
                      FROM question_attempt qa
                      JOIN practice_session ps ON qa.session_id = ps.id
                      WHERE ps.user_id=%s AND qa.submitted_at IS NOT NULL
                  )
                  SELECT question_id, question_title, difficulty, submitted_at,
                         student_sql, ai_analysis
                  FROM latest WHERE rn=1 AND is_correct=0
                  ORDER BY submitted_at DESC
                  """,
                  (user["id"],)
              )
              rows = await cur.fetchall()
      items = [
          WrongQuestionItem(
              question_id=r[0], question_title=r[1], difficulty=r[2],
              last_submitted_at=r[3].isoformat(), last_student_sql=r[4], last_ai_analysis=r[5]
          ) for r in rows
      ]
      return WrongQuestionsResponse(items=items)
  ```
- **GOTCHA**:
  - 窗口函数需要 MySQL 8+ (Railway MySQL 镜像默认 8.x,OK)
  - Session detail 需 owner 校验,不能让学生 A 查 B 的会话
- **VALIDATE**: 学生 token 调用 `curl /api/me/sessions` 成功返回;`/api/me/wrong-questions` 返回动态列表

### 任务 19: CREATE backend/app/routers/admin.py

- **DEPENDS_ON**: T8, T14, T15
- **IMPLEMENT**: 全部 admin 端点。关键实现要点:

  ```python
  from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
  from app.deps import require_admin
  from app.services.database import get_pool, transaction
  from app.services.password import hash_password
  from app.services.csv_import import parse_student_csv
  from app.models import (
      ClassListResponse, ClassItem, ClassCreateRequest, ClassUpdateRequest,
      ClassStudentsResponse, StudentInClass, CsvImportResponse, CsvImportSkipped,
      StudentCreateRequest, StudentUpdateRequest, StudentDetailResponse,
      ResetPasswordResponse, SessionListResponse, SessionListItem, SessionDetailResponse,
      AttemptDetail,
  )

  router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])

  # ---- 班级 CRUD ----

  @router.get("/classes", response_model=ClassListResponse)
  async def list_classes():
      pool = get_pool()
      async with pool.acquire() as conn:
          async with conn.cursor() as cur:
              await cur.execute(
                  "SELECT c.id, c.name, COUNT(u.id) FROM classes c "
                  "LEFT JOIN users u ON u.class_id=c.id AND u.role='student' "
                  "WHERE c.deleted_at IS NULL "
                  "GROUP BY c.id, c.name ORDER BY c.id"
              )
              rows = await cur.fetchall()
      items = [
          ClassItem(id=r[0], name=r[1], student_count=r[2], deletable=(r[0] != 1))
          for r in rows
      ]
      return ClassListResponse(items=items)

  @router.post("/classes", response_model=ClassItem, status_code=201)
  async def create_class(req: ClassCreateRequest):
      name = req.name.strip()
      if not name:
          raise HTTPException(400, "班级名不能为空")
      async with transaction() as conn:
          async with conn.cursor() as cur:
              await cur.execute(
                  "SELECT id FROM classes WHERE name=%s AND deleted_at IS NULL", (name,)
              )
              if await cur.fetchone():
                  raise HTTPException(409, "班级名已存在")
              await cur.execute("INSERT INTO classes (name) VALUES (%s)", (name,))
              new_id = cur.lastrowid
      return ClassItem(id=new_id, name=name, student_count=0, deletable=True)

  @router.patch("/classes/{class_id}", response_model=ClassItem)
  async def update_class(class_id: int, req: ClassUpdateRequest):
      if class_id == 1:
          raise HTTPException(403, "未知班不可改名")
      # ... 类似实现 ...

  @router.delete("/classes/{class_id}")
  async def delete_class(class_id: int):
      if class_id == 1:
          raise HTTPException(403, "未知班不可删除")
      async with transaction() as conn:
          async with conn.cursor() as cur:
              await cur.execute(
                  "SELECT COUNT(*) FROM users WHERE class_id=%s AND role='student'",
                  (class_id,)
              )
              if (await cur.fetchone())[0] > 0:
                  raise HTTPException(409, "班级内仍有学生,请先转移到其他班级")
              await cur.execute(
                  "UPDATE classes SET deleted_at=NOW() WHERE id=%s AND deleted_at IS NULL",
                  (class_id,)
              )
      return {"ok": True}

  # ---- 班级看板 ----

  @router.get("/classes/{class_id}/students", response_model=ClassStudentsResponse)
  async def class_students(
      class_id: int,
      sort: str = Query("last_active", regex="^(sno|sname|accuracy|last_active|session_count)$"),
      order: str = Query("desc", regex="^(asc|desc)$"),
      search: str | None = None,
  ):
      sort_column_map = {
          "sno": "sno", "sname": "sname", "accuracy": "accuracy",
          "last_active": "last_active_at", "session_count": "session_count",
      }
      col = sort_column_map[sort]
      pool = get_pool()
      async with pool.acquire() as conn:
          async with conn.cursor() as cur:
              await cur.execute("SELECT name FROM classes WHERE id=%s", (class_id,))
              row = await cur.fetchone()
              if not row:
                  raise HTTPException(404, "班级不存在")
              class_name = row[0]
              where = "class_id=%s AND role='student'"
              args = [class_id]
              if search:
                  where += " AND (sno LIKE %s OR sname LIKE %s)"
                  args.extend([f"%{search}%", f"%{search}%"])
              sql = (
                  f"SELECT sno, sname, login_count, session_count, total_questions, "
                  f"correct_count, last_active_at, is_active, "
                  f"IF(total_questions>0, correct_count/total_questions, 0) AS accuracy "
                  f"FROM users WHERE {where} "
                  f"ORDER BY {col} {order.upper()}"
              )
              await cur.execute(sql, args)
              rows = await cur.fetchall()
      items = [
          StudentInClass(
              sno=r[0], sname=r[1], login_count=r[2], session_count=r[3],
              total_questions=r[4], correct_count=r[5],
              last_active_at=r[6].isoformat() if r[6] else None,
              is_active=bool(r[7]), accuracy=float(r[8]),
          ) for r in rows
      ]
      return ClassStudentsResponse(class_id=class_id, class_name=class_name, items=items)

  # ---- CSV 导入 ----

  @router.post("/classes/{class_id}/import-csv", response_model=CsvImportResponse)
  async def import_csv(class_id: int, file: UploadFile = File(...)):
      if not file.filename or not file.filename.lower().endswith(".csv"):
          raise HTTPException(400, "请上传 .csv 文件")
      content = await file.read()
      result = parse_student_csv(content)

      skipped = [
          CsvImportSkipped(row=s["row"], sno=s.get("sno", ""), reason=s["reason"])
          for s in result.skipped
      ]
      imported = 0

      if result.valid:
          # 先批量 hash(CPU 密集,不放事务内)
          hashed_rows = [
              (r.sno, r.sname, hash_password(r.sno), class_id, r.row_no) for r in result.valid
          ]
          async with transaction() as conn:
              async with conn.cursor() as cur:
                  await cur.execute(
                      "SELECT id FROM classes WHERE id=%s AND deleted_at IS NULL", (class_id,)
                  )
                  if not await cur.fetchone():
                      raise HTTPException(404, "班级不存在")
                  for sno, sname, pwd_hash, cid, row_no in hashed_rows:
                      await cur.execute("SELECT id FROM users WHERE sno=%s", (sno,))
                      if await cur.fetchone():
                          skipped.append(CsvImportSkipped(row=row_no, sno=sno, reason="学号已存在"))
                          continue
                      await cur.execute(
                          "INSERT INTO users (role, sno, sname, password_hash, class_id, must_change_password) "
                          "VALUES ('student', %s, %s, %s, %s, 1)",
                          (sno, sname, pwd_hash, cid)
                      )
                      imported += 1
      return CsvImportResponse(
          total_rows=result.total_rows,
          imported=imported,
          skipped=skipped,
      )

  # ---- 学生管理 ----

  @router.post("/classes/{class_id}/students", status_code=201)
  async def add_student(class_id: int, req: StudentCreateRequest):
      async with transaction() as conn:
          async with conn.cursor() as cur:
              await cur.execute(
                  "SELECT id FROM classes WHERE id=%s AND deleted_at IS NULL", (class_id,)
              )
              if not await cur.fetchone():
                  raise HTTPException(404, "班级不存在")
              await cur.execute("SELECT id FROM users WHERE sno=%s", (req.sno,))
              if await cur.fetchone():
                  raise HTTPException(409, "学号已存在")
              await cur.execute(
                  "INSERT INTO users (role, sno, sname, password_hash, class_id, must_change_password) "
                  "VALUES ('student', %s, %s, %s, %s, 1)",
                  (req.sno, req.sname, hash_password(req.sno), class_id)
              )
      return {"ok": True}

  @router.patch("/students/{sno}")
  async def update_student(sno: str, req: StudentUpdateRequest):
      updates = []
      args = []
      if req.class_id is not None:
          updates.append("class_id=%s")
          args.append(req.class_id)
      if req.is_active is not None:
          updates.append("is_active=%s")
          args.append(int(req.is_active))
          if not req.is_active:
              updates.append("token_invalidate_at=UTC_TIMESTAMP()")
      if req.sname is not None:
          updates.append("sname=%s")
          args.append(req.sname)
      if not updates:
          return {"ok": True}
      args.append(sno)
      async with transaction() as conn:
          async with conn.cursor() as cur:
              await cur.execute(
                  f"UPDATE users SET {', '.join(updates)} WHERE sno=%s AND role='student'",
                  args
              )
      return {"ok": True}

  @router.post("/students/{sno}/reset-password", response_model=ResetPasswordResponse)
  async def reset_student_password(sno: str):
      async with transaction() as conn:
          async with conn.cursor() as cur:
              await cur.execute("SELECT id FROM users WHERE sno=%s AND role='student'", (sno,))
              if not await cur.fetchone():
                  raise HTTPException(404, "学生不存在")
              await cur.execute(
                  "UPDATE users SET password_hash=%s, must_change_password=1, "
                  "token_invalidate_at=UTC_TIMESTAMP() WHERE sno=%s",
                  (hash_password(sno), sno)
              )
      return ResetPasswordResponse(ok=True, new_password=sno)

  @router.get("/students/{sno}", response_model=StudentDetailResponse)
  async def student_detail(sno: str):
      pool = get_pool()
      async with pool.acquire() as conn:
          async with conn.cursor() as cur:
              await cur.execute(
                  "SELECT u.sno, u.sname, u.class_id, c.name, u.is_active, u.login_count, "
                  "u.session_count, u.total_questions, u.correct_count, u.last_active_at "
                  "FROM users u LEFT JOIN classes c ON u.class_id=c.id "
                  "WHERE u.sno=%s AND u.role='student'",
                  (sno,)
              )
              row = await cur.fetchone()
      if not row:
          raise HTTPException(404, "学生不存在")
      accuracy = row[8] / row[7] if row[7] > 0 else 0
      return StudentDetailResponse(
          sno=row[0], sname=row[1], class_id=row[2], class_name=row[3],
          is_active=bool(row[4]), login_count=row[5], session_count=row[6],
          total_questions=row[7], correct_count=row[8], accuracy=accuracy,
          last_active_at=row[9].isoformat() if row[9] else None,
      )

  @router.get("/students/{sno}/sessions", response_model=SessionListResponse)
  async def student_sessions(sno: str, page: int = 1, size: int = 20):
      offset = (page - 1) * size
      pool = get_pool()
      async with pool.acquire() as conn:
          async with conn.cursor() as cur:
              await cur.execute("SELECT id FROM users WHERE sno=%s AND role='student'", (sno,))
              row = await cur.fetchone()
              if not row:
                  raise HTTPException(404, "学生不存在")
              user_id = row[0]
              await cur.execute(
                  "SELECT COUNT(*) FROM practice_session WHERE user_id=%s", (user_id,)
              )
              total = (await cur.fetchone())[0]
              await cur.execute(
                  "SELECT id, started_at, ended_at, status, score, total, duration_seconds "
                  "FROM practice_session WHERE user_id=%s "
                  "ORDER BY started_at DESC LIMIT %s OFFSET %s",
                  (user_id, size, offset)
              )
              rows = await cur.fetchall()
      items = [
          SessionListItem(
              id=r[0], started_at=r[1].isoformat() if r[1] else "",
              ended_at=r[2].isoformat() if r[2] else None,
              status=r[3], score=r[4], total=r[5], duration_seconds=r[6]
          ) for r in rows
      ]
      return SessionListResponse(total=total, items=items)

  @router.get("/sessions/{session_id}/attempts", response_model=SessionDetailResponse)
  async def session_attempts(session_id: int):
      # 实现同 /me/sessions/{id},但不做 owner 校验(管理员可查任何会话)
      ...
  ```
- **GOTCHA**:
  - 班级看板排序字段必须白名单(`Query(regex=...)`),防 SQL 注入
  - 删除班级前检查学生数量,有学生阻止删除(需求: 软删除保留历史,但需老师先转移学生)
  - 重置密码必须同时更新 `token_invalidate_at`,立即失效该学生所有 token
  - 停用账号(`is_active=0`)同步更新 `token_invalidate_at`
- **VALIDATE**: 管理员 token 调用:
  - `curl /api/admin/classes` → 至少有"未知班"
  - `curl -X POST /api/admin/classes -d '{"name":"2024计科1班"}'` → 201
  - `curl -F "file=@test.csv" /api/admin/classes/2/import-csv` → 返回导入结果
  - `curl /api/admin/classes/2/students` → 返回学生列表

### 任务 20: UPDATE backend/app/main.py 注册 me/admin/auth 路由

- **DEPENDS_ON**: T13, T18, T19
- **IMPLEMENT**: 见 T12,已在 T12 完成
- **VALIDATE**: `curl /api/auth/me` / `curl /api/me/sessions` / `curl /api/admin/classes` 均返回合理响应(401 或数据)

### 任务 21: 后端 E2E 验证(curl 串通所有 API)

- **DEPENDS_ON**: T17, T19, T20
- **IMPLEMENT**: 本地启动应用,手写一个 bash 测试脚本或逐步 curl:
  1. 管理员首次登录 → 得到 token_1 + `must_change_password=true`
  2. token_1 调 `/api/admin/classes` → 403 `must_change_password`
  3. token_1 调 `/api/auth/change-password` → 成功
  4. token_1 再调 `/api/admin/classes` → 200
  5. 建班 → 注册学生(sno=20260001) → 学生登录(sno/20260001) → token_2 + `must_change_password=true`
  6. token_2 改密 → 匿名做一组练习(不带 token) → summary 验证库中无新 session
  7. token_2 带 token 做一组练习 → summary → 查 `/api/me/sessions` 有一行
  8. 管理员 `/api/admin/students/20260001` → 看到学生详情
  9. 管理员 `/api/admin/students/20260001/reset-password` → 返回新密码
  10. token_2 再做任何操作 → 401 `token 已失效`
- **VALIDATE**: 上述 10 步全部符合预期响应

### 任务 22: UPDATE backend/app/services/sql_executor.py 兼容性检查

- **DEPENDS_ON**: T17
- **IMPLEMENT**: **不修改**,仅确认 `execute_sql` 返回格式的兼容性
- **VALIDATE**: T21 的登录态做题路径能正确获取 `ai_analysis` 并存入 `question_attempt`

### 任务 23: UPDATE frontend/index.html 扩展多 section 多视图

- **DEPENDS_ON**: T13, T18, T19(后端 API 必须可用)
- **IMPLEMENT**:
  - 保留现有 `start-screen`/`practice-screen`/`summary-screen` 三个 section
  - 新增顶部导航栏 `<nav id="topnav">`,未登录时展示 "登录 | 注册 | 游客" 三按钮,登录后展示 "个人中心 / 退出"(学生)或 "班级管理 / 退出"(管理员)
  - 新增 7 个新 section:
    - `login-screen`
    - `register-screen`
    - `change-password-screen` (强制改密版)
    - `me-screen` (学生个人中心,含"历次练习 / 错题本 / 修改密码"子页)
    - `admin-classes-screen`
    - `admin-class-students-screen`
    - `admin-student-detail-screen`
  - 每个 section 加 `data-view="login" | "register" | ...` 属性,JS 路由根据 hash 切换显示
- **GOTCHA**:
  - **不要**破坏现有 section 的 DOM ID(`start-btn`/`practice-screen` 等),现有测试和 E2E 依赖它们
  - 强制改密页面不展示顶栏(锁住用户)
- **VALIDATE**: 浏览器打开 `http://localhost:8004` → 切换 hash 能看到不同 section(JS 路由建立后)

### 任务 24: CREATE frontend/js/auth.js

- **DEPENDS_ON**: 无(前端基础)
- **IMPLEMENT**:
  ```js
  const TOKEN_KEY = 'sql_aixue_token';
  const USER_KEY = 'sql_aixue_user';

  export function saveAuth(token, user) {
      localStorage.setItem(TOKEN_KEY, token);
      localStorage.setItem(USER_KEY, JSON.stringify(user));
  }

  export function getToken() {
      const token = localStorage.getItem(TOKEN_KEY);
      if (!token) return null;
      try {
          const payload = JSON.parse(atob(token.split('.')[1]));
          if (payload.exp * 1000 < Date.now()) {
              clearAuth();
              return null;
          }
          return token;
      } catch {
          return null;
      }
  }

  export function getUser() {
      const raw = localStorage.getItem(USER_KEY);
      return raw ? JSON.parse(raw) : null;
  }

  export function clearAuth() {
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(USER_KEY);
  }

  export function isLoggedIn() {
      return !!getToken();
  }

  export function isAdmin() {
      const u = getUser();
      return u && u.role === 'admin';
  }

  export function routeGuard(hash) {
      const user = getUser();
      const protectedStudent = ['#/me', '#/me/sessions', '#/me/wrong', '#/practice'];
      const protectedAdmin = ['#/admin', '#/admin/classes', '#/admin/student'];
      // must_change_password 强制页
      if (user && user.must_change_password && hash !== '#/change-password-forced') {
          location.hash = '#/change-password-forced';
          return false;
      }
      if (protectedAdmin.some(p => hash.startsWith(p)) && (!user || user.role !== 'admin')) {
          location.hash = '#/login';
          return false;
      }
      if (protectedStudent.some(p => hash.startsWith(p)) && !isLoggedIn()) {
          // practice 允许匿名,其他拒绝
          if (!hash.startsWith('#/practice') && !user) {
              location.hash = '#/login';
              return false;
          }
      }
      return true;
  }
  ```
- **GOTCHA**:
  - `atob` 解析 JWT payload 只是客户端 exp 预检,服务端才是权威校验
  - `#/practice` 允许匿名 + 登录两种路径,路由守卫特殊处理
- **VALIDATE**: 浏览器控制台 `import('./auth.js').then(m => console.log(m.isLoggedIn()))` 无报错

### 任务 25: UPDATE frontend/js/api.js 添加认证头与新 API

- **DEPENDS_ON**: T24
- **IMPLEMENT**:
  ```js
  import { getToken, clearAuth } from './auth.js';

  const API_BASE = "/api";

  async function apiCall(path, options = {}) {
      const token = getToken();
      const headers = { ...(options.headers || {}) };
      if (options.body && !(options.body instanceof FormData)) {
          headers['Content-Type'] = 'application/json';
      }
      if (token) headers['Authorization'] = `Bearer ${token}`;
      const resp = await fetch(`${API_BASE}${path}`, { ...options, headers });
      if (resp.status === 401) {
          clearAuth();
          if (!location.hash.startsWith('#/login')) location.hash = '#/login';
          throw new Error('未授权');
      }
      if (resp.status === 403) {
          const data = await resp.json();
          if (data.detail === 'must_change_password') {
              location.hash = '#/change-password-forced';
              throw new Error('需强制改密');
          }
          throw new Error(data.detail || '权限不足');
      }
      if (!resp.ok) {
          const data = await resp.json().catch(() => ({}));
          throw new Error(data.detail || `HTTP ${resp.status}`);
      }
      return resp.json();
  }

  // 保留现有 5 个练习 API(修改为使用 apiCall)
  export const startPractice = () => apiCall('/practice/start', { method: 'POST' });
  export const submitAnswer = (session_id, question_id, student_sql) =>
      apiCall('/practice/submit', { method: 'POST', body: JSON.stringify({session_id, question_id, student_sql}) });
  export const skipQuestion = (session_id, question_id) =>
      apiCall('/practice/skip', { method: 'POST', body: JSON.stringify({session_id, question_id}) });
  export const getSummary = (session_id) =>
      apiCall('/practice/summary', { method: 'POST', body: JSON.stringify({session_id}) });
  export const getTableSchema = (table_name) => apiCall(`/tables/${table_name}/schema`);

  // 新增认证 API
  export const login = (username, password) =>
      apiCall('/auth/login', { method: 'POST', body: JSON.stringify({username, password}) });
  export const register = (sno, sname, password, class_id) =>
      apiCall('/auth/register', { method: 'POST', body: JSON.stringify({sno, sname, password, class_id}) });
  export const logout = () => apiCall('/auth/logout', { method: 'POST' });
  export const changePassword = (old_password, new_password) =>
      apiCall('/auth/change-password', { method: 'POST', body: JSON.stringify({old_password, new_password}) });
  export const getMe = () => apiCall('/auth/me');

  // Me API
  export const getMySessions = (page=1, size=20) => apiCall(`/me/sessions?page=${page}&size=${size}`);
  export const getMySessionDetail = (session_id) => apiCall(`/me/sessions/${session_id}`);
  export const getWrongQuestions = () => apiCall('/me/wrong-questions');

  // Admin API
  export const listClasses = () => apiCall('/admin/classes');
  export const createClass = (name) => apiCall('/admin/classes', { method: 'POST', body: JSON.stringify({name}) });
  export const renameClass = (id, name) => apiCall(`/admin/classes/${id}`, { method: 'PATCH', body: JSON.stringify({name}) });
  export const deleteClass = (id) => apiCall(`/admin/classes/${id}`, { method: 'DELETE' });
  export const listClassStudents = (id, sort='last_active', order='desc', search='') =>
      apiCall(`/admin/classes/${id}/students?sort=${sort}&order=${order}&search=${encodeURIComponent(search)}`);
  export const importCsv = (class_id, file) => {
      const fd = new FormData();
      fd.append('file', file);
      return apiCall(`/admin/classes/${class_id}/import-csv`, { method: 'POST', body: fd });
  };
  export const getStudentDetail = (sno) => apiCall(`/admin/students/${sno}`);
  export const getStudentSessions = (sno, page=1, size=20) =>
      apiCall(`/admin/students/${sno}/sessions?page=${page}&size=${size}`);
  export const getSessionAttempts = (session_id) => apiCall(`/admin/sessions/${session_id}/attempts`);
  export const resetPassword = (sno) => apiCall(`/admin/students/${sno}/reset-password`, { method: 'POST' });
  export const updateStudent = (sno, updates) =>
      apiCall(`/admin/students/${sno}`, { method: 'PATCH', body: JSON.stringify(updates) });
  export const addStudent = (class_id, sno, sname) =>
      apiCall(`/admin/classes/${class_id}/students`, { method: 'POST', body: JSON.stringify({sno, sname}) });
  ```
- **GOTCHA**:
  - FormData 不要手动设 Content-Type(浏览器自动加 boundary)
  - 401 清 token 并跳登录;403 must_change_password 跳强制改密
- **VALIDATE**: 浏览器控制台 `import('./api.js').then(m => m.login('admin','admin').then(console.log))` 返回 token

### 任务 26: UPDATE frontend/js/app.js 重构为 hash 路由 + 视图控制器

- **DEPENDS_ON**: T23, T24, T25
- **IMPLEMENT**:
  - 删除原有的直接绑定事件逻辑
  - 重构为:
    ```js
    import { routeGuard, isLoggedIn, isAdmin, getUser, clearAuth } from './auth.js';
    import { initLoginView } from './views/login.js';
    import { initRegisterView } from './views/register.js';
    import { initChangePasswordView } from './views/change-password.js';
    import { initMeView } from './views/me.js';
    import { initAdminView } from './views/admin.js';
    import { initPracticeView } from './views/practice.js';  // 现有 practice 逻辑迁移至此

    const routes = {
        '#/': renderHome,
        '#/login': initLoginView,
        '#/register': initRegisterView,
        '#/change-password-forced': () => initChangePasswordView(true),
        '#/change-password': () => initChangePasswordView(false),
        '#/practice': initPracticeView,
        '#/me': initMeView,
        '#/me/sessions': initMeView,
        '#/me/wrong': initMeView,
        '#/admin': initAdminView,
    };

    function render() {
        const hash = location.hash || '#/';
        if (!routeGuard(hash)) return;
        // 隐藏所有 section
        document.querySelectorAll('section[data-view]').forEach(s => s.style.display = 'none');
        // 找到对应的 view handler
        const handler = routes[hash] || routes[Object.keys(routes).find(k => hash.startsWith(k))] || renderHome;
        handler();
        updateTopNav();
    }

    function renderHome() { /* 显示首页 section */ }
    function updateTopNav() { /* 根据 getUser() 显示不同按钮 */ }

    window.addEventListener('hashchange', render);
    window.addEventListener('load', render);
    ```
  - 现有 `handleStart/handleSubmit/handleSkip` 等逻辑迁移到 `views/practice.js`,**保持现有 DOM ID 和行为不变**
- **GOTCHA**:
  - 路由 handler 只负责**显示 section + 初始化事件**,状态保存在模块级变量
  - `hashchange` 事件必须判断新旧 hash,避免重复渲染
- **VALIDATE**: 浏览器 → 首页 → 点登录 → 登录表单显示;点"开始练习"(匿名)→ 切到 practice section,与改造前行为一致

### 任务 27: CREATE frontend/js/views/login.js

- **DEPENDS_ON**: T23, T24, T25
- **IMPLEMENT**:
  ```js
  import { login } from '../api.js';
  import { saveAuth, getUser } from '../auth.js';

  export function initLoginView() {
      const section = document.querySelector('#login-screen');
      section.style.display = 'block';
      const form = section.querySelector('form');
      form.onsubmit = async (e) => {
          e.preventDefault();
          const username = form.username.value.trim();
          const password = form.password.value;
          try {
              const resp = await login(username, password);
              saveAuth(resp.token, {
                  role: resp.role, sno: resp.sno, sname: resp.sname,
                  must_change_password: resp.must_change_password,
              });
              if (resp.must_change_password) {
                  location.hash = '#/change-password-forced';
              } else if (resp.role === 'admin') {
                  location.hash = '#/admin';
              } else {
                  location.hash = '#/me';
              }
          } catch (err) {
              alert(err.message);
          }
      };
  }
  ```
- **VALIDATE**: 浏览器填写 admin/admin → 提交 → 跳到强制改密页

### 任务 28: CREATE frontend/js/views/register.js, change-password.js

- **DEPENDS_ON**: T27
- **IMPLEMENT**: 类似 login.js 的模式,分别处理注册和改密表单
- **关键点**:
  - 注册页用 `listClasses()`(改成调用未鉴权的公开端点或直接硬编码"未知班 id=1 + 额外班级通过 admin 添加")
  - **决策**: 新增一个公开端点 `GET /api/classes`(无需鉴权,仅返回可注册的班级列表) — 加到 auth.py 或单独 public.py
  - 改密页传入 `forced: boolean`,forced 为 true 时隐藏"取消"按钮
- **GOTCHA**: 注册班级下拉必须能看到班级列表,故需要一个无鉴权的 GET 端点
- **VALIDATE**: 注册页下拉有班级选项;强制改密后跳回首页

### 任务 28b: UPDATE backend/app/routers/auth.py 添加公开班级列表端点

- **DEPENDS_ON**: T13
- **IMPLEMENT**: 在 auth.py 追加
  ```python
  @router.get("/public-classes")
  async def public_classes():
      """供注册页显示可选班级列表,无需鉴权"""
      pool = get_pool()
      async with pool.acquire() as conn:
          async with conn.cursor() as cur:
              await cur.execute(
                  "SELECT id, name FROM classes WHERE deleted_at IS NULL ORDER BY id"
              )
              rows = await cur.fetchall()
      return {"items": [{"id": r[0], "name": r[1]} for r in rows]}
  ```
- **VALIDATE**: `curl /api/auth/public-classes` 无需 token 返回 `{items: [{id:1, name:"未知班"}, ...]}`

### 任务 29: CREATE frontend/js/views/me.js

- **DEPENDS_ON**: T25, T26
- **IMPLEMENT**:
  - 三个子视图 tab: "历次练习" / "错题本" / "修改密码"
  - 历次练习: 调 `getMySessions()` → 渲染列表 → 点击某条 → `getMySessionDetail(id)` → 渲染每题详情
  - 错题本: 调 `getWrongQuestions()` → 渲染列表
  - 修改密码: 复用 `change-password.js` 的表单逻辑(forced=false)
- **VALIDATE**: 学生登录 → 个人中心 → 看到已完成的会话;点击展开看题详情

### 任务 30: CREATE frontend/js/views/admin.js

- **DEPENDS_ON**: T25, T26
- **IMPLEMENT**:
  - 班级列表页: `listClasses()` 渲染表格 + "新建"按钮
  - 班级看板页: `listClassStudents(id)` 渲染学生表格 + "导入 CSV"按钮(模态框) + 排序搜索
  - 学生详情页: `getStudentDetail(sno)` + `getStudentSessions(sno)` + 操作按钮(重置密码/停用/移班)
- **关键代码** (模态框 CSV 导入):
  ```js
  async function openCsvImportModal(classId) {
      const fileInput = document.createElement('input');
      fileInput.type = 'file';
      fileInput.accept = '.csv';
      fileInput.onchange = async () => {
          if (!fileInput.files[0]) return;
          try {
              const resp = await importCsv(classId, fileInput.files[0]);
              alert(`导入成功 ${resp.imported} 人,跳过 ${resp.skipped.length} 人`);
              // 刷新看板
              initAdminView();
          } catch (err) {
              alert('导入失败: ' + err.message);
          }
      };
      fileInput.click();
  }
  ```
- **VALIDATE**: 管理员登录 → 点"班级管理" → 建班 → CSV 导入 → 看板展示学生列表 → 点学生 → 详情页显示会话

### 任务 31: CREATE backend/tests/test_auth.py 单元/集成测试

- **DEPENDS_ON**: T13
- **IMPLEMENT**:
  - fixture: `admin_client` / `student_client` / `anonymous_client`
  - 测试点: 注册成功 / 学号重复 / 密码太短 / 登录成功 / 密码错 / token 过期 / 改密成功 / 改密旧密码错
- **VALIDATE**: `uv run python -m pytest tests/test_auth.py -v` 全绿

### 任务 32: CREATE 其他测试文件(test_password/test_csv_import/test_classes/test_me_routes/test_admin_routes/test_practice_tracking)

- **DEPENDS_ON**: T31
- **IMPLEMENT**: 参考 T31 的模式
- **VALIDATE**: `uv run python -m pytest tests/ -v` 全绿,覆盖率 > 70%

### 任务 33: UPDATE CLAUDE.md 更新端点清单与环境变量

- **DEPENDS_ON**: T20
- **IMPLEMENT**: 更新项目 `CLAUDE.md` 的 API 端点表格,加 23 个新端点;配置段加 `ADMIN_USERNAME`/`ADMIN_DEFAULT_PASSWORD`/`JWT_SECRET`
- **VALIDATE**: `grep ADMIN_USERNAME CLAUDE.md` 有输出

### 任务 34: Railway 部署验证

- **DEPENDS_ON**: T32, T33
- **IMPLEMENT**:
  - Railway 项目设置新增 `JWT_SECRET`/`ADMIN_USERNAME`/`ADMIN_DEFAULT_PASSWORD` 环境变量(参考 `memory/project_railway_deploy.md`)
  - 部署后检查 Railway logs:
    - `迁移 002_user_accounts.sql 完成`
    - `管理员账号 admin 已初始化`
  - 公网访问 `https://ssl-aixue.zqxbase.com/api/auth/login` 验证 admin/admin 登录流程
  - 走完 T21 的 10 步 E2E 在生产环境
- **VALIDATE**: 生产环境完整走通 PRD 的 10 个用户故事;匿名流程不写库

---

## 测试策略(引用 T3 产出)

T3 已产出测试策略文档。本计划的测试点与其对齐,关键补充:

### 单元测试

- `test_password.py` — bcrypt 哈希/验证/72 字节边界
- `test_auth.py` — JWT 创建/解码/过期/iat
- `test_csv_import.py` — parse_student_csv 对 UTF-8/UTF-8-BOM/GBK/空列/重复学号/无效学号的处理

### 集成测试(FastAPI TestClient)

- `test_auth.py` — 注册-登录-改密完整链路
- `test_classes.py` — 班级 CRUD + 软删除 + "未知班"保护
- `test_practice_tracking.py` — 匿名 vs 登录态的落库行为对比
- `test_me_routes.py` — 学生权限隔离(学生 A 不能查 B 的会话)
- `test_admin_routes.py` — 班级看板排序/搜索;重置密码触发 token 失效

### 边缘情况

- token 刚过期前一秒的请求(时钟漂移)
- 同一学号并发注册(唯一约束 + 409)
- CSV 极大文件(> 1MB)
- 班级名含中文 + 空格 + 特殊字符
- `must_change_password=true` 的用户访问受保护 API 返回 403
- 停用账号后旧 token 立即失效
- 管理员查看自己的 session 流水(`role=admin` 的 user 理论上不做题,但 API 不应崩溃)

---

## 验证命令

### 级别 1: 语法与样式

```bash
# 语法检查(无 lint 工具,用 Python 内置)
cd backend && uv run python -c "import app.main; import app.routers.auth; import app.routers.me; import app.routers.admin; print('ok')"

# 导入检查(catch 循环导入)
cd backend && uv run python -m compileall app/
```

### 级别 2: 单元测试

```bash
cd backend && uv run python -m pytest tests/test_password.py tests/test_auth.py tests/test_csv_import.py -v
```

### 级别 3: 集成测试

```bash
cd backend && uv run python -m pytest tests/ -v
```

### 级别 4: 手动验证(curl 串通)

```bash
# 启动本地服务器
cd backend && uv run python -m uvicorn app.main:app --reload --port 8004 &

# 1. 管理员登录
curl -X POST http://localhost:8004/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin"}'

# 2. 获取班级列表(未鉴权)
curl http://localhost:8004/api/auth/public-classes

# 3. 注册学生
curl -X POST http://localhost:8004/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"sno":"20260099","sname":"测试","password":"20260099","class_id":1}'

# 4. 学生登录
curl -X POST http://localhost:8004/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"20260099","password":"20260099"}'

# 5. 匿名做题
curl -X POST http://localhost:8004/api/practice/start

# 6. 登录态做题(用学生 token)
STUDENT_TOKEN=<step 4 的 token>
curl -X POST http://localhost:8004/api/practice/start \
  -H "Authorization: Bearer $STUDENT_TOKEN"

# 7. 查询学生会话列表
curl http://localhost:8004/api/me/sessions \
  -H "Authorization: Bearer $STUDENT_TOKEN"
```

### 级别 5: 数据库验证

```bash
# 连接 MySQL 检查数据
mysql -u root -p sql_aixue -e "
SELECT COUNT(*) AS total_users FROM users;
SELECT COUNT(*) AS total_classes FROM classes WHERE deleted_at IS NULL;
SELECT COUNT(*) AS completed_sessions FROM practice_session WHERE status='completed';
SELECT * FROM schema_migrations;
"
```

### 级别 6: 浏览器 UI 验证(Playwright)

```bash
npx @playwright/cli@latest open http://localhost:8004
# 手动或脚本走通 PRD 的 10 个用户故事
```

---

## 验收标准

- [ ] 所有阶段 1-4 的验证通过
- [ ] `pytest tests/ -v` 全绿,覆盖率 ≥ 70%
- [ ] 匿名做题流程 100% 行为不变(现有 49 个 pytest 用例不被破坏)
- [ ] 所有新表通过迁移脚本幂等建立,重复执行无副作用
- [ ] 权限矩阵(PRD 第 9 节)全部生效
- [ ] 重置密码立即失效目标用户的 token
- [ ] 强制改密流程完整闭环(学生 + 管理员)
- [ ] CSV 导入重复学号跳过并返回详细报告
- [ ] Railway 生产环境部署成功,E2E 测试通过
- [ ] `CLAUDE.md` 更新包含新 API 端点与环境变量
- [ ] 所有 API 响应 p95 < 500ms(本地测试)
- [ ] `docs/` 或 `rpiv/reference/` 无需新增(代码注释足以)

---

## 完成检查清单

- [ ] T1-T22(后端)按依赖顺序全部完成,每个任务的 VALIDATE 命令通过
- [ ] T23-T30(前端)完成,UI 手动走通
- [ ] T31-T33(测试 + 文档)完成
- [ ] T34(Railway 部署)通过
- [ ] 现有 `/api/practice/*` 匿名流程无回归(单独运行现有测试验证)
- [ ] 数据库迁移可重复执行(在同一库上运行两次 startup.py 观察)
- [ ] 所有敏感配置(JWT_SECRET)不提交到 git,`.env` 不变,`.env.example` 更新
- [ ] Railway 环境变量已更新

---

## 关键决策记录

### 1. 采用 JWT 而非 server-side session

PRD 初稿提议用 server-side session dict,但 T2 调研指出:
- FastAPI 官方教程推荐 JWT + python-jose
- Railway 单实例不需要 session store
- JWT + `token_invalidate_at` 数据库字段实现"重置密码立即失效"的组合足够简洁

**决策**: 采纳调研方案(JWT + `token_invalidate_at`),PRD 第 6 节的"server-side session"实际上由此方案等价实现。

### 2. bcrypt 直接用,不走 passlib

passlib 1.7.x 对新 bcrypt 版本有兼容警告。项目场景简单(只用 bcrypt 一种算法),直接调 `bcrypt` 包更干净。

### 3. 不引入 SQLAlchemy 或 Alembic

项目现有代码是 asyncmy 原生 API,引入 ORM 是巨大重构。迁移用"版本号表 + 纯 SQL 文件"轻量管理。

### 4. 匿名模式与登录态共存通过 `Depends(get_optional_user)` 实现

现有练习路由不拆分成两套,单路由内部根据 user 是否为 None 分支处理落库。保持 API URL 不变,前端调用代码可继续复用。

### 5. 会话只在 summary 阶段落库

submit 阶段只更新内存 session,summary 时事务批量写入。理由:
- 减少 DB 写入频次
- 事务失败时不留孤儿数据
- 与现有内存 sessions 机制一致

**代价**: 学生中途崩溃的会话不会落库。需求"未完成会话不支持恢复"已明确接受此代价。

### 6. question_attempt 每题只存最后一次作答

减少数据量,且符合需求"错题本按最近一次状态计算"。最大重试 3 次 × 5 题 = 15 行/会话,只保留 5 行。

### 7. 迁移脚本向后兼容通过"检测 student 表"实现

老部署已执行 init_db.sql 但没有 schema_migrations 表。改造后首次启动检测到 student 表存在 → mark 001 已应用 → 只执行 002 → 零停机升级。

### 8. 前端用 hash 路由,单页应用

避免服务器端路由改造,`history.pushState` 需要后端兜底,hash 路由 fully client-side。

---

## 备注

### 风险控制

- **新建管理员账号泄露**: `.env.example` 的默认密码 admin/admin 仅用于本地开发,Railway 生产必须在部署前设置强密码
- **JWT_SECRET 轮换**: 本次不实现 secret 轮换。未来如需轮换,一次性让所有用户重新登录即可
- **误删老 init_db.sql**: 禁止删除或修改 `backend/app/data/init_db.sql`,它是老部署的兼容目标

### 性能预估

- 班级规模: 单班 50 人,单老师 10 班 = 500 人
- 单学期会话: 500 人 × 20 次/人 = 10000 会话
- 单学期题目记录: 10000 × 5 题 = 50000 行
- MySQL 8 + 索引场景下查询 < 50ms,班级看板 < 200ms

### 信心评分: 8/10

一次性实施成功的信心评分为 8/10。扣分点:
- 前端多视图改造涉及较多 DOM 重构,有 bug 风险(-1)
- CSV 导入的 bcrypt 串行哈希在大班场景(> 100 人)可能超时,本次不预优化,留 P1(-1)

### 一次性实施所需额外信息

全部已在本计划中,执行代理不需额外调研或澄清。
