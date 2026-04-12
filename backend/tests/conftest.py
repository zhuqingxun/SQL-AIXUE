"""pytest 公共 fixtures，供所有测试模块使用。"""

import json
import os
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient


@pytest_asyncio.fixture(scope="session", autouse=True)
async def _init_db_pool():
    """集成测试需要 pool 在 session 开始时初始化(test_migration 等直接用 get_pool)。

    只在 SQL_AIXUE_TEST_DB=1 时生效。
    """
    if os.getenv("SQL_AIXUE_TEST_DB") != "1":
        yield
        return
    from app.services.database import create_pool, close_pool
    from app.services.question_bank import load_questions
    from app.services.ai_analyzer import init_client
    from app.services.admin_seed import seed_admin

    load_questions()
    init_client()
    await create_pool()
    await seed_admin()
    yield
    await close_pool()


@pytest.fixture
def sample_questions() -> list[dict]:
    """返回测试用题目数据。"""
    return [
        {
            "id": "q001",
            "title": "查询所有学生信息",
            "description": "查询 student 表中所有学生的学号、姓名和性别",
            "difficulty": "easy",
            "knowledge_points": ["SELECT", "基本查询"],
            "tables": ["student"],
            "answer_sql": "SELECT sno, sname, ssex FROM student;",
            "order_matters": False,
        },
        {
            "id": "q002",
            "title": "查询计算机科学���系学生",
            "description": "查询计算机科学院系的所有学生信息",
            "difficulty": "easy",
            "knowledge_points": ["SELECT", "WHERE"],
            "tables": ["student"],
            "answer_sql": "SELECT * FROM student WHERE sdept = '计算机科学';",
            "order_matters": False,
        },
        {
            "id": "q003",
            "title": "查询年龄大于19的学生",
            "description": "查询年龄大于 19 岁的学生的姓名和年龄",
            "difficulty": "easy",
            "knowledge_points": ["SELECT", "WHERE", "比较运算符"],
            "tables": ["student"],
            "answer_sql": "SELECT sname, sage FROM student WHERE sage > 19;",
            "order_matters": False,
        },
        {
            "id": "q010",
            "title": "按成绩降序排列",
            "description": "查询选修了 C001 课程的学生学号和成绩，按成绩降序排列",
            "difficulty": "medium",
            "knowledge_points": ["SELECT", "WHERE", "ORDER BY"],
            "tables": ["sc"],
            "answer_sql": "SELECT sno, grade FROM sc WHERE cno = 'C001' ORDER BY grade DESC;",
            "order_matters": True,
        },
        {
            "id": "q011",
            "title": "统计各课程选课人数",
            "description": "统计每门课程的选课人数，显示课程号和选课人数",
            "difficulty": "medium",
            "knowledge_points": ["GROUP BY", "COUNT"],
            "tables": ["sc"],
            "answer_sql": "SELECT cno, COUNT(*) AS cnt FROM sc GROUP BY cno;",
            "order_matters": False,
        },
    ]


@pytest.fixture
def questions_json_path(tmp_path: Path, sample_questions: list[dict]) -> Path:
    """创建临时题库 JSON 文件并返回路径。"""
    json_file = tmp_path / "questions.json"
    json_file.write_text(json.dumps(sample_questions, ensure_ascii=False), encoding="utf-8")
    return json_file


@pytest.fixture
def mock_db_pool() -> AsyncMock:
    """模拟 asyncmy 连接池。"""
    pool = AsyncMock()
    conn = AsyncMock()
    cursor = AsyncMock()

    # pool.acquire() 返回 connection context manager
    pool.acquire.return_value.__aenter__ = AsyncMock(return_value=conn)
    pool.acquire.return_value.__aexit__ = AsyncMock(return_value=False)

    conn.cursor.return_value.__aenter__ = AsyncMock(return_value=cursor)
    conn.cursor.return_value.__aexit__ = AsyncMock(return_value=False)

    cursor.description = [("sno",), ("sname",), ("ssex",)]
    cursor.fetchall = AsyncMock(
        return_value=[
            ("20180001", "李勇", "男"),
            ("20180002", "刘晨", "女"),
        ]
    )

    pool._cursor = cursor
    pool._conn = conn
    return pool


@pytest.fixture
def session_id() -> str:
    """返回一个测试用 session_id。"""
    return str(uuid.uuid4())
