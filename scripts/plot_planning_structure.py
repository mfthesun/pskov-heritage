"""Две карты планировочной структуры Пскова для презентации.

Из корня проекта: python -m scripts.plot_planning_structure.
Схема узлов качественная: не включает подсчёт поездок, рабочих мест или услуг.
Три фрагмента на второй карте показывают современные контуры, не возраст зданий.
"""
import argparse
import os
from pathlib import Path

import geopandas as gpd
from matplotlib.patches import Rectangle
from shapely import box

from .plot_presentation_maps import (
    CACHE, DATA, GP, area, bounds, label, line, marker,
    settlement_shape, style,
)
from .prepare_heritage import BLOCKSNET, PSKOKN, read_boundary
from .presentation_maptools import (
    CREDIT, DPI, FOOT, INK, SIZE, TARGET_CRS, add_base, finish_map, new_map,
)
from matplotlib import pyplot as plt

PRIMARY = "#864326"
SECONDARY = "#a57542"
STREET = "#667687"
RAIL = "#514270"
WATER = "#92c4d2"
FABRIC = "#566274"
ANCHOR = "#882939"
LOCAL = "#067166"
SETTLEMENT = "#1f657b"
BRIDGE = "#694887"
RIGA_IDS = {"85266966", "85266948", "85266961", "61677144"}
PALACE_ID = "611210001500006"
STATION_ID = "611310001490005"
OLGA_CENTER = (578611.158, 6409314.788)
WIDTH, HEIGHT = (600, 800)


def read(path, **kw):
    return gpd.read_file(path, **kw).to_crs(TARGET_CRS)


def panel_centres(registry, buildings):
    palace = registry.loc[PALACE_ID]
    group = buildings[buildings.osm_id.astype(str).isin(RIGA_IDS)]
    assert len(group) == 4, "Не найдены четыре проверенных контура на Рижском проспекте"
    c = group.geometry.centroid
    return (("Полонище", (palace.x, palace.y)),
            ("Ольгинская наб.", OLGA_CENTER),
            ("Рижский пр.", (c.x.mean(), c.y.mean())))


def city_map(out, cache, pskokn, roads, water, rail, registry, centres):
    city = read_boundary(pskokn).to_crs(TARGET_CRS)
    sett = settlement_shape()
    f, a = new_map(bounds(city, 530))
    add_base(a, cache)
    shore = water[water.geom_type.isin(["Polygon", "MultiPolygon"])]
    style(shore, a, facecolor=WATER, linewidth=0, zorder=2)
    style(city.boundary, a, color="#7d8992", linewidth=.8, linestyle="--", zorder=2)
    style(sett, a, facecolor="#8ebcd0", alpha=.28, edgecolor="none", zorder=3)
    style(sett.boundary, a, color=SETTLEMENT, linewidth=1.6, zorder=4)
    prim = {"motorway", "trunk", "primary"}
    sec = {"secondary", "tertiary"}
    for types, color, width in [(sec, SECONDARY, 1.15), (prim, PRIMARY, 2.45)]:
        style(roads[roads.highway.isin(types | {i+"_link" for i in types})], a,
              color=color, linewidth=width, zorder=6)
    style(rail[rail.railway.eq("rail")], a, color=RAIL, linestyle=(0,(4,2)), linewidth=1.25, zorder=7)
    for name in ("Ольгинский мост", "мост имени 50-летия Октября", "Советский мост",
                 "мост Александра Невского", "Инженерный мост", "Кузнецкий мост"):
        piece = roads[roads.name.fillna("").str.casefold().eq(name.casefold())]
        assert len(piece), f"На осях улиц OSM не найден {name}"
        style(piece, a, color=BRIDGE, linewidth=3.0, zorder=9)
    churches = read(DATA/"unesco_components.geojson").set_index("component_id")
    # Кремль: точка внутри юридического полигона (выборка в карте 02).
    import pandas as pd
    from shapely import Polygon
    from .plot_pokrova_boundaries import MSK60
    vertices = pd.read_csv(DATA/"legal_source_vertices.csv", dtype={"download_id": str})
    kremlin = vertices[vertices.download_id.eq("0003")]
    k = gpd.GeoSeries([Polygon(zip(kremlin.y_east_m, kremlin.x_north_m))], crs=MSK60).to_crs(TARGET_CRS).iloc[0].representative_point()
    from shapely import Point
    points = [
        (k,"Кром",(0,19),ANCHOR,"*",195),
        (registry.loc[STATION_ID],"Вокзал",(-8,-8),RAIL,"s",95),
        (churches.loc["1523-007"].geometry,"Запсковье\nБогоявление",(14,11),LOCAL,"o",85),
        (Point(centres[2][1]),"Завеличье\nРижский пр.",(-8,10),LOCAL,"o",85),
        (registry.loc[PALACE_ID],"Полонище\nПоганкины палаты",(12,-4),LOCAL,"o",85),
    ]
    for p,n,offset,c,s,m in points:
        a.scatter(p.x,p.y,c=c,marker=s,s=m,edgecolor="white",linewidth=.9,zorder=22)
        label(a,p,n,offset,c,11.8,"bold",leader=True)
    finish_map(f,a,[
        marker("Историческое ядро",ANCHOR,"*",size=10),
        marker("Вокзал",RAIL,"s"),marker("Локальный ориентир",LOCAL),
        line("Основные дороги",PRIMARY),line("Дороги районного уровня",SECONDARY,width=1.4),
        line("Мосты (выборка)",BRIDGE),line("Железная дорога",RAIL,(0,(4,2)),1.5),
        area("Историческое поселение", "#c5dce7",SETTLEMENT),
        area("Водные поверхности", WATER),
        line("Граница городского округа","#7d8992","--",1.3),
    ],out/"18_каркас_и_узлы.png")


