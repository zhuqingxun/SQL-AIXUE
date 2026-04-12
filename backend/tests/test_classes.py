"""班级 CRUD 与 CSV 导入集成测试(对应 ADM-CL-* 与 ADM-CSV-* + 相关 SEC-SQLI)。

集成测试需要真实数据库,通过 SQL_AIXUE_TEST_DB=1 启用。
"""

from __future__ import annotations

import io
import os
import time
import uuid
from typing import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

REQUIRE_DB = pytest.mark.skipif(
    os.getenv("SQL_AIXUE_TEST_DB") != "1",
    reason="集成测试需要 MySQL 环境(设置 SQL_AIXUE_TEST_DB=1)",
)


# ---------- fixtures ----------


@pytest.fixture
async def async_client() -> AsyncIterator[AsyncClient]:
    from app.main import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


def _unique_sno() -> str:
    return "9" + str(int(time.time() * 1000))[-7:]


def _unique_class_name(prefix: str = "测试班") -> str:
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


async def _admin_token(client: AsyncClient) -> str:
    """登录 admin(已由 seed_admin 创建),返回 token。

    约定:测试数据库中 admin 密码必须已经是 `admin`(首次启动)或在环境变量指定。
    若 admin 还是首次登录(must_change_password=true),先改密到 'admin123' 再登录。
    """
    # 尝试默认密码
    for pwd in ("admin", "admin123"):
        r = await client.post(
            "/api/auth/login", json={"username": "admin", "password": pwd}
        )
        if r.status_code == 200:
            data = r.json()
            token = data["token"]
            if data.get("must_change_password"):
                # 先改密再返回新 token
                await client.post(
                    "/api/auth/change-password",
                    json={"old_password": pwd, "new_password": "admin123"},
                    headers={"Authorization": f"Bearer {token}"},
                )
                r2 = await client.post(
                    "/api/auth/login",
                    json={"username": "admin", "password": "admin123"},
                )
                return r2.json()["token"]
            return token
    pytest.skip("admin 账号不可用(密码非 admin/admin123)")


async def _student_token(client: AsyncClient, class_id: int = 1) -> tuple[str, str]:
    """注册并登录一名随机学生,返回 (sno, token)。"""
    sno = _unique_sno()
    await client.post(
        "/api/auth/register",
        json={"sno": sno, "sname": f"测试{sno[-4:]}", "password": "abcdef", "class_id": class_id},
    )
    r = await client.post(
        "/api/auth/login", json={"username": sno, "password": "abcdef"}
    )
    return sno, r.json()["token"]


# ---------- 班级 CRUD ----------


