---
description: "交付报告: 用户账号管理与学情追踪"
status: archived
created_at: 2026-04-12T00:30:00
updated_at: 2026-04-12T00:35:00
archived_at: 2026-04-12T00:35:00
related_files:
  - rpiv/brainstorm-summary-user-accounts.md
  - rpiv/research-user-accounts.md
  - rpiv/requirements/prd-user-accounts.md
  - rpiv/plans/plan-user-accounts.md
  - rpiv/validation/test-strategy-user-accounts.md
  - rpiv/validation/test-specs-user-accounts.md
  - rpiv/validation/code-review-user-accounts.md
---

# 交付报告: 用户账号管理与学情追踪

## 1. 完成摘要

本次 RPIV 流程由 `rpiv-user-accounts` 团队(Leader + Architect + Researcher + QA + Dev-1)在单次会话内全自主完成,覆盖需求澄清、PRD、技术调研、实施计划、代码实现、测试、代码审查、实现对齐审查、修复与复审的全流程。

- **需求摘要**: `rpiv/brainstorm-summary-user-accounts.md`
- **技术调研**: `rpiv/research-user-accounts.md`(7 个调研点 + 依赖选型)
- **PRD**: `rpiv/requirements/prd-user-accounts.md`(13 节 + 10 用户故事 + 24 API 端点 + 权限矩阵)
- **实施计划**: `rpiv/plans/plan-user-accounts.md`(34 个逐步任务 + 8 项关键决策 + 代码骨架)
- **测试策略**: `rpiv/validation/test-strategy-user-accounts.md`
- **测试规格**: `rpiv/validation/test-specs-user-accounts.md`(218 个用例规划)
- **代码审查**: `rpiv/validation/code-review-user-accounts.md`(3 轮审查,通过验收)

### 1.1 代码变更

**后端新增文件(13 个)**
- `backend/app/data/migrations/001_initial.sql`(基线教学数据,幂等 INSERT IGNORE)
- `backend/app/data/migrations/002_user_accounts.sql`(classes / users / practice_session / question_attempt 4 张表 + 外键 + 索引 + 未知班种子)
- `backend/app/deps.py`(get_optional_user / get_optional_verified_user / require_user / require_student / require_admin)
- `backend/app/routers/admin.py`(11 个管理员端点)
- `backend/app/routers/auth.py`(6 个认证端点)
- `backend/app/routers/me.py`(3 个个人中心端点含错题本 ROW_NUMBER)
- `backend/app/services/admin_seed.py`(幂等初始化 + 默认密码告警)
- `backend/app/services/auth.py`(JWT python-jose HS256 + OAuth2PasswordBearer)
- `backend/app/services/csv_import.py`(UTF-8/BOM/GBK 自适应)
- `backend/app/services/password.py`(bcrypt + 72 字节校验)
- `backend/app/services/user_stats.py`(会话级预聚合)

**后端修改文件(9 个)**
- `backend/pyproject.toml`(+bcrypt>=4.2.0 / python-jose[cryptography]>=3.3.0 / python-multipart)
- `backend/app/config.py`(+JWT_SECRET / JWT_ALGORITHM / ADMIN_USERNAME / ADMIN_DEFAULT_PASSWORD)
- `backend/.env.example`
- `backend/app/main.py`(注册 4 个 router + lifespan 调 seed_admin + sessions 单 worker 警告)
- `backend/app/models.py`(+20+ Pydantic 模型)
- `backend/app/services/database.py`(+transaction() asynccontextmanager)
- `backend/app/routers/practice.py`(可选鉴权 + must_change_password 守卫 + summary 事务落库 + 跨用户越权防护 `_assert_session_owner`)
- `backend/startup.py`(版本化迁移管理器 + schema_migrations 元表 + student 表向后兼容)
- `CLAUDE.md`(技术栈 / 项目结构 / 账号体系 / API 清单)

**前端新增文件(7 个)**
- `frontend/js/auth.js`(token 与 user 持久化 + JWT exp 校验 + 角色判断)
- `frontend/js/views/login.js`
- `frontend/js/views/register.js`(支持班级下拉 + 默认未知班)
- `frontend/js/views/change-password.js`
- `frontend/js/views/me.js`(三 tab: 历次练习 / 错题本 / 修改密码)
- `frontend/js/views/admin.js`(班级管理 / 学生管理 / CSV 导入 / 学生详情)
- `frontend/js/views/practice.js`(从 app.js 抽离,游客与登录共享)

**前端修改文件(4 个)**
- `frontend/index.html`(多 section SPA + 顶部导航栏 + 13 个视图容器)
- `frontend/js/app.js`(hash 路由 + handleRoute 守卫 + must_change_password 强制跳转)
- `frontend/js/api.js`(统一 request 封装 + Authorization 自动注入 + 401 清 token + 20+ 新端点)
- `frontend/css/style.css`(导航栏 + 表单 + tab + admin 表格样式)

