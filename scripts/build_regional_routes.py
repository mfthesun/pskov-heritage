"""Построить региональные автомобильные связи из локального OSM PBF.

Граф строится по совпадающим вершинам исходных линий OSM. Геометрические
пересечения линий без общей вершины не становятся перекрёстками. Модель
выбирает короткий путь, а не рекомендуемый маршрут для навигатора.
"""
import argparse
from collections import defaultdict
import hashlib
from heapq import heappop, heappush
import json
from itertools import pairwise
from math import hypot, isfinite
from pathlib import Path
import re

import geopandas as gpd
from pyproj import Geod, Transformer

try:
    from .prepare_heritage import PSKOKN
except ImportError:
    from prepare_heritage import PSKOKN

PLACES = {
    "27025689": "Псков",
    "297521319": "Изборск",
    "706163973": "Печоры",
    "248335491": "Самолва",
    "738074805": "Пушкинские Горы",
    "27072632": "Великие Луки",
}
SOURCE = "27025689"
PBF_RELATIVE = Path("данные и материалы/pskov_oblast.pbf")
OUTPUT = Path("data/processed/regional_road_routes.geojson")
KNOWN_HASH = "75ee1b676755f8e1b5bd0b558af7b51d5d948fd188932328930356a623330db6"
TAGS = re.compile(r'"((?:[^"\\]|\\.)*)"\s*=>\s*"((?:[^"\\]|\\.)*)"')
GEOD = Geod(ellps="WGS84")
ROADS = {
    "motorway", "motorway_link", "trunk", "trunk_link", "primary",
    "primary_link", "secondary", "secondary_link", "tertiary",
    "tertiary_link", "unclassified", "residential", "living_street",
    "service",
}
RESTRICTED = {"no", "private", "agricultural", "forestry", "customers", "delivery"}


def street_edges(frame):
    """Рёбра содержат начальную и конечную вершину, вес и исходный OSM way ID."""
    proj = Transformer.from_crs(4326, 32635, always_xy=True)
    for way in frame.itertuples():
        tags = dict(TAGS.findall(way.other_tags)) if isinstance(way.other_tags, str) else {}
        access = next(
            (tags[tag] for tag in ("motorcar", "motor_vehicle", "vehicle", "access") if tag in tags),
            "",
        )
        if access in RESTRICTED:
            continue
        if way.highway == "service" and tags.get("service") in {"parking_aisle", "driveway"}:
            continue
        if way.geometry is None or way.geometry.is_empty:
            continue
        if way.geometry.geom_type != "LineString":
            raise ValueError(f"В слое roads неожиданная геометрия: {way.geometry.geom_type}")
        direction = tags.get("oneway:motorcar", tags.get("oneway", ""))
        if direction == "reversible" or direction == "alternating":
            continue
        if direction == "":
            if tags.get("junction") == "roundabout" or way.highway == "motorway":
                direction = "yes"
        vertices = [tuple(coord[:2]) for coord in way.geometry.coords]
        xs, ys = proj.transform(*zip(*vertices))
        for i, (a, b) in enumerate(pairwise(vertices)):
            distance = hypot(xs[i+1] - xs[i], ys[i+1] - ys[i])
            if not (isfinite(distance) and distance > 0):
                continue
            if direction not in {"-1", "reverse"}:
                yield a, b, distance, str(way.osm_id)
            if direction not in {"yes", "true", "1"}:
                yield b, a, distance, str(way.osm_id)


def shortest(graph, origin, targets):
    """Dijkstra: сохраняет вершины и OSM ways для воспроизведения маршрута."""
    pending = set(targets)
    q = [(0.0, origin)]
    best = {origin: 0.0}
    prev = {}
    while q and pending:
        distance, u = heappop(q)
        if distance != best[u]:
            continue
        pending.discard(u)
        for v, weight, way_id in graph.get(u, ()):
            score = distance + weight
            if score < best.get(v, float("inf")):
                best[v] = score
                prev[v] = u, way_id
                heappush(q, (score, v))
    if pending:
        raise ValueError(f"Нет автомобильной связи с узлами: {sorted(pending)}")
    output = {}
    for goal in targets:
        p = goal
        nodes, ways = [p], []
        while p != origin:
            p, way = prev[p]
            nodes.append(p)
            ways.append(way)
        output[goal] = nodes[::-1], list(dict.fromkeys(ways[::-1]))
    return output


