"""Компактная карта иерархии центров и полицентричности Пскова (4:3) для слайда 4.3."""
import argparse
from pathlib import Path

import geopandas as gpd
from matplotlib.lines import Line2D
from shapely.geometry import Point

from .plot_presentation_maps import (
    CACHE,
    CITY,
    MAPS,
    SET,
    bounds,
    draw_bounds,
    draw_set,
    settlement_shape,
)
from .plot_slide36_maps import (
    CITY_CORE_EXTENT,
    add_legend_inside,
    add_north_inside,
    add_scale_inside,
    new_compact_map,
    save_compact,
)
from .presentation_maptools import TARGET_CRS, area, label, line
from .prepare_heritage import PSKOKN, read_boundary

BLOCKSNET_BLOCKS = Path("/home/mfthesun/Projects/pskov-blocksnet/data/results/blocks.geojson")


def build_slide43_map(out: Path = MAPS, cache: Path = CACHE):
    s = settlement_shape()
    city = read_boundary(PSKOKN).to_crs(TARGET_CRS)
    blocks = gpd.read_file(BLOCKSNET_BLOCKS).to_crs(TARGET_CRS)

    res = blocks[blocks["land_use"].eq("residential")]
    bus = blocks[blocks["land_use"].eq("business")]

    fig, ax = new_compact_map(CITY_CORE_EXTENT, cache)

    if len(res):
        res.plot(ax=ax, facecolor="#F59E0B", alpha=0.22, edgecolor="none", zorder=5)
    if len(bus):
        bus.plot(ax=ax, facecolor="#2563EB", alpha=0.35, edgecolor="none", zorder=6)

    draw_bounds(ax, city)
    draw_set(ax, s, False)

    # Центры 3 уровней
    centers = [
        ("Историческое ядро", 28.3315, 57.8195, "*", "#991B1B", 230, (-12, 16)),
        ("Вокзал", 28.3612, 57.8048, "s", "#5B21B6", 110, (14, -12)),
        ("Завеличье\n(Рижский пр.)", 28.3105, 57.8185, "o", "#0F766E", 105, (-16, -14)),
        ("Запсковье\n(ул. Труда)", 28.3490, 57.8285, "o", "#0F766E", 105, (14, 14)),
        ("Полонище\n(Октябрьская пл.)", 28.3360, 57.8140, "o", "#0F766E", 105, (16, -2)),
    ]
    for name, lon, lat, mk, clr, sz, off in centers:
        pt = gpd.GeoSeries([Point(lon, lat)], crs=4326).to_crs(TARGET_CRS).iloc[0]
        ax.scatter(pt.x, pt.y, marker=mk, s=sz, c=clr, edgecolors="white", linewidths=0.85, zorder=25)
        label(ax, pt, name, off, clr, size=8.6, weight="bold", leader=True)

    add_north_inside(ax)
    add_scale_inside(ax, 1000, ["0", "1", "2 км"])

    handles = [
        Line2D([0], [0], marker="*", color="w", markerfacecolor="#991B1B", markersize=11, label="Уровень 1: ядро (Кром)"),
        Line2D([0], [0], marker="s", color="w", markerfacecolor="#5B21B6", markersize=7.5, label="Уровень 2: вокзал"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor="#0F766E", markersize=7.5, label="Уровень 3: подцентры"),
        area("Деловые кварталы", "#93C5FD", "#2563EB"),
        area("Жилые кварталы", "#FDE68A", "#D97706"),
        line("Историческое поселение", SET),
        line("Граница города", CITY, (0, (5, 3)), 1.5),
    ]
    add_legend_inside(ax, handles)

    out_path = out / "43_полицентричность_пскова.png"
    save_compact(fig, out_path)
    print("Готово:", out_path)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--out", type=Path, default=MAPS)
    cli.add_argument("--cache", type=Path, default=CACHE)
    args = cli.parse_args()
    build_slide43_map(args.out, args.cache)
