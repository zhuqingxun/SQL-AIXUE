---
description: "代码审计: 全项目 (backend/app + frontend/js)"
status: pending
created_at: 2026-04-12T15:30:00
updated_at: 2026-04-12T15:30:00
archived_at: null
---

# 代码审计: SQL-AIXUE 全项目

## 健康度: F (37/100)

| 维度 | 评分 | 等级 | 说明 |
|------|------|------|------|
| 逻辑正确性 | 34 | F | SQL 结果比较/规范化存在边界 bug,时区混用,会话数据落库不完整 |
| 安全性 | 0 | F | JWT 空密钥、SQL 沙箱可绕过、CORS 全开放、无速率限制等多项 critical/high |
| 性能 | 41 | D | bcrypt 阻塞事件循环、CSV 导入 N+1、内存会话无清理 |
| 架构 | 32 | F | Router 层承担过多职责(直接写 SQL),前端工具函数重复 |
| 集成与环境 | 78 | B | Dockerfile 完整,跨平台路径兼容;startup.py 环境变量来源不一致 |

**统计:**
- 扫描文件数: 34
- 发现问题数: 51 (critical: 3, high: 14, medium: 22, low: 12)
- 过滤低置信度: 4 个

---

## 发现的问题

### Critical

---

severity: critical
confidence: 95
status: open
id: C1
file: backend/app/config.py
line: 28
issue: JWT_SECRET 默认为空字符串,允许伪造任意 JWT
detail: |
  `JWT_SECRET: str = os.getenv("JWT_SECRET", "")` 默认值为空字符串。若部署时未设环境变量,
  python-jose 用空字符串签发 HS256 token,攻击者可伪造任意身份(含 admin)实现认证绕过。
  启动时无任何校验。
suggestion: |
  在 lifespan 启动阶段添加校验:
  ```python
  if not settings.JWT_SECRET or len(settings.JWT_SECRET) < 32:
      raise RuntimeError("JWT_SECRET 必须配置且长度不少于 32 字符")
  ```
blast_radius: |
  影响全部认证链路(4 文件):
  - services/auth.py:26 (签发)
  - services/auth.py:33 (验证)
  - deps.py:41 (中间件解码)
  - routers/auth.py:76 (登录签发)

---

severity: critical
confidence: 92
status: open
id: C2
file: backend/app/services/sql_executor.py
line: 28
issue: SQL 沙箱危险关键字检测使用子串匹配,存在误判和绕过风险;关键字列表不完整
detail: |
  1. `if kw in upper_sql` 纯子串匹配,代码注释说"用边界匹配"但实际未实现。
     `SELECT update_time FROM student` 会被误拦(含 UPDATE 子串)。
  2. 缺少 LOAD DATA、CALL、SET、PREPARE/EXECUTE、HANDLER 等危险操作。
  3. MySQL 条件注释 `/*!50000 INSERT ... */` 可能绕过 sqlparse 类型检测。
suggestion: |
  1. **最根本**: 确保数据库账号仅有 SELECT 权限(无 FILE/PROCESS/SUPER)。
  2. 改用正则词边界: `re.search(r'\b' + kw + r'\b', upper_sql)`
  3. 补充关键字: LOAD, CALL, SET, PREPARE, EXECUTE, HANDLER, RENAME, LOCK
  4. 拒绝含 MySQL 条件注释 `/*!...*/` 的 SQL
blast_radius: |
  影响全部练习 SQL 执行(1 文件 4 调用点):
  - routers/practice.py:115 (validate)
  - routers/practice.py:137 (学生 SQL 执行)
  - routers/practice.py:158 (答案 SQL 执行)
  - routers/practice.py:237 (跳题答案执行)

---

severity: critical
confidence: 85
status: open
id: C3
file: backend/app/services/sql_executor.py
line: 62
issue: execute_sql 直接执行用户 SQL,缺少数据库层面的只读账号防御
detail: |
  `await cur.execute(sql)` 直接执行传入的 SQL。应用层沙箱(C2)是唯一防线。
  若 C2 被绕过且数据库账号有写权限,用户可修改/删除教学数据。
  .env.example 中用户名为 `sql_aixue_readonly` 暗示应只读,但无代码层强制。
