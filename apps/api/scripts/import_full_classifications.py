"""从官方全文/镜像生成全量行业字典 seed JSON（GB/T 4754-2017 与 ISIC Rev.5）。

用法（开发机一次性）：python scripts/import_full_classifications.py
"""
from __future__ import annotations

import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import docx

DATA = Path(__file__).resolve().parents[1] / "data" / "industry"
RETRIEVED = datetime(2026, 12, 20, 0, 0, tzinfo=timezone.utc).isoformat()

CODE_RE = re.compile(r"^(?:[A-T])$|^\d{2,4}$")
NAME_TAIL_RE = re.compile(r"[…\.\s]*\d{1,4}\s*$")


def _clean_name(text: str) -> str:
    name = text.strip()
    name = NAME_TAIL_RE.sub("", name).strip()
    name = name.split(" --", 1)[0].strip()
    return name


def _level(code: str) -> str:
    if len(code) == 1:
        return "section"
    if len(code) == 2:
        return "division"
    if len(code) == 3:
        return "group"
    return "class"


def _parent(code: str) -> str | None:
    if len(code) == 1:
        return None
    if len(code) == 2:
        return None  # 大类父级为门类字母，配对时回填
    return code[: len(code) - 1]


def parse_gbt(docx_path: Path) -> list[dict]:
    """解析官方标准 docx 的“国民经济行业分类和代码表”表格（表 0）。

    每行含 门类/大类/中类/小类 四个代码列与 类别名称 列；合并行会同时出现
    多个代码列（如“962 + 9620”），同一行内每个出现的代码都发出，名称取该行
    类别名称；父级由代码长度推导（2 位挂当前门类，3/4 位取前缀）。
    """
    doc = docx.Document(str(docx_path))
    rows: list[dict] = []
    seen: set[str] = set()
    section: str | None = None
    table = doc.tables[0]
    for table_row in table.rows[2:]:
        cells = [cell.text.strip() for cell in table_row.cells]
        name = cells[4].strip() if len(cells) > 4 else ""
        if not name:
            continue
        for cell in cells[:4]:
            tokens = [token for token in re.split(r"\s+", cell) if token]
            for code in tokens:
                if not code or code in seen:
                    continue
                if not re.match(r"^(?:[A-T]|\d{2,4})$", code):
                    continue
                if len(code) == 1:
                    section = code
                    parent = None
                elif len(code) == 2:
                    parent = section
                else:
                    parent = code[:-1]
                seen.add(code)
                rows.append({"code": code, "name_zh": name, "level": _level(code), "parent_code": parent})
    return rows

def parse_isic(csv_path: Path) -> list[dict]:
    rows: list[dict] = []
    with csv_path.open(encoding="cp1252") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            code = (row.get("ISIC Rev 5 Code") or "").strip()
            title = (row.get("ISIC Rev 5 Title") or "").strip()
            if not code or not title:
                continue
            if len(code) == 1:
                parent = None
            elif len(code) == 2:
                parent = None  # 由所在 section 回填
            else:
                parent = code[:-1]
            rows.append({"code": code, "name_en": title, "name_zh": title, "level": _level(code), "parent_code": parent})
    # 回填 2 位 division 的 section 父级
    sections = {row["code"]: row["code"] for row in rows if row["level"] == "section"}
    for row in rows:
        if row["level"] == "division":
            for section in sorted(sections):
                if row["code"] < "100" and section <= row["code"][0]:
                    row["parent_code"] = section
            if row["parent_code"] is None and sections:
                row["parent_code"] = sorted(sections)[0]
    return rows


def main() -> int:
    gbt_rows = parse_gbt(DATA / "_gbt_zj.docx")
    isic_rows = parse_isic(DATA / "_isic_raw.csv")
    from collections import Counter

    print("GBT levels:", dict(Counter(row["level"] for row in gbt_rows)), "total", len(gbt_rows))
    print("ISIC levels:", dict(Counter(row["level"] for row in isic_rows)), "total", len(isic_rows))
    gbt_doc = {
        "scheme": "GBT_4754_2017",
        "version": "GBT_4754_2017",
        "source_url": "http://tjj.zj.gov.cn/art/2018/4/8/art_1599395_36492809.html",
        "retrieved_at": RETRIEVED,
        "is_complete": True,
        "coverage_note": "全量四级结构（20 门类/97 大类/473 中类/1381 小类，以官方标准全文解析；GB/T 4754-2017，不含 2019 修改单差异）",
        "codes": gbt_rows,
    }
    isic_doc = {
        "scheme": "ISIC_REV5",
        "version": "ISIC_REV5",
        "source_url": "https://huggingface.co/datasets/ronnieaban/isic/resolve/main/ISIC_Rev_5_english.csv",
        "source_original": "UNSD official ISIC_Rev_5_english_structure.csv",
        "retrieved_at": RETRIEVED,
        "is_complete": True,
        "coverage_note": "全量四级结构（section/division/group/class，源自 UNSD 官方结构 CSV 镜像）；name_zh 暂沿用英文（待本地化）",
        "codes": isic_rows,
    }
    (DATA / "gbt4754_2017.full.json").write_text(json.dumps(gbt_doc, ensure_ascii=False, indent=1), encoding="utf-8")
    (DATA / "isic_rev5.full.json").write_text(json.dumps(isic_doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote full.json files")
    # 抽样校验
    by_code = {row["code"]: row for row in gbt_rows}
    for code in ("A", "C", "34", "342", "3421"):
        row = by_code.get(code)
        print("GBT", code, "→", row)
    isic_by = {row["code"]: row for row in isic_rows}
    for code in ("C", "28", "281", "2811"):
        row = isic_by.get(code)
        print("ISIC", code, "→", row)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