def snap(graph_nodes, geometry):
    """Ближайшая вершина дороги к метке населённого пункта."""
    lon, lat = geometry.x, geometry.y
    node = min(
        graph_nodes,
        key=lambda p: (0.53 * (p[0] - lon)) ** 2 + (p[1] - lat) ** 2,
    )
    displacement = GEOD.inv(lon, lat, *node)[2]
    if displacement > 700:
        raise ValueError(f"Ближайшая дорога дальше 700 м: {displacement:.0f} м")
    return node, displacement


def build_routes(pbf):
    with pbf.open("rb") as stream:
        source_sha256 = hashlib.file_digest(stream, "sha256").hexdigest()
    places = gpd.read_file(
        pbf, layer="points",
        where=f"osm_id IN ({','.join(repr(p) for p in PLACES)})",
        columns=["osm_id"],
    )
    if places.crs.to_epsg() != 4326:
        raise ValueError("Ожидалась система координат WGS 84 для OSM")
    places = places.set_index("osm_id").geometry
    if set(places.index) != set(PLACES) or not places.index.is_unique:
        raise ValueError("Набор меток населённых пунктов не совпал с ожидаемым")
    roads = gpd.read_file(
        pbf, layer="lines",
        where=f"highway IN ({','.join(repr(r) for r in sorted(ROADS))})",
        columns=["osm_id", "highway", "other_tags"],
    )
    graph = defaultdict(list)
    nodes = set()
    for a, b, distance, way_id in street_edges(roads):
        graph[a].append((b, distance, way_id))
        nodes.update((a, b))
    destination_nodes = {k: snap(nodes, places[k]) for k in PLACES}
    start, start_displacement = destination_nodes[SOURCE]
    routes = shortest(graph, start, {n for k, (n, _) in destination_nodes.items() if k != SOURCE})
    features = []
    for key, name in PLACES.items():
        if key == SOURCE:
            continue
        goal, displacement = destination_nodes[key]
        coordinates, way_ids = routes[goal]
        length = GEOD.line_length(*zip(*coordinates))
        if length < GEOD.inv(*coordinates[0], *coordinates[-1])[2] - 1e-5:
            raise ValueError(f"Длина маршрута меньше прямого расстояния: {name}")
        # Validity check: every rendered segment must be an eligible oriented road edge.
        assert all(any(v == b for v, _, _ in graph[a]) for a, b in pairwise(coordinates))
        properties = {
            "from_osm_id": SOURCE, "to_osm_id": key,
            "from_name": PLACES[SOURCE], "to_name": name,
            "distance_km": round(length / 1000, 3),
            "from_snap_m": round(start_displacement, 1),
            "to_snap_m": round(displacement, 1),
            "osm_way_ids": way_ids,
            "osm_snapshot": "2026-06-17T23:00:00Z" if source_sha256 == KNOWN_HASH else None,
            "osm_pbf_sha256": source_sha256,
            "mode": "shortest_distance_osm_motor_road",
        }
        features.append({
            "type": "Feature", "properties": properties,
            "geometry": {"type": "LineString", "coordinates": coordinates},
        })
    return {"type": "FeatureCollection", "features": features}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pbf", type=Path, default=PSKOKN / PBF_RELATIVE)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    layer = build_routes(args.pbf)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(layer, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    for f in layer["features"]:
        row = f["properties"]
        print(f'{row["to_name"]}: {row["distance_km"]:.1f} км, {len(f["geometry"]["coordinates"])} вершин, '
              f'{len(row["osm_way_ids"])} дорог, привязка концов {row["from_snap_m"]:.0f} / {row["to_snap_m"]:.0f} м')


if __name__ == "__main__":
    main()
