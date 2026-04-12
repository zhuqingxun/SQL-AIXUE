# /// script
# dependencies = ["requests"]
# ///
"""生产环境 E2E 冒烟测试"""
from __future__ import annotations
import io, json, sys, time, os
import requests

BASE = os.environ.get("E2E_BASE", "https://sql-aixue.zqxbase.com/api")
ADMIN_PWD = os.environ.get("ADMIN_PWD", "SqlAixue2026Admin!")

results: list[dict] = []

def call(story, name, method, path, *, token=None, json_body=None, files=None, expected=200):
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    resp = requests.request(method, BASE + path, headers=headers, json=json_body, files=files, timeout=15)
    try:
        body = resp.json()
    except Exception:
        body = resp.text
    ok = resp.status_code == expected
    mark = "PASS" if ok else "FAIL"
    preview = json.dumps(body, ensure_ascii=False)[:120] if not isinstance(body, str) else body[:120]
    results.append({"story": story, "name": name, "ok": ok, "status": resp.status_code, "expected": expected})
    print(f"  [{mark}] {story} | {name} | {resp.status_code} (exp {expected})")
    if not ok:
        print(f"        -> {preview}")
    return resp.status_code, body


def main():
    ts = int(time.time())
    suffix = str(ts)[-8:]
    sno_a = f"9990{suffix}01"
    sno_b = f"9990{suffix}02"
    class_name = f"E2E-{suffix}"

    # --- 1. Admin login ---
    print("\n== Admin login ==")
    _, body = call("AUTH", "admin login", "POST", "/auth/login",
                   json_body={"username": "admin", "password": ADMIN_PWD})
    admin_token = body.get("token")
    must_change = body.get("must_change_password")

    if must_change and admin_token:
        print("  admin needs password change, changing...")
        call("AUTH", "admin change-pwd", "POST", "/auth/change-password",
             token=admin_token,
             json_body={"old_password": ADMIN_PWD, "new_password": ADMIN_PWD + "X"})
        _, body = call("AUTH", "admin re-login", "POST", "/auth/login",
                       json_body={"username": "admin", "password": ADMIN_PWD + "X"})
        admin_token = body.get("token")

    if not admin_token:
        print("FATAL: admin login failed")
        sys.exit(1)

    # --- 2. Admin creates class ---
    print("\n== Create class ==")
    _, body = call("CLASS", "create class", "POST", "/admin/classes",
                   token=admin_token, json_body={"name": class_name}, expected=201)
    class_id = body.get("id")
    call("CLASS", "list classes", "GET", "/admin/classes", token=admin_token)

    # --- 3. Student registration ---
    print("\n== Student registration ==")
    call("REG", "public classes (anon)", "GET", "/auth/public-classes")
    call("REG", "register student A", "POST", "/auth/register",
         json_body={"sno": sno_a, "sname": "E2E-A", "password": "test123456", "class_id": class_id})
    call("REG", "duplicate sno rejected", "POST", "/auth/register",
         json_body={"sno": sno_a, "sname": "dup", "password": "test123456", "class_id": class_id}, expected=409)

    # --- 4. Student login ---
    print("\n== Student login ==")
    _, body = call("LOGIN", "student A login", "POST", "/auth/login",
                   json_body={"username": sno_a, "password": "test123456"})
    stu_token = body.get("token")

    # Wrong password -> 401 with correct message
    status, body = call("LOGIN", "wrong password -> 401", "POST", "/auth/login",
                        json_body={"username": sno_a, "password": "wrong"}, expected=401)
    detail = body.get("detail", "") if isinstance(body, dict) else ""
    if detail != "学号或密码错误":
        print(f"        WARNING: expected detail='学号或密码错误', got '{detail}'")

    call("LOGIN", "student /auth/me", "GET", "/auth/me", token=stu_token)

    # --- 5. Practice flow (logged in) ---
    print("\n== Practice (logged in) ==")
    _, body = call("PRAC", "start practice", "POST", "/practice/start", token=stu_token)
    sid = body.get("session_id")
    qs = body.get("questions", [])

    if sid and qs:
        q1 = qs[0]["id"]
        call("PRAC", f"submit wrong answer ({q1})", "POST", "/practice/submit",
             token=stu_token,
             json_body={"session_id": sid, "question_id": q1, "student_sql": "SELECT 1 FROM dual"})
        if len(qs) > 1:
            q2 = qs[1]["id"]
            call("PRAC", f"skip ({q2})", "POST", "/practice/skip",
                 token=stu_token,
                 json_body={"session_id": sid, "question_id": q2})
        call("PRAC", "summary (persist)", "POST", "/practice/summary",
             token=stu_token, json_body={"session_id": sid})

    # --- 6. Student personal center ---
    print("\n== Personal center ==")
    call("ME", "my sessions", "GET", "/me/sessions", token=stu_token)
    call("ME", "wrong questions", "GET", "/me/wrong-questions", token=stu_token)

    # --- 7. Anonymous practice ---
    print("\n== Anonymous practice ==")
    _, body = call("ANON", "anon start", "POST", "/practice/start")
    anon_sid = body.get("session_id")
    anon_qs = body.get("questions", [])
    if anon_sid and anon_qs:
        call("ANON", "anon submit", "POST", "/practice/submit",
             json_body={"session_id": anon_sid, "question_id": anon_qs[0]["id"],
                        "student_sql": "SELECT * FROM student"})
        call("ANON", "anon summary", "POST", "/practice/summary",
             json_body={"session_id": anon_sid})

    # --- 8. CSV import ---
    print("\n== CSV import ==")
    csv = f"sno,sname\n{sno_b},E2E-B\n"
    files = {"file": ("test.csv", io.BytesIO(csv.encode()), "text/csv")}
    call("CSV", "import csv", "POST", f"/admin/classes/{class_id}/import-csv",
         token=admin_token, files=files)

    # CSV student login (must_change_password=1)
    _, body = call("CSV", "csv student login", "POST", "/auth/login",
                   json_body={"username": sno_b, "password": sno_b})
    csv_token = body.get("token")
    csv_must = body.get("must_change_password")
    if csv_must and csv_token:
        call("CSV", "csv student blocked from practice", "POST", "/practice/start",
             token=csv_token, expected=403)
        call("CSV", "csv student change-pwd", "POST", "/auth/change-password",
             token=csv_token, json_body={"old_password": sno_b, "new_password": "newpwd123"})

    # --- 9. Admin dashboard ---
    print("\n== Admin dashboard ==")
    call("DASH", "class students", "GET", f"/admin/classes/{class_id}/students", token=admin_token)
    call("DASH", "student detail", "GET", f"/admin/students/{sno_a}", token=admin_token)
    call("DASH", "student sessions", "GET", f"/admin/students/{sno_a}/sessions", token=admin_token)

    # --- 10. Reset password ---
    print("\n== Reset password ==")
    call("RESET", "reset student A pwd", "POST", f"/admin/students/{sno_a}/reset-password", token=admin_token)
    call("RESET", "login with sno as pwd", "POST", "/auth/login",
         json_body={"username": sno_a, "password": sno_a})

    # --- 11. Security checks ---
    print("\n== Security ==")
    call("SEC", "student access admin -> 403", "GET", "/admin/classes", token=stu_token, expected=403)
    call("SEC", "no token /me/sessions -> 401", "GET", "/me/sessions", expected=401)
    call("SEC", "SQL injection in login", "POST", "/auth/login",
         json_body={"username": "' OR 1=1 --", "password": "x"}, expected=401)

    # --- Summary ---
    passed = sum(1 for r in results if r["ok"])
    failed = sum(1 for r in results if not r["ok"])
    print(f"\n{'='*60}")
    print(f"TOTAL: {len(results)} | PASS: {passed} | FAIL: {failed}")
    print(f"{'='*60}")

    if failed:
        print("\nFailed tests:")
        for r in results:
            if not r["ok"]:
                print(f"  - [{r['story']}] {r['name']}: got {r['status']}, expected {r['expected']}")

    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
