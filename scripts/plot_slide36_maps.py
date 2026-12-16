"""Три компактные карты (4:3) для слайда 3.6 с внутренними легендой, масштабом и севером."""
import argparse
from pathlib import Path

import geopandas as gpd
import matplotlib.colors as mc
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch, Patch, Rectangle

from .plot_presentation_maps import (
    CACHE,
    CITY,
    DATA,
    LOOKOUT,
    MAPS,
    OZ,
    REGEN,
    SET,
    SETF,
    SPECIAL,
    ZER,
    bounds,
    draw_982_overlap,
    draw_bounds,
    draw_city_regimes,
    draw_set,
    load,
    obj_points,
    settlement_shape,
)
from .presentation_maptools import TARGET_CRS, add_base, area, line, marker
from .prepare_heritage import PSKOKN, read_boundary


def fit_aspect(x0, y0, x1, y1, ratio=4 / 3, pad_right=0.0, pad_bottom=0.0):
    """Подгоняет экстент под соотношение сторон 4:3, добавляя запас справа/снизу при необходимости."""
    w = x1 - x0
    h = y1 - y0
    x1 += w * pad_right
    y0 -= h * pad_bottom
    w = x1 - x0
    h = y1 - y0
    if w / h < ratio:
        need_w = h * ratio
        x1 += (need_w - w) * 0.72
        x0 -= (need_w - w) * 0.28
    else:
        need_h = w / ratio
        y0 -= (need_h - h) * 0.55
        y1 += (need_h - h) * 0.45
    return x0, y0, x1, y1


CITY_CORE_EXTENT = fit_aspect(574700, 6404500, 584600, 6412500, pad_right=0.18, pad_bottom=0.04)


def new_compact_map(extent, cache):
    """Создаёт холст 1800x1350 (4:3) с полем карты на весь лист."""
    fig = plt.figure(figsize=(9.0, 6.75), dpi=200, facecolor="white")
    ax = fig.add_axes([0.008, 0.008, 0.984, 0.984])
    x0, y0, x1, y1 = extent
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_edgecolor("#94A3B8")
        sp.set_linewidth(0.9)
    add_base(ax, cache)
    return fig, ax


def add_north_inside(ax):
    """Добавляет стрелку Севера в правом верхнем углу внутри поля карты."""
    box = FancyBboxPatch(
        (0.935, 0.875),
        0.048,
        0.102,
        boxstyle="round,pad=0.004,rounding_size=0.008",
        transform=ax.transAxes,
        facecolor="white",
        alpha=0.92,
        edgecolor="#CBD5E1",
        linewidth=0.8,
        zorder=40,
    )
    ax.add_patch(box)
    ax.text(
        0.959,
        0.957,
        "С",
        transform=ax.transAxes,
        ha="center",
        va="center",
        fontsize=10.5,
        fontweight="bold",
        color="#1F2933",
        zorder=41,
    )
    ax.annotate(
        "",
        xy=(0.959, 0.938),
        xytext=(0.959, 0.888),
        xycoords=ax.transAxes,
        textcoords=ax.transAxes,
        arrowprops=dict(arrowstyle="-|>", lw=1.6, color="#1F2933", mutation_scale=13),
        zorder=41,
    )


def add_scale_inside(ax, step_m, labels):
    """Добавляет компактную двухсегментную масштабную линейку в левом нижнем углу."""
    x0, x1 = ax.get_xlim()
    total_frac = (2 * step_m) / (x1 - x0)
    pad_l = 0.015
    pad_b = 0.018
    box_w = max(total_frac + 0.036, 0.14)
    box = FancyBboxPatch(
        (pad_l, pad_b),
        box_w,
        0.056,
        boxstyle="round,pad=0.004,rounding_size=0.008",
        transform=ax.transAxes,
        facecolor="white",
        alpha=0.92,
        edgecolor="#CBD5E1",
        linewidth=0.8,
        zorder=40,
    )
    ax.add_patch(box)
    bx0 = pad_l + 0.014
    by0 = pad_b + 0.012
    seg_w = total_frac / 2.0
    for idx, fill in enumerate(["#1F2933", "white"]):
        rect = Rectangle(
            (bx0 + idx * seg_w, by0),
            seg_w,
            0.011,
            transform=ax.transAxes,
            facecolor=fill,
            edgecolor="#1F2933",
            linewidth=0.85,
            zorder=41,
        )
        ax.add_patch(rect)
    for idx, txt in enumerate(labels):
        ax.text(
            bx0 + idx * seg_w,
            by0 + 0.019,
            txt,
            transform=ax.transAxes,
            ha="center" if idx < 2 else "left",
            va="bottom",
            fontsize=8.5,
            color="#1F2933",
            zorder=41,
        )