def morphology_map(out, cache, roads, water, buildings, registry, centres):
    f = plt.figure(figsize=SIZE, dpi=DPI, facecolor="none")
    # Equal-scale 600×800 m windows; only the inside of each geographic frame is opaque.
    x0s=(.025,.350,.675)
    panel_width=.300
    panel_height=panel_width * SIZE[0]/SIZE[1] * HEIGHT/WIDTH
    y0=.289
    local = {"motorway","trunk","primary","secondary","tertiary","residential",
             "living_street","service","unclassified","pedestrian"}
    road_geometry=roads[roads.highway.isin(local | {x+"_link" for x in local})]
    shore=water[water.geom_type.isin(["Polygon","MultiPolygon"])]
    for x0,(name,(xc,yc)) in zip(x0s,centres,strict=True):
        ax=f.add_axes((x0,y0,panel_width,panel_height),facecolor="none")
        ax.set_axis_off()
        ax.set_aspect("equal",adjustable="box")
        xlo,ylo,xhi,yhi=xc-WIDTH/2,yc-HEIGHT/2,xc+WIDTH/2,yc+HEIGHT/2
        ax.set_xlim(xlo,xhi)
        ax.set_ylim(ylo,yhi)
        ax.set_autoscale_on(False)
        add_base(ax,cache)
        frame=box(xlo,ylo,xhi,yhi)
        style(shore[shore.intersects(frame)],ax,facecolor=WATER,lw=0,zorder=2)
        style(road_geometry[road_geometry.intersects(frame)],ax,color=STREET,linewidth=.9,zorder=3)
        layer=buildings[buildings.intersects(frame)].copy()
        style(layer,ax,facecolor=FABRIC,edgecolor="none",zorder=4)
        if name == "Рижский пр.":
            style(layer[layer.osm_id.astype(str).isin(RIGA_IDS)],ax,facecolor=ANCHOR,
                  edgecolor="white",linewidth=.55,zorder=7)
        elif name == "Полонище":
            p=registry.loc[PALACE_ID]
            ax.scatter(p.x,p.y,c=ANCHOR,s=95,edgecolor="white",marker="D",linewidth=.8,zorder=8)
            label(ax,p,"Поганкины\nпалаты",(8,-10),ANCHOR,11,"bold",leader=True)
        else:
            style(roads[roads.name.fillna("").eq("Ольгинский мост")],ax,
                  color=BRIDGE,linewidth=2.2,zorder=7)
        f.text(x0+panel_width/2,y0+panel_height+.018,name,ha="center",va="bottom",
               color=INK,fontsize=15,weight="bold",path_effects=FOOT)
    lx,ly=.040,.095
    scale=200/WIDTH*panel_width
    for i in range(4):
        f.add_artist(Rectangle((lx+i*scale/4,ly),scale/4,.005,transform=f.transFigure,
                              facecolor=INK if i%2==0 else "white",edgecolor=INK,lw=.7))
    for pos,num in [(0,"0"),(.5,"100"),(1,"200 м")]:
        f.text(lx+pos*scale,ly+.012,num,ha="center",va="bottom",fontsize=12,color=INK,path_effects=FOOT)
    f.text(.945,.956,"С",ha="center",va="bottom",fontsize=15,weight="bold",color=INK,path_effects=FOOT)
    plt.gca().annotate("",xy=(.945,.950),xytext=(.945,.893),xycoords=f.transFigure,
                       annotation_clip=False,arrowprops=dict(arrowstyle="-|>",mutation_scale=17,lw=1.6,color=INK))
    legend=f.legend(handles=[area("Контур здания",FABRIC),area("Отмеченные корпуса",ANCHOR),
                             marker("Поганкины палаты",ANCHOR,"D"),
                             line("Улица / проезд",STREET,width=1.25),line("Ольгинский мост",BRIDGE),
                             area("Водная поверхность",WATER)],
                    title="Условные обозначения",title_fontsize=13,fontsize=12,ncols=2,frameon=False,
                    loc="lower right",bbox_to_anchor=(.975,.060),borderaxespad=0,alignment="left",labelcolor=INK)
    legend.get_title().set_weight("bold")
    legend.get_title().set_color(INK)
    for t in (*legend.get_texts(),legend.get_title()): t.set_path_effects(FOOT)
    f.canvas.draw()
    renderer=f.canvas.get_renderer()
    assert all(not legend.get_window_extent(renderer).overlaps(a.get_window_extent(renderer)) for a in f.axes)
    f.savefig(out/"19_морфология_застройки.png",dpi=DPI,facecolor="none",transparent=True,
              metadata={"Description": f"Современные контуры, не датировка. Подложка: {CREDIT}"})
    plt.close(f)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=Path("maps"))
    parser.add_argument("--cache",type=Path,default=CACHE)
    parser.add_argument("--blocksnet",type=Path,default=Path(os.environ.get("BLOCKSNET_DIR",BLOCKSNET)))
    parser.add_argument("--pskokn",type=Path,default=Path(os.environ.get("PSKOKN_DIR",PSKOKN)))
    opts=parser.parse_args()
    opts.out.mkdir(exist_ok=True,parents=True)
    osm=opts.blocksnet/"data"/"osm"
    roads,water,rail,bld=(read(osm/f"{name}.geojson") for name in ("roads","water","railways","buildings"))
    registry=read(GP,layer="egrokn_points_city").set_index("registry_number").geometry
    centres=panel_centres(registry,bld)
    city_map(opts.out,opts.cache,opts.pskokn,roads,water,rail,registry,centres)
    morphology_map(opts.out,opts.cache,roads,water,bld,registry,centres)


if __name__=="__main__":
    main()
