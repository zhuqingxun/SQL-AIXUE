"""用户预聚合统计更新"""


async def finalize_session_stats(conn, user_id: int, correct_count: int, total: int) -> None:
    """会话 finalize 时更新用户预聚合字段"""
    async with conn.cursor() as cur:
        await cur.execute(
            "UPDATE users SET "
            "session_count=session_count+1, "
            "total_questions=total_questions+%s, "
            "correct_count=correct_count+%s, "
            "last_active_at=UTC_TIMESTAMP() "
            "WHERE id=%s",
            (total, correct_count, user_id),
        )