def add_legend_inside(ax, handles):
    """Размещает компактную легенду в правом нижнем углу внутри поля карты."""
    leg = ax.legend(
        handles=handles,
        title="Условные обозначения",
        loc="lower right",
        bbox_to_anchor=(0.985, 0.018),
        frameon=True,
        facecolor="white",
        framealpha=0.93,
        edgecolor="#CBD5E1",
        fontsize=8.8,
        title_fontsize=9.4,
        handlelength=1.6,
        handletextpad=0.55,
        labelspacing=0.32,
        borderpad=0.48,
    )
    leg.set_zorder(42)
    leg.get_title().set_fontweight("bold")
    leg.get_title().set_color("#1A3A47")
    for text in leg.get_texts():
        text.set_color("#1F2933")


def save_compact(fig, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=200)
    plt.close(fig)


def build_slide36_maps(out: Path = MAPS, cache: Path = CACHE):
    s = settlement_shape()
    city = read_boundary(PSKOKN).to_crs(TARGET_CRS)
    obj = load(DATA / "city_heritage_points.geojson")
    zones = load(DATA / "city_protection_zones.geojson")

    # 36a: Историческое поселение
    x0, y0, x1, y1 = bounds(s, 360)
    ext_a = fit_aspect(x0, y0, x1, y1, pad_right=0.05, pad_bottom=0.06)
    fig, ax = new_compact_map(ext_a, cache)
    draw_set(ax, s)
    add_north_inside(ax)
    add_scale_inside(ax, 500, ["0", "0,5", "1 км"])
    add_legend_inside(ax, [area("Историческое поселение", SETF, SET)])
    save_compact(fig, out / "36a_поселение_компакт.png")

    # 36b: Все ОКН города (единый зумированный масштаб застроенного города)
    fig, ax = new_compact_map(CITY_CORE_EXTENT, cache)
    draw_bounds(ax, city)
    draw_set(ax, s, False)
    obj_points(ax, obj, 1.45)
    add_north_inside(ax)
    add_scale_inside(ax, 1000, ["0", "1", "2 км"])
    handles_b = [
        marker("Федеральные ОКН (127)", "#55278a", "D"),
        marker("Региональные ОКН (199)", "#155b81", "o"),
        marker("Выявленные ОКН (4)", "#a83c1e", "^"),
        line("Историческое поселение", SET),
        line("Граница города", CITY, (0, (5, 3)), 1.6),
    ]
    add_legend_inside(ax, handles_b)
    save_compact(fig, out / "36b_окн_компакт.png")

    # 36c: Зоны охраны ОКН (без выносов текста, с запасом справа под легенду)
    central_ref = zones[
        zones.evidence.eq("legacy_unverified") | zones.act.fillna("").str.contains("1541|1542|№ 92")
    ]
    x0, y0, x1, y1 = bounds(
        gpd.GeoSeries([s.iloc[0], central_ref.geometry.union_all().envelope], crs=TARGET_CRS),
        340,
    )
    ext_c = fit_aspect(x0, y0, x1, y1, pad_right=0.38, pad_bottom=0.08)
    fig, ax = new_compact_map(ext_c, cache)
    draw_set(ax, s, False)
    draw_city_regimes(ax, zones)
    regimes = zones[zones.evidence.isin(["act_table", "presentation_approximation"])]
    handles_c = [
        area("Строительство запрещено", (*mc.to_rgb(OZ), 0.36), OZ),
        area("Только регенерация среды", (*mc.to_rgb(REGEN), 0.36), REGEN),
        area("С ограничениями", (*mc.to_rgb(ZER), 0.36), ZER),
        line("В скверах запрещено", SPECIAL, ":", 1.4),
        area("Смотровые площадки", (*mc.to_rgb(LOOKOUT), 0.36), LOOKOUT),
    ]
    # Проверяем пересечение высот для актов 982 / 1141
    has_overlap = draw_982_overlap(ax, regimes) is not None
    m1141 = regimes[regimes.act.fillna("").str.endswith("№ 1141")]
    if {"ЕЗРЗ 2.2", "ЕЗРЗ 3.2"}.issubset(set(m1141.zone_code)):
        inter = m1141[m1141.zone_code.eq("ЕЗРЗ 2.2")].geometry.union_all().intersection(
            m1141[m1141.zone_code.eq("ЕЗРЗ 3.2")].geometry.union_all()
        )
        if inter.area > 1:
            has_overlap = True
    if has_overlap:
        handles_c.append(area("Пересечение высотных зон", "#f9edaa", "#773b1c", "xxx"))
    if regimes.zone_kind.eq("landscape").any():
        handles_c.append(area("Охраняемый ландшафт", "none", OZ, "///"))
    handles_c.append(line("Историческое поселение", SET))
    add_north_inside(ax)
    add_scale_inside(ax, 500, ["0", "0,5", "1 км"])
    add_legend_inside(ax, handles_c)
    save_compact(fig, out / "36c_зоны_охраны_компакт.png")
    print("Готово:", out / "36a_поселение_компакт.png", out / "36b_окн_компакт.png", out / "36c_зоны_охраны_компакт.png")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--out", type=Path, default=MAPS)
    cli.add_argument("--cache", type=Path, default=CACHE)
    args = cli.parse_args()
    build_slide36_maps(args.out, args.cache)