@REQUIRE_DB
class TestClassList:
    """ADM-CL-01~03: GET /api/admin/classes。"""

    @pytest.mark.asyncio
    async def test_adm_cl_01_list_contains_unknown(self, async_client: AsyncClient):
        token = await _admin_token(async_client)
        resp = await async_client.get(
            "/api/admin/classes", headers={"Authorization": f"Bearer {token}"}
        )
        assert resp.status_code == 200
        items = resp.json()["items"]
        unknown = next((c for c in items if c["id"] == 1), None)
        assert unknown is not None
        assert unknown["name"] == "未知班"
        assert unknown["deletable"] is False

    @pytest.mark.asyncio
    async def test_adm_cl_02_student_forbidden(self, async_client: AsyncClient):
        _, student_token = await _student_token(async_client)
        resp = await async_client.get(
            "/api/admin/classes",
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_adm_cl_03_unauthenticated(self, async_client: AsyncClient):
        resp = await async_client.get("/api/admin/classes")
        assert resp.status_code == 401


@REQUIRE_DB
class TestClassCreate:
    """ADM-CL-04~07, ADM-CL-15。"""

    @pytest.mark.asyncio
    async def test_adm_cl_04_create_success(self, async_client: AsyncClient):
        token = await _admin_token(async_client)
        name = _unique_class_name("2024计科")
        resp = await async_client.post(
            "/api/admin/classes",
            json={"name": name},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == name
        assert data["student_count"] == 0

    @pytest.mark.asyncio
    async def test_adm_cl_05_duplicate_name(self, async_client: AsyncClient):
        token = await _admin_token(async_client)
        name = _unique_class_name()
        await async_client.post(
            "/api/admin/classes",
            json={"name": name},
            headers={"Authorization": f"Bearer {token}"},
        )
        resp = await async_client.post(
            "/api/admin/classes",
            json={"name": name},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 409

    @pytest.mark.asyncio
    async def test_adm_cl_06_empty_name(self, async_client: AsyncClient):
        token = await _admin_token(async_client)
        resp = await async_client.post(
            "/api/admin/classes",
            json={"name": "   "},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 400

    @pytest.mark.asyncio
    async def test_adm_cl_15_sql_injection_safe(self, async_client: AsyncClient):
        """SEC-SQLI-05: 班级名含 SQL 注入字符,表未被破坏。"""
        token = await _admin_token(async_client)
        evil_name = "'; DROP TABLE classes;--" + uuid.uuid4().hex[:6]
        r = await async_client.post(
            "/api/admin/classes",
            json={"name": evil_name},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code in (201, 400, 409)

        # 验证 classes 表还能查询
        r2 = await async_client.get(
            "/api/admin/classes", headers={"Authorization": f"Bearer {token}"}
        )
        assert r2.status_code == 200
        assert len(r2.json()["items"]) >= 1


@REQUIRE_DB
class TestClassUpdate:
    """ADM-CL-08~10: PATCH /api/admin/classes/{id}。"""

    @pytest.mark.asyncio
    async def test_adm_cl_08_rename_success(self, async_client: AsyncClient):
        token = await _admin_token(async_client)
        r = await async_client.post(
            "/api/admin/classes",
            json={"name": _unique_class_name()},
            headers={"Authorization": f"Bearer {token}"},
        )
        class_id = r.json()["id"]
        new_name = _unique_class_name("改名")
        resp = await async_client.patch(
            f"/api/admin/classes/{class_id}",
            json={"name": new_name},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["name"] == new_name

    @pytest.mark.asyncio
    async def test_adm_cl_09_unknown_class_cannot_rename(self, async_client: AsyncClient):
        token = await _admin_token(async_client)
        resp = await async_client.patch(
            "/api/admin/classes/1",
            json={"name": "不该能改"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_adm_cl_10_rename_not_found(self, async_client: AsyncClient):
        token = await _admin_token(async_client)
        resp = await async_client.patch(
            "/api/admin/classes/99999",
            json={"name": "xxxx"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 404


@REQUIRE_DB
class TestClassDelete:
    """ADM-CL-11~14 + SCE-5-03。"""

    @pytest.mark.asyncio
    async def test_adm_cl_11_soft_delete(self, async_client: AsyncClient):
        token = await _admin_token(async_client)
        r = await async_client.post(
            "/api/admin/classes",
            json={"name": _unique_class_name("待删")},
            headers={"Authorization": f"Bearer {token}"},
        )
        class_id = r.json()["id"]
        resp = await async_client.delete(
            f"/api/admin/classes/{class_id}",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        # 列表不应出现
        r2 = await async_client.get(
            "/api/admin/classes", headers={"Authorization": f"Bearer {token}"}
        )
        ids = [c["id"] for c in r2.json()["items"]]
        assert class_id not in ids

    @pytest.mark.asyncio
    async def test_adm_cl_12_unknown_cannot_delete(self, async_client: AsyncClient):
        token = await _admin_token(async_client)
        resp = await async_client.delete(
            "/api/admin/classes/1", headers={"Authorization": f"Bearer {token}"}
        )
        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_adm_cl_13_delete_with_students_conflict(self, async_client: AsyncClient):
        token = await _admin_token(async_client)
        r = await async_client.post(
            "/api/admin/classes",
            json={"name": _unique_class_name("有学生")},
            headers={"Authorization": f"Bearer {token}"},
        )
        class_id = r.json()["id"]
        # 注册一个学生进这个班
        await async_client.post(
            "/api/auth/register",
            json={
                "sno": _unique_sno(),
                "sname": "A",
                "password": "abcdef",
                "class_id": class_id,
            },
        )
        resp = await async_client.delete(
            f"/api/admin/classes/{class_id}",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 409


# ---------- CSV 导入(集成) ----------


@REQUIRE_DB
class TestCsvImportIntegration:
    """ADM-CSV-01, 05, 11, 14, 15, 16:完整写库链路。"""

    @pytest.mark.asyncio
    async def test_adm_csv_01_happy_path(self, async_client: AsyncClient):
        token = await _admin_token(async_client)
        r = await async_client.post(
            "/api/admin/classes",
            json={"name": _unique_class_name("CSV")},
            headers={"Authorization": f"Bearer {token}"},
        )
        class_id = r.json()["id"]
        s1, s2 = _unique_sno(), _unique_sno()
        while s1 == s2:
            s2 = _unique_sno()
        csv_content = f"sno,sname\n{s1},张三\n{s2},李四\n".encode("utf-8")
        resp = await async_client.post(
            f"/api/admin/classes/{class_id}/import-csv",
            files={"file": ("students.csv", io.BytesIO(csv_content), "text/csv")},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["imported"] == 2
        assert data["skipped"] == []

    @pytest.mark.asyncio
    async def test_adm_csv_05_duplicate_sno_skipped(self, async_client: AsyncClient):
        token = await _admin_token(async_client)
        r = await async_client.post(
            "/api/admin/classes",
            json={"name": _unique_class_name("CSVDup")},
            headers={"Authorization": f"Bearer {token}"},
        )
        class_id = r.json()["id"]
        sno = _unique_sno()
        # 先注册一次
        await async_client.post(
            "/api/auth/register",
            json={"sno": sno, "sname": "旧", "password": "abcdef", "class_id": 1},
        )
        # CSV 再导
        csv_content = f"sno,sname\n{sno},新\n".encode("utf-8")
        resp = await async_client.post(
            f"/api/admin/classes/{class_id}/import-csv",
            files={"file": ("dup.csv", io.BytesIO(csv_content), "text/csv")},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["imported"] == 0
        assert len(data["skipped"]) == 1

    @pytest.mark.asyncio
    async def test_adm_csv_11_non_csv_rejected(self, async_client: AsyncClient):
        token = await _admin_token(async_client)
        resp = await async_client.post(
            "/api/admin/classes/1/import-csv",
            files={"file": ("a.xlsx", io.BytesIO(b"PK\x03\x04"), "application/octet-stream")},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code in (400, 415)

    @pytest.mark.asyncio
    async def test_adm_csv_14_class_not_found(self, async_client: AsyncClient):
        token = await _admin_token(async_client)
        csv_content = b"sno,sname\n20260099,A\n"
        resp = await async_client.post(
            "/api/admin/classes/99999/import-csv",
            files={"file": ("a.csv", io.BytesIO(csv_content), "text/csv")},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_adm_csv_15_16_imported_user_defaults(self, async_client: AsyncClient):
        """ADM-CSV-15/16: 导入后默认密码=学号 + must_change_password=1。"""
        from app.services.database import get_pool

        token = await _admin_token(async_client)
        r = await async_client.post(
            "/api/admin/classes",
            json={"name": _unique_class_name("CSVDefault")},
            headers={"Authorization": f"Bearer {token}"},
        )
        class_id = r.json()["id"]
        sno = _unique_sno()
        csv_content = f"sno,sname\n{sno},张三\n".encode("utf-8")
        await async_client.post(
            f"/api/admin/classes/{class_id}/import-csv",
            files={"file": ("a.csv", io.BytesIO(csv_content), "text/csv")},
            headers={"Authorization": f"Bearer {token}"},
        )
        # 默认密码 = 学号 → login 应成功
        r_login = await async_client.post(
            "/api/auth/login", json={"username": sno, "password": sno}
        )
        assert r_login.status_code == 200
        assert r_login.json()["must_change_password"] is True

        # 查库 must_change_password=1
        pool = get_pool()
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "SELECT must_change_password FROM users WHERE sno=%s", (sno,)
                )
                row = await cur.fetchone()
        assert row[0] == 1

    @pytest.mark.asyncio
    async def test_adm_csv_13_student_forbidden(self, async_client: AsyncClient):
        _, student = await _student_token(async_client)
        resp = await async_client.post(
            "/api/admin/classes/1/import-csv",
            files={"file": ("a.csv", io.BytesIO(b"sno,sname\n20260099,A\n"), "text/csv")},
            headers={"Authorization": f"Bearer {student}"},
        )
        assert resp.status_code == 403
