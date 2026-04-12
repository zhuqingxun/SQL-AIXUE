---
description: "产品需求文档: 用户账号管理与学情追踪"
status: archived
created_at: 2026-04-11T23:20:00
updated_at: 2026-04-12T00:35:00
archived_at: 2026-04-12T00:35:00
---

# 产品需求文档: 用户账号管理与学情追踪

## 1. 执行摘要

SQL-AIXUE 目前是一个匿名 SQL 练习平台,学生无需登录即可在真实 MySQL 环境中练习,但老师无法追踪班级学情,学生也没有可回顾的做题轨迹。本次迭代在**不破坏现有匿名练习流程**的前提下,新增账号体系、学情记录与老师管理后台,实现"贯穿学期的学情数据"与"学生个人错题本"两大核心价值。

核心价值主张:
- **对老师**: 贯穿学期的班级学情数据 + 学生个人详情(含每题 SQL 原文与 AI 解析) + 一键重置密码与班级管理
- **对学生**: 登录后自动记录做题流水,可回顾历次练习,自动生成错题本
- **对现有匿名用户**: 首页保留"游客模式",完全不触动原有 5 题练习流程

MVP 目标: 交付一位老师(带多班级) + 多班级学生注册登录 + 完整学情追踪 + 老师班级看板与学生详情 + 匿名模式共存。

## 2. 使命

### 使命声明

让 SQL 教学从"一次性练习"升级为"可追踪、可反馈、可回顾的学期学情闭环",让老师清楚每位学生的薄弱点,让学生看见自己的成长轨迹。

### 核心原则

1. **向后兼容**: 匿名练习流程必须完整保留,现有学生(含游客)零迁移成本
2. **可回滚的变更**: 所有数据库迁移脚本幂等可重复执行,可独立回滚
3. **数据永久保留**: 学期数据全量保存,不设归档/清理机制
4. **最小权限**: 学生只能看自己,老师能看所有学生;匿名模式完全不写库
5. **零依赖心智负担**: 不引入新框架,沿用 FastAPI + asyncmy + 纯 HTML/JS 技术栈

## 3. 目标用户

### 主要角色

| 角色 | 技术舒适度 | 主要诉求 | 痛点 |
|------|----------|---------|------|
| **学生** | 低到中等(非计算机专业也可能使用) | 做题 - 查看错题 - 回顾成长 | 没有错题本;看不到自己做过什么 |
| **老师** (单管理员账号) | 中等(熟悉 Excel/CSV) | 管理班级 - 追踪学情 - 定位薄弱点 | 无法知道哪些学生在练习;无法定位班级共性问题 |
| **游客** | 任意 | 不登录快速试用平台 | (现有使用场景,必须保留) |

### 关键用户需求

- **学生**: 账号注册简单(学号+姓名+密码)、密码忘记时能找老师重置、错题不用自己整理
- **老师**: CSV 批量导入学生、班级切换查看、学生详情能看到原始 SQL 和 AI 解析
- **系统**: 任何时候一次只有一个老师登录,权限严格隔离

## 4. MVP 范围

### 范围内

**核心功能**

- [x] 学生注册登录(学号+姓名+密码+班级下拉)
- [x] 学生首次登录强制改密(初始密码=学号)
- [x] 管理员账号(单账号,从环境变量初始化,首次登录强制改密)
- [x] 匿名模式共存(首页保留游客入口,完全不写库)
- [x] 老师班级 CRUD(软删除)
- [x] 老师 CSV 批量导入学生(两列:学号+姓名)
- [x] 老师一键重置学生密码(重置为学号,触发学生下次登录强制改密)
- [x] 老师移动学生班级
- [x] 老师停用/启用学生账号
- [x] 学生做题全量记录(会话级 + 每题级)
- [x] 学生个人中心(历次练习列表 + 动态错题本 + 修改密码)
- [x] 老师班级看板(学生表格 + 汇总统计 + 排序搜索)
- [x] 老师学生详情(基本信息 + 会话列表 + 每题可展开 SQL 原文与 AI 解析)

**技术**

- [x] 基于 FastAPI 添加 OAuth2 PasswordBearer 令牌认证(依赖注入)
- [x] 独立幂等 SQL 迁移脚本(新增表 + 给现有表加 user_id 外键)
- [x] 前端沿用纯 HTML/JS,不引入框架,CodeMirror 继续作为 SQL 编辑器
- [x] bcrypt 密码哈希(passlib)

**部署**

- [x] Railway 环境变量新增管理员初始账号相关变量
- [x] 迁移脚本在 Railway 部署时幂等执行

### 范围外

**功能**

- [ ] 邮箱/短信找回密码(忘记密码必须联系老师重置)
- [ ] 多老师权限隔离(只有单管理员账号)
- [ ] 班级邀请码、自动学期归档
- [ ] 排行榜/徽章/积分
- [ ] 并发登录限制、设备/IP 追踪
- [ ] 未完成会话恢复(已做题照常记录,但下次登录必须重新抽题)
- [ ] 学生自主换班
- [ ] 成长曲线折线图(P1)
- [ ] 题目难度聚合统计(P1)
- [ ] 数据导出 CSV/Excel(P1)
- [ ] 错题重做专项入口(P1)
- [ ] 自定义题量或难度(P1)

**技术**

- [ ] JWT Refresh Token(当日有效,过期要求重新登录即可)
- [ ] 多因子认证、OAuth 第三方登录
- [ ] 前端框架迁移(Vue/React)
- [ ] WebSocket 实时监控
- [ ] 审计日志(谁重置了谁密码)

## 5. 用户故事

### 学生故事

**故事 1 · 首次注册**
- 作为一名数据库课程的学生,我想要使用学号注册账号并选择我的班级,以便参与课程的统一学情追踪。
- 示例: 学生"张三,学号 20260001"首次访问 `/register`,输入学号 + 姓名 + 初始密码(默认与学号相同) + 下拉选择"2024 计科 1 班"(老师已创建),注册成功后跳转登录页。

**故事 2 · 首次登录强制改密**
- 作为学生,我想要在首次登录时被强制要求修改初始密码,以便我的账号免受默认密码风险。
- 示例: 学生使用学号 20260001 + 默认密码 20260001 登录,系统检测 `must_change_password=true`,跳转"修改密码"强制页面,改完后才能进入练习页。

