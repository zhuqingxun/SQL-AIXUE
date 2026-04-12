---
description: "技术可行性调研: 用户账号管理与学情追踪 (认证/密码/事务/迁移/CSV/前端会话)"
status: archived
created_at: 2026-04-11T14:15:00
updated_at: 2026-04-12T00:35:00
archived_at: 2026-04-12T00:35:00
---

# 技术可行性调研: 用户账号管理与学情追踪

## 调研目标

基于 `rpiv/brainstorm-summary-user-accounts.md` 的需求,对 7 个核心技术点进行可行性验证。**遵循"框架内置方案优先"硬性要求**,凡是 FastAPI/Starlette/asyncmy/Python 标准库已原生提供的能力,严禁引入第三方替代品。

现有技术栈(已确认版本):

- fastapi==0.135.3 (`backend/.venv/Lib/site-packages/fastapi/security/oauth2.py`)
- asyncmy==0.2.9+ (支持 `Connection.begin/commit/rollback`)
- Python 3.11+ (`backend/pyproject.toml:5`),uv 管理
- 前端: 纯 HTML + 原生 JS (无框架),CodeMirror 6 CDN
- 部署: Railway Dockerfile (`D:\CODE\SQL-AIXUE\Dockerfile`),`startup.py` 执行 MySQL 等待 + 数据初始化

---

## 1. FastAPI 认证方案

### 结论

**推荐: JWT Bearer Token (HS256) + FastAPI 内置 `OAuth2PasswordBearer`**,当日过期(exp 设为次日零点)。
次选: HTTPOnly Cookie,但对纯 HTML/JS 前端增加 CSRF 防护复杂度,不建议。

### 证据

- FastAPI 已内置 OAuth2 相关组件,**无需第三方认证库**:
  - 源码路径: `D:\CODE\SQL-AIXUE\backend\.venv\Lib\site-packages\fastapi\security\oauth2.py`
  - 可用类: `OAuth2PasswordBearer`, `OAuth2PasswordRequestForm`, `SecurityScopes`
  - 官方文档模式: https://fastapi.tiangolo.com/tutorial/security/simple-oauth2/
- FastAPI 无内置 JWT 编解码,业界标准是 `python-jose[cryptography]`(官方文档示例所用),**此项需新增依赖**
  - 验证命令: `uv run --with "python-jose[cryptography]" python -c "from jose import jwt; ..."` 成功
  - 备选: `PyJWT` 也可,但 FastAPI 官方教程统一用 `python-jose`,统一即可
- `cryptography==46.0.6` 已在 pyproject.toml 中(JWT 签名依赖它)

### 实现要点

```python
# backend/app/services/auth.py
from datetime import datetime, time, timedelta, timezone
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import jwt, JWTError
from app.config import settings

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)

SECRET_KEY = settings.JWT_SECRET  # 从 env 读
ALGORITHM = "HS256"

def create_token(user_id: int, role: str) -> str:
    # 当日有效: exp = 次日零点 (北京时间或 UTC, 两端一致即可)
    now = datetime.now(timezone.utc)
    tomorrow_midnight = datetime.combine(
        (now + timedelta(days=1)).date(), time.min, tzinfo=timezone.utc
    )
    payload = {
        "sub": str(user_id),
        "role": role,  # "student" / "admin"
        "exp": int(tomorrow_midnight.timestamp()),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

async def get_current_user(token: str | None = Depends(oauth2_scheme)):
    if not token:
        return None  # 允许匿名模式共存
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return {"user_id": int(payload["sub"]), "role": payload["role"]}
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token 无效或已过期")

async def require_user(user = Depends(get_current_user)):
    if not user:
        raise HTTPException(status_code=401, detail="请登录")
    return user

async def require_admin(user = Depends(require_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="需管理员权限")
    return user
```

前端调用:

