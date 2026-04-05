# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

SQL-AIXUE 是面向大学数据库课程初学者的 SQL 交互练习网页平台。学生无需登录即可在真实 MySQL 环境中练习 SQL 查询，系统自动验证答案正误，并在答错时提供 AI 驱动的中文错误讲解。课堂演示/作业场景。

## 技术栈

- **后端**：FastAPI + asyncmy（异步 MySQL）+ sqlparse（SQL 安全检查）
- **前端**：纯 HTML/JS/CSS + CodeMirror 6（CDN，SQL 语法高亮）
- **数据库**：MySQL 8.0+，预置学生-课程-成绩教学模型
- **AI 服务**：OpenRouter API（兼容 OpenAI SDK），默认 DeepSeek V3
- **包管理**：uv

## 项目结构

```
backend/
├── pyproject.toml                # 依赖：fastapi, asyncmy, sqlparse, openai, python-dotenv
├── .env.example                  # 环境变量模板（DB_*, OPENROUTER_*)
├── app/
│   ├── main.py                   # FastAPI 入口（lifespan, CORS, 静态文件挂载 frontend/）
│   ├── config.py                 # Settings 类，从 .env 加载配置
│   ├── models.py                 # Pydantic 请求/响应模型
│   ├── routers/practice.py       # 5 个 API 端点（start/submit/skip/summary/table-schema）
│   ├── services/
│   │   ├── database.py           # asyncmy 连接池（create_pool/close_pool）
│   │   ├── sql_executor.py       # SQL 安全沙箱 + 执行 + 结果集对比
│   │   ├── question_bank.py      # 题库 JSON 加载和随机抽题（3简单+2中等）
│   │   └── ai_analyzer.py        # OpenRouter AI 分析（错误讲解/语法解释/学习建议）
│   └── data/
│       ├── questions.json        # 15 道题（9 easy + 6 medium）
│       └── init_db.sql           # MySQL 建表 + 教学数据
└── tests/                        # pytest 测试（49 用例）

frontend/
├── index.html                    # 三区结构：开始页/练习页/总结页
├── css/style.css
└── js/
    ├── app.js                    # 练习流程控制（逐题/重试/跳过/总结）
    ├── api.js                    # 后端 API 调用封装
    └── editor.js                 # CodeMirror 6 初始化
```

## 常用命令

```bash
# 安装依赖
cd backend && uv sync --no-install-project

# 初始化数据库（需 MySQL root）
mysql -u root -p < backend/app/data/init_db.sql

# 启动开发服务器（前端通过 FastAPI 静态文件挂载）
cd backend && uv run python -m uvicorn app.main:app --reload

# 运行测试
cd backend && uv run python -m pytest tests/ -v

# 访问应用
# http://localhost:8000
```

## API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/practice/start` | 开始练习，随机抽 5 题 |
| POST | `/api/practice/submit` | 提交 SQL 答案，返回验证结果 |
| POST | `/api/practice/skip` | 跳过当前题 |
| POST | `/api/practice/summary` | 获取总结和 AI 学习建议 |
| GET | `/api/practice/table-schema/{name}` | 获取表结构和示例数据 |

## 安全机制

- SQL 沙箱：sqlparse 解析语句类型，仅允许 SELECT；拦截 DROP/DELETE/INSERT/UPDATE/INTO OUTFILE/INTO DUMPFILE 等
- 执行超时：5 秒 MAX_EXECUTION_TIME + asyncio.wait_for 兜底
- API Key：通过 `.env` 环境变量管理，不硬编码

## 参考资料

- `docs/数据库管理与应用--实验手册（更新版）/` — 教学实验手册，题目设计参考
- `rpiv/archive/` — RPIV 过程文档归档（PRD、计划、审查报告等）