suggestion: |
  1. 生产环境必须使用仅有 SELECT 权限的数据库账号(defense-in-depth)
  2. 在 Railway 环境变量中确认 DB_USER 确实只有 SELECT 权限
  3. SET SESSION 改用参数化: `await cur.execute('SET SESSION MAX_EXECUTION_TIME = %s', (timeout,))`
blast_radius: |
  同 C2

---

### High

---

severity: high
confidence: 95
status: open
id: H1
file: backend/app/services/password.py
line: 8
issue: bcrypt hash_password 是 CPU 密集型同步操作,在 async 路由中阻塞事件循环
detail: |
  bcrypt.hashpw(rounds=12) 耗时 200-400ms,在 async 路由(register/change-password/
  reset-password/CSV import)中直接调用,阻塞整个事件循环。CSV 导入 N 个学生时
  阻塞 N*300ms。
suggestion: |
  ```python
  async def async_hash_password(plain: str) -> str:
      return await asyncio.to_thread(hash_password, plain)
  ```
blast_radius: |
  被 7 处调用(3 文件):
  - routers/auth.py:46 (注册), :115 (改密)
  - routers/admin.py:215 (CSV), :267 (添加学生), :318 (重置密码)
  - services/admin_seed.py:33 (启动)

---

severity: high
confidence: 95
status: open
id: H2
file: backend/app/main.py
line: 47
issue: CORS 配置完全开放 (allow_origins=["*"])
detail: |
  allow_origins=['*'], allow_methods=['*'], allow_headers=['*']。任何恶意网站可向 API
  发跨域请求。结合 JWT 泄露(如 XSS)可利用。
suggestion: |
  限制为实际域名: `allow_origins=['https://sql-aixue.zqxbase.com', 'http://localhost:8004']`
  可通过 CORS_ORIGINS 环境变量配置。

---

severity: high
confidence: 95
status: open
id: H3
file: backend/app/routers/practice.py
line: 296
issue: summary 端点内嵌约 50 行原始 SQL 落库逻辑,严重违反单一职责
detail: |
  get_summary 同时负责: 业务总结计算 + AI 调用 + 数据库持久化。
  SQL 直接写在 router 层,无法独立测试。
suggestion: |
  抽取到 services/session_persistence.py,router 只调用 persist_session(session, score)。

---

severity: high
confidence: 95
status: open
id: H4
file: backend/app/routers/auth.py
line: 30
issue: auth router 6 个端点全部直接写原始 SQL,无 service 层
detail: |
  register/login/change-password/logout/me/public-classes 全部直接 acquire pool 写 SQL。
  认证业务的数据访问完全散落在 router 中。
suggestion: |
  新建 services/user_service.py,封装 find_user_by_sno/register_student 等函数。

---

severity: high
confidence: 95
status: open
id: H5
file: backend/app/routers/admin.py
line: 40
issue: admin router 约 400 行,混合班级 CRUD + 学生管理 + CSV + 学情看板
detail: |
  13 个端点的全部业务逻辑和数据访问都在一个文件中,无对应 service 层。
suggestion: |
  拆分: class_service(班级 CRUD) + student_service(学生管理/CSV/统计)。

---

severity: high
confidence: 90
status: open
id: H6
file: backend/app/services/sql_executor.py
line: 47
issue: normalize_value 对 float NaN/Inf 做 int 转换会异常,大 Decimal 精度丢失
detail: |
  float('nan') == int(float('nan')) 抛 ValueError; Decimal 转 float 再比较 int
  精度丢失,可能导致正确查询被判为错误。
suggestion: |
  对 Decimal 直接用 `d == d.to_integral_value()`; 对 float 先检查 `math.isfinite(f)`。

---

severity: high
confidence: 90
status: open
id: H7
file: backend/app/routers/admin.py
line: 226
issue: CSV 导入逐行 SELECT 查重 + 逐行 INSERT,典型 N+1 模式
detail: |
  导入 100 人 CSV = 200 条 SQL + ~30 秒 bcrypt 阻塞(见 H1)。
