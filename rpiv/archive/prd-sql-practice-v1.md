---
description: "产品需求文档: SQL Practice V1 - SQL 交互练习核心功能"
status: archived
created_at: 2026-04-05T11:30:00
updated_at: 2026-04-05T11:30:00
archived_at: 2026-04-05T12:45:00
---

# SQL_AIXUE V1 产品需求文档

## 1. 执行摘要

SQL_AIXUE 是一个面向大学数据库课程初学者的 SQL 交互练习网页平台。学生无需登录即可在真实 MySQL 环境中练习 SQL 查询，系统自动验证答案正误，并在答错时提供 AI 驱动的中文错误讲解和修改建议。

本产品解决的核心问题是：初学者缺乏在真实 SQL 环境中即时练习和获取智能反馈的途径。传统教学中，学生需要自行搭建数据库环境、手动对比答案，遇到错误难以获得针对性指导。SQL_AIXUE 将这一过程简化为"打开网页 - 做题 - 获得反馈"的三步体验。

**MVP 目标**：交付一个可在课堂演示和布置作业的 Web 应用，包含 10-20 道基础 SELECT 查询题，支持逐题练习、自动验证、AI 错误讲解和完成总结。

## 2. 使命

**使命声明**：让每一位 SQL 初学者都能在真实数据库环境中获得即时、智能、友好的练习体验。

**核心原则：**

1. **即时反馈**：提交即验证，错误即讲解，零等待体验
2. **真实环境**：在真实 MySQL 中执行 SQL，非模拟器，确保学习成果可迁移
3. **友好中文**：所有反馈、讲解、建议均为中文，降低初学者理解门槛
4. **零门槛使用**：无需注册、登录、安装，打开网页即可练习
5. **安全隔离**：即使学生输入破坏性语句也不会影响系统

## 3. 目标用户

**主要用户角色：** 大学数据库课程学生

- **背景**：刚接触 SQL，通常处于学期前半段，正在学习 SELECT 基础查询
- **技术舒适度**：低。可能是第一次接触数据库和 SQL 语法
- **关键需求**：
  - 在真实环境中练习课堂所学的 SQL 语法
  - 获得即时、明确的对/错反馈
  - 答错时理解"错在哪里"以及"怎么改"
  - 不需要自己搭建数据库环境
- **关键痛点**：
  - 课堂演示看懂了，自己写就出错
  - MySQL 报错信息晦涩难懂
  - 没有人随时回答"我这个 SQL 哪里错了"
  - 自己搭环境太麻烦，往往放弃练习

**次要用户角色：** 授课教师

- 使用场景：课堂演示、布置课后作业
- 需求：无需管理后台，只需分享链接给学生

## 4. MVP 范围

### 范围内

**核心功能：**
- ✅ 逐题练习流程（随机抽取 5 题，3 简单 + 2 中等）
- ✅ SQL 代码编辑器（语法高亮、基本编辑功能）
- ✅ 答案自动验证（后端执行 SQL，对比结果集）
- ✅ 答错反馈（显示正确 SQL + 正确结果集 + AI 错误分析讲解）
- ✅ 语法错误反馈（显示 MySQL 报错 + AI 中文解释）
- ✅ 完成总结（得分展示 + AI 个性化学习建议）
- ✅ 表结构展示（可展开查看涉及表的结构和示例数据）
- ✅ 重试机制（每题最多 3 次尝试机会）
- ✅ 跳过功能（放弃当前题，算答错，进入下一题）
- ✅ "再来一组"功能（完成后重新抽题）

**技术：**
- ✅ 前后端分离架构
- ✅ FastAPI 后端 API
- ✅ MySQL 数据库（预置教学数据）
- ✅ SQL 执行沙箱（仅允许 SELECT）
- ✅ OpenRouter API 集成（AI 错误分析）
- ✅ 题库 JSON 文件（10-20 道 SELECT 查询题，分简单/中等难度）

