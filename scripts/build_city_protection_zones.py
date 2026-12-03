"""Write a presentation inventory of documented and unverified protection zones."""
import argparse
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.geometry import MultiLineString, Polygon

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
    result.extend(additional_zones(source.with_name("city_protection_vertices_msk60.csv")))
    return gpd.GeoDataFrame(result, crs=4326)


SOURCES = {
    "1540": ("Приказ Минкультуры России 13.08.2024 № 1540",
             "https://bazanpa.ru/minkultury-rossii-prikaz-n1540-ot13082024-h6552568/",
             "Мирожский монастырь"),
    "1548": ("Приказ Минкультуры России 13.08.2024 № 1548",
             "https://bazanpa.ru/minkultury-rossii-prikaz-n1548-ot13082024-h6563186/",
             "Троицкий собор и Приказная палата"),
    "1541": ("Приказ Минкультуры России 13.08.2024 № 1541",
             "https://bazanpa.ru/minkultury-rossii-prikaz-n1541-ot13082024-h6549719/",
             "Церковь Косьмы и Дамиана с Примостья"),
    "92": ("Постановление Псковского областного Собрания депутатов 23.11.2016 № 92",
           None, "Дом жилой, Рижский проспект, 7"),
}

SUPPLEMENT_REGIMES = {
    "1540": {
        "ЗРЗ-1": ("prohibited", None, "2.1"),
        "ЗРЗ-2": ("prohibited", None, "4.1"),
        "ЗРЗ-3": ("regulated", 10, "5.1"),
        "ЗРЗ-4": ("regulated", 20, "7.1.1"),
        "ЗОЛ-1": ("prohibited", None, "10.1"),
        "ЗОЛ-2": ("prohibited", None, "12.1"),
    },
    "1541": {"ЗРЗ-1": ("prohibited", None, "2.1"), "ЗРЗ-2": ("regulated", 17, "3.2")},
    "1548": {
        "ЕЗРЗ-1": ("special_conditions", None, "1.15, 2.1"),
        "ЕЗРЗ-2": ("special_conditions", None, "3.1–3.3, 4"),
        "ЕЗРЗ-3": ("prohibited_except_regeneration", None, "6.1"),
        "ЕЗРЗ-4": ("regulated", 8, "7.2"),
        "ЕЗРЗ-5": ("regulated", 14, "9.2"),
        "ЕЗРЗ-6": ("regulated", 17, "11.2"),
        "ЕЗОПЛ": ("prohibited", None, "14.1"),
    },
}
# Section and point sequences in the text; e.g. parts 1/2 of the first
# lists of ESZRZ-1 holes belong to its first exterior, not to all of them.
HOLES = {
    ("1540","ЗРЗ-3","outer1"): ("inner1",),
    ("1541","ЗРЗ-1","outer"): ("inner",),
    ("1541","ЗРЗ-2","outer"): ("inner",),
    ("1548","ЕЗРЗ-1","outer1"): ("inner1","inner2"),
    ("1548","ЕЗРЗ-1","outer2"): ("inner3","inner4"),
    ("1548","ЕЗРЗ-1","outer3"): ("inner5",),
    ("1548","ЕЗРЗ-6","outer2"): ("inner1",),
}

def additional_zones(path):
    groups = pd.read_csv(path, dtype={"act": str})
    for (act, code), q in groups.groupby(["act", "zone_code"], sort=False):
        rings = {key:list(zip(v.y_east_m, v.x_north_m)) for key,v in q.groupby("ring")}
        for key, exterior in rings.items():
            if not key.startswith("outer"): # missing coordinate: no guessed closing edge
                continue
            holes = [rings[h] for h in HOLES.get((act,code,key), ())]
            assert all(r[0] == r[-1] for r in (exterior, *holes)), (act,code,key)
            shape = Polygon(exterior, holes)
            valid = shape.is_valid
            if not valid:
                shape = MultiLineString([shape.exterior, *shape.interiors])
            name, url, subject = SOURCES[act]
            construction, height, clause = SUPPLEMENT_REGIMES.get(act,{}).get(code,
                ("regulated",None,"Приложение 2"))
            landscape = code.startswith(("ЗОЛ","ЕЗОПЛ"))
            yield dict(
                evidence="act_table", zone_kind="landscape" if landscape else "regulation", zone_code=code,
                zone_type=("Зона охраняемого природного ландшафта" if landscape
                    else "Зона регулирования застройки и хозяйственной деятельности"),
                source_fid=None, act=name, act_url=url, subject=subject, part=key,
                display="polygon" if valid else "line_no_fill",
                geometry=gpd.GeoSeries([shape], crs=MSK60).to_crs(4326).iloc[0],
                capital_construction=construction, max_height_m=height, regime_clause=clause,
            )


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