suggestion: |
  批量 SELECT IN 查重 + executemany 批量 INSERT + asyncio.to_thread 并行计算哈希。

---

severity: high
confidence: 90
status: open
id: H8
file: backend/app/routers/practice.py
line: 30
issue: sessions 内存字典无 TTL/大小限制,可被 DoS 攻击且存在内存泄漏
detail: |
  /practice/start 无需认证即可无限创建会话。学生关闭浏览器不调 summary 则
  session 永驻内存。无速率限制。
suggestion: |
  1. 最大容量限制(如 10000),超限拒绝新建
  2. TTL 清理(30 分钟未活动自动清理)
  3. /practice/start 添加速率限制(每 IP 每分钟 5 次)

---

severity: high
confidence: 90
status: open
id: H9
file: backend/app/config.py
line: 33
issue: 管理员默认密码硬编码为 'admin'
detail: |
  ADMIN_DEFAULT_PASSWORD 默认 'admin'。虽有 must_change_password=1 前端强制改密,
  但改密前可通过 API 调用不经 require_admin 守卫的端点。
suggestion: |
  生产环境若 ADMIN_DEFAULT_PASSWORD == 'admin' 则拒绝启动。

---

severity: high
confidence: 90
status: open
id: H10
file: backend/startup.py
line: 88
issue: startup.py 与 config.py 环境变量来源不一致,本地开发可能迁移失败
detail: |
  startup.py 用 os.environ[](无默认,无 dotenv); config.py 用 os.getenv(有默认,
  有 dotenv)。本地仅配 .env 时 startup.py 会 KeyError。
suggestion: |
  startup.py 中也 `from dotenv import load_dotenv; load_dotenv()`,或改用 config.settings。

---

severity: high
confidence: 88
status: open
id: H12
file: backend/app/routers/practice.py
line: 313
issue: 会话落库只保存每题最后一次 attempt,答对后再错会导致数据不一致
detail: |
  `last_attempt_per_q[att['question_id']] = att` 覆盖写。若学生第 2 次答对
  但第 3 次又提交错误,数据库记录 is_correct=False,但 summary 显示答对。
suggestion: |
  保存所有 attempts; 或取 is_correct=True 的那次; 或答对后阻止继续提交。

---

severity: high
confidence: 85
status: open
id: H13
file: backend/app/routers/practice.py
line: 392
issue: get_table_schema 用 f-string 拼接表名到 SQL
detail: |
  虽有 ALLOWED_TABLES 白名单,但 f-string SQL 拼接模式在维护中易被不安全复制。
suggestion: |
  预构建 SQL 字典而非运行时拼接,或添加注释强调依赖白名单校验。

---

severity: high
confidence: 80
status: open
id: H14
file: backend/app/services/sql_executor.py
line: 72
issue: MySQL 完整错误信息通过 API 返回前端,泄露数据库内部结构
detail: |
  str(e) 包含表名、列名、版本等信息,辅助攻击者精准注入。
suggestion: |
  对返回前端的错误信息脱敏,只保留语法错误位置等教学有意义的部分。

---

severity: high
confidence: 80
status: open
id: H15
file: backend/app/routers/auth.py
line: 70
issue: 登录失败无速率限制,可暴力破解;学生初始密码=学号
detail: |
  无速率限制 + 学号(有规律数字序列)= 默认密码,暴力破解门槛极低。
suggestion: |
  每 IP 每分钟最多 10 次 + 每账号每分钟最多 5 次 + 连续失败锁定。

---

### Medium

---

severity: medium
confidence: 92
status: open
id: M3
file: frontend/js/views/admin.js
line: 321
issue: escapeHtml 和 formatDate 在 practice.js/me.js/admin.js 三处独立定义
detail: |
  同一函数三份拷贝,改一处忘另一处就会不一致。
suggestion: |
  提取到 frontend/js/utils.js,三个视图文件导入使用。

---

severity: medium
confidence: 90
status: open
id: M1
file: backend/app/routers/practice.py
line: 57
issue: datetime.now()(本地时间) 与数据库 UTC_TIMESTAMP() 混用
detail: |
  session created_at 用 datetime.now(),但 DB 字段用 UTC_TIMESTAMP()。
  本地开发(CST)与 Railway(UTC)时区不一致导致跨字段时间比较偏差。
