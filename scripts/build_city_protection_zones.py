"""Write a presentation inventory of documented and unverified protection zones."""
import argparse
from pathlib import Path

import geopandas as gpd
from shapely.geometry import MultiLineString

from .plot_pokrova_boundaries import MSK60, read_boundaries

PUBLICATION_1542 = "https://publication.pravo.gov.ru/document/0001202411140023"
REGIMES_1542 = {
    "ЕОЗ-1": ("prohibited_except_regeneration", None, "2.1"),
    "ЕОЗ-2": ("prohibited_except_regeneration", None, "2.1"),
    "ЕЗРЗ-1": ("regulated", 8, "3.2"),
    "ЕЗРЗ-2": ("prohibited", None, "6.1"),
    "ЕЗРЗ-3": ("regulated", 11, "7.2"),
    "ЕЗРЗ-4": ("regulated", 14, "9.2"),
    "ЕЗРЗ-5": ("prohibited", None, "12.1"),
}
LEGACY_GROUPS = {**{i: "Омские казармы и соседние ОКН" for i in range(31, 40)},
                 **{i: "Церковь Жен Мироносиц и соседние ОКН" for i in range(135, 148)}}
LEGACY_GROUPS[37] = "Памятник «Ледовое побоище»"


def prepare_zones(gpkg, source):
    legacy = gpd.read_file(gpkg, layer="protection_zones_city").to_crs(4326)
    if legacy.empty or not legacy.geometry.is_valid.all():
        raise ValueError("Invalid or empty legacy zones")
    result = []
    for row in legacy.itertuples():
        fid = int(row.source_fid)
        result.append(dict(
            evidence="legacy_unverified", zone_kind="legacy", zone_code=None,
            zone_type=row.zone_type, source_fid=fid, act=None, act_url=None,
            subject=LEGACY_GROUPS.get(fid, "По сводному слою"),
            display="polygon", geometry=row.geometry,
            capital_construction="unknown", max_height_m=None, regime_clause=None,
        ))
    parsed = read_boundaries(source)
    for code, shape in parsed.items():
        if code == "TERR":
            continue
        special = code.startswith("EOZ")
        source_code = ("ЕОЗ-" if special else "ЕЗРЗ-") + code.split("-")[1]
        construction, max_height, clause = REGIMES_1542[source_code]
        valid = shape.is_valid
        if not valid:
            shape = MultiLineString([shape.exterior, *shape.interiors])
        projected = gpd.GeoSeries([shape], crs=MSK60).to_crs(4326).iloc[0]
        result.append(dict(
            evidence="act_table", zone_kind="special" if special else "regulation",
            zone_code=source_code, source_fid=None,
            zone_type=("Единая охранная зона" if special
                       else "Единая зона регулирования застройки и хозяйственной деятельности"),
            act="Приказ Минкультуры России 13.08.2024 № 1542", act_url=PUBLICATION_1542,
            subject="Покровский угол", capital_construction=construction,
            max_height_m=max_height, regime_clause=clause,
            display="polygon" if valid else "line_no_fill", geometry=projected,
        ))
    return gpd.GeoDataFrame(result, crs=4326)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gpkg", type=Path, default=Path("data/processed/heritage.gpkg"))
    parser.add_argument("--source", type=Path, default=Path("data/raw/pokrova_boundaries_msk60.csv"))
    parser.add_argument("--output", type=Path, default=Path("data/processed/city_protection_zones.geojson"))
    options = parser.parse_args()
    result = prepare_zones(options.gpkg, options.source)
    result.to_file(options.output, driver="GeoJSON", index=False, coordinate_precision=8)
    print(result.groupby(["evidence", "zone_kind", "display"]).size())


if __name__ == "__main__":
    main()
