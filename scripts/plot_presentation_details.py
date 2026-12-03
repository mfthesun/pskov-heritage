"""Детали для презентации Пскова. Запуск: python -m scripts.plot_presentation_details."""
import argparse
import os
from pathlib import Path

import geopandas as gpd
from shapely.geometry import box

from .plot_presentation_maps import (
    CACHE, DATA, MAPS, PSKOKN, PUR, RED, SET, TARGET_CRS,
    bounds, draw_city_regimes, draw_set, load, obj_points,
    pts, series, settlement_shape, style,
)
from .presentation_maptools import add_base, finish_map, label, line, marker, new_map

# EPSG:32635. A broad enough cut keeps context and meets the native z16 pixel floor.
CENTER = (577850, 6407430, 580695, 6410275)
NORTH = (577920, 6408920, 580420, 6411420)
SOUTH = (577785, 6406710, 580285, 6409210)
SET_LINE = "Граница исторического поселения"
NAMES = {
    "601420272420056": "Троицкий собор",
    "601410272420016": "Приказная палата",
    "611210001500006": "Поганкины палаты",
    "601520271640006": "Косьмы и Дамиана с Примостья",
    "601510265670056": "Покровская башня",
    "601510265670026": "Гремячая башня",
    "601510243080006": "Георгия со Взвоза",
    "611210001650006": "Собор Иоанна Предтечи",
    "601510242220006": "Успения с Пароменья",
    "611320010640016": "Мирожский монастырь",
}

def frame(extent,cache):
    f,a=new_map(extent)
    add_base(a,cache,native_tiles=True)
    return f,a

def local(frame_data,extent):
    return frame_data[frame_data.geometry.intersects(box(*extent))]

def landmarks(a,obj,offsets):
    for number,offset in offsets.items():
        p=obj.loc[obj.registry_number.eq(number),"geometry"].item()
        assert a.get_xlim()[0]<p.x<a.get_xlim()[1] and a.get_ylim()[0]<p.y<a.get_ylim()[1]
        label(a,p,NAMES[number],offset,size=11,leader=True)

def build_details(out=MAPS,cache=CACHE):
    out.mkdir(parents=True,exist_ok=True)
    obj=load(DATA/"city_heritage_points.geojson")
    z=load(DATA/"city_protection_zones.geojson")
    s=settlement_shape()
    print("11 · ОКН в центре",flush=True)
    f,a=frame(CENTER,cache)
    draw_set(a,s,False)
    in_frame=local(obj,CENTER)
    assert set(in_frame.status)=={"federal","regional","identified"}
    handles=obj_points(a,in_frame,1.15)
    landmarks(a,in_frame,{
        "601420272420056":(-13,15),
        "611210001500006":(13,-7),
        "601510265670056":(14,-16),
        "611320010640016":(-12,-13),
    })
    finish_map(f,a,[*handles,line(SET_LINE,SET)],out/"11_окн_исторический_центр.png")

    print("12 · Кремль и Запсковье",flush=True)
    f,a=frame(NORTH,cache)
    draw_set(a,s,False)
    handles=draw_city_regimes(a,local(z,NORTH))
    landmarks(a,obj,{"601420272420056":(12,-18),
                     "601520271640006":(-14,28),
                     "611210001650006":(10,26),
                     "601510242220006":(-14,-10),
                     "601510265670026":(-11,16)})
    finish_map(f,a,[*handles,line(SET_LINE,SET)],out/"12_кремль_и_запсковье.png")

    print("13 · Мирожский монастырь и Покровский угол",flush=True)
    f,a=frame(SOUTH,cache)
    draw_set(a,s,False)
    handles=draw_city_regimes(a,local(z,SOUTH))
    landmarks(a,obj,{"611320010640016":(-26,16),
                     "601510243080006":(24,18),
                     "601510265670056":(24,-11)})
    finish_map(f,a,[*handles,line(SET_LINE,SET)],out/"13_мирожский_и_покровский.png")

    print("14 · Псков, Изборск, Печоры",flush=True)
    pskokn=Path(os.environ.get("PSKOKN_DIR",PSKOKN))
    pbf=pskokn/"данные и материалы"/"pskov_oblast.pbf"
    ids=["27025689","297521319","706163973"]
    town=gpd.read_file(pbf,layer="points",where="osm_id IN ("+",".join(f"'{k}'" for k in ids)+")")
    town=town.set_index("osm_id").to_crs(TARGET_CRS)
    assert set(town.index)==set(ids)
    routes=load(DATA/"regional_road_routes.geojson")
    route_detail=routes[routes.to_name.isin(["Изборск","Печоры"])]
    xy=bounds(gpd.GeoSeries([town.geometry.union_all(),route_detail.geometry.union_all()],crs=TARGET_CRS),3400)
    f,a=frame(xy,cache)
    style(series(route_detail.geometry.union_all()),a,color=PUR,linewidth=2.2,zorder=11)
    pts(a,town.drop(index="27025689"),PUR,'o',82)
    pts(a,town.loc[["27025689"]],RED,'D',112)
    length=route_detail.set_index("to_name").distance_km
    for ident,name,offset in zip(ids,["Псков","Изборск","Печоры"],[(6,14),(-6,-18),(8,14)]):
        text=name if name=="Псков" else f"{name} · {length.loc[name]:.1f} км".replace(".",",")
        label(a,town.loc[ident].geometry,text,offset,size=12)
    finish_map(f,a,[marker("Псков",RED,'D'),marker("Населённый пункт",PUR),
                    line("Автомобильный маршрут",PUR)],out/"14_псков_изборск_печоры.png")

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--out",type=Path,default=MAPS)
    cli.add_argument("--cache",type=Path,default=CACHE)
    args=cli.parse_args()
    build_details(args.out,args.cache)