suggestion: |
  统一使用 `datetime.now(timezone.utc)` 或全部使用 DB 侧 UTC_TIMESTAMP()。

---

severity: medium
confidence: 90
status: open
id: M2
file: backend/app/services/sql_executor.py
line: 56
issue: execute_sql 缺少 asyncio.wait_for 兜底超时
detail: |
  CLAUDE.md 记录"5 秒 MAX_EXECUTION_TIME + asyncio.wait_for 兜底"但代码只有前者。
  MAX_EXECUTION_TIME 仅对 SELECT 生效,且部分 MySQL 版本可能不支持。
suggestion: |
  外层添加 `asyncio.wait_for(inner(), timeout=10)` 作为兜底。

---

severity: medium
confidence: 90
status: open
id: M4
file: backend/app/routers/me.py
line: 21
issue: me router 会话查询/映射代码与 admin router 大量重复
detail: |
  list_my_sessions 和 admin.student_sessions 的 SQL + 行映射约 60 行几乎相同。
suggestion: |
  提取 session_service,提供 list_sessions_by_user / get_session_with_attempts。

---

severity: medium
confidence: 90
status: open
id: M5
file: backend/app/routers/admin.py
line: 153
issue: ORDER BY 列名通过 f-string 拼接(虽有白名单)
detail: |
  col 来自 SORT_COLUMN_MAP,order 有 pattern 校验。当前安全,但模式易被不安全复制。
suggestion: |
  order 也走白名单映射 {'asc': 'ASC', 'desc': 'DESC'}。

---

severity: medium
confidence: 88
status: open
id: M6
file: frontend/js/views/me.js
line: 51
issue: showSessionDetail 渲染逻辑在 me.js 和 admin.js 中重复约 30 行
detail: |
  attempt-item div 结构、badge、SQL block、AI analysis 块完全一致。
suggestion: |
  抽取 renderSessionDetail(data) 到 utils.js。

---

severity: medium
confidence: 85
status: open
id: M7
file: backend/app/deps.py
line: 49
issue: token_invalidate_at 时区比较假设数据库返回 naive datetime
detail: |
  `replace(tzinfo=timezone.utc)` 强制标记 UTC,若 MySQL 会话时区非 UTC 则偏移。
suggestion: |
  连接层设 `SET time_zone = '+00:00'`,或 create_pool 时传 init_command。

---

severity: medium
confidence: 85
status: open
id: M8
file: backend/app/deps.py
line: 11
issue: _load_user 在依赖注入层直接写 SQL,每次鉴权都查数据库
detail: |
  deps.py 的职责是定义 Depends,不应包含数据访问。且每请求查一次 DB 无缓存。
suggestion: |
  _load_user 移到 services/user_service.py,可选加短 TTL 进程内缓存。

---

severity: medium
confidence: 85
status: open
id: M9
file: backend/app/config.py
line: 8
issue: Settings 类未继承 Pydantic BaseSettings,缺少配置验证
detail: |
  使用类变量 + os.getenv 模式,启动时不验证配置(如 JWT_SECRET 空不报错)。
suggestion: |
  继承 pydantic_settings.BaseSettings 并添加 validator。

---

severity: medium
confidence: 85
status: open
id: M10
file: backend/app/routers/practice.py
line: 96
issue: 表结构查询在整个生命周期内不变,但每次请求都重新查数据库
detail: |
  student/course/sc 3 张教学表结构固定,重复 SHOW FULL COLUMNS 浪费连接。
suggestion: |
  启动时缓存到内存 dict,get_table_schema 直接返回缓存。

---

severity: medium
confidence: 85
status: open
id: M11
file: backend/app/routers/practice.py
line: 158
issue: 答案 SQL 每次提交都重新执行,结果可缓存
detail: |
  题目答案 SQL 结果确定,但每次 submit 都重新执行。5 题 * 3 次 = 15 次。
suggestion: |
  首次需要时执行并缓存 answer_result 到 session 内存中。

---

