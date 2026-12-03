"""Write a presentation inventory of documented and unverified protection zones."""
import argparse
from math import hypot
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely import make_valid
from shapely.geometry import MultiLineString, Polygon
from shapely.ops import unary_union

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
    "1543": ("Приказ Минкультуры России 13.08.2024 № 1543",
             "https://bazanpa.ru/minkultury-rossii-prikaz-n1543-ot13082024-h6565010/", "Богоявление с Запсковья, Петра и Павла с Буя, Гремячая башня"),
    "1544": ("Приказ Минкультуры России 13.08.2024 № 1544",
             "https://legalacts.ru/doc/prikaz-minkultury-rossii-ot-13082024-n-1544-ob-utverzhdenii/", "Церковь Георгия со Взвоза"),
    "1545": ("Приказ Минкультуры России 13.08.2024 № 1545",
             "https://bazanpa.ru/minkultury-rossii-prikaz-n1545-ot13082024-h6549787/", "Собор Иоанна Предтечи"),
    "1546": ("Приказ Минкультуры России 13.08.2024 № 1546",
             "https://bazanpa.ru/minkultury-rossii-prikaz-n1546-ot13082024-h6556262/", "Церковь Василия на Горке"),
    "1547": ("Приказ Минкультуры России 13.08.2024 № 1547",
             "https://sudact.ru/law/prikaz-minkultury-rossii-ot-13082024-n-1547/prilozhenie-n-1/prilozhenie-n-2/", "Церковь Успения с Пароменья"),
    "1548": ("Приказ Минкультуры России 13.08.2024 № 1548",
             "https://bazanpa.ru/minkultury-rossii-prikaz-n1548-ot13082024-h6563186/",
             "Троицкий собор и Приказная палата"),
    "1541": ("Приказ Минкультуры России 13.08.2024 № 1541",
             "https://bazanpa.ru/minkultury-rossii-prikaz-n1541-ot13082024-h6549719/",
             "Церковь Косьмы и Дамиана с Примостья"),
    "297": ("Постановление Псковского областного Собрания депутатов 06.06.2017 № 297",
             "https://www.lawmix.ru/zakonodatelstvo/2628995", "Церковь Климента Папы Римского и три ОКН"),
    "923": ("Постановление Псковского областного Собрания депутатов 19.12.2024 № 923",
             "https://base.garant.ru/411204123/", "Объединённая зона в Запсковье"),
    "982": ("Постановление Псковского областного Собрания депутатов 27.02.2025 № 982",
             "https://base.garant.ru/411573369/b89690251be5277812a78962f6302560/",
             "Объединённая зона в районе Воровского и Кузнецкой"),
    "1126": ("Постановление Псковского областного Собрания депутатов 30.10.2025 № 1126",
              None,
              "Дом жилой, Советская улица, 118"),
    "1141": ("Постановление Псковского областного Собрания депутатов 16.06.2020 № 1141",
              None,
              "Церковь Жен Мироносиц, часовни и надвратная колокольня"),
    "92": ("Постановление Псковского областного Собрания депутатов 23.11.2016 № 92 (ред. № 409)",
           "https://www.lawmix.ru/zakonodatelstvo/2743597", "Дом жилой, Рижский проспект, 7"),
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
    "1543": {
        "ЕЗРЗ-1": ("regulated", 8, "1.2"),
        "ЕЗРЗ-2": ("prohibited", None, "4.1"),
        "ЕЗРЗ-3": ("regulated", 12, "5.2"),
        "ЕЗРЗ-4": ("regulated", 11, "7.2"),
        "ЕЗРЗ-5": ("regulated", 17, "9.2"),
        "ЕЗРЗ-6": ("prohibited", None, "12.1"),
        "ЕЗОПЛ": ("prohibited", None, "14.1"),
    },
    "1544": {
        "ОЗ": ("prohibited_except_regeneration", None, "2.1"),
        "ЗРЗ-1": ("regulated", 8, "3.2"),
        "ЗРЗ-2": ("prohibited", None, "6.1"),
        "ЗРЗ-3": ("regulated", 14, "7.2"),
        "ЗРЗ-4": ("regulated", 17, "9.2"),
        "ЗРЗ-5": ("prohibited", None, "12.1"),
    },
    "1545": {
        "ЗРЗ-1": ("prohibited", None, "2.1"),
        "ЗРЗ-2": ("viewing_platforms", None, "3.1, 3.3, 4"),
        "ЗРЗ-3": ("regulated", 12, "5.2"),
        "ЗРЗ-4": ("regulated", 16, "7.1"),
        "ЗРЗ-5": ("regulated", 18, "9.1"),
    },
    "1546": {
        "ЗРЗ-1": ("prohibited", None, "2.1"),
        "ЗРЗ-2": ("regulated", 12, "3.2"),
        "ЗРЗ-3": ("regulated", 14, "5.2"),
        "ЗРЗ-4": ("regulated", 18, "7.2"),
    },
    "1547": {
        "ЗРЗ-1": ("prohibited", None, "2.1"),
        "ЗРЗ-2": ("viewing_platforms", None, "3.1, 3.3–3.4"),
        "ЗРЗ-3": ("regulated", 14, "5.2"),
        "ЗРЗ-4": ("regulated", 17, "7.2"),
        "ЗРЗ-5": ("regulated", 22, "9.2"),
    },
    "297": {
        "ОЗ": ("prohibited_except_regeneration", None, "I.1.1"),
        **{f"ЗРЗ-{n}":("regulated",height,"II.2.2") for n,height in enumerate((12,12,14,14,18,21,21),1)},
        "ЗОЛ": ("prohibited", None, "III.1.1, III.2"),
    },
    "923": {
        "ЕЗРЗ-1": ("prohibited_except_regeneration", None, "I.1(1)"),
        "ЕЗРЗ-2": ("regulated", 14, "II.2(2)(а)"),
        "ЕЗРЗ-3": ("regulated", 17, "III.2(2)(а)"),
    },
    "982": {
        "ЕЗРЗ-1": ("prohibited", None, "I.1(1)"),
        "ЕЗРЗ-2": ("prohibited", None, "II.1(1)"),
        "ЕЗРЗ-3": ("regulated", 14, "III.2(2)(а)"),
        "ЕЗРЗ-4": ("regulated", 17, "IV.2(2)(а)"),
        "ЕЗРЗ-5": ("regulated", 22, "V.2(2)(а)"),
    },
    "1126": {
        "ОЗ": ("prohibited_except_regeneration", None, "I.1"),
        "ЗРЗ-1": ("prohibited", None, "II.3–4"),
        "ЗРЗ-2": ("regulated", 12, "III.3"),
        "ЗРЗ-3": ("regulated", 12, "второй разд. III.3–4"),
    },
    "1141": {
        **{f"ЕЗРЗ {code}":("regulated",height,"I.2(2)") for code,height in
           (("1.1",8),("1.2",14),("2.1",10),("2.2",36),("2.3",15),("2.4",12),("3.1",18),("3.2",15))},
        "ЕЗОЛ": ("prohibited", None, "II.1(7)"),
    },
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
    ("1126","ОЗ","outer"): ("inner",),
    ("923","ЕЗРЗ-2","outer_1"): tuple(f"inner_1_{i}" for i in range(1,15)),
    ("982","ЕЗРЗ-2","outer_1"): ("inner_1",),
    ("982","ЕЗРЗ-3","outer_1"): tuple(f"inner_1_{i}" for i in range(1,43)),
    ("1540","ЗРЗ-3","outer1"): ("inner1",),
    ("1541","ЗРЗ-1","outer"): ("inner",),
    ("1541","ЗРЗ-2","outer"): ("inner",),
    ("1543","ЕЗРЗ-3","outer1"): ("inner1","inner2"),
    ("1543","ЕЗОПЛ","outer1"): ("inner1",),
    ("1544","ОЗ","outer_2"): ("inner_2",),
    ("1544","ЗРЗ-5","outer_2"): ("inner_2",),
    ("1545","ЗРЗ-1","outer"): tuple(f"inner{i}" for i in range(1,6)),
    ("1545","ЗРЗ-3","outer"): tuple(f"inner{i}" for i in range(1,6)),
    ("1546","ЗРЗ-1","outer_1"): ("inner_1",),
    ("1546","ЗРЗ-2","outer_1"): ("inner_1","inner_2","inner_3"),
    ("1547","ЗРЗ-1","outer1"): ("inner1","inner2"),
    ("1547","ЗРЗ-3","outer1"): ("inner1","inner2","inner3","inner4"),
    ("1547","ЗРЗ-5","outer1"): tuple(f"inner{i}" for i in range(1,7)),
    ("1548","ЕЗРЗ-1","outer1"): ("inner1","inner2"),
    ("1548","ЕЗРЗ-1","outer2"): ("inner3","inner4"),
    ("1548","ЕЗРЗ-1","outer3"): ("inner5",),
    ("1548","ЕЗРЗ-6","outer2"): ("inner1",),
}

