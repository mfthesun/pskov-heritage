"""Построение карт 20 (советский слой Пскова) и 21 (корреляция ПЗЗ и зон охраны)."""
from __future__ import annotations

import csv
import re
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle
from PIL import Image
from shapely.geometry import Point

from .maptools import TARGET_CRS
from .presentation_maptools import (
    DPI,
    FOOT,
    INK,
    SIZE,
    TEXTHALO,
    add_base,
    area,
    finish_map,
    label,
    line,
    marker,
    new_map,
)

ROOT = Path(__file__).resolve().parent.parent
MAPS = ROOT / "maps"
CACHE = ROOT / "data" / "raw" / "cache" / "esri"


def build_map_20_soviet() -> None:
    settlement = gpd.read_file(ROOT / "data" / "processed" / "heritage.gpkg", layer="settlements_city").to_crs(TARGET_CRS)

    pts_20_55 = []
    pts_60_89 = []
    with open(ROOT / "data" / "processed" / "egrokn_records.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("has_coordinates") != "True":
                continue
            in_city = r.get("in_city_intersects") == "True" or "псков" in (r.get("address") or "").lower()
            if not in_city:
                continue
            dt = r.get("dating_text") or ""
            nm = r.get("name") or ""
            yrs = [int(x) for x in re.findall(r"19[2-8]\d", dt + " " + nm)]
            if not yrs:
                continue
            lon, lat = float(r["longitude"]), float(r["latitude"])
            # Фильтр в пределах городской застройки
            if not (28.28 <= lon <= 28.40 and 57.79 <= lat <= 57.84):
                continue
            max_y = max(yrs)
            if 1920 <= max_y <= 1959:
                pts_20_55.append((lon, lat, nm))
            elif 1960 <= max_y <= 1989:
                pts_60_89.append((lon, lat, nm))

    gdf_20_55 = gpd.GeoDataFrame(
        {"name": [x[2] for x in pts_20_55]},
        geometry=[Point(x[0], x[1]) for x in pts_20_55],
        crs=4326,
    ).to_crs(TARGET_CRS)

    gdf_60_89 = gpd.GeoDataFrame(
        {"name": [x[2] for x in pts_60_89]},
        geometry=[Point(x[0], x[1]) for x in pts_60_89],
        crs=4326,
    ).to_crs(TARGET_CRS)

    # Знаковые общественные здания 1960–1980-х (без статуса ОКН)
    candidates = [
        ("Обл. библиотека (1962–1966)", 28.33288, 57.81629, (-12, -14)),
        ("ГКЦ (бывш. ДКС, 1961)", 28.34142, 57.80729, (12, -10)),
        ("БКЗ филармонии (1974–1977)", 28.33834, 57.81393, (12, 10)),
        ("Гостиница «Рижская» (1981)", 28.31054, 57.81891, (0, 18)),
    ]
    gdf_cand = gpd.GeoDataFrame(
        {"name": [c[0] for c in candidates], "offset": [c[3] for c in candidates]},
        geometry=[Point(c[1], c[2]) for c in candidates],
        crs=4326,
    ).to_crs(TARGET_CRS)

    # Квадратный охват: от Рижской и Братского кладбища на западе до центра и вокзала на востоке
    sb = settlement.total_bounds
    cx = (sb[0] + sb[2]) / 2 - 420
    cy = (sb[1] + sb[3]) / 2 + 120
    half = 2550
    bounds = (cx - half, cy - half, cx + half, cy + half)

    fig, ax = new_map(bounds)
    add_base(ax, CACHE, native_tiles=True)

    # Историческое поселение
    settlement.plot(ax=ax, facecolor="none", edgecolor="#00684a", linewidth=2.0, zorder=10)

    # ОКН 1920–1955
    gdf_20_55.plot(ax=ax, color="#1D4ED8", edgecolor="white", linewidth=0.8, markersize=60, zorder=18)

    # Мемориальные ОКН 1960–1989
    gdf_60_89.plot(ax=ax, color="#6D28D9", edgecolor="white", linewidth=0.8, marker="D", markersize=68, zorder=19)

    # Кандидаты совмода (без статуса ОКН)
    gdf_cand.plot(ax=ax, color="#C2410C", edgecolor="white", linewidth=1.0, marker="^", markersize=125, zorder=22)

    for _, row in gdf_cand.iterrows():
        off = row["offset"]
        ha = "center" if off[0] == 0 else ("right" if off[0] < 0 else "left")
        ax.annotate(
            row["name"],
            (row.geometry.x, row.geometry.y),
            xytext=off,
            textcoords="offset points",
            ha=ha,
            va="center",
            color="#7C2D12",
            weight="bold",
            fontsize=10.5,
            path_effects=TEXTHALO,
            arrowprops={"arrowstyle": "-", "color": "#7C2D12", "lw": 0.9},
            zorder=26,
        )

    handles = [
        line("Граница исторического поселения", "#00684a", width=2.0),
        marker(f"ОКН 1920–1959 гг. (здания и памятники, {len(gdf_20_55)})", "#1D4ED8", shape="o", size=8),
        marker(f"ОКН 1960–1989 гг. (только монументы, {len(gdf_60_89)})", "#6D28D9", shape="D", size=8),
        marker("Знаковые здания 1960–1980-х\n(без статуса ОКН)", "#C2410C", shape="^", size=9.5),
    ]
    finish_map(fig, ax, handles, MAPS / "20_советский_псков.png")
    print("Saved:", MAPS / "20_советский_псков.png")


def build_map_21_pzz_comparison() -> None:
    Image.MAX_IMAGE_PIXELS = None
    pzz_img = Image.open(ROOT / "tmp" / "drive-zones" / "pzz1_hires.png")
    pw, ph = pzz_img.size
    # Фрагмент ПЗЗ: центр, Завеличье, Запсковье
    pzz_crop = pzz_img.crop((int(pw * 0.21), int(ph * 0.29), int(pw * 0.55), int(ph * 0.63)))

    # Правая панель: приближенный квадратный фрагмент центра из карты 36c_зоны_охраны_компакт.png
    z_img = Image.open(MAPS / "36c_зоны_охраны_компакт.png")
    zw, zh = z_img.size
    z_crop = z_img.crop((int(zw * 0.21), int(zh * 0.24), int(zw * 0.66), int(zh * 0.84)))

    fig = plt.figure(figsize=SIZE, dpi=DPI, facecolor="none")

    # Две равные квадратные панели сверху, легенда снизу
    ax1 = fig.add_axes([0.02, 0.20, 0.46, 0.70])
    ax2 = fig.add_axes([0.52, 0.20, 0.46, 0.70])

    ax1.imshow(pzz_crop)
    ax1.set_axis_off()
    ax1.add_patch(Rectangle((0, 0), 1, 1, transform=ax1.transAxes, fill=False, edgecolor="#586773", linewidth=1))

    ax2.imshow(z_crop)
    ax2.set_axis_off()
    ax2.add_patch(Rectangle((0, 0), 1, 1, transform=ax2.transAxes, fill=False, edgecolor="#586773", linewidth=1))

    fig.text(0.25, 0.93, "ПЗЗ г. Пскова — территориальные зоны (ред. 2024)", ha="center", va="bottom",
             fontsize=14, weight="bold", color=INK, path_effects=FOOT)
    fig.text(0.75, 0.93, "Зоны охраны ОКН и историческое поселение", ha="center", va="bottom",
             fontsize=14, weight="bold", color=INK, path_effects=FOOT)

    # Аннотации ключевых зон на панели ПЗЗ (в относительных координатах ax1)
    ann_kw = dict(xycoords="axes fraction", fontsize=10.5, weight="bold", color="#111827",
                  path_effects=[pe.withStroke(linewidth=3.0, foreground="white")],
                  arrowprops=dict(arrowstyle="-|>", color="#111827", lw=1.1))
    ax1.annotate("Ж1 (9+ эт.)\nза границей поселения", xy=(0.30, 0.80), xytext=(0.04, 0.90), **ann_kw)
    ax1.annotate("ИЗ / Ж3(Ц) (до 4 эт.)\nвнутри поселения", xy=(0.45, 0.36), xytext=(0.56, 0.14), **ann_kw)
    ax1.annotate("Ж1 (9+ эт.)\nЗавеличье", xy=(0.14, 0.42), xytext=(0.03, 0.20), **ann_kw)

    # Нижняя сводная легенда (2 колонки)
    h_pzz = [
        area("ИЗ / Ж3(Ц) — историческая и малоэтажная (до 4 эт.)", "#E6A85C", edge="#8B5A2B"),
        area("Ж1 — многоэтажная (9+ эт., вне поселения)", "#EF4444", edge="#991B1B"),
        area("ОД1 / ОД2 — общественно-деловые зоны", "#A855F7", edge="#6B21A8"),
    ]
    h_ohr = [
        line("Граница исторического поселения (Приказ № 564)", "#00684a", width=2.2),
        area("Запрет нового капстроительства (ООЗ / ЕОЗ)", "#C88E85", edge="#7E352B"),
        area("Капстроительство с ограничениями (ЗРЗ / ЕЗРЗ)", "#9DC6C5", edge="#265A5C"),
    ]
    leg1 = fig.legend(handles=h_pzz, title="Территориальные зоны ПЗЗ (слева)", title_fontsize=11.5,
                      fontsize=10.5, loc="lower left", bbox_to_anchor=(0.02, 0.02),
                      frameon=False, labelcolor=INK)
    leg1.get_title().set_fontweight("bold")
    leg2 = fig.legend(handles=h_ohr, title="Режимы охраны наследия (справа)", title_fontsize=11.5,
                      fontsize=10.5, loc="lower left", bbox_to_anchor=(0.52, 0.02),
                      frameon=False, labelcolor=INK)
    leg2.get_title().set_fontweight("bold")

    out_path = MAPS / "21_пзз_и_зоны_охраны.png"
    fig.savefig(out_path, dpi=DPI, facecolor="none", transparent=True,
                metadata={"Description": "ПЗЗ г. Пскова (Решение ПГД № 307) и зоны охраны ОКН"})
    plt.close(fig)
    print("Saved:", out_path)


if __name__ == "__main__":
    build_map_20_soviet()
    build_map_21_pzz_comparison()
