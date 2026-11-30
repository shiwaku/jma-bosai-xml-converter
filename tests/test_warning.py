from pathlib import Path

import pandas as pd
import pytest

from jma_bosai_xml import tables, warning

FIXTURE = Path(__file__).parent / "fixtures" / "20261126110334_0_VPWW58_130000.xml"


def rows():
    return warning.parse(FIXTURE.read_bytes())


def test_head_is_copied():
    r = rows()[0]
    assert r.telegram_type == "気象警報・注意報（Ｒ０６）（暴風）"
    assert r.title == "東京都暴風（雪）警報・注意報"
    assert r.office == "気象庁"
    assert r.report_datetime.startswith("2026-11-26T20:03")


def test_all_levels_are_parsed():
    levels = {r.level for r in rows()}
    assert levels == {"prefecture", "primary", "city_group", "city"}


def test_city_codes_are_7_digits_and_cover_tokyo():
    city = [r for r in rows() if r.level == "city"]
    codes = {r.area_code for r in city}
    assert len(codes) == 62
    assert all(len(c) == 7 for c in codes)
    assert "1310100" in codes  # 千代田区


def test_area_without_warning_has_empty_kind_and_is_inactive():
    none = [r for r in rows() if r.status == "発表警報・注意報はなし"]
    assert none
    assert all(r.kind_name is None and not r.active for r in none)


def test_lifted_warning_is_inactive_and_keeps_name():
    lifted = [r for r in rows() if r.status == "解除"]
    assert lifted
    assert all(not r.active and r.kind_name for r in lifted)


def test_category_and_level_are_read_from_name():
    assert warning.category("レベル４大雨危険警報") == "危険警報"
    assert warning.category("大雨特別警報") == "特別警報"
    assert warning.category("レベル３大雨警報") == "警報"
    assert warning.category("雷注意報") == "注意報"
    assert warning.category(None) is None
    assert warning.warning_level("レベル４大雨危険警報") == 4
    assert warning.warning_level("レベル3大雨警報") == 3
    assert warning.warning_level("雷注意報") is None


def frame():
    return tables.warnings_frame(rows(), source=FIXTURE.name)


def test_frame_keeps_telegram_values():
    df = frame()
    assert len(df) == len(rows())
    assert (df.source == FIXTURE.name).all()
    # 値は電文のまま。足すのは読み取った列だけ
    assert list(df.kind_name.dropna()) == [r.kind_name for r in rows() if r.kind_name]
    assert {"category", "warning_level", "active"} <= set(df.columns)


def test_summary_has_one_row_per_area():
    s = tables.summarize_warnings(frame(), "city")
    assert len(s) == s.area_code.nunique() == 62
    none = s[s.n_kinds == 0]
    assert none.kinds.isna().all() and none.top_category.isna().all()


def test_summary_rejects_same_area_from_two_telegrams():
    df = frame()
    other = df.assign(source="other.xml")
    with pytest.raises(ValueError, match="複数の電文"):
        tables.summarize_warnings(pd.concat([df, other]), "city")