```js
// frontend/js/api.js
const token = localStorage.getItem('sql_aixue_token');
fetch('/api/practice/start', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    ...(token ? {'Authorization': `Bearer ${token}`} : {})
  }
});
```

### 风险/注意事项

- **当日过期的 exp 计算要用 UTC 统一**,避免服务端和前端时区漂移造成提前过期
- **`auto_error=False`** 必须设置,否则匿名访问 `/api/practice/start` 会被 401 拒绝(需求要求匿名模式共存)
- **JWT_SECRET 必须写入 Railway env**,不能硬编码,不能提交到 git
- **HS256 对称密钥**对单后端场景已足够;RS256 仅在多服务验签时需要
- 课堂局域网和 Railway 公网都适用同一方案(Bearer Token 不受 same-origin 限制,纯 HTML/JS 不受 CSRF 困扰)
- 不推荐 HTTPOnly cookie 方案: 纯 HTML/JS 前端若用 cookie,后台修改密码/重置密码等状态变更接口需 CSRF token,额外代码量大

---

## 2. 密码哈希

### 结论

**推荐: `bcrypt>=4.2.0`(直接用,不走 passlib)**,默认 12 轮,Python 3.11/3.12/3.13 + Windows/Linux 全平台兼容。

### 证据

- 实测验证命令: `uv run --with "bcrypt>=4.2.0" python -c "import bcrypt; ..."`
  - 输出: `bcrypt version: 5.0.0`, hash 生成和 verify 全部成功
  - 平台: Windows win32 / Python 3.13.11(Railway Linux 同样的 wheel 包)
- **为什么不用 passlib**: passlib 1.7.x 在新版 bcrypt >= 4.1 下有兼容警告(AttributeError 或弃用提示),项目又不需要 passlib 的"多算法抽象",直接调 bcrypt 更简洁
- 官方 bcrypt 包由 OpenSSF 维护,wheel 覆盖 win_amd64 和 manylinux_x86_64,Railway python:3.12-slim 基础镜像自带
- 不选 argon2: 需要额外 C 扩展,Railway slim 镜像编译慢,无明显安全收益(bcrypt 对教学场景已足够)

### 实现要点

```python
# backend/app/services/password.py
import bcrypt

def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")

def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
```

依赖新增到 `backend/pyproject.toml`:

```toml
dependencies = [
    # ... 已有依赖
    "bcrypt>=4.2.0",
    "python-jose[cryptography]>=3.3.0",
]
```

### 风险/注意事项

- **bcrypt 72 字节截断限制**: 输入密码超过 72 字节(bcrypt 内部限制)会被截断。需求最少 6 位、无上限,需在注册/改密处校验 `len(pwd.encode('utf-8')) <= 72`(或用 SHA256 预哈希,但会增加复杂度)
- **rounds=12** 是 2026 合理默认值,单次哈希约 200-300ms。教学场景低并发可接受,不用调低
- **存储字段**: MySQL 用 `VARCHAR(60)`(bcrypt 输出固定 60 字符)或 `VARCHAR(72)` 留冗余
- **初始密码即学号**: 需求说默认密码为学号,注册/导入/重置时都调 `hash_password(sno)`,不要存明文

---

## 3. asyncmy 事务与外键

### 结论

**事务用 `async with pool.acquire() as conn: await conn.begin()/commit()/rollback()`**,现有 `create_pool()` 配置的 `autocommit=True` 在事务中会被 `begin()` 临时关闭,事务结束后自动恢复。
**外键策略: 学生→班级 ON DELETE SET NULL(迁移至"未知班"); 练习会话/题目答案→用户 ON DELETE RESTRICT(保护历史数据,禁止删除有答题记录的用户)。**

### 证据

- 实测验证: `uv run python -c "import asyncmy; print(hasattr(asyncmy.connection.Connection, 'begin'))"`
  - 输出 `has begin: True`, `has commit: True`, `has rollback: True`
