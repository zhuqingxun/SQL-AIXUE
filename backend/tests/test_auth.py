"""认证模块测试(对应测试规格 AUTH-* / SEC-HASH-* / SEC-TOK-* / SEC-FORCE-*)。

覆盖:
- 密码哈希服务(单元,不依赖 DB)
- JWT token 签发/解析/过期(单元,不依赖 DB)
- 注册/登录/改密/登出/me(集成,需要 MySQL)

集成测试在无 MySQL 环境通过 pytest.mark.skipif 跳过。
"""

from __future__ import annotations

import os
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

# 集成测试需要真实数据库;无 DB 时跳过
REQUIRE_DB = pytest.mark.skipif(
    os.getenv("SQL_AIXUE_TEST_DB") != "1",
    reason="集成测试需要 MySQL 数据库环境(设置 SQL_AIXUE_TEST_DB=1 启用)"
)


# ---------- 单元测试: 密码哈希(SEC-HASH-*) ----------


class TestPasswordHashing:
    """对应 SEC-HASH-01 ~ SEC-HASH-05。"""

    def test_sec_hash_01_salt_different(self):
        """SEC-HASH-01: 同一密码两次哈希的结果不同(盐值每次不同)。"""
        from app.services.password import hash_password

        h1 = hash_password("test123456")
        h2 = hash_password("test123456")
        assert h1 != h2, "bcrypt 每次生成新盐,哈希结果必须不同"

    def test_sec_hash_02_bcrypt_prefix(self):
        """SEC-HASH-02: 哈希以 bcrypt 前缀 `$2b$` 开头。"""
        from app.services.password import hash_password

        h = hash_password("test123456")
        assert h.startswith("$2b$") or h.startswith("$2a$"), f"非 bcrypt 前缀: {h[:8]}"

    def test_sec_hash_03_no_plaintext(self):
        """SEC-HASH-03: 哈希结果不包含明文密码。"""
        from app.services.password import hash_password

        plain = "secret_pwd_9876"
        h = hash_password(plain)
        assert plain not in h, "哈希中不得出现明文密码"

    def test_sec_hash_05_verify_via_bcrypt(self):
        """SEC-HASH-05: 正确密码 verify 返回 True。"""
        from app.services.password import hash_password, verify_password

        h = hash_password("correct_pwd")
        assert verify_password("correct_pwd", h) is True

    def test_hash_wrong_password_false(self):
        """错误密码 verify 返回 False。"""
        from app.services.password import hash_password, verify_password

        h = hash_password("correct_pwd")
        assert verify_password("wrong_pwd", h) is False

    def test_hash_empty_string(self):
        """空字符串密码 verify 行为:应返回 False 或抛出。"""
        from app.services.password import hash_password, verify_password

        h = hash_password("nonempty")
        assert verify_password("", h) is False

    def test_hash_non_bcrypt_input_returns_false(self):
        """verify_password 对非 bcrypt 哈希应优雅返回 False(见 plan 任务 6 GOTCHA)。"""
        from app.services.password import verify_password

        assert verify_password("any", "not-a-bcrypt-hash") is False

    def test_hash_unicode_password(self):
        """Unicode 中文密码可哈希与校验。"""
        from app.services.password import hash_password, verify_password

        h = hash_password("密码123456")
        assert verify_password("密码123456", h) is True
        assert verify_password("密码1234", h) is False

    def test_hash_boundary_72_bytes(self):
        """bcrypt 硬限制 72 字节:边界之内应成功。"""
        from app.services.password import hash_password, verify_password

        pwd = "a" * 72
        h = hash_password(pwd)
        assert verify_password(pwd, h) is True

    def test_hash_over_72_bytes_raises(self):
        """超过 72 字节应抛 ValueError(见 plan 任务 6 实现)。"""
        from app.services.password import hash_password

        with pytest.raises(ValueError):
            hash_password("a" * 73)


# ---------- 单元测试: JWT Token (SEC-TOK-*) ----------