**部署：**
- ✅ 本地开发环境可运行
- ✅ 环境变量配置管理

### 范围外

- ❌ 用户登录/注册系统
- ❌ 成绩记录和进度追踪
- ❌ 教师后台管理
- ❌ 高级 SQL 题目（JOIN、子查询、DML、DDL）
- ❌ 题库在线编辑/管理
- ❌ 多数据库引擎支持
- ❌ 移动端适配优化
- ❌ 国际化/多语言
- ❌ 学习历史和统计分析
- ❌ 云端部署自动化

## 5. 用户故事

**US-1**：作为学生，我想要打开网页就能开始做 SQL 练习题，以便不需要任何准备工作就能开始学习。
- 示例：学生点击链接，页面加载后立即显示第 1 道题目，可以直接在编辑器中输入 SQL。

**US-2**：作为学生，我想要提交 SQL 后立即知道答案是否正确，以便获得即时反馈加深记忆。
- 示例：学生写了 `SELECT * FROM student` 并点击提交，1-2 秒内看到"正确！"或错误分析。

**US-3**：作为学生，我想要在答错时看到具体的错误分析和修改建议（中文），以便理解自己错在哪里。
- 示例：学生漏写了 WHERE 条件，AI 反馈"你的查询返回了所有记录，但题目要求筛选特定条件的学生。建议在 SELECT 后添加 WHERE 子句来过滤数据。"

**US-4**：作为学生，我想要在 SQL 语法出错时看到通俗易懂的中文解释，以便不被晦涩的英文报错信息困扰。
- 示例：学生写了 `SELCET * FROM student`，系统显示 MySQL 原始报错 + AI 解释"你的 SQL 中 SELECT 拼写错误，写成了 SELCET，请修正拼写。"

**US-5**：作为学生，我想要查看题目涉及的表结构和示例数据，以便知道有哪些字段可以使用。
- 示例：题目涉及 student 表，学生点击"查看表结构"，看到字段名、类型和 5 行示例数据。

**US-6**：作为学生，我想要在完成一组题目后看到总结和学习建议，以便了解自己的薄弱环节。
- 示例：完成 5 题后显示"得分 3/5"，AI 建议"WHERE 条件掌握不错，建议加强 ORDER BY 和 LIMIT 的练习。"

**US-7**：作为学生，我想要在实在不会时跳过当前题，以便不被一道题卡住太久。
- 示例：学生点击"跳过"，系统显示该题的正确答案，然后进入下一题。

**US-8**：作为教师，我想要把练习链接分享给学生，以便他们课后自行练习。
- 示例：教师将 URL 发到课程群，学生点击即可使用，无需任何账号。

## 6. 核心架构与模式

### 高级架构

```
[浏览器前端] <--HTTP/JSON--> [FastAPI 后端] <--SQL--> [MySQL 数据库]
                                    |
                              [OpenRouter API]
                              (AI 错误分析)
```

### 目录结构

```
SQL_AIXUE/
├── backend/                    # Python 后端
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py            # FastAPI 应用入口
│   │   ├── config.py          # 配置管理
│   │   ├── models.py          # Pydantic 数据模型
│   │   ├── routers/
│   │   │   ├── __init__.py
│   │   │   ├── practice.py    # 练习相关 API
│   │   │   └── ai.py          # AI 分析相关 API
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── sql_executor.py    # SQL 执行与验证
│   │   │   ├── question_bank.py   # 题库管理
│   │   │   └── ai_analyzer.py     # AI 错误分析
│   │   └── data/
│   │       ├── questions.json     # 题库数据
│   │       └── init_db.sql        # 数据库初始化脚本
│   ├── pyproject.toml
│   └── .env.example
├── frontend/                   # 前端静态页面
│   ├── index.html
│   ├── css/
│   │   └── style.css
│   └── js/
│       ├── app.js             # 主应用逻辑
│       ├── api.js             # API 调用封装
│       └── editor.js          # SQL 编辑器初始化
├── docs/                       # 参考文档
├── rpiv/                       # 过程文件
└── CLAUDE.md
```

