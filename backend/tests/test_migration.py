"""数据库迁移与初始化测试(对应 MIG-01~10 + SEC-MIG-*)。

这些测试需要独立 MySQL 环境,通过 SQL_AIXUE_TEST_DB=1 启用。
默认使用已运行应用的同一 DB(非隔离),只读断言为主,避免破坏性写操作。
"""

from __future__ import annotations

import os

import pytest

REQUIRE_DB = pytest.mark.skipif(
    os.getenv("SQL_AIXUE_TEST_DB") != "1",
    reason="集成测试需要 MySQL 环境(设置 SQL_AIXUE_TEST_DB=1)",
)


@REQUIRE_DB
class TestSchemaMigrations:
    """MIG-01~03: 元表、版本记录。"""

    @pytest.mark.asyncio
    async def test_mig_01_schema_migrations_table_exists(self):
        """MIG-01: schema_migrations 元表存在。"""
        from app.services.database import get_pool

        pool = get_pool()
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute("SHOW TABLES LIKE 'schema_migrations'")
                row = await cur.fetchone()
        assert row is not None

    @pytest.mark.asyncio
    async def test_mig_01_all_version_rows_present(self):
        """MIG-01/02: 001 和 002 都应有记录。"""
        from app.services.database import get_pool

        pool = get_pool()
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute("SELECT version FROM schema_migrations ORDER BY version")
                rows = await cur.fetchall()
        versions = {r[0] for r in rows}
        assert "001" in versions
        assert "002" in versions

    @pytest.mark.asyncio
    async def test_mig_core_tables_exist(self):
        """MIG-01: 核心四张表(users/classes/practice_session/question_attempt)存在。"""
        from app.services.database import get_pool

        pool = get_pool()
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                for t in ("users", "classes", "practice_session", "question_attempt"):
                    await cur.execute(f"SHOW TABLES LIKE %s", (t,))
                    row = await cur.fetchone()
                    assert row is not None, f"表 {t} 不存在"

    @pytest.mark.asyncio
    async def test_mig_03_unknown_class_seeded(self):
        """MIG-03: classes 表应有 id=1 的"未知班"。"""
        from app.services.database import get_pool

        pool = get_pool()
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute("SELECT id, name FROM classes WHERE id=1")
                row = await cur.fetchone()
        assert row is not None
        assert row[1] == "未知班"


@REQUIRE_DB
class TestAdminSeed:
    """MIG-04~05: 管理员账号初始化。"""

    @pytest.mark.asyncio
    async def test_mig_04_admin_account_exists(self):
        """MIG-04: users 表应有 admin 记录(role=admin)。"""
        from app.services.database import get_pool

        pool = get_pool()
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "SELECT id, sno, role, must_change_password FROM users WHERE role='admin'"
                )
                row = await cur.fetchone()
        assert row is not None, "管理员账号未初始化"
        assert row[2] == "admin"

    @pytest.mark.asyncio
    async def test_mig_04_admin_default_username(self):
        """admin 用户名应来自 ADMIN_USERNAME 环境变量或默认 admin。"""
        from app.services.database import get_pool

        expected = os.getenv("ADMIN_USERNAME", "admin")
        pool = get_pool()
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "SELECT COUNT(*) FROM users WHERE role='admin' AND username=%s",
                    (expected,),
                )
                count = (await cur.fetchone())[0]
        assert count >= 1


@REQUIRE_DB
class TestForeignKeys:
    """MIG-06~08: 外键配置。"""

    @pytest.mark.asyncio
    async def test_mig_06_users_class_fk(self):
        """fk_users_class: 插入 class_id=9999 应失败(FK 约束)。"""
        from app.services.database import get_pool
        from app.services.password import hash_password

        pool = get_pool()
        caught = False
        try:
            async with pool.acquire() as conn:
                async with conn.cursor() as cur:
                    await cur.execute(
                        "INSERT INTO users (role, sno, sname, password_hash, class_id) "
                        "VALUES ('student', 'test_fk', 'X', %s, 999999)",
                        (hash_password("abcdef"),),
                    )
                await conn.commit()
        except Exception:
            caught = True
        assert caught, "FK fk_users_class 应拒绝无效 class_id"

    @pytest.mark.asyncio
    async def test_mig_10_unique_sno(self):
        """UNIQUE KEY: 重复学号插入应失败。"""
        from app.services.database import get_pool
        from app.services.password import hash_password

        pool = get_pool()
        # 先插一条
        test_sno = "fk_unique_test"
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute("DELETE FROM users WHERE sno=%s", (test_sno,))
                await cur.execute(
                    "INSERT INTO users (role, sno, sname, password_hash, class_id) "
                    "VALUES ('student', %s, 'X', %s, 1)",
                    (test_sno, hash_password("abcdef")),
                )
            await conn.commit()

        caught = False
        try:
            async with pool.acquire() as conn:
                async with conn.cursor() as cur:
                    await cur.execute(
                        "INSERT INTO users (role, sno, sname, password_hash, class_id) "
                        "VALUES ('student', %s, 'Y', %s, 1)",
                        (test_sno, hash_password("abcdef")),
                    )
                await conn.commit()
        except Exception:
            caught = True

        # 清理
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute("DELETE FROM users WHERE sno=%s", (test_sno,))
            await conn.commit()

        assert caught, "UNIQUE KEY users.sno 应拒绝重复"


@REQUIRE_DB
class TestIdempotency:
    """MIG-02: 迁移幂等性 (只读断言 —— 不再次执行迁移破坏状态)。"""

    @pytest.mark.asyncio
    async def test_mig_02_no_duplicate_version_rows(self):
        """schema_migrations 同一 version 只应有一行(PK 约束)。"""
        from app.services.database import get_pool

        pool = get_pool()
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "SELECT version, COUNT(*) FROM schema_migrations GROUP BY version"
                )
                rows = await cur.fetchall()
        for version, cnt in rows:
            assert cnt == 1, f"version={version} 出现 {cnt} 次,违反幂等"

    @pytest.mark.asyncio
    async def test_mig_02_rerun_migrations_safe(self, tmp_path):
        """直接调用 run_migrations 两次应不抛,且不新增版本行。"""
        import asyncio

        from app.services.database import get_pool
        from startup import run_migrations

        pool = get_pool()
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute("SELECT COUNT(*) FROM schema_migrations")
                before = (await cur.fetchone())[0]

        host = os.environ["DB_HOST"]
        port = int(os.environ.get("DB_PORT", "3306"))
        user = os.environ["DB_USER"]
        password = os.environ["DB_PASSWORD"]
        db = os.environ["DB_NAME"]
        await run_migrations(host, port, user, password, db)

        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute("SELECT COUNT(*) FROM schema_migrations")
                after = (await cur.fetchone())[0]
        assert after == before, "重复迁移不应新增版本行"


@REQUIRE_DB
class TestIndexes:
    """MIG-09: 索引存在。"""

    @pytest.mark.asyncio
    async def test_mig_09_users_indexes(self):
        from app.services.database import get_pool

        pool = get_pool()
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute("SHOW INDEX FROM users")
                rows = await cur.fetchall()
        # rows: (Table, Non_unique, Key_name, ...)
        key_names = {r[2] for r in rows}
        # UNIQUE sno + PK + last_active 索引至少存在
        assert "PRIMARY" in key_names
        # users.sno 应有 UNIQUE 索引(名字可能是 sno 或 uq_users_sno)
        assert any("sno" in k.lower() for k in key_names)
