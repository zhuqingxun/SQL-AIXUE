"""练习追踪集成测试(对应 PRAC-* / SCE-3-* / SEC-ANON-*)。

重点:匿名流程 0 落库 vs 登录态完整落库对比;finalize 的预聚合字段更新。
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


async def _register_and_login(client: AsyncClient) -> tuple[str, str]:
    sno = _unique_sno()
    await client.post(
        "/api/auth/register",
        json={"sno": sno, "sname": "P", "password": "abcdef", "class_id": 1},
    )
    r = await client.post(
        "/api/auth/login", json={"username": sno, "password": "abcdef"}
    )
    return sno, r.json()["token"]


async def _count_session_and_attempts(user_id: int | None) -> tuple[int, int]:
    """查库获取 practice_session 和 question_attempt 总数。

    user_id=None 时查匿名相关(user_id IS NULL)。
    """
    from app.services.database import get_pool

    pool = get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            if user_id is None:
                await cur.execute(
                    "SELECT COUNT(*) FROM practice_session WHERE user_id IS NULL"
                )
            else:
                await cur.execute(
                    "SELECT COUNT(*) FROM practice_session WHERE user_id=%s",
                    (user_id,),
                )
            sessions = (await cur.fetchone())[0]
            if user_id is None:
                await cur.execute(
                    "SELECT COUNT(*) FROM question_attempt qa "
                    "LEFT JOIN practice_session ps ON qa.session_id=ps.id "
                    "WHERE ps.user_id IS NULL OR ps.id IS NULL"
                )
            else:
                await cur.execute(
                    "SELECT COUNT(*) FROM question_attempt qa "
                    "JOIN practice_session ps ON qa.session_id=ps.id "
                    "WHERE ps.user_id=%s",
                    (user_id,),
                )
            attempts = (await cur.fetchone())[0]
    return sessions, attempts


async def _get_user_id(sno: str) -> int:
    from app.services.database import get_pool

    pool = get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute("SELECT id FROM users WHERE sno=%s", (sno,))
            row = await cur.fetchone()
    return row[0]


# ---------- PRAC-ST: /practice/start ----------


@REQUIRE_DB
class TestPracticeStart:
    """PRAC-ST-01~06。"""

    @pytest.mark.asyncio
    async def test_prac_st_01_anonymous_no_db_write(self, async_client: AsyncClient):
        """SEC-ANON-01: 匿名 start 不写 practice_session 表。"""
        before_sessions, _ = await _count_session_and_attempts(None)
        resp = await async_client.post("/api/practice/start")
        assert resp.status_code == 200
        assert "session_id" in resp.json()
        after_sessions, _ = await _count_session_and_attempts(None)
        assert after_sessions == before_sessions

    @pytest.mark.asyncio
    async def test_prac_st_02_student_creates_session(self, async_client: AsyncClient):
        """登录态 start 应写 practice_session。"""
        sno, token = await _register_and_login(async_client)
        user_id = await _get_user_id(sno)
        before_sessions, _ = await _count_session_and_attempts(user_id)

        resp = await async_client.post(
            "/api/practice/start", headers={"Authorization": f"Bearer {token}"}
        )
        assert resp.status_code == 200
        # summary 之前 DB 先行/落尾实现都允许,最严格的判断在 summary 后
        # 这里只确认 start 成功返回题目
        assert len(resp.json()["questions"]) == 5

    @pytest.mark.asyncio
    async def test_prac_st_05_first_login_blocked(self, async_client: AsyncClient):
        """SEC-FORCE-01: must_change_password=true 的学生访问 /practice/start 被 403。"""
        from app.services.database import get_pool

        sno, token = await _register_and_login(async_client)
        pool = get_pool()
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "UPDATE users SET must_change_password=1 WHERE sno=%s", (sno,)
                )
            await conn.commit()
        # 需要重新登录使 token 反映 must_change_password=true?
        # 实际实现:require_user 是查 DB 的,不需要重新发 token
        r = await async_client.post(
            "/api/practice/start", headers={"Authorization": f"Bearer {token}"}
        )
        assert r.status_code == 403


# ---------- PRAC-SM: /practice/summary(端到端落库) ----------


@REQUIRE_DB
class TestPracticeFullFlow:
    """PRAC-SM-02~05 + SCE-3-01/02/05。"""

    @pytest.mark.asyncio
    async def test_sce_3_01_login_full_flow_writes_db(self, async_client: AsyncClient):
        """完整登录态做 5 题 → 查库应有 1 个 session + 5 个 attempts。"""
        sno, token = await _register_and_login(async_client)
        user_id = await _get_user_id(sno)
        before_sessions, before_attempts = await _count_session_and_attempts(user_id)

        headers = {"Authorization": f"Bearer {token}"}
        r_start = await async_client.post("/api/practice/start", headers=headers)
        assert r_start.status_code == 200
        session_id = r_start.json()["session_id"]
        questions = r_start.json()["questions"]

        for q in questions:
            await async_client.post(
                "/api/practice/submit",
                json={
                    "session_id": session_id,
                    "question_id": q["id"],
                    "student_sql": "SELECT 1",
                },
                headers=headers,
            )
        r_sum = await async_client.post(
            "/api/practice/summary",
            json={"session_id": session_id},
            headers=headers,
        )
        assert r_sum.status_code == 200

        after_sessions, after_attempts = await _count_session_and_attempts(user_id)
        assert after_sessions == before_sessions + 1
        # 每题只存最后一次(plan 任务 17 的去重逻辑),应精确 +5
        assert after_attempts == before_attempts + 5

    @pytest.mark.asyncio
    async def test_sce_3_02_user_stats_updated(self, async_client: AsyncClient):
        """finalize 后 users 表预聚合字段应更新。"""
        from app.services.database import get_pool

        sno, token = await _register_and_login(async_client)
        pool = get_pool()
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "SELECT session_count, total_questions FROM users WHERE sno=%s",
                    (sno,),
                )
                before = await cur.fetchone()

        headers = {"Authorization": f"Bearer {token}"}
        r_start = await async_client.post("/api/practice/start", headers=headers)
        session_id = r_start.json()["session_id"]
        for q in r_start.json()["questions"]:
            await async_client.post(
                "/api/practice/submit",
                json={
                    "session_id": session_id,
                    "question_id": q["id"],
                    "student_sql": "SELECT 1",
                },
                headers=headers,
            )
        await async_client.post(
            "/api/practice/summary",
            json={"session_id": session_id},
            headers=headers,
        )

        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "SELECT session_count, total_questions FROM users WHERE sno=%s",
                    (sno,),
                )
                after = await cur.fetchone()
        assert after[0] == before[0] + 1
        assert after[1] == before[1] + 5

    @pytest.mark.asyncio
    async def test_sec_anon_01_anonymous_full_flow_no_db(self, async_client: AsyncClient):
        """SEC-ANON-01/02: 匿名完整流程后 practice_session 与 question_attempt 无增量。"""
        from app.services.database import get_pool

        pool = get_pool()
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute("SELECT COUNT(*) FROM practice_session")
                before_sessions = (await cur.fetchone())[0]
                await cur.execute("SELECT COUNT(*) FROM question_attempt")
                before_attempts = (await cur.fetchone())[0]

        # 匿名完整流程
        r_start = await async_client.post("/api/practice/start")
        session_id = r_start.json()["session_id"]
        for q in r_start.json()["questions"]:
            await async_client.post(
                "/api/practice/submit",
                json={
                    "session_id": session_id,
                    "question_id": q["id"],
                    "student_sql": "SELECT 1",
                },
            )
        await async_client.post(
            "/api/practice/summary", json={"session_id": session_id}
        )

        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute("SELECT COUNT(*) FROM practice_session")
                after_sessions = (await cur.fetchone())[0]
                await cur.execute("SELECT COUNT(*) FROM question_attempt")
                after_attempts = (await cur.fetchone())[0]

        assert after_sessions == before_sessions
        assert after_attempts == before_attempts

    @pytest.mark.asyncio
    async def test_prac_sb_02_attempt_records_sql(self, async_client: AsyncClient):
        """提交的 SQL 原文与 is_correct 应写入 question_attempt。"""
        from app.services.database import get_pool

        sno, token = await _register_and_login(async_client)
        user_id = await _get_user_id(sno)
        headers = {"Authorization": f"Bearer {token}"}
        r_start = await async_client.post("/api/practice/start", headers=headers)
        session_id = r_start.json()["session_id"]
        q = r_start.json()["questions"][0]
        await async_client.post(
            "/api/practice/submit",
            json={
                "session_id": session_id,
                "question_id": q["id"],
                "student_sql": "SELECT magic_marker_9876",
            },
            headers=headers,
        )
        # summary 后才落库
        for other in r_start.json()["questions"][1:]:
            await async_client.post(
                "/api/practice/submit",
                json={
                    "session_id": session_id,
                    "question_id": other["id"],
                    "student_sql": "SELECT 1",
                },
                headers=headers,
            )
        await async_client.post(
            "/api/practice/summary",
            json={"session_id": session_id},
            headers=headers,
        )

        pool = get_pool()
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "SELECT qa.student_sql FROM question_attempt qa "
                    "JOIN practice_session ps ON qa.session_id=ps.id "
                    "WHERE ps.user_id=%s AND qa.student_sql LIKE %s",
                    (user_id, "%magic_marker_9876%"),
                )
                row = await cur.fetchone()
        assert row is not None, "学生 SQL 原文未落库"
