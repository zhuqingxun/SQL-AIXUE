import json
import random
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

_questions: list[dict] = []
_questions_by_id: dict[str, dict] = {}

def load_questions():
    """加载题库数据"""
    global _questions, _questions_by_id
    data_path = Path(__file__).parent.parent / "data" / "questions.json"
    with open(data_path, "r", encoding="utf-8") as f:
        _questions = json.load(f)
    _questions_by_id = {q["id"]: q for q in _questions}
    logger.info("Loaded %d questions", len(_questions))

def draw_questions(easy_count: int = 3, medium_count: int = 2) -> list[dict]:
    """随机抽取题目"""
    easy = [q for q in _questions if q["difficulty"] == "easy"]
    medium = [q for q in _questions if q["difficulty"] == "medium"]

    selected_easy = random.sample(easy, min(easy_count, len(easy)))
    selected_medium = random.sample(medium, min(medium_count, len(medium)))

    result = selected_easy + selected_medium
    random.shuffle(result)
    return result

def get_question(question_id: str) -> dict | None:
    """按 ID 获取题目"""
    return _questions_by_id.get(question_id)
