"""Comparable present-day form in the three 600×800 m panels of map 19."""
import argparse
import hashlib
from pathlib import Path

import geopandas as gpd
from shapely.geometry import box

from .prepare_heritage import PSKOKN

# Centres in UTM 35N (easting, northing); A–C on presentation map 19.
WINDOWS = (
    ("Полонище", 579478.904, 6408496.716),
    ("Ольгинская набережная", 578611.158, 6409314.788),
    ("Завеличье, Рижский проспект", 577427.333, 6408870.943),
)
# Street axes only: omit foot paths, service aisles and private driveways.
STREETS = {"motorway", "trunk", "primary", "secondary", "tertiary",
           "unclassified", "residential", "living_street",
           "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link"}


def measure(buildings, roads):
    buildings, roads = buildings.to_crs(32635), roads.to_crs(32635)
    buildings = buildings[buildings.geometry.geom_type.isin(["Polygon", "MultiPolygon"])]
    buildings = buildings.set_geometry(buildings.geometry.make_valid())
    roads = roads[roads.highway.isin(STREETS)]
    rows = []
    for name, x, y in WINDOWS:
        extent = box(x - 300, y - 400, x + 300, y + 400)
        features = buildings.iloc[buildings.sindex.query(extent, predicate="intersects")]
        footprints = features.intersection(extent).union_all()
        inside = features[features.geometry.centroid.within(extent)]
        street_length = roads.iloc[roads.sindex.query(extent, predicate="intersects")].intersection(extent).union_all().length
        rows.append((name, len(inside), footprints.area / extent.area * 100,
                     inside.geometry.area.median(), street_length / 1000))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pbf", type=Path, default=PSKOKN / "данные и материалы/pskov_oblast.pbf")
    args = parser.parse_args()
    with args.pbf.open("rb") as stream:
        print("PBF SHA-256:", hashlib.file_digest(stream, "sha256").hexdigest())
    bounds = (28.27, 57.792, 28.36, 57.842)
    buildings = gpd.read_file(args.pbf, layer="multipolygons", bbox=bounds,
                              where="building IS NOT NULL AND building <> 'no'", columns=["building"])
    roads = gpd.read_file(args.pbf, layer="lines", bbox=bounds,
                          where="highway IN (" + ",".join(repr(x) for x in sorted(STREETS)) + ")",
                          columns=["highway"])
    print("| Фрагмент | Контуров, шт. | Под зданиями, % | Медиана контура, м² | Оси улиц, км |")
    print("|---|---:|---:|---:|---:|")
    for name, count, share, median, length in measure(buildings, roads):
        print(f"| {name} | {count} | {share:.1f} | {median:.0f} | {length:.2f} |".replace(".", ","))


if __name__ == "__main__":
    main()