- 现有连接池配置: `backend/app/services/database.py:11-21`,`autocommit=True` + `minsize=2, maxsize=10`
- 需求明确: "删除班级: 软删除,保留历史数据",与 CASCADE 的语义冲突,必须用 `SET NULL` 或 `RESTRICT`,不用 CASCADE

### 实现要点

**事务模板**(推荐封装到 `database.py`):

```python
# backend/app/services/database.py 追加
from contextlib import asynccontextmanager

@asynccontextmanager
async def transaction():
    """事务上下文: 自动 commit / 异常 rollback"""
    global pool
    async with pool.acquire() as conn:
        await conn.begin()
        try:
            yield conn
            await conn.commit()
        except Exception:
            await conn.rollback()
            raise
```

**使用**:

```python
async with transaction() as conn:
    async with conn.cursor() as cur:
        await cur.execute("INSERT INTO practice_session (...) VALUES (...)", args)
        session_id = cur.lastrowid
        await cur.executemany(
            "INSERT INTO question_attempt (session_id, ...) VALUES (%s, ...)",
            rows
        )
```

**外键 DDL 示例**:

```sql
CREATE TABLE users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    sno VARCHAR(20) UNIQUE NOT NULL,
    sname VARCHAR(50) NOT NULL,
    password_hash VARCHAR(72) NOT NULL,
    role ENUM('student','admin') NOT NULL DEFAULT 'student',
    class_id INT NULL,
    must_change_pwd TINYINT(1) NOT NULL DEFAULT 1,
    disabled TINYINT(1) NOT NULL DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (class_id) REFERENCES classes(id) ON DELETE SET NULL
);

CREATE TABLE practice_session (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_uuid VARCHAR(36) UNIQUE NOT NULL,
    user_id INT NULL,  -- 匿名模式 NULL
    started_at DATETIME NOT NULL,
    ended_at DATETIME NULL,
    score INT DEFAULT 0,
    total INT DEFAULT 5,
    status ENUM('in_progress','completed','abandoned') DEFAULT 'in_progress',
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT
);
```

### 风险/注意事项

- **autocommit=True 连接池与事务**: begin() 会把该连接的 autocommit 置 false,commit/rollback 后 asyncmy 会恢复。**连接释放回池前必须完成 commit/rollback**,否则后续取到该连接的请求会带着脏事务
- **事务隔离级别**: 默认 REPEATABLE READ 已满足需求,不用改
- **单次练习写入多行数据**(1 次 session + 5 次 attempt),必须在事务中,否则中途失败留下孤儿数据
- **匿名模式 user_id = NULL**: 需求 "匿名模式完全不写数据库",意味着 user_id 为空的 session 根本不应该进库——**不写,而不是写 NULL**。NULL 只是 DDL 允许,运行时逻辑直接 early return 不落库
- **删除用户场景**: 需求说"停用/启用账号"(软删),不做硬删,外键策略用 RESTRICT 对齐软删语义

---

## 4. 现有 practice 流程接入 user_id

### 结论

**最小改动方案: 新增"会话开始时查 JWT 是否有效,保存 user_id 到内存 session dict,summary 阶段事务落库"**。现有内存 session 机制沿用,只在创建和汇总两端增加可选 user_id 字段 + DB 写入路径。

### 证据

- 现有练习流程状态:
  - `backend/app/routers/practice.py:22` `sessions: dict[str, dict] = {}` 是进程内内存存储
  - `sessions[session_id]` 当前字段: `session_id`, `questions`, `results`, `created_at`
  - `session_id` 是 UUID4 字符串(`practice.py:31`),**不是 DB 主键**
  - `submit` 接口只更新 `session["results"][question_id]`(正确状态 + 尝试次数),不存 SQL 原文
  - `summary` 接口统计并返回,不落库
- 现有 `results` 字段粒度**不够**需求要求的"SQL 原文 + AI 解析 + 时长":
  - `results[qid] = {"correct": False, "attempts": 0}` ——缺 sql_text, ai_analysis, started_at, submitted_at
