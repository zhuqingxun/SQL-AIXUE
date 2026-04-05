---
title: "代码审查报告: SQL Practice V1"
status: archived
created_at: 2026-04-05T12:30:00
updated_at: 2026-04-05T12:45:00
---

# 代码审查报告: SQL Practice V1

## 审查范围

- `backend/app/config.py`
- `backend/app/models.py`
- `backend/app/main.py`
- `backend/app/services/database.py`
- `backend/app/services/sql_executor.py`
- `backend/app/services/question_bank.py`
- `backend/app/services/ai_analyzer.py`
- `backend/app/routers/practice.py`

## 测试结果摘要

- 运行 49 个测试: 49 通过, 0 失败（安全修复后重新验证）
- 修复前失败用例: SEC-20 (SELECT INTO OUTFILE) -- 已修复并验证通过

---

## 问题清单

### CRITICAL - 安全问题

#### C-1: SELECT INTO OUTFILE 未被拦截 -- [已修复]
- **文件**: `backend/app/services/sql_executor.py:34-37`
- **描述**: `validate_sql` 原先未检测 `INTO OUTFILE`/`INTO DUMPFILE`，攻击者可利用此漏洞将数据库内容导出到服务器文件系统。
- **修复**: Dev-1 在第 34-37 行添加了 `INTO OUTFILE` 和 `INTO DUMPFILE` 的显式检测。
- **验证**: SEC-20 测试用例重新运行通过，49/49 全部通过

#### C-2: 表结构接口存在 SQL 注入风险
- **文件**: `backend/app/routers/practice.py:231-245`
- **描述**: `get_table_schema` 虽然用 `ALLOWED_TABLES` 白名单限制了表名，但使用了 f-string 拼接 SQL（`f"SHOW FULL COLUMNS FROM \`{table_name}\`"`）。当前白名单有效阻止了注入，但模式不安全。如果未来维护者修改白名单或复制此模式到其他地方，可能引入注入漏洞。
- **建议**: 虽然当前白名单足够安全，建议添加额外的表名格式校验（仅允许字母数字下划线）。

### HIGH - 功能性问题

#### H-1: Session 内存泄漏
- **文件**: `backend/app/routers/practice.py:22`
- **描述**: `sessions: dict[str, dict] = {}` 在内存中存储所有会话，没有过期清理机制。长期运行后内存会持续增长，最终导致 OOM。
- **建议**: 添加 TTL 机制，使用后台任务定期清理超过 30 分钟的 session。或使用 `cachetools.TTLCache`。

#### H-2: SubmitRequest 缺少 student_sql 非空校验
- **文件**: `backend/app/models.py:5-8`
- **描述**: `SubmitRequest.student_sql` 是 `str` 类型，Pydantic 允许空字符串。虽然 `validate_sql` 会拦截空字符串，但错误响应是 `error_type="forbidden"`（与安全拦截混淆），不是 422 验证错误。
- **建议**: 添加 Pydantic 验证器 `@field_validator('student_sql')` 或使用 `min_length=1`。

### MEDIUM - 代码质量

#### M-1: Config 类不是 Pydantic Settings
- **文件**: `backend/app/config.py:8-26`
- **描述**: `Settings` 是普通类，属性赋值在类体执行时（模块导入时）就完成了，无法进行类型验证。类型注释（如 `DB_HOST: str`）仅是注释，不会真正校验。
- **建议**: 对于 MVP 可接受。后续可改用 `pydantic-settings` 的 `BaseSettings`。

#### M-2: 数据库密码明文配置警告缺失
- **文件**: `backend/app/config.py:13`
- **描述**: `DB_PASSWORD` 默认值为空字符串，没有在应用启动时检查或警告。如果忘记配置 .env，应用会尝试用空密码连接数据库。
- **建议**: 在 `main.py` 的 lifespan 中检查关键配置，缺少时打印警告日志。

#### M-3: question_bank 使用全局可变状态
- **文件**: `backend/app/services/question_bank.py:8-9`
- **描述**: `_questions` 和 `_questions_by_id` 是模块级全局变量，在多处被直接修改。这使得测试需要手动注入数据，且并发场景下不安全。
- **建议**: 对于 MVP 可接受。后续可封装为类或使用 FastAPI 的 dependency injection。

#### M-4: ai_analyzer 全局 client 模式
- **文件**: `backend/app/services/ai_analyzer.py:7-15`
- **描述**: 同 M-3，全局可变 client。MVP 可接受，后续建议封装。

### LOW - 建议改进

#### L-1: CORS 配置过于宽松
- **文件**: `backend/app/main.py:27-31`
- **描述**: `allow_origins=["*"]` 允许任何来源访问。对于课堂内网使用可接受，但部署到公网时应限制。
- **建议**: 通过环境变量配置 `CORS_ORIGINS`，默认限制为 localhost。

#### L-2: 缺少 API 响应时间日志
- **描述**: 没有中间件记录 API 响应时间，不便于排查性能问题。
- **建议**: 添加简单的 middleware 记录慢请求（>3 秒）。

#### L-3: execute_sql 超时设置方式
- **文件**: `backend/app/services/sql_executor.py:57`
- **描述**: 每次执行都发送 `SET SESSION MAX_EXECUTION_TIME` SQL，增加一次额外的数据库往返。
- **建议**: 可在连接创建时统一设置，或在连接池配置中设置。

---

## 审查结论

| 严重级别 | 数量 | 状态 |
|---------|------|------|
| CRITICAL | 2 | C-1 已修复验证通过; C-2 白名单有效可接受 |
| HIGH | 2 | 建议修复 |
| MEDIUM | 4 | MVP 可接受，建议后续改进 |
| LOW | 3 | 建议改进 |

**C-1（SELECT INTO OUTFILE 安全漏洞）** 必须在发布前修复。修复非常简单（在 `validate_sql` 中增加 `INTO OUTFILE`/`INTO DUMPFILE` 检测），建议立即处理。

代码整体结构清晰，模块划分合理，符合 PRD 要求。核心功能（练习流程、SQL 执行、AI 集成、降级处理）实现完整。安全沙箱覆盖了绝大多数危险操作，仅 SELECT INTO OUTFILE 这一边缘情况需要补充。