**故事 3 · 登录后做题**
- 作为学生,我想要在登录后做题,做完后自动生成历次记录和错题本,以便期末复习。
- 示例: 学生完成 5 题 SQL 练习,退出练习页后进入"个人中心 > 历次练习"可看到这一次的得分与用时,"错题本"中自动列出 5 题中答错且未改正的题目。

**故事 4 · 查看错题本**
- 作为学生,我想要看到我最近一次答错且未改正的题目,以便集中攻克薄弱点。
- 示例: 学生查看错题本,看到 q003 最近一次错了但没改对,点击展开可看到自己提交的 SQL、AI 解析,以及题目详情。

**故事 5 · 匿名试用**
- 作为访客,我想要无需注册直接试用平台,以便快速了解功能。
- 示例: 访客点击首页"游客模式",跳转原有匿名练习流程,完整体验 5 题,后端完全不写库。

### 老师故事

**故事 6 · 管理员初始化**
- 作为老师,我想要使用环境变量中预置的管理员账号首次登录并被强制改密,以便保障后台安全。
- 示例: Railway 环境变量设置 `ADMIN_USERNAME=admin` / `ADMIN_DEFAULT_PASSWORD=admin`,首次部署后系统自动创建管理员,老师登录时被强制跳转修改密码页。

**故事 7 · 批量导入学生**
- 作为老师,我想要上传 CSV 文件批量添加学生到指定班级,以便学期初快速建档。
- 示例: 老师在"2024 计科 1 班"页面点击"导入 CSV",上传两列 `sno,sname` 的 CSV,系统一次导入 45 个学生,重复学号自动跳过并在结果中列出。

**故事 8 · 查看班级看板**
- 作为老师,我想要查看班级内每位学生的登录次数、做题会话数、总正确率、最近活跃时间,以便掌握班级学情。
- 示例: 老师打开"2024 计科 1 班"看板,看到学生列表按"最近活跃时间"降序,可搜索"张",可点击"正确率"列切换排序。

**故事 9 · 查看学生详情**
- 作为老师,我想要点击某个学生进入详情页,看到他每次会话的每题流水(含原始 SQL 和 AI 解析),以便针对性辅导。
- 示例: 老师点击"张三",进入详情页,看到 3 次会话倒序列表,点击第 2 次会话展开 5 道题的每题详情,继续点击 q003 展开,看到张三提交的 `SELECT * FROM student WHERE ssex='男'`(错)+ AI 解析文本"你漏了...".

**故事 10 · 重置密码**
- 作为老师,我想要一键重置某个学生密码为他的学号,以便处理学生忘记密码的情况。
- 示例: 学生李四忘记密码,老师在"学生详情"点击"重置密码",系统将密码设为李四的学号 20260002,`must_change_password` 标记为 true,学生下次登录必须改密。

## 6. 核心架构与模式

### 架构方法

保持 FastAPI 单体后端 + 纯 HTML/JS 前端的简洁架构。新增:

1. **鉴权层**: 引入 `app/services/auth.py`,统一处理密码哈希、token 签发、身份解析
2. **依赖注入**: `app/deps.py` 提供 `get_current_user`、`require_student`、`require_admin`
3. **数据模型扩展**: 新增 `users` / `classes` / `practice_sessions` / `question_attempts` 四张核心表
4. **向后兼容**: 现有 `student` / `course` / `sc` 表(教学数据)不触动;现有 `/api/practice/*` 改为可选鉴权,匿名依然可用

### 目录结构扩展

```
backend/app/
├── main.py                   # 新增 auth/classes/students/sessions/me 路由注册
├── config.py                 # 新增 ADMIN_USERNAME / ADMIN_DEFAULT_PASSWORD / JWT_SECRET
├── models.py                 # 新增 AuthModels/ClassModels/StudentModels/SessionDetailModels
├── deps.py                   # 新增 get_optional_user/get_current_user/require_student/require_admin
├── routers/
│   ├── practice.py           # 改造:支持匿名 + 登录态双模式
│   ├── auth.py               # 新增:注册/登录/登出/修改密码
│   ├── me.py                 # 新增:个人中心(历次练习/错题本/修改密码)
│   └── admin.py              # 新增:班级 CRUD/学生管理/CSV 导入/班级看板/学生详情
├── services/
│   ├── auth.py               # 新增:密码哈希、token 签发、token 验证
│   ├── session_store.py      # 新增:内存存储的会话 token -> user_id 映射(当日有效)
│   └── csv_import.py         # 新增:CSV 解析与学生批量建档
└── data/
    └── migrations/
        └── 001_user_accounts.sql  # 新增:幂等迁移脚本

frontend/
├── index.html                # 新增:login/register/me/admin 多视图(单文件多 section)
└── js/
    ├── app.js                # 重构:视图路由 + 认证状态检查
    ├── api.js                # 扩展:认证相关 API 封装
    ├── auth.js               # 新增:登录态存取(sessionStorage)
    └── admin.js              # 新增:老师后台交互
```

### 设计模式

- **依赖注入链**: FastAPI `Depends(oauth2_scheme)` → `get_current_user` → `require_student/admin`,失败抛 `401/403`
- **软删除**: `classes.deleted_at IS NULL` 过滤,保留历史数据
- **幂等迁移**: 全部 DDL 使用 `CREATE TABLE IF NOT EXISTS` 与 `ALTER TABLE ADD COLUMN IF NOT EXISTS`(MySQL 8 支持 `IF NOT EXISTS` on ADD COLUMN)
- **token 存储**: 简化为内存字典(server-side session),key 为随机 token,value 为 `{user_id, role, expires_at}`。**放弃 JWT**,避免无状态 JWT 在单机部署下的复杂性,且便于一键重置密码时立即使 token 失效
- **token 过期策略**: 每日 00:00(服务器时区)统一清理过期 token;新 token 过期时间 = 次日 00:00

## 7. 工具/功能

### 7.1 鉴权体系

