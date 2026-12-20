"""版本化行业分类字典的种子导入与层级展开。"""
import json
import sys
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from signallens.models import IndustryCode, IndustryCodeMapping

SEED_DIR = (
    Path(sys._MEIPASS) / "industry"
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parents[2] / "data" / "industry"
)


def _load(name: str) -> dict:
    path = SEED_DIR / name
    return json.loads(path.read_text(encoding="utf-8"))


def _parse_retrieved_at(value: str) -> datetime:
    return datetime.fromisoformat(value)


def seed_industry_codes(session: Session) -> dict[str, int]:
    """幂等导入字典种子/全量文件与 crosswalk；返回各表新增/现有计数。"""
    imported = 0
    mappings_imported = 0
    for filename in (
        "gbt4754_2017.seed.json",
        "gbt4754_2017_xg1.seed.json",
        "isic_rev5.seed.json",
        "gbt4754_2017.full.json",
        "isic_rev5.full.json",
    ):
        doc = _load(filename)
        retrieved_at = _parse_retrieved_at(doc["retrieved_at"])
        for row in doc["codes"]:
            existing = session.scalar(
                select(IndustryCode).where(
                    IndustryCode.scheme == doc["scheme"],
                    IndustryCode.version == doc["version"],
                    IndustryCode.code == row["code"],
                )
            )
            if existing is not None:
                continue
            session.add(
                IndustryCode(
                    scheme=doc["scheme"],
                    version=doc["version"],
                    code=row["code"],
                    level=row["level"],
                    parent_code=row.get("parent_code"),
                    name_zh=row["name_zh"],
                    name_en=row.get("name_en", ""),
                    source_url=doc["source_url"],
                    retrieved_at=retrieved_at,
                    is_complete=bool(doc.get("is_complete", False)),
                    coverage_note=doc.get("coverage_note", ""),
                )
            )
            imported += 1
        session.flush()
    crosswalk = _load("crosswalk.seed.json")
    for row in crosswalk["mappings"]:
        key = (row["from_scheme"], row["from_code"], row["to_scheme"], row["to_code"])
        existing = session.scalar(
            select(IndustryCodeMapping).where(
                IndustryCodeMapping.from_scheme == key[0],
                IndustryCodeMapping.from_code == key[1],
                IndustryCodeMapping.to_scheme == key[2],
                IndustryCodeMapping.to_code == key[3],
            )
        )
        if existing is not None:
            continue
        session.add(
            IndustryCodeMapping(
                from_scheme=key[0],
                from_code=key[1],
                to_scheme=key[2],
                to_code=key[3],
                is_partial=row["is_partial"],
                note=row["note"],
                source_url=crosswalk["source_url"],
            )
        )
        mappings_imported += 1
    session.commit()
    return {"industry_codes": imported, "mappings": mappings_imported}


def expand_include_descendants(
    session: Session, scheme: str, version: str, codes: set[str]
) -> tuple[set[str], set[str]]:
    """按 parent_code 展开后代；返回 (known_codes, unknown_codes)。"""
    all_rows = session.scalars(
        select(IndustryCode).where(
            IndustryCode.scheme == scheme, IndustryCode.version == version
        )
    ).all()
    by_code = {row.code: row for row in all_rows}
    children: dict[str, list[str]] = {}
    for row in all_rows:
        if row.parent_code:
            children.setdefault(row.parent_code, []).append(row.code)

    known: set[str] = set()
    unknown: set[str] = set()
    for code in codes:
        if code not in by_code:
            unknown.add(code)
            continue
        stack = [code]
        while stack:
            current = stack.pop()
            known.add(current)
            stack.extend(children.get(current, []))
    return known, unknown
