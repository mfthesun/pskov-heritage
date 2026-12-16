"""Обзорная привязка видов приказа № 564 к определимым ориентирам OSM."""
import argparse
from pathlib import Path

import geopandas as gpd
from pyogrio import read_dataframe
from shapely import get_parts
from shapely.geometry import LineString, MultiLineString, Point
from shapely.ops import linemerge, nearest_points, substring, unary_union


LEGAL = "Приказ от 28.12.2016 № 564, прил. 2, разд. 6; PDF с. 64–65, 79–82"
METRIC = 32635


def make_layers(pbf):
    def layer(kind, clause):
        return read_dataframe(pbf, layer=kind, where=clause).to_crs(METRIC)

    def ways(*ids):
        clause = ", ".join("'{}'".format(x) for x in ids)
        g = layer("lines", f"osm_id IN ({clause})")
        assert len(g) == len(ids), ids
        return g.set_index("osm_id").geometry

    ids = ["61293528", "61729642", "144206916", "304638706", "61418234", "65719967", "1002044812"]
    a = ways(*ids)
    velika, psk1, psk2, bridge, engineer, square, ippodrom = (a[k] for k in ids)
    psk = linemerge(MultiLineString([psk1, psk2]))
    assert psk.geom_type == "LineString"
    confluence = nearest_points(psk, velika)[0]
    assert confluence.distance(velika) < 20

    def river_section(river, start, end):
        u, v = river.project(nearest_points(start, river)[1]), river.project(nearest_points(end, river)[1])
        segment = substring(river, u, v)
        assert segment.geom_type == "LineString" and segment.length > 1000
        return segment

    # Ось Великой ориентирована по течению (с юга). Берега П1 и П2 выделяем
    # строго по внешней границе полигона р. Великой из OSM.
    assert velika.coords[0][1] < velika.coords[-1][1]
    vel_mp = layer("multipolygons", "osm_id = '2348641' OR osm_way_id = '31316515'")
    vel_poly = unary_union(vel_mp.geometry)
    assert vel_poly.geom_type == "Polygon"

    def extract_bank(river_poly, axis, start_geom, end_geom, side):
        u0 = axis.project(nearest_points(start_geom, axis)[1])
        u1 = axis.project(nearest_points(end_geom, axis)[1])
        lo, hi = min(u0, u1), max(u0, u1)
        coords = list(river_poly.exterior.coords)
        segs = []
        for c0, c1 in zip(coords[:-1], coords[1:]):
            mid = Point((c0[0] + c1[0]) / 2, (c0[1] + c1[1]) / 2)
            d = axis.project(mid)
            if not (lo <= d <= hi):
                continue
            p_a = axis.interpolate(max(0.0, d - 1.0))
            p_b = axis.interpolate(min(axis.length, d + 1.0))
            cross = (p_b.x - p_a.x) * (mid.y - p_a.y) - (p_b.y - p_a.y) * (mid.x - p_a.x)
            if (side == "right" and cross < 0) or (side == "left" and cross > 0):
                segs.append(LineString([c0, c1]))
        merged = linemerge(segs)
        assert merged.geom_type == "LineString" and merged.length > 1000
        return merged

    rows = []

    def add(id, feature_type, label, anchor, target, geometry_basis, geometry, distance_m=None):
        assert geometry.is_valid and not geometry.is_empty
        rows.append(dict(id=id, feature_type=feature_type, label=label, anchor=anchor,
                         target=target, legal_basis=LEGAL, geometry_basis=geometry_basis,
                         distance_m=distance_m, geometry=geometry))

    add("P1", "panorama", "Правый берег Великой", "Мост 50-летия Октября", "Ипподромная ул.",
        "Правая береговая линия полигона р. Великой OSM между проекциями названных ориентиров",
        extract_bank(vel_poly, velika, bridge, ippodrom, "right"))
    add("P2", "panorama", "Левый берег Великой", "Мост 50-летия Октября", "Комсомольская пл.",
        "Левая береговая линия полигона р. Великой OSM между проекциями названных ориентиров",
        extract_bank(vel_poly, velika, bridge, square, "left"))
    add("P3", "panorama", "Долина Псковы", "Инженерный мост", "Устье Псковы",
        "Участок оси р. Псковы от Инженерного моста до устья (границы р. Великой)",
        river_section(psk, engineer, confluence).difference(vel_poly))

    trinity = layer("multipolygons", "osm_way_id = '39012954'").geometry.iat[0].representative_point()
    mirozh = layer("multipolygons", "name = 'Спасо-Преображенский Мирожский монастырь'").geometry.iat[0].representative_point()
    for id, anchor, target, radius, clause in [
        ("V1", "Рижский просп.", "Троицкий собор", 2270, "name = 'Рижский проспект'"),
        ("V2", "Коммунальная ул.", "Троицкий собор", 2160, "name = 'Коммунальная улица'"),
        ("V3", "Гдовское шоссе", "Троицкий собор", 4340, "other_tags LIKE '%58К-096%'"),
        ("V4", "Мост 50-летия Октября", "Мирожский монастырь", None, None),
    ]:
        dest = trinity if radius else mirozh
        if radius:
            road = layer("lines", clause).geometry.union_all()
            cuts = [p for p in get_parts(road.intersection(dest.buffer(radius, quad_segs=360).boundary))
                    if p.geom_type == "Point"]
            assert cuts and max(a.distance(b) for a in cuts for b in cuts) < 45, (id, cuts)
            average = Point(sum(p.x for p in cuts) / len(cuts), sum(p.y for p in cuts) / len(cuts))
            origin = min(cuts, key=lambda p: p.distance(average))
            assert abs(origin.distance(dest) - radius) < 1
            how = "Пересечение оси названной дороги с окружностью вокруг цели; радиус из приказа, исходная точка в акте не задана"
        else:
            origin = bridge.interpolate(0.5, normalized=True)
            how = "Середина оси моста OSM и опорная точка внутри контура ансамбля, не место фотосъёмки"
        for kind, geometry in [("origin", origin), ("direction", LineString([origin, dest]))]:
            add(id, kind, f"{anchor} → {target}", anchor, target, how, geometry, radius)
    return gpd.GeoDataFrame(rows, geometry="geometry", crs=METRIC).to_crs(4326)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pbf", type=Path)
    parser.add_argument("--out", type=Path, default=Path("data/processed/settlement_viewpoints.geojson"))
    args = parser.parse_args()
    layer = make_layers(args.pbf)
    assert len(layer) == 11 and layer.geometry.is_valid.all()
    layer.to_file(args.out, index=False, driver="GeoJSON")
    print(layer.groupby("feature_type").size().to_string())


if __name__ == "__main__":
    main()
