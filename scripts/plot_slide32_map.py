"""Компактная карта средневекового Пскова (4:3) для слайда 3.2."""
import argparse
from pathlib import Path

import geopandas as gpd
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from shapely.geometry import Point, Polygon

from .plot_pokrova_boundaries import MSK60
from .plot_presentation_maps import (
    CACHE,
    DATA,
    MAPS,
    ORANGE,
    PUR,
    SET,
    bounds,
    draw_set,
    load,
    series,
    settlement_shape,
    style,
)
from .plot_slide36_maps import (
    add_north_inside,
    add_scale_inside,
    fit_aspect,
    new_compact_map,
    save_compact,
)
from .presentation_maptools import TARGET_CRS, area, label, line


PALATY = [
    ("А", "Поганкины", 28.33764, 57.81139),
    ("Б", "Подзноева", 28.33689, 57.81095),
    ("В", "Приказная", 28.33016, 57.82018),
    ("Г", "Ямского", 28.34165, 57.82076),
    ("Д", "Трубинских", 28.33203, 57.82470),
    ("Е", "Печенко", 28.34867, 57.81971),
]


def build_slide32_map(out: Path = MAPS, cache: Path = CACHE):
    s = settlement_shape()
    churches = load(DATA / "unesco_components.geojson").sort_values("component_id").reset_index(drop=True)

    areas = pd.read_csv(DATA / "legal_source_vertices.csv", dtype={"download_id": str})
    vg = areas[areas.download_id.eq("0003")]
    krom = series(Polygon(zip(vg.y_east_m, vg.x_north_m)), MSK60)

    pal_gdf = gpd.GeoDataFrame(
        {"code": [p[0] for p in PALATY], "short": [p[1] for p in PALATY]},
        geometry=[Point(p[2], p[3]) for p in PALATY],
        crs=4326,
    ).to_crs(TARGET_CRS)

    # Экстент охватывает историческое поселение и Снетогорский монастырь, с запасом справа под легенду
    union_env = gpd.GeoSeries([s.iloc[0], churches.geometry.union_all().envelope], crs=TARGET_CRS)
    x0, y0, x1, y1 = bounds(union_env, 320)
    ext = fit_aspect(x0, y0, x1, y1, pad_right=0.34, pad_bottom=0.09)

    fig, ax = new_compact_map(ext, cache)
    draw_set(ax, s, False)
    style(krom, ax, facecolor=ORANGE, alpha=0.45, edgecolor=ORANGE, zorder=8)
    label(ax, krom.geometry.iloc[0].representative_point(), "Кром", (-24, 10), size=9.5, leader=True)

    # 10 храмов ЮНЕСКО (1–10)
    for idx, row in churches.iterrows():
        num = str(idx + 1)
        x, y = row.geometry.x, row.geometry.y
        ax.scatter(x, y, marker="o", s=115, c=PUR, edgecolors="white", linewidths=0.75, zorder=22)
        ax.text(x, y, num, ha="center", va="center", color="white", fontsize=6.2, fontweight="bold", zorder=23)

    # 6 палат XVII в. (А–Е)
    for _, row in pal_gdf.iterrows():
        x, y = row.geometry.x, row.geometry.y
        ax.scatter(x, y, marker="s", s=105, c="#B45309", edgecolors="white", linewidths=0.75, zorder=24)
        ax.text(x, y, row["code"], ha="center", va="center", color="white", fontsize=6.2, fontweight="bold", zorder=25)

    add_north_inside(ax)
    add_scale_inside(ax, 500, ["0", "0,5", "1 км"])

    handles = [
        area("Территория Крома", ORANGE),
        line("Историческое поселение", SET),
        Line2D([0], [0], marker="o", color="w", markerfacecolor=PUR, markersize=8.5, label="Храмы ЮНЕСКО (1–10):"),
        Patch(facecolor="none", edgecolor="none", label="1 Иоанна Предтечи · 2 Мирожский"),
        Patch(facecolor="none", edgecolor="none", label="3 Михаила Архангела · 4 Покрова"),
        Patch(facecolor="none", edgecolor="none", label="5 Козьмы и Дамиана · 6 Георгия"),
        Patch(facecolor="none", edgecolor="none", label="7 Богоявления · 8 Николы со Усохи"),
        Patch(facecolor="none", edgecolor="none", label="9 Василия на Горке · 10 Снетогорский"),
        Line2D([0], [0], marker="s", color="w", markerfacecolor="#B45309", markersize=8.0, label="Палаты XVII в. (А–Е):"),
        Patch(facecolor="none", edgecolor="none", label="А Поганкины · Б Подзноева · В Приказная"),
        Patch(facecolor="none", edgecolor="none", label="Г Ямского · Д Трубинских · Е Печенко"),
    ]
    leg = ax.legend(
        handles=handles,
        title="Условные обозначения",
        loc="lower right",
        bbox_to_anchor=(0.985, 0.018),
        frameon=True,
        facecolor="white",
        framealpha=0.94,
        edgecolor="#CBD5E1",
        fontsize=7.3,
        title_fontsize=8.5,
        handlelength=1.4,
        handletextpad=0.45,
        labelspacing=0.22,
        borderpad=0.45,
    )
    leg.set_zorder(42)
    leg.get_title().set_fontweight("bold")
    leg.get_title().set_color("#1A3A47")
    for text in leg.get_texts():
        text.set_color("#1F2933")

    out_path = out / "32_город_крепость_компакт.png"
    save_compact(fig, out_path)
    print("Готово:", out_path)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--out", type=Path, default=MAPS)
    cli.add_argument("--cache", type=Path, default=CACHE)
    args = cli.parse_args()
    build_slide32_map(args.out, args.cache)
