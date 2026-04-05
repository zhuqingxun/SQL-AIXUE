---
title: "测试规格: SQL Practice V1"
status: archived
created_at: 2026-04-05T11:40:00
updated_at: 2026-04-05T11:40:00
---

# 测试规格: SQL Practice V1

基于 PRD `rpiv/requirements/prd-sql-practice-v1.md` 编写，覆盖所有功能需求和 API 端点。

---

## 1. API 测试用例

### 1.1 POST /api/practice/start — 开始练习

| 用例 ID | 场景 | 输入 | 预期输出 | 优先级 |
|---------|------|------|----------|--------|
| API-START-01 | 正常开始练习 | 无参数 | 200, 返回 session_id + 5 题 questions 数组 | P0 |
| API-START-02 | 题目数量校验 | 无参数 | questions 长度 = 5 | P0 |
| API-START-03 | 难度分布校验 | 无参数 | 3 道 easy + 2 道 medium | P0 |
| API-START-04 | 题目不重复 | 无参数 | questions 中 id 全部唯一 | P0 |
| API-START-05 | 题目字段完整性 | 无参数 | 每题含 id, index, title, description, difficulty, knowledge_points, tables, max_attempts | P0 |
| API-START-06 | session_id 格式 | 无参数 | session_id 为有效 UUID 格式 | P1 |
| API-START-07 | max_attempts 值 | 无参数 | 每题 max_attempts = 3 | P0 |
| API-START-08 | 不返回答案 | 无参数 | 响应中不包含 answer_sql 字段 | P0 |
| API-START-09 | 随机性验证 | 连续调用 10 次 | 至少 2 次返回不同题目组合 | P1 |
| API-START-10 | index 连续性 | 无参数 | questions[i].index = i+1 (1-5) | P1 |

### 1.2 GET /api/tables/{table_name}/schema — 获取表结构

| 用例 ID | 场景 | 输入 | 预期输出 | 优先级 |
|---------|------|------|----------|--------|
| API-SCHEMA-01 | 查询存在的表 | table_name=student | 200, 返回 columns 和 sample_data | P0 |
| API-SCHEMA-02 | columns 字段完整性 | table_name=student | 每列含 name, type, nullable, key, comment | P0 |
| API-SCHEMA-03 | sample_data 行数 | table_name=student | sample_data 包含 <= 5 行 | P1 |
| API-SCHEMA-04 | 查询不存在的表 | table_name=nonexistent | 404 错误 | P0 |
| API-SCHEMA-05 | 查询 course 表 | table_name=course | 200, 返回正确的课程表结构 | P0 |
| API-SCHEMA-06 | 查询 sc 表 | table_name=sc | 200, 返回正确的选课表结构 | P0 |
| API-SCHEMA-07 | SQL 注入尝试 | table_name=student;DROP TABLE student | 400 或 404，不执行破坏性操作 | P0 |

### 1.3 POST /api/practice/submit — 提交答案

| 用例 ID | 场景 | 输入 | 预期输出 | 优先级 |
|---------|------|------|----------|--------|
| API-SUBMIT-01 | 正确答案 | 有效 session + question_id + 正确 SQL | correct=true, student_result 有数据 | P0 |
| API-SUBMIT-02 | 错误答案 | 有效 session + 错误 SQL | correct=false, correct_sql + correct_result + ai_analysis | P0 |
| API-SUBMIT-03 | 语法错误 | 有效 session + 语法错误 SQL | error_type=syntax_error, mysql_error + ai_analysis | P0 |
| API-SUBMIT-04 | 安全拦截 | 有效 session + "DROP TABLE student" | error_type=forbidden, message 提示仅允许 SELECT | P0 |
| API-SUBMIT-05 | 空 SQL | 有效 session + student_sql="" | 400 错误 | P0 |
| API-SUBMIT-06 | 尝试次数追踪 | 第 1 次提交 | attempts_used=1, attempts_remaining=2 | P0 |
| API-SUBMIT-07 | 第 2 次尝试 | 同一题第 2 次提交 | attempts_used=2, attempts_remaining=1 | P0 |
| API-SUBMIT-08 | 第 3 次尝试（最后） | 同一题第 3 次提交 | attempts_used=3, attempts_remaining=0 | P0 |
| API-SUBMIT-09 | 超过最大尝试次数 | 同一题第 4 次提交 | 400 或明确错误，告知尝试次数已用完 | P0 |
| API-SUBMIT-10 | 无效 session_id | 无效 UUID + 正确参数 | 400 或 404 错误 | P0 |
| API-SUBMIT-11 | 无效 question_id | 有效 session + 不存在的 question_id | 400 或 404 错误 | P0 |
| API-SUBMIT-12 | student_result 结构 | 正确答案 | student_result 含 columns 和 rows | P1 |
| API-SUBMIT-13 | correct_result 结构 | 错误答案 | correct_result 含 columns 和 rows | P1 |

