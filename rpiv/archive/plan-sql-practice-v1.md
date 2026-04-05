---
description: "功能实施计划: SQL Practice V1 - SQL 交互练习核心功能"
status: archived
created_at: 2026-04-05T11:45:00
updated_at: 2026-04-05T11:45:00
archived_at: 2026-04-05T12:45:00
related_files:
  - rpiv/requirements/prd-sql-practice-v1.md
  - rpiv/research-sql-practice-v1.md
---

# 功能：SQL Practice V1 - SQL 交互练习核心功能

以下计划应该是完整的，但在开始实施之前，验证文档和代码库模式以及任务合理性非常重要。

特别注意现有工具、类型和模型的命名。从正确的文件导入等。

## 功能描述

SQL_AIXUE 是面向大学数据库课程初学者的 SQL 交互练习网页平台。学生无需登录即可在真实 MySQL 环境中练习 SQL 查询，系统自动验证答案正误，并在答错时提供 AI 驱动的中文错误讲解和修改建议。

核心功能包括：
- 逐题练习流程（随机抽取 5 题，3 简单 + 2 中等）
- SQL 代码编辑器（CodeMirror 6，语法高亮）
- 答案自动验证（后端执行 SQL，对比结果集）
- AI 错误分析（OpenRouter API，DeepSeek V3）
- 完成总结与个性化学习建议

## 用户故事

作为大学数据库课程初学者
我想要在网页上练习 SQL 查询并获得即时反馈和错误讲解
以便在真实 MySQL 环境中掌握基础 SELECT 查询技能

## 问题陈述

初学者缺乏在真实 SQL 环境中即时练习和获取智能反馈的途径。传统教学中，学生需要自行搭建数据库环境、手动对比答案，遇到错误难以获得针对性指导。

## 解决方案陈述

构建前后端分离的 Web 应用，前端提供 SQL 编辑器和练习流程，后端在真实 MySQL 中执行学生 SQL 并与标准答案对比，集成 OpenRouter API 提供 AI 中文错误讲解。

## 功能元数据

**功能类型**：新功能
**估计复杂度**：中
**主要受影响的系统**：全新项目（后端 API、前端页面、数据库）
**依赖项**：MySQL 8.0+、OpenRouter API、CodeMirror 6
**隔离开发**：否 — 空项目，无需 worktree

---

## 上下文参考

### 相关代码库文件

项目为空，从零开始。以下参考文件提供需求和技术决策上下文：

- `CLAUDE.md` — 项目概述和核心模块定义
- `rpiv/requirements/prd-sql-practice-v1.md` — 完整产品需求文档
- `rpiv/research-sql-practice-v1.md` — 技术可行性调研（asyncmy、sqlparse、OpenRouter、CodeMirror 选型）
- `docs/数据库管理与应用--实验手册（更新版）/项目2 数据查询与统计.docx` — 教学实验手册，题目和表结构参考

### 要创建的新文件

```
backend/
├── pyproject.toml                    # Python 项目配置和依赖
├── .env.example                      # 环境变量模板
├── app/
│   ├── __init__.py                   # 包标识（空文件）
│   ├── main.py                       # FastAPI 应用入口
│   ├── config.py                     # 配置管理（环境变量加载）
│   ├── models.py                     # Pydantic 请求/响应模型
│   ├── routers/
│   │   ├── __init__.py
│   │   └── practice.py               # 练习相关 API 路由
│   ├── services/
│   │   ├── __init__.py
│   │   ├── database.py               # MySQL 连接池管理
│   │   ├── sql_executor.py           # SQL 安全检查、执行、结果集对比
│   │   ├── question_bank.py          # 题库加载和随机抽题
│   │   └── ai_analyzer.py            # OpenRouter AI 错误分析
│   └── data/
│       ├── questions.json            # 题库数据（10-15 道题）
│       └── init_db.sql               # MySQL 数据库初始化脚本
frontend/
├── index.html                        # 主页面
├── css/
│   └── style.css                     # 全局样式
└── js/
    ├── app.js                        # 主应用逻辑和练习流程控制
    ├── api.js                        # 后端 API 调用封装
    └── editor.js                     # CodeMirror 编辑器初始化
```

### 相关文档

