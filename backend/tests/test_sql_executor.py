"""SQL 执行器测试：安全沙箱、结果集对比。"""

import pytest

from app.services.sql_executor import validate_sql, compare_results


class TestSQLSafetyCheck:
    """SQL 安全检查测试（对应测试规格 SEC-01 ~ SEC-20）。"""

    # --- 允许的语句 ---

    def test_sec01_normal_select(self):
        """SEC-01: 正常 SELECT 语句应通过。"""
        ok, _ = validate_sql("SELECT * FROM student")
        assert ok is True

    def test_sec02_lowercase_select(self):
        """SEC-02: 小写 select 应通过。"""
        ok, _ = validate_sql("select sname from student where sage > 20")
        assert ok is True

    def test_sec03_select_with_whitespace(self):
        """SEC-03: 前后空格应通过。"""
        ok, _ = validate_sql("  SELECT * FROM student  ")
        assert ok is True

    # --- 拦截的语句 ---

    def test_sec04_drop_table(self):
        """SEC-04: DROP TABLE 应拦截。"""
        ok, _ = validate_sql("DROP TABLE student")
        assert ok is False

    def test_sec05_delete_from(self):
        """SEC-05: DELETE FROM 应拦截。"""
        ok, _ = validate_sql("DELETE FROM student")
        assert ok is False

    def test_sec06_insert_into(self):
        """SEC-06: INSERT INTO 应拦截。"""
        ok, _ = validate_sql("INSERT INTO student VALUES('x','y','z',1,'d')")
        assert ok is False

    def test_sec07_update_set(self):
        """SEC-07: UPDATE SET 应拦截。"""
        ok, _ = validate_sql("UPDATE student SET sname='test'")
        assert ok is False

    def test_sec08_alter_table(self):
        """SEC-08: ALTER TABLE 应拦截。"""
        ok, _ = validate_sql("ALTER TABLE student ADD col INT")
        assert ok is False

    def test_sec09_create_table(self):
        """SEC-09: CREATE TABLE 应拦截。"""
        ok, _ = validate_sql("CREATE TABLE test(id INT)")
        assert ok is False

    def test_sec10_truncate_table(self):
        """SEC-10: TRUNCATE TABLE 应拦截。"""
        ok, _ = validate_sql("TRUNCATE TABLE student")
        assert ok is False

    def test_sec11_mixed_case_drop(self):
        """SEC-11: 大小写混合的 DROP 应拦截。"""
        ok, _ = validate_sql("DrOp TaBlE student")
        assert ok is False

    def test_sec12_multi_statement_with_drop(self):
        """SEC-12: 多语句含 DROP 应拦截。"""
        ok, _ = validate_sql("SELECT 1; DROP TABLE student")
        assert ok is False

    def test_sec13_multi_statement_with_delete(self):
        """SEC-13: 多语句含 DELETE 应拦截。"""
        ok, _ = validate_sql("SELECT * FROM student; DELETE FROM student")
        assert ok is False

    def test_sec15_empty_string(self):
        """SEC-15: 空字符串应拦截。"""
        ok, _ = validate_sql("")
        assert ok is False

    def test_sec16_whitespace_only(self):
        """SEC-16: 纯空格/换行应拦截。"""
        ok, _ = validate_sql("   \n\t  ")
        assert ok is False

    def test_sec17_show_tables(self):
        """SEC-17: SHOW TABLES 应拦截（非 SELECT）。"""
        ok, _ = validate_sql("SHOW TABLES")
        assert ok is False

    def test_sec18_describe(self):
        """SEC-18: DESCRIBE 应拦截（非 SELECT）。"""
        ok, _ = validate_sql("DESCRIBE student")
        assert ok is False

    def test_sec19_set_variable(self):
        """SEC-19: SET 变量应拦截。"""
        ok, _ = validate_sql("SET @a = 1; SELECT @a")
        assert ok is False

    def test_sec20_select_into_outfile(self):
        """SEC-20: SELECT INTO OUTFILE 应拦截。"""
        ok, _ = validate_sql("SELECT * INTO OUTFILE '/tmp/test' FROM student")
        assert ok is False

    def test_error_message_on_reject(self):
        """拒绝时返回非空错误消息。"""
        ok, msg = validate_sql("DROP TABLE student")
        assert ok is False
        assert len(msg) > 0