- **密码哈希**: 使用 `passlib[bcrypt]`,`CryptContext(schemes=["bcrypt"])`
- **token 生成**: `secrets.token_urlsafe(32)` 产生随机 token
- **token 存储**: 模块级 `dict` 存储 `{token: {user_id, role, expires_at}}`,进程内有效。部署单实例 Railway 场景充分够用
- **token 过期**: 每次 `/api/auth/login` 时清理已过期项,新 token 过期时间 = 次日 `00:00:00`
- **首次登录强制改密**: `users.must_change_password=1` 时,登录返回特殊 flag,前端锁定所有页面仅允许修改密码页

### 7.2 班级管理

- **CRUD**: 新建/重命名/软删除(设置 `deleted_at`)/列出
- **默认"未知班"**: 数据库迁移脚本插入 `classes(id=1, name='未知班')`;不允许删除
- **学生注册时的班级选择**: 下拉列出所有 `deleted_at IS NULL` 的班级,默认选"未知班"

### 7.3 CSV 批量导入

- **格式**: 两列 `sno,sname`,支持 UTF-8 和带 BOM
- **校验**:
  - 学号长度和正则(沿用 `student.sno CHAR(8)` 约束)
  - 重复学号跳过,不中断导入
  - 姓名非空
- **结果**: 返回 `{imported: int, skipped: [{sno, reason}], total: int}`
- **初始密码**: 默认等于学号,`must_change_password=1`

### 7.4 练习追踪

**会话级字段** (`practice_sessions`):
- `id`、`user_id`(NULL=匿名)、`started_at`、`ended_at`、`status`(in_progress/completed/abandoned)、`score`、`total`

**每题级字段** (`question_attempts`):
- `id`、`session_id`、`question_id`、`question_title`、`difficulty`、`entered_at`、`submitted_at`、`student_sql`(MEDIUMTEXT)、`is_correct`、`ai_analysis`(MEDIUMTEXT)、`mysql_error`、`attempts_used`、`duration_seconds`

### 7.5 个人中心

- **历次练习**: 倒序列出 `practice_sessions`,每条显示 `started_at/score/total/duration/status`
- **错题本计算规则**: 按题 ID 聚合,查"最近一次提交时 `is_correct=0`"的所有题。实现上一个 SQL:

```sql
WITH latest_attempt AS (
  SELECT qa.*, ROW_NUMBER() OVER (PARTITION BY qa.question_id ORDER BY qa.submitted_at DESC) AS rn
  FROM question_attempts qa
  JOIN practice_sessions ps ON qa.session_id = ps.id
  WHERE ps.user_id = :uid AND qa.submitted_at IS NOT NULL
)
SELECT * FROM latest_attempt WHERE rn = 1 AND is_correct = 0;
```

### 7.6 老师班级看板

- 汇总指标: 登录次数(预留字段 `users.login_count`)、会话数、总题数、正确率、最近活跃(`users.last_active_at`)
- 所有指标由每次会话 finalize 时事务更新到 `users` 的预聚合字段,避免看板查询时全表扫描

### 7.7 老师学生详情

- 分页读取 `practice_sessions`,懒加载 `question_attempts`
- 展开某次会话时调用 `GET /api/admin/sessions/{session_id}/attempts` 获取每题详情

## 8. 技术栈

### 后端

| 类别 | 技术 | 版本 | 用途 |
|------|------|------|------|
| Web 框架 | FastAPI | 已在用 | 路由、依赖注入、OAuth2 |
| 异步 MySQL | asyncmy | 已在用 | 连接池、SQL 执行 |
| SQL 安全 | sqlparse | 已在用 | SQL 沙箱(不改动) |
| 密码哈希 | passlib[bcrypt] | **新增** | 密码哈希 |
| CSV 解析 | 标准库 csv | — | CSV 导入 |
| AI | openai (DeepSeek) | 已在用 | 错误讲解(不改动) |

### 前端

- 纯 HTML/JS/CSS + CodeMirror 6(不引入框架)
- `sessionStorage` 存 token(当日有效,符合需求)
- `fetch` 封装统一在 `js/api.js`

### 数据库

- MySQL 8.0+(已在用)
- 新增表: `classes`、`users`、`practice_sessions`、`question_attempts`
- 不改动: `student`、`course`、`sc`(教学练习数据)

### 环境变量(新增)

```bash
ADMIN_USERNAME=admin
ADMIN_DEFAULT_PASSWORD=admin
# JWT_SECRET 不需要(使用 server-side session)
```

## 9. 安全与配置

### 身份验证

- **方式**: OAuth2PasswordBearer + 自定义 token 存储(server-side session)
- **密码哈希**: bcrypt,12 轮,passlib 默认
- **token 失效**: 当日 24:00 过期;重置密码立即失效该用户所有 token;登出立即失效当前 token
- **首次登录强制改密**: login 接口返回 `{must_change_password: true, ...}`,前端立即跳到改密页,其他 API 返回 403 直到完成改密

### 权限矩阵

| API 路径 | 匿名 | 学生 | 管理员 | 备注 |
|---------|------|------|-------|------|
| `POST /api/auth/register` | allow | — | — | 学生注册 |
| `POST /api/auth/login` | allow | — | — | 通用登录 |
| `POST /api/auth/logout` | — | allow | allow | 登出自己的 token |
| `POST /api/auth/change-password` | — | allow | allow | 修改自己的密码 |
| `GET /api/auth/me` | — | allow | allow | 当前用户信息 |
| `POST /api/practice/start` | allow | allow | allow | 匿名不写库 |
| `POST /api/practice/submit` | allow | allow | allow | 登录态写 attempts |
| `POST /api/practice/skip` | allow | allow | allow | 同上 |
| `POST /api/practice/summary` | allow | allow | allow | 登录态 finalize 会话 |
| `GET /api/me/sessions` | — | allow | — | 学生历次练习 |
| `GET /api/me/sessions/{id}` | — | allow(owner) | — | 学生本人会话详情 |
| `GET /api/me/wrong-questions` | — | allow | — | 学生错题本 |
| `GET /api/admin/classes` | — | — | allow | 班级列表 |
| `POST /api/admin/classes` | — | — | allow | 创建班级 |
| `PATCH /api/admin/classes/{id}` | — | — | allow | 重命名 |
| `DELETE /api/admin/classes/{id}` | — | — | allow | 软删除 |
| `GET /api/admin/classes/{id}/students` | — | — | allow | 班级看板 |
| `POST /api/admin/classes/{id}/import-csv` | — | — | allow | 批量导入 |
| `POST /api/admin/classes/{id}/students` | — | — | allow | 单个添加 |
| `PATCH /api/admin/students/{sno}` | — | — | allow | 移班/停用/启用 |
| `POST /api/admin/students/{sno}/reset-password` | — | — | allow | 重置密码 |
| `GET /api/admin/students/{sno}` | — | — | allow | 学生详情 |
| `GET /api/admin/students/{sno}/sessions` | — | — | allow | 会话列表 |
| `GET /api/admin/sessions/{id}/attempts` | — | — | allow | 会话题目详情 |

