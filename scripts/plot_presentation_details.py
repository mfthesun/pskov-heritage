"""Детали для презентации Пскова. Запуск: python -m scripts.plot_presentation_details."""
import argparse
import os
from pathlib import Path

import geopandas as gpd
import matplotlib.colors as mc
from shapely.geometry import box

from .plot_presentation_maps import (
    CACHE, DATA, MAPS, PSKOKN, PUR, RED, SET, TARGET_CRS,
    bounds, draw_982_overlap, draw_city_regimes, draw_set, load, obj_points,
    pts, series, settlement_shape, style,
)
from .presentation_maptools import add_base, area, finish_map, label, line, marker, new_map

# EPSG:32635. A broad enough cut keeps context and meets the native z16 pixel floor.
CENTER = (577850, 6407430, 580695, 6410275)
NORTH = (577920, 6408920, 580420, 6411420)
SOUTH = (577785, 6406710, 580285, 6409210)
POLONISCHE = (578635, 6407590, 581135, 6410090)
ZAPSKOVIE = (578010, 6408850, 580510, 6411350)
WEST = (576490, 6408615, 578990, 6411115)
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
    sov=z[z.act.fillna("").str.endswith("№ 1126")]
    label(a,sov.geometry.union_all().representative_point(),"Советская, 118",(-7,-8),size=10,leader=True)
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

    print("15 · Улицы Воровского и Кузнецкая",flush=True)
    regional_sheet(out/"15_воровского_и_кузнецкая.png",POLONISCHE,s,z,obj,"982",cache,
                   {"611210001500006":(-7,12),"601410272420016":(10,12)})
    print("16 · Запсковье",flush=True)
    regional_sheet(out/"16_запсковье_923.png",ZAPSKOVIE,s,z,obj,"923",cache,
                   {"601420272420056":(12,-16),"601520271640006":(13,-6)})
    print("17 · Мироносицкое кладбище",flush=True)
    f,a=frame(WEST,cache)
    draw_set(a,s,False)
    west=z[z.act.fillna("").str.endswith("№ 1141")]
    handles=draw_city_regimes(a,west)
    west_ref=west[west.zone_code.eq("ЕЗРЗ 2.2")].geometry.union_all().representative_point()
    label(a,west_ref,"Мироносицкое кладбище",(-12,17),size=11,leader=True)
    finish_map(f,a,[*handles,line(SET_LINE,SET)],out/"17_мироносицкое_кладбище.png")


def regional_sheet(path,extent,settlement,zones,objects,act,cache,offsets):
    f,a=frame(extent,cache)
    draw_set(a,settlement,False)
    selected=zones[zones.act.fillna("").str.endswith(f"№ {act}")]
    assert len(selected) and (selected.display=="polygon").all()
    assert box(*extent).covers(selected.geometry.union_all())
    colors={"923":{"ЕЗРЗ-1":"#a65325","ЕЗРЗ-2":"#19696b","ЕЗРЗ-3":"#334e9c"},
            "982":{"ЕЗРЗ-1":"#8e2c32","ЕЗРЗ-2":"#b46629","ЕЗРЗ-3":"#7f4990","ЕЗРЗ-4":"#19696b","ЕЗРЗ-5":"#334e9c"}}[act]
    handles=[]
    for code,q in selected.groupby("zone_code",sort=True):
        color=colors[code]
        style(q,a,facecolor=color,edgecolor=color,alpha=.34,linewidth=1,zorder=7)
        style(q.boundary,a,color=color,linewidth=1.15,zorder=8)
        row=q.iloc[0]
        if row.capital_construction=="regulated":
            text=f"{code} · до {row.max_height_m:g} м"
        elif row.capital_construction=="prohibited_except_regeneration":
            text=f"{code} · только восстановление среды"
        else:
            text=f"{code} · новое капстроительство запрещено"
        handles.append(area(text,(*mc.to_rgb(color),.34),color))
    if act == "982":
        overlap = draw_982_overlap(a, selected)
        if overlap is not None:
            handles.append(overlap)
    landmarks(a,objects,offsets)
    finish_map(f,a,[*handles,line(SET_LINE,SET)],path)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--out",type=Path,default=MAPS)
    cli.add_argument("--cache",type=Path,default=CACHE)
    args=cli.parse_args()
    build_details(args.out,args.cache)
