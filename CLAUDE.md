# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

SQL-AIXUE 是面向大学数据库课程初学者的 SQL 交互练习网页平台。学生在真实 MySQL 环境中练习 SQL 查询,系统自动验证答案正误,并在答错时提供 AI 驱动的中文错误讲解。支持游客匿名练习与登录态双模式:登录态下自动记录每位学生的做题轨迹,老师通过单管理员账号管理班级名单和查看学情看板。

## 技术栈

- **后端**: FastAPI + asyncmy(异步 MySQL) + sqlparse(SQL 安全检查) + bcrypt(密码哈希) + python-jose(JWT)
- **前端**: 纯 HTML/JS/CSS + CodeMirror 6(CDN, SQL 语法高亮), hash 路由 + 多视图 SPA
- **数据库**: MySQL 8.0+,预置学生-课程-成绩教学模型,用户账号/班级/练习记录使用版本化迁移
- **AI 服务**: DeepSeek 直连(api.deepseek.com,见 memory project_ai_config)
- **包管理**: uv

## 项目结构

```
backend/
├── pyproject.toml                # fastapi, asyncmy, sqlparse, openai, bcrypt, python-jose, python-multipart
├── .env.example                  # DB_*, DEEPSEEK_*, JWT_SECRET, ADMIN_*
├── startup.py                    # 幂等迁移运行器(schema_migrations 元表)
├── app/
│   ├── main.py                   # FastAPI 入口(lifespan, seed_admin, 4 个 router)
│   ├── config.py                 # Settings(含 JWT/ADMIN 配置)
│   ├── models.py                 # Pydantic 模型(认证/班级/学生/会话/错题本)
│   ├── deps.py                   # 依赖注入(get_optional_user / require_student / require_admin)
│   ├── routers/
│   │   ├── practice.py           # 练习 API,已支持登录态自动落库
│   │   ├── auth.py               # 注册/登录/登出/改密/me/public-classes
│   │   ├── me.py                 # 学生个人中心(历次练习/会话详情/错题本)
│   │   └── admin.py              # 管理员后台(班级 CRUD/学生 CRUD/CSV 导入/学情看板)
│   ├── services/
│   │   ├── database.py           # asyncmy 连接池 + transaction 上下文
│   │   ├── sql_executor.py       # SQL 沙箱 + 执行 + 结果对比
│   │   ├── question_bank.py      # 题库加载与随机抽题
│   │   ├── ai_analyzer.py        # DeepSeek AI 分析
│   │   ├── password.py           # bcrypt 哈希/验证(72 字节限制)
│   │   ├── auth.py               # JWT 签发/解析 + OAuth2 scheme
│   │   ├── admin_seed.py         # 启动时幂等创建 admin 账号
│   │   ├── csv_import.py         # CSV 学生名单解析(多编码兜底)
│   │   └── user_stats.py         # 会话结束后预聚合 users 统计字段
│   └── data/
│       ├── questions.json        # 题库
│       ├── init_db.sql           # 原 DDL(仅保留作参考,实际走 migrations/)
│       └── migrations/
│           ├── 001_initial.sql   # student/course/sc + 教学数据(INSERT IGNORE)
│           └── 002_user_accounts.sql  # classes/users/practice_session/question_attempt
└── tests/                        # pytest 测试

frontend/
├── index.html                    # 多 section SPA(home/login/register/change-password/me/admin-*/practice/summary)
├── css/style.css                 # 含导航栏/表单/tab/admin 表格样式
└── js/
    ├── app.js                    # hash 路由 + 视图控制器 + 导航守卫
    ├── api.js                    # 统一 fetch 封装(自动带 Authorization,401 清 token)
    ├── auth.js                   # token/user 持久化 + JWT exp 校验
    ├── editor.js                 # CodeMirror 6 初始化
    └── views/
        ├── practice.js           # 练习流程(逐题/重试/跳过/总结,从 app.js 抽离)
        ├── login.js
        ├── register.js           # 含班级下拉(apiPublicClasses)
        ├── change-password.js    # 强制改密 + 自助改密共用
        ├── me.js                 # 学生个人中心(三 tab: 练习历史/错题本/改密)
        └── admin.js              # 管理员后台(班级列表/学生看板/CSV/学生详情)
```