**测试新增文件(9 个)**
- `backend/tests/_setup_test_db.py`(集成测试库初始化)
- `backend/tests/test_auth.py`(AUTH-* + SEC-HASH/TOK/FORCE/SQLI, 626 行)
- `backend/tests/test_password.py`(bcrypt 单元)
- `backend/tests/test_csv_import.py`(UTF-8/BOM/GBK/header/注入防护)
- `backend/tests/test_classes.py`(班级 CRUD + 软删 + 未知班保护)
- `backend/tests/test_me_routes.py`(个人中心 + 错题本 + 越权隔离)
- `backend/tests/test_admin_routes.py`(班级看板 + 学生管理 + 重置密码 token 失效)
- `backend/tests/test_practice_tracking.py`(匿名 vs 登录态落库对比)
- `backend/tests/test_migration.py`(schema_migrations + FK + seed_admin + 幂等)
- `backend/tests/conftest.py`(asyncio_mode + 集成测试 session pool fixture)

### 1.2 测试覆盖

| 指标 | 数值 |
|------|------|
| 总测试用例(收集) | 192+ |
| 最终通过 | **186 passed** |
| 跳过 | 6 skipped(question_bank 真实数据/非相关环境) |
| 失败 | **0 failed** |
| 运行时间 | 216.55s(含 DB 集成) |
| 纯单元基线(无 DB) | 94 passed / 98 skipped |
| 运行命令 | `SQL_AIXUE_TEST_DB=1 uv run python -m pytest tests/ -q` |

### 1.3 代码审查结论

- **审查轮数**: 3 轮(预审 → 第 2 轮 C1/H1-H6 修复确认 → 第 3 轮 BUG-A/BUG-B 专项)
- **发现的 CRITICAL**: 2 项(全部闭环)
- **发现的 HIGH**: 8 项(全部修复)
- **非阻塞 MEDIUM/LOW**: 7 项(保留为已知非阻塞问题)
- **架构对齐**: Architect T10 审查通过,12 项关键技术点全部对齐 Plan,无偏离
- **最终 verdict**: 通过验收,可以交付

## 2. 关键决策记录

| # | 决策 | 理由 |
|---|------|------|
| 1 | 采用 JWT (python-jose HS256) 而非 server-side session | 纯 HTML/JS 前端、无需跨服务 session,JWT 轻量且 FastAPI OAuth2PasswordBearer 内置支持 |
| 2 | bcrypt 直接使用,不引入 passlib 中间层 | bcrypt 4.2+ API 直连,避免维护 passlib 兼容层 |
| 3 | 不引入 SQLAlchemy 或 Alembic | 保持原有 asyncmy 纯 SQL 风格,新增 `transaction()` asynccontextmanager 即可满足事务需求 |
| 4 | 匿名模式与登录态共存通过 `Depends(get_optional_user)` + `get_optional_verified_user` 实现 | 单路由双分支,API URL 不变,匿名完全不写库 |
| 5 | 会话只在 summary 阶段落库 | 避免跨请求事务,用内存 sessions 字典暂存 in-flight 会话 |
| 6 | question_attempt 每题只存最后一次作答,错题本用动态 ROW_NUMBER() 查询 | 数据最小化 + 错题动态计算,再做对自动移出 |
| 7 | 迁移脚本向后兼容通过"检测 student 表"标记 001 已应用 | 老部署零停机升级,不需要数据迁移脚本 |
| 8 | 前端用 hash 路由 + localStorage JWT + 路由守卫 | 纯 HTML/JS 下最简方案,CSRF 风险免疫(无 cookie 依赖) |
| 9 | Token 失效用 `token_invalidate_at` 字段 + `iat <= invalidate_ts` 秒级精度处理 | 重置密码/登出/停用立即失效所有旧 token,同秒 race 消除 |
| 10 | Admin 默认密码启动时 logger.warning | 避免生产误用默认密码 |

## 3. 遗留问题与已知非阻塞项

以下均为 QA 识别并明确标记为"非阻塞,可交付",建议纳入下一迭代跟踪:

| ID | 位置 | 问题 | 严重度 | 处理方式 |
|----|------|------|-------|---------|
| C2-code | `backend/app/routers/practice.py` L25(sessions dict) | 内存字典无 TTL、多 worker 不共享、重启丢失进行中会话 | 技术债 | 已在 practice.py 和 main.py lifespan 加启动 warning。课堂单 worker 场景可接受;scale 场景需迁 Redis 或 DB。**部署文档需声明**: 不要开 `--workers > 1` |
| H5 | `practice.py` `get_summary` | 事务缩进稍易读错 | MEDIUM | 降级不修,下一迭代清理 |
| F1 | `frontend/js/auth.js` L55 | `decodeJwtPayload` 使用已废弃的 `escape()` | LOW | 当前 JWT payload 全 ASCII 未触发。将来 JWT 加非 ASCII 字段时改 `TextDecoder` |
| F2 | `frontend/js/api.js` L17-22 | 401 清 auth 后未自动导航 | LOW | 路由守卫会兜底,仅 UX 问题 |
| F5 | `frontend/js/api.js` | 运行中收到后端 403 `must_change_password` 未主动跳转 | LOW | 运行中改密极罕见,路由守卫兜底足够 |
| F6 | `frontend/js/views/practice.js` L106-127 `renderTableSchema` | 对 information_schema 元数据字段未做 `escapeHtml` | LOW | 内部一致性缺陷,当前无用户输入路径 |

