"""Карта 9 псковских морфотипов застройки (4:3, CITY_CORE_EXTENT) для слайда 4.5."""
import argparse
from pathlib import Path

import geopandas as gpd
from shapely.ops import unary_union

from .plot_presentation_maps import CACHE, CITY, MAPS, SET, draw_bounds, draw_set, settlement_shape
from .plot_slide36_maps import (
    CITY_CORE_EXTENT,
    add_north_inside,
    add_scale_inside,
    new_compact_map,
    save_compact,
)
from .presentation_maptools import TARGET_CRS, area, line
from .prepare_heritage import BLOCKSNET, PSKOKN, read_boundary

BLOCKSNET_BLOCKS = Path("/home/mfthesun/Projects/pskov-blocksnet/data/results/blocks.geojson")

TYPES = [
    ("center_loose", "Центр: «рыхлая» смешанная", "#D97706", 0.78),
    ("center_postwar", "Центр: послевоенные кварталы", "#9A3412", 0.80),
    ("center_izhs", "Центр: ИЖС Запсковья", "#F59E0B", 0.72),
    ("mid_khrush", "Между центром и вокзалом: хрущевки", "#60A5FA", 0.78),
    ("industrial", "Промышленный пояс", "#64748B", 0.58),
    ("zaps_micro", "Запсковье: микрорайоны (Звездная)", "#0D9488", 0.76),
    ("zav_khrush_riga", "Завеличье: хрущевки и Рижский пр.", "#1D4ED8", 0.74),
    ("zav_late_new", "Завеличье: позднесов. и новостройки", "#991B1B", 0.84),
    ("periph_izhs", "Периферийная ИЖС (бывш. деревни)", "#FDE047", 0.62),
]


def classify_blocks(blocks: gpd.GeoDataFrame, sett_poly) -> gpd.GeoDataFrame:
    """Классифицирует кварталы в 9 псковских морфотипов по зоне, этажности и типу застройки."""
    out = blocks.copy()
    labels = []
    # Ось р. Великой примерно проходит вдоль x ~ 578650 (центр чуть правее, Завеличье левее)
    # Русло Псковы примерно y ~ 6409300–6409600 в пределах центра
    for row in out.itertuples():
        geom = row.geometry
        c = geom.representative_point()
        cx, cy = c.x, c.y
        lu = row.land_use if isinstance(row.land_use, str) else ""
        sm = row.strelka_morphotype if isinstance(row.strelka_morphotype, str) else ""
        floors = float(row.l) if row.l == row.l else 0.0
        bcount = int(row.buildings_count) if row.buildings_count == row.buildings_count else 0

        if bcount == 0 and lu in ("recreation", "agriculture", ""):
            labels.append("none")
            continue

        if lu == "industrial" or (lu == "transport" and bcount > 0):
            labels.append("industrial")
            continue

        if lu == "recreation" or lu == "agriculture":
            labels.append("none")
            continue

        in_sett = sett_poly.buffer(120).contains(c)

        # Исторический центр (внутри или сразу у границы исторического поселения)
        if in_sett and cx >= 578100:
            # Запсковье внутри поселения (севернее Псковы)
            if cy > 6409450 and (sm == "individual residential" or (floors <= 1.7 and lu == "residential")):
                labels.append("center_izhs")
            # Советские послевоенные кварталы (район западнее пл. Ленина / Ольгинская наб. / Горького)
            elif floors >= 2.8 and sm in ("mid-rise", "mid-rise block", "central model"):
                labels.append("center_postwar")
            else:
                labels.append("center_loose")
            continue

        # Периферийная ИЖС (бывшие деревни)
        if sm == "individual residential" or (lu == "residential" and 0 < floors <= 1.8):
            labels.append("periph_izhs")
            continue

        # Завеличье (западный берег Великой)
        if cx < 578650:
            if floors >= 6.5 or sm in ("high-rise modern microdistrict", "high-rise soviet microdistrict"):
                labels.append("zav_late_new")
            elif floors >= 2.5 or sm in ("mid-rise", "mid-rise block", "central model"):
                labels.append("zav_khrush_riga")
            else:
                labels.append("periph_izhs")
            continue

        # Запсковье (севернее Псковы вне поселения, район ул. Звездной / Труда)
        if cy > 6409500:
            if floors >= 3.0 or sm in ("mid-rise", "high-rise modern microdistrict", "high-rise soviet microdistrict"):
                labels.append("zaps_micro")
            else:
                labels.append("periph_izhs")
            continue

        # Между центром и вокзалом (юго-восточный сектор)
        if cx >= 578650 and cy <= 6409500:
            if floors >= 2.5 or sm in ("mid-rise", "mid-rise block", "high-rise modern microdistrict", "high-rise soviet microdistrict"):
                labels.append("mid_khrush")
            else:
                labels.append("periph_izhs")
            continue

        labels.append("none")

    out["morph9"] = labels
    return out


def build_slide45_morphotypes(out: Path = MAPS, cache: Path = CACHE):
    s = settlement_shape()
    sett_poly = unary_union(s.geometry)
    city = read_boundary(PSKOKN).to_crs(TARGET_CRS)
    blocks = gpd.read_file(BLOCKSNET_BLOCKS).to_crs(TARGET_CRS)
    classified = classify_blocks(blocks, sett_poly)

    print("=== Статистика по 9 морфотипам ===")
    for code, title, _, _ in TYPES:
        sub = classified[classified["morph9"] == code]
        ha = sub["site_area_ha"].sum()
        pop = sub["population"].sum()
        dens = pop / ha if ha > 0 else 0
        print(f"{code:18s} | n={len(sub):3d} | {ha:6.1f} га | pop={pop:7.0f} | {dens:5.1f} чел/га | {title}")

    fig, ax = new_compact_map(CITY_CORE_EXTENT, cache)
    handles = []
    for code, title, clr, alpha in TYPES:
        sub = classified[classified["morph9"] == code]
        if len(sub):
            sub.plot(ax=ax, facecolor=clr, alpha=alpha, edgecolor="white", linewidth=0.25, zorder=6)
        handles.append(area(title, clr, clr))

    draw_bounds(ax, city)
    s.boundary.plot(ax=ax, color="white", linewidth=4.2, alpha=0.85, zorder=14)
    draw_set(ax, s, False, z=15)
    handles.append(line("Историческое поселение", SET))

    add_north_inside(ax)
    add_scale_inside(ax, 1000, ["0", "1", "2 км"])

    leg = ax.legend(
        handles=handles,
        title="Морфотипы Пскова",
        loc="lower right",
        bbox_to_anchor=(0.985, 0.018),
        frameon=True,
        facecolor="white",
        framealpha=0.94,
        edgecolor="#CBD5E1",
        fontsize=7.3,
        title_fontsize=8.3,
        handlelength=1.4,
        handletextpad=0.45,
        labelspacing=0.24,
        borderpad=0.42,
    )
    leg.set_zorder(42)
    leg.get_title().set_fontweight("bold")
    leg.get_title().set_color("#1A3A47")
    for text in leg.get_texts():
        text.set_color("#1F2933")

    out_path = out / "45_морфотипы_пскова.png"
    save_compact(fig, out_path)
    print("Готово:", out_path)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--out", type=Path, default=MAPS)
    cli.add_argument("--cache", type=Path, default=CACHE)
    args = cli.parse_args()
    build_slide45_morphotypes(args.out, args.cache)
