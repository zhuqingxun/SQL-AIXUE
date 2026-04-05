---
description: "技术调研: SQL_AIXUE 第一阶段关键技术可行性"
status: archived
created_at: 2026-04-05T11:10:00
updated_at: 2026-04-05T11:10:00
archived_at: 2026-04-05T12:45:00
---

# 技术可行性调研报告

## 调研点 1：FastAPI + MySQL

### 异步 MySQL 驱动选型

| 方案 | 异步支持 | 连接池 | 维护状态 | 推荐度 |
|------|---------|--------|---------|--------|
| **aiomysql** | 原生 asyncio | 内置 `aiomysql.create_pool()` | 社区维护，更新较慢 | 中 |
| **asyncmy** | 原生 asyncio，纯 Python | 内置连接池 | 活跃维护，性能优于 aiomysql | **高** |
| **mysql-connector-python** | 仅同步（无原生 async） | 内置 `pooling.MySQLConnectionPool` | Oracle 官方维护 | 低（与 FastAPI async 不匹配） |

**结论：推荐 asyncmy**。理由：
1. 原生 asyncio 支持，与 FastAPI 的异步架构完美匹配
2. 内置连接池管理，通过 `asyncmy.create_pool(minsize, maxsize)` 即可配置
3. API 兼容 aiomysql，迁移成本低，但性能更好、维护更活跃
4. 安装简单：`pip install asyncmy`

### SQLAlchemy 是否必要

**结论：不需要 SQLAlchemy**。理由：
1. 本项目是轻量教学工具，数据模型极简（题库是预设固定的 JSON/YAML 配置）
2. 核心操作是执行用户输入的原始 SQL 并获取结果集，ORM 反而增加复杂度
3. 不需要数据迁移、模型关系映射等 ORM 特性
4. 直接使用 asyncmy 的 `cursor.execute(sql)` + `cursor.fetchall()` 足够

### 连接池管理方案

```python
# 推荐方案：FastAPI lifespan 管理连接池生命周期
from contextlib import asynccontextmanager
import asyncmy

@asynccontextmanager
async def lifespan(app):
    # 启动时创建连接池
    app.state.pool = await asyncmy.create_pool(
        host="localhost", port=3306,
        user="student", password="xxx",
        db="sql_practice",
        minsize=2, maxsize=10,
        autocommit=True
    )
    yield
    # 关闭时释放连接池
    app.state.pool.close()
    await app.state.pool.wait_closed()

app = FastAPI(lifespan=lifespan)
```

FastAPI 内置 lifespan 机制管理连接池生命周期，无需额外框架。

---

## 调研点 2：SQL 执行沙箱安全

### 安全策略：双层防护

#### 第一层：MySQL 权限控制（推荐，主防线）

**结论：MySQL 自身的权限系统是最可靠的安全方案**。

```sql
-- 创建只读用户，仅授予 SELECT 权限
CREATE USER 'student'@'%' IDENTIFIED BY 'readonly_password';
GRANT SELECT ON sql_practice.* TO 'student'@'%';
FLUSH PRIVILEGES;
```

优势：
- 数据库层面强制执行，无法绕过
- 即使 SQL 解析被绕过，MySQL 也会拒绝非 SELECT 操作
- 零代码实现，配置即生效

#### 第二层：应用层 SQL 预检（辅助防线）

在发送到 MySQL 之前做简单的前置检查，用于提供友好的错误信息：

```python
import sqlparse

def validate_sql(sql: str) -> tuple[bool, str]:
    """预检 SQL，仅允许 SELECT 语句"""
    parsed = sqlparse.parse(sql.strip())
    if not parsed:
        return False, "SQL 语句为空"
    
    stmt_type = parsed[0].get_type()
    if stmt_type != "SELECT":
        return False, f"仅允许 SELECT 查询，检测到: {stmt_type}"
    
    # 检查危险关键字（防御多语句注入）
    dangerous = ['DROP', 'DELETE', 'INSERT', 'UPDATE', 'ALTER', 'CREATE', 'TRUNCATE', 'GRANT']
    upper_sql = sql.upper()
    for kw in dangerous:
        if kw in upper_sql:
            return False, f"SQL 中包含不允许的关键字: {kw}"
    
    return True, ""
```

使用 `sqlparse` 库做语句类型检测，它是纯 Python 实现的 SQL 解析器，轻量且无外部依赖。

#### 执行超时保护

**MySQL 内置方案**：`MAX_EXECUTION_TIME` hint

```sql
SELECT /*+ MAX_EXECUTION_TIME(5000) */ * FROM students WHERE ...
```