- 数据库表需新增: `practice_session`(会话级) + `question_attempt`(每次提交/跳过)

### 实现要点

**A) 扩展内存 session 结构**(补字段,不改结构语义):

```python
# start 阶段新增
session = {
    "session_id": uuid,
    "user_id": current_user["user_id"] if current_user else None,  # 新增
    "questions": [...],
    "results": {},  # 原字段保留
    "attempts": [],  # 新增: 每次 submit/skip 的完整流水
    "question_enter_time": {},  # 新增: 进入每题的时间,计算每题时长
    "created_at": datetime.now(),
}
```

**B) submit 阶段追加流水记录**(内存,不立刻落库):

```python
session["attempts"].append({
    "question_id": req.question_id,
    "student_sql": req.student_sql,  # 原文
    "correct": comparison["match"],
    "error_type": None or "syntax_error" or "forbidden",
    "ai_analysis": ai_analysis,  # 原文
    "submitted_at": datetime.now(),
    "duration_sec": (datetime.now() - session["question_enter_time"][req.question_id]).total_seconds(),
})
```

**C) summary 阶段事务落库**(关键改动):

```python
@router.post("/practice/summary")
async def get_summary(req: SummaryRequest, current_user = Depends(get_current_user)):
    session = sessions.get(req.session_id)
    # ... 计算 score 和 ai_suggestion 逻辑不变

    # 新增: 若登录态,写库
    if session["user_id"] is not None:
        async with transaction() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "INSERT INTO practice_session (session_uuid, user_id, started_at, ended_at, score, total, status) "
                    "VALUES (%s, %s, %s, %s, %s, %s, 'completed')",
                    (session["session_id"], session["user_id"], session["created_at"], datetime.now(),
                     score, len(details))
                )
                ps_id = cur.lastrowid
                for att in session["attempts"]:
                    await cur.execute(
                        "INSERT INTO question_attempt (session_id, question_id, student_sql, correct, "
                        "error_type, ai_analysis, submitted_at, duration_sec) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                        (ps_id, att["question_id"], att["student_sql"], att["correct"],
                         att["error_type"], att["ai_analysis"], att["submitted_at"], att["duration_sec"])
                    )

    del sessions[req.session_id]  # 释放内存
    return SummaryResponse(...)
```

**D) 匿名共存**: `Depends(get_current_user)` 返回 None 时 `user_id = None`,summary 跳过 DB 写入分支。已做题照常显示,只是不落库。

### 风险/注意事项

- **进程重启丢失未完成 session**: 内存 sessions 在 uvicorn 重启后丢失,这是**现有已有的问题**,需求也明确"未完成会话不支持恢复",无需额外处理
- **sessions 字典无 GC**: 现有实现未清理过期 session,需求扩大后登录会话也会占内存。**建议在 summary 中主动 del**(上面代码已加),但用户中途关浏览器的会话无法清理——**后续改进点**,当前 MVP 接受内存泄漏(单老师多班规模小)
- **question_enter_time 字段**: 前端需要在进入每题时调用一个 "mark_enter" 接口?或者在 start 时一次性记 5 题同一起点——需求"进入时间/提交时间"要求前端告知,**建议前端传 started_at 字段**到 submit 请求,或 start 返回固定起点(每题相同)作为近似
- **submit 接口未写原文**: 当前代码 submit 只判对错,不存 SQL。改动时要注意保留现有测试用例兼容(49 个 pytest 用例见 CLAUDE.md)
- **questions.json 题目 ID 字符串型**: `question_attempt.question_id` 用 VARCHAR 而非 INT 外键(题库不在 DB 里),不建外键约束

---

## 5. 前端登录状态管理

### 结论

**推荐: `localStorage` 存 JWT + 每次请求 `Authorization: Bearer` 头**。不推荐 HTTPOnly cookie(纯 HTML/JS 配 cookie 需 CSRF token,复杂度不值得)。