### SQL 沙箱(不改动)

现有 `sqlparse` SQL 沙箱不触动,学生做题的 SQL 仍然只允许 SELECT,保持教学数据的只读。

### 配置管理

- `.env` 新增 `ADMIN_USERNAME`、`ADMIN_DEFAULT_PASSWORD`
- Railway 环境变量同步新增上述两项
- `config.py` 的 `Settings` 类扩展这两个字段

### 安全范围

**范围内**:
- 密码哈希存储、CSRF 通过 token 头部传递(不用 cookie)、SQL 注入防护(参数化查询)
- 管理员账号默认密码必须强制改密
- 重置密码立即使 token 失效

**范围外**:
- 密码复杂度只校验长度 >= 6
- 不做登录失败次数限制
- 不做 IP 白名单
- 不做 HTTPS 强制(由 Railway 统一处理)

## 10. API 规范

### 10.1 认证相关

#### `POST /api/auth/register`

**权限**: 匿名
**请求体**:
```json
{
  "sno": "20260001",
  "sname": "张三",
  "password": "20260001",
  "class_id": 1
}
```
**成功响应 200**:
```json
{
  "sno": "20260001",
  "sname": "张三",
  "class_id": 1,
  "class_name": "未知班"
}
```
**错误码**:
- 400: 参数无效(学号格式/姓名空/密码 < 6 位)
- 409: 学号已存在,请直接登录
- 404: 班级不存在或已删除

#### `POST /api/auth/login`

**权限**: 匿名
**请求体**:
```json
{"username": "20260001", "password": "20260001"}
```
**成功响应 200**:
```json
{
  "token": "xxxxxxxxxxxxxx",
  "role": "student",
  "sno": "20260001",
  "sname": "张三",
  "must_change_password": true,
  "expires_at": "2026-04-12T00:00:00"
}
```
**错误码**:
- 401: 学号或密码错误(统一错误消息)
- 403: 账号已停用
- 400: 参数无效

#### `POST /api/auth/logout`

**权限**: student / admin
**请求头**: `Authorization: Bearer <token>`
**响应 200**: `{"ok": true}`

#### `POST /api/auth/change-password`

**权限**: student / admin
**请求体**:
```json
{"old_password": "xxx", "new_password": "yyy"}
```
**成功响应 200**:
```json
{"ok": true, "must_change_password": false}
```
**错误码**:
- 401: old_password 错误
- 400: new_password 少于 6 位
- 400: 新密码与旧密码相同(可选)

#### `GET /api/auth/me`

**权限**: student / admin
**响应 200**(学生):
```json
{
  "role": "student",
  "sno": "20260001",
  "sname": "张三",
  "class_id": 1,
  "class_name": "未知班",
  "must_change_password": false
}
```
**响应 200**(管理员):
```json
{
  "role": "admin",
  "username": "admin",
  "must_change_password": false
}
```

### 10.2 练习改造(兼容匿名与登录态)

#### `POST /api/practice/start`

**权限**: 所有(允许匿名)
**请求头**: `Authorization: Bearer <token>`(可选)
**响应**: 与现有响应一致,额外添加 `"session_id_db": 123`(登录态时返回)
**改动要点**:
- 匿名: 完全不写库(沿用内存 session,不变)
- 登录态: 写 `practice_sessions(user_id, started_at, status='in_progress')`,返回数据库 session ID

#### `POST /api/practice/submit`

**权限**: 所有(允许匿名)
**请求体**: 沿用
**响应**: 沿用
**改动要点**:
- 匿名: 行为不变
- 登录态: 每次 submit 插入一行 `question_attempts`,记录 SQL 原文、AI 解析、持续时间(从 entered_at 到 submitted_at)

#### `POST /api/practice/skip`

- 登录态: 插入 `question_attempts(is_correct=0, student_sql=NULL, submitted_at=now)`

#### `POST /api/practice/summary`

- 登录态: 更新 `practice_sessions(ended_at=now, score=?, status='completed')`
- 登录态: 更新 `users(last_active_at, login_count 不变,session_count+=1)`

### 10.3 个人中心

#### `GET /api/me/sessions?page=1&size=20`

**权限**: student
**响应 200**:
```json
{
  "total": 5,
  "items": [
    {
      "id": 10,
      "started_at": "2026-04-10T14:00:00",
      "ended_at": "2026-04-10T14:15:23",
      "duration_seconds": 923,
      "score": 4,
      "total": 5,
      "status": "completed"
    }
  ]
}
```

#### `GET /api/me/sessions/{id}`

**权限**: student(owner 校验)
**响应 200**:
```json
{
  "session": {...},
  "attempts": [
    {
      "question_id": "q003",
      "question_title": "...",
      "difficulty": "easy",
      "is_correct": false,
      "student_sql": "SELECT * FROM student",
      "ai_analysis": "你漏了 WHERE 子句...",
      "attempts_used": 3,
      "duration_seconds": 120
    }
  ]
}
```

#### `GET /api/me/wrong-questions`

**权限**: student
**响应 200**: 学生最近一次答错且未改正的题目列表
```json
{
  "items": [
    {
      "question_id": "q003",
      "question_title": "按年龄条件查询",
      "difficulty": "easy",
      "last_submitted_at": "2026-04-10T14:12:00",
      "last_student_sql": "SELECT sname FROM student",
      "last_ai_analysis": "..."
    }
  ]
}
```

### 10.4 管理员 API

#### `GET /api/admin/classes`

