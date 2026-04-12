"""CSV 学生名单解析"""
import csv
import io
import re
from dataclasses import dataclass, field

SNO_PATTERN = re.compile(r"^\d{4,32}$")


@dataclass
class CsvRow:
    row_no: int
    sno: str
    sname: str


@dataclass
class CsvParseResult:
    total_rows: int
    valid: list[CsvRow] = field(default_factory=list)
    skipped: list[dict] = field(default_factory=list)


def parse_student_csv(raw: bytes) -> CsvParseResult:
    text: str | None = None
    for encoding in ("utf-8-sig", "utf-8", "gbk"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        return CsvParseResult(0, [], [{"row": 0, "sno": "", "reason": "编码无法识别"}])

    reader = csv.reader(io.StringIO(text))
    rows = list(reader)
    skipped: list[dict] = []
    valid: list[CsvRow] = []

    start_idx = 0
    if rows and len(rows[0]) >= 2 and not SNO_PATTERN.match((rows[0][0] or "").strip()):
        start_idx = 1

    for i, row in enumerate(rows[start_idx:], start=start_idx + 1):
        if len(row) < 2:
            skipped.append({"row": i, "sno": "", "reason": "列数不足"})
            continue
        sno = (row[0] or "").strip()
        sname = (row[1] or "").strip()
        if not sno or not sname:
            skipped.append({"row": i, "sno": sno, "reason": "学号或姓名为空"})
            continue
        if not SNO_PATTERN.match(sno):
            skipped.append({"row": i, "sno": sno, "reason": "学号格式无效"})
            continue
        valid.append(CsvRow(row_no=i, sno=sno, sname=sname))

    return CsvParseResult(total_rows=len(rows) - start_idx, valid=valid, skipped=skipped)