class TestResultSetComparison:
    """结果集对比测试（对应测试规格 CMP-01 ~ CMP-12）。"""

    @staticmethod
    def _make_result(columns: list[str], rows: list[list]) -> dict:
        return {"columns": columns, "rows": rows}

    def test_cmp01_exact_match(self):
        """CMP-01: 完全匹配应判定正确。"""
        r = self._make_result(["a", "b"], [[1, "x"], [2, "y"]])
        assert compare_results(r, r, order_matters=False)["match"] is True

    def test_cmp02_different_order_unordered(self):
        """CMP-02: 行顺序不同（无序）应判定正确。"""
        s = self._make_result(["a", "b"], [[2, "y"], [1, "x"]])
        e = self._make_result(["a", "b"], [[1, "x"], [2, "y"]])
        assert compare_results(s, e, order_matters=False)["match"] is True

    def test_cmp03_different_order_ordered(self):
        """CMP-03: 行顺序不同（有序）应判定错误。"""
        s = self._make_result(["a", "b"], [[2, "y"], [1, "x"]])
        e = self._make_result(["a", "b"], [[1, "x"], [2, "y"]])
        assert compare_results(s, e, order_matters=True)["match"] is False

    def test_cmp04_extra_rows(self):
        """CMP-04: 学生多出行应判定错误。"""
        s = self._make_result(["a"], [[1], [2], [3]])
        e = self._make_result(["a"], [[1], [2]])
        assert compare_results(s, e, order_matters=False)["match"] is False

    def test_cmp05_missing_rows(self):
        """CMP-05: 学生缺少行应判定错误。"""
        s = self._make_result(["a"], [[1]])
        e = self._make_result(["a"], [[1], [2]])
        assert compare_results(s, e, order_matters=False)["match"] is False

    def test_cmp06_wrong_value(self):
        """CMP-06: 值不匹配应判定错误。"""
        s = self._make_result(["a", "b"], [[1, "x"], [2, "y"]])
        e = self._make_result(["a", "b"], [[1, "a"], [2, "y"]])
        assert compare_results(s, e, order_matters=False)["match"] is False

    def test_cmp07_both_empty(self):
        """CMP-07: 两者均为空应判定正确。"""
        r = self._make_result(["a"], [])
        assert compare_results(r, r, order_matters=False)["match"] is True

    def test_cmp08_student_empty_expected_not(self):
        """CMP-08: 学生空 vs 标准非空应判定错误。"""
        s = self._make_result(["a"], [])
        e = self._make_result(["a"], [[1]])
        assert compare_results(s, e, order_matters=False)["match"] is False

    def test_cmp09_column_count_mismatch(self):
        """CMP-09: 列数不匹配应判定错误。"""
        s = self._make_result(["a"], [[1]])
        e = self._make_result(["a", "b"], [[1, "x"]])
        assert compare_results(s, e, order_matters=False)["match"] is False

    def test_cmp11_null_values(self):
        """CMP-11: NULL 值匹配应判定正确。"""
        r = self._make_result(["a", "b"], [[1, None]])
        assert compare_results(r, r, order_matters=False)["match"] is True

    def test_cmp12_duplicate_rows(self):
        """CMP-12: 重复行与非重复行应判定错误。"""
        s = self._make_result(["a"], [[1], [1]])
        e = self._make_result(["a"], [[1]])
        assert compare_results(s, e, order_matters=False)["match"] is False

    def test_comparison_returns_reason_on_mismatch(self):
        """不匹配时返回 reason 字段。"""
        s = self._make_result(["a"], [[1]])
        e = self._make_result(["a", "b"], [[1, "x"]])
        result = compare_results(s, e, order_matters=False)
        assert result["match"] is False
        assert "reason" in result