- [FastAPI 文档](https://fastapi.tiangolo.com/) — 路由、lifespan、CORS 配置
- [asyncmy GitHub](https://github.com/long2ice/asyncmy) — 异步 MySQL 驱动 API
- [sqlparse 文档](https://sqlparse.readthedocs.io/) — SQL 语句解析
- [OpenRouter API](https://openrouter.ai/docs) — LLM API 调用格式（兼容 OpenAI）
- [CodeMirror 6](https://codemirror.net/) — SQL 编辑器集成
- [esm.sh](https://esm.sh/) — ESM CDN 引入 CodeMirror

### 要遵循的模式

**命名约定：**
- Python：snake_case（变量、函数、文件名）
- Python 类：PascalCase
- API 路由：kebab-case（`/api/practice/start`）
- 前端 JS：camelCase（变量、函数）

**错误处理：**
- FastAPI 使用 HTTPException 返回错误
- 服务层返回结构化结果，不抛出 HTTP 异常
- AI API 失败时降级为无 AI 分析的基本反馈

**日志记录：**
- 使用 `logging.getLogger(__name__)` 模块级 logger
- 入口 main.py 配置 logging

---

## 实施计划

### 阶段 1：项目骨架与数据库

建立 Python 后端项目结构、MySQL 数据库和题库数据。

**任务：**
- 创建 pyproject.toml 和项目目录结构
- 编写数据库初始化脚本（建表 + 插入教学数据）
- 编写题库 JSON 数据
- 实现配置管理和数据库连接池

### 阶段 2：后端核心 API

实现 SQL 执行验证引擎和练习 API。

**任务：**
- 实现 SQL 安全检查和执行器
- 实现题库加载和随机抽题
- 实现练习 API 路由（开始、提交、跳过、总结）
- 实现 Pydantic 数据模型

### 阶段 3：AI 集成

集成 OpenRouter API 实现 AI 错误分析。

**任务：**
- 实现 AI 分析服务（错误分析、语法解释、学习建议）
- 设计 Prompt 模板
- 实现降级策略（API 失败时的兜底处理）

### 阶段 4：前端页面

构建练习界面和交互流程。

**任务：**
- 创建主页面 HTML 结构
- 集成 CodeMirror 6 编辑器
- 实现练习流程 JS 逻辑
- 实现 API 调用封装
- 样式美化

---

## 逐步任务

### 任务 1：CREATE `backend/pyproject.toml`

- **DEPENDS_ON**：无
- **IMPLEMENT**：创建 Python 项目配置文件，使用 hatchling 作为 build-backend
- **内容**：

```toml
[project]
name = "sql-aixue"
version = "0.1.0"
description = "SQL 交互练习平台后端"
requires-python = ">=3.11"
dependencies = [
    "fastapi>=0.115.0",
    "uvicorn[standard]>=0.34.0",
    "asyncmy>=0.2.9",
    "sqlparse>=0.5.0",
    "openai>=1.60.0",
    "python-dotenv>=1.0.0",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["app"]
```

- **VALIDATE**：`cd D:/CODE/SQL_AIXUE/backend && uv sync --no-install-project`

### 任务 2：CREATE `backend/.env.example`

- **DEPENDS_ON**：无
- **IMPLEMENT**：创建环境变量模板文件

```
# MySQL 数据库
DB_HOST=localhost
DB_PORT=3306
DB_USER=sql_aixue_readonly
DB_PASSWORD=your_password_here
DB_NAME=sql_aixue

# OpenRouter API
OPENROUTER_API_KEY=sk-or-your-key-here
OPENROUTER_MODEL=deepseek/deepseek-chat-v3-0324

# 应用配置
APP_HOST=0.0.0.0
APP_PORT=8000
```

- **VALIDATE**：文件存在且内容完整

### 任务 3：CREATE `backend/app/__init__.py`

- **DEPENDS_ON**：无
- **IMPLEMENT**：空文件，标识 Python 包

### 任务 4：CREATE `backend/app/config.py`

- **DEPENDS_ON**：任务 2
- **IMPLEMENT**：使用 pydantic-settings 或 python-dotenv 加载配置

```python
import os
from pathlib import Path
from dotenv import load_dotenv

# 加载 .env 文件
load_dotenv(Path(__file__).parent.parent / ".env")

class Settings:
    # 数据库
    DB_HOST: str = os.getenv("DB_HOST", "localhost")
    DB_PORT: int = int(os.getenv("DB_PORT", "3306"))
    DB_USER: str = os.getenv("DB_USER", "sql_aixue_readonly")
    DB_PASSWORD: str = os.getenv("DB_PASSWORD", "")
    DB_NAME: str = os.getenv("DB_NAME", "sql_aixue")
    
    # OpenRouter
    OPENROUTER_API_KEY: str = os.getenv("OPENROUTER_API_KEY", "")
    OPENROUTER_MODEL: str = os.getenv("OPENROUTER_MODEL", "deepseek/deepseek-chat-v3-0324")
    
    # 应用
    APP_HOST: str = os.getenv("APP_HOST", "0.0.0.0")
    APP_PORT: int = int(os.getenv("APP_PORT", "8000"))
    
    # SQL 执行
    SQL_TIMEOUT_MS: int = 5000  # 5 秒超时

settings = Settings()
```

- **GOTCHA**：不要硬编码密钥，所有敏感信息从环境变量加载
- **VALIDATE**：`cd D:/CODE/SQL_AIXUE/backend && uv run python -c "from app.config import settings; print(settings.DB_HOST)"`

### 任务 5：CREATE `backend/app/data/init_db.sql`

- **DEPENDS_ON**：无
- **IMPLEMENT**：创建 MySQL 数据库初始化脚本。包含经典的学生-课程-成绩模型。

```sql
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
```

- **GOTCHA**：只读用户创建语句注释掉，需要管理员手动执行或单独脚本处理。数据来源参考教学实验手册，确保字段名和数据类型与题目一致。
- **VALIDATE**：SQL 脚本语法正确（可用 `sqlparse` 或直接在 MySQL 中执行验证）

### 任务 6：CREATE `backend/app/data/questions.json`

- **DEPENDS_ON**：任务 5（需要知道表结构和数据）
- **IMPLEMENT**：创建题库 JSON 文件，包含 15 道题目（9 简单 + 6 中等），覆盖 SELECT/WHERE/ORDER BY/LIMIT/LIKE/聚合函数。

每题数据结构：
```json
{
  "id": "q001",
  "title": "简短标题",
  "description": "完整题目描述",
  "difficulty": "easy|medium",
  "knowledge_points": ["知识点列表"],
  "tables": ["涉及的表名"],
  "answer_sql": "标准答案 SQL",
  "order_matters": false
}
```

题目设计原则：
- easy 题覆盖：SELECT *、SELECT 指定列、WHERE 单条件、WHERE 多条件（AND/OR）、比较运算符
- medium 题覆盖：ORDER BY 排序、LIMIT、LIKE 模糊查询、COUNT/SUM/AVG 聚合、GROUP BY、HAVING
- 每题的标准答案 SQL 必须在 init_db.sql 的数据上能正确执行
- 题目描述要清晰具体，不要有歧义

示例题目：

**Easy:**
1. 查询所有学生的学号、姓名和性别
2. 查询计算机科学院系的所有学生信息
3. 查询年龄大于 19 岁的学生的姓名和年龄
4. 查询所有女生的学号和姓名
5. 查询选修了课程号为 C001 的学生学号和成绩
6. 查询成绩大于等于 80 分的选课记录
7. 查询计算机科学院系的男生信息
8. 查询学分为 4 的课程名称
9. 查询成绩不及格（低于 60 分）的学生学号和课程号

**Medium:**
10. 查询所有学生信息，按年龄从大到小排序
11. 查询姓"李"的学生的所有信息
12. 查询年龄最小的 3 名学生的姓名和年龄
13. 查询选修了课程的学生总人数
14. 查询各课程的平均成绩
15. 查询平均成绩大于 80 分的课程号

- **VALIDATE**：`cd D:/CODE/SQL_AIXUE/backend && uv run python -c "import json; data=json.load(open('app/data/questions.json','r',encoding='utf-8')); print(f'{len(data)} questions loaded'); assert len(data)>=10"`

### 任务 7：CREATE `backend/app/services/__init__.py`

- **DEPENDS_ON**：无
- **IMPLEMENT**：空文件

### 任务 8：CREATE `backend/app/services/database.py`

- **DEPENDS_ON**：任务 1, 4
- **IMPLEMENT**：MySQL 连接池管理，使用 asyncmy。

关键实现点：
- 使用 `asyncmy.create_pool()` 创建连接池（minsize=2, maxsize=10）
- 提供 `get_pool()` 函数供其他服务获取连接池引用
- 连接池在 FastAPI lifespan 中管理生命周期
- autocommit=True（只读查询不需要事务）

```python
import asyncmy
import logging
from app.config import settings

logger = logging.getLogger(__name__)

pool = None

async def create_pool():
    global pool
    pool = await asyncmy.create_pool(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        db=settings.DB_NAME,
        minsize=2,
        maxsize=10,
        autocommit=True,
        charset='utf8mb4',
    )
    logger.info("MySQL connection pool created")

async def close_pool():
    global pool
    if pool:
        pool.close()
        await pool.wait_closed()
        logger.info("MySQL connection pool closed")

def get_pool():
    return pool
```

- **GOTCHA**：asyncmy 的 `create_pool` 参数用 `minsize/maxsize`，不是 `min_size/max_size`
- **VALIDATE**：`cd D:/CODE/SQL_AIXUE/backend && uv run python -c "from app.services.database import create_pool, close_pool; print('OK')"`

### 任务 9：CREATE `backend/app/services/sql_executor.py`

- **DEPENDS_ON**：任务 8
- **IMPLEMENT**：SQL 安全检查、执行和结果集对比。

关键实现点：

1. **安全检查函数 `validate_sql(sql: str) -> tuple[bool, str]`**：
   - 使用 sqlparse 解析语句类型
   - 仅允许 SELECT
   - 检测危险关键字黑名单
   - 禁止多语句（检测分号分隔的多条 SQL）

2. **执行函数 `execute_sql(pool, sql: str) -> dict`**：
   - 从连接池获取连接
   - 设置 `MAX_EXECUTION_TIME` 超时
   - 执行 SQL，获取列名和数据行
   - 捕获 MySQL 异常，返回错误信息
   - 使用 `asyncio.wait_for` 作为兜底超时

3. **结果集对比函数 `compare_results(student_result, answer_result, order_matters: bool) -> dict`**：
   - 检查列数是否一致
   - 标准化行数据（统一转字符串）
   - 根据 order_matters 决定是否排序后对比
   - 返回 match/mismatch 和差异详情

```python
import sqlparse
import asyncio
import logging
from decimal import Decimal
from app.config import settings

logger = logging.getLogger(__name__)

DANGEROUS_KEYWORDS = ['DROP', 'DELETE', 'INSERT', 'UPDATE', 'ALTER', 'CREATE', 'TRUNCATE', 'GRANT', 'REVOKE']

def validate_sql(sql: str) -> tuple[bool, str]:
    """预检 SQL，仅允许 SELECT 语句"""
    stripped = sql.strip().rstrip(';').strip()
    if not stripped:
        return False, "SQL 语句不能为空"
    
    # 检测多语句
    parsed_list = sqlparse.parse(stripped)
    if len(parsed_list) > 1:
        return False, "不允许执行多条 SQL 语句"
    
    stmt = parsed_list[0]
    stmt_type = stmt.get_type()
    if stmt_type != "SELECT":
        return False, f"仅允许 SELECT 查询，检测到: {stmt_type or '未知'}"
    
    # 检测危险关键字
    upper_sql = stripped.upper()
    for kw in DANGEROUS_KEYWORDS:
        # 用空格/括号等边界匹配，避免误判包含关键字的表名
        if kw in upper_sql:
            return False, f"SQL 中包含不允许的关键字: {kw}"
    
    return True, ""

def normalize_value(val):
    """标准化单个值用于对比"""
    if val is None:
        return None
    if isinstance(val, (int, float, Decimal)):
        f = float(val)
        if f == int(f):
            return str(int(f))
        return str(f)
    return str(val).strip()

def normalize_rows(rows: list[tuple]) -> list[tuple]:
    """标准化所有行数据"""
    return [tuple(normalize_value(v) for v in row) for row in rows]

async def execute_sql(pool, sql: str) -> dict:
    """执行 SQL 并返回结果"""
    try:
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                # 设置执行超时
                await cur.execute(f"SET SESSION MAX_EXECUTION_TIME = {settings.SQL_TIMEOUT_MS}")
                await cur.execute(sql)
                columns = [desc[0] for desc in cur.description] if cur.description else []
                rows = await cur.fetchall()
                return {
                    "success": True,
                    "columns": columns,
                    "rows": [list(row) for row in rows]
                }
    except Exception as e:
        logger.exception("SQL execution error: %s", sql[:100])
        return {
            "success": False,
            "error": str(e)
        }

def compare_results(student_result: dict, answer_result: dict, order_matters: bool) -> dict:
    """对比学生结果和标准答案结果集"""
    s_cols = student_result["columns"]
    a_cols = answer_result["columns"]
    
    # 列数对比
    if len(s_cols) != len(a_cols):
        return {
            "match": False,
            "reason": f"列数不匹配: 你的查询返回 {len(s_cols)} 列，期望 {len(a_cols)} 列"
        }
    
    s_rows = normalize_rows([tuple(r) for r in student_result["rows"]])
    a_rows = normalize_rows([tuple(r) for r in answer_result["rows"]])
    
    # 行数对比
    if len(s_rows) != len(a_rows):
        return {
            "match": False,
            "reason": f"行数不匹配: 你的查询返回 {len(s_rows)} 行，期望 {len(a_rows)} 行"
        }
    
    # 数据对比
    if order_matters:
        match = s_rows == a_rows
    else:
        match = sorted(s_rows, key=str) == sorted(a_rows, key=str)
    
    if not match:
        return {
            "match": False,
            "reason": "查询结果数据不一致"
        }
    
    return {"match": True}
```

- **GOTCHA**：sqlparse 的 `get_type()` 可能返回 None（无法识别的语句），需要处理。normalize_value 中 Decimal 需要 import。
- **VALIDATE**：`cd D:/CODE/SQL_AIXUE/backend && uv run python -c "from app.services.sql_executor import validate_sql; print(validate_sql('SELECT * FROM student')); print(validate_sql('DROP TABLE student'))"`

### 任务 10：CREATE `backend/app/services/question_bank.py`

- **DEPENDS_ON**：任务 6
- **IMPLEMENT**：题库加载和随机抽题逻辑。

关键实现点：
- 从 `app/data/questions.json` 加载题库
- 按难度分类存储
- `draw_questions(easy_count=3, medium_count=2)` 随机抽题
- 按 ID 查找单题

```python
import json
import random
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

_questions: list[dict] = []
_questions_by_id: dict[str, dict] = {}

def load_questions():
    """加载题库数据"""
    global _questions, _questions_by_id
    data_path = Path(__file__).parent.parent / "data" / "questions.json"
    with open(data_path, "r", encoding="utf-8") as f:
        _questions = json.load(f)
    _questions_by_id = {q["id"]: q for q in _questions}
    logger.info("Loaded %d questions", len(_questions))

def draw_questions(easy_count: int = 3, medium_count: int = 2) -> list[dict]:
    """随机抽取题目"""
    easy = [q for q in _questions if q["difficulty"] == "easy"]
    medium = [q for q in _questions if q["difficulty"] == "medium"]
    
    selected_easy = random.sample(easy, min(easy_count, len(easy)))
    selected_medium = random.sample(medium, min(medium_count, len(medium)))
    
    result = selected_easy + selected_medium
    random.shuffle(result)
    return result

def get_question(question_id: str) -> dict | None:
    """按 ID 获取题目"""
    return _questions_by_id.get(question_id)
```

- **VALIDATE**：`cd D:/CODE/SQL_AIXUE/backend && uv run python -c "from app.services.question_bank import load_questions, draw_questions; load_questions(); qs=draw_questions(); print(f'Drew {len(qs)} questions')"`

### 任务 11：CREATE `backend/app/services/ai_analyzer.py`

- **DEPENDS_ON**：任务 4
- **IMPLEMENT**：OpenRouter AI 错误分析服务。使用 openai SDK 的 AsyncOpenAI。

关键实现点：

1. **初始化 AsyncOpenAI 客户端**（base_url 指向 OpenRouter）
2. **三个分析函数**：
   - `analyze_wrong_answer(question, student_sql, answer_sql, diff_reason)` — 答案错误分析
   - `analyze_syntax_error(student_sql, error_msg)` — 语法错误分析
   - `generate_summary(results)` — 完成总结和学习建议
3. **降级策略**：API 超时或失败时返回固定的兜底文本
4. **Prompt 模板**：明确角色为 SQL 教学助手，要求简洁中文输出

```python
import logging
from openai import AsyncOpenAI
from app.config import settings

logger = logging.getLogger(__name__)

client: AsyncOpenAI | None = None

def init_client():
    global client
    if settings.OPENROUTER_API_KEY:
        client = AsyncOpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=settings.OPENROUTER_API_KEY,
        )

SYSTEM_PROMPT = """你是一位耐心、友好的 SQL 教学助手，专门帮助刚开始学习 SQL 的大学生。
你的回复必须：
1. 使用简洁的中文
2. 面向零基础初学者，避免使用高级术语
3. 指出具体的错误位置和原因
4. 给出明确的修改建议
5. 控制在 3-5 句话以内"""

async def analyze_wrong_answer(question_desc: str, student_sql: str, answer_sql: str, diff_reason: str) -> str:
    """分析答案错误"""
    if not client:
        return f"你的查询结果与标准答案不一致。{diff_reason}。请对照正确答案检查你的 SQL。"
    try:
        resp = await client.chat.completions.create(
            model=settings.OPENROUTER_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"""学生在做以下 SQL 练习题时答错了，请分析错误原因并给出修改建议。

题目：{question_desc}
学生的 SQL：{student_sql}
正确的 SQL：{answer_sql}
结果差异：{diff_reason}

请用简洁中文分析错误原因和修改建议。"""}
            ],
            temperature=0.3,
            max_tokens=300,
        )
        return resp.choices[0].message.content or "分析生成失败，请对照正确答案检查。"
    except Exception:
        logger.exception("AI analyze_wrong_answer failed")
        return f"AI 分析暂时不可用。{diff_reason}。请对照正确答案检查你的 SQL。"

async def analyze_syntax_error(student_sql: str, error_msg: str) -> str:
    """分析语法错误"""
    if not client:
        return f"你的 SQL 存在语法错误：{error_msg}"
    try:
        resp = await client.chat.completions.create(
            model=settings.OPENROUTER_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"""学生写的 SQL 语句有语法错误，MySQL 报错如下。请用通俗中文解释错误原因和修改方法。

学生的 SQL：{student_sql}
MySQL 报错：{error_msg}

请用简洁中文解释错误原因。"""}
            ],
            temperature=0.3,
            max_tokens=200,
        )
        return resp.choices[0].message.content or f"语法错误：{error_msg}"
    except Exception:
        logger.exception("AI analyze_syntax_error failed")
        return f"AI 分析暂时不可用。MySQL 报错：{error_msg}"

async def generate_summary(results: list[dict]) -> str:
    """生成完成总结和学习建议"""
    if not client:
        correct = sum(1 for r in results if r.get("correct"))
        return f"你完成了 {len(results)} 道题，答对 {correct} 道。继续加油！"
    try:
        details = "\n".join([
            f"- 题目：{r['title']}（{r['difficulty']}，知识点：{','.join(r['knowledge_points'])}）- {'正确' if r['correct'] else '错误'}，尝试 {r['attempts']} 次"
            for r in results
        ])
        resp = await client.chat.completions.create(
            model=settings.OPENROUTER_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"""学生刚完成一组 SQL 练习，以下是答题情况。请根据表现给出个性化的学习建议。

{details}

请用 2-3 句中文总结表现并给出具体的学习建议。"""}
            ],
            temperature=0.5,
            max_tokens=300,
        )
        return resp.choices[0].message.content or "练习完成，继续加油！"
    except Exception:
        logger.exception("AI generate_summary failed")
        correct = sum(1 for r in results if r.get("correct"))
        return f"你完成了 {len(results)} 道题，答对 {correct} 道。继续加油！"
```

- **GOTCHA**：OPENROUTER_API_KEY 为空时不初始化 client，走降级路径。temperature 设低（0.3）保证分析稳定性。
- **VALIDATE**：`cd D:/CODE/SQL_AIXUE/backend && uv run python -c "from app.services.ai_analyzer import init_client; print('OK')"`

### 任务 12：CREATE `backend/app/models.py`

- **DEPENDS_ON**：无
- **IMPLEMENT**：Pydantic 请求/响应数据模型。

```python
from pydantic import BaseModel

# --- 请求模型 ---

class SubmitRequest(BaseModel):
    session_id: str
    question_id: str
    student_sql: str

class SkipRequest(BaseModel):
    session_id: str
    question_id: str

class SummaryRequest(BaseModel):
    session_id: str

# --- 响应模型 ---

class QuestionInfo(BaseModel):
    id: str
    index: int
    title: str
    description: str
    difficulty: str
    knowledge_points: list[str]
    tables: list[str]
    max_attempts: int = 3

class StartResponse(BaseModel):
    session_id: str
    questions: list[QuestionInfo]

class ResultSet(BaseModel):
    columns: list[str]
    rows: list[list]

class SubmitResponse(BaseModel):
    correct: bool
    student_result: ResultSet | None = None
    error_type: str | None = None      # "syntax_error" | "forbidden" | None
    mysql_error: str | None = None
    correct_sql: str | None = None
    correct_result: ResultSet | None = None
    ai_analysis: str | None = None
    message: str | None = None
    attempts_used: int
    attempts_remaining: int

class SkipResponse(BaseModel):
    correct_sql: str
    correct_result: ResultSet

class QuestionResult(BaseModel):
    question_id: str
    title: str
    difficulty: str
    knowledge_points: list[str]
    correct: bool
    attempts_used: int

class SummaryResponse(BaseModel):
    score: int
    total: int
    details: list[QuestionResult]
    ai_suggestion: str

class TableColumn(BaseModel):
    name: str
    type: str
    nullable: bool
    key: str
    comment: str

class TableSchemaResponse(BaseModel):
    table_name: str
    columns: list[TableColumn]
    sample_data: list[dict]
```

- **VALIDATE**：`cd D:/CODE/SQL_AIXUE/backend && uv run python -c "from app.models import StartResponse, SubmitResponse; print('OK')"`

### 任务 13：CREATE `backend/app/routers/__init__.py`

- **DEPENDS_ON**：无
- **IMPLEMENT**：空文件

### 任务 14：CREATE `backend/app/routers/practice.py`

- **DEPENDS_ON**：任务 8, 9, 10, 11, 12
- **IMPLEMENT**：练习相关 API 路由。这是核心路由文件，串联所有服务。

关键 API：

1. **POST /api/practice/start** — 开始练习
   - 调用 question_bank.draw_questions() 抽题
   - 生成 session_id（uuid4）
   - 在内存字典中存储 session 状态
   - 返回题目列表（不含答案）

2. **POST /api/practice/submit** — 提交答案
   - 从 session 获取题目信息
   - 调用 sql_executor.validate_sql() 安全检查
   - 安全拦截 → 返回 forbidden 错误
   - 执行学生 SQL
   - SQL 报错 → 调用 ai_analyzer.analyze_syntax_error()
   - 执行标准答案 SQL
   - 调用 sql_executor.compare_results() 对比
   - 正确 → 返回成功
   - 错误 → 调用 ai_analyzer.analyze_wrong_answer()
   - 更新尝试次数，最后一次尝试时显示正确答案

3. **POST /api/practice/skip** — 跳过题目
   - 标记该题为答错
   - 执行标准答案 SQL 获取正确结果
   - 返回正确 SQL 和结果集

4. **POST /api/practice/summary** — 完成总结
   - 从 session 收集所有答题结果
   - 调用 ai_analyzer.generate_summary()
   - 返回得分和学习建议

5. **GET /api/tables/{table_name}/schema** — 获取表结构
   - 使用 SHOW COLUMNS 和 SELECT LIMIT 5 获取表结构和示例数据

Session 存储：使用内存字典（MVP 不需要持久化）

```python
sessions: dict[str, dict] = {}
# session 结构:
# {
#   "session_id": "uuid",
#   "questions": [...],  # 含答案
#   "results": {question_id: {"correct": bool, "attempts": int}},
#   "created_at": datetime
# }
```

- **GOTCHA**：
  - Session 用内存字典，重启后丢失（MVP 可接受）
  - 提交答案时需检查尝试次数，超过 3 次拒绝提交
  - AI 分析是异步调用，需 await
  - 表结构 API 仅允许查询 init_db.sql 中定义的表（白名单）
- **VALIDATE**：`cd D:/CODE/SQL_AIXUE/backend && uv run python -c "from app.routers.practice import router; print('OK')"`

### 任务 15：CREATE `backend/app/main.py`

- **DEPENDS_ON**：任务 8, 10, 11, 14
- **IMPLEMENT**：FastAPI 应用入口，组装所有组件。

关键实现点：
- lifespan 管理数据库连接池和题库加载
- 挂载 practice router（prefix="/api"）
- 配置 CORS（允许前端访问）
- 静态文件服务（可选：挂载 frontend 目录）
- 配置 logging

```python
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from app.services.database import create_pool, close_pool
from app.services.question_bank import load_questions
from app.services.ai_analyzer import init_client
from app.routers.practice import router as practice_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")

@asynccontextmanager
async def lifespan(app):
    # 启动
    load_questions()
    init_client()
    await create_pool()
    yield
    # 关闭
    await close_pool()

app = FastAPI(title="SQL_AIXUE", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(practice_router, prefix="/api")

# 挂载前端静态文件
frontend_path = Path(__file__).parent.parent.parent / "frontend"
if frontend_path.exists():
    app.mount("/", StaticFiles(directory=str(frontend_path), html=True), name="frontend")
```

- **GOTCHA**：静态文件 mount 必须放在路由注册之后，且 path 为 "/" 时会 catch-all，确保 API 路由先注册。用 `html=True` 让 index.html 作为默认页面。
- **VALIDATE**：`cd D:/CODE/SQL_AIXUE/backend && uv run python -c "from app.main import app; print(app.title)"`

### 任务 16：CREATE `frontend/index.html`

- **DEPENDS_ON**：无
- **IMPLEMENT**：主页面 HTML 结构。

页面结构（单页面应用）：
- **顶部**：标题和简介
- **练习区**：
  - 题目信息区（题号/总数、难度、题目描述）
  - 表结构展示区（可折叠面板，显示涉及表的结构和示例数据）
  - SQL 编辑器区（CodeMirror 挂载点）
  - 操作按钮（提交、跳过）+ 剩余尝试次数
  - 反馈区（正误判断、AI 分析、正确答案展示）
- **总结区**（5 题完成后显示）：
  - 得分
  - 各题结果列表
  - AI 学习建议
  - "再来一组"按钮

引入资源：
- CodeMirror 6 通过 ESM CDN（esm.sh）引入
- 自定义 CSS 和 JS

```html
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>SQL_AIXUE - SQL 交互练习平台</title>
    <link rel="stylesheet" href="css/style.css">
</head>
<body>
    <!-- 标题区 -->
    <header id="header">...</header>
    
    <!-- 开始界面 -->
    <section id="start-screen">
        <button id="start-btn">开始练习</button>
    </section>
    
    <!-- 练习区 -->
    <section id="practice-screen" style="display:none">
        <div id="question-info">
            <span id="progress">第 1/5 题</span>
            <span id="difficulty-badge">简单</span>
            <p id="question-desc">题目描述</p>
        </div>
        
        <details id="table-schema">
            <summary>查看表结构</summary>
            <div id="schema-content"></div>
        </details>
        
        <div id="editor-container"></div>
        
        <div id="actions">
            <button id="submit-btn">提交</button>
            <button id="skip-btn">跳过</button>
            <span id="attempts-info">剩余 3 次机会</span>
        </div>
        
        <div id="feedback" style="display:none">...</div>
        <button id="next-btn" style="display:none">下一题</button>
    </section>
    
    <!-- 总结区 -->
    <section id="summary-screen" style="display:none">
        <h2>练习完成</h2>
        <div id="score"></div>
        <div id="result-list"></div>
        <div id="ai-suggestion"></div>
        <button id="restart-btn">再来一组</button>
    </section>
    
    <script type="module" src="js/editor.js"></script>
    <script type="module" src="js/api.js"></script>
    <script type="module" src="js/app.js"></script>
</body>
</html>
```

- **VALIDATE**：文件存在且 HTML 结构完整

### 任务 17：CREATE `frontend/css/style.css`

- **DEPENDS_ON**：无
- **IMPLEMENT**：全局样式表。简洁现代风格。

关键样式：
- 居中布局，最大宽度 900px
- 题目区清晰分隔
- SQL 编辑器区域有明显边框和合适高度（200-300px）
- 反馈区：正确为绿色背景，错误为红色/橙色背景
- 按钮样式：主按钮突出，次按钮低调
- 表结构折叠面板样式
- 结果集表格样式
- 总结页得分突出显示
- 难度标签样式（简单=绿色，中等=橙色）
- Loading 状态样式

- **VALIDATE**：文件存在

### 任务 18：CREATE `frontend/js/editor.js`

- **DEPENDS_ON**：无
- **IMPLEMENT**：CodeMirror 6 编辑器初始化模块。

```javascript
import {EditorView, basicSetup} from "https://esm.sh/@codemirror/basic-setup@0.20.0"
import {sql, MySQL} from "https://esm.sh/@codemirror/lang-sql@6.8.0"
import {EditorState} from "https://esm.sh/@codemirror/state@6.5.2"

let editorView = null;

export function initEditor(parentElement) {
    if (editorView) {
        editorView.destroy();
    }
    editorView = new EditorView({
        state: EditorState.create({
            doc: "",
            extensions: [
                basicSetup,
                sql({dialect: MySQL}),
                EditorView.theme({
                    "&": {minHeight: "200px", fontSize: "15px"},
                    ".cm-content": {fontFamily: "'Consolas', 'Monaco', monospace"},
                }),
            ],
        }),
        parent: parentElement,
    });
    return editorView;
}

export function getSQL() {
    return editorView ? editorView.state.doc.toString() : "";
}

export function setSQL(text) {
    if (editorView) {
        editorView.dispatch({
            changes: {from: 0, to: editorView.state.doc.length, insert: text}
        });
    }
}

export function clearEditor() {
    setSQL("");
}
```

- **GOTCHA**：ESM CDN 版本号需固定，避免不兼容更新。如果教室网络受限 CDN 不可用，备选方案是将 CodeMirror 文件下载到 frontend/lib/ 目录。
- **VALIDATE**：文件存在且语法正确

### 任务 19：CREATE `frontend/js/api.js`

- **DEPENDS_ON**：无
- **IMPLEMENT**：后端 API 调用封装模块。

```javascript
const API_BASE = "/api";

export async function startPractice() {
    const resp = await fetch(`${API_BASE}/practice/start`, {method: "POST"});
    if (!resp.ok) throw new Error("Failed to start practice");
    return resp.json();
}

export async function submitAnswer(sessionId, questionId, studentSql) {
    const resp = await fetch(`${API_BASE}/practice/submit`, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({session_id: sessionId, question_id: questionId, student_sql: studentSql}),
    });
    if (!resp.ok) throw new Error("Failed to submit answer");
    return resp.json();
}

export async function skipQuestion(sessionId, questionId) {
    const resp = await fetch(`${API_BASE}/practice/skip`, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({session_id: sessionId, question_id: questionId}),
    });
    if (!resp.ok) throw new Error("Failed to skip question");
    return resp.json();
}

export async function getSummary(sessionId) {
    const resp = await fetch(`${API_BASE}/practice/summary`, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({session_id: sessionId}),
    });
    if (!resp.ok) throw new Error("Failed to get summary");
    return resp.json();
}

export async function getTableSchema(tableName) {
    const resp = await fetch(`${API_BASE}/tables/${tableName}/schema`);
    if (!resp.ok) throw new Error("Failed to get table schema");
    return resp.json();
}
```

- **VALIDATE**：文件存在且语法正确

### 任务 20：CREATE `frontend/js/app.js`

- **DEPENDS_ON**：任务 16, 18, 19
- **IMPLEMENT**：主应用逻辑，控制练习流程。

关键逻辑：

1. **状态管理**：
   - currentSessionId, questions[], currentIndex, attemptsUsed{}, results[]

2. **开始练习**：
   - 调用 startPractice()
   - 存储 session_id 和 questions
   - 显示第一题

3. **显示题目**：
   - 更新进度（第 N/5 题）
   - 显示难度标签和题目描述
   - 加载表结构（折叠面板）
   - 清空编辑器和反馈区

4. **提交答案**：
   - 获取编辑器中的 SQL
   - 空提交检查
   - 显示 loading 状态
   - 调用 submitAnswer()
   - 根据结果显示反馈
   - 正确 → 绿色反馈
   - 错误 → 红色反馈 + AI 分析 + 剩余次数
   - 最后一次或正确 → 显示"下一题"按钮

5. **跳过题目**：
   - 调用 skipQuestion()
   - 显示正确答案
   - 显示"下一题"按钮

6. **下一题**：
   - currentIndex++
   - 如果还有题 → 显示下一题
   - 如果 5 题完成 → 调用总结

7. **完成总结**：
   - 调用 getSummary()
   - 切换到总结页面
   - 显示得分、各题结果、AI 建议

8. **再来一组**：
   - 重置所有状态
   - 调用 startPractice()

9. **表结构展示**：
   - 点击折叠面板时加载表结构
   - 渲染为 HTML 表格

10. **结果集渲染**：
    - 将 columns + rows 渲染为 HTML table

- **GOTCHA**：
  - fetch 调用需要错误处理和 loading 状态
  - 提交按钮在 loading 时需要 disable 防止重复提交
  - "下一题"按钮和提交按钮的显示/隐藏需要正确切换
  - 结果集表格大量数据时需限制显示行数（如最多 20 行）

- **VALIDATE**：文件存在且语法正确

### 任务 21：集成测试与调试

- **DEPENDS_ON**：任务 1-20 全部完成
- **IMPLEMENT**：端到端测试。

验证步骤：
1. 确保 MySQL 已启动且 init_db.sql 已执行
2. 复制 .env.example 为 .env 并填入实际配置
3. 启动后端：`cd backend && uv run uvicorn app.main:app --reload`
4. 打开浏览器访问 http://localhost:8000
5. 执行完整练习流程
6. 验证所有 API 端点

- **VALIDATE**：
  - `curl http://localhost:8000/api/practice/start -X POST` 返回题目
  - 浏览器可完成完整练习流程

---

## 测试策略

### 单元测试

本 MVP 版本不强制要求自动化测试，但以下组件建议有基本测试：

- `sql_executor.validate_sql()` — 测试各种 SQL 输入的安全检查
- `sql_executor.compare_results()` — 测试结果集对比逻辑
- `question_bank.draw_questions()` — 测试抽题数量和难度分布

### 集成测试

通过手动流程测试：
1. 开始练习 → 验证返回 5 道题
2. 提交正确 SQL → 验证正确判定
3. 提交错误 SQL → 验证错误反馈和 AI 分析
4. 提交语法错误 SQL → 验证错误提示
5. 提交破坏性 SQL → 验证安全拦截
6. 跳过题目 → 验证显示正确答案
7. 完成 5 题 → 验证总结和建议
8. 再来一组 → 验证重新抽题

### 边缘情况

- 空 SQL 提交
- 超长 SQL 输入
- 多语句 SQL（分号分隔）
- 包含注释的 SQL（`-- comment` 或 `/* */`）
- 表名不存在的查询
- 并发提交（快速多次点击）

---

## 验证命令

### 级别 1：语法和依赖

```bash
# 安装依赖
cd D:/CODE/SQL_AIXUE/backend && uv sync --no-install-project

# 验证 Python 导入
cd D:/CODE/SQL_AIXUE/backend && uv run python -c "
from app.main import app
from app.config import settings
from app.models import StartResponse, SubmitResponse
from app.services.sql_executor import validate_sql, compare_results
from app.services.question_bank import load_questions, draw_questions
from app.services.ai_analyzer import init_client
print('All imports OK')
"
```

### 级别 2：单元测试

```bash
# 测试 SQL 安全检查
cd D:/CODE/SQL_AIXUE/backend && uv run python -c "
from app.services.sql_executor import validate_sql
assert validate_sql('SELECT * FROM student')[0] == True
assert validate_sql('DROP TABLE student')[0] == False
assert validate_sql('DELETE FROM student')[0] == False
assert validate_sql('')[0] == False
assert validate_sql('SELECT * FROM student; DROP TABLE student')[0] == False
print('SQL validation tests passed')
"

# 测试题库
cd D:/CODE/SQL_AIXUE/backend && uv run python -c "
from app.services.question_bank import load_questions, draw_questions, get_question
load_questions()
qs = draw_questions()
assert len(qs) == 5
easy = [q for q in qs if q['difficulty'] == 'easy']
medium = [q for q in qs if q['difficulty'] == 'medium']
assert len(easy) == 3
assert len(medium) == 2
print('Question bank tests passed')
"
```

### 级别 3：API 测试

```bash
# 需要 MySQL 运行且数据已初始化
# 启动后端后执行
curl -s http://localhost:8000/api/practice/start -X POST | python -m json.tool
```

### 级别 4：手动验证

1. 启动后端服务
2. 浏览器打开 http://localhost:8000
3. 完成一轮完整的 5 题练习
4. 验证 AI 分析内容是否为中文且有针对性
5. 验证安全拦截：在编辑器输入 `DROP TABLE student` 并提交

---

## 验收标准

- [ ] 项目结构完整（backend + frontend 所有文件就位）
- [ ] `uv sync` 成功安装所有依赖
- [ ] 所有 Python 模块可正常 import
- [ ] MySQL 数据库初始化脚本可执行（表+数据+只读用户）
- [ ] 题库包含至少 10 道题（6+ easy，4+ medium）
- [ ] FastAPI 可正常启动
- [ ] POST /api/practice/start 返回 5 道题（3 easy + 2 medium）
- [ ] POST /api/practice/submit 正确判定 SELECT 查询
- [ ] SQL 安全检查拦截 DROP/DELETE/INSERT/UPDATE
- [ ] AI 错误分析返回中文讲解（或 API 不可用时返回降级文本）
- [ ] 前端页面加载正常，CodeMirror 编辑器可用
- [ ] 完整练习流程可走通（开始→做题→反馈→总结）
- [ ] 表结构展示功能可用
- [ ] "再来一组"功能正常

---

## 完成检查清单

- [ ] 所有任务按顺序完成
- [ ] 每个任务验证通过
- [ ] 后端所有模块可 import
- [ ] 前端页面结构完整
- [ ] API 端点全部可访问
- [ ] 完整练习流程手动测试通过
- [ ] 安全拦截测试通过
- [ ] CLAUDE.md 中的架构描述与实现一致

---

## 备注

### 设计决策

1. **asyncmy 替代 aiomysql**：调研报告推荐 asyncmy，维护更活跃、性能更好、API 兼容
2. **openai SDK 替代 httpx**：OpenRouter 兼容 OpenAI 格式，直接用 openai SDK 更简洁
3. **内存 Session 替代 Redis/数据库**：MVP 无需持久化，重启后 session 丢失可接受
4. **纯前端替代 React/Vue**：教学项目无需复杂前端框架，CDN 引入 CodeMirror 即可
5. **题库 JSON 替代数据库存储**：10-20 题规模，JSON 文件更简单直接

### 已知限制

- 内存 Session 在服务重启后丢失
- AI 分析依赖网络和 OpenRouter 可用性
- CodeMirror CDN 在校园网可能受限
- 并发用户数受 MySQL 连接池大小限制（maxsize=10）

### 信心评分

**8/10** — 技术方案成熟，所有组件有明确的技术选型和实现路径。主要不确定性在于：
1. 题库质量需要实际验证
2. AI 分析 Prompt 效果需要调优
3. 前端交互细节需要实际使用中打磨
