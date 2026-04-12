---
description: "测试规格: 用户账号管理与学情追踪"
status: archived
created_at: 2026-04-12T00:10:00
updated_at: 2026-04-12T00:35:00
archived_at: 2026-04-12T00:35:00
---

# 测试规格: 用户账号管理与学情追踪

基于 `rpiv/requirements/prd-user-accounts.md` 第 10/11/13/16 节,覆盖 PRD 所有 API 端点的正常路径、异常输入、边界、权限校验、安全用例。

## 用例编号规范

- `AUTH-*`: 认证相关(10.1)
- `PRAC-*`: 练习改造兼容性(10.2)
- `ME-*`: 学生个人中心(10.3)
- `ADM-*`: 管理员接口(10.4)
- `MIG-*`: 数据库迁移
- `SCE-*`: 场景级端到端(对应 PRD 第 16 节)
- `SEC-*`: 安全(横切认证/越权/注入)

## 通用测试数据与 fixture 约定

- `admin_fresh_token`: 管理员刚部署,未改初始密码,`must_change_password=true`
- `admin_token`: 管理员已完成首次改密
- `student_alice_token` / `student_bob_token`: 两名学生在不同班级,已完成改密
- `student_new_token`: 刚注册的学生,未改密
- `student_disabled_token`: 已被停用的学生
- `expired_token`: 时间戳已过期的 token
- `tampered_token`: 签名/格式被篡改的 token
- `seeded_class_1`: 默认未知班(id=1)
- `seeded_class_2`: 测试班"2024 计科 1 班"
- `seeded_session_completed_alice`: alice 一次完整的 5 题会话(3 对 2 错)
- `seeded_session_inprogress_alice`: alice 一次未完成会话

---

## 1. 认证 API(AUTH-*)

### 1.1 POST /api/auth/register

| ID | 场景 | 输入 | 期望 |
|----|------|------|------|
| AUTH-REG-01 | 正常注册到未知班 | `sno=20260001, sname=张三, password=20260001, class_id=1` | 200, 返回 user 对象含 class_name="未知班" |
| AUTH-REG-02 | 正常注册到已存在班级 | `class_id=seeded_class_2.id` | 200, class_name="2024 计科 1 班" |
| AUTH-REG-03 | 学号已存在 | 重复 AUTH-REG-01 | 409, detail 含"已注册" |
| AUTH-REG-04 | 班级不存在 | `class_id=99999` | 404 |
| AUTH-REG-05 | 班级已软删除 | 先软删 class_2,再注册 class_id=2 | 404 |
| AUTH-REG-06 | 学号格式无效 | `sno=badsno`(非 8 位数字或违反 CHAR(8)) | 400 |
| AUTH-REG-07 | 姓名为空 | `sname=""` | 400 |
| AUTH-REG-08 | 密码少于 6 位 | `password=12345` | 400 |
| AUTH-REG-09 | 密码恰好 6 位(边界) | `password=123456` | 200 |
| AUTH-REG-10 | 缺少必填字段 | 请求体缺 `class_id` | 422(FastAPI 默认) |
| AUTH-REG-11 | `class_id` 类型错误 | `class_id="abc"` | 422 |
| AUTH-REG-12 | 安全:SQL 注入学号 | `sno=1'; DROP TABLE users;--` | 400 或入库但参数化 users 表未被破坏 |
| AUTH-REG-13 | 安全:学号带脚本 | `sno=<script>alert(1)</script>` | 400 |
| AUTH-REG-14 | 注册后 users 表写入 `password_hash`,明文不存储 | 任一有效注册 | 查询表 password_hash 以 `$2b$` 开头,且不等于明文 |
| AUTH-REG-15 | 默认 `must_change_password=0` | AUTH-REG-01 后查库 | `must_change_password` 为 0(学生注册自主选密码,不强制改) |
| AUTH-REG-16 | 同一学号在两个班同时注册(并发) | 两次并发请求 | 只有一次成功,另一次 409 |

### 1.2 POST /api/auth/login

