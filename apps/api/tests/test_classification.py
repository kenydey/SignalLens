"""分类字典种子导入与层级展开测试。"""
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from signallens.classification import expand_include_descendants, seed_industry_codes
from signallens.db import Base
from signallens.models import IndustryCode, IndustryCodeMapping


def make_session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def test_seed_is_idempotent():
    session = make_session()
    first = seed_industry_codes(session)
    second = seed_industry_codes(session)
    count = len(session.scalars(select(IndustryCode)).all())
    mapping_count = len(session.scalars(select(IndustryCodeMapping)).all())
    assert first["industry_codes"] > 0
    assert second["industry_codes"] == 0
    assert second["mappings"] == 0
    assert count == first["industry_codes"]
    assert mapping_count == first["mappings"]


def test_section_counts_and_versions():
    session = make_session()
    seed_industry_codes(session)
    base = session.scalars(
        select(IndustryCode).where(
            IndustryCode.scheme == "GBT_4754_2017",
            IndustryCode.version == "GBT_4754_2017",
        )
    ).all()
    xg1 = session.scalars(
        select(IndustryCode).where(
            IndustryCode.scheme == "GBT_4754_2017_XG1",
            IndustryCode.version == "GBT_4754_2017_XG1",
        )
    ).all()
    isic = session.scalars(
        select(IndustryCode).where(
            IndustryCode.scheme == "ISIC_REV5",
            IndustryCode.version == "ISIC_REV5",
        )
    ).all()
    assert len(base) == 1971  # 全量：20 门类 + 97 大类 + 473 中类 + 1381 小类
    assert len(isic) == 830  # 全量：22 section + 87 division + 258 group + 463 class
    assert len(xg1) == 31  # 种子：20 门类 + 6 大类 + 5 中类
    assert all(row.retrieved_at is not None and row.source_url for row in xg1)


def test_include_descendants_respects_version():
    session = make_session()
    seed_industry_codes(session)
    known, unknown = expand_include_descendants(session, "GBT_4754_2017_XG1", "GBT_4754_2017_XG1", {"C"})
    assert unknown == set()
    assert {"C", "34", "35", "36", "38", "39", "40", "342", "343", "344", "345", "348"} <= known
    assert "3421" not in known  # XG1 种子不含 4 级
    base_known, _ = expand_include_descendants(session, "GBT_4754_2017", "GBT_4754_2017", {"C"})
    assert {"C", "34", "342", "3421"} <= base_known  # 全量版含四级后代


def test_unknown_code_not_passed():
    session = make_session()
    seed_industry_codes(session)
    known, unknown = expand_include_descendants(
        session, "GBT_4754_2017_XG1", "GBT_4754_2017_XG1", {"C", "ZZ"}
    )
    assert "ZZ" in unknown
    assert "ZZ" not in known


def test_crosswalk_section_mapping():
    session = make_session()
    seed_industry_codes(session)
    row = session.scalar(
        select(IndustryCodeMapping).where(
            IndustryCodeMapping.from_scheme == "GBT_4754_2017_XG1",
            IndustryCodeMapping.from_code == "C",
            IndustryCodeMapping.to_scheme == "ISIC_REV5",
            IndustryCodeMapping.to_code == "C",
        )
    )
    assert row is not None
    assert row.is_partial is False