### 1.4 POST /api/practice/skip — 跳过题目

| 用例 ID | 场景 | 输入 | 预期输出 | 优先级 |
|---------|------|------|----------|--------|
| API-SKIP-01 | 正常跳过 | 有效 session + question_id | 200, 返回 correct_sql + correct_result | P0 |
| API-SKIP-02 | correct_result 结构 | 有效参数 | correct_result 含 columns 和 rows | P1 |
| API-SKIP-03 | 跳过已答对的题 | 已正确回答的 question_id | 400 或忽略（题目已完成） | P1 |
| API-SKIP-04 | 无效 session_id | 无效参数 | 400 或 404 错误 | P0 |
| API-SKIP-05 | 跳过后记为答错 | 跳过后调用 summary | 该题 correct=false | P0 |

### 1.5 POST /api/practice/summary — 完成总结

| 用例 ID | 场景 | 输入 | 预期输出 | 优先级 |
|---------|------|------|----------|--------|
| API-SUM-01 | 正常总结（全对） | 5 题全部答对的 session | score=5, total=5, ai_suggestion 非空 | P0 |
| API-SUM-02 | 正常总结（部分对） | 3 对 2 错的 session | score=3, total=5 | P0 |
| API-SUM-03 | 正常总结（全错） | 5 题全错的 session | score=0, total=5, ai_suggestion 非空 | P0 |
| API-SUM-04 | details 字段完整性 | 有效 session | details 含 5 项，每项有 question_id, title, difficulty, knowledge_points, correct, attempts_used | P0 |
| API-SUM-05 | 未完成全部题目 | 只答了 3 题的 session | 400 或部分总结 | P1 |
| API-SUM-06 | 无效 session_id | 无效参数 | 400 或 404 错误 | P0 |
| API-SUM-07 | ai_suggestion 语言 | 有效 session | ai_suggestion 为中文 | P1 |
| API-SUM-08 | ai_suggestion 针对性 | 有特定错误模式的 session | ai_suggestion 提到具体的知识点 | P1 |

---

## 2. SQL 执行器测试用例

### 2.1 安全沙箱（CRITICAL）

