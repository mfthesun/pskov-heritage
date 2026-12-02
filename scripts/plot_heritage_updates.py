"""Две карты документальной сверки за 02.12.2026."""
import os
from pathlib import Path

import geopandas as gpd
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from shapely.geometry import Polygon

from .maptools import TARGET_CRS, finish, map_figure, save_map
from .plot_heritage import OSM, ROAD, WATER, label, read_basemap, symbol
from .plot_pokrova_boundaries import MSK60
from .prepare_heritage import PSKOKN, read_boundary

DATA = Path("data/processed")
MAPS = Path("maps")
GREEN, PLUM = "#257360", "#913052"


def build_maps():
    pskokn = Path(os.environ.get("PSKOKN_DIR", PSKOKN))
    pbf = pskokn / "данные и материалы" / "pskov_oblast.pbf"
    city = read_boundary(pskokn).to_crs(TARGET_CRS)
    west, south, east, north = city.to_crs(4326).total_bounds
    bounds = (west - .08, south - .04, east + .08, north + .04)
    water = read_basemap(pbf, "multipolygons", bounds, "natural = 'water'")
    roads = read_basemap(pbf, "lines", bounds, "highway IN ('primary','secondary','tertiary','trunk')")
    vertices = pd.read_csv(DATA / "settlement_564_msk60.csv")
    ring = Polygon(zip(vertices.y_east_m, vertices.x_north_m))
    assert ring.is_valid and round(ring.area) == 6994877
    settlement = gpd.GeoSeries([ring], crs=MSK60)
    areas = pd.read_csv(DATA / "legal_source_vertices.csv", dtype={"download_id": str})
    fig, ax = map_figure("Историческое поселение Псков", "Граница по приказу № 564 и территории двух ансамблей в историческом центре",
                         "Приказы № 564 от 28.12.2016, № 865 и № 866 от ноября 2022 г. Сверка 02.12.2026.", OSM)
    settlement.plot(ax=ax, color="#e1efe6", edgecolor="none")
    water.to_crs(MSK60).plot(ax=ax, color=WATER)
    roads.to_crs(MSK60).plot(ax=ax, color=ROAD, linewidth=.55)
    settlement.boundary.plot(ax=ax, color=GREEN, linewidth=1.6)
    for number, name, offset in [("0003", "Кремль", (6, 3)), ("0001", "Вознесенский монастырь", (6, -6))]:
        part = areas.loc[areas.download_id == number]
        polygon = Polygon(zip(part.y_east_m, part.x_north_m))
        assert polygon.is_valid and polygon.area > 0
        gpd.GeoSeries([polygon], crs=MSK60).plot(ax=ax, color=PLUM)
        label(ax, polygon.representative_point(), name, offset)
    finish(fig, ax, settlement.buffer(300).total_bounds, [
        Patch(facecolor="#e1efe6", edgecolor=GREEN, label="Историческое поселение · 6,995 км²"),
        Patch(facecolor=PLUM, label="Территория ансамбля"),
        Patch(facecolor=WATER, label="Водоём или водоток")], crs=MSK60)
    fig.text(.73,.45,"265 характерных точек\nв исходной МСК-60.\n\nПодложка совмещена\nдля обзорного чтения.", fontsize=9, va="top")
    save_map(fig, MAPS / "05_историческое_поселение.png")

    old = pd.read_csv(DATA / "egrokn_records.csv", dtype={"registry_number": str})
    previous = set(old.loc[old.in_city_intersects, "registry_number"])
    latest = pd.read_csv(DATA / "egrokn_release_city.csv", dtype={"registry_number": str})
    points = gpd.GeoDataFrame(latest, geometry=gpd.points_from_xy(latest.longitude, latest.latitude), crs=4326).to_crs(TARGET_CRS)
    common = points.registry_number.isin(previous)
    assert points.registry_number.is_unique and previous == set(points.loc[common, "registry_number"])
    fig, ax = map_figure("Наследие Пскова в двух выгрузках ЕГРОКН", "Положение объектов по координатам выгрузки от 30 ноября 2026 года",
                         "ЕГРОКН, прежняя выборка проекта и CSV от 30.11.2026. Городской округ — OSM relation 1050399.", OSM)
    city.plot(ax=ax, color="#f4f3ec")
    water.plot(ax=ax, color=WATER)
    roads.plot(ax=ax, color=ROAD, linewidth=.45)
    city.boundary.plot(ax=ax, color="#606159", linewidth=1)
    points[common].plot(ax=ax, color="#456675", markersize=8)
    points[~common].plot(ax=ax, color="#a94517", marker="^", markersize=31, edgecolor="white", linewidth=.4)
    finish(fig, ax, city.buffer(350).total_bounds, [
        symbol(f"В обеих выборках · {common.sum()}", "#456675", "o"),
        symbol(f"Впервые в городском отборе · {(~common).sum()}", "#a94517", "^"),
        Line2D([], [], color="#606159", label="Граница городского округа")])
    fig.text(.73,.43,f"{len(points)} реестровых номеров\nс координатами в городе.\n\nСовпадающие точки\nмогут перекрываться.\nДата включения в реестр\nна карте не показана.", fontsize=9, va="top")
    save_map(fig, MAPS / "06_егрокн_ноябрь.png")


if __name__ == "__main__":
    build_maps()