### 证据

- 项目前端技术栈: 纯 HTML + 原生 JS(无 React/Vue),`frontend/js/api.js` 是 fetch 封装
- 课堂局域网 + Railway 公网两种部署,localStorage 在两种场景都能直接使用
- 需求: "会话时长当日有效,次日过期" — 客户端 localStorage 不会自动过期,需在读取时校验 JWT 的 exp 字段(或服务端 401 后删 token)

### 风险评估对比

| 方案 | XSS 风险 | CSRF 风险 | 实现复杂度 | 推荐度 |
|------|---------|-----------|-----------|--------|
| localStorage + Bearer | 存在(XSS 可偷 token) | 无 | 低 | 推荐 |
| HTTPOnly cookie | 低(JS 读不到) | 高,必须加 CSRF token | 中 | 不推荐 |
| sessionStorage | 同 localStorage,但关 tab 即失效 | 无 | 低 | 不如 localStorage |

项目场景分析:

- **XSS 风险**: 教学练习平台,学生输入 SQL 会回显到 AI 解析结果中。已用 Pydantic 返回模型,无 `innerHTML` 直接拼接用户输入(需在实施时检查 `app.js` 的渲染逻辑)。AI 返回文本也需 `textContent` 渲染而非 `innerHTML`
- **CSRF 风险**: Bearer token 天然免疫 CSRF(浏览器不会自动附加 Authorization 头)
- **结论**: localStorage 风险可控,优先级是"实现简单 + 纯 HTML/JS 无 CSRF 框架"

### 实现要点

```js
// frontend/js/auth.js (新建)
const TOKEN_KEY = 'sql_aixue_token';
const USER_KEY = 'sql_aixue_user';

export function saveAuth(token, user) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function getToken() {
  const token = localStorage.getItem(TOKEN_KEY);
  if (!token) return null;
  // 简单的 exp 检查 (客户端 base64 解析 payload)
  try {
    const payload = JSON.parse(atob(token.split('.')[1]));
    if (payload.exp * 1000 < Date.now()) {
      clearAuth();
      return null;
    }
    return token;
  } catch { return null; }
}

export function getUser() {
  const raw = localStorage.getItem(USER_KEY);
  return raw ? JSON.parse(raw) : null;
}

export function clearAuth() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

// api.js 统一封装
async function apiCall(path, options = {}) {
  const token = getToken();
  const headers = { 'Content-Type': 'application/json', ...options.headers };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  const resp = await fetch(path, { ...options, headers });
  if (resp.status === 401) {
    clearAuth();
    location.href = '/login.html';
    return;
  }
  return resp.json();
}
```

### 风险/注意事项

- **每次练习后 token 保持**: 需求 "当日过期",服务端 exp = 次日零点,客户端读 token 不过期就复用。无需刷新 token(避免复杂度)
- **首次强制改密**: 登录响应里带 `must_change_pwd: true`,前端直接跳改密页,成功后才能进主流程
- **AI 解析文本渲染要 `textContent` 或严格 markdown 渲染**(非 `innerHTML`),防 XSS 偷 token
- **匿名模式**: 游客路径不查 localStorage,直接调 `/api/practice/start` 不带 Authorization 头
- **多 tab 共享**: localStorage 跨 tab,学生同时开多个 tab 做题互不影响(都带同一 token)

---

## 6. Railway + MySQL 迁移

### 结论

**推荐: 纯 SQL 文件 + Python 版本号驱动的轻量迁移管理器,`backend/startup.py` 启动时扫描 `migrations/` 目录按序执行**。**不引入 Alembic**(FastAPI 非 SQLAlchemy,Alembic 无法自动生成,纯手工写 SQL 反而清爽)。

### 证据