### 关键设计模式

- **前后端分离**：前端为纯静态页面（HTML/CSS/JS），通过 REST API 与后端通信
- **服务层模式**：后端业务逻辑封装在 services 层，router 层仅负责请求/响应处理
- **安全执行**：SQL 执行前进行语句类型白名单检查，仅允许 SELECT
- **结果集对比**：将学生 SQL 和标准答案 SQL 都在 MySQL 中执行，对比结果集（需处理行顺序差异）

## 7. 功能规范

### 7.1 练习流程引擎

**启动练习：**
- 页面加载时，后端从题库随机抽取 5 题（3 道简单 + 2 道中等）
- 返回题目列表（含题目 ID、描述、涉及的表名、难度），不返回答案
- 前端按顺序显示第一道题

**提交答案：**
- 前端发送学生 SQL 到后端
- 后端执行安全检查（仅允许 SELECT）
- 后端执行学生 SQL 和标准答案 SQL
- 对比结果集，返回判定结果

**重试机制：**
- 每题最多 3 次尝试（含首次提交）
- 剩余次数在前端显示
- 用完后显示正确答案并自动进入下一题

**跳过：**
- 点击跳过，算作答错
- 显示正确 SQL 和正确结果集
- 进入下一题

**完成总结：**
- 5 题全部完成后进入总结页
- 显示得分（如 3/5）
- 调用 AI 生成个性化学习建议
- 提供"再来一组"按钮

### 7.2 SQL 执行与验证

**安全检查：**
- 解析 SQL 语句，仅允许以 SELECT 开头的查询
- 拦截 DROP、DELETE、INSERT、UPDATE、ALTER、CREATE、TRUNCATE 等关键字
- 拦截多语句执行（分号分隔的多条 SQL）

**执行：**
- 使用独立的只读 MySQL 用户执行学生 SQL
- 设置执行超时（如 5 秒），防止恶意长查询
- 捕获 MySQL 执行异常，返回原始错误信息

**结果集对比策略：**
- 将学生结果和标准答案结果都转换为行集合
- 对比时忽略行顺序（除非题目明确要求 ORDER BY）
- 列名和列数必须匹配
- 数据值精确匹配

### 7.3 AI 错误分析服务

**调用时机与输入输出：**

| 调用时机 | 输入 | 输出 |
|---------|------|------|
| 答案错误 | 题目描述 + 学生 SQL + 标准答案 SQL + 结果集差异 | 中文错误分析 + 修改建议 |
| 语法错误 | 学生 SQL + MySQL 报错信息 | 中文错误原因解释 |
| 完成总结 | 5 题作答记录（知识点、难度、正误、尝试次数） | 个性化学习建议 |

**API 集成：**
- 通过 OpenRouter API 调用 LLM
- 推荐模型：DeepSeek V3（性价比高、中文好）
- 备选模型：Qwen 2.5、Claude 3.5 Haiku
- API Key 通过环境变量 `OPENROUTER_API_KEY` 配置

**Prompt 设计要求：**
- System Prompt 明确角色为"SQL 教学助手"
- 要求输出简洁、面向初学者的中文讲解
- 错误分析需指出具体错误位置和修改方法
- 学习建议需结合具体的答题表现，具有针对性

### 7.4 题库

**数据结构（JSON 格式）：**

```json
{
  "id": "q001",
  "title": "查询所有学生信息",
  "description": "查询 student 表中所有学生的学号、姓名和性别",
  "difficulty": "easy",
  "knowledge_points": ["SELECT", "基本查询"],
  "tables": ["student"],
  "answer_sql": "SELECT sno, sname, ssex FROM student;",
  "order_matters": false
}
```