## 常用命令

```bash
# 安装依赖
cd backend && uv sync --no-install-project

# 运行迁移(幂等,自动扫描 migrations/ 目录按文件名顺序应用)
cd backend && uv run python startup.py

# 启动开发服务器(前端通过 FastAPI 静态文件挂载)
# 端口 8004 由 Port Manager 统一分配,见 D:/CODE/OS/tools/port-manager/ports.yaml
cd backend && uv run python -m uvicorn app.main:app --reload --port 8004

# 运行测试
cd backend && uv run python -m pytest tests/ -v

# 访问应用
# http://localhost:8004 或 http://sql-aixue.local(需先 port-manager sync)
```

### 账号体系

- **管理员**: 启动时从 `ADMIN_USERNAME` + `ADMIN_DEFAULT_PASSWORD` 环境变量幂等创建,首次登录强制改密
- **学生**: 通过老师 CSV 导入(密码默认为学号,`must_change_password=1`),或自主用学号+班级+密码注册
- **JWT**: `exp` 设为次日 UTC 00:00,`token_invalidate_at` 字段支持重置密码/停用/登出立即失效
- **游客**: 原匿名练习流程 100% 保留,`get_optional_user` 允许 practice 端点无 token 访问

## API 端点

### 练习(支持匿名/登录双模式)

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/practice/start` | 开始练习,随机抽 5 题 |
| POST | `/api/practice/submit` | 提交 SQL 答案,返回验证结果 |
| POST | `/api/practice/skip` | 跳过当前题 |
| POST | `/api/practice/summary` | 获取总结和 AI 学习建议(登录态时落库) |
| GET | `/api/tables/{name}/schema` | 获取表结构和示例数据 |

### 认证

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/auth/register` | 学生自主注册 |
| POST | `/api/auth/login` | 登录(学号或管理员用户名) |
| POST | `/api/auth/change-password` | 修改密码 |
| POST | `/api/auth/logout` | 登出(更新 token_invalidate_at) |
| GET | `/api/auth/me` | 获取当前用户信息 |
| GET | `/api/auth/public-classes` | 公开班级列表(注册页下拉用) |

### 学生个人中心(require_student)

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/me/sessions` | 历次练习分页 |
| GET | `/api/me/sessions/{id}` | 单次会话详情(owner 校验) |
| GET | `/api/me/wrong-questions` | 动态错题本(CTE + ROW_NUMBER) |

### 管理员后台(require_admin)

| 方法 | 路径 | 说明 |
|------|------|------|
| GET/POST/PATCH/DELETE | `/api/admin/classes[/{id}]` | 班级 CRUD(班级 id=1 "未知班"保护) |
| GET | `/api/admin/classes/{id}/students` | 班级学情看板(sort/order/search) |
| POST | `/api/admin/classes/{id}/import-csv` | CSV 批量导入学生 |
| POST | `/api/admin/classes/{id}/students` | 单个添加学生 |
| PATCH | `/api/admin/students/{sno}` | 更新学生(转班/停用/改名) |
| POST | `/api/admin/students/{sno}/reset-password` | 重置密码为学号 |
| GET | `/api/admin/students/{sno}` | 学生详情 |
| GET | `/api/admin/students/{sno}/sessions` | 学生练习历史 |
| GET | `/api/admin/sessions/{id}/attempts` | 任意会话详情(管理员无 owner 限制) |

## 安全机制

- SQL 沙箱：sqlparse 解析语句类型，仅允许 SELECT；拦截 DROP/DELETE/INSERT/UPDATE/INTO OUTFILE/INTO DUMPFILE 等
- 执行超时：5 秒 MAX_EXECUTION_TIME + asyncio.wait_for 兜底
- API Key：通过 `.env` 环境变量管理，不硬编码

## 参考资料

- `docs/数据库管理与应用--实验手册（更新版）/` — 教学实验手册，题目设计参考
- `rpiv/archive/` — RPIV 过程文档归档（PRD、计划、审查报告等）