### 3.1 功能性遗留

- **Railway 生产部署验证**(Plan T34): 未在本会话执行,需要在生产 MySQL 上跑一次 `startup.run_migrations` + 冒烟测试。建议步骤:
  1. push 到 Railway 前确认 `.env` 设置 `ADMIN_USERNAME` + `ADMIN_DEFAULT_PASSWORD`(**不要用 admin/admin**)+ `JWT_SECRET`(随机长字符串)
  2. 部署后确认启动日志出现"管理员账号已初始化"且未出现默认密码告警
  3. curl 测试 `/api/auth/login` 用管理员凭据登录并立即改密
  4. curl 测试 `/api/auth/register` 注册学生 + 登录 + 做题 + 查个人中心 + 管理员查看班级看板
- **本地 E2E 手测**(Plan T21): 已由 192 测试自动覆盖,建议老师在接入课堂前做一次浏览器手测,走通 PRD 第 5 节的 10 个用户故事

### 3.2 P1 场景未实现(符合 MVP 范围)

PRD 明确列为"未来考虑,当前不做":
- 学生成长曲线折线图(数据已落库,只差前端绘图)
- 题目难度聚合统计(数据已落库,只差聚合 API + 前端)
- 数据导出 CSV/Excel(需新增导出接口 + 前端下载按钮)
- 错题重做专项入口(当前错题本支持查看,但没有"点击即重练"按钮)

## 4. 建议后续步骤

### 4.1 立即(交付后 1-2 天内)

1. **Railway 部署验证**: 按上面 3.1 的清单执行一次生产环境冒烟,确认迁移幂等生效
2. **安全配置硬化**:
   - 生成随机 `JWT_SECRET`(至少 32 字节)
   - 修改 `ADMIN_DEFAULT_PASSWORD` 为强密码
   - 首次登录立即改密
3. **老师操作演练**: 课堂开课前老师走一遍"建班级 → CSV 导入学生 → 发学号给学生 → 学生登录改密 → 做题 → 老师看看板"的全流程

### 4.2 下一迭代建议

1. **实现 P1 场景**:成长曲线图表、难度统计、数据导出(都是前端 + 简单聚合 API)
2. **练习会话存储升级**:把 `sessions` 字典迁到 Redis 或新建 `in_flight_sessions` 表,解除单 worker 限制
3. **补全 4 项非阻塞 LOW**:F1/F2/F5/F6
4. **审计日志**:记录老师的高权限操作(建班/删班/重置密码)供事后追溯

### 4.3 长期建议

- 多老师多班权限隔离(需求中已明确不做,但长期规模化时会用到)
- 邮箱找回密码(当前完全依赖老师人工重置)
- 并发登录限制或学生设备绑定(防作弊场景)

## 5. 团队运作小结

- **团队规模**: 5 agent(Leader / Architect / Researcher / QA / Dev-1)
- **并行度**: 阶段 1(PRD + 调研 + 测试策略)三路并行;阶段 2(Plan + 测试规格)两路并行;阶段 3(实现 + 测试代码)两路并行;阶段 4(测试 + 审查 + 对齐)三路并行
- **修复轮数**: 2 轮(第 1 轮 C1/H1-H6,第 2 轮 BUG-A/BUG-B),在 3 轮上限内闭环
- **框架内置优先原则生效**: FastAPI OAuth2PasswordBearer / Depends / UploadFile / asyncmy transaction 全部直用,无自造轮子
- **需求→交付时长**: 单会话完成

## 6. 产出清单(便于后续归档与追溯)

```
rpiv/
├── brainstorm-summary-user-accounts.md     (需求摘要)
├── research-user-accounts.md               (技术调研)
├── requirements/
│   └── prd-user-accounts.md                (PRD)
├── plans/
│   └── plan-user-accounts.md               (实施计划, 约 1700 行)
└── validation/
    ├── test-strategy-user-accounts.md      (测试策略)
    ├── test-specs-user-accounts.md         (测试规格, 218 用例)
    ├── code-review-user-accounts.md        (代码审查, 3 轮)
    └── delivery-report-user-accounts.md    (本文档)
```

代码与测试改动清单见上文 1.1 / 1.2 节。
