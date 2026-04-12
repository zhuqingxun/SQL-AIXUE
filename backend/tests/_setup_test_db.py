"""一次性创建测试库 sql_aixue_test 并应用全部迁移"""
import asyncio
import asyncmy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from startup import run_migrations


async def main() -> None:
    root_conn = await asyncmy.connect(
        host="localhost", port=3306, user="root", password="", db="mysql"
    )
    try:
        async with root_conn.cursor() as cur:
            await cur.execute("DROP DATABASE IF EXISTS sql_aixue_test")
            await cur.execute(
                "CREATE DATABASE sql_aixue_test DEFAULT CHARACTER SET utf8mb4"
            )
        await root_conn.commit()
    finally:
        await root_conn.ensure_closed()
    print("Created sql_aixue_test database")

    await run_migrations("localhost", 3306, "root", "", "sql_aixue_test")
    print("Migrations applied")


if __name__ == "__main__":
    asyncio.run(main())