severity: medium
confidence: 85
status: open
id: M12
file: backend/app/services/sql_executor.py
line: 63
issue: fetchall() 无结果行数限制,笛卡尔积查询可返回大量数据
detail: |
  用户构造 CROSS JOIN 在 5 秒超时内可能产生大量行,耗尽内存。
suggestion: |
  在用户 SQL 后自动追加 LIMIT 1000,或 fetchall 后截断。

---

severity: medium
confidence: 85
status: open
id: M13
file: backend/app/routers/admin.py
line: 171
issue: 搜索 LIKE 通配符未转义,% 和 _ 被 LIKE 解释
detail: |
  参数化查询防止了注入,但搜索 '%' 匹配所有学生,行为不符预期。
suggestion: |
  转义: `search.replace('%', '\\%').replace('_', '\\_')`

---

severity: medium
confidence: 85
status: open
id: M14
file: backend/app/services/admin_seed.py
line: 21
issue: autocommit 连接上 SELECT+INSERT 非原子,多 worker 启动时可能重复键异常
detail: |
  autocommit=True 下 SELECT 和 INSERT 不在事务中。UNIQUE KEY 会阻止真正重复,
  但异常未被捕获可能导致启动失败。
suggestion: |
  用 `INSERT IGNORE` 或 `ON DUPLICATE KEY UPDATE` 保证幂等。

---

severity: medium
confidence: 85
status: open
id: M15
file: backend/app/routers/auth.py
line: 97
issue: change-password 未设 token_invalidate_at,改密后旧 token 仍有效
detail: |
  改密只更新 password_hash 和 must_change_password,未使旧 token 失效。
  另一设备上的旧 token 在过期前仍可用。logout 和 reset-password 正确设了此字段。
suggestion: |
  UPDATE SQL 中添加 `token_invalidate_at=UTC_TIMESTAMP()`。

---

severity: medium
confidence: 82
status: open
id: M16
file: backend/app/services/password.py
line: 18
issue: password_hash VARCHAR(72) 余量不足,且 verify_password 未检查 72 字节截断
detail: |
  bcrypt 输出 60 字符,72 刚够。未来换算法可能截断。verify_password 对超 72 字节
  输入不拦截(hash_password 拦截了但 verify 没有),不同密码可能匹配同一 hash。
suggestion: |
  VARCHAR(72) 改 VARCHAR(255); verify_password 也加长度检查。

---

severity: medium
confidence: 82
status: open
id: M17
file: backend/app/routers/practice.py
line: 234
issue: skip_question 未检查题目是否已完成,可重复跳过覆盖答对记录
detail: |
  前端有 questionDone 校验,后端无。绕过前端可对已答对的题 skip,
  落库时 skip 的 attempt(is_correct=False)覆盖答对记录。
suggestion: |
  后端 skip 时检查 q_result['correct'],已完成则返回 400。

---

severity: medium
confidence: 80
status: open
id: M18
file: backend/app/routers/auth.py
line: 62
issue: login OR 查询在 admin username = 学生 sno 时返回不确定行
detail: |
  `WHERE (role='student' AND sno=%s) OR (role='admin' AND username=%s) LIMIT 1`
  无 ORDER BY,返回哪行取决于存储顺序。
suggestion: |
  添加 `ORDER BY role='admin' DESC` 确保管理员优先;或注册时校验不冲突。

---

severity: medium
confidence: 80
status: open
id: M19
file: backend/app/routers/practice.py
line: 316
issue: question_attempt 逐条 INSERT,5 题 = 5 次网络往返
detail: |
  可用 executemany 合并为 1 次批量 INSERT。
suggestion: |
  `await cur.executemany("INSERT INTO question_attempt ...", rows)`

---

severity: medium
confidence: 80
status: open
id: M20
file: backend/app/services/database.py
line: 8
issue: 数据库连接池使用模块级全局变量,create_pool 前调用 get_pool 返回 None
detail: |
  测试场景中易遇到 pool 未初始化的隐蔽错误。
suggestion: |
  get_pool() 中添加 None 检查,抛出明确错误。

---

severity: medium
confidence: 80
status: open
id: M21
file: backend/app/routers/auth.py
line: 57
issue: login 端点获取两次连接(读用户 + 写 login_count)
detail: |
  先 pool.acquire() 查用户,再 transaction() 更新。autocommit 模式下单条
  UPDATE 不需要显式事务。