class TestJWTToken:
    """对应 AUTH-LOG-08 / SEC-TOK-01 ~ SEC-TOK-04。需要 JWT_SECRET 环境变量。"""

    @pytest.fixture(autouse=True)
    def _set_jwt_secret(self, monkeypatch):
        """确保测试中 JWT_SECRET 非空。"""
        monkeypatch.setenv("JWT_SECRET", "test_secret_for_unit_tests_only_dont_use_prod")
        from app.config import settings

        settings.JWT_SECRET = "test_secret_for_unit_tests_only_dont_use_prod"

    def test_auth_tok_01_create_decode_roundtrip(self):
        """AUTH-TOKEN-01: create_token 生成的 token 可被 decode_token 还原。"""
        from app.services.auth import create_token, decode_token

        token, exp = create_token(42, "student")
        payload = decode_token(token)
        assert payload["sub"] == "42"
        assert payload["role"] == "student"
        assert "iat" in payload
        assert "exp" in payload

    def test_auth_log_08_expires_next_midnight(self):
        """AUTH-LOG-08: token expires_at 为次日 00:00 UTC。"""
        from app.services.auth import create_token

        token, exp = create_token(1, "student")
        now = datetime.now(timezone.utc)
        tomorrow_midnight = datetime.combine(
            (now + timedelta(days=1)).date(),
            datetime.min.time(),
            tzinfo=timezone.utc,
        )
        assert exp == tomorrow_midnight

    def test_sec_tok_01_tampered_token_rejected(self):
        """SEC-TOK-01: 篡改 token 后 decode 抛异常。"""
        from app.services.auth import create_token, decode_token

        token, _ = create_token(1, "student")
        tampered = token[:-5] + "xxxxx"
        with pytest.raises(ValueError):
            decode_token(tampered)

    def test_sec_tok_02_random_string_rejected(self):
        """SEC-TOK-02: 随机字符串无法作为有效 token。"""
        from app.services.auth import decode_token

        with pytest.raises(ValueError):
            decode_token("this-is-not-a-jwt")

    def test_sec_tok_03_expired_token_rejected(self, monkeypatch):
        """SEC-TOK-03: 过期 token 被拒绝。"""
        from jose import jwt as jose_jwt
        from app.config import settings
        from app.services.auth import decode_token

        past_exp = int((datetime.now(timezone.utc) - timedelta(hours=1)).timestamp())
        iat = int((datetime.now(timezone.utc) - timedelta(hours=2)).timestamp())
        expired_payload = {"sub": "1", "role": "student", "exp": past_exp, "iat": iat}
        expired_token = jose_jwt.encode(
            expired_payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM
        )
        with pytest.raises(ValueError):
            decode_token(expired_token)

    def test_auth_tok_admin_role(self):
        """管理员 token 的 role 字段为 admin。"""
        from app.services.auth import create_token, decode_token

        token, _ = create_token(1, "admin")
        payload = decode_token(token)
        assert payload["role"] == "admin"

    def test_auth_tok_iat_monotonic(self):
        """连续签发的 token iat 应单调递增(同秒内可相等)。"""
        from app.services.auth import create_token, decode_token

        t1, _ = create_token(1, "student")
        time.sleep(1.01)
        t2, _ = create_token(1, "student")
        p1 = decode_token(t1)
        p2 = decode_token(t2)
        assert p2["iat"] >= p1["iat"]


# ---------- 集成测试: 认证 API 端点 ----------


@pytest.fixture
async def async_client() -> AsyncIterator[AsyncClient]:
    """启动 FastAPI app 并返回 httpx AsyncClient(生命周期自动管理)。"""
    from app.main import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


def _unique_sno() -> str:
    """生成 8 位测试学号,避免同一数据库污染。"""
    return "9" + str(int(time.time() * 1000))[-7:]


