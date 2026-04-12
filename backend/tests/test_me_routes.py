"""学生个人中心路由测试(对应 ME-S-* / ME-D-* / ME-W-* 与 SCE-4-*)。

重点:学生权限隔离(A 不能查 B 的 session),错题本动态聚合。
"""

from __future__ import annotations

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


@pytest.fixture
async def async_client() -> AsyncIterator[AsyncClient]:
    from app.main import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


def _unique_sno() -> str:
    return "9" + str(int(time.time() * 1000))[-7:] + uuid.uuid4().hex[:1]


async def _register_and_login(client: AsyncClient, class_id: int = 1) -> tuple[str, str]:
    sno = _unique_sno()
    await client.post(
        "/api/auth/register",
        json={"sno": sno, "sname": f"S{sno[-4:]}", "password": "abcdef", "class_id": class_id},
    )
    r = await client.post(
        "/api/auth/login", json={"username": sno, "password": "abcdef"}
    )
    return sno, r.json()["token"]


async def _seed_completed_session(client: AsyncClient, token: str) -> int | None:
    """驱动学生完整走一轮 5 题流程,返回 session_uuid(字符串)供后续查询。

    注:实际持久化 id 由 DB 生成,此函数仅完成流程,后续测试通过 /api/me/sessions 列表拿 db id。
    """
    headers = {"Authorization": f"Bearer {token}"}
    r_start = await client.post("/api/practice/start", headers=headers)
    if r_start.status_code != 200:
        return None
    session_id = r_start.json()["session_id"]
    questions = r_start.json()["questions"]
    # 对每道题提交一次错误 SQL(触发 is_correct=0 流水)
    for q in questions:
        await client.post(
            "/api/practice/submit",
            json={
                "session_id": session_id,
                "question_id": q["id"],
                "student_sql": "SELECT 1 FROM nonexistent_table",
            },
            headers=headers,
        )
    await client.post(
        "/api/practice/summary",
        json={"session_id": session_id},
        headers=headers,
    )
    return session_id


# ---------- GET /api/me/sessions ----------


