"""启动脚本:等待 MySQL 就绪并运行版本化 SQL 迁移"""
import asyncio
import os
import sys
import logging
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)


async def wait_for_mysql(host: str, port: int, user: str, password: str, db: str, retries: int = 30) -> None:
    import asyncmy
    for i in range(retries):
        try:
            conn = await asyncmy.connect(host=host, port=port, user=user, password=password, db=db)
            await conn.ensure_closed()
            log.info("MySQL 已就绪")
            return
        except Exception as e:
            log.info(f"等待 MySQL ({i+1}/{retries}): {e}")
            await asyncio.sleep(2)
    log.error("MySQL 启动超时,退出")
    sys.exit(1)


async def run_migrations(host: str, port: int, user: str, password: str, db: str) -> None:
    import asyncmy
    conn = await asyncmy.connect(host=host, port=port, user=user, password=password, db=db)
    try:
        # 1. 确保元表存在
        async with conn.cursor() as cur:
            await cur.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "version VARCHAR(20) PRIMARY KEY, "
                "applied_at DATETIME DEFAULT CURRENT_TIMESTAMP)"
            )
        await conn.commit()

        # 2. 向后兼容: student 表已存在则 mark 001 已应用
        async with conn.cursor() as cur:
            await cur.execute("SHOW TABLES LIKE 'student'")
            has_student = bool(await cur.fetchone())
            await cur.execute("SELECT version FROM schema_migrations")
            applied = {row[0] for row in await cur.fetchall()}
            if has_student and "001" not in applied:
                await cur.execute(
                    "INSERT IGNORE INTO schema_migrations (version) VALUES ('001')"
                )
                applied.add("001")
        await conn.commit()

        # 3. 扫描 migrations/ 目录,按文件名前缀顺序应用未执行的迁移
        migrations_dir = Path(__file__).parent / "app" / "data" / "migrations"
        if not migrations_dir.exists():
            log.warning(f"迁移目录不存在: {migrations_dir}")
            return
        files = sorted(migrations_dir.glob("*.sql"))
        for f in files:
            version = f.stem.split("_")[0]
            if version in applied:
                log.info(f"迁移 {f.name} 已应用,跳过")
                continue
            log.info(f"应用迁移 {f.name}...")
            raw = f.read_text(encoding="utf-8")
            lines = []
            for line in raw.splitlines():
                stripped = line.strip()
                if not stripped or stripped.startswith("--"):
                    continue
                if stripped.upper().startswith("CREATE DATABASE") or stripped.upper().startswith("USE "):
                    continue
                lines.append(line)
            statements = [s.strip() for s in " ".join(lines).split(";") if s.strip()]
            async with conn.cursor() as cur:
                for stmt in statements:
                    await cur.execute(stmt)
                await cur.execute(
                    "INSERT INTO schema_migrations (version) VALUES (%s)", (version,)
                )
            await conn.commit()
            log.info(f"迁移 {f.name} 完成")
    finally:
        await conn.ensure_closed()


async def main() -> None:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent / ".env")

    host = os.environ["DB_HOST"]
    port = int(os.environ.get("DB_PORT", "3306"))
    user = os.environ["DB_USER"]
    password = os.environ["DB_PASSWORD"]
    db = os.environ["DB_NAME"]

    await wait_for_mysql(host, port, user, password, db)
    await run_migrations(host, port, user, password, db)


if __name__ == "__main__":
    asyncio.run(main())