或在连接级别设置：

```python
async with pool.acquire() as conn:
    async with conn.cursor() as cur:
        await cur.execute("SET SESSION MAX_EXECUTION_TIME = 5000")  # 5秒超时
        await cur.execute(user_sql)
```

**Python 层面**：asyncio.wait_for 作为兜底

```python
result = await asyncio.wait_for(execute_sql(user_sql), timeout=10.0)
```

**结论：MySQL 只读用户权限 + sqlparse 预检 + MAX_EXECUTION_TIME 三层防护足够安全**。

---

## 调研点 3：OpenRouter API 集成

### API 调用方式

OpenRouter API 兼容 OpenAI API 格式，可直接使用 `openai` Python SDK：

```python
from openai import AsyncOpenAI

client = AsyncOpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.environ["OPENROUTER_API_KEY"],
)

response = await client.chat.completions.create(
    model="deepseek/deepseek-chat-v3-0324",
    messages=[
        {"role": "system", "content": "你是 SQL 教学助手..."},
        {"role": "user", "content": "分析这个 SQL 错误..."}
    ],
    temperature=0.3,
)
```

**结论：直接使用 openai SDK（AsyncOpenAI），改 base_url 即可**。无需额外封装 HTTP 客户端。

### 模型标识符

| 模型 | OpenRouter 模型 ID | 适用场景 | 成本 |
|------|-------------------|---------|------|
| **DeepSeek V3** | `deepseek/deepseek-chat-v3-0324` | 主力模型，中文错误分析 | 极低 |
| **Qwen 2.5** | `qwen/qwen-2.5-72b-instruct` | 备选模型 | 低 |

**推荐 DeepSeek V3 作为默认模型**：中文能力强、成本极低、响应速度快。

### 流式 vs 非流式

**结论：MVP 阶段使用非流式响应**。理由：
1. 教学反馈场景不需要逐字流式输出，用户可以等待完整回复
2. 非流式实现更简单，前端无需处理 SSE/WebSocket
3. LLM 回复通常在 2-5 秒内完成（反馈文本不长），用户体验可接受
4. 后续版本如需优化体验可升级为流式，接口改动很小

### 依赖

仅需 `openai` 包（`pip install openai`），它内部使用 `httpx` 做异步请求，与 FastAPI 生态兼容。

---

## 调研点 4：前端 SQL 编辑器

### 编辑器对比

| 特性 | CodeMirror 6 | Monaco Editor | Ace Editor |
|------|-------------|---------------|------------|
| 包体积 | ~150KB (gzip) | ~2MB+ (gzip) | ~300KB (gzip) |
| SQL 语法高亮 | 内置 `@codemirror/lang-sql` | 内置 SQL language | 内置 sql mode |
| 加载速度 | 快 | 慢（需加载大量模块） | 中等 |
| 移动端支持 | 好（专门优化） | 差 | 中等 |
| 自定义主题 | 灵活 | 灵活但复杂 | 灵活 |
| 维护状态 | 活跃（CM 作者持续维护） | 活跃（VS Code 团队） | 维护模式 |
| 适合场景 | 轻量嵌入、教学工具 | 重型 IDE、复杂编辑 | 中等复杂度 |

**结论：推荐 CodeMirror 6**。理由：
1. **最轻量**：教学场景不需要 IDE 级别的功能，150KB 包体积对页面加载友好
2. **SQL 支持完整**：`@codemirror/lang-sql` 提供语法高亮、自动补全、方言支持（可配置 MySQL 方言）
3. **模块化设计**：按需引入，不会引入不需要的功能
4. **移动端友好**：学生可能在手机上练习

### 集成方式

前端不使用框架（纯 HTML/CSS/JS），CodeMirror 6 可通过 CDN 引入：

```html
<!-- 通过 ESM CDN 引入 -->
<script type="module">
  import {EditorView, basicSetup} from "https://esm.sh/@codemirror/basic-setup"
  import {sql, MySQL} from "https://esm.sh/@codemirror/lang-sql"
  
  const editor = new EditorView({
    extensions: [basicSetup, sql({dialect: MySQL})],
    parent: document.getElementById("editor"),
  })
</script>
```

或者使用构建工具（如 Vite）打包。考虑到 MVP 是教学项目，**CDN 引入即可，无需构建工具链**。

---

## 调研点 5：结果集对比策略

### 行顺序处理

**策略：根据 SQL 是否包含 ORDER BY 决定是否忽略行顺序**