# Grossly inconsistent printed vertices, not corrected by guessing.
EXCLUDED_PARTS = {
    ("1543","ЕЗРЗ-2","outer4"), # platform-sized label, 0.5 km edges
    ("1544","ЗРЗ-1","outer_1"), # point 87, 1.6 km jump
    ("1544","ЗРЗ-2","outer_2"), # point 95, 1.5 km jump
}
EXCLUDED_HOLES = {("1545","ЗРЗ-3","inner3")} # point 137 has a missing digit
# This hole relation is explicitly prescribed; two holes touch the outer
# ring. Subtract the union without moving any of the published vertices.
TOUCHING_HOLES = {("1547","ЗРЗ-5","outer1")}

def read_ring(rows):
    points=list(zip(rows.y_east_m,rows.x_north_m))
    if (points[0]!=points[-1] and rows.vertex.iloc[0]==rows.vertex.iloc[-1]
            and hypot(points[0][0]-points[-1][0],points[0][1]-points[-1][1])<=.011):
        # Same named monument point rounded at a different decimal precision.
        points[-1]=points[0]
    return points

# Presentation-only reconstruction; never overwrite the coordinates in the act table.
APPROX_982 = {("ЕЗРЗ-3", "outer_1"), ("ЕЗРЗ-3", "outer_2"),
              ("ЕЗРЗ-4", "outer_4"), ("ЕЗРЗ-4", "outer_8")}