**权限**: admin
**响应 200**:
```json
{
  "items": [
    {"id": 1, "name": "未知班", "student_count": 3, "deletable": false},
    {"id": 2, "name": "2024计科1班", "student_count": 45, "deletable": true}
  ]
}
```

#### `POST /api/admin/classes`

**请求体**: `{"name": "2024计科2班"}`
**响应 201**: `{"id": 3, "name": "2024计科2班"}`
**错误**: 409 班级名已存在

#### `PATCH /api/admin/classes/{id}`

**请求体**: `{"name": "新名字"}`
**错误**: 404 班级不存在 / 403 未知班不可改名

#### `DELETE /api/admin/classes/{id}`

软删除,设置 `deleted_at`
**错误**: 403 未知班不可删 / 409 班级内仍有未移走的学生

#### `GET /api/admin/classes/{id}/students?sort=last_active&order=desc&search=张`

**响应 200**:
```json
{
  "class": {"id": 2, "name": "2024计科1班"},
  "items": [
    {
      "sno": "20260001",
      "sname": "张三",
      "login_count": 5,
      "session_count": 3,
      "total_questions": 15,
      "correct_count": 11,
      "accuracy": 0.733,
      "last_active_at": "2026-04-10T14:15:23",
      "is_active": true
    }
  ]
}
```

#### `POST /api/admin/classes/{id}/import-csv`

**请求**: multipart/form-data,字段 `file` 为 CSV 文件
**响应 200**:
```json
{
  "total_rows": 50,
  "imported": 47,
  "skipped": [
    {"row": 3, "sno": "20260003", "reason": "学号已存在"},
    {"row": 20, "sno": "badsno", "reason": "学号格式无效"}
  ]
}
```

#### `POST /api/admin/classes/{id}/students`

**请求体**: `{"sno": "20260099", "sname": "李四"}`
**响应 201**: 同 student 对象
**错误**: 409 学号已存在

#### `PATCH /api/admin/students/{sno}`

**请求体**(所有字段可选):
```json
{"class_id": 2, "is_active": false, "sname": "张三三"}
```
**响应 200**: 更新后的学生对象

#### `POST /api/admin/students/{sno}/reset-password`

**响应 200**:
```json
{"ok": true, "new_password": "20260001"}
```
**副作用**: 更新 `users.password_hash`,设 `must_change_password=1`,立即使该用户所有 token 失效

#### `GET /api/admin/students/{sno}`

**响应 200**:
```json
{
  "sno": "20260001",
  "sname": "张三",
  "class_id": 2,
  "class_name": "2024计科1班",
  "is_active": true,
  "login_count": 5,
  "session_count": 3,
  "total_questions": 15,
  "correct_count": 11,
  "accuracy": 0.733,
  "last_active_at": "2026-04-10T14:15:23"
}
```

#### `GET /api/admin/students/{sno}/sessions?page=1&size=20`

**响应 200**: 与 `/api/me/sessions` 一致,但被管理员访问

#### `GET /api/admin/sessions/{id}/attempts`

**权限**: admin
**响应 200**:
```json
{
  "attempts": [{"question_id": "q003", "student_sql": "...", "ai_analysis": "..."}]
}
```

### 10.5 统一错误格式

```json
{"detail": "学号或密码错误"}
```
沿用 FastAPI `HTTPException` 默认格式,前端统一 toast 显示。

## 11. 数据模型

### 11.1 ER 关系

```
classes (1) ─┬─ (N) users
             │
users (1) ─┬─ (N) practice_sessions
           │
practice_sessions (1) ─── (N) question_attempts
```

### 11.2 建表 SQL

**注意**: 所有新表 + 现有 `student/course/sc` 不变。`users` 表的 `sno` 字段独立,不与教学数据的 `student.sno` 做外键约束(教学数据是 fixture,用户可能用相同学号注册,但两者是独立实体)。

```sql
-- 班级表
CREATE TABLE IF NOT EXISTS classes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(50) NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    deleted_at DATETIME NULL,
    UNIQUE KEY uk_classes_name_active (name, deleted_at)
) COMMENT='班级';

-- 用户表(学生 + 管理员合表)
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    role ENUM('student', 'admin') NOT NULL DEFAULT 'student',
    sno VARCHAR(32) NULL COMMENT '学号(学生唯一标识)',
    username VARCHAR(32) NULL COMMENT '管理员用户名',
    sname VARCHAR(50) NULL COMMENT '姓名',
    password_hash VARCHAR(255) NOT NULL,
    must_change_password TINYINT(1) NOT NULL DEFAULT 0,
    class_id INT NULL,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    login_count INT NOT NULL DEFAULT 0,
    session_count INT NOT NULL DEFAULT 0,
    total_questions INT NOT NULL DEFAULT 0,
    correct_count INT NOT NULL DEFAULT 0,
    last_active_at DATETIME NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_users_sno (sno),
    UNIQUE KEY uk_users_username (username),
    KEY idx_users_class (class_id),
    KEY idx_users_last_active (last_active_at),
    CONSTRAINT fk_users_class FOREIGN KEY (class_id) REFERENCES classes(id)
) COMMENT='用户(学生 + 管理员)';

-- 练习会话表
CREATE TABLE IF NOT EXISTS practice_sessions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_uuid VARCHAR(36) NOT NULL COMMENT '前端使用的 UUID(兼容匿名)',
    user_id INT NULL COMMENT 'NULL=匿名',
    started_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    ended_at DATETIME NULL,
    status ENUM('in_progress', 'completed', 'abandoned') NOT NULL DEFAULT 'in_progress',
    score INT NULL,
    total INT NOT NULL DEFAULT 5,
    duration_seconds INT NULL,
    UNIQUE KEY uk_sessions_uuid (session_uuid),
    KEY idx_sessions_user_started (user_id, started_at),
    CONSTRAINT fk_sessions_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
) COMMENT='练习会话';

-- 每题作答记录
CREATE TABLE IF NOT EXISTS question_attempts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_id INT NOT NULL,
    question_id VARCHAR(16) NOT NULL,
    question_title VARCHAR(200) NOT NULL,
    difficulty VARCHAR(16) NOT NULL,
    entered_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    submitted_at DATETIME NULL,
    student_sql MEDIUMTEXT NULL,
    is_correct TINYINT(1) NOT NULL DEFAULT 0,
    ai_analysis MEDIUMTEXT NULL,
    mysql_error TEXT NULL,
    attempts_used INT NOT NULL DEFAULT 0,
    duration_seconds INT NULL,
    KEY idx_attempts_session (session_id),
    KEY idx_attempts_question_submitted (question_id, submitted_at),
    CONSTRAINT fk_attempts_session FOREIGN KEY (session_id) REFERENCES practice_sessions(id) ON DELETE CASCADE
) COMMENT='每题作答记录';

-- 初始化默认"未知班"
INSERT INTO classes (id, name) VALUES (1, '未知班')
ON DUPLICATE KEY UPDATE name = name;

-- 初始化管理员占位(真实记录由应用启动时以环境变量创建,见迁移策略)
```