suggestion: |
  合并为一个连接内完成读+写。

---

severity: medium
confidence: 80
status: open
id: M22
file: backend/startup.py
line: 74
issue: 迁移脚本按分号拆分 SQL,无法处理含分号的存储过程/字符串常量
detail: |
  当前迁移都是简单 DDL/DML 无影响。未来添加复杂迁移可能破坏。
suggestion: |
  改用 sqlparse.split() 做语义级拆分。

---

severity: medium
confidence: 80
status: open
id: M23
file: frontend/js/views/me.js
line: 125
issue: "我的"页面改密后未调 clearAuth(),旧 token 残留 localStorage
detail: |
  change-password.js 改密后正确调了 clearAuth,但 me.js 的改密表单没有。
suggestion: |
  在 me.js 改密成功回调中添加 clearAuth() 调用。

---

severity: medium
confidence: 75
status: open
id: M24
file: backend/app/routers/auth.py
line: 95
issue: change_password 两次获取连接(读旧密码 + 写新密码)
detail: |
  同 M21,可合并为一个连接。
suggestion: |
  在同一连接中完成读+写。

---

severity: medium
confidence: 75
status: open
id: M25
file: backend/app/services/sql_executor.py
line: 104
issue: sorted(rows, key=str) 对含 None 的 tuple,None 和字符串 "None" 被视为等价
detail: |
  `str((None, 'a'))` == `str(('None', 'a'))`,导致 NULL 和 'None' 比较相同。
suggestion: |
  使用自定义排序 key,将 None 转为不会与合法值冲突的特殊标记。

---

### Low

---

severity: low
confidence: 88
status: open
id: L11
file: backend/app/services/database.py
line: 20
issue: autocommit=True 语义下手动 commit 是 no-op,易误导开发者
detail: |
  admin_seed 的手动 conn.commit() 在 autocommit 模式下无实际效果。
suggestion: |
  添加注释说明 autocommit 模式下写操作必须使用 transaction()。

---

severity: low
confidence: 85
status: open
id: L1
file: backend/app/routers/auth.py
line: 95
issue: change_password/logout 返回裸 dict 而非 Pydantic 模型
detail: |
  其他端点使用 response_model,这些端点没有,Swagger 文档无响应 schema。
suggestion: |
  定义 OkResponse(BaseModel) 统一使用。

---

severity: low
confidence: 85
status: open
id: L2
file: backend/app/services/question_bank.py
line: 21
issue: draw_questions 每次调用都遍历全题库按 difficulty 过滤
detail: |
  题库加载后不变,按难度分组是固定的,每次遍历是冗余计算。
suggestion: |
  load_questions 时预分组 _easy/_medium,draw_questions 直接 sample。

---

severity: low
confidence: 85
status: open
id: L3
file: backend/app/routers/practice.py
line: 108
issue: 已答对的题目仍可继续提交,白白消耗尝试次数
detail: |
  只检查 attempts >= MAX_ATTEMPTS,不检查已答对。答对后再提交错误答案
  影响落库数据(见 H12)。
suggestion: |
  答对后 `raise HTTPException(400, '已答对')` 提前返回。

---

severity: low
confidence: 82
status: open
id: L5
file: frontend/js/views/register.js
line: 42
issue: parseInt 在 select 无选项时返回 NaN,静默跳过无错误提示
detail: |
  班级列表加载失败时,classSelect.value 为空,parseInt 返回 NaN,
  `!NaN` 为 true 静默 return,用户看不到错误。
suggestion: |
  添加 `if (isNaN(class_id)) { errorBox.textContent = '请选择班级'; return; }`

---

severity: low
confidence: 80
status: open
id: L4
file: backend/app/routers/practice.py
line: 390
issue: get_table_schema 路径 /api/tables/ 不在 /api/practice/ 下
detail: |
  practice router 无 prefix,tables 端点从 URL 看不出属于 practice 模块。
suggestion: |
  给 practice router 添加 prefix 或移到独立 router。

---

