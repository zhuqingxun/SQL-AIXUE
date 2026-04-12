import re
import math
import sqlparse
import asyncio
import logging
from decimal import Decimal
from app.config import settings

logger = logging.getLogger(__name__)

DANGEROUS_KEYWORDS = [
    'DROP', 'DELETE', 'INSERT', 'UPDATE', 'ALTER', 'CREATE', 'TRUNCATE',
    'GRANT', 'REVOKE', 'LOAD', 'CALL', 'PREPARE', 'EXECUTE', 'HANDLER',
    'RENAME', 'LOCK', 'UNLOCK',
]

# 预编译词边界正则(每个关键字一个 pattern)
_DANGEROUS_PATTERNS = [re.compile(r'\b' + kw + r'\b') for kw in DANGEROUS_KEYWORDS]


def validate_sql(sql: str) -> tuple[bool, str]:
    """预检 SQL,仅允许 SELECT 语句"""
    stripped = sql.strip().rstrip(';').strip()
    if not stripped:
        return False, "SQL 语句不能为空"

    # 检测多语句
    parsed_list = sqlparse.parse(stripped)
    if len(parsed_list) > 1:
        return False, "不允许执行多条 SQL 语句"

    stmt = parsed_list[0]
    stmt_type = stmt.get_type()
    if stmt_type != "SELECT":
        return False, f"仅允许 SELECT 查询,检测到: {stmt_type or '未知'}"

    # 拒绝 MySQL 条件注释(可能绕过 sqlparse 类型检测)
    if re.search(r'/\*!', stripped):
        return False, "不允许使用 MySQL 条件注释"

    # 用词边界正则检测危险关键字,避免误判合法列名(如 update_time)
    upper_sql = stripped.upper()
    for i, pattern in enumerate(_DANGEROUS_PATTERNS):
        if pattern.search(upper_sql):
            return False, f"SQL 中包含不允许的关键字: {DANGEROUS_KEYWORDS[i]}"

    # 检测 SELECT INTO OUTFILE / INTO DUMPFILE(文件导出攻击)
    for phrase in ['INTO OUTFILE', 'INTO DUMPFILE']:
        if phrase in upper_sql:
            return False, f"SQL 中包含不允许的关键字: {phrase}"

    return True, ""


def normalize_value(val):
    """标准化单个值用于对比"""
    if val is None:
        return None
    if isinstance(val, Decimal):
        if val == val.to_integral_value():
            return str(int(val))
        return str(val)
    if isinstance(val, float):
        if not math.isfinite(val):
            return str(val)
        if val == int(val):
            return str(int(val))
        return str(val)
    if isinstance(val, int):
        return str(val)
    return str(val).strip()

def normalize_rows(rows: list[tuple]) -> list[tuple]:
    """标准化所有行数据"""
    return [tuple(normalize_value(v) for v in row) for row in rows]


def _sort_key(row: tuple) -> tuple:
    """排序 key: 将 None 放在最前面,避免 str() 将 None 和 'None' 视为等价"""
    return tuple((0, '') if v is None else (1, str(v)) for v in row)


async def execute_sql(pool, sql: str, *, _is_user_sql: bool = True) -> dict:
    """执行 SQL 并返回结果。

    _is_user_sql=True 时启用行数限制和错误信息脱敏(用于学生提交的 SQL)。
    """

    async def _inner():
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "SET SESSION MAX_EXECUTION_TIME = %s", (settings.SQL_TIMEOUT_MS,)
                )
                await cur.execute(sql)
                columns = [desc[0] for desc in cur.description] if cur.description else []
                rows = await cur.fetchall()
                truncated = False
                if _is_user_sql and len(rows) > settings.SQL_MAX_ROWS:
                    rows = rows[:settings.SQL_MAX_ROWS]
                    truncated = True
                result: dict = {
                    "success": True,
                    "columns": columns,
                    "rows": [list(row) for row in rows],
                }
                if truncated:
                    result["warning"] = f"结果超过 {settings.SQL_MAX_ROWS} 行,已截断"
                return result

    try:
        return await asyncio.wait_for(_inner(), timeout=settings.SQL_TIMEOUT_MS / 1000 + 5)
    except asyncio.TimeoutError:
        return {"success": False, "error": "查询执行超时,请优化 SQL 语句"}
    except Exception as e:
        logger.exception("SQL execution error: %s", sql[:100])
        if _is_user_sql:
            err_msg = str(e)
            # 脱敏: 移除可能暴露内部路径/版本的信息,只保留 MySQL 错误消息
            for prefix in ('(', '['):
                if err_msg.startswith(prefix):
                    # asyncmy 错误格式: (errno, msg) - 只取 msg 部分
                    parts = err_msg.split(',', 1)
                    if len(parts) == 2:
                        err_msg = parts[1].strip().strip(")'\"")
                    break
            return {"success": False, "error": err_msg}
        return {"success": False, "error": str(e)}

def compare_results(student_result: dict, answer_result: dict, order_matters: bool) -> dict:
    """对比学生结果和标准答案结果集"""
    s_cols = student_result["columns"]
    a_cols = answer_result["columns"]

    # 列数对比
    if len(s_cols) != len(a_cols):
        return {
            "match": False,
            "reason": f"列数不匹配: 你的查询返回 {len(s_cols)} 列，期望 {len(a_cols)} 列"
        }

    s_rows = normalize_rows([tuple(r) for r in student_result["rows"]])
    a_rows = normalize_rows([tuple(r) for r in answer_result["rows"]])

    # 行数对比
    if len(s_rows) != len(a_rows):
        return {
            "match": False,
            "reason": f"行数不匹配: 你的查询返回 {len(s_rows)} 行，期望 {len(a_rows)} 行"
        }

    # 数据对比
    if order_matters:
        match = s_rows == a_rows
    else:
        match = sorted(s_rows, key=_sort_key) == sorted(a_rows, key=_sort_key)

    if not match:
        return {
            "match": False,
            "reason": "查询结果数据不一致"
        }

    return {"match": True}