### 11.3 索引策略

| 表 | 索引 | 用途 |
|----|------|------|
| `users` | `uk_users_sno` | 登录时快速查学号 |
| `users` | `idx_users_class` | 班级看板按班级筛选 |
| `users` | `idx_users_last_active` | 班级看板默认按活跃时间排序 |
| `practice_sessions` | `idx_sessions_user_started` | 个人中心 + 老师学生详情倒序查询 |
| `question_attempts` | `idx_attempts_session` | 会话展开时查每题 |
| `question_attempts` | `idx_attempts_question_submitted` | 错题本按题 ID 聚合 + 难度统计(P1) |

### 11.4 应用启动时的初始化行为

`main.py` 的 `lifespan` 中,在 `create_pool()` 之后执行:

1. 读取 `ADMIN_USERNAME` / `ADMIN_DEFAULT_PASSWORD` 环境变量
2. 检查 `users` 表是否有 `role='admin'` 且 `username=?` 的记录
3. 如无,则 INSERT 一条,密码为环境变量值的 bcrypt 哈希,`must_change_password=1`
4. 有则跳过(不会重置已存在管理员的密码)

## 12. UI 页面结构

### 12.1 页面列表

| 路径(锚点) | 页面 | 可见角色 |
|---|---|---|
| `#/` | 首页(游客 vs 登录选择) | 所有 |
| `#/login` | 统一登录页 | 匿名 |
| `#/register` | 学生注册页 | 匿名 |
| `#/change-password-forced` | 强制改密页(首次登录) | student / admin |
| `#/change-password` | 普通修改密码页 | student / admin |
| `#/practice` | 现有练习流程(兼容匿名与登录) | 所有 |
| `#/me` | 学生个人中心 | student |
| `#/me/sessions` | 历次练习列表 | student |
| `#/me/sessions/:id` | 会话详情 | student |
| `#/me/wrong` | 错题本 | student |
| `#/admin` | 管理员后台首页(班级列表) | admin |
| `#/admin/classes/:id` | 班级看板 | admin |
| `#/admin/students/:sno` | 学生详情 | admin |

### 12.2 视图切换实现

- 单页 `index.html`,每个页面一个 `<section data-view="...">`,用 JS 监听 `hashchange` 切换显示
- `auth.js` 负责路由守卫:未登录访问 `#/me/*` 或 `#/admin/*` → 跳 `#/login`;`must_change_password` 用户访问除 `#/change-password-forced` 之外任何页面 → 跳强制改密
- 首页提供三个按钮: "学生登录"、"学生注册"、"游客试用"

### 12.3 关键交互流程

**流程 1 · 注册 → 登录 → 首次强制改密**

1. 首页 → 点"注册" → `#/register`
2. 填写学号 + 姓名 + 初始密码(默认自动填充学号) + 选班级
3. 提交成功 → toast "注册成功" → 跳 `#/login`
4. 输入学号 + 密码 → 后端返回 `must_change_password=true`
5. 前端存 token → 立即跳 `#/change-password-forced`(禁用任何其他导航)
6. 填旧密码(学号) + 新密码 → 成功 → 跳 `#/`
7. 点"开始练习" → 进入现有练习流程

**流程 2 · 学生查看错题本**

1. 练习页右上角有"个人中心"按钮
2. 点击 → `#/me` → 侧栏 "历次练习 | 错题本 | 修改密码"
3. 点"错题本" → 调用 `GET /api/me/wrong-questions`
4. 列表每条可展开: 题目描述 + 自己 SQL + AI 解析 + "重做此题"按钮(P1,本期仅跳转首页)

**流程 3 · 老师批量导入**

1. 管理员登录 → `#/admin`(班级列表)
2. 点某班级 → 看板 → 右上角"导入 CSV"
3. 模态框:上传文件 → 预览前 5 行 → 点"确认导入"
4. 后端处理 → 模态框显示结果:"导入 47 人,跳过 3 人(下载跳过明细 CSV)"
5. 关闭 → 看板自动刷新

**流程 4 · 老师重置密码**

1. 班级看板 → 点学生行 → 学生详情
2. 顶部"重置密码"按钮 → 确认框
3. 成功 → toast "已重置为学号 20260001,学生下次登录需改密"
4. 该学生的 token 立即在服务器被失效

### 12.4 样式

- 沿用现有 `css/style.css` 的设计语言(简洁卡片 + 蓝色主色)
- 管理员界面使用相同样式,区别通过顶部色条(admin 用深蓝 / 学生用浅蓝)区分

## 13. 业务规则精确定义

