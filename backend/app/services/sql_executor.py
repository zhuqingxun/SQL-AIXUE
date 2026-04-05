import sqlparse
import asyncio
import logging
from decimal import Decimal
from app.config import settings

logger = logging.getLogger(__name__)

DANGEROUS_KEYWORDS = ['DROP', 'DELETE', 'INSERT', 'UPDATE', 'ALTER', 'CREATE', 'TRUNCATE', 'GRANT', 'REVOKE']

def validate_sql(sql: str) -> tuple[bool, str]:
    """预检 SQL，仅允许 SELECT 语句"""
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
        return False, f"仅允许 SELECT 查询，检测到: {stmt_type or '未知'}"

    # 检测危险关键字
    upper_sql = stripped.upper()
    for kw in DANGEROUS_KEYWORDS:
        # 用空格/括号等边界匹配，避免误判包含关键字的表名
        if kw in upper_sql:
            return False, f"SQL 中包含不允许的关键字: {kw}"

    # 检测 SELECT INTO OUTFILE / INTO DUMPFILE（文件导出攻击）
    for pattern in ['INTO OUTFILE', 'INTO DUMPFILE']:
        if pattern in upper_sql:
            return False, f"SQL 中包含不允许的关键字: {pattern}"

    return True, ""

def normalize_value(val):
    """标准化单个值用于对比"""
    if val is None:
        return None
    if isinstance(val, (int, float, Decimal)):
        f = float(val)
        if f == int(f):
            return str(int(f))
        return str(f)
    return str(val).strip()

def normalize_rows(rows: list[tuple]) -> list[tuple]:
    """标准化所有行数据"""
    return [tuple(normalize_value(v) for v in row) for row in rows]

async def execute_sql(pool, sql: str) -> dict:
    """执行 SQL 并返回结果"""
    try:
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                # 设置执行超时
                await cur.execute(f"SET SESSION MAX_EXECUTION_TIME = {settings.SQL_TIMEOUT_MS}")
                await cur.execute(sql)
                columns = [desc[0] for desc in cur.description] if cur.description else []
                rows = await cur.fetchall()
                return {
                    "success": True,
                    "columns": columns,
                    "rows": [list(row) for row in rows]
                }
    except Exception as e:
        logger.exception("SQL execution error: %s", sql[:100])
        return {
            "success": False,
            "error": str(e)
        }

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
        match = sorted(s_rows, key=str) == sorted(a_rows, key=str)

    if not match:
        return {
            "match": False,
            "reason": "查询结果数据不一致"
        }

    return {"match": True}