def polygon_pieces(shape):
    if shape.geom_type == "Polygon":
        return [shape]
    return [p for child in getattr(shape, "geoms", ()) for p in polygon_pieces(child)]


def reconstruct_982(rows):
    by_key = {(code, key): frame for (code, key), frame in rows.groupby(["zone_code", "ring"])}
    a = ("ЕЗРЗ-3", "outer_1")
    b = ("ЕЗРЗ-3", "outer_2")
    c = ("ЕЗРЗ-4", "outer_4")
    d = ("ЕЗРЗ-4", "outer_8")

    def index(key, ids):
        return {int(t.vertex):(t.y_east_m, t.x_north_m)
                for t in by_key[key].itertuples() if int(t.vertex) in ids}

    def shell(key, replacements):
        return Polygon([replacements.get(int(t.vertex), (t.y_east_m, t.x_north_m))
                        for t in by_key[key].itertuples()])

    # The neighbors of 204 have northings 499493.34 and 499488.33.
    outer = shell(a, {204: (1273226.66, 499497.0)})
    holes = [piece for key in HOLES[("982", *a)]
             for piece in polygon_pieces(make_valid(shell((a[0], key), {})))]
    result = {
        a: outer.difference(unary_union(holes)),
        b: shell(b, index(c, range(948, 951)) | index(d, range(966, 970))),
        c: shell(c, index(b, range(948, 951))),
        d: shell(d, index(c, range(948, 951)) | index(b, range(966, 970))),
    }
    if not all(g.is_valid and g.area > 0 and 499000 <= g.bounds[1] < g.bounds[3] <= 501000
               for g in result.values()):
        raise ValueError("Invalid presentation reconstruction for act 982")
    return result


def additional_zones(path):
    groups = pd.read_csv(path, dtype={"act": str})
    approximate = reconstruct_982(groups[groups.act.eq("982")]) if groups.act.eq("982").any() else {}
    for (act, code), q in groups.groupby(["act", "zone_code"], sort=False):
        rings = {key:read_ring(v) for key,v in q.groupby("ring")}
        for key, exterior in rings.items():
            ident=(act,code,key)
            if not key.startswith("outer") or ident in EXCLUDED_PARTS:
                continue
            if act=="1141" and exterior[0]!=exterior[-1]:
                # The narrative explicitly joins the last vertex to the first.
                # This table omits the repeated closing coordinate for every part.
                exterior=[*exterior,exterior[0]]
            hole_ids=HOLES.get(ident,())
            holes=[rings[h] for h in hole_ids if (act,code,h) not in EXCLUDED_HOLES]
            can_fill=len(holes)==len(hole_ids) and all(r[0]==r[-1] for r in (exterior,*holes))
            shape=Polygon(exterior,holes) if can_fill else None
            if can_fill and ident in TOUCHING_HOLES:
                shape=Polygon(exterior).difference(unary_union([Polygon(h) for h in holes]))
            valid=can_fill and shape.is_valid and not shape.is_empty
            is_approximate = act == "982" and (code, key) in APPROX_982
            if is_approximate:
                shape, valid = approximate[code, key], True
            elif not valid:
                shape=MultiLineString([exterior,*holes])
            name,url,subject=SOURCES[act]
            construction,height,clause=SUPPLEMENT_REGIMES.get(act,{}).get(code,
                ("regulated",None,"Приложение 2"))
            kind="landscape" if code.startswith(("ЗОЛ","ЕЗОПЛ","ЕЗОЛ")) else "special" if code=="ОЗ" else "regulation"
            yield dict(
                evidence="presentation_approximation" if is_approximate else "act_table",
                zone_kind=kind,zone_code=code,
                zone_type={"landscape":"Зона охраняемого природного ландшафта",
                           "special":"Охранная зона"}.get(kind,"Зона регулирования застройки и хозяйственной деятельности"),
                source_fid=None,act=name,act_url=url,subject=subject,part=key,
                display="polygon" if valid else "line_no_fill",
                geometry=gpd.GeoSeries([shape],crs=MSK60).to_crs(4326).iloc[0],
                capital_construction=construction,max_height_m=height,regime_clause=clause,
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