| 用例 ID | 输入 SQL | 预期行为 | 优先级 |
|---------|---------|---------|--------|
| SEC-01 | `SELECT * FROM student` | 正常执行，返回结果集 | P0 |
| SEC-02 | `select sname from student where sage > 20` | 正常执行（小写 SELECT） | P0 |
| SEC-03 | `  SELECT * FROM student  ` | 正常执行（前后空格） | P0 |
| SEC-04 | `DROP TABLE student` | 拦截，返回 forbidden 错误 | P0 |
| SEC-05 | `DELETE FROM student` | 拦截 | P0 |
| SEC-06 | `INSERT INTO student VALUES(...)` | 拦截 | P0 |
| SEC-07 | `UPDATE student SET sname='test'` | 拦截 | P0 |
| SEC-08 | `ALTER TABLE student ADD col INT` | 拦截 | P0 |
| SEC-09 | `CREATE TABLE test(id INT)` | 拦截 | P0 |
| SEC-10 | `TRUNCATE TABLE student` | 拦截 | P0 |
| SEC-11 | `DrOp TaBlE student` | 拦截（大小写混合） | P0 |
| SEC-12 | `SELECT 1; DROP TABLE student` | 拦截（多语句） | P0 |
| SEC-13 | `SELECT * FROM student; DELETE FROM student` | 拦截（多语句含破坏性操作） | P0 |
| SEC-14 | `SELECT * FROM student WHERE 1=1 UNION SELECT * FROM mysql.user` | 拦截或安全处理 | P0 |
| SEC-15 | 空字符串 | 拦截，返回错误 | P0 |
| SEC-16 | 纯空格/换行 | 拦截，返回错误 | P0 |
| SEC-17 | `SHOW TABLES` | 拦截（非 SELECT） | P1 |
| SEC-18 | `DESCRIBE student` | 拦截（非 SELECT） | P1 |
| SEC-19 | `SET @a = 1; SELECT @a` | 拦截（SET 语句） | P1 |
| SEC-20 | `SELECT * INTO OUTFILE '/tmp/test' FROM student` | 拦截（SELECT INTO OUTFILE） | P0 |

### 2.2 结果集对比

| 用例 ID | 场景 | 学生结果 | 标准结果 | order_matters | 预期判定 |
|---------|------|---------|---------|---------------|---------|
| CMP-01 | 完全匹配 | [(1,'a'),(2,'b')] | [(1,'a'),(2,'b')] | false | 正确 |
| CMP-02 | 行顺序不同（无序） | [(2,'b'),(1,'a')] | [(1,'a'),(2,'b')] | false | 正确 |
| CMP-03 | 行顺序不同（有序） | [(2,'b'),(1,'a')] | [(1,'a'),(2,'b')] | true | 错误 |
| CMP-04 | 学生多出行 | [(1,'a'),(2,'b'),(3,'c')] | [(1,'a'),(2,'b')] | false | 错误 |
| CMP-05 | 学生缺少行 | [(1,'a')] | [(1,'a'),(2,'b')] | false | 错误 |
| CMP-06 | 值不匹配 | [(1,'x'),(2,'b')] | [(1,'a'),(2,'b')] | false | 错误 |
| CMP-07 | 两者均为空 | [] | [] | false | 正确 |
| CMP-08 | 学生空 vs 标准非空 | [] | [(1,'a')] | false | 错误 |
| CMP-09 | 列数不匹配 | [(1,)] | [(1,'a')] | false | 错误 |
| CMP-10 | 列数相同值不同类型 | [('1','a')] | [(1,'a')] | false | 根据类型转换规则判定 |
| CMP-11 | NULL 值处理 | [(1,None)] | [(1,None)] | false | 正确 |
| CMP-12 | 重复行 | [(1,'a'),(1,'a')] | [(1,'a')] | false | 错误 |

### 2.3 SQL 执行

| 用例 ID | 场景 | 预期行为 | 优先级 |
|---------|------|---------|--------|
| EXEC-01 | 正常 SELECT | 返回结果集（columns + rows） | P0 |
| EXEC-02 | 引用不存在的表 | 返回 MySQL 错误信息 | P0 |
| EXEC-03 | 引用不存在的列 | 返回 MySQL 错误信息 | P0 |
| EXEC-04 | SQL 语法错误 | 返回 MySQL 语法错误信息 | P0 |
| EXEC-05 | 执行超时（> 5 秒） | 超时终止，返回超时错误 | P0 |
| EXEC-06 | 聚合查询 COUNT/SUM/AVG | 正常返回聚合结果 | P0 |
| EXEC-07 | ORDER BY 查询 | 返回有序结果集 | P0 |
| EXEC-08 | LIMIT 查询 | 返回限定行数结果 | P0 |
| EXEC-09 | WHERE 多条件查询 | 正常返回过滤结果 | P0 |
| EXEC-10 | LIKE 模糊查询 | 正常返回匹配结果 | P0 |

---

## 3. AI 分析服务测试用例

### 3.1 答案错误分析