- 现有 `backend/startup.py:27-61` 已有"检测 student 表存在则跳过初始化"的简单逻辑,**可扩展为版本号迁移管理器**
- Railway 部署流程: `Dockerfile:25` `CMD cd /app/backend && uv run python startup.py && uv run uvicorn ...`,启动脚本已是迁移入口
- MySQL **不支持** `ALTER TABLE IF NOT EXISTS`(MySQL 8.0.29 才加了 `ADD COLUMN IF NOT EXISTS`,但不是所有版本都行),**必须靠版本号表记录已执行迁移**
- MySQL **支持** `CREATE TABLE IF NOT EXISTS` 和 `CREATE INDEX IF NOT EXISTS`(8.0.1+)

### 实现要点

**A) 迁移目录结构**:

```
backend/app/data/migrations/
├── 001_initial.sql        # = 现有 init_db.sql(重命名,保留内容)
├── 002_user_accounts.sql  # 新增 users, classes, practice_session, question_attempt
```

**B) schema_migrations 元表**(首次启动自动建):

```sql
CREATE TABLE IF NOT EXISTS schema_migrations (
    version VARCHAR(20) PRIMARY KEY,
    applied_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

**C) `startup.py` 改造**(保持向后兼容):

```python
async def run_migrations(conn) -> None:
    # 确保元表存在
    async with conn.cursor() as cur:
        await cur.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            "version VARCHAR(20) PRIMARY KEY, applied_at DATETIME DEFAULT CURRENT_TIMESTAMP)"
        )
        await conn.commit()

    # 已应用的版本
    async with conn.cursor() as cur:
        await cur.execute("SELECT version FROM schema_migrations")
        applied = {row[0] for row in await cur.fetchall()}

    # 扫描迁移文件
    migrations_dir = Path(__file__).parent / "app" / "data" / "migrations"
    files = sorted(migrations_dir.glob("*.sql"))

    for f in files:
        version = f.stem.split("_")[0]  # "001", "002"
        if version in applied:
            log.info(f"迁移 {f.name} 已应用,跳过")
            continue

        log.info(f"应用迁移 {f.name}...")
        raw = f.read_text(encoding="utf-8")
        # 过滤 CREATE DATABASE / USE / 注释
        lines = [l for l in raw.splitlines()
                 if l.strip() and not l.strip().startswith("--")
                 and not l.strip().upper().startswith("CREATE DATABASE")
                 and not l.strip().upper().startswith("USE ")]
        statements = [s.strip() for s in " ".join(lines).split(";") if s.strip()]

        async with conn.cursor() as cur:
            for stmt in statements:
                await cur.execute(stmt)
            await cur.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (version,))
        await conn.commit()
        log.info(f"迁移 {f.name} 完成")
```

**D) 向后兼容策略**:

- 现有部署已有 `student/course/sc` 表但**没有** `schema_migrations` 表
- 改造后首次启动: 建元表 → 尝试应用 001_initial.sql → CREATE TABLE IF NOT EXISTS 对已存在表无操作 → INSERT 会失败(主键冲突)
- **方案**: 001_initial.sql 保留 `CREATE TABLE IF NOT EXISTS`,但 `INSERT` 用 `INSERT IGNORE`;或者检测到 student 表已存在就直接 mark 001 已应用(跳过执行)

```python
# 向后兼容: 已有 student 表则 mark 001 已应用
async with conn.cursor() as cur:
    await cur.execute("SHOW TABLES LIKE 'student'")
    if await cur.fetchone() and "001" not in applied:
        await cur.execute("INSERT IGNORE INTO schema_migrations (version) VALUES ('001')")
        await conn.commit()
        applied.add("001")