| 规则 | 实现要点 |
|------|---------|
| 登录会话时长 | token 过期时间 = 次日 00:00:00(服务器时区 Asia/Shanghai,从 config 读取默认值) |
| 密码强度 | 服务端用 `len(password) >= 6` 校验,前端同步显示规则提示 |
| 班级归属 | 注册时下拉列出所有未软删除的班级,默认选 `id=1` (未知班) |
| 停留时间 | entered_at = start_practice 或上一题 next 时前端记录;submitted_at = 后端插入 `question_attempts` 时的 `NOW()`;`duration_seconds` 为两者之差 |
| 多次做题 | 每次 `/api/practice/start` 都创建新 `practice_sessions`;错题本动态计算最近一次答错且未改正的题 |
| 练习组成 | 固定 3 易 + 2 中(不变) |
| 匿名模式 | 匿名访问 `/api/practice/*` 时,依赖 `get_optional_user` 返回 None,所有 DB 写入路径跳过 |
| 未完成会话 | 学生关闭浏览器后,该 `practice_sessions` 保留 `status='in_progress'`;下次登录访问 `/api/me/sessions` 会看到它;但"开始练习"一定创建新会话。作为 P1 处理: 每日 01:00 后台任务将超过 6 小时未 complete 的 session 标记为 `abandoned` |
| CSV 导入 | 两列 `sno, sname`(header 行可选,自动检测);UTF-8 BOM 容错;重复学号跳过并记录原因 |
| 初始密码策略 | 注册默认 = 学号(也允许用户自定义);老师重置 = 学号(强制) |
| 首次登录强制改密 | `users.must_change_password=1`;所有非 `/api/auth/*` 请求检查此 flag,为真时返回 403 `{detail: "must_change_password"}`;前端据此锁页面 |
| 老师可见数据 | 学生详情页展示 `student_sql` + `ai_analysis` + `duration_seconds`;不展示 IP / 设备 |
| 原始数据不可见项 | 不记录 `ip_address` / `user_agent` / `device_id` |

## 14. 实施阶段

### 阶段 1: 基础建设(预计 1 天)

**目标**: 数据库迁移 + 鉴权基础 + 管理员账号初始化可用

**交付物**:
- [x] 迁移脚本 `backend/app/data/migrations/001_user_accounts.sql` 创建四张表 + 初始化未知班
- [x] `app/services/auth.py` 实现密码哈希与 token 存储
- [x] `app/deps.py` 提供 `get_current_user` / `require_student` / `require_admin` 依赖
- [x] `app/config.py` 新增 `ADMIN_USERNAME` / `ADMIN_DEFAULT_PASSWORD`
- [x] `main.py` 启动时初始化管理员(如不存在)
- [x] `/api/auth/login` / `/api/auth/logout` / `/api/auth/change-password` / `/api/auth/me`

**验证**:
- 新鲜 MySQL 数据库上执行迁移脚本 → 四张表均存在
- 启动应用 → 日志显示"管理员账号已初始化"
- `curl POST /api/auth/login -d '{"username":"admin","password":"admin"}'` → 返回 token + `must_change_password=true`

### 阶段 2: 核心业务(预计 1-2 天)

**目标**: 学生注册 + 班级 CRUD + CSV 导入 + 练习追踪改造

**交付物**:
- [x] `/api/auth/register`
- [x] `/api/admin/classes` CRUD
- [x] `/api/admin/classes/{id}/students` / `/import-csv`
- [x] `/api/practice/start` / `submit` / `skip` / `summary` 改造为登录态写库
- [x] `users` 表的预聚合字段维护逻辑(每次 finalize session 时更新)

**验证**:
- 注册 → 登录 → 做一组练习 → 数据库中能看到 `practice_sessions` 与 `question_attempts` 各 5 行
- 匿名模式做题 → `practice_sessions` 表不产生新行

### 阶段 3: 前端整合(预计 1-2 天)

**目标**: 所有页面可用 + 路由守卫 + 完整交互闭环

**交付物**:
- [x] `frontend/index.html` 扩展为多 section
- [x] `frontend/js/auth.js` 登录态管理
- [x] `frontend/js/app.js` hash router
- [x] `frontend/js/admin.js` 老师后台交互
- [x] 登录 / 注册 / 强制改密 / 个人中心 / 错题本 / 班级看板 / 学生详情 七个页面
- [x] CSV 导入模态框

**验证**:
- 完整走通用户故事 1-10 的所有交互流程
- 匿名入口依然可以做题

### 阶段 4: 测试与文档(预计 0.5-1 天)

**目标**: 自动化测试 + 文档更新 + Railway 部署验证

**交付物**:
- [x] 单元测试(密码哈希、token 过期、CSV 解析、错题本查询)
- [x] 集成测试(注册-登录-做题-查询全链路)
- [x] 更新项目 `CLAUDE.md` 端点清单与环境变量
- [x] Railway 环境变量新增 `ADMIN_USERNAME` / `ADMIN_DEFAULT_PASSWORD`
- [x] 部署后烟雾测试(管理员登录 + 学生完整流程 + 匿名流程)

**验证**:
- `uv run python -m pytest tests/ -v` 全部通过
- Railway 生产环境能成功访问并执行各流程

## 15. 成功标准

### MVP 成功定义

学期开学时,老师能:
- 登录 Railway 上的 SQL-AIXUE,创建一个班级,CSV 导入 40 个学生
- 学生用学号登录后做题,学情完整写入数据库
- 老师能在班级看板看到学生做题次数、正确率、最近活跃
- 老师能点进任一学生详情页看到每次会话的每题 SQL 原文 + AI 解析
- 老师能一键重置学生密码

### 功能要求

- [x] 学生能注册、登录、做题、查看个人中心、查看错题本、修改密码
- [x] 老师能管理班级、导入 CSV、查看班级看板、查看学生详情、重置密码、停用/启用账号、移动班级
- [x] 匿名模式完全不写库,与登录态共存
- [x] 首次登录强制改密(学生 + 管理员一致)
- [x] 所有 API 带鉴权依赖,权限矩阵严格生效
- [x] 数据库迁移幂等,可重复执行

### 质量指标

- 测试覆盖率 >= 70%(关键路径 100%)
- 关键 API 响应 p95 < 500ms(单实例 Railway MySQL)
- 所有 API 有明确的 HTTP 状态码和错误消息

### 用户体验目标

- 学生首次注册到开始做题 ≤ 5 步
- 老师从登录到 CSV 导入完成 ≤ 4 步
- 所有错误以 toast 形式 2 秒内反馈

## 16. 验收标准

### 场景级验收

**场景 1 · 学生注册登录**
- [x] 学号已注册 → 返回 409 "已注册,请直接登录"
- [x] 班级下拉默认"未知班";已有班级按创建时间升序排列
- [x] 密码错误 → 统一返回 401 "学号或密码错误"
- [x] 首次登录 → 强制跳改密页,其他页面无法进入

