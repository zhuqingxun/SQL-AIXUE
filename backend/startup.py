"""启动脚本：等待 MySQL 就绪并自动初始化数据库"""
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
    log.error("MySQL 启动超时，退出")
    sys.exit(1)


async def init_db_if_needed(host: str, port: int, user: str, password: str, db: str) -> None:
    import asyncmy
    conn = await asyncmy.connect(host=host, port=port, user=user, password=password, db=db)
    try:
        async with conn.cursor() as cur:
            await cur.execute("SHOW TABLES LIKE 'student'")
            if await cur.fetchone():
                log.info("数据库已初始化，跳过")
                return

        log.info("数据库为空，开始初始化...")
        sql_path = Path(__file__).parent / "app" / "data" / "init_db.sql"
        raw_sql = sql_path.read_text(encoding="utf-8")

        # 过滤掉 CREATE DATABASE / USE / 注释行（数据库已由 MySQL 镜像创建）
        lines = []
        for line in raw_sql.splitlines():
            stripped = line.strip()
            if stripped.startswith("--") or not stripped:
                continue
            if stripped.upper().startswith("CREATE DATABASE") or stripped.upper().startswith("USE "):
                continue
            lines.append(line)

        # 按分号分割语句
        statements = " ".join(lines).split(";")
        async with conn.cursor() as cur:
            for stmt in statements:
                stmt = stmt.strip()
                if stmt:
                    await cur.execute(stmt)
        await conn.commit()
        log.info("数据库初始化完成")
    finally:
        await conn.ensure_closed()


async def main() -> None:
    host = os.environ["DB_HOST"]
    port = int(os.environ.get("DB_PORT", "3306"))
    user = os.environ["DB_USER"]
    password = os.environ["DB_PASSWORD"]
    db = os.environ["DB_NAME"]

    await wait_for_mysql(host, port, user, password, db)
    await init_db_if_needed(host, port, user, password, db)


if __name__ == "__main__":
    asyncio.run(main())