| ID | 场景 | 输入 | 期望 |
|----|------|------|------|
| AUTH-LOG-01 | 学生正常登录 | alice 正确学号+密码 | 200, token 非空, role=student, must_change_password=false, expires_at=次日 00:00 |
| AUTH-LOG-02 | 管理员首次登录 | admin/admin | 200, role=admin, must_change_password=true |
| AUTH-LOG-03 | 密码错误 | alice 学号+错密码 | 401, detail="学号或密码错误" |
| AUTH-LOG-04 | 学号不存在 | 未注册学号 | 401, **同样错误消息**(不泄露学号是否存在) |
| AUTH-LOG-05 | 账号已停用 | `student_disabled_token` 所属学生 | 403, detail 含"已停用" |
| AUTH-LOG-06 | 缺字段 | 无 password | 422 |
| AUTH-LOG-07 | 空字符串密码 | `password=""` | 401(不能作为有效密码登录) |
| AUTH-LOG-08 | token 过期时间正确 | 学生登录 | `expires_at` == 次日 00:00:00(Asia/Shanghai) |
| AUTH-LOG-09 | 安全:SQL 注入 | `username=' OR '1'='1, password=anything` | 401, 不登录成功 |
| AUTH-LOG-10 | 安全:密码比对常量时间 | mock timing | 正确/错误密码的响应时间方差小于阈值(弱断言或仅文档化) |
| AUTH-LOG-11 | 同一账号多次登录 | 连续 2 次 login | 返回不同 token,旧 token 仍有效(PRD 未要求互踢) |
| AUTH-LOG-12 | 登录后 `login_count` +1 | login 前后查库 | 字段递增 |
| AUTH-LOG-13 | 日志不含明文密码 | mock logger | 捕获日志,不包含 `password` 明文值 |

### 1.3 POST /api/auth/logout

| ID | 场景 | 输入 | 期望 |
|----|------|------|------|
| AUTH-OUT-01 | 学生登出 | 带 student_alice_token | 200, `{ok: true}` |
| AUTH-OUT-02 | 登出后 token 失效 | logout 后再用同 token 调 `/api/auth/me` | 401 |
| AUTH-OUT-03 | 无 token | 不带 Authorization | 401 |
| AUTH-OUT-04 | 乱码 token | Authorization: Bearer xxxfake | 401 |
| AUTH-OUT-05 | 已过期 token | expired_token | 401 |
| AUTH-OUT-06 | 管理员登出 | admin_token | 200 |
| AUTH-OUT-07 | 其他用户的 token 不受影响 | alice logout 后 bob 仍可调接口 | bob 正常 |

### 1.4 POST /api/auth/change-password

| ID | 场景 | 输入 | 期望 |
|----|------|------|------|
| AUTH-CHG-01 | 首次改密:正常路径 | student_new_token, old=学号, new=newpass1 | 200, `must_change_password=false` |
| AUTH-CHG-02 | 非首次改密:正常 | student_alice, old=正确, new=新密 | 200 |
| AUTH-CHG-03 | 旧密码错误 | old 随便填 | 401 |
| AUTH-CHG-04 | 新密码少于 6 位 | new=12345 | 400 |
| AUTH-CHG-05 | 新密码恰好 6 位(边界) | new=abcdef | 200 |
| AUTH-CHG-06 | 新旧相同(可选) | new=old | 200 或 400(按实现选择,PRD 标可选) |
| AUTH-CHG-07 | 未登录改密 | 无 token | 401 |
| AUTH-CHG-08 | 首次登录 token 改密后 `must_change_password=0` | 执行 AUTH-CHG-01 后查库 | 字段为 0 |
| AUTH-CHG-09 | 改密后旧 token 仍可用(按 PRD 场景 4) | AUTH-CHG-02 后用原 token | 仍 200(修改密码不触发 token 失效) |
| AUTH-CHG-10 | 改密后 password_hash 已更新 | 前后 hash 对比 | 不同 |
| AUTH-CHG-11 | 安全:SQL 注入 new_password | `new="'; DROP TABLE users; --"` | 200 或 400,users 表未被破坏 |
| AUTH-CHG-12 | 日志不含新旧密码明文 | mock logger | 无明文出现 |

### 1.5 GET /api/auth/me