@REQUIRE_DB
class TestListMySessions:
    """ME-S-01~08。"""

    @pytest.mark.asyncio
    async def test_me_s_01_empty_for_new_student(self, async_client: AsyncClient):
        _, token = await _register_and_login(async_client)
        resp = await async_client.get(
            "/api/me/sessions", headers={"Authorization": f"Bearer {token}"}
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 0
        assert data["items"] == []

    @pytest.mark.asyncio
    async def test_me_s_02_desc_order(self, async_client: AsyncClient):
        _, token = await _register_and_login(async_client)
        # 跑 2 次完整会话
        await _seed_completed_session(async_client, token)
        await _seed_completed_session(async_client, token)
        resp = await async_client.get(
            "/api/me/sessions", headers={"Authorization": f"Bearer {token}"}
        )
        assert resp.status_code == 200
        items = resp.json()["items"]
        assert len(items) >= 2
        # started_at desc
        timestamps = [i["started_at"] for i in items]
        assert timestamps == sorted(timestamps, reverse=True)

    @pytest.mark.asyncio
    async def test_me_s_04_unauthenticated(self, async_client: AsyncClient):
        resp = await async_client.get("/api/me/sessions")
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_me_s_05_admin_forbidden(self, async_client: AsyncClient):
        """管理员不应访问 /api/me/*。"""
        # 获取 admin token(可能首次登录)
        r = await async_client.post(
            "/api/auth/login", json={"username": "admin", "password": "admin"}
        )
        if r.status_code != 200:
            pytest.skip("admin 账号不可用")
        token = r.json()["token"]
        if r.json().get("must_change_password"):
            await async_client.post(
                "/api/auth/change-password",
                json={"old_password": "admin", "new_password": "admin123"},
                headers={"Authorization": f"Bearer {token}"},
            )
            r2 = await async_client.post(
                "/api/auth/login", json={"username": "admin", "password": "admin123"}
            )
            token = r2.json()["token"]
        resp = await async_client.get(
            "/api/me/sessions", headers={"Authorization": f"Bearer {token}"}
        )
        assert resp.status_code == 403


# ---------- GET /api/me/sessions/{id} ----------


@REQUIRE_DB
class TestSessionDetail:
    """ME-D-01~05。"""

    @pytest.mark.asyncio
    async def test_me_d_01_own_session_ok(self, async_client: AsyncClient):
        _, token = await _register_and_login(async_client)
        await _seed_completed_session(async_client, token)
        r_list = await async_client.get(
            "/api/me/sessions", headers={"Authorization": f"Bearer {token}"}
        )
        session_items = r_list.json()["items"]
        assert len(session_items) >= 1
        session_db_id = session_items[0]["id"]
        resp = await async_client.get(
            f"/api/me/sessions/{session_db_id}",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "session" in data
        assert "attempts" in data
        assert isinstance(data["attempts"], list)

    @pytest.mark.asyncio
    async def test_me_d_02_cross_user_denied(self, async_client: AsyncClient):
        """ME-D-02/SEC-PRIV-01: 学生 A 不能读学生 B 的 session。"""
        _, alice_token = await _register_and_login(async_client)
        _, bob_token = await _register_and_login(async_client)
        await _seed_completed_session(async_client, bob_token)

        r_bob_list = await async_client.get(
            "/api/me/sessions", headers={"Authorization": f"Bearer {bob_token}"}
        )
        bob_session_id = r_bob_list.json()["items"][0]["id"]

        resp = await async_client.get(
            f"/api/me/sessions/{bob_session_id}",
            headers={"Authorization": f"Bearer {alice_token}"},
        )
        # 规格允许 403 或 404(避免存在性探测),plan 当前实现返回 404
        assert resp.status_code in (403, 404)

    @pytest.mark.asyncio
    async def test_me_d_03_nonexistent(self, async_client: AsyncClient):
        _, token = await _register_and_login(async_client)
        resp = await async_client.get(
            "/api/me/sessions/99999999",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_me_d_04_unauthenticated(self, async_client: AsyncClient):
        resp = await async_client.get("/api/me/sessions/1")
        assert resp.status_code == 401


# ---------- GET /api/me/wrong-questions ----------


@REQUIRE_DB
class TestWrongQuestions:
    """ME-W-01~08。"""

    @pytest.mark.asyncio
    async def test_me_w_01_empty_initially(self, async_client: AsyncClient):
        _, token = await _register_and_login(async_client)
        resp = await async_client.get(
            "/api/me/wrong-questions",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["items"] == []

    @pytest.mark.asyncio
    async def test_me_w_02_after_wrong_submissions(self, async_client: AsyncClient):
        """做一轮全错的会话,错题本应出现至少一道题。"""
        _, token = await _register_and_login(async_client)
        await _seed_completed_session(async_client, token)

        resp = await async_client.get(
            "/api/me/wrong-questions",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        items = resp.json()["items"]
        assert len(items) >= 1
        first = items[0]
        assert "question_id" in first
        assert "last_submitted_at" in first
        assert "last_student_sql" in first

    @pytest.mark.asyncio
    async def test_me_w_03_dedup_by_question(self, async_client: AsyncClient):
        """同一题反复错,错题本中只出现一次。"""
        _, token = await _register_and_login(async_client)
        # 两次完整会话,都全错
        await _seed_completed_session(async_client, token)
        await _seed_completed_session(async_client, token)

        resp = await async_client.get(
            "/api/me/wrong-questions",
            headers={"Authorization": f"Bearer {token}"},
        )
        items = resp.json()["items"]
        q_ids = [i["question_id"] for i in items]
        assert len(q_ids) == len(set(q_ids)), "错题本不应出现重复 question_id"

    @pytest.mark.asyncio
    async def test_me_w_07_unauthenticated(self, async_client: AsyncClient):
        resp = await async_client.get("/api/me/wrong-questions")
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_me_w_08_disabled_user(self, async_client: AsyncClient):
        """停用用户的 token 立即失效,调 wrong-questions 返回 401(token_invalidate_at)。"""
        from app.services.database import get_pool

        sno, token = await _register_and_login(async_client)
        pool = get_pool()
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "UPDATE users SET is_active=0, token_invalidate_at=UTC_TIMESTAMP() WHERE sno=%s",
                    (sno,),
                )
            await conn.commit()
        resp = await async_client.get(
            "/api/me/wrong-questions",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code in (401, 403)
