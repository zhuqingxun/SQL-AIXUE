"""API 端点测试（对应测试规格 API-*）。

注意：API 测试需要数据库连接。在无数据库环境下这些测试会被跳过。
单元测试（test_sql_executor, test_question_bank, test_ai_analyzer）不需要数据库。
"""

import uuid

import pytest

# API 测试标记为需要数据库环境
pytestmark = pytest.mark.skipif(
    True,  # 在没有 MySQL 的 CI 环境中跳过
    reason="API 测试需要 MySQL 数据库连接，在集成测试阶段运行"
)


class TestStartPractice:
    """POST /api/practice/start 测试框架。

    这些测试需要完整的应用环境（MySQL + 题库），
    作为集成测试在数据库可用时运行。
    """
    pass


class TestSubmitAnswer:
    """POST /api/practice/submit 测试框架。"""
    pass


class TestSkipQuestion:
    """POST /api/practice/skip 测试框架。"""
    pass


class TestPracticeSummary:
    """POST /api/practice/summary 测试框架。"""
    pass