```

### 风险/注意事项

- **Railway 部署回滚**: 迁移是单向的(MVP 不支持 down 脚本)。数据库 schema 升级后若代码回滚,新表不影响旧代码(只要旧代码不 SELECT 新表)。**新增表 OK,修改旧表字段要小心**
- **Railway MySQL 版本**: 目前文档未明确,实施前需在 Railway 控制台确认,建议 8.0+(支持 CTE 和大多数语法)
- **迁移执行失败 = 启动失败**: startup.py 异常则 uvicorn 不启动,Railway 会显示健康检查失败。**这是期望行为**,迫使运维处理
- **不要在迁移中 INSERT 运行时数据**,只做 DDL。测试数据用单独的 seed 脚本
- **事务 + DDL 问题**: MySQL DDL 会隐式 commit,所以不要把多个 CREATE TABLE 包在一个事务里(实际上会被拆开)。每条 DDL 后单独 commit 即可,元表写入用单独事务
- **多实例竞争**: Railway 单实例部署不存在,若未来扩多实例需加锁(`GET_LOCK('migration_lock', 10)`),当前不做

---

## 7. CSV 上传处理

### 结论

**推荐: FastAPI 内置 `UploadFile` + Python 标准库 `csv` 模块**,不引入 pandas。编码统一 UTF-8 with BOM(前端教师常用 Excel 导出默认格式),代码里用 `utf-8-sig` 解码自动处理 BOM。

### 证据

- 实测: `uv run python -c "from fastapi import UploadFile; import csv; ..."` 成功
  - `UploadFile` 在 `fastapi` 顶级命名空间,无需额外依赖
- Python 标准库 `csv.DictReader` 处理两列 CSV 是一行代码
- `utf-8-sig` 编码(PEP 273)自动剥离 BOM,兼容"UTF-8 without BOM"
- 教学场景学生数量通常 < 200 人/班 / < 2000 人总量,**无需流式处理**,一次性读入内存即可

### 实现要点

```python
# backend/app/routers/admin.py
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException
import csv
import io
from app.services.auth import require_admin
from app.services.database import transaction
from app.services.password import hash_password

router = APIRouter(prefix="/api/admin", dependencies=[Depends(require_admin)])

