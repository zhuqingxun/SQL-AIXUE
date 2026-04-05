"""AI 分析服务测试（对应测试规格 AI-*）。"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services import ai_analyzer


class TestAIAnalyzerErrorAnalysis:
    """答案错误分析测试（AI-ERR-*）。"""

    @pytest.mark.asyncio
    async def test_ai_err01_returns_analysis(self):
        """AI-ERR-01: 正常错误分析返回非空文本。"""
        mock_response = MagicMock()
        mock_response.choices = [
            MagicMock(message=MagicMock(content="你的查询缺少了 WHERE 条件。"))
        ]

        mock_client = AsyncMock()
        mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

        with patch.object(ai_analyzer, "client", mock_client):
            result = await ai_analyzer.analyze_wrong_answer(
                question_desc="查询年龄大于 19 的学生",
                student_sql="SELECT * FROM student",
                answer_sql="SELECT * FROM student WHERE sage > 19",
                diff_reason="行数不匹配",
            )

        assert result is not None
        assert len(result) > 0

    @pytest.mark.asyncio
    async def test_ai_err03_chinese_output(self):
        """AI-ERR-03: 分析结果应为中文。"""
        mock_response = MagicMock()
        mock_response.choices = [
            MagicMock(message=MagicMock(content="你的 SQL 语句中缺少了性别列"))
        ]

        mock_client = AsyncMock()
        mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

        with patch.object(ai_analyzer, "client", mock_client):
            result = await ai_analyzer.analyze_wrong_answer(
                question_desc="查询所有学生的学号、姓名和性别",
                student_sql="SELECT sno, sname FROM student",
                answer_sql="SELECT sno, sname, ssex FROM student",
                diff_reason="列数不匹配",
            )

        assert any("\u4e00" <= ch <= "\u9fff" for ch in result), "分析结果应包含中文"


class TestAIAnalyzerSyntaxExplanation:
    """语法错误解释测试（AI-SYN-*）。"""

    @pytest.mark.asyncio
    async def test_ai_syn01_returns_explanation(self):
        """AI-SYN-01: 正常语法错误解释返回非空文本。"""
        mock_response = MagicMock()
        mock_response.choices = [
            MagicMock(message=MagicMock(content="SELECT 拼写错误，写成了 SELCET"))
        ]

        mock_client = AsyncMock()
        mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

        with patch.object(ai_analyzer, "client", mock_client):
            result = await ai_analyzer.analyze_syntax_error(
                student_sql="SELCET * FROM student",
                error_msg="You have an error in your SQL syntax...",
            )

        assert result is not None
        assert len(result) > 0


class TestAIAnalyzerSummaryAdvice:
    """总体学习建议测试（AI-ADV-*）。"""

    @pytest.mark.asyncio
    async def test_ai_adv01_returns_suggestion(self):
        """AI-ADV-01: 正常学习建议返回非空文本。"""
        mock_response = MagicMock()
        mock_response.choices = [
            MagicMock(message=MagicMock(content="你的 WHERE 条件掌握不错，建议加强 ORDER BY 练习。"))
        ]

        mock_client = AsyncMock()
        mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

        with patch.object(ai_analyzer, "client", mock_client):
            result = await ai_analyzer.generate_summary(
                results=[
                    {"title": "查询所有学生", "difficulty": "easy",
                     "knowledge_points": ["SELECT"], "correct": True, "attempts": 1},
                    {"title": "WHERE 条件", "difficulty": "easy",
                     "knowledge_points": ["WHERE"], "correct": False, "attempts": 3},
                ]
            )

        assert result is not None
        assert len(result) > 0


class TestAIAnalyzerFallback:
    """降级处理测试（AI-FALL-*）。"""

    @pytest.mark.asyncio
    async def test_ai_fall01_timeout_fallback(self):
        """AI-FALL-01: API 超时时返回降级文本，不抛异常。"""
        mock_client = AsyncMock()
        mock_client.chat.completions.create = AsyncMock(
            side_effect=TimeoutError("Connection timed out")
        )

        with patch.object(ai_analyzer, "client", mock_client):
            result = await ai_analyzer.analyze_wrong_answer(
                question_desc="test",
                student_sql="SELECT 1",
                answer_sql="SELECT 2",
                diff_reason="结果不一致",
            )

        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.asyncio
    async def test_ai_fall02_api_error_fallback(self):
        """AI-FALL-02: API 返回 500 时降级。"""
        mock_client = AsyncMock()
        mock_client.chat.completions.create = AsyncMock(
            side_effect=Exception("Internal Server Error")
        )

        with patch.object(ai_analyzer, "client", mock_client):
            result = await ai_analyzer.analyze_syntax_error(
                student_sql="SELCET 1",
                error_msg="syntax error",
            )

        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.asyncio
    async def test_ai_fall03_no_client_fallback(self):
        """AI-FALL-03: 无 client（空 API Key）时降级处理。"""
        with patch.object(ai_analyzer, "client", None):
            result = await ai_analyzer.generate_summary(
                results=[
                    {"title": "t", "difficulty": "easy",
                     "knowledge_points": ["SELECT"], "correct": True, "attempts": 1},
                ]
            )

        assert isinstance(result, str)
        assert len(result) > 0
