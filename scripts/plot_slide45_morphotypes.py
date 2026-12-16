"""Компактная карта морфотипов застройки Пскова (4:3) для слайда 4.5."""
import argparse
from pathlib import Path

import geopandas as gpd

from .plot_presentation_maps import CACHE, CITY, MAPS, SET, draw_bounds, draw_set, settlement_shape
from .plot_slide36_maps import (
    CITY_CORE_EXTENT,
    add_legend_inside,
    add_north_inside,
    add_scale_inside,
    new_compact_map,
    save_compact,
)
from .presentation_maptools import TARGET_CRS, area, line
from .prepare_heritage import PSKOKN, read_boundary

BLOCKSNET_BLOCKS = Path("/home/mfthesun/Projects/pskov-blocksnet/data/results/blocks.geojson")

GROUPS = [
    (
        "Историческая малоэтажная (1–4 эт.)",
        {"low-rise model", "mid-rise block"},
        "#D97706",
        0.72,
    ),
    (
        "Среднеэтажная (4–5 эт.)",
        {"mid-rise", "central model"},
        "#2563EB",
        0.70,
    ),
    (
        "Многоэтажная (9+ эт.)",
        {"high-rise modern microdistrict", "high-rise soviet microdistrict"},
        "#991B1B",
        0.82,
    ),
    (
        "Индивидуальная жилая (ИЖС)",
        {"individual residential"},
        "#FACC15",
        0.58,
    ),
    (
        "Нежилая, промзоны и рекреация",
        {"low-rise non-residential", "mid-rise non-residential"},
        "#94A3B8",
        0.45,
    ),
]


def build_slide45_morphotypes(out: Path = MAPS, cache: Path = CACHE):
    s = settlement_shape()
    city = read_boundary(PSKOKN).to_crs(TARGET_CRS)
    blocks = gpd.read_file(BLOCKSNET_BLOCKS).to_crs(TARGET_CRS)

    fig, ax = new_compact_map(CITY_CORE_EXTENT, cache)
    handles = []
    for title, vals, clr, alpha in GROUPS:
        sub = blocks[blocks["strelka_morphotype"].isin(vals)]
        if len(sub):
            sub.plot(ax=ax, facecolor=clr, alpha=alpha, edgecolor="white", linewidth=0.25, zorder=6)
        handles.append(area(title, clr, clr))

    draw_bounds(ax, city)
    draw_set(ax, s, False)
    handles.append(line("Историческое поселение", SET))
    handles.append(line("Граница города", CITY, (0, (5, 3)), 1.5))

    add_north_inside(ax)
    add_scale_inside(ax, 1000, ["0", "1", "2 км"])
    add_legend_inside(ax, handles)

    out_path = out / "45_морфотипы_пскова.png"
    save_compact(fig, out_path)
    print("Готово:", out_path)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--out", type=Path, default=MAPS)
    cli.add_argument("--cache", type=Path, default=CACHE)
    args = cli.parse_args()
    build_slide45_morphotypes(args.out, args.cache)