| ID | 场景 | 输入 | 期望 |
|----|------|------|------|
| AUTH-ME-01 | 学生 me | student_alice_token | 200, role=student, sno/sname/class_id/class_name/must_change_password |
| AUTH-ME-02 | 管理员 me | admin_token | 200, role=admin, username |
| AUTH-ME-03 | 无 token | 无 Authorization | 401 |
| AUTH-ME-04 | 过期 token | expired_token | 401 |
| AUTH-ME-05 | 篡改 token | tampered_token | 401 |
| AUTH-ME-06 | 首次登录 token:`must_change_password=true` | student_new_token | 200, `must_change_password=true`(允许访问,前端据此跳转) |

---

## 2. 练习改造兼容性(PRAC-*)

### 2.1 POST /api/practice/start

| ID | 场景 | 输入 | 期望 |
|----|------|------|------|
| PRAC-ST-01 | 匿名 start | 无 token | 200, 返回 session_uuid 和题目;**db 无新 practice_sessions 行** |
| PRAC-ST-02 | 学生 start | student_alice_token | 200, 返回 `session_id_db` 字段;db 有新 `practice_sessions(user_id=alice)` 且 `status='in_progress'` |
| PRAC-ST-03 | 管理员 start | admin_token | 200, 允许管理员也能做题(按 PRD 权限矩阵) |
| PRAC-ST-04 | 已停用学生 start | student_disabled_token | 403 |
| PRAC-ST-05 | 首次改密未完成学生 start | student_new_token | 403, detail=must_change_password(PRD 13 节:非 /auth/* 请求被拦截) |
| PRAC-ST-06 | 过期 token start | expired_token | 401 或 作为匿名处理(按 PRD get_optional_user 行为确认,推荐 401) |

### 2.2 POST /api/practice/submit

| ID | 场景 | 输入 | 期望 |
|----|------|------|------|
| PRAC-SB-01 | 匿名 submit | 正确 SQL, 无 token | 200, 正确/错误结果返回;**db 无新 question_attempts 行** |
| PRAC-SB-02 | 学生 submit 正确 | student, 正确 SQL | 200, 正确, db 有新 `question_attempts(is_correct=1, student_sql=原文, ai_analysis 为空)` |
| PRAC-SB-03 | 学生 submit 错误 | student, 错 SQL | 200, 错, db 中 `is_correct=0`, `ai_analysis` 非空 |
| PRAC-SB-04 | 学生 submit 非 SELECT | `DROP TABLE student` | 200 或 400 ,但 SQL 沙箱拦截,db 中记录 `student_sql` 与拦截原因 |
| PRAC-SB-05 | 学生 submit 超时 SQL | mock 执行超时 | 200, attempt 记录 `mysql_error` 含超时信息 |
| PRAC-SB-06 | 学生 `duration_seconds` 正确 | submit 后查库 | 等于 entered_at ~ submitted_at 秒差 |
| PRAC-SB-07 | 学生 submit 多次同一题 | 同 session 内对 q003 连续 3 次错 | db 中有 3 条 q003 的 question_attempts |
| PRAC-SB-08 | 停用用户 submit | disabled_token | 403 |
| PRAC-SB-09 | 首次改密用户 submit | new_token | 403 |

### 2.3 POST /api/practice/skip

| ID | 场景 | 输入 | 期望 |
|----|------|------|------|
| PRAC-SK-01 | 匿名 skip | 无 token | 200, db 无新 attempts |
| PRAC-SK-02 | 学生 skip | 登录态 | 200, db 新 attempt `is_correct=0, student_sql=NULL, submitted_at=NOW()` |
| PRAC-SK-03 | skip 计入错题本判定 | skip 后查错题本 | 该题出现在错题本 |

### 2.4 POST /api/practice/summary

| ID | 场景 | 输入 | 期望 |
|----|------|------|------|
| PRAC-SM-01 | 匿名 summary | 无 token | 200, db 无更新 |
| PRAC-SM-02 | 学生 summary | 登录态完成 5 题 | 200, db `practice_sessions.status=completed, ended_at, score, duration_seconds` 均已填 |
| PRAC-SM-03 | finalize 后 users 表预聚合更新 | summary 后查 users | `session_count+=1, total_questions+=5, correct_count 正确累加, last_active_at 更新` |
| PRAC-SM-04 | finalize 幂等 | 对同一 session 调用两次 | 第二次返回 409 或无副作用(不重复累加 users 字段) |
| PRAC-SM-05 | 跨用户 session id 被拒 | alice 用 bob 的 session_id 调 summary | 403 或 404 |

---

## 3. 个人中心(ME-*)

### 3.1 GET /api/me/sessions

| ID | 场景 | 输入 | 期望 |
|----|------|------|------|
| ME-S-01 | 空列表 | 新学生 | 200, `total=0, items=[]` |
| ME-S-02 | 倒序 | alice 已完成 3 次 + 1 次 in_progress | 200, `total=4`, items 按 `started_at desc` |
| ME-S-03 | 分页 | 30 个 session, page=2, size=10 | 200, items 长度 10, 对应第 11~20 |
| ME-S-04 | 未登录 | 无 token | 401 |
| ME-S-05 | 管理员访问 `/api/me/*` | admin_token | 403(按权限矩阵仅 student) |
| ME-S-06 | 停用用户 | disabled_token | 403 |
| ME-S-07 | 参数边界 page=0 | page=0 | 400 或归一化为 1 |
| ME-S-08 | 参数边界 size > max | size=10000 | 400 或归一化为上限 |

### 3.2 GET /api/me/sessions/{id}

| ID | 场景 | 输入 | 期望 |
|----|------|------|------|
| ME-D-01 | 正常:自己的 session | alice, 自己的 session_id | 200, attempts 全部 |
| ME-D-02 | **越权读他人 session** | alice, bob 的 session_id | **403**(不能返回 404,避免探测) |
| ME-D-03 | session 不存在 | 不存在 id | 404 |
| ME-D-04 | 未登录 | 无 token | 401 |
| ME-D-05 | 匿名 session(user_id=null) 任何学生都读不到 | 先用匿名流程产生匿名 session,alice 用 id 调 | 403 或 404 |

### 3.3 GET /api/me/wrong-questions

| ID | 场景 | 输入 | 期望 |
|----|------|------|------|
| ME-W-01 | 空错题本 | 新学生 | 200, items=[] |
| ME-W-02 | 错题聚合正确 | alice: q001 错→对,q002 错,q003 对→错 | items 含 q002 和 q003,不含 q001 |
| ME-W-03 | 同一题多次错 | q002 错了 5 次 | items 中 q002 出现 **一次**(按 question_id 去重) |
| ME-W-04 | 返回最近一次提交信息 | items[0] | 含 last_submitted_at / last_student_sql / last_ai_analysis |
| ME-W-05 | skip 算错题 | alice 只 skip 过 q004 | q004 出现在错题本 |
| ME-W-06 | 未完成会话中的答题也计入 | in_progress 里 q005 错 | q005 出现 |
| ME-W-07 | 未登录 | 无 token | 401 |
| ME-W-08 | 停用用户 | disabled_token | 403 |

---

## 4. 管理员 API(ADM-*)

### 4.1 班级 CRUD

| ID | 场景 | 输入 | 期望 |
|----|------|------|------|
| ADM-CL-01 | GET classes 正常 | admin_token | 200, items 含"未知班"(deletable=false) |
| ADM-CL-02 | 学生访问 GET classes | student_token | 403 |
| ADM-CL-03 | 未登录访问 | 无 token | 401 |
| ADM-CL-04 | 创建班级正常 | `name=2024计科2班` | 201, 返回 id + name |
| ADM-CL-05 | 创建重复名 | 重复 ADM-CL-04 | 409 |
| ADM-CL-06 | 创建空名 | `name=""` | 400 |
| ADM-CL-07 | 创建超长名 | `name=<51 chars>` | 400 |
| ADM-CL-08 | PATCH 重命名 | `{name: "新名字"}` | 200 |
| ADM-CL-09 | PATCH 未知班 | class_id=1 | 403 |
| ADM-CL-10 | PATCH 不存在 | id=99999 | 404 |
| ADM-CL-11 | DELETE 软删除 | 有效班级 id | 200, db 中 `deleted_at 非空` |
| ADM-CL-12 | DELETE 未知班 | id=1 | 403 |
| ADM-CL-13 | DELETE 含学生的班级 | 班级有未移走学生 | 409 |
| ADM-CL-14 | 软删除后历史数据保留 | 查询该班学生历史 session | 可查到 |
| ADM-CL-15 | 安全:SQL 注入 name | `name="'; DROP TABLE classes;--"` | 创建成功或 400,表未被破坏 |

### 4.2 班级看板 GET /api/admin/classes/{id}/students

| ID | 场景 | 输入 | 期望 |
|----|------|------|------|
| ADM-DB-01 | 正常班级看板 | 有 5 学生 | 200, items 长度 5,每项含全部聚合字段 |
| ADM-DB-02 | 排序 last_active desc | ?sort=last_active&order=desc | items 按降序 |
| ADM-DB-03 | 排序 accuracy asc | ?sort=accuracy&order=asc | 升序 |
| ADM-DB-04 | 搜索按姓名 | ?search=张 | 仅返回姓名含"张"的学生 |
| ADM-DB-05 | 搜索按学号 | ?search=20260 | 仅返回学号前缀匹配的学生 |
| ADM-DB-06 | 搜索无匹配 | ?search=xyz | items=[] |
| ADM-DB-07 | 空班级 | 新建无学生班级 | items=[] |
| ADM-DB-08 | 班级不存在 | id=99999 | 404 |
| ADM-DB-09 | 学生访问 | student_token | 403 |
| ADM-DB-10 | 未登录访问 | 无 token | 401 |
| ADM-DB-11 | 未知班可访问 | id=1 | 200, 返回未分配班级的学生 |
| ADM-DB-12 | 安全:search SQL 注入 | `search=' OR '1'='1` | 参数化,不返回全部学生 |

### 4.3 CSV 导入 POST /api/admin/classes/{id}/import-csv

| ID | 场景 | 输入 | 期望 |
|----|------|------|------|
| ADM-CSV-01 | 正常 UTF-8 | 3 行有效数据 | 200, imported=3, skipped=[] |
| ADM-CSV-02 | 含 header 行 | 首行 `sno,sname` | 正确跳过 header |
| ADM-CSV-03 | 不含 header | 首行即数据 | 自动识别 |
| ADM-CSV-04 | UTF-8 BOM | BOM 开头 | 正确解析 |
| ADM-CSV-05 | 重复学号跳过 | 含一行 db 已有学号 | 该行在 skipped, reason="学号已存在" |
| ADM-CSV-06 | 行内重复 | CSV 本身含重复学号 | 后续行在 skipped |
| ADM-CSV-07 | 学号格式无效 | `badsno,xxx` | skipped, reason="学号格式无效" |
| ADM-CSV-08 | 姓名为空 | `20260001,` | skipped, reason 含"姓名" |
| ADM-CSV-09 | 行数为 0 | 空文件 | 200, imported=0 |
| ADM-CSV-10 | 畸形 CSV | 某行字段数不对 | skipped, reason 含"格式错误" |
| ADM-CSV-11 | 非 CSV 文件 | 上传 .xlsx | 400 或 415 |
| ADM-CSV-12 | 超大文件 | mock 10MB | 413 或按配置拒绝(可选) |
| ADM-CSV-13 | 学生访问 | student_token | 403 |
| ADM-CSV-14 | 班级不存在 | id=99999 | 404 |
| ADM-CSV-15 | 导入后默认密码=学号 | 查库 | password_hash 能用学号登录 |
| ADM-CSV-16 | 导入后 must_change_password=1 | 查库 | 字段为 1 |
| ADM-CSV-17 | **安全:CSV 注入** | 字段值 `=1+1` | 导出或展示时该值被转义或加前缀 `'`,不作为 Excel 公式 |
| ADM-CSV-18 | GBK 编码 | GBK 编码的 CSV | 按 PRD 只支持 UTF-8,返回 400 或按容错处理 |

### 4.4 单个添加/更新/删除学生

| ID | 场景 | 输入 | 期望 |
|----|------|------|------|
| ADM-SD-01 | 单个添加学生 | `{sno, sname}` | 201 |
| ADM-SD-02 | 重复学号 | 重复 | 409 |
| ADM-SD-03 | PATCH 移班 | `{class_id: 2}` | 200, 查库 class_id=2 |
| ADM-SD-04 | PATCH 停用 | `{is_active: false}` | 200,停用后该用户 token 立即失效 |
| ADM-SD-05 | PATCH 启用 | `{is_active: true}` | 200 |
| ADM-SD-06 | PATCH 改名 | `{sname: "新名"}` | 200 |
| ADM-SD-07 | PATCH 不存在 | sno 无效 | 404 |
| ADM-SD-08 | PATCH 无字段 | `{}` | 400 |
| ADM-SD-09 | 学生访问 PATCH | student_token | 403 |

### 4.5 重置密码 POST /api/admin/students/{sno}/reset-password

| ID | 场景 | 输入 | 期望 |
|----|------|------|------|
| ADM-RP-01 | 正常重置 | admin, 有效 sno | 200, `new_password=sno` |
| ADM-RP-02 | 重置后 `must_change_password=1` | 查库 | 字段为 1 |
| ADM-RP-03 | **重置后该用户 token 立即失效** | 原 student_alice_token 调 /me | 401 |
| ADM-RP-04 | 重置后用学号能登录 | login with sno as password | 200 |
| ADM-RP-05 | 重置不存在学生 | sno=99999999 | 404 |
| ADM-RP-06 | 学生自己重置 | student_token | 403 |
| ADM-RP-07 | 日志不含新密码明文 | mock logger | 不含 |

### 4.6 学生详情

| ID | 场景 | 输入 | 期望 |
|----|------|------|------|
| ADM-SDT-01 | 正常学生详情 | admin, 有效 sno | 200, 所有聚合字段 |
| ADM-SDT-02 | 不存在 | sno=invalid | 404 |
| ADM-SDT-03 | 学生访问 | student_token | 403 |
| ADM-SDT-04 | GET sessions 倒序分页 | 按 started_at desc | 正确 |
| ADM-SDT-05 | GET sessions/{id}/attempts 可看原文与 AI | admin, 有效 session_id | 200, 完整 student_sql 与 ai_analysis |
| ADM-SDT-06 | GET attempts 匿名 session | admin, user_id=null 的 session id | 200 或 403(按实现,推荐仍可见,标注为"匿名") |

---

## 5. 数据库迁移与初始化(MIG-*)

| ID | 场景 | 期望 |
|----|------|------|
| MIG-01 | 全新 DB 执行迁移 | 四张表创建成功 |
| MIG-02 | 迁移幂等 | 连续执行 2 次,无报错,表结构与数据无破坏 |
| MIG-03 | 未知班 id=1 插入 | 第二次执行也不会重复 |
| MIG-04 | 管理员启动初始化 | 首次启动后 users 表有一条 admin 记录,`must_change_password=1` |
| MIG-05 | 管理员二次启动不重置密码 | 已改密后重启应用,密码不回退 |
| MIG-06 | FK `fk_users_class` 生效 | 插入 `class_id=9999` 应失败 |
| MIG-07 | FK `fk_sessions_user` ON DELETE SET NULL | 删除 user 后 session.user_id=NULL(软删除场景不会触发,但 FK 配置正确) |
| MIG-08 | FK `fk_attempts_session` ON DELETE CASCADE | 删除 session 后 attempts 被级联删除 |
| MIG-09 | 索引存在 | SHOW INDEX 确认 `idx_users_last_active` 等 |
| MIG-10 | UNIQUE KEY 生效 | 插入重复 sno 报错 |

---

## 6. 场景级端到端(SCE-*, 对应 PRD 第 16 节)

### SCE-1 学生注册登录

- SCE-1-01: 学号已注册 → 409
- SCE-1-02: 班级下拉默认未知班,按 created_at 升序
- SCE-1-03: 密码错 → 统一 401
- SCE-1-04: 首次登录 → 强制改密,其他接口返回 403

### SCE-2 老师班级管理

- SCE-2-01: `ADMIN_USERNAME=admin/ADMIN_DEFAULT_PASSWORD=admin` 首次部署可登录
- SCE-2-02: 首次登录 admin → 强制改密
- SCE-2-03: 含 header 行与不含均能解析
- SCE-2-04: 重复学号跳过并返回原因列表
- SCE-2-05: 软删班级后不出现在下拉,历史数据保留

### SCE-3 学生做题登录态

- SCE-3-01: 每次会话产生 1 条 practice_sessions
- SCE-3-02: 每题产生 1 条 question_attempts,含 student_sql + ai_analysis
- SCE-3-03: 中断浏览器 → 下次访问 /api/me/sessions 可见 in_progress
- SCE-3-04: "开始新练习"创建新会话,不恢复旧会话
- SCE-3-05: finalize 时 users 预聚合字段同步更新

### SCE-4 学生个人中心

- SCE-4-01: 历次练习按 started_at desc
- SCE-4-02: 错题本仅展示最近一次错且未改正
- SCE-4-03: 改密后旧 token 仍可用

### SCE-5 老师班级看板

- SCE-5-01: 支持按正确率/最近活跃/总题数排序
- SCE-5-02: 搜索支持姓名/学号模糊匹配
- SCE-5-03: 未知班不可删不可改名

### SCE-6 老师学生详情

- SCE-6-01: 会话列表倒序 + 分页
- SCE-6-02: 展开可见 student_sql + ai_analysis 全文
- SCE-6-03: 重置密码后原 token 失效
- SCE-6-04: 停用后登录 403

### SCE-8 匿名模式共存

- SCE-8-01: 首页有游客按钮
- SCE-8-02: 游客做题 → practice_sessions 表无新记录
- SCE-8-03: 游客访问 /me 或 /admin → 401(前端跳 login)

---

## 7. 安全横切(SEC-*)

对应 T3 策略中的 R1~R14 风险点。部分用例在上面各 API 中已覆盖,此处列出**横切/专项**:

### 7.1 认证绕过(R1)

- SEC-AUTH-01: 对所有受保护端点(me/*, admin/*)遍历无 token → 全部 401
- SEC-AUTH-02: Authorization 头格式错误(`Basic xxx`, 无 Bearer 前缀) → 401
- SEC-AUTH-03: token 为空字符串 → 401
- SEC-AUTH-04: 空格或换行 token → 401

### 7.2 越权访问(R2)

- SEC-PRIV-01: student_alice 调 `/api/me/sessions/{bob_session_id}` → 403
- SEC-PRIV-02: student 调 `/api/admin/classes` → 403
- SEC-PRIV-03: student 调 `/api/admin/students/{other_sno}/reset-password` → 403
- SEC-PRIV-04: student 调 `/api/admin/sessions/{id}/attempts` → 403
- SEC-PRIV-05: student 调 `/api/practice/summary` with 他人 session_id → 403 或 404
- SEC-PRIV-06: admin 调 `/api/me/*` → 403(管理员不是学生身份)

### 7.3 SQL 注入(R3)

- SEC-SQLI-01: 登录表单 username=`' OR '1'='1--` → 401
- SEC-SQLI-02: 注册 sno 含注入 → 400 或入库但参数化
- SEC-SQLI-03: 搜索框 search=`' UNION SELECT password_hash FROM users--` → 不返回其他数据
- SEC-SQLI-04: CSV 字段含 `'); DROP TABLE users;--` → 表未被破坏
- SEC-SQLI-05: 班级名 `classes.name` 含注入 → 表未被破坏

### 7.4 密码哈希正确性(R4)

- SEC-HASH-01: 同一密码两次注册,`password_hash` 不同(盐值不同)
- SEC-HASH-02: bcrypt 前缀 `$2b$` 存在
- SEC-HASH-03: 明文密码不出现在 db 任何字段
- SEC-HASH-04: 错误密码比对耗时与正确密码比对耗时方差小(常量时间,弱断言)
- SEC-HASH-05: passlib `verify` 函数被正确调用(非手写字符串比较)

### 7.5 首次强制改密(R5)

- SEC-FORCE-01: 未改密学生访问 /api/practice/start → 403 detail=must_change_password
- SEC-FORCE-02: 未改密学生访问 /api/me/sessions → 403
- SEC-FORCE-03: 未改密学生访问 /api/auth/me → 200(允许获取自己身份)
- SEC-FORCE-04: 未改密学生调用 /api/auth/change-password → 200(允许改密)
- SEC-FORCE-05: 改密完成后立即解锁所有接口
- SEC-FORCE-06: 管理员同样逻辑

### 7.6 Token 伪造 & 过期(R6/R7)

- SEC-TOK-01: tampered_token(随机字符串)→ 401
- SEC-TOK-02: 手动构造符合长度但不在内存字典的 token → 401
- SEC-TOK-03: expired_token(时间戳过期)→ 401
- SEC-TOK-04: 跨日边界测试(mock 系统时间到次日 00:00:01)→ 401
- SEC-TOK-05: 重置密码后原 token 立即失效 → 401
- SEC-TOK-06: 停用账号后原 token 立即失效 → 401
- SEC-TOK-07: logout 后 token 立即失效 → 401

### 7.7 匿名隔离(R8)

- SEC-ANON-01: 匿名完整做 5 题 → practice_sessions 表 0 新增行
- SEC-ANON-02: 匿名流程 → question_attempts 表 0 新增行
- SEC-ANON-03: 匿名流程后 admin 查任一班级看板均无匿名痕迹
- SEC-ANON-04: 匿名 start 不返回 session_id_db 字段或为 null

### 7.8 CSRF(R9)

- SEC-CSRF-01: 所有写接口使用 Authorization header,非 cookie,文档化免测
- SEC-CSRF-02: 若将来加 cookie,需补测

### 7.9 密码爆破(R10)

- SEC-BRUT-01: 短时间内大量错误登录 → 记录是否有限流 / 返回 429(建议,非强制)

### 7.10 日志泄漏(R11)

- SEC-LOG-01: mock logger 捕获所有 handler,提交注册/登录/改密请求,断言日志无明文密码
- SEC-LOG-02: 断言日志无 token 明文(或仅前 8 位脱敏)

### 7.11 迁移幂等(R12)

- MIG-02 已覆盖

### 7.12 CSV 注入(R13)

- ADM-CSV-17 已覆盖(展示/导出时转义)

### 7.13 外键完整性(R14)

- ADM-CL-11 + ADM-CL-14 已覆盖(软删除而非硬删)

---

## 8. 覆盖度矩阵(用例数统计)

| 模块 | 用例数 |
|------|-------|
| AUTH | 约 48 |
| PRAC | 约 21 |
| ME | 约 21 |
| ADM | 约 52 |
| MIG | 10 |
| SCE | 24 |
| SEC | 42 |
| **合计** | **约 218** |

## 9. 与 T7 测试代码的映射

| 测试文件 | 覆盖用例 |
|---------|---------|
| `backend/tests/test_auth.py` | AUTH-* + SEC-AUTH-* + SEC-HASH-* + SEC-FORCE-* + SEC-TOK-* |
| `backend/tests/test_classes.py` | ADM-CL-* + ADM-CSV-* + 相关 SEC-SQLI-* |
| `backend/tests/test_students_admin.py` | ADM-SD-* + ADM-RP-* + ADM-SDT-* + ADM-DB-* + SEC-PRIV-* |
| `backend/tests/test_me_dashboard.py` | ME-* + SCE-4-* |
| `backend/tests/test_practice_with_user.py` | PRAC-* + SCE-3-* + SEC-ANON-* |
| `backend/tests/test_migration.py` | MIG-* |
| `backend/tests/test_security.py` | SEC-* 余下横切 + SEC-LOG-* |

## 10. 退出条件

- 所有 P0 用例 100% 通过
- SEC-* 用例 100% 通过,任一失败视为 CRITICAL 阻塞交付
- 现有 49 个既有测试用例 0 回归
- `uv run python -m pytest tests/ -v` 退出码 0
