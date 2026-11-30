"""コマンドライン。

    jma-bosai-xml areas    <GISのzip> -o areas_city.parquet
    jma-bosai-xml warnings <電文XML>... -o warnings.parquet
    jma-bosai-xml warnings-map <電文XML> --areas areas_city.parquet --level city -o map.parquet

警報の表（warnings）と区域の形（areas）は分けて持ち、使う側で area_code で結合する。
warnings-map は、1通の電文を1つの階層について区域ごとに1行へまとめ、形に付けたもの。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd

from jma_bosai_xml import areas, output, tables, warning


def _log(msg: str) -> None:
    print(msg, file=sys.stderr)


def cmd_areas(args: argparse.Namespace) -> None:
    gdf = areas.load_zip(args.zip)
    output.write_geo(gdf, args.output, ["areas"], {"areas_file": args.zip.name})
    _log(f"{args.output}: {len(gdf)} 区域（コードなし {gdf.area_code.isna().sum()}）")


def _read_warnings(paths: list[Path]) -> pd.DataFrame:
    frames = []
    for p in paths:
        df = tables.warnings_frame(warning.parse(p.read_bytes()), source=p.name)
        _log(f"{p.name}: {df.telegram_type.iat[0]} / {df.report_datetime.iat[0]} / {len(df)} 行")
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def cmd_warnings(args: argparse.Namespace) -> None:
    df = _read_warnings(args.xml)
    output.write_table(df, args.output, ["telegram"], {"telegrams": [p.name for p in args.xml]})
    _log(f"{args.output}: {len(df)} 行")


def cmd_warnings_map(args: argparse.Namespace) -> None:
    df = _read_warnings([args.xml])
    summary = tables.summarize_warnings(df, args.level)
    if summary.empty:
        raise SystemExit(f"電文に階層 {args.level} の区域がない")
    shapes = gpd.read_parquet(args.areas)

    # 結合できないコードを両方向から出す（GIS の版が電文と合っていないと出る）
    tel, gis = set(summary.area_code), set(shapes.area_code.dropna())
    for label, codes in (
        ("電文にあってGISにない", tel - gis),
        ("GISにあって電文にない", gis - tel),
    ):
        _log(f"{label}: {len(codes)}")
        for c in sorted(codes)[:20]:
            _log(f"    {c}")

    gdf = shapes.merge(summary, on="area_code", how="inner", suffixes=("", "_telegram"))
    meta = output.read_metadata(args.areas)
    output.write_geo(
        gdf,
        args.output,
        ["telegram", "areas"],
        {"telegrams": [args.xml.name], "areas_file": meta.get("areas_file"), "level": args.level},
    )
    counts = gdf.top_category.value_counts(dropna=False).to_dict()
    _log(f"{args.output}: {len(gdf)} 区域 {counts}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="jma-bosai-xml", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(required=True)

    p = sub.add_parser("areas", help="予報区等GISデータの zip を GeoParquet にする")
    p.add_argument("zip", type=Path)
    p.add_argument("-o", "--output", type=Path, required=True)
    p.set_defaults(func=cmd_areas)

    p = sub.add_parser("warnings", help="警報・注意報の電文を、区域 × 警報の種類 の表にする")
    p.add_argument("xml", type=Path, nargs="+")
    p.add_argument("-o", "--output", type=Path, required=True)
    p.set_defaults(func=cmd_warnings)

    p = sub.add_parser("warnings-map", help="1通の電文を区域ごとにまとめ、区域の形に付ける")
    p.add_argument("xml", type=Path)
    p.add_argument("--areas", type=Path, required=True, help="areas で作った GeoParquet")
    p.add_argument("--level", choices=sorted(set(warning.LEVELS.values())), default="city")
    p.add_argument("-o", "--output", type=Path, required=True)
    p.set_defaults(func=cmd_warnings_map)

    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
