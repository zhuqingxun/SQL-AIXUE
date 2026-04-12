---
description: "E2E 冒烟测试报告: 用户账号管理与学情追踪"
status: completed
created_at: 2026-04-12T11:00:00
updated_at: 2026-04-12T11:00:00
archived_at: null
---

# E2E 冒烟测试报告: 用户账号管理与学情追踪

- 运行时间戳: 1775967671
- 总用例: 34
- 通过: **34**
- 失败: **0**
- 运行方式: Python requests 直连 http://127.0.0.1:8004/api
- 测试库: sql_aixue(真实主库,root 用户,已应用 001+002 迁移)
- 测试学生学号: 99907596767101, 99907596767102
- 测试班级: E2E测试班75967671 (id=4)

## 逐用例结果

| # | 故事 | 方法 | 路径 | 状态 | 期望 | 结果 | 备注 |
|---|------|------|------|------|------|------|------|
| 1 | S6 | POST | `/auth/login` | 200 | 200 | ✅ | must_change_password=False |
| 2 | S8 | POST | `/admin/classes` | 201 | 201 | ✅ |  |
| 3 | S8 | GET | `/admin/classes` | 200 | 200 | ✅ |  |
| 4 | S1 | GET | `/auth/public-classes` | 200 | 200 | ✅ |  |
| 5 | S1 | POST | `/auth/register` | 200 | 200 | ✅ |  |
| 6 | S1 | POST | `/auth/register` | 409 | 409 | ✅ |  |
| 7 | S2 | POST | `/auth/login` | 200 | 200 | ✅ |  |
| 8 | S2 | POST | `/practice/start` | 200 | 200 | ✅ | 自注册 must_change_password=0,不会被 403 拦截 |
| 9 | S2 | GET | `/auth/me` | 200 | 200 | ✅ |  |
| 10 | S3 | POST | `/practice/start` | 200 | 200 | ✅ |  |
| 11 | S3 | POST | `/practice/submit` | 200 | 200 | ✅ |  |
| 12 | S3 | POST | `/practice/skip` | 200 | 200 | ✅ |  |
| 13 | S3 | POST | `/practice/submit` | 200 | 200 | ✅ |  |
| 14 | S3 | POST | `/practice/submit` | 200 | 200 | ✅ |  |
| 15 | S3 | POST | `/practice/submit` | 200 | 200 | ✅ |  |
| 16 | S3 | POST | `/practice/summary` | 200 | 200 | ✅ |  |
| 17 | S4 | GET | `/me/sessions` | 200 | 200 | ✅ |  |
| 18 | S4 | GET | `/me/wrong-questions` | 200 | 200 | ✅ |  |
| 19 | S5 | POST | `/practice/start` | 200 | 200 | ✅ |  |
| 20 | S5 | POST | `/practice/submit` | 200 | 200 | ✅ |  |
| 21 | S5 | POST | `/practice/summary` | 200 | 200 | ✅ |  |
| 22 | S7 | POST | `/admin/classes/4/import-csv` | 200 | 200 | ✅ |  |
| 23 | S2b | POST | `/auth/login` | 200 | 200 | ✅ |  |
| 24 | S2b | POST | `/practice/start` | 403 | 403 | ✅ | 验证 get_optional_verified_user 拦截 must_change_password=1 |
| 25 | S2b | POST | `/auth/change-password` | 200 | 200 | ✅ |  |
| 26 | S2b | POST | `/auth/login` | 200 | 200 | ✅ |  |
| 27 | S2b | POST | `/practice/start` | 200 | 200 | ✅ |  |
| 28 | S8 | GET | `/admin/classes/4/students` | 200 | 200 | ✅ |  |
| 29 | S9 | GET | `/admin/students/99907596767101` | 200 | 200 | ✅ |  |
| 30 | S9 | GET | `/admin/students/99907596767101/sessions` | 200 | 200 | ✅ |  |
| 31 | S10 | POST | `/admin/students/99907596767101/reset-password` | 200 | 200 | ✅ |  |
| 32 | S10 | POST | `/auth/login` | 200 | 200 | ✅ |  |
| 33 | S10 | POST | `/auth/login` | 401 | 401 | ✅ |  |
| 34 | SEC | GET | `/me/sessions` | 401 | 401 | ✅ |  |

## 失败用例详情

无失败用例。
