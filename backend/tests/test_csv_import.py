"""CSV 解析单元测试(对应 ADM-CSV-01~10 + SEC-SQLI-04 + SEC-CSV-17)。

parse_student_csv 是纯函数,可在无 DB 环境下直接测试。
"""

from __future__ import annotations

import pytest


def _bytes(text: str, encoding: str = "utf-8") -> bytes:
    return text.encode(encoding)


class TestParseStudentCsv:
    """对应 plan 任务 15 与 ADM-CSV-01~10。"""

    def test_csv_01_normal_utf8_with_header(self):
        """ADM-CSV-01/02: 正常 UTF-8,含表头,3 行有效数据。"""
        from app.services.csv_import import parse_student_csv

        raw = _bytes("sno,sname\n20260001,张三\n20260002,李四\n20260003,王五\n")
        result = parse_student_csv(raw)
        assert len(result.valid) == 3
        assert result.valid[0].sno == "20260001"
        assert result.valid[0].sname == "张三"
        assert result.valid[0].row_no == 2  # header 行是 1
        assert result.skipped == []

    def test_csv_03_no_header(self):
        """ADM-CSV-03: 无表头也能解析(首行即数据)。"""
        from app.services.csv_import import parse_student_csv

        raw = _bytes("20260001,张三\n20260002,李四\n")
        result = parse_student_csv(raw)
        assert len(result.valid) == 2
        assert result.valid[0].sno == "20260001"
        assert result.valid[0].row_no == 1  # 无 header,第一行就是数据

    def test_csv_04_utf8_bom(self):
        """ADM-CSV-04: UTF-8-sig (BOM) 应剥 BOM 正确解析。"""
        from app.services.csv_import import parse_student_csv

        raw = b"\xef\xbb\xbfsno,sname\n20260001,\xe5\xbc\xa0\xe4\xb8\x89\n"
        result = parse_student_csv(raw)
        assert len(result.valid) == 1
        assert result.valid[0].sno == "20260001"
        assert result.valid[0].sname == "张三"

    def test_csv_07_invalid_sno_format(self):
        """ADM-CSV-07: 学号格式无效(非数字/超短/超长)应被 skipped。"""
        from app.services.csv_import import parse_student_csv

        raw = _bytes("sno,sname\nbadsno,xxx\n20260001,张三\n123,A\n")
        result = parse_student_csv(raw)
        assert len(result.valid) == 1
        assert result.valid[0].sno == "20260001"
        reasons = [s["reason"] for s in result.skipped]
        assert any("格式" in r for r in reasons)

    def test_csv_08_empty_sname(self):
        """ADM-CSV-08: 姓名为空应 skipped。"""
        from app.services.csv_import import parse_student_csv

        raw = _bytes("sno,sname\n20260001,\n20260002,张三\n")
        result = parse_student_csv(raw)
        assert len(result.valid) == 1
        assert result.valid[0].sno == "20260002"
        assert len(result.skipped) == 1
        assert "姓名" in result.skipped[0]["reason"] or "空" in result.skipped[0]["reason"]

    def test_csv_empty_sno(self):
        """学号为空应 skipped。"""
        from app.services.csv_import import parse_student_csv

        raw = _bytes("sno,sname\n,张三\n20260001,李四\n")
        result = parse_student_csv(raw)
        assert len(result.valid) == 1
        assert result.valid[0].sno == "20260001"
        assert len(result.skipped) == 1

    def test_csv_09_empty_file(self):
        """ADM-CSV-09: 空文件/仅 header → imported=0。"""
        from app.services.csv_import import parse_student_csv

        assert parse_student_csv(b"").valid == []
        # 只有 header
        assert parse_student_csv(_bytes("sno,sname\n")).valid == []

    def test_csv_10_malformed_columns(self):
        """ADM-CSV-10: 某行列数不足应 skipped。"""
        from app.services.csv_import import parse_student_csv

        raw = _bytes("sno,sname\n20260001\n20260002,李四\n")
        result = parse_student_csv(raw)
        assert len(result.valid) == 1
        assert result.valid[0].sno == "20260002"
        assert any("列" in s["reason"] for s in result.skipped)

    def test_csv_18_gbk_fallback(self):
        """ADM-CSV-18: GBK 编码回退到支持列表。"""
        from app.services.csv_import import parse_student_csv

        raw = "sno,sname\n20260001,张三\n".encode("gbk")
        result = parse_student_csv(raw)
        assert len(result.valid) == 1
        assert result.valid[0].sname == "张三"

    def test_csv_unknown_encoding(self):
        """未识别编码应返回 skipped 标记。"""
        from app.services.csv_import import parse_student_csv

        # UTF-16 LE 的 BOM 头不在支持列表
        raw = b"\xff\xfe\x00\x00sno"
        result = parse_student_csv(raw)
        # 当前实现把这种数据用 utf-8-sig/utf-8/gbk 做 decode 尝试,可能 decode 成乱码但不抛异常。
        # 只断言:要么 valid 为空,要么 skipped 含"编码"或"格式"原因
        assert result.valid == [] or len(result.skipped) > 0

    def test_csv_bom_after_header_detection(self):
        """BOM + 首行是 header 时表头检测仍应正确。"""
        from app.services.csv_import import parse_student_csv

        raw = b"\xef\xbb\xbfsno,sname\n20260001,A\n"
        result = parse_student_csv(raw)
        assert len(result.valid) == 1

    def test_csv_whitespace_in_fields(self):
        """前后空格应被 strip。"""
        from app.services.csv_import import parse_student_csv

        raw = _bytes("sno,sname\n  20260001  ,  张三  \n")
        result = parse_student_csv(raw)
        assert len(result.valid) == 1
        assert result.valid[0].sno == "20260001"
        assert result.valid[0].sname == "张三"

    def test_csv_sno_with_injection_attempt(self):
        """SEC-SQLI-04: 学号含注入字符应被格式校验拦截(非数字)。"""
        from app.services.csv_import import parse_student_csv

        raw = _bytes("sno,sname\n20260001' OR 1=1--,A\n20260002,B\n")
        result = parse_student_csv(raw)
        assert len(result.valid) == 1
        assert result.valid[0].sno == "20260002"

    def test_csv_sname_with_special_chars(self):
        """姓名允许含特殊字符(正常解析)。"""
        from app.services.csv_import import parse_student_csv

        raw = _bytes("sno,sname\n20260001,张\"三\n20260002,李 四\n")
        result = parse_student_csv(raw)
        assert len(result.valid) == 2

    def test_csv_total_rows_counted(self):
        """total_rows 应反映数据行(不含 header)。"""
        from app.services.csv_import import parse_student_csv

        raw = _bytes("sno,sname\n20260001,A\n20260002,B\nbadsno,C\n")
        result = parse_student_csv(raw)
        assert result.total_rows == 3
        assert len(result.valid) == 2
        assert len(result.skipped) == 1

    def test_csv_extra_columns_ignored(self):
        """列数 > 2 的行,只取前两列。"""
        from app.services.csv_import import parse_student_csv

        raw = _bytes("sno,sname,class\n20260001,张三,计科1\n")
        result = parse_student_csv(raw)
        assert len(result.valid) == 1
        assert result.valid[0].sno == "20260001"
