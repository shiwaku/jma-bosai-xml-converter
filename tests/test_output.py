import geopandas as gpd
import pandas as pd
from shapely.geometry import Point

from jma_bosai_xml import cli, output

from .test_warning import FIXTURE


def test_geo_output_keeps_geo_metadata_and_attribution(tmp_path):
    gdf = gpd.GeoDataFrame({"area_code": ["1310100"]}, geometry=[Point(139.75, 35.69)], crs=6668)
    path = tmp_path / "a.parquet"
    output.write_geo(gdf, path, ["areas"], {"areas_file": "x.zip"})
    back = gpd.read_parquet(path)
    assert back.crs.to_epsg() == 6668
    meta = output.read_metadata(path)
    assert meta["attribution"] == "気象庁"
    assert meta["areas_file"] == "x.zip"


def test_cli_warnings_writes_table_with_attribution(tmp_path):
    path = tmp_path / "w.parquet"
    cli.main(["warnings", str(FIXTURE), "-o", str(path)])
    df = pd.read_parquet(path)
    assert len(df) > 0 and (df.source == FIXTURE.name).all()
    meta = output.read_metadata(path)
    assert meta["attribution"] == "気象庁"
    assert meta["telegrams"] == [FIXTURE.name]
