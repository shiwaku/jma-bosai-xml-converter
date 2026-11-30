"""出力ファイルの書き出し。どの出力にも出典（気象庁）をメタデータとして付ける。"""

from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from geopandas.io.arrow import _geopandas_to_arrow

# Parquet のファイルメタデータに入れるキー。値は JSON
META_KEY = b"jma_bosai_xml"

ATTRIBUTION = "気象庁"
SOURCES = {
    "telegram": "気象庁防災情報XML (https://xml.kishou.go.jp/)",
    "areas": "気象庁 予報区等GISデータ (https://www.data.jma.go.jp/developer/gis.html)",
}


def _metadata(sources: list[str], extra: dict | None) -> bytes:
    meta = {
        "attribution": ATTRIBUTION,
        "sources": [SOURCES[s] for s in sources],
        "note": "形式だけを変換し、電文・GISデータの値は変えていない",
        **(extra or {}),
    }
    return json.dumps(meta, ensure_ascii=False).encode()


def _write(table: pa.Table, path: Path, sources: list[str], extra: dict | None) -> None:
    meta = dict(table.schema.metadata or {})
    meta[META_KEY] = _metadata(sources, extra)
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table.replace_schema_metadata(meta), path, compression="zstd")


def write_table(
    df: pd.DataFrame, path: Path, sources: list[str], extra: dict | None = None
) -> None:
    """属性だけの表を Parquet に書く。"""
    _write(pa.Table.from_pandas(df, preserve_index=False), path, sources, extra)


def write_geo(
    gdf: gpd.GeoDataFrame, path: Path, sources: list[str], extra: dict | None = None
) -> None:
    """GeoParquet に書く（geopandas の geo メタデータに、出典のメタデータを足す）。"""
    table = _geopandas_to_arrow(gdf, index=False, geometry_encoding="WKB", write_covering_bbox=True)
    _write(table, path, sources, extra)


def read_metadata(path: Path) -> dict:
    meta = pq.read_schema(path).metadata or {}
    return json.loads(meta[META_KEY]) if META_KEY in meta else {}