@router.post("/classes/{class_id}/import-csv")
async def import_students_csv(class_id: int, file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(400, "请上传 .csv 文件")

    content = await file.read()
    # 尝试多种编码
    for encoding in ("utf-8-sig", "utf-8", "gbk"):
        try:
            text = content.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise HTTPException(400, "CSV 编码无法识别,请用 UTF-8 保存")

    reader = csv.reader(io.StringIO(text))
    rows = list(reader)

    # 可选: 跳过表头
    if rows and rows[0][0] in ("学号", "sno", "Sno", "SNO"):
        rows = rows[1:]

    results = {"success": [], "duplicated": [], "errors": []}
    async with transaction() as conn:
        async with conn.cursor() as cur:
            # 查已存在学号
            await cur.execute("SELECT sno FROM users WHERE role='student'")
            existing = {r[0] for r in await cur.fetchall()}

            for line_no, row in enumerate(rows, start=2):
                if len(row) < 2:
                    results["errors"].append({"line": line_no, "reason": "列数不足"})
                    continue
                sno, sname = row[0].strip(), row[1].strip()
                if not sno or not sname:
                    results["errors"].append({"line": line_no, "reason": "学号或姓名为空"})
                    continue
                if sno in existing:
                    results["duplicated"].append(sno)
                    continue
                try:
                    await cur.execute(
                        "INSERT INTO users (sno, sname, password_hash, role, class_id, must_change_pwd) "
                        "VALUES (%s, %s, %s, 'student', %s, 1)",
                        (sno, sname, hash_password(sno), class_id)
                    )
                    results["success"].append(sno)
                    existing.add(sno)
                except Exception as e:
                    results["errors"].append({"line": line_no, "reason": str(e)})

    return results
```

**前端调用**(FormData):

```js
const formData = new FormData();
formData.append('file', fileInput.files[0]);
fetch(`/api/admin/classes/${classId}/import-csv`, {
  method: 'POST',
  headers: { 'Authorization': `Bearer ${getToken()}` },
  body: formData
});
```

### 风险/注意事项

- **大文件限制**: 默认 `UploadFile` 在 Starlette 里超过 1MB 会 spool 到临时文件,2000 行 CSV 约 50KB,无问题。无需设 max_file_size
- **编码探测顺序很重要**: `utf-8-sig` 必须在前,否则带 BOM 的 UTF-8 文件用 `utf-8` 解码会保留 `\ufeff` 前缀污染第一行第一列
- **事务里做哈希**: bcrypt hash 200-300ms/条,100 条学生就要 30 秒,**事务会持有 DB 连接**。**优化**: 先批量 hash 所有密码(并行 CPU),再单次事务插入
- **GBK 备选**: 国内 Excel 另存 CSV 默认 GBK(老版本),加入兜底,但不推荐教师用这种
- **CSV 注入风险**: 如果后续要把学生姓名导出成 CSV,需在以 `= + - @` 开头的单元格前加单引号(Excel 公式注入防护)。本次只是导入,不涉及
- **重复学号处理**: 需求说"跳过并在导入结果中提示",不是报错。上面实现已满足
- **表头识别**: 教师可能带表头也可能不带,上面代码做简单启发式检测,不完美,可让前端明确提示"是否包含表头"

---

## 总结: 框架内置能力清单

| 能力 | FastAPI 内置 | 需新增依赖 | 证据路径 |
|------|-------------|-----------|---------|
| OAuth2 Bearer 认证 | 是 | 否 | `fastapi/security/oauth2.py` |
| 依赖注入权限控制 | 是(Depends/Security) | 否 | `fastapi/dependencies/*` |
| 文件上传 (UploadFile) | 是 | 否 | `fastapi.UploadFile` |
| 表单字段 (Form) | 是 | 否 | `fastapi.Form` |
| JWT 编解码 | 否 | `python-jose[cryptography]` | FastAPI 官方教程推荐 |
| 密码哈希 | 否 | `bcrypt>=4.2.0` | 2026 年业界标准 |
| CSV 解析 | 否(用标准库) | 无 | `csv` 标准库 |
| 数据库事务 | 否(asyncmy 原生) | 无 | `asyncmy.Connection.begin/commit/rollback` |
| 连接池 | 否(asyncmy 原生) | 无 | 现有 `database.py` 已用 |
| 迁移管理 | 否 | 无 | 自写 startup.py 扩展,纯 SQL 文件 |

**本次新增依赖总计 2 个**: `python-jose[cryptography]`, `bcrypt>=4.2.0`。无需引入 Alembic / passlib / pandas / SQLAlchemy / itsdangerous 等常见组合。

---

## 关键决策速查

1. **JWT 不用 HTTPOnly cookie** — 纯 HTML/JS 前端配 cookie 需要额外写 CSRF 防护,不值得
2. **bcrypt 不走 passlib** — passlib 对新 bcrypt 有兼容警告,直接用 bcrypt 5.0 更干净
3. **不用 SQLAlchemy / Alembic** — 项目已深度用 asyncmy 原生 API,引入 ORM 是巨大重构
4. **匿名模式走 `user_id = None` 的 Depends 分支,不落库**
5. **迁移用版本号表 + 纯 SQL 文件**,MySQL 不支持 `ALTER TABLE IF NOT EXISTS`
6. **外键 ON DELETE SET NULL (班级) / RESTRICT (会话)**,对齐软删需求
7. **CSV 用 `utf-8-sig` 优先解码**,自动处理 Excel BOM
8. **Summary 阶段统一事务落库**,submit 不立刻写 DB,减少 DB 压力 + 中途异常零脏数据

## 后续阶段输入

此调研可直接作为 T4 实施计划的技术基础。架构师可关注:

- 新表设计是否需要复合索引(最频繁查询: 按 class_id 查学生列表,按 user_id 查历次会话)
- 管理员账号初始化时机(startup.py 里?还是独立 seed?)
- questions.json 题目 ID 与 question_attempt.question_id 的类型一致性