**题库规模与分布：**
- 总计 10-20 题
- 简单（easy）：60-70%，覆盖 SELECT/WHERE/基本条件
- 中等（medium）：30-40%，覆盖 ORDER BY/LIMIT/LIKE/聚合函数
- 知识点覆盖：SELECT 基本查询、WHERE 条件过滤、比较运算符、LIKE 模糊查询、ORDER BY 排序、LIMIT 限制、COUNT/SUM/AVG 聚合

### 7.5 表结构展示

- 每道题目关联涉及的表名
- 用户可展开查看表结构（字段名、数据类型、约束）
- 同时展示 5 行示例数据
- 表结构信息可从数据库动态获取或预存在题库中

## 8. 技术栈

### 后端
- **语言**：Python 3.11+
- **框架**：FastAPI
- **数据库驱动**：aiomysql（异步 MySQL 连接）
- **数据验证**：Pydantic v2
- **包管理**：uv
- **HTTP 客户端**：httpx（调用 OpenRouter API）

### 前端
- **核心**：原生 HTML5 + CSS3 + JavaScript（无框架）
- **SQL 编辑器**：CodeMirror 6（语法高亮、基本编辑）
- **HTTP 请求**：Fetch API
- **样式**：自定义 CSS（简洁现代风格）

### 数据库
- **MySQL 8.0+**
- 预置教学数据库（student、course、sc 等经典表）

### AI 服务
- **API 网关**：OpenRouter（https://openrouter.ai）
- **推荐模型**：DeepSeek V3
- **备选模型**：Qwen 2.5、Claude 3.5 Haiku

### 依赖项
- fastapi
- uvicorn
- aiomysql
- httpx
- pydantic
- python-dotenv

## 9. 安全与配置

### 安全措施

**SQL 执行安全：**
- 仅允许 SELECT 语句执行
- 使用只读权限的 MySQL 用户
- SQL 执行超时限制（5 秒）
- 禁止多语句执行
- 关键字黑名单过滤（DROP、DELETE、INSERT、UPDATE、ALTER、CREATE、TRUNCATE）

**API 安全：**
- OpenRouter API Key 通过环境变量管理，不硬编码
- 前端不直接接触 API Key
- CORS 配置限制允许的来源

**安全范围外（MVP 不需要）：**
- 用户认证/授权
- 请求频率限制
- SQL 注入防护（仅执行 SELECT，且为练习环境）
- HTTPS 证书

### 配置管理

**环境变量（.env）：**

```
# 数据库
DB_HOST=localhost
DB_PORT=3306
DB_USER=sql_aixue_readonly
DB_PASSWORD=xxx
DB_NAME=sql_aixue

# OpenRouter API
OPENROUTER_API_KEY=sk-or-xxx
OPENROUTER_MODEL=deepseek/deepseek-chat

# 应用
APP_HOST=0.0.0.0
APP_PORT=8000
```

## 10. API 规范

### 10.1 开始练习

**POST /api/practice/start**

响应：
```json
{
  "session_id": "uuid",
  "questions": [
    {
      "id": "q001",
      "index": 1,
      "title": "查询所有学生信息",
      "description": "查询 student 表中所有学生的学号、姓名和性别",
      "difficulty": "easy",
      "knowledge_points": ["SELECT", "基本查询"],
      "tables": ["student"],
      "max_attempts": 3
    }
  ]
}
```

### 10.2 获取表结构

**GET /api/tables/{table_name}/schema**

响应：
```json
{
  "table_name": "student",
  "columns": [
    {"name": "sno", "type": "CHAR(8)", "nullable": false, "key": "PRI", "comment": "学号"},
    {"name": "sname", "type": "VARCHAR(20)", "nullable": false, "key": "", "comment": "姓名"},
    {"name": "ssex", "type": "CHAR(2)", "nullable": true, "key": "", "comment": "性别"}
  ],
  "sample_data": [
    {"sno": "20180001", "sname": "李勇", "ssex": "男"},
    {"sno": "20180002", "sname": "刘晨", "ssex": "女"}
  ]
}
```

