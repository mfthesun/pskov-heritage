"""Компактная карта транспортного каркаса и природных барьеров (4:3) для слайда 4.2."""
import argparse
from pathlib import Path

import geopandas as gpd
from matplotlib.lines import Line2D
from shapely.geometry import Point

from .plot_planning_structure import (
    ANCHOR,
    BRIDGE,
    LOCAL,
    PRIMARY,
    RAIL,
    SECONDARY,
    SETTLEMENT,
    WATER,
    read,
)
from .plot_presentation_maps import CACHE, MAPS, bounds, settlement_shape, style
from .plot_slide36_maps import (
    CITY_CORE_EXTENT,
    add_legend_inside,
    add_north_inside,
    add_scale_inside,
    new_compact_map,
    save_compact,
)
from .presentation_maptools import TARGET_CRS, area, label, line
from .prepare_heritage import BLOCKSNET, PSKOKN, read_boundary


def build_slide42_map(out: Path = MAPS, cache: Path = CACHE):
    city = read_boundary(PSKOKN).to_crs(TARGET_CRS)
    sett = settlement_shape()
    osm_dir = BLOCKSNET / "data" / "osm"
    roads = read(osm_dir / "roads.geojson")
    water = read(osm_dir / "water.geojson")
    rail = read(osm_dir / "railways.geojson")

    fig, ax = new_compact_map(CITY_CORE_EXTENT, cache)

    shore = water[water.geom_type.isin(["Polygon", "MultiPolygon"])]
    style(shore, ax, facecolor=WATER, linewidth=0, zorder=2)
    style(city.boundary, ax, color="#7d8992", linewidth=0.9, linestyle="--", zorder=2)
    style(sett, ax, facecolor="#8ebcd0", alpha=0.25, edgecolor="none", zorder=3)
    style(sett.boundary, ax, color=SETTLEMENT, linewidth=1.6, zorder=4)

    prim = {"motorway", "trunk", "primary"}
    sec = {"secondary", "tertiary"}
    for types, color, width in [(sec, SECONDARY, 1.15), (prim, PRIMARY, 2.35)]:
        style(
            roads[roads.highway.isin(types | {i + "_link" for i in types})],
            ax,
            color=color,
            linewidth=width,
            zorder=6,
        )
    style(rail[rail.railway.eq("rail")], ax, color=RAIL, linestyle=(0, (4, 2)), linewidth=1.25, zorder=7)
    for name in (
        "Ольгинский мост",
        "мост имени 50-летия Октября",
        "Советский мост",
        "мост Александра Невского",
        "Инженерный мост",
        "Кузнецкий мост",
    ):
        piece = roads[roads.name.fillna("").str.casefold().eq(name.casefold())]
        if len(piece):
            style(piece, ax, color=BRIDGE, linewidth=2.9, zorder=9)

    centers = [
        ("Историческое ядро", 28.3315, 57.8195, "*", ANCHOR, 210, (-14, 16)),
        ("Вокзал", 28.3612, 57.8048, "s", RAIL, 100, (14, -12)),
        ("Завеличье\n(Рижский пр.)", 28.3105, 57.8185, "o", LOCAL, 95, (-16, -14)),
        ("Запсковье\n(ул. Труда)", 28.3490, 57.8285, "o", LOCAL, 95, (14, 14)),
        ("Полонище\n(Октябрьская пл.)", 28.3360, 57.8140, "o", LOCAL, 95, (16, -2)),
    ]
    for name, lon, lat, mk, clr, sz, off in centers:
        pt = gpd.GeoSeries([Point(lon, lat)], crs=4326).to_crs(TARGET_CRS).iloc[0]
        ax.scatter(pt.x, pt.y, marker=mk, s=sz, c=clr, edgecolors="white", linewidths=0.85, zorder=22)
        label(ax, pt, name, off, clr, size=8.6, weight="bold", leader=True)

    add_north_inside(ax)
    add_scale_inside(ax, 1000, ["0", "1", "2 км"])

    handles = [
        Line2D([0], [0], marker="*", color="w", markerfacecolor=ANCHOR, markersize=10.5, label="Историческое ядро"),
        Line2D([0], [0], marker="s", color="w", markerfacecolor=RAIL, markersize=7.5, label="Вокзал"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor=LOCAL, markersize=7.5, label="Подцентры"),
        line("Основные дороги", PRIMARY, width=2.2),
        line("Дороги районные", SECONDARY, width=1.3),
        line("Мосты (выборка)", BRIDGE, width=2.5),
        line("Железная дорога", RAIL, (0, (4, 2)), 1.4),
        area("Историческое поселение", "#c5dce7", SETTLEMENT),
        area("Водные поверхности", WATER),
    ]
    add_legend_inside(ax, handles)

    out_path = out / "42_каркас_и_барьеры_компакт.png"
    save_compact(fig, out_path)
    print("Готово:", out_path)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--out", type=Path, default=MAPS)
    cli.add_argument("--cache", type=Path, default=CACHE)
    args = cli.parse_args()
    build_slide42_map(args.out, args.cache)
