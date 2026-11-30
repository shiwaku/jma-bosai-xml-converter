"""電文を pandas の表にする。"""

from __future__ import annotations

from dataclasses import fields

import pandas as pd

from jma_bosai_xml import warning
from jma_bosai_xml.warning import WarningRow, to_records


def warnings_frame(rows: list[WarningRow], source: str) -> pd.DataFrame:
    """区域 × 警報の種類 の表にする。

    電文の値はそのまま残し、名前から読み取った区分（category・warning_level）を列として足す。
    source には電文の URL（なければファイル名）を入れる。
    """
    columns = [f.name for f in fields(WarningRow)] + ["active", "category", "warning_level"]
    df = pd.DataFrame(to_records(rows), columns=columns)
    df["warning_level"] = df.warning_level.astype("Int8")
    df["source"] = source
    return df


def summarize_warnings(df: pd.DataFrame, level: str) -> pd.DataFrame:
    """1つの階層について、区域ごとに1行へまとめる（発表中のものだけを数える）。

    同じ区域が複数の電文に出ると、どれが新しいかを決められないのでエラーにする。
    複数の電文を合わせた全国の状態づくりはまだ作っていない。
    """
    sub = df[df.level == level]
    dup = sub.groupby("area_code").source.nunique()
    if (dup > 1).any():
        raise ValueError(
            f"{(dup > 1).sum()} 区域が複数の電文に出ている。区域ごとのまとめは1通ずつ行う"
        )
    areas = sub.drop_duplicates("area_code")[
        ["area_code", "area_name", "report_datetime", "office", "source"]
    ]
    active = sub[sub.active]
    agg = (
        active.sort_values("warning_level", ascending=False, na_position="last")
        .groupby("area_code")
        .agg(
            kinds=("kind_name", "、".join),
            kind_codes=("kind_code", lambda s: ",".join(s.dropna())),
            n_kinds=("kind_name", "size"),
            max_level=("warning_level", "max"),
            top_category=(
                "category",
                lambda s: min(s.dropna(), key=warning.CATEGORY_ORDER.index, default=None),
            ),
        )
        .reset_index()
    )
    out = areas.merge(agg, on="area_code", how="left")
    out["n_kinds"] = out.n_kinds.fillna(0).astype(int)
    out["max_level"] = out.max_level.astype("Int8")
    return out