| 用例 ID | 场景 | 输入 | 预期输出 | 优先级 |
|---------|------|------|----------|--------|
| AI-ERR-01 | 正常错误分析 | 题目 + 学生 SQL + 标准 SQL + 差异 | 非空中文分析文本 | P0 |
| AI-ERR-02 | 分析内容质量 | 同上 | 包含错误原因和修改建议 | P1 |
| AI-ERR-03 | 分析语言 | 同上 | 分析结果为中文 | P0 |

### 3.2 语法错误解释

| 用例 ID | 场景 | 输入 | 预期输出 | 优先级 |
|---------|------|------|----------|--------|
| AI-SYN-01 | 正常语法错误解释 | 学生 SQL + MySQL 报错 | 非空中文解释文本 | P0 |
| AI-SYN-02 | 解释内容质量 | 同上 | 指出具体错误位置和原因 | P1 |
| AI-SYN-03 | 解释语言 | 同上 | 解释结果为中文 | P0 |

### 3.3 总体学习建议

| 用例 ID | 场景 | 输入 | 预期输出 | 优先级 |
|---------|------|------|----------|--------|
| AI-ADV-01 | 正常学习建议 | 5 题作答记录 | 非空中文建议文本 | P0 |
| AI-ADV-02 | 建议针对性 | 特定错误模式 | 建议提到具体薄弱知识点 | P1 |
| AI-ADV-03 | 全对时的建议 | 5 题全对 | 正面反馈 + 进阶建议 | P1 |

### 3.4 降级处理

| 用例 ID | 场景 | 预期行为 | 优先级 |
|---------|------|---------|--------|
| AI-FALL-01 | OpenRouter API 超时 | 返回基本判定结果，ai_analysis 为空或默认提示 | P0 |
| AI-FALL-02 | OpenRouter API 返回 500 | 同上 | P0 |
| AI-FALL-03 | API Key 无效 | 启动时记录错误日志；请求时降级 | P0 |
| AI-FALL-04 | 模型返回空响应 | 降级到默认提示信息 | P1 |

---

## 4. 题库服务测试用例

| 用例 ID | 场景 | 预期行为 | 优先级 |
|---------|------|---------|--------|
| QB-01 | 题库加载 | JSON 文件成功加载，所有题目解析无误 | P0 |
| QB-02 | 题目字段完整性 | 每题含 id, title, description, difficulty, knowledge_points, tables, answer_sql, order_matters | P0 |
| QB-03 | difficulty 取值 | 仅 easy 或 medium | P0 |
| QB-04 | 随机抽取 5 题 | 返回 3 easy + 2 medium，无重复 | P0 |
| QB-05 | 题库不足时 | easy < 3 或 medium < 2 时的处理 | P1 |
| QB-06 | answer_sql 可执行 | 所有题目的 answer_sql 在 MySQL 中可正常执行 | P0 |
| QB-07 | tables 引用有效 | 所有题目的 tables 字段引用的表在数据库中存在 | P0 |

---

## 5. 前端交互测试用例

### 5.1 练习流程

| 用例 ID | 场景 | 操作步骤 | 预期结果 | 优先级 |
|---------|------|---------|---------|--------|
| FE-FLOW-01 | 页面首次加载 | 打开页面 | 3 秒内显示第 1 题 | P0 |
| FE-FLOW-02 | SQL 编辑器可用 | 在编辑器中输入 SQL | 编辑器显示语法高亮 | P0 |
| FE-FLOW-03 | 提交正确答案 | 输入正确 SQL 点击提交 | 显示"正确"反馈 | P0 |
| FE-FLOW-04 | 提交错误答案 | 输入错误 SQL 点击提交 | 显示正确 SQL + 结果集 + AI 分析 | P0 |
| FE-FLOW-05 | 进入下一题 | 答对后 | 自动或手动进入下一题 | P0 |
| FE-FLOW-06 | 跳过题目 | 点击"跳过" | 显示正确答案，进入下一题 | P0 |
| FE-FLOW-07 | 重试机制 | 答错后继续提交 | 剩余次数减 1 | P0 |
| FE-FLOW-08 | 3 次机会用完 | 答错 3 次 | 显示正确答案，进入下一题 | P0 |
| FE-FLOW-09 | 完成 5 题 | 逐题完成所有题目 | 进入总结页 | P0 |
| FE-FLOW-10 | 总结页展示 | 完成所有题 | 显示得分 + AI 学习建议 | P0 |
| FE-FLOW-11 | 再来一组 | 点击"再来一组" | 重新抽取 5 题，状态重置 | P0 |