severity: low
confidence: 80
status: open
id: L6
file: backend/app/routers/me.py
line: 117
issue: 错题本 CTE 查询对大量 attempt 可能慢,缺少覆盖索引
detail: |
  ROW_NUMBER() OVER (PARTITION BY question_id) 需先 JOIN practice_session 过滤用户。
  当前课程级别数据量不突出。
suggestion: |
  数据量增长后可在 question_attempt 上添加冗余 user_id 列+索引。

---

severity: low
confidence: 80
status: open
id: L7
file: backend/app/services/admin_seed.py
line: 17
issue: 日志中明文记录默认密码值 'admin/admin'
detail: |
  虽然是安全告警目的,但日志含明文密码不符最佳实践。
suggestion: |
  改为"管理员使用默认密码,生产部署请务必修改",不含具体密码。

---

severity: low
confidence: 78
status: open
id: L8
file: frontend/js/app.js
line: 157
issue: refreshMeOnBoot 直接操作 localStorage 绕过 auth.js 封装
detail: |
  第 167 行直接 localStorage.setItem 绕过 auth.js 的 updateUser,
  key 名变更时需改两处。
suggestion: |
  使用 auth.js 的 updateUser(merged)。

---

severity: low
confidence: 75
status: open
id: L9
file: backend/app/routers/admin.py
line: 320
issue: reset-password 响应中返回明文新密码(学号)
detail: |
  ResetPasswordResponse 含 new_password=sno。虽有 admin 守卫保护,
  HTTP 响应传输明文密码可被中间人捕获。
suggestion: |
  只返回 `{ok: true, message: '密码已重置为学号'}`,不含具体值。

---

severity: low
confidence: 75
status: open
id: L10
file: backend/app/data/migrations/002_user_accounts.sql
line: 7
issue: UNIQUE KEY (name, deleted_at) 允许同名已删除班级无限累积
detail: |
  MySQL UNIQUE 对 NULL 特殊处理,多行 deleted_at=NULL 不允许(正确),
  但多行 deleted_at=不同时间 允许(同名已删除班级累积)。不影响功能。
suggestion: |
  当前可接受,长期运行后可清理旧数据。

---

severity: low
confidence: 75
status: open
id: L12
file: backend/app/routers/practice.py
line: 348
issue: summary 落库失败时 session 不被清理,AI 费用已消耗无法恢复
detail: |
  transaction() 失败抛 500,sessions.pop 不执行,session 永驻内存。
  用户重试会再调 AI API 产生重复费用。
suggestion: |
  sessions.pop 移到 try/except 外(无论成功失败都清理);失败时仍返回 summary 数据。

---

## 低置信度附录

以下问题置信度 < 75,可能是误报,供参考:

severity: low
confidence: 70
file: frontend/js/auth.js
line: 55
issue: JWT payload base64url 解码使用已废弃的 escape()/unescape() API
detail: |
  主流浏览器仍支持,但严格模式或未来版本可能移除。含非 ASCII payload 时可能乱码。
suggestion: |
  使用 TextDecoder: `new TextDecoder().decode(Uint8Array.from(atob(padded), c => c.charCodeAt(0)))`

---

severity: low
confidence: 70
file: backend/app/services/sql_executor.py
line: 17
issue: sqlparse 多语句检测可能被 MySQL 特有语法绕过
detail: |
  sqlparse 不完全理解 MySQL 方言。asyncmy 默认不支持多语句是额外防御层。
suggestion: |
  额外检查原始 SQL(去除字符串/注释后)是否含分号。

---

severity: low
confidence: 70
file: frontend/js/views/practice.js
line: 96
issue: 表结构加载串行 await 逐表请求,可 Promise.all 并行化
detail: |
  3 张表串行 3 个网络请求。
suggestion: |
  `const schemas = await Promise.all(q.tables.map(t => getTableSchema(t)));`

---

severity: low
confidence: 70
file: frontend/js/views/practice.js
line: 107
issue: renderTableSchema 未对数据库返回的表结构数据 escapeHtml
detail: |
  col.name/col.type/col.comment 直接插入 HTML。数据来自服务端控制的表结构。
suggestion: |
  统一使用 escapeHtml(),防御性编程。
