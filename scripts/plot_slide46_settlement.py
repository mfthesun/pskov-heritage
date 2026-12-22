"""Карта плотности расселения и промышленного пояса (4:3, CITY_CORE_EXTENT) для слайда 4.6."""
import argparse
from pathlib import Path

import geopandas as gpd

from .plot_presentation_maps import CACHE, CITY, MAPS, SET, draw_bounds, draw_set, settlement_shape
from .plot_slide36_maps import (
    CITY_CORE_EXTENT,
    add_north_inside,
    add_scale_inside,
    new_compact_map,
    save_compact,
)
from .presentation_maptools import TARGET_CRS, area, line
from .prepare_heritage import PSKOKN, read_boundary

BLOCKSNET_BLOCKS = Path("/home/mfthesun/Projects/pskov-blocksnet/data/results/blocks.geojson")


def build_slide46_settlement(out: Path = MAPS, cache: Path = CACHE):
    s = settlement_shape()
    city = read_boundary(PSKOKN).to_crs(TARGET_CRS)
    blocks = gpd.read_file(BLOCKSNET_BLOCKS).to_crs(TARGET_CRS)

    fig, ax = new_compact_map(CITY_CORE_EXTENT, cache)

    # Промпояс как резерв трансформации (совпадает с фильтром в plot_slide45_morphotypes.py — 2018 га)
    ind = blocks[
        blocks["land_use"].eq("industrial")
        | (blocks["land_use"].eq("transport") & (blocks["buildings_count"] > 0))
    ]
    ind_empty = ind[ind["population"] <= 0]
    if len(ind_empty):
        ind_empty.plot(ax=ax, facecolor="#E2E8F0", edgecolor="none", alpha=0.65, zorder=5)

    pop_blocks = blocks[blocks["population"] > 0].copy()
    bins = [
        ("0–25 чел./га (низкая, ИЖС)", pop_blocks[pop_blocks["population_density"] < 25], "#FEF9C3", 0.78),
        ("25–100 чел./га (центр, послевоен.)", pop_blocks[(pop_blocks["population_density"] >= 25) & (pop_blocks["population_density"] < 100)], "#FDBA74", 0.80),
        ("100–250 чел./га (хрущевки, 5 эт.)", pop_blocks[(pop_blocks["population_density"] >= 100) & (pop_blocks["population_density"] < 250)], "#EA580C", 0.82),
        ("250+ чел./га (микрорайоны 9+ эт.)", pop_blocks[pop_blocks["population_density"] >= 250], "#7F1D1D", 0.86),
    ]
    handles = []
    for title, sub, clr, alpha in bins:
        if len(sub):
            sub.plot(ax=ax, facecolor=clr, edgecolor="white", linewidth=0.2, alpha=alpha, zorder=7)
        handles.append(area(title, clr, "#64748B"))

    # Штриховка промпояса поверх слоя плотности, чтобы 25 кварталов с населением (1269,5 га) не скрывались
    if len(ind):
        ind.plot(ax=ax, facecolor="none", edgecolor="#334155", hatch="///", linewidth=0.55, alpha=0.85, zorder=8)

    handles.append(area("Промпояс (резерв редевелопмента)", "#E2E8F0", "#475569", "///"))

    draw_bounds(ax, city)
    s.boundary.plot(ax=ax, color="white", linewidth=4.2, alpha=0.85, zorder=14)
    draw_set(ax, s, False, z=15)
    handles.append(line("Историческое поселение", SET))

    add_north_inside(ax)
    add_scale_inside(ax, 1000, ["0", "1", "2 км"])

    leg = ax.legend(
        handles=handles,
        title="Плотность расселения",
        loc="lower right",
        bbox_to_anchor=(0.985, 0.018),
        frameon=True,
        facecolor="white",
        framealpha=0.94,
        edgecolor="#CBD5E1",
        fontsize=7.6,
        title_fontsize=8.5,
        handlelength=1.45,
        handletextpad=0.5,
        labelspacing=0.26,
        borderpad=0.45,
    )
    leg.set_zorder(42)
    leg.get_title().set_fontweight("bold")
    leg.get_title().set_color("#1A3A47")
    for text in leg.get_texts():
        text.set_color("#1F2933")

    out_path = out / "46_расселение_и_потенциал.png"
    save_compact(fig, out_path)
    print("Готово:", out_path)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--out", type=Path, default=MAPS)
    cli.add_argument("--cache", type=Path, default=CACHE)
    args = cli.parse_args()
    build_slide46_settlement(args.out, args.cache)
