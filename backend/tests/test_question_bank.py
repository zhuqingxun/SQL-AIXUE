"""题库服务测试（对应测试规格 QB-01 ~ QB-07）。"""

import json
from pathlib import Path
from unittest.mock import patch

import pytest


class TestQuestionBankFunctions:
    """题库加载和抽题功能测试。"""

    def test_qb01_load_questions(self, questions_json_path: Path):
        """QB-01: 题库 JSON 文件成功加载。"""
        from app.services import question_bank

        with patch.object(question_bank, "_questions", []), \
             patch.object(question_bank, "_questions_by_id", {}):
            # 替换数据路径
            data = json.loads(questions_json_path.read_text(encoding="utf-8"))
            question_bank._questions = data
            question_bank._questions_by_id = {q["id"]: q for q in data}

            assert len(question_bank._questions) > 0

    def test_qb02_question_fields(self, sample_questions: list[dict]):
        """QB-02: 每题含所有必需字段。"""
        required_fields = {
            "id", "title", "description", "difficulty",
            "knowledge_points", "tables", "answer_sql", "order_matters",
        }
        for q in sample_questions:
            missing = required_fields - set(q.keys())
            assert not missing, f"题目 {q.get('id', '?')} 缺少字段: {missing}"

    def test_qb03_difficulty_values(self, sample_questions: list[dict]):
        """QB-03: difficulty 仅为 easy 或 medium。"""
        for q in sample_questions:
            assert q["difficulty"] in ("easy", "medium"), (
                f"题目 {q['id']} 的难度值无效: {q['difficulty']}"
            )

    def test_qb04_random_selection_distribution(self, sample_questions: list[dict]):
        """QB-04: draw_questions 返回 3 easy + 2 medium，无重复。"""
        from app.services import question_bank

        # 注入测试数据
        question_bank._questions = sample_questions
        question_bank._questions_by_id = {q["id"]: q for q in sample_questions}

        selected = question_bank.draw_questions(easy_count=3, medium_count=2)

        assert len(selected) == 5

        easy_count = sum(1 for q in selected if q["difficulty"] == "easy")
        medium_count = sum(1 for q in selected if q["difficulty"] == "medium")
        assert easy_count == 3, f"简单题数量不对: {easy_count}"
        assert medium_count == 2, f"中等题数量不对: {medium_count}"

        ids = [q["id"] for q in selected]
        assert len(ids) == len(set(ids)), f"存在重复题目: {ids}"

    def test_get_question_by_id(self, sample_questions: list[dict]):
        """通过 ID 获取题目。"""
        from app.services import question_bank

        question_bank._questions = sample_questions
        question_bank._questions_by_id = {q["id"]: q for q in sample_questions}

        q = question_bank.get_question("q001")
        assert q is not None
        assert q["id"] == "q001"

    def test_get_nonexistent_question(self, sample_questions: list[dict]):
        """获取不存在的题目返回 None。"""
        from app.services import question_bank

        question_bank._questions = sample_questions
        question_bank._questions_by_id = {q["id"]: q for q in sample_questions}

        q = question_bank.get_question("nonexistent")
        assert q is None


class TestQuestionBankDataIntegrity:
    """题库数据文件完整性测试（需要真实题库文件）。"""

    @pytest.fixture
    def real_questions_path(self) -> Path:
        path = Path("D:/CODE/SQL_AIXUE/backend/app/data/questions.json")
        if not path.exists():
            pytest.skip("题库文件不存在")
        return path

    def test_real_qb01_load(self, real_questions_path: Path):
        """真实题库文件可加载。"""
        data = json.loads(real_questions_path.read_text(encoding="utf-8"))
        assert isinstance(data, list)
        assert len(data) >= 10, f"题库数量不足: {len(data)} < 10"

    def test_real_qb03_difficulty_distribution(self, real_questions_path: Path):
        """真实题库难度分布满足要求（至少 3 easy + 2 medium）。"""
        data = json.loads(real_questions_path.read_text(encoding="utf-8"))
        easy = [q for q in data if q["difficulty"] == "easy"]
        medium = [q for q in data if q["difficulty"] == "medium"]
        assert len(easy) >= 3, f"简单题不足: {len(easy)}"
        assert len(medium) >= 2, f"中等题不足: {len(medium)}"

    def test_real_qb02_fields(self, real_questions_path: Path):
        """真实题库每题字段完整。"""
        data = json.loads(real_questions_path.read_text(encoding="utf-8"))
        required = {"id", "title", "description", "difficulty", "knowledge_points", "tables", "answer_sql", "order_matters"}
        for q in data:
            missing = required - set(q.keys())
            assert not missing, f"题目 {q.get('id', '?')} 缺少: {missing}"

    def test_real_qb_unique_ids(self, real_questions_path: Path):
        """真实题库 ID 唯一。"""
        data = json.loads(real_questions_path.read_text(encoding="utf-8"))
        ids = [q["id"] for q in data]
        assert len(ids) == len(set(ids)), "存在重复 ID"