### 10.3 提交答案

**POST /api/practice/submit**

请求：
```json
{
  "session_id": "uuid",
  "question_id": "q001",
  "student_sql": "SELECT sno, sname, ssex FROM student;"
}
```

响应（正确）：
```json
{
  "correct": true,
  "student_result": {
    "columns": ["sno", "sname", "ssex"],
    "rows": [["20180001", "李勇", "男"], ...]
  },
  "attempts_used": 1,
  "attempts_remaining": 2
}
```

响应（答案错误）：
```json
{
  "correct": false,
  "student_result": {
    "columns": ["sno", "sname"],
    "rows": [["20180001", "李勇"], ...]
  },
  "correct_sql": "SELECT sno, sname, ssex FROM student;",
  "correct_result": {
    "columns": ["sno", "sname", "ssex"],
    "rows": [["20180001", "李勇", "男"], ...]
  },
  "ai_analysis": "你的查询缺少了 ssex（性别）列。题目要求查询学号、姓名和性别三个字段...",
  "attempts_used": 1,
  "attempts_remaining": 2
}
```

响应（语法错误）：
```json
{
  "correct": false,
  "error_type": "syntax_error",
  "mysql_error": "You have an error in your SQL syntax...",
  "ai_analysis": "你的 SQL 中 SELECT 拼写错误，写成了 SELCET，请修正拼写。",
  "attempts_used": 1,
  "attempts_remaining": 2
}
```

响应（安全拦截）：
```json
{
  "correct": false,
  "error_type": "forbidden",
  "message": "仅允许 SELECT 查询语句。检测到非法操作，请修改你的 SQL。",
  "attempts_used": 1,
  "attempts_remaining": 2
}
```

### 10.4 跳过题目

**POST /api/practice/skip**

请求：
```json
{
  "session_id": "uuid",
  "question_id": "q001"
}
```

响应：
```json
{
  "correct_sql": "SELECT sno, sname, ssex FROM student;",
  "correct_result": {
    "columns": ["sno", "sname", "ssex"],
    "rows": [["20180001", "李勇", "男"], ...]
  }
}
```

### 10.5 完成总结

**POST /api/practice/summary**

请求：
```json
{
  "session_id": "uuid"
}
```

响应：
```json
{
  "score": 3,
  "total": 5,
  "details": [
    {
      "question_id": "q001",
      "title": "查询所有学生信息",
      "difficulty": "easy",
      "knowledge_points": ["SELECT", "基本查询"],
      "correct": true,
      "attempts_used": 1
    }
  ],
  "ai_suggestion": "你在基本 SELECT 查询方面掌握不错！建议加强 WHERE 条件过滤的练习，特别是多条件组合查询。"
}
```

## 11. 成功标准

### MVP 成功定义

产品能在课堂上演示，学生能通过链接独立完成一组 5 道 SQL 练习题，获得即时反馈和学习建议。

### 功能要求

- ✅ 页面加载后 3 秒内显示第一道题目
- ✅ SQL 提交后 3 秒内返回验证结果（不含 AI 分析时间）
- ✅ AI 错误分析在 10 秒内返回
- ✅ 所有 10-20 道题目均可正常验证
- ✅ SQL 安全拦截 100% 有效（DROP/DELETE 等被阻止）
- ✅ 完成总结的 AI 建议具有针对性

### 质量指标

- 前端页面在主流浏览器（Chrome、Firefox、Edge）正常运行
- 后端 API 无未捕获异常
- AI 反馈内容为中文且对初学者友好

### 用户体验目标

- 操作流程直观，无需说明文档
- SQL 编辑器支持语法高亮，提升编写体验
- 反馈信息清晰、具体、有帮助

## 12. 实施阶段

