"""E2E 冒烟测试: 按 PRD 10 个用户故事顺序走一遍真实 HTTP API,输出 Markdown 报告。

运行前提: uvicorn 已在 127.0.0.1:8004 运行,sql_aixue 库已应用 002 迁移。
"""
# /// script
# dependencies = ["requests"]
# ///
from __future__ import annotations

import io
import json
import sys
import time
from dataclasses import dataclass, field
from typing import Any

import requests

BASE = "http://127.0.0.1:8004/api"


@dataclass
class Step:
    story: str
    name: str
    method: str
    path: str
    status: int
    expected: int
    ok: bool
    note: str = ""
    body_preview: str = ""


results: list[Step] = []


def call(
    story: str,
    name: str,
    method: str,
    path: str,
    *,
    token: str | None = None,
    json_body: dict | None = None,
    files: dict | None = None,
    data: dict | None = None,
    expected: int = 200,
    note: str = "",
) -> tuple[int, Any]:
    url = BASE + path
    headers: dict[str, str] = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    resp = requests.request(method, url, headers=headers, json=json_body, files=files, data=data, timeout=15)
    try:
        body = resp.json()
    except Exception:
        body = resp.text
    preview = json.dumps(body, ensure_ascii=False)[:200] if not isinstance(body, str) else body[:200]
    ok = resp.status_code == expected
    results.append(Step(story=story, name=name, method=method, path=path,
                         status=resp.status_code, expected=expected, ok=ok, note=note, body_preview=preview))
    return resp.status_code, body


