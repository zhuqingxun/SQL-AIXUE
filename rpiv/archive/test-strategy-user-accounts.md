---
description: "测试策略: 用户账号管理与学情追踪"
status: archived
created_at: 2026-04-11T23:30:00
updated_at: 2026-04-12T00:35:00
archived_at: 2026-04-12T00:35:00
---

# 测试策略: 用户账号管理与学情追踪

## 1. 背景与目标

本次迭代在现有匿名练习平台上引入用户账号体系(学生/管理员)、班级管理、学情追踪与错题本,并保留匿名模式共存。本策略确保:

- P0 场景 100% 功能正确
- 认证与授权无绕过漏洞(CRITICAL)
- 现有 49 个测试用例 0 回归
- 数据库迁移幂等、可回滚
- 匿名模式完全不写库

## 2. 测试层次与分工

### 2.1 单元测试(pytest, 不依赖 MySQL)

纯函数/类级测试,继承现有 `backend/tests/` 风格(pytest 类组织、中文 docstring、编号用例)。

| 模块 | 覆盖对象 | 示例用例前缀 |
|------|---------|------------|
| 密码哈希 | `bcrypt`/`argon2` 哈希、校验、盐值处理、常量时间比对 | AUTH-HASH-* |
| Token 签发/校验 | JWT/session token 签名、过期、非法篡改、负载解析 | AUTH-TOKEN-* |
| 权限装饰器 | `require_student` / `require_admin` 依赖注入,未登录/角色错/token 过期分支 | AUTH-GUARD-* |
| CSV 解析器 | UTF-8/GBK、BOM、行尾、畸形行、重复学号、必填校验 | CSV-* |
| 错题本聚合 | 动态计算"最近一次错且未改正"的纯业务函数 | WRONG-* |
| 学情统计函数 | 正确率/总做题数/最近活跃时间聚合逻辑 | STAT-* |
| SQL 沙箱回归 | 现有 `validate_sql` 全部用例必须 0 回归(SEC-01 ~ SEC-XX) | SEC-* |

### 2.2 集成测试(pytest + httpx.AsyncClient + 测试 MySQL)

端到端 API 调用,使用 `ASGITransport` 直连 FastAPI app。

- **数据库策略**:
  - 使用独立测试库(如 `sql_aixue_test`),通过 env 切换,fixture 自动建表/清表
  - 每个测试用例用事务回滚或 truncate 保证隔离
  - `mock_db_pool` fixture 可用于纯 mock 测试,但核心鉴权路径必须走真实库
- **覆盖范围**:
  - 认证 API: 注册、登录、改密、登出、首次强制改密拦截
  - 班级管理 API: CRUD、CSV 导入、重置密码、移动学生
  - 学生个人 API: 历次练习、错题本、修改资料
  - 老师后台 API: 班级看板、学生详情、(P1) 数据导出
  - practice API 接入 `user_id` 后的登录态/匿名态双路径
  - 现有 `/api/practice/*` 在匿名模式下完全不写 `sessions`/`attempts` 表

### 2.3 E2E 测试(可选,手动)

- 使用 `webapp-testing` skill 或手动浏览器验证关键用户旅程
- 非强制,作为上线前 Smoke Test
- 核心路径: 注册 → 首次改密 → 做题 → 查错题本;管理员登录 → 建班 → CSV 导入 → 查班级看板 → 查学生详情

## 3. 测试范围

### 3.1 必测范围(P0)

| 模块 | 必测要点 |
|------|---------|
| 后端认证 API | 注册(含唯一性/默认未知班)、登录(正确/错误/不存在)、改密、登出、首次强制改密拦截 |
| 班级管理 API | CRUD(含软删除)、CSV 导入(含重复处理/编码/畸形)、重置密码、移动学生 |
| 学生个人 API | 历次练习(倒序/分页)、错题本动态计算、修改密码 |
| 老师后台 API | 班级看板汇总、学生详情流水、会话展开(SQL 原文+AI 解析) |
| practice 流程接入 | 登录态必须写 `user_id`,匿名态必须不写任何学情数据 |
| 数据库迁移 | 幂等性(重复执行不报错/不破坏数据),回滚脚本正确 |
| 匿名模式共存 | 匿名会话完全不出现在老师后台,不消耗学生表空间 |

### 3.2 可测范围(P1,尽力覆盖)

- 成长曲线数据聚合函数
- 题目难度统计聚合函数
- 数据导出(CSV/Excel)格式正确性

### 3.3 不测范围(本迭代明确不做)

- 邮箱/短信找回流程
- 并发登录限制
- 设备/IP 追踪
- 排行榜/徽章
- 多老师权限隔离(代码层只预留接口)
- 未完成会话恢复

## 4. 测试工具与环境

| 类别 | 工具 |
|------|------|
| 测试框架 | `pytest`, `pytest-asyncio` |
| HTTP 客户端 | `httpx.AsyncClient` + `ASGITransport`(现有风格) |
| Mock | `unittest.mock.AsyncMock`/`MagicMock`(现有 `conftest.py` 已用) |
| 数据库 | 独立测试库 `sql_aixue_test`(优先),关键路径禁用全 mock |
| 包管理 | `uv run python -m pytest tests/ -v` |
| CI 环境 | 现有 `test_api.py` 使用 `pytestmark = pytest.mark.skipif` 跳过无库环境,新集成测试沿用同机制 |