### 阶段 1：基础设施

**目标**：搭建项目骨架和数据库环境

**交付物：**
- ✅ FastAPI 项目结构和配置
- ✅ MySQL 教学数据库（表结构 + 初始数据）
- ✅ 题库 JSON 文件（至少 10 题）
- ✅ 基本的前端页面框架

**验证标准**：项目可启动，数据库连接正常，前端页面可加载

### 阶段 2：核心功能

**目标**：实现练习流程的核心链路

**交付物：**
- ✅ 练习开始 API（随机抽题）
- ✅ SQL 执行与验证引擎
- ✅ SQL 安全检查
- ✅ 答案提交与反馈 API
- ✅ 前端练习交互流程

**验证标准**：学生可以逐题做题，提交 SQL 后获得正确/错误反馈

### 阶段 3：AI 集成与完善

**目标**：集成 AI 分析，完善用户体验

**交付物：**
- ✅ OpenRouter API 集成
- ✅ AI 错误分析（答案错误 + 语法错误）
- ✅ AI 完成总结和学习建议
- ✅ 表结构展示功能
- ✅ 跳过/重试机制

**验证标准**：答错时有 AI 中文分析，完成后有学习建议

### 阶段 4：打磨与测试

**目标**：UI 打磨，全面测试

**交付物：**
- ✅ 前端 UI 美化（响应式布局、动效）
- ✅ 边缘情况处理（空输入、超时、API 失败）
- ✅ 全流程端到端测试
- ✅ 文档（README、环境配置指南）

**验证标准**：可流畅完成完整练习流程，无明显 bug

## 13. 未来考虑

### MVP 后增强

- 更大的题库（50-100 题）
- 更多知识点覆盖（JOIN、子查询）
- 题目难度动态调整
- 练习历史记录（本地存储）

### 集成机会

- 与课程管理系统（如 Moodle）集成
- 教师后台查看学生答题统计
- 班级排行榜

### 远期功能

- 用户登录和进度追踪
- AI 自适应出题
- 多数据库引擎支持（PostgreSQL、SQLite）
- DML/DDL 类题目（需要数据库重置机制）

## 14. 风险与缓解措施

| 风险 | 影响 | 概率 | 缓解策略 |
|------|------|------|---------|
| OpenRouter API 不可用或响应慢 | AI 分析功能失效 | 中 | 设置超时和降级策略：API 失败时仍返回基本的正误反馈，跳过 AI 分析 |
| 学生构造恶意 SQL 绕过安全检查 | 数据库被破坏 | 低 | 多层防御：语句类型白名单 + 关键字黑名单 + 只读数据库用户 + 执行超时 |
| MySQL 连接数耗尽（大量学生同时使用） | 服务不可用 | 中 | 使用连接池管理，设置最大连接数限制 |
| 题库数量不足或质量不高 | 练习体验差 | 低 | 参考教学实验手册设计题目，确保覆盖核心知识点 |
| 结果集对比逻辑不准确 | 正确答案被判错 | 中 | 仔细设计对比算法，处理行顺序、NULL 值等边缘情况；每题通过 order_matters 标记控制 |

## 15. 附录

### 参考文档

- `docs/数据库管理与应用--实验手册（更新版）/项目2 数据查询与统计.docx` — 教学实验手册，题目设计参考
- `research/brainstorm-summary-sql-aixue.md` — 初始研究需求摘要
- `rpiv/brainstorm-summary-sql-practice-v1.md` — V1 需求摘要

### 教学数据库设计参考

经典的学生-课程-成绩模型：

- **student**（学生表）：sno 学号、sname 姓名、ssex 性别、sage 年龄、sdept 院系
- **course**（课程表）：cno 课程号、cname 课程名、cpno 先行课号、ccredit 学分
- **sc**（选课表）：sno 学号、cno 课程号、grade 成绩

具体字段和数据以教学实验手册为准。
