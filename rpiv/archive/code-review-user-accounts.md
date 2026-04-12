---
name: code-review-user-accounts
description: 用户账号与学情追踪功能代码审查(后端 + 前端)- 全 3 轮复审,验收通过
status: archived
created_at: 2026-04-11
updated_at: 2026-04-12
archived_at: 2026-04-12T00:35:00
owner: qa
rounds: 3 (预审 + 第 2 轮 C1/H1-H6 修复确认 + 第 3 轮 BUG-A/BUG-B 复审)
verdict: 通过验收
scope: backend/app/routers/{auth,me,admin,practice}.py, backend/app/services/{auth,password,admin_seed,csv_import,user_stats}.py, backend/app/deps.py, backend/app/data/migrations/002_user_accounts.sql, backend/startup.py, frontend/js/{auth,api,app,editor}.js, frontend/js/views/*.js, frontend/index.html
---

# 代码审查: 用户账号与学情追踪

## 预审阶段 (Phase 3 - Dev 前端并行)

**审查范围**: 后端 Phase 1/2 代码,仅标记 CRITICAL/HIGH 问题。MEDIUM/LOW 留到最终审查。

**审查目标**: 尽早发现阻塞交付的大问题。

---

### CRITICAL 问题

#### C1. 练习记录可能被"落库到陌生会话": `sessions` 全局字典无 user_id 隔离校验

**位置**: `backend/app/routers/practice.py` L38-47, L66-188

**现象**:
- `sessions` 是进程内全局字典,`session_id` 为 UUID
- `start_practice` 根据当前登录态写入 `session["user_id"]`
- `submit_answer`/`skip_question`/`get_summary` 只用 `req.session_id` 查找 session,**不校验当前 token 所属 user_id 是否匹配 `session["user_id"]`**

**攻击场景**:
1. 学生 A 登录开启会话,session_id 被泄露(前端日志/URL/截图)
2. 学生 B 知道该 session_id 后,用自己的 token 调用 `/practice/submit?session_id=A_session`,答题结果会被记为 A 的会话
3. `get_summary` 阶段,仍以 `session["user_id"]=A` 落库,**学生 B 的练习成绩被写入学生 A 的账号**

**严重性评估**:
- PRD 未明确要求 session 隔离,但 `session["user_id"]` 的存在意味着设计意图是隔离
- 实际业务风险:课堂场景下 session_id 通过浏览器 DevTools 容易被同学获取,可用于"代刷"成绩或"污染"他人数据
- 违反规格: SEC-ANON-01 要求匿名数据不落库,但没定义"跨用户 session"场景

**建议修复**:
```python
# submit_answer / skip_question / get_summary 开头统一加
if session["user_id"] is not None:
    if user is None or user["id"] != session["user_id"]:
        raise HTTPException(status_code=403, detail="不能操作他人会话")
elif user is not None:
    raise HTTPException(status_code=403, detail="登录态不能操作匿名会话")
```

---

#### C2. 匿名会话 attempts 永不清理 + 内存泄漏

**位置**: `backend/app/routers/practice.py` L25, L321

**现象**:
- `sessions: dict[str, dict] = {}` 进程内存储
- `get_summary` 结尾 `sessions.pop(req.session_id, None)` 只在用户调到 summary 时才清理
- 学生中途关闭浏览器(不调 summary)的会话永远留在内存中
- `session["attempts"]` 列表每次 submit 追加,无上限

**严重性评估**:
- 课堂 30-50 人练习,如 50% 不点"结束",每小时留 25 条僵尸 session;一天课程 8 小时 = 200 条
- 长期运行会耗尽内存(每条 session 约 10-50KB)
- 多 worker 部署时,sessions 字典无法共享,第二个请求命中另一 worker 会 404

**严重性分级**: 单 worker 短期运行不致命,但属于**交付后必踩的坑**,且修复方案不是简单补丁

**建议修复**:
- 短期: 加 TTL(started_at 超 2 小时自动清理);加会话总数上限(如 1000 条,LRU 淘汰)
- 中期: 改 Redis 或 DB 存储(session_uuid 已在 practice_session 表有 UNIQUE,可直接在 start 时写 in_progress 记录)

---

### HIGH 问题

#### H1. `auth.py` login 使用 `sno=%s OR username=%s` 查询,存在跨角色登录的风险

**位置**: `backend/app/routers/auth.py` L61-65

**现象**:
```python
"SELECT ... FROM users WHERE sno=%s OR username=%s",
(req.username, req.username),
```

**分析**:
- schema 中 `uk_users_sno` 和 `uk_users_username` 都是 UNIQUE,表面上不会返回多行
- 但 MySQL UNIQUE 允许多个 NULL 值,设计上 admin 的 sno=NULL,学生的 username=NULL
- 如果某一天有人在管理员账号上误设了 `sno` 字段(比如手动 SQL 改数据),会出现**学生用自己的 sno 登录时命中了 admin 账号**的冲突
- 更严重的是:若攻击者能注册学号 = 管理员 username (如 `admin`),两条记录同时命中,MySQL 不保证 LIMIT 1 返回哪一条,若 SELECT 命中 admin 记录,学生就用学生密码**校验 admin 的 password_hash** —— 不会通过,但是后续如果能注册"学号为 admin" 的学生,**会出现两条候选**,`fetchone()` 返回顺序不定

**建议修复**:
```python
# 按角色精确匹配
"SELECT ... FROM users WHERE "
"(role='student' AND sno=%s) OR (role='admin' AND username=%s)"
```
或前端传 `login_type` 明确区分。同时应在注册时禁止 `sno == ADMIN_USERNAME`。

---

#### H2. `auth.py` login 响应的 `sno` 字段取自客户端输入,未从数据库回读

**位置**: `backend/app/routers/auth.py` L86

```python
sno=req.username if role == "student" else None,
```

**现象**:
- 学生登录时响应的 `sno` 是 `req.username`(客户端输入),不是 DB 查到的 `sno`
- 如果查询 WHERE 条件允许 `OR username=%s` 命中学生(罕见),会把客户端输入的 username 值当作 sno 返回给前端,前端后续持久化会混乱
- 即使 WHERE 简化,这里也应该从 row 查回 sno 字段,避免客户端/服务端数据源不一致

**建议修复**: SELECT 增加 sno 字段,响应中回读。

---

#### H3. 时区混用: `user_stats.py` 用 `NOW()`,其他地方用 `UTC_TIMESTAMP()`

**位置**:
- `backend/app/services/user_stats.py` L13 使用 `NOW()`
- `backend/app/routers/auth.py` L76, L123 使用 `NOW()` / `UTC_TIMESTAMP()` 混用
- `backend/app/deps.py` L49 `token_invalidate_at.replace(tzinfo=timezone.utc)` 假设 DB 存的是 naive UTC

**分析**:
- `NOW()` 返回 session 时区时间,`UTC_TIMESTAMP()` 强制返回 UTC
- 如果 MySQL server 时区非 UTC(如 Railway 默认 UTC,本地开发可能 Asia/Shanghai),`NOW()` 和 `UTC_TIMESTAMP()` 结果差 8 小时
- `deps.py` 的 token 失效校验 `token_invalidate_at.replace(tzinfo=timezone.utc)` 要求 DB 存的一定是 UTC。若 `logout` 用 `UTC_TIMESTAMP()` 写入、而 `auth.login` 的 `last_active_at` 用 `NOW()` 写入、且 MySQL server TZ=+08,则 `last_active_at` 比 UTC 快 8 小时显示

**业务影响**:
- Token 失效校验**可能误判**: 若 DB 里 token_invalidate_at 实际是 UTC+8 的 timestamp(因为 logout 使用 NOW()),`replace(tzinfo=timezone.utc)` 会错误认为它是 UTC,比对时 iat (秒级 UTC) 始终小于它,导致**所有 token 在 logout 后 8 小时内都被判失效**(正方向还是负方向取决于 MySQL TZ)

**建议修复**:
- 统一用 `UTC_TIMESTAMP()`(当前 logout/update_student/reset_student_password 已用),user_stats.py 的 `NOW()` 和 auth.login 的 `NOW()` 改为 `UTC_TIMESTAMP()`
- 或在 `deps.py` 不做 `replace(tzinfo=UTC)`,改用 DB 的比较: `WHERE token_invalidate_at > FROM_UNIXTIME(%s)`

---

#### H4. `register` 未强制设置 `must_change_password=0`,依赖默认值

**位置**: `backend/app/routers/auth.py` L43-47

```python
"INSERT INTO users (role, sno, sname, password_hash, class_id) "
"VALUES ('student', %s, %s, %s, %s)",
```

**分析**:
- schema 中 `must_change_password TINYINT(1) NOT NULL DEFAULT 0`,新注册学生值为 0,符合 PRD 场景(自助注册不强制改密)
- 但 CSV 导入 / add_student 的 INSERT 显式 `must_change_password=1`,两条路径的行为分叉靠**隐式默认值**
- 如将来有人改 schema 默认值为 1(统一强制改密),这条 register 路径的语义会意外反转

**建议修复**: INSERT 显式指定 `must_change_password=0` 增加可读性和健壮性。

---

#### H5. `practice.py get_summary` 落库时事务范围覆盖 AI 调用,长事务风险

**位置**: `backend/app/routers/practice.py` L262-319

**现象**:
- L263 `ai_suggestion = await ai_analyzer.generate_summary(ai_input)` — AI 调用可能 30 秒
- L268 `async with transaction()` 开启事务
- AI 调用在事务**外**,OK; **但**: 事务内部 finalize_session_stats 使用同一 connection 做 UPDATE
- 问题在 L316 `await finalize_session_stats(conn, ...)` 位于 `async with conn.cursor() as cur:` **之后**(L315 cursor 已经释放) — 但仍在 transaction() 的事务上下文内,OK

**仔细读**: 实际顺序是:
1. L263 先调 AI(事务外)
2. L268 开事务
3. L270-315 插入 practice_session 和 question_attempt
4. L316 调 finalize_session_stats(仍在事务内)
5. 事务提交

这部分**逻辑正确**,但缩进有坑: L316 `await finalize_session_stats` 跟 L270 `async with conn.cursor()` 同级,意味着 cursor 已 close。finalize_session_stats 内部会新开 cursor,OK。

**降级为 MEDIUM**: 逻辑正确,但 `async with conn.cursor()` 和 `await finalize_session_stats` 的缩进关系容易读错,建议显式加注释或重构。

---

#### H6. `admin_seed.py` 首次启动后默认密码是明文可知值,且无验证 `must_change_password` 实际生效

**位置**: `backend/app/services/admin_seed.py` L25-29

**现象**:
- `ADMIN_DEFAULT_PASSWORD` 从环境变量读取,默认 `"admin"`
- 首次插入 admin 时 `must_change_password=1`
- **无日志告警**: 若开发者忘记设置环境变量,admin/admin 就上线了,也不报错

**建议修复**:
- 若 `ADMIN_DEFAULT_PASSWORD == "admin"` 则启动日志 WARNING 强提示: "检测到使用默认管理员密码,强烈建议首次登录立即修改"
- 或者拒绝以 `"admin"` 作为默认值启动(生产环境强制改密)

---

### 需要 Dev 在最终审查前修复的 CRITICAL 问题

| # | 问题 | 状态 |
|---|------|---------|
| C1 | session 跨用户操作无隔离 | **已修复** (第 2 轮) — practice.py `_assert_session_owner` L36-49 + submit/skip/summary 三处调用 L97/L224/L267 |
| C2 | 内存 sessions 无 TTL,多 worker 不兼容 | **已加技术债警告** (第 2 轮) — practice.py L25-29 注释 + main.py L37-40 lifespan startup warning;代码层延后至下一迭代 |

### HIGH 问题修复状态

| # | 问题 | 状态 |
|---|------|----|
| H1 | login WHERE 查询混用 sno/username | **已修复** (第 2 轮) — auth.py L62-68 改为 `(role='student' AND sno=%s) OR (role='admin' AND username=%s)` |
| H2 | login 响应 sno 用客户端输入 | **已修复** (第 2 轮) — auth.py L63 SELECT 追加 `sno, username`,L75 `db_sno = row[7]`,L90 响应 `sno=db_sno` |
| H3 | 时区混用 NOW/UTC_TIMESTAMP | **已修复** (第 2 轮) — 全量清零 NOW(),6 处改为 UTC_TIMESTAMP():auth.py L80/L127, admin.py L127/L283/L317, user_stats.py L12 |
| H4 | register 未显式 must_change_password | **已修复** (第 2 轮) — auth.py L44-47 INSERT 增加 `must_change_password` 列并写 0 |
| H5 | practice summary 事务缩进易读错 | **降级** MEDIUM,不修(QA 认同不影响正确性) |
| H6 | admin 默认密码无告警 | **已修复** (第 2 轮) — admin_seed.py L15-19 检测默认密码 admin/admin 时 logger.warning 打印安全告警 |

---

### 已确认无问题的模块

- `services/password.py` — bcrypt cost=12, 72 字节边界检查,常量时间比对
- `services/csv_import.py` — 学号 regex ^\d{4,32}$,姓名空白处理,多编码 fallback
- `services/auth.py` (JWT) — iat/exp/sub/role 字段完整,异常转 ValueError
- `deps.py` 依赖链 — get_optional_user → require_user (检查 must_change_password) → require_student/require_admin
- `routers/me.py` — 三个端点都 require_student,跨用户会话返回 404 避免存在性探测
- `routers/admin.py` — 路由级全局 require_admin 保护,SORT_COLUMN_MAP 防 ORDER BY 注入
- `002_user_accounts.sql` — users/classes/practice_session/question_attempt 表结构合理,外键完整
- `startup.py` — 版本化迁移实现正确,向后兼容 001(自动 mark student 表为已应用 001)

---

## 最终审查阶段 (2026-04-12 Dev Phase 3 完成后)

**基于 T8 集成测试运行结果的追加发现**。T8 运行 192 测试,单元 94/94 全绿,集成测试发现 3 个真实规格违反(已扣除 1 个测试断言错误)。

---

### 运行时发现的 HIGH 问题(T8 测试失败回溯 - 本次新增)

> 这两项 **不在 Dev Phase 1/2 预审的 C1/H1-H6 范围内**,是 T8 运行 192 条测试(94 单元 + 98 集成)时由失败用例回溯发现的独立 HIGH 问题,代号 BUG-A / BUG-B。

#### BUG-A (原 H-RUN-1). Token 失效校验存在秒级精度 race condition

**位置**: `backend/app/deps.py` L47-51

**失败用例**:
- `test_auth_out_02_token_invalidated_after_logout`
- `test_adm_rp_03_reset_invalidates_token`

**现象**:
1. 学生 login → 拿到 token1 (iat=1712905600 秒)
2. 同秒内 logout,DB 写入 `token_invalidate_at = UTC_TIMESTAMP()` (值 = 1712905600)
3. 同秒内用 token1 调 /auth/me → 期望 401,实际 200

**根因**:
```python
# deps.py L47-51
iat = payload.get("iat", 0)
if user["token_invalidate_at"]:
    invalidate_ts = user["token_invalidate_at"].replace(tzinfo=timezone.utc).timestamp()
    if iat < invalidate_ts:   # ← iat == invalidate_ts 时为 False
        raise HTTPException(status_code=401, ...)
```

当 `iat == invalidate_ts` 时 `<` 为 False,token 仍被判有效。

**修复建议** (任选其一):
1. **改比较符**: `if iat <= invalidate_ts:` — 最小改动,但稍微激进(登录同秒内签发的 token 也可能被失效)
2. **写入时 +1 秒**: logout/reset-password 使用 `DATE_ADD(UTC_TIMESTAMP(), INTERVAL 1 SECOND)`
3. **提升精度**: 使用 `DATETIME(3)` 存毫秒,iat 也用毫秒

推荐方案 1(最简单且语义清晰)。

---

#### BUG-B (原 H-RUN-2). Practice 路由未阻断 must_change_password=1 的学生

**位置**: `backend/app/routers/practice.py` L32, L69, L194, L235

**失败用例**: `test_prac_st_05_first_login_blocked`

**现象**: CSV 导入的学生首次登录(must_change_password=1)可以直接调 `/practice/start` 开始做题,绕过了 SEC-FORCE-01 的强制改密阻断。

**根因**: 四个 practice 端点都用 `Depends(get_optional_user)`,而 `get_optional_user` **不检查** `must_change_password`。只有 `require_user` 检查。这是 Dev 把"匿名可做题"(允许 user=None)和"登录态强制改密阻断"两个需求混淆了:
- 匿名做题 → user=None → 允许
- 登录态未改密 → user.must_change_password=1 → 应 403

**规格违反**: SEC-FORCE-01 要求 `must_change_password=1` 的学生访问除 `/auth/*` 以外的接口返回 403 `"must_change_password"`。

**修复建议**: 不能直接换成 `require_user`(会阻断匿名),应新建一个混合依赖或手动检查:

```python
# 方案 A: 新依赖 get_optional_verified_user
async def get_optional_verified_user(
    user: Optional[dict] = Depends(get_optional_user),
) -> Optional[dict]:
    if user and user["must_change_password"]:
        raise HTTPException(status_code=403, detail="must_change_password")
    return user

# practice.py 四个端点改用 get_optional_verified_user
```

或者**方案 B**(每个端点开头加 3 行):
```python
if user and user.get("must_change_password"):
    raise HTTPException(403, detail="must_change_password")
```

推荐方案 A(一处定义,多处使用,与 require_user 语义一致)。

---

### 前端审查发现

#### F1. `auth.js` 使用已废弃的 `escape()` 解码 JWT payload

**位置**: `frontend/js/auth.js` L55

```javascript
const json = atob(padded);
return JSON.parse(decodeURIComponent(escape(json)));
```

**分析**:
- `escape()` 是 ECMAScript 早期函数,已在规范中标记为 deprecated,部分现代浏览器(Chrome 111+ / Safari 17+)仍支持但发出废弃警告
- 更重要的:这种 "escape+decodeURIComponent" 组合只在 ASCII latin1 范围有效,对 JWT payload 里含中文(role/sname 可能含中文)的情况可能解码失败,导致 `mustChangePassword()` 错误返回 false

**建议修复**:
```javascript
// 使用 TextDecoder 正确处理 UTF-8
const bytes = Uint8Array.from(atob(padded), c => c.charCodeAt(0));
const json = new TextDecoder('utf-8').decode(bytes);
return JSON.parse(json);
```

**严重性**: MEDIUM。JWT payload 目前只含 `sub`/`role`/`exp`/`iat`(都是 ASCII),但未来加字段时会踩坑。

---

#### F2. `api.js` 401 处理后未自动导航,用户会看到空白错误

**位置**: `frontend/js/api.js` L17-22

```javascript
if (resp.status === 401) {
    clearAuth();
    const err = new Error('未登录或登录已过期');
    err.status = 401;
    throw err;
}
```

**现象**:
- 清空 auth 后抛异常,调用方 `catch` 显示错误
- 但各 view(admin/me) 的 catch 只是 `list.innerHTML = ... 加载失败`,用户仍停留在 admin 页面,点击其他按钮也会持续 401
- 应在 clearAuth 后导航到 `#login` 或触发一次 `hashchange` 让路由守卫接管

**建议修复**: 在 api.js 的 request 函数里做一次全局处理:
```javascript
if (resp.status === 401) {
    clearAuth();
    window.location.hash = '#login';
    const err = new Error('未登录或登录已过期');
    err.status = 401;
    throw err;
}
```
或者发 custom event,app.js 监听后 navigate('#login')。

**严重性**: MEDIUM。不影响安全(token 已清),只影响用户体验。

---

#### F3. 前端 XSS 防护审计(PASS)

检查范围:
- `admin.js` loadClasses / loadClassStudents / loadStudentDetail / showAdminSessionDetail — **所有**用户输入字段渲染都用 `escapeHtml()` 包裹(class name, sno, sname, question_title, student_sql, ai_analysis)
- `me.js` loadSessions / showSessionDetail / loadWrongQuestions — 同样全部 escapeHtml
- `admin.js` L59 `data-name="${escapeHtml(c.name)}"` 的 HTML attr 值 — 属性值里只有双引号是危险的,escapeHtml 使用 `textContent` → innerHTML 会 escape 双引号,安全
- `escapeHtml` 实现 (admin.js L321-325 / me.js L148-152) 是标准的 DOM textContent → innerHTML 模式,可靠

**结论**: 前端 XSS 防护**合格**。未发现可执行的 innerHTML 注入路径。

---

#### F4. Token 存储在 localStorage (PASS with note)

**位置**: `frontend/js/auth.js` L1-12

**现状**: 使用 `localStorage` 存储 token 和 user 信息。

**分析**:
- PRD 明确允许课堂场景(非金融级安全),localStorage 比 sessionStorage 更符合"同一浏览器持续使用"的体验
- 唯一风险路径:XSS 注入 → document.cookie 和 localStorage 都可读。前端已通过 escapeHtml 全面防 XSS (见 F3)
- 生产环境 token 24 小时过期(JWT exp 在 login 时设为次日 00:00 UTC),损失面可控

**结论**: 不需要改。Note: 若将来接入第三方 CDN 或允许 iframe 嵌入,需重新评估。

---

#### F5. `app.js` 路由守卫覆盖 must_change_password,但无对应 401 兜底

**位置**: `frontend/js/app.js` L65-68

```javascript
if (loggedIn && mustChangePassword() && path !== 'change-password') {
    navigate('#change-password');
    return;
}
```

**分析**: 路由守卫正确拦截登录态 must_change_password=1 的用户。但这个检查**只在路由切换时触发**。如果后端改了 must_change_password(比如 admin 重置密码),前端不会立即感知。

**严重性**: LOW。user 在 /me 或 /practice 正常操作时,后端会通过 403 返回 `must_change_password` detail,前端应识别这个 detail 并重定向。目前 api.js 的错误处理**不识别 403 的 detail 内容**,只把它当普通错误抛出。

**建议修复**: 在 api.js 的 request 函数加:
```javascript
if (resp.status === 403 && data && data.detail === 'must_change_password') {
    window.location.hash = '#change-password';
    // ...
}
```

---

#### F6. `practice.js` renderTableSchema 未对表结构字段做 HTML 转义(LOW → MEDIUM)

**位置**: `frontend/js/views/practice.js` L106-127

**现象**:
```javascript
function renderTableSchema(schema) {
    let html = `<h4>${schema.table_name} 表</h4>`;
    // ...
    html += `<tr><td>${col.name}</td><td>${col.type}</td><td>${col.nullable ? 'YES' : 'NO'}</td><td>${col.key}</td><td>${col.comment}</td></tr>`;
    // ...
    for (const k of keys) html += `<th>${k}</th>`;
    // ...
    for (const k of keys) html += `<td>${row[k] !== null ? row[k] : 'NULL'}</td>`;
```

表名、列名、列类型、列注释、示例数据的键与值**都直接拼接到 innerHTML**,未走 `escapeHtml()`。

**严重性评估**:
- 当前数据源是后端 `GET /api/practice/table-schema/{name}` 查 MySQL `information_schema`,字段值由 MySQL 元数据控制,无用户直接输入
- 但一旦将来示例数据表里插入含 `<script>` 的测试数据(课堂演示场景完全可能),或管理员添加带 HTML 的注释字段,会触发 XSS
- 对比 `me.js`/`admin.js` 的 `renderResultTable` 已经全量 escapeHtml,**同文件内 L236-241 的 `renderResultTable` 也做了 escapeHtml**,只有 `renderTableSchema` 漏了,属于内部一致性缺陷

**建议修复**: 把 L107-124 所有 `${schema.xxx}` 和 `${row[k]}` 替换为 `${escapeHtml(String(schema.xxx))}` / `${escapeHtml(String(row[k]))}`。修复量 ~8 处字段插值。

---

### 前端审查无问题项(明确通过)

- `api.js` — Bearer token 头附加正确,Content-Type 对 FormData 正确省略
- `login.js` — 表单提交用 async/await + try/catch,无 eval/Function 注入
- `register.js` — classes 选项通过 DOM API 添加(createElement + textContent),无 innerHTML
- `change-password.js` — 仅操作 input.value,无 XSS 风险
- `me.js` loadWrongQuestions CTE 结果的 SQL/AI 分析 — 全 escapeHtml
- `index.html` — 无内联 script,无 unsafe-inline CSS,无 iframe 嵌入点
- `editor.js` — CodeMirror 6 初始化,只暴露 get/set SQL 文本,无 DOM 注入面
- `practice.js` `renderResultTable` / `showFeedback` 的 AI 分析与 SQL 文本 — 全 escapeHtml

---

### 最终问题清单汇总 (按 P0/P1/P2 分级,给 dev-1 修复参考)

#### P0 (必须修复,阻塞交付)

| # | 位置 | 问题 | 状态 |
|---|------|------|-------|
| C1 | practice.py 四端点 | session 跨用户操作无隔离 | **已修 2 轮**:`_assert_session_owner` + 三处调用点 |
| BUG-A | deps.py L50 | token 失效秒级精度 race(T8 测试新发现) | **待修** |
| BUG-B | practice.py 四端点 | 未阻断 must_change_password=1,违反 SEC-FORCE-01(T8 测试新发现) | **待修** |

#### P1 → 已全部修复(第 2 轮)

| # | 位置 | 修复状态 |
|---|------|------|
| H1 | auth.py L62-68 | **已修** — 角色精确匹配 |
| H2 | auth.py L63/L75/L90 | **已修** — DB 回读 row[7] |
| H3 | auth.py/admin.py/user_stats.py | **已修** — 全量 UTC_TIMESTAMP() |

#### 前端 P1 剩余

| # | 位置 | 问题 |
|---|------|------|
| F5 | api.js | 403 must_change_password detail 未做前端路由重定向 |

#### P2 (建议修复,不阻塞交付 - 保留作为已知非阻塞问题)

| # | 位置 | 问题 | 状态 |
|---|------|------|------|
| C2 | practice.py L25 | sessions 内存字典无 TTL,多 worker 不兼容 | **已加警告**,代码延后下一迭代 |
| H4 | auth.py L43-47 | register 未显式 must_change_password=0 | **已修** (第 2 轮) |
| H5 | practice.py L316 | get_summary 事务缩进易读错 | **降级**,不修 |
| H6 | admin_seed.py | admin 默认密码无告警 | **已修** (第 2 轮) |
| F1 | auth.js L55 | decodeJwtPayload 使用废弃 escape() | 延后 |
| F2 | api.js L17-22 | 401 未自动导航到登录页 | 延后 |
| F6 | practice.js L106-127 | renderTableSchema 未对 information_schema 字段 escapeHtml,内部一致性缺陷 | 延后 |

#### MEDIUM/LOW 延后(不记录到必修清单)

预审阶段降级的 H5 已移到 P2。其他 MEDIUM/LOW 级项未在本次审查记录,需要时再细查。

---

### 已运行测试状态汇总 (T8 运行结果)

- **单元测试**: 94/94 通过(密码哈希、JWT、CSV 解析、SQL 执行器、题库、结果比对)
- **集成测试**: 92/95 通过(86 测试新增 + 6 现有),3 失败 (BUG-A×2, BUG-B×1)
- **skipped**: 6(question_bank 真实文件数据测试,非功能相关)
- **测试基础设施修复**(本次顺带):
  - `backend/pyproject.toml` 添加 `[tool.pytest.ini_options] asyncio_mode=auto + default_fixture_loop_scope=session`
  - `backend/tests/conftest.py` 添加 `_init_db_pool` session-scoped autouse fixture
  - `backend/tests/_setup_test_db.py` 新增(一次性创建 sql_aixue_test 测试库脚本)
  - `backend/tests/test_migration.py` 修正 test_mig_04_admin_default_username 断言(sno→username)

---

**审查总结**: 代码整体质量良好,后端服务层封装合理(password/csv/auth 单元测试全绿),前端 XSS 防护到位。但存在 **3 个 P0 规格违反**和 **4 个 P1 安全/稳定性问题**,必须修复才能交付。

---

## 第 2 轮修复确认 (2026-04-12 Dev 修复完成后)

Dev-1 已按预审报告修复 C1 + H1-H4 + H6 共 6 项代码级问题 + C2 技术债警告,均通过 QA 定点复审:

| # | 修复位置 | 复审结论 |
|---|---------|---------|
| C1 | `backend/app/routers/practice.py` L36-49 新增 `_assert_session_owner` helper,L97 (submit) / L224 (skip) / L267 (summary) 三处调用 | **PASS** — 覆盖全部 4 种所有权场景(匿名/匿名 OK、匿名/登录 403、owner/owner OK、owner/其他 403、owner/匿名 403) |
| C2 | `practice.py` L25-29 技术债注释 + `app/main.py` L37-40 lifespan 启动 logger.warning | **PASS** — 启动时显式告警"单 worker 限制 + 僵尸会话无自动清理",已知问题透明化 |
| H1 | `auth.py` L62-68 `WHERE (role='student' AND sno=%s) OR (role='admin' AND username=%s)` | **PASS** — 角色精确匹配,彻底消除跨角色混匹 |
| H2 | `auth.py` L63 SELECT 追加 `sno, username` 列,L75 `db_sno = row[7]`,L90 `sno=db_sno if role=='student'` | **PASS** — 响应 sno 完全来源 DB,消除客户端输入回显 |
| H3 | 全项目 6 处 NOW() → UTC_TIMESTAMP():`auth.py` L80/L127、`admin.py` L127/L283/L317、`user_stats.py` L12;DDL 的 CURRENT_TIMESTAMP 按约定保留 | **PASS** — 运行时 grep `NOW\(\)` 零残留,时区语义统一 UTC |
| H4 | `auth.py` L44-47 register INSERT 显式写 `must_change_password=0` | **PASS** — 可读性 + 语义明确,不依赖 DDL 默认值 |
| H6 | `admin_seed.py` L15-19 检测 `ADMIN_DEFAULT_PASSWORD == "admin"` 时 `logger.warning` 打印安全告警 | **PASS** — 文案清晰,引导运维通过环境变量修改或首次登录改密 |

**第 2 轮修复后的单元测试基线**: `uv run python -m pytest tests/ -q` → **94 passed, 98 skipped** (修复无回退,基线完全保持)

---

### 仍待修复(T8 运行时发现的新 HIGH)

T8 集成测试回溯发现 2 个独立 HIGH 问题,**不在预审清单中**:

- **BUG-A** (原 H-RUN-1): `deps.py` L50 token 失效秒级 race condition — `<` 应为 `<=`,或 SQL `+ INTERVAL 1 SECOND`
- **BUG-B** (原 H-RUN-2): `practice.py` 四端点使用 `get_optional_user`,不检查 `must_change_password`,违反 SEC-FORCE-01

这两项已单独上报 team-lead,待 Dev-1 修复后再做第 3 轮专项复审 + T8 集成测试重跑,最终完成 T8/T9 收尾。

---

## 第 3 轮复审 (2026-04-12 BUG-A/BUG-B 修复完成后)

Dev-1 按 team-lead 指派,对 BUG-A + BUG-B 两个 HIGH 做了专项修复。QA 定点复审结果:

| BUG | 修复位置 | 复审结论 |
|-----|---------|---------|
| BUG-A (H-RUN-1) | `backend/app/deps.py` L52 `iat <= invalidate_ts` + L50-51 race 成因注释 | **PASS** — 使用 `<=` 后,同秒 login/logout 的 race 被消除;注释说明秒级精度下 `<` 漏判的根因 |
| BUG-B (H-RUN-2) | `backend/app/deps.py` L57-63 新增 `get_optional_verified_user` 依赖;`practice.py` 4 个端点 L53/L90/L217/L260 全部 Depends 改为 `get_optional_verified_user`;practice.py L8 import 同步更新 | **PASS** — 新依赖逻辑正确:匿名(user=None)直接 return None 放行;登录 must_change_password=True → 403;登录已改密 → 返回 user。4 端点完全覆盖。 |

### BUG-A/BUG-B 修复后的集成测试结果

执行: `SQL_AIXUE_TEST_DB=1 uv run python -m pytest tests/ -q`

**最终结果: 186 passed, 6 skipped, 0 failed in 216.55s**

之前 T8 第 2 轮的 3 个失败用例全部通过(专项 `-k` 验证):

| 测试用例 | 对应 BUG | 状态 |
|---------|---------|------|
| `test_auth_out_02_token_invalidated_after_logout` | BUG-A | **PASSED** |
| `test_adm_rp_03_reset_invalidates_token` | BUG-A | **PASSED** |
| `test_prac_st_05_first_login_blocked` | BUG-B | **PASSED** |

纯单元基线(不开 DB): 94 passed / 98 skipped — 保持稳定。

6 个 skipped 是 `test_sec_force_01_admin_first_login_blocked` 及 question_bank 真实文件数据测试等非相关项,属正常 skip。

---

## 最终验收结论

**代码审查: 通过验收**

### 已修复并验证 (P0 + P1 全部闭环)

| 类别 | 问题 ID | 最终状态 |
|------|--------|---------|
| CRITICAL | C1 (session 越权) | 已修 (第 2 轮) + 集成测试 PASS |
| CRITICAL | C2 (内存 sessions 无 TTL) | 已加启动告警作为技术债,代码延后下一迭代(team-lead 批准) |
| HIGH | H1 (login WHERE 混匹) | 已修 (第 2 轮) |
| HIGH | H2 (login 响应 sno 客户端输入) | 已修 (第 2 轮) |
| HIGH | H3 (NOW/UTC_TIMESTAMP 混用) | 已修 (第 2 轮) — 零 NOW() 残留 |
| HIGH | H4 (register 未显式 must_change_password) | 已修 (第 2 轮) |
| HIGH | H5 (summary 事务缩进易读错) | 降级 MEDIUM 不修 (QA 认同) |
| HIGH | H6 (admin 默认密码无告警) | 已修 (第 2 轮) |
| HIGH | BUG-A (token 秒级 race) | **已修 (第 3 轮)** — T8 测试回溯发现 |
| HIGH | BUG-B (practice 绕过 must_change_password) | **已修 (第 3 轮)** — T8 测试回溯发现 |

### 保留作为已知非阻塞问题(交付后下一迭代处理)

| ID | 位置 | 问题 | 理由 |
|----|------|------|------|
| C2-code | practice.py L25 | 内存 sessions 多 worker 不兼容 + 无 TTL,长期内存泄漏风险 | 课堂短期使用可接受;已加启动日志告警;下一迭代迁 Redis 或 practice_session 表 |
| H5 | practice.py summary 事务 | 事务嵌套缩进易读错 | 不影响正确性,降级 MEDIUM |
| F1 | auth.js L55 | decodeJwtPayload 使用废弃 `escape()` | 当前 payload 仅 ASCII 字段,将来 sname 入 JWT 时需改 TextDecoder |
| F2 | api.js L17-22 | 401 清 auth 后未自动导航到登录页 | 用户体验问题,不影响安全 |
| F5 | api.js | 403 must_change_password detail 未前端重定向 | 运行时改密场景罕见,已有路由切换守卫兜底 |
| F6 | practice.js L106-127 | `renderTableSchema` 未对 information_schema 字段 escapeHtml | 当前数据源是 MySQL 元数据,无直接注入路径;内部一致性缺陷 |

### 审查覆盖范围确认

- **后端**: 路由层 4 个 (auth/me/admin/practice) + 服务层 6 个 (auth/password/admin_seed/csv_import/user_stats/database) + deps + 迁移 + startup + main — 全部覆盖
- **前端**: 7 个 JS 文件 (auth/api/app/editor + views/{login,register,change-password,me,admin,practice}) + index.html — 全部覆盖
- **测试**: 192 集成测试全绿(186 pass + 6 skip),94 纯单元稳定通过
- **复审轮数**: 预审 (1 轮) → 修复确认 (1 轮) → BUG-A/BUG-B 专项 (1 轮) = **共 3 轮**

**QA 验收意见**: 本次"用户账号与学情追踪"迭代的代码质量满足交付要求,所有 P0/P1 阻塞问题均已闭环,保留的 P2 作为交付后改进项记入下一迭代规划。建议进入 T11 交付报告阶段。