### 4.1 新增 fixture 需求(供 Dev 实现参考)

- `test_db_pool`: 指向测试库的真实连接池,自动建表/清表
- `admin_user` / `student_user` / `student_need_change_pwd`: 预置三类测试用户
- `admin_token` / `student_token` / `expired_token` / `tampered_token`: 预签发 token
- `seeded_class`: 已导入 5 个学生的测试班级
- `anonymous_client` / `authed_client(token)`: 预配置请求客户端

## 5. 覆盖目标

- **P0 场景**: 功能覆盖 100%,分支覆盖 ≥ 80%
- **安全用例**: 认证绕过/越权/注入/哈希正确性 100% 覆盖
- **回归**: 现有 49 个测试用例必须 0 失败
- **总用例数预估**: 新增单元测试 ~40 例 + 集成测试 ~60 例 = ~100 例

## 6. 关键风险点(必须用测试覆盖)

所有条目一旦发现问题,审查环节标注 CRITICAL:

| # | 风险 | 测试对策 |
|---|------|---------|
| R1 | **认证绕过**: 未登录直接访问受保护接口(如 `/api/student/me`)应 401 | 构造无 token/空 token/乱码 token 请求每个受保护端点 |
| R2 | **越权访问**: 学生 A 读学生 B 数据、学生访问 `/api/admin/*` | 用 `student_a_token` 访问 B 的 session_id 应 403;用学生 token 调管理员接口应 403 |
| R3 | **SQL 注入**: 登录表单/CSV 导入/搜索框的参数 | 注入 payload(`'; DROP TABLE students; --`),断言结果正常且无副作用 |
| R4 | **密码哈希正确性**: 数据库不存明文,盐值每次不同,验证用常量时间 | 查询 `users` 表 `password_hash` 字段应以 `$2b$` / `$argon2` 等前缀开头,明文密码不命中;同一密码哈希两次结果应不同 |
| R5 | **首次强制改密绕过**: 用首次登录 token 调任何非改密接口应拦截 | 预置 `must_change_password=true` 用户,token 调用 `/api/practice/start` 等应 403 |
| R6 | **Session/Token 伪造**: 修改 token 负载、伪造签名 | 手动构造带错误签名的 JWT,断言 401 |
| R7 | **Session 过期**: 当日 24:00 后 token 失效 | mock 系统时间或直接用过期 timestamp 的 token,断言 401 |
| R8 | **匿名模式数据泄漏**: 匿名会话不得写入 `sessions`/`attempts` | 匿名模式完整做一轮,查库确认相关表无新增行,老师后台查询不命中 |
| R9 | **CSRF**: 跨站请求伪造风险 | 评估是否使用 `SameSite=Strict` cookie 或 Authorization header;若走 header 则记录免测 |
| R10 | **密码爆破**: 登录接口无限流 | 审查是否有 rate limit(建议而非强制),若无则在 code-review 标注 HIGH |
| R11 | **日志泄漏**: 密码/token 出现在服务端日志 | grep 测试:mock logger,断言不出现明文密码字符串 |
| R12 | **迁移脚本破坏**: 重复执行迁移导致数据丢失 | 连续执行迁移 2 次,断言表结构和数据一致 |
| R13 | **CSV 注入**: CSV 字段含 `=1+1` 被 Excel 解析为公式 | 导出 CSV 时必须转义或加前缀 `'` |
| R14 | **外键完整性**: 删除班级后学生归属 | 软删除而非硬删除,历史数据保留 |

## 7. 退出标准

所有条件必须同时满足:

- [x] 单元测试 + 集成测试 100% 通过(`uv run python -m pytest tests/ -v` 退出码 0)
- [x] 现有 49 个测试用例 0 回归
- [x] P0 场景用例全部通过
- [x] 所有"关键风险点"(R1~R14)有对应测试用例
- [x] `code-review-user-accounts.md` 审查完成,无 `severity: critical` 或 `severity: high` 问题
- [x] 测试覆盖率报告中新增代码分支覆盖 ≥ 80%(可选,视 Plan 决定是否启用 coverage)
- [x] 数据库迁移脚本幂等性与回滚手动验证通过
- [x] 匿名模式 smoke test 手动验证通过

## 8. 风险与缓解

| 风险 | 缓解 |
|------|------|
| T5 测试规格晚于 T4 Plan 导致返工 | 策略本身独立于实现细节,用例层面待 PRD 完成后再展开 |
| 集成测试依赖 MySQL,CI 可能无库 | 保留现有 `pytest.mark.skipif` 跳过机制,本地/Railway 预发环境必须跑完整套件 |
| Dev 与 QA 并行可能接口命名不一致 | T7 编写前先 Read Plan 定义的 router 文件,必要时 SendMessage Dev 确认 |
| Railway 部署后真实库迁移失败 | 要求 Dev 在本地 Docker MySQL 上先跑迁移,再推 Railway |

## 9. 交付物清单

- `rpiv/validation/test-strategy-user-accounts.md` (本文,T3)
- `rpiv/validation/test-specs-user-accounts.md` (T5)
- `backend/tests/test_auth.py` (T7, 新)
- `backend/tests/test_classes.py` (T7, 新)
- `backend/tests/test_student_me.py` (T7, 新)
- `backend/tests/test_admin.py` (T7, 新)
- `backend/tests/test_practice_with_user.py` (T7, 新)
- `rpiv/validation/code-review-user-accounts.md` (T9)