**场景 2 · 老师班级管理**
- [x] 环境变量 `ADMIN_USERNAME=admin` / `ADMIN_DEFAULT_PASSWORD=admin` 可登录
- [x] 首次登录 admin → 强制改密
- [x] CSV 含 header 行和不含 header 行都能解析
- [x] CSV 重复学号跳过并在返回中列出原因
- [x] 软删除班级后,该班级不出现在下拉列表,历史会话数据保留

**场景 3 · 学生做题(登录态)**
- [x] 每次会话在 DB 产生一条 `practice_sessions`
- [x] 每题作答在 DB 产生一条 `question_attempts`,含 `student_sql` 和 `ai_analysis`
- [x] 中途关闭浏览器 → 下次访问个人中心可见到 `in_progress` 会话
- [x] "开始新练习" 永远创建新会话,不恢复旧会话
- [x] 会话 finalize 时 `users` 的预聚合字段同步更新

**场景 4 · 学生个人中心**
- [x] 历次练习按 `started_at` 倒序
- [x] 错题本仅展示"最近一次错且未改正"的题(同一题后续答对后从错题本消失)
- [x] 修改密码成功后旧 token 可继续使用(仅密码变更,不触发失效)

**场景 5 · 老师班级看板**
- [x] 支持按正确率/最近活跃/总题数排序
- [x] 搜索框支持按姓名或学号模糊匹配
- [x] "未知班"永远存在,不可删除,不可改名

**场景 6 · 老师学生详情**
- [x] 会话列表倒序 + 分页
- [x] 展开会话可见每题的 `student_sql` 和 `ai_analysis` 全文
- [x] 重置密码后该学生所有 token 失效
- [x] 停用账号后学生尝试登录返回 403

**场景 8 · 匿名模式共存**
- [x] 首页保留"游客试用"按钮
- [x] 游客做题 → `practice_sessions` 表不产生记录
- [x] 游客无法访问 `#/me` 和 `#/admin`

## 17. 非功能需求

### 17.1 安全

- 密码存储: bcrypt 哈希,无明文
- token: 随机 32 字节 URL-safe
- 重置密码立即失效受影响用户的所有 token
- 停用账号立即失效其所有 token
- CSRF: 使用 Authorization 头而非 cookie,天然免疫
- SQL 注入: 所有 DB 操作使用参数化查询

### 17.2 性能

- 班级看板利用 `users` 表预聚合字段,查询 O(班级学生数)
- 历次练习列表使用 `(user_id, started_at)` 索引,O(log n)
- 错题本查询使用窗口函数 + `question_attempts(question_id, submitted_at)` 索引
- 允许 Railway 单实例 + MySQL 单实例,无水平扩展需求

### 17.3 可维护性

- 所有新代码遵循现有 FastAPI + asyncmy 模式,不引入新模式
- 新路由文件 `auth.py` / `me.py` / `admin.py` 分离,避免 `practice.py` 膨胀
- 所有鉴权通过依赖注入统一,不在路由函数里手写 token 校验
- 迁移脚本单一文件,历史演进时新增 `002_xxx.sql` / `003_xxx.sql`

### 17.4 可测试性

- `app/services/auth.py` 的函数均为无状态可单测
- 模块级 token dict 在测试中可清空
- CSV 解析函数与路由解耦,可直接单测
- 测试 fixtures: `anonymous_client` / `student_client` / `admin_client`

## 18. 未来考虑

- 成长曲线折线图(P1,下一 MVP)
- 题目难度聚合统计(P1)
- 数据导出 CSV/Excel(P1)
- 错题重做专项入口(P1)
- 可选难度/题量(P1)
- 多老师多班权限(P2)
- 自动学期归档(P2)
- 忘记密码邮箱找回(P2)

## 19. 风险与缓解

| 风险 | 影响 | 缓解措施 |
|------|------|---------|
| 数据库迁移在 Railway 生产环境失败 | 高 | 迁移脚本幂等;本地先全量演练;Railway 预生产环境先跑 |
| 现有匿名练习流程被改坏 | 高 | 保留现有内存 session 逻辑,登录态代码走新分支;E2E 测试匿名流程 |
| 老师 CSV 导入重复学号处理错误导致数据污染 | 中 | 重复学号跳过 + 返回详细报告;导入前 DRY RUN 预览前 5 行 |
| 首次改密逻辑遗漏导致管理员被锁定 | 中 | 环境变量允许重置标志;提供命令行脚本手动 reset |
| token 内存存储在进程重启后全失效 | 低 | Railway 单实例部署下用户重新登录即可;不影响数据 |

## 20. 附录

### 20.1 相关文档

- 项目 `CLAUDE.md` — 项目约定与端口分配
- 全局 `~/.claude/CLAUDE.md` — 通用规范
- `~/.claude/rules/railway-deploy.md` — Railway 部署注意事项
- `rpiv/brainstorm-summary-user-accounts.md` — 需求摘要(来源)
- 现有 `backend/app/routers/practice.py` — 待改造的练习路由

### 20.2 关键依赖

- `passlib[bcrypt]` ~= 1.7.4 — 密码哈希
- FastAPI 内置 `OAuth2PasswordBearer` — token 依赖注入
- asyncmy + MySQL 8 — 异步数据库

### 20.3 项目根目录结构(新增部分)

```
backend/app/
├── deps.py                    (新增)
├── routers/
│   ├── auth.py                (新增)
│   ├── me.py                  (新增)
│   ├── admin.py               (新增)
│   └── practice.py            (改造)
├── services/
│   ├── auth.py                (新增)
│   ├── session_store.py       (新增)
│   └── csv_import.py          (新增)
└── data/
    └── migrations/
        └── 001_user_accounts.sql  (新增)

frontend/
├── index.html                 (扩展多视图)
├── js/
│   ├── app.js                 (重构路由)
│   ├── api.js                 (扩展)
│   ├── auth.js                (新增)
│   └── admin.js               (新增)
└── css/style.css              (扩展后台样式)

tests/
├── test_auth.py               (新增)
├── test_classes.py            (新增)
├── test_csv_import.py         (新增)
├── test_me_dashboard.py       (新增)
├── test_admin_dashboard.py    (新增)
└── test_practice_tracking.py  (新增)
```
