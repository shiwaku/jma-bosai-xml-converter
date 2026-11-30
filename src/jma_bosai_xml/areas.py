"""気象庁「予報区等GISデータ」（Shapefile の zip）を読む。

- 座標系は JGD2011 の緯度経度（配布ページに記載。.prj は付いていない）→ EPSG:6668 として扱う
- 属性は UTF-8（指定しないと文字化けする）
- コードの列名がデータによって違う（市町村等は regioncode、ほかは code）。
  元の列は残したまま、結合用に area_code 列を足す
"""

from __future__ import annotations

import zipfile
from pathlib import Path

import geopandas as gpd

JGD2011 = "EPSG:6668"
CODE_COLUMNS = ("regioncode", "code")


def load_zip(zip_path: Path) -> gpd.GeoDataFrame:
    shps = [n for n in zipfile.ZipFile(zip_path).namelist() if n.endswith(".shp")]
    if len(shps) != 1:
        raise ValueError(f"{zip_path.name}: .shp が1つではない（{len(shps)}）")
    gdf = gpd.read_file(f"zip://{zip_path}!{shps[0]}", encoding="utf-8").set_crs(JGD2011)
    code_col = next((c for c in CODE_COLUMNS if c in gdf.columns), None)
    if code_col is None:
        raise ValueError(f"{zip_path.name}: コードの列（{', '.join(CODE_COLUMNS)}）がない")
    # コードのない区域がある（北方領土、境界未定の埋立地、離島など）。警報の発表区域ではない
    gdf.insert(0, "area_code", gdf[code_col])
    return gdf