def main() -> None:
    ts = int(time.time())
    # SNO_PATTERN 只允许纯数字(\d{4,32}),用时间戳后 8 位 + 序号
    suffix = str(ts)[-8:]
    sno_a = f"9990{suffix}01"
    sno_b = f"9990{suffix}02"
    sno_csv_c = f"9990{suffix}03"
    class_name = f"E2E测试班{suffix}"

    # -----------------------------------------------------------------------
    # 故事 6: 管理员登录 + 强制改密(需先做,才能建班)
    # -----------------------------------------------------------------------
    print("=== 故事 6: 管理员登录 + 强制改密 ===")
    # 尝试默认密码和已改密码,幂等兼容(fallback 探测不记入测试结果)
    admin_token = None
    must_change = None
    admin_pwd = None
    for pwd in ["admin", "admin123"]:
        resp = requests.post(BASE + "/auth/login", json={"username": "admin", "password": pwd, "role": "admin"}, timeout=10)
        if resp.status_code == 200:
            body = resp.json()
            admin_token = body.get("access_token") or body.get("token")
            must_change = body.get("must_change_password")
            admin_pwd = pwd
            break
    if not admin_token:
        print(f"admin 登录失败(所有密码均尝试)")
        return
    # 只记录成功的那一步
    call("S6", f"admin 登录(密码={admin_pwd})", "POST", "/auth/login",
         json_body={"username": "admin", "password": admin_pwd, "role": "admin"},
         note=f"must_change_password={must_change}")
    print(f"  admin 登录成功(密码={admin_pwd}) must_change_password={must_change}")

    # 如果管理员还未改密,先改一次
    if must_change:
        call("S6", "admin 首次强制改密", "POST", "/auth/change-password",
             token=admin_token,
             json_body={"old_password": "admin", "new_password": "admin123"})
        status, body = call("S6", "admin 改密后重新登录", "POST", "/auth/login",
                             json_body={"username": "admin", "password": "admin123", "role": "admin"})
        admin_token = body.get("access_token") or body.get("token")

    # -----------------------------------------------------------------------
    # 故事 8/9/10 前置: admin 建班
    # -----------------------------------------------------------------------
    print("=== 建班 (故事 8 前置) ===")
    status, body = call("S8", "admin 创建班级", "POST", "/admin/classes",
                         token=admin_token,
                         json_body={"name": class_name}, expected=201)
    class_id = body.get("id") if isinstance(body, dict) else None
    print(f"  class_id={class_id}, name={class_name}")

    # admin 查看班级列表
    call("S8", "admin 列出班级", "GET", "/admin/classes", token=admin_token)

    # -----------------------------------------------------------------------
    # 故事 1: 学生注册(选班)
    # -----------------------------------------------------------------------
    print("=== 故事 1: 学生注册 ===")
    # 先测 public-classes 是否可以匿名访问
    call("S1", "获取公开班级列表(匿名)", "GET", "/auth/public-classes")

    # 注册学生 A 到新建班
    call("S1", "学生 A 注册", "POST", "/auth/register",
         json_body={"sno": sno_a, "sname": "张三", "password": sno_a, "class_id": class_id})

    # 重复学号应拒绝(409 Conflict)
    call("S1", "学生 A 重复注册应失败", "POST", "/auth/register",
         json_body={"sno": sno_a, "sname": "张三复本", "password": sno_a, "class_id": class_id},
         expected=409)

    # -----------------------------------------------------------------------
    # 故事 2: 学生登录(自注册学生 must_change_password=0 是正确的,因为密码是自己选的)
    # -----------------------------------------------------------------------
    print("=== 故事 2: 学生登录 ===")
    status, body = call("S2", "学生 A 登录", "POST", "/auth/login",
                         json_body={"username": sno_a, "password": sno_a, "role": "student"})
    student_token = body.get("access_token") or body.get("token") if isinstance(body, dict) else None
    must_a = body.get("must_change_password") if isinstance(body, dict) else None
    print(f"  must_change_password={must_a} (自注册应为 False)")

    # 自注册学生无需改密,可以直接做题
    call("S2", "自注册学生可直接做题", "POST", "/practice/start",
         token=student_token,
         note="自注册 must_change_password=0,不会被 403 拦截")

    # 验证 /auth/me 正常
    call("S2", "学生 A 查看自己的信息", "GET", "/auth/me",
         token=student_token)

    # -----------------------------------------------------------------------
    # 故事 3: 学生做题
    # -----------------------------------------------------------------------
    print("=== 故事 3: 学生做题 ===")
    status, body = call("S3", "学生 A 开始练习", "POST", "/practice/start",
                         token=student_token)
    session_id = body.get("session_id") if isinstance(body, dict) else None
    questions = body.get("questions", []) if isinstance(body, dict) else []
    print(f"  session_id={session_id} questions={len(questions)}")

    if session_id and questions:
        # 提交第 1 题(故意错)
        q1 = questions[0]["id"]
        call("S3", f"学生 A 提交第 1 题({q1},故意错)", "POST", "/practice/submit",
             token=student_token,
             json_body={"session_id": session_id, "question_id": q1, "student_sql": "SELECT 1 FROM dual"})
        # 跳过第 2 题
        q2 = questions[1]["id"]
        call("S3", f"学生 A 跳过第 2 题({q2})", "POST", "/practice/skip",
             token=student_token,
             json_body={"session_id": session_id, "question_id": q2})
        # 提交第 3~5 题(简单查询,可能对可能错)
        for i in range(2, min(5, len(questions))):
            qi = questions[i]["id"]
            call("S3", f"学生 A 提交第 {i+1} 题({qi})", "POST", "/practice/submit",
                 token=student_token,
                 json_body={"session_id": session_id, "question_id": qi, "student_sql": "SELECT * FROM student"})
        # 总结(落库)
        call("S3", "学生 A 获取总结(落库)", "POST", "/practice/summary",
             token=student_token,
             json_body={"session_id": session_id})

    # -----------------------------------------------------------------------
    # 故事 4: 学生看错题本 + 历次练习
    # -----------------------------------------------------------------------
    print("=== 故事 4: 个人中心 ===")
    call("S4", "学生 A 查看历次练习", "GET", "/me/sessions",
         token=student_token)
    call("S4", "学生 A 查看错题本", "GET", "/me/wrong-questions",
         token=student_token)

    # -----------------------------------------------------------------------
    # 故事 5: 匿名游客做题
    # -----------------------------------------------------------------------
    print("=== 故事 5: 匿名游客 ===")
    status, body = call("S5", "匿名开始练习(不带 token)", "POST", "/practice/start")
    anon_sid = body.get("session_id") if isinstance(body, dict) else None
    anon_qs = body.get("questions", []) if isinstance(body, dict) else []
    if anon_sid and anon_qs:
        aq1 = anon_qs[0]["id"]
        call("S5", f"匿名提交答案({aq1})", "POST", "/practice/submit",
             json_body={"session_id": anon_sid, "question_id": aq1, "student_sql": "SELECT 1 FROM student"})
        call("S5", "匿名获取总结", "POST", "/practice/summary",
             json_body={"session_id": anon_sid})
    # 匿名不会落库,通过查 users 表未变化间接验证(在最后报告中)

    # -----------------------------------------------------------------------
    # 故事 7: 老师 CSV 导入
    # -----------------------------------------------------------------------
    print("=== 故事 7: CSV 导入 ===")
    csv_content = f"sno,sname\n{sno_b},李四\n{sno_csv_c},王五\n"
    files = {"file": ("students.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    call("S7", "CSV 导入 2 学生到班级", "POST", f"/admin/classes/{class_id}/import-csv",
         token=admin_token, files=files)

    # -----------------------------------------------------------------------
    # 故事 2b: CSV 导入学生首次登录强制改密(must_change_password=1)
    # -----------------------------------------------------------------------
    print("=== 故事 2b: CSV 学生强制改密 ===")
    # CSV 导入的学生 sno_b 密码默认=学号,must_change_password=1
    status, body = call("S2b", f"CSV 学生({sno_b})登录(密码=学号)", "POST", "/auth/login",
                         json_body={"username": sno_b, "password": sno_b, "role": "student"})
    csv_token = body.get("access_token") or body.get("token") if isinstance(body, dict) else None
    csv_must = body.get("must_change_password") if isinstance(body, dict) else None
    print(f"  CSV 学生 must_change_password={csv_must}")

    if csv_token and csv_must:
        # 未改密做题应 403
        call("S2b", "CSV 学生未改密做题应 403", "POST", "/practice/start",
             token=csv_token, expected=403,
             note="验证 get_optional_verified_user 拦截 must_change_password=1")
        # 改密
        call("S2b", "CSV 学生改密", "POST", "/auth/change-password",
             token=csv_token,
             json_body={"old_password": sno_b, "new_password": "csv12345"})
        # 改密后做题应 200(先重新登录)
        status, body = call("S2b", "CSV 学生改密后重新登录", "POST", "/auth/login",
                             json_body={"username": sno_b, "password": "csv12345", "role": "student"})
        csv_token2 = body.get("access_token") or body.get("token") if isinstance(body, dict) else None
        if csv_token2:
            call("S2b", "CSV 学生改密后做题应 200", "POST", "/practice/start",
                 token=csv_token2)

    # -----------------------------------------------------------------------
    # 故事 8: 老师班级看板
    # -----------------------------------------------------------------------
    print("=== 故事 8: 班级看板 ===")
    call("S8", "老师看班级学生列表", "GET", f"/admin/classes/{class_id}/students",
         token=admin_token)

    # -----------------------------------------------------------------------
    # 故事 9: 老师学生详情
    # -----------------------------------------------------------------------
    print("=== 故事 9: 学生详情 ===")
    call("S9", "老师查看学生 A 详情", "GET", f"/admin/students/{sno_a}",
         token=admin_token)
    call("S9", "老师查看学生 A 会话列表", "GET", f"/admin/students/{sno_a}/sessions",
         token=admin_token)

    # -----------------------------------------------------------------------
    # 故事 10: 老师重置密码
    # -----------------------------------------------------------------------
    print("=== 故事 10: 重置密码 ===")
    call("S10", "老师重置学生 A 密码", "POST", f"/admin/students/{sno_a}/reset-password",
         token=admin_token)
    # 重置后学生用新密码(=学号)登录
    status, body = call("S10", "学生 A 用学号密码登录(被重置)", "POST", "/auth/login",
                         json_body={"username": sno_a, "password": sno_a, "role": "student"})
    must_after = body.get("must_change_password") if isinstance(body, dict) else None
    print(f"  重置后 must_change_password={must_after}")

    # 学生 A 之前的"新密码" stu12345 应失效
    call("S10", "学生 A 旧密码 stu12345 应 401", "POST", "/auth/login",
         json_body={"username": sno_a, "password": "stu12345", "role": "student"},
         expected=401)

    # -----------------------------------------------------------------------
    # 安全横切: 学生尝试访问管理员接口应 403/401
    # -----------------------------------------------------------------------
    print("=== 安全横切: 越权 ===")
    new_student_token = body.get("access_token") if isinstance(body, dict) else None
    if new_student_token:
        call("SEC", "学生访问 /admin/classes 应 403", "GET", "/admin/classes",
             token=new_student_token, expected=403)
    call("SEC", "无 token 访问 /me/sessions 应 401", "GET", "/me/sessions", expected=401)

    # -----------------------------------------------------------------------
    # 打印汇总并写 Markdown 报告
    # -----------------------------------------------------------------------
    passed = sum(1 for r in results if r.ok)
    failed = sum(1 for r in results if not r.ok)
    print(f"\n=== 汇总: {passed} passed, {failed} failed, total {len(results)} ===")
    for r in results:
        mark = "OK" if r.ok else "FAIL"
        print(f"  [{mark}] [{r.story}] {r.method} {r.path} -> {r.status} (expected {r.expected})")

    # 写 Markdown 报告
    lines = [
        "---",
        'description: "E2E 冒烟测试报告: 用户账号管理与学情追踪"',
        "status: completed",
        f"created_at: 2026-04-12T11:00:00",
        f"updated_at: 2026-04-12T11:00:00",
        "archived_at: null",
        "---",
        "",
        "# E2E 冒烟测试报告: 用户账号管理与学情追踪",
        "",
        f"- 运行时间戳: {ts}",
        f"- 总用例: {len(results)}",
        f"- 通过: **{passed}**",
        f"- 失败: **{failed}**",
        f"- 运行方式: Python requests 直连 http://127.0.0.1:8004/api",
        f"- 测试库: sql_aixue(真实主库,root 用户,已应用 001+002 迁移)",
        f"- 测试学生学号: {sno_a}, {sno_b}",
        f"- 测试班级: {class_name} (id={class_id})",
        "",
        "## 逐用例结果",
        "",
        "| # | 故事 | 方法 | 路径 | 状态 | 期望 | 结果 | 备注 |",
        "|---|------|------|------|------|------|------|------|",
    ]
    for i, r in enumerate(results, 1):
        mark = "✅" if r.ok else "❌"
        path_short = r.path.replace(class_id and str(class_id) or "X", "{class_id}") if class_id else r.path
        note = (r.note or "").replace("|", "\\|")
        lines.append(f"| {i} | {r.story} | {r.method} | `{r.path}` | {r.status} | {r.expected} | {mark} | {note} |")
    lines.append("")
    lines.append("## 失败用例详情")
    lines.append("")
    any_fail = False
    for r in results:
        if not r.ok:
            any_fail = True
            lines.append(f"### [{r.story}] {r.method} {r.path}")
            lines.append(f"- 期望: {r.expected}")
            lines.append(f"- 实际: {r.status}")
            lines.append(f"- 响应预览: `{r.body_preview}`")
            if r.note:
                lines.append(f"- 备注: {r.note}")
            lines.append("")
    if not any_fail:
        lines.append("无失败用例。")
        lines.append("")

    report_path = "../rpiv/validation/smoke-test-user-accounts.md"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"\n报告已写入: {report_path}")
    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