@REQUIRE_DB
class TestRegister:
    """对应 AUTH-REG-01 ~ AUTH-REG-16。"""

    @pytest.mark.asyncio
    async def test_auth_reg_01_default_class(self, async_client: AsyncClient):
        """AUTH-REG-01: 正常注册到未知班。"""
        sno = _unique_sno()
        resp = await async_client.post(
            "/api/auth/register",
            json={"sno": sno, "sname": "张三", "password": sno, "class_id": 1},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["sno"] == sno
        assert data["class_id"] == 1
        assert data["class_name"] == "未知班"

    @pytest.mark.asyncio
    async def test_auth_reg_03_duplicate_sno(self, async_client: AsyncClient):
        """AUTH-REG-03: 重复学号返回 409。"""
        sno = _unique_sno()
        payload = {"sno": sno, "sname": "张三", "password": "abcdef", "class_id": 1}
        r1 = await async_client.post("/api/auth/register", json=payload)
        assert r1.status_code == 200
        r2 = await async_client.post("/api/auth/register", json=payload)
        assert r2.status_code == 409
        assert "已注册" in r2.json()["detail"]

    @pytest.mark.asyncio
    async def test_auth_reg_04_class_not_found(self, async_client: AsyncClient):
        """AUTH-REG-04: 班级不存在返回 404。"""
        resp = await async_client.post(
            "/api/auth/register",
            json={"sno": _unique_sno(), "sname": "A", "password": "abcdef", "class_id": 99999},
        )
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_auth_reg_08_password_too_short(self, async_client: AsyncClient):
        """AUTH-REG-08: 密码少于 6 位返回 400。"""
        resp = await async_client.post(
            "/api/auth/register",
            json={"sno": _unique_sno(), "sname": "A", "password": "12345", "class_id": 1},
        )
        assert resp.status_code == 400

    @pytest.mark.asyncio
    async def test_auth_reg_09_password_boundary_6(self, async_client: AsyncClient):
        """AUTH-REG-09: 密码恰好 6 位应成功。"""
        resp = await async_client.post(
            "/api/auth/register",
            json={"sno": _unique_sno(), "sname": "A", "password": "abcdef", "class_id": 1},
        )
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_auth_reg_14_password_hashed(self, async_client: AsyncClient):
        """AUTH-REG-14 / SEC-HASH-03: 数据库中不存明文。"""
        from app.services.database import get_pool

        sno = _unique_sno()
        plain = "plaintextcheck"
        await async_client.post(
            "/api/auth/register",
            json={"sno": sno, "sname": "P", "password": plain, "class_id": 1},
        )
        pool = get_pool()
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute("SELECT password_hash FROM users WHERE sno=%s", (sno,))
                row = await cur.fetchone()
        assert row is not None
        assert row[0] != plain
        assert row[0].startswith("$2")

    @pytest.mark.asyncio
    async def test_auth_reg_15_must_change_false(self, async_client: AsyncClient):
        """AUTH-REG-15: 学生自主注册后 must_change_password=0。"""
        from app.services.database import get_pool

        sno = _unique_sno()
        await async_client.post(
            "/api/auth/register",
            json={"sno": sno, "sname": "A", "password": "abcdef", "class_id": 1},
        )
        pool = get_pool()
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "SELECT must_change_password FROM users WHERE sno=%s", (sno,)
                )
                row = await cur.fetchone()
        assert row[0] == 0