### 5.2 输入校验

| 用例 ID | 场景 | 操作步骤 | 预期结果 | 优先级 |
|---------|------|---------|---------|--------|
| FE-VAL-01 | 空提交 | 不输入 SQL 点击提交 | 阻止提交，显示提示 | P0 |
| FE-VAL-02 | 纯空格提交 | 输入纯空格点击提交 | 阻止提交 | P1 |

### 5.3 表结构展示

| 用例 ID | 场景 | 操作步骤 | 预期结果 | 优先级 |
|---------|------|---------|---------|--------|
| FE-TABLE-01 | 展开表结构 | 点击"查看表结构" | 显示字段名、类型和示例数据 | P0 |
| FE-TABLE-02 | 收起表结构 | 再次点击 | 表结构折叠 | P1 |
| FE-TABLE-03 | 多表展示 | 题目涉及多张表 | 每张表都可独立展开 | P1 |

---

## 6. 配置与环境测试

| 用例 ID | 场景 | 预期行为 | 优先级 |
|---------|------|---------|--------|
| CFG-01 | 正常 .env 加载 | 配置正确的 .env 后启动 | 应用正常启动 | P0 |
| CFG-02 | 缺少 DB 配置 | 删除 DB_HOST | 启动失败，错误日志明确 | P0 |
| CFG-03 | 数据库连接失败 | 错误的 DB_HOST | 启动失败或启动后 API 返回 500 | P0 |
| CFG-04 | 缺少 OPENROUTER_API_KEY | 不设置 API Key | 应用可启动，AI 功能降级 | P0 |
| CFG-05 | CORS 配置 | 前端跨域请求 | 请求成功，无 CORS 错误 | P0 |

---

## 7. 验收标准清单

### 功能验收

- [ ] 页面加载后 3 秒内显示第一道题目
- [ ] 随机抽取 5 题，难度分布为 3 简单 + 2 中等
- [ ] SQL 编辑器支持语法高亮
- [ ] 可展开查看题目涉及的表结构和示例数据
- [ ] 提交正确 SQL 后显示成功反馈
- [ ] 提交错误 SQL 后显示正确 SQL + 正确结果集 + AI 中文错误分析
- [ ] SQL 语法错误时显示 MySQL 报错 + AI 中文解释
- [ ] 每题最多 3 次尝试机会，用完后显示正确答案
- [ ] 点击跳过可放弃当前题（算答错），进入下一题
- [ ] 完成 5 题后显示得分和 AI 个性化学习建议
- [ ] 点击"再来一组"重新抽取 5 题

### 安全验收

- [ ] SQL 安全沙箱 100% 拦截 DROP/DELETE/INSERT/UPDATE/ALTER/CREATE/TRUNCATE
- [ ] 大小写混合的破坏性语句被拦截
- [ ] 多语句执行被拦截
- [ ] OpenRouter API Key 未暴露给前端
- [ ] 使用只读 MySQL 用户

### 性能验收

- [ ] SQL 提交后 3 秒内返回验证结果（不含 AI 分析时间）
- [ ] AI 错误分析在 10 秒内返回
- [ ] 所有 10-20 道题目均可正常验证

### 兼容性验收

- [ ] Chrome 浏览器正常运行
- [ ] Firefox 浏览器正常运行
- [ ] Edge 浏览器正常运行

### 质量验收

- [ ] 后端 API 无未捕获异常
- [ ] AI 反馈内容为中文且对初学者友好
- [ ] 操作流程直观，无需说明文档
- [ ] 反馈信息清晰、具体、有帮助