```python
def has_order_by(sql: str) -> bool:
    """检测 SQL 是否包含 ORDER BY 子句"""
    parsed = sqlparse.parse(sql.strip())[0]
    # 简单检测：SQL 大写后包含 ORDER BY
    return "ORDER BY" in sql.upper()

def compare_results(student_rows, answer_rows, student_sql: str) -> dict:
    if has_order_by(student_sql):
        # 有 ORDER BY：严格顺序对比
        match = student_rows == answer_rows
    else:
        # 无 ORDER BY：转为集合对比（忽略顺序）
        match = sorted(student_rows, key=str) == sorted(answer_rows, key=str)
    
    return {"match": match, "student_rows": student_rows, "answer_rows": answer_rows}
```

**注意**：题库中的标准答案 SQL 应在题目元数据中标注是否要求顺序（`order_matters: true/false`），比依赖 SQL 解析更可靠。

### 列名对比策略

**策略：对比列名集合，但允许别名差异**

```python
def compare_columns(student_cols, answer_cols) -> tuple[bool, str]:
    """
    对比列名：
    1. 列数量必须一致
    2. 列顺序必须一致（SELECT 的列顺序有语义）
    3. 列名可以不同（学生可能用不同别名）—— 但 MVP 阶段先要求完全一致简化实现
    """
    if len(student_cols) != len(answer_cols):
        return False, f"列数不匹配: 你的查询返回 {len(student_cols)} 列，期望 {len(answer_cols)} 列"
    return True, ""
```

**MVP 建议**：列数必须一致，列名不强制匹配（学生可能用不同别名），重点对比数据值。

### 数据类型宽松匹配

**策略：统一转为字符串后对比**

MySQL 返回的数据已经过驱动层类型转换（如 Decimal → Python Decimal，datetime → Python datetime）。为避免类型差异导致误判：

```python
def normalize_row(row: tuple) -> tuple:
    """将行数据标准化为字符串进行对比"""
    normalized = []
    for val in row:
        if val is None:
            normalized.append(None)
        elif isinstance(val, (int, float, Decimal)):
            # 数值统一为浮点字符串，去除尾零
            normalized.append(str(float(val)).rstrip('0').rstrip('.'))
        else:
            normalized.append(str(val).strip())
    return tuple(normalized)
```

**结论：统一转字符串是最简单可靠的方案**。对于教学场景精度要求不高，避免了 Decimal vs float、date format 等类型问题。

### 完整对比流程

```
用户提交 SQL
    ↓
预检（sqlparse 语句类型 + 危险关键字）
    ↓ 通过
执行用户 SQL → 获取 student_result
执行标准答案 SQL → 获取 answer_result
    ↓
对比列数
    ↓ 一致
标准化行数据（normalize_row）
    ↓
根据 order_matters 决定是否排序
    ↓
逐行对比
    ↓
返回 match/mismatch + 差异详情
```

---

## 技术栈总结

| 层级 | 技术选择 | 理由 |
|------|---------|------|
| 后端框架 | FastAPI | 异步、轻量、自动 API 文档 |
| MySQL 驱动 | asyncmy | 原生异步、内置连接池、活跃维护 |
| SQL 解析 | sqlparse | 轻量纯 Python，语句类型检测 |
| LLM 调用 | openai SDK + OpenRouter | 兼容 OpenAI 格式，改 base_url 即可 |
| LLM 模型 | DeepSeek V3（主） / Qwen 2.5（备） | 中文强、成本低 |
| 前端编辑器 | CodeMirror 6 | 最轻量、SQL 支持完整、移动端友好 |
| 前端框架 | 无框架（纯 HTML/CSS/JS） | MVP 教学项目，无需复杂前端工程 |
| 安全策略 | MySQL 只读用户 + sqlparse 预检 + 执行超时 | 三层防护 |
| ORM | 不使用 | 项目太轻量，ORM 是负担 |

### 核心依赖清单

```
fastapi
uvicorn[standard]
asyncmy
sqlparse
openai
pyyaml          # 题库配置文件
python-dotenv   # 环境变量管理
```

### 风险与注意事项

1. **asyncmy 兼容性**：需确认目标 MySQL 版本（5.7+ 或 8.0+）均兼容
2. **OpenRouter 稳定性**：教学演示场景需考虑 API 不可用时的降级策略（如显示固定模板反馈）
3. **并发安全**：多学生同时使用时连接池大小需合理设置（教学场景 maxsize=10 足够）
4. **CDN 可用性**：如果教室网络受限，CodeMirror 的 CDN 资源需提前下载本地化