@REQUIRE_DB
class TestLogin:
    """对应 AUTH-LOG-01 ~ AUTH-LOG-13。"""

    @pytest.mark.asyncio
    async def test_auth_log_01_student_success(self, async_client: AsyncClient):
        """AUTH-LOG-01: 学生正常登录返回 token。"""
        sno = _unique_sno()
        pwd = "abcdef"
        await async_client.post(
            "/api/auth/register",
            json={"sno": sno, "sname": "A", "password": pwd, "class_id": 1},
        )
        resp = await async_client.post(
            "/api/auth/login", json={"username": sno, "password": pwd}
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["token"]
        assert data["role"] == "student"
        assert data["must_change_password"] is False

    @pytest.mark.asyncio
    async def test_auth_log_03_wrong_password(self, async_client: AsyncClient):
        """AUTH-LOG-03: 密码错返回 401 + 统一错误消息。"""
        sno = _unique_sno()
        await async_client.post(
            "/api/auth/register",
            json={"sno": sno, "sname": "A", "password": "abcdef", "class_id": 1},
        )
        resp = await async_client.post(
            "/api/auth/login", json={"username": sno, "password": "wrongone"}
        )
        assert resp.status_code == 401
        assert "学号或密码" in resp.json()["detail"]

    @pytest.mark.asyncio
    async def test_auth_log_04_nonexistent_user(self, async_client: AsyncClient):
        """AUTH-LOG-04: 不存在学号返回 401 且错误消息相同(不泄露存在性)。"""
        resp = await async_client.post(
            "/api/auth/login", json={"username": "99999999", "password": "anything"}
        )
        assert resp.status_code == 401
        assert "学号或密码" in resp.json()["detail"]

    @pytest.mark.asyncio
    async def test_auth_log_12_login_count_increments(self, async_client: AsyncClient):
        """AUTH-LOG-12: 登录成功后 login_count 字段 +1。"""
        from app.services.database import get_pool

        sno = _unique_sno()
        pwd = "abcdef"
        await async_client.post(
            "/api/auth/register",
            json={"sno": sno, "sname": "A", "password": pwd, "class_id": 1},
        )
        await async_client.post("/api/auth/login", json={"username": sno, "password": pwd})

        pool = get_pool()
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute("SELECT login_count FROM users WHERE sno=%s", (sno,))
                row = await cur.fetchone()
        assert row[0] >= 1

    @pytest.mark.asyncio
    async def test_sec_sqli_01_login_injection(self, async_client: AsyncClient):
        """SEC-SQLI-01: 登录表单 SQL 注入不能绕过。"""
        resp = await async_client.post(
            "/api/auth/login",
            json={"username": "' OR '1'='1", "password": "anything"},
        )
        assert resp.status_code == 401


@REQUIRE_DB
class TestChangePassword:
    """对应 AUTH-CHG-01 ~ AUTH-CHG-12。"""

    @pytest.mark.asyncio
    async def test_auth_chg_02_normal_change(self, async_client: AsyncClient):
        """AUTH-CHG-02: 非首次改密正常流程。"""
        sno = _unique_sno()
        old = "abcdef"
        new = "newpass1"
        await async_client.post(
            "/api/auth/register",
            json={"sno": sno, "sname": "A", "password": old, "class_id": 1},
        )
        r = await async_client.post(
            "/api/auth/login", json={"username": sno, "password": old}
        )
        token = r.json()["token"]

        resp = await async_client.post(
            "/api/auth/change-password",
            json={"old_password": old, "new_password": new},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["must_change_password"] is False

        # 新密码可登录
        r2 = await async_client.post(
            "/api/auth/login", json={"username": sno, "password": new}
        )
        assert r2.status_code == 200

    @pytest.mark.asyncio
    async def test_auth_chg_03_wrong_old_password(self, async_client: AsyncClient):
        """AUTH-CHG-03: 旧密码错返回 401。"""
        sno = _unique_sno()
        await async_client.post(
            "/api/auth/register",
            json={"sno": sno, "sname": "A", "password": "abcdef", "class_id": 1},
        )
        r = await async_client.post(
            "/api/auth/login", json={"username": sno, "password": "abcdef"}
        )
        token = r.json()["token"]

        resp = await async_client.post(
            "/api/auth/change-password",
            json={"old_password": "wrong", "new_password": "newpass1"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_auth_chg_04_new_password_too_short(self, async_client: AsyncClient):
        """AUTH-CHG-04: 新密码少于 6 位返回 400。"""
        sno = _unique_sno()
        await async_client.post(
            "/api/auth/register",
            json={"sno": sno, "sname": "A", "password": "abcdef", "class_id": 1},
        )
        r = await async_client.post(
            "/api/auth/login", json={"username": sno, "password": "abcdef"}
        )
        token = r.json()["token"]

        resp = await async_client.post(
            "/api/auth/change-password",
            json={"old_password": "abcdef", "new_password": "12345"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 400

    @pytest.mark.asyncio
    async def test_auth_chg_07_unauthenticated(self, async_client: AsyncClient):
        """AUTH-CHG-07: 未登录改密返回 401。"""
        resp = await async_client.post(
            "/api/auth/change-password",
            json={"old_password": "x", "new_password": "newpass1"},
        )
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_auth_chg_09_old_token_still_valid(self, async_client: AsyncClient):
        """AUTH-CHG-09: 改密后原 token 仍可用(PRD 场景 4)。"""
        sno = _unique_sno()
        await async_client.post(
            "/api/auth/register",
            json={"sno": sno, "sname": "A", "password": "abcdef", "class_id": 1},
        )
        r = await async_client.post(
            "/api/auth/login", json={"username": sno, "password": "abcdef"}
        )
        token = r.json()["token"]

        await async_client.post(
            "/api/auth/change-password",
            json={"old_password": "abcdef", "new_password": "newpass1"},
            headers={"Authorization": f"Bearer {token}"},
        )
        # 原 token 继续调 me 应成功
        resp = await async_client.get(
            "/api/auth/me", headers={"Authorization": f"Bearer {token}"}
        )
        assert resp.status_code == 200


@REQUIRE_DB
class TestLogout:
    """对应 AUTH-OUT-01 ~ AUTH-OUT-07。"""

    @pytest.mark.asyncio
    async def test_auth_out_02_token_invalidated_after_logout(self, async_client: AsyncClient):
        """AUTH-OUT-02: logout 后同一 token 不再可用。"""
        sno = _unique_sno()
        await async_client.post(
            "/api/auth/register",
            json={"sno": sno, "sname": "A", "password": "abcdef", "class_id": 1},
        )
        r = await async_client.post(
            "/api/auth/login", json={"username": sno, "password": "abcdef"}
        )
        token = r.json()["token"]

        # logout
        resp_out = await async_client.post(
            "/api/auth/logout", headers={"Authorization": f"Bearer {token}"}
        )
        assert resp_out.status_code == 200

        # 再用同一 token 调 me → 应失效
        resp_me = await async_client.get(
            "/api/auth/me", headers={"Authorization": f"Bearer {token}"}
        )
        assert resp_me.status_code == 401

    @pytest.mark.asyncio
    async def test_auth_out_03_no_token(self, async_client: AsyncClient):
        """AUTH-OUT-03: 无 token 调 logout 也应返回 200(幂等)或 401。"""
        resp = await async_client.post("/api/auth/logout")
        assert resp.status_code in (200, 401)


@REQUIRE_DB
class TestGetMe:
    """对应 AUTH-ME-01 ~ AUTH-ME-06。"""

    @pytest.mark.asyncio
    async def test_auth_me_01_student(self, async_client: AsyncClient):
        """AUTH-ME-01: 学生 me 返回学生信息。"""
        sno = _unique_sno()
        await async_client.post(
            "/api/auth/register",
            json={"sno": sno, "sname": "A", "password": "abcdef", "class_id": 1},
        )
        r = await async_client.post(
            "/api/auth/login", json={"username": sno, "password": "abcdef"}
        )
        token = r.json()["token"]

        resp = await async_client.get(
            "/api/auth/me", headers={"Authorization": f"Bearer {token}"}
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["role"] == "student"
        assert data["sno"] == sno

    @pytest.mark.asyncio
    async def test_auth_me_03_no_token(self, async_client: AsyncClient):
        """AUTH-ME-03: 无 token 返回 401。"""
        resp = await async_client.get("/api/auth/me")
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_auth_me_05_tampered_token(self, async_client: AsyncClient):
        """AUTH-ME-05: 篡改 token 返回 401。"""
        resp = await async_client.get(
            "/api/auth/me",
            headers={"Authorization": "Bearer this-is-not-a-valid-jwt"},
        )
        assert resp.status_code == 401


@REQUIRE_DB
class TestForcedChangePassword:
    """对应 SEC-FORCE-01 ~ SEC-FORCE-06。

    测试 must_change_password=1 的用户(如 admin 首次登录 / CSV 导入学生)
    访问受保护接口被 403 拦截,仅 /api/auth/change-password 和 /api/auth/me 可通过。
    """

    @pytest.mark.asyncio
    async def test_sec_force_01_admin_first_login_blocked(self, async_client: AsyncClient):
        """SEC-FORCE-01: 管理员首次登录(must_change_password=true)调用管理 API 被 403。"""
        # admin 默认账号(由 seed_admin 创建)
        r = await async_client.post(
            "/api/auth/login", json={"username": "admin", "password": "admin"}
        )
        if r.status_code != 200:
            pytest.skip("admin 账号不存在或密码已更改,无法测试首次登录场景")
        data = r.json()
        if not data.get("must_change_password"):
            pytest.skip("admin 已不是首次登录状态")
        token = data["token"]

        # 试图访问需 require_user 的端点
        resp = await async_client.get(
            "/api/admin/classes", headers={"Authorization": f"Bearer {token}"}
        )
        assert resp.status_code == 403
        assert "must_change_password" in resp.json().get("detail", "")

    @pytest.mark.asyncio
    async def test_sec_force_03_me_endpoint_accessible(self, async_client: AsyncClient):
        """SEC-FORCE-03: 未改密学生仍可访问 /api/auth/me (不被 require_user 拦截)。"""
        # 模拟:手动把学生 must_change_password 设为 1 后尝试 /auth/me
        from app.services.database import get_pool

        sno = _unique_sno()
        await async_client.post(
            "/api/auth/register",
            json={"sno": sno, "sname": "A", "password": "abcdef", "class_id": 1},
        )
        pool = get_pool()
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "UPDATE users SET must_change_password=1 WHERE sno=%s", (sno,)
                )
        r = await async_client.post(
            "/api/auth/login", json={"username": sno, "password": "abcdef"}
        )
        token = r.json()["token"]
        assert r.json()["must_change_password"] is True

        resp = await async_client.get(
            "/api/auth/me", headers={"Authorization": f"Bearer {token}"}
        )
        assert resp.status_code == 200
