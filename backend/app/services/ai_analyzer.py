import logging
from openai import AsyncOpenAI
from app.config import settings

logger = logging.getLogger(__name__)

client: AsyncOpenAI | None = None

def init_client():
    global client
    if settings.DEEPSEEK_API_KEY:
        client = AsyncOpenAI(
            base_url="https://api.deepseek.com",
            api_key=settings.DEEPSEEK_API_KEY,
        )

SYSTEM_PROMPT = '''你是一位耐心、友好的 SQL 教学助手，专门帮助刚开始学习 SQL 的大学生。
你的回复必须：
1. 使用简洁的中文
2. 面向零基础初学者，避免使用高级术语
3. 指出具体的错误位置和原因
4. 给出明确的修改建议
5. 控制在 3-5 句话以内'''

async def analyze_wrong_answer(question_desc: str, student_sql: str, answer_sql: str, diff_reason: str) -> str:
    """分析答案错误"""
    if not client:
        return f'你的查询结果与标准答案不一致。{diff_reason}。请对照正确答案检查你的 SQL。'
    try:
        resp = await client.chat.completions.create(
            model=settings.DEEPSEEK_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"""学生在做以下 SQL 练习题时答错了，请分析错误原因并给出修改建议。

题目: {question_desc}
学生的 SQL: {student_sql}
正确的 SQL: {answer_sql}
结果差异: {diff_reason}

请用简洁中文分析错误原因和修改建议。"""}
            ],
            temperature=0.3,
            max_tokens=300,
        )
        return resp.choices[0].message.content or "分析生成失败，请对照正确答案检查。"
    except Exception:
        logger.exception("AI analyze_wrong_answer failed")
        return f'AI 分析暂时不可用。{diff_reason}。请对照正确答案检查你的 SQL。'

async def analyze_syntax_error(student_sql: str, error_msg: str) -> str:
    """分析语法错误"""
    if not client:
        return f'你的 SQL 存在语法错误: {error_msg}'
    try:
        resp = await client.chat.completions.create(
            model=settings.DEEPSEEK_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"""学生写的 SQL 语句有语法错误，MySQL 报错如下。请用通俗中文解释错误原因和修改方法。

学生的 SQL: {student_sql}
MySQL 报错: {error_msg}

请用简洁中文解释错误原因。"""}
            ],
            temperature=0.3,
            max_tokens=200,
        )
        return resp.choices[0].message.content or f'语法错误: {error_msg}'
    except Exception:
        logger.exception("AI analyze_syntax_error failed")
        return f'AI 分析暂时不可用。MySQL 报错: {error_msg}'

async def generate_summary(results: list[dict]) -> str:
    """生成完成总结和学习建议"""
    if not client:
        correct = sum(1 for r in results if r.get("correct"))
        return f'你完成了 {len(results)} 道题，答对 {correct} 道。继续加油!'
    try:
        details = "\n".join([
            f'- 题目: {r["title"]}({r["difficulty"]}，知识点: {",".join(r["knowledge_points"])}) - {"正确" if r["correct"] else "错误"}，尝试 {r["attempts"]} 次'
            for r in results
        ])
        resp = await client.chat.completions.create(
            model=settings.DEEPSEEK_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"""学生刚完成一组 SQL 练习，以下是答题情况。请根据表现给出个性化的学习建议。

{details}

请用 2-3 句中文总结表现并给出具体的学习建议。"""}
            ],
            temperature=0.5,
            max_tokens=300,
        )
        return resp.choices[0].message.content or "练习完成，继续加油!"
    except Exception:
        logger.exception("AI generate_summary failed")
        correct = sum(1 for r in results if r.get("correct"))
        return f'你完成了 {len(results)} 道题，答对 {correct} 道。继续加油!'
