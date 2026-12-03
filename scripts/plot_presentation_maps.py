
"""Карты для слайдов Пскова. Запуск из корня: python -m scripts.plot_presentation_maps."""
import argparse
import os
from pathlib import Path
import matplotlib.colors as mc
import matplotlib.patheffects as pe
import geopandas as gpd
import pandas as pd
from matplotlib.path import Path as PlotPath
from matplotlib.patches import PathPatch
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.polygon import orient

from .presentation_maptools import (TARGET_CRS, TEXTHALO, add_base, area, finish_map,
                                    label, line, marker, new_map)
from .plot_heritage import PLACES
from .plot_pokrova_boundaries import MSK60, read_boundaries
from .prepare_heritage import PSKOKN, read_boundary

DATA=Path("data/processed")
MAPS=Path("maps")
CACHE=Path("tmp/esri-presentation")
GP=DATA/"heritage.gpkg"
SET="#027961"; SETF="#a4d5ba"
CITY="#567181"; PUR="#553285"; ORANGE="#ab4b1b"; WALK="#00765f"; BLUE="#125775"
RED="#892e49"; DASH="#626e7c"; CYAN="#196563"
ZER="#157e80"; OZ="#9a321c"; SPECIAL="#a3691b"; LANDSCAPE="#5e7723"
KINDS={
    "special":(SPECIAL,"ЕОЗ · единая охранная зона"),
    "protection":(OZ,"ОЗ, ЕОЗ · охранная зона"),
    "no_building":(OZ,"Зона с запретом строительства"),
    "regulation":(ZER,"ЗРЗ, ЕЗРЗ · регулирование застройки"),
    "landscape":(LANDSCAPE,"ЗОЛ, ЕЗОЛ · охраняемый ландшафт"),
    "legacy":(DASH,"Контур из исходного ГИС-слоя"),
}
STAT={
    "federal":("#55278a","D","ОКН федерального значения",True,29),
    "regional":("#155b81","o","ОКН регионального значения",True,20),
    "identified":("#a83c1e","^","Выявленный объект (ВОКН)",True,40),
    "unclassified":("#565b62","s","Иная категория в источнике",False,30),
}
def load(path):
    frame=gpd.read_file(path)
    assert frame.crs is not None, path
    return frame.to_crs(TARGET_CRS)
def series(g,crs=TARGET_CRS):
    return gpd.GeoSeries([g],crs=crs).to_crs(TARGET_CRS)
def bounds(one,p=0):
    x0,y0,x1,y1=one.total_bounds
    return x0-p,y0-p,x1+p,y1+p
def style(g,ax,**kw):
    if len(g):
        g.plot(ax=ax,**kw)
def pts(ax,g,color,shape,size,z=12,filled=True):
    if len(g):
        ax.scatter(g.geometry.x,g.geometry.y,marker=shape,s=size,c=color if filled else 'none',
                   edgecolors='white' if filled else color,linewidths=.65,zorder=z)
def halo_line(ax,g,color,width,ls='-',z=11):
    for geom in g.geometry:
        parts=geom.geoms if geom.geom_type=='MultiLineString' else [geom]
        for geo in parts:
            ax.plot(*geo.xy,color=color,linewidth=width,linestyle=ls,
                    path_effects=[pe.Stroke(linewidth=width+1.5,foreground="white",alpha=.85),pe.Normal()],
                    solid_capstyle='round',zorder=z)
def page(key,title,sub,extent,cache):
    f,a=new_map(key,title,sub,extent)
    add_base(a,cache)
    return f,a
def label_set(ax, features, names, size=13):
    for key,(title,offset) in names.items():
        labels=features.loc[features.index.astype(str)==str(key)]
        if len(labels):
            label(ax,labels.geometry.iloc[0],title,offset,size=size)
def settlement_shape():
    v=pd.read_csv(DATA/"settlement_564_msk60.csv")
    poly=Polygon(zip(v.y_east_m,v.x_north_m))
    assert poly.is_valid and round(poly.area)==6994877
    return series(poly,MSK60)
def draw_set(ax,s,shade=True,z=4):
    if shade:style(s,ax,color=SETF,alpha=.25,edgecolor='none',zorder=z)
    style(s.boundary,ax,color=SET,linewidth=2.5,zorder=z+1)
def draw_bounds(ax,city):
    style(city.boundary,ax,color=CITY,linewidth=1.55,linestyle=(0,(5,3)),zorder=3)
def settlement_handle():
    return area("Историческое поселение",SETF,SET)
def city_handle():
    return line("Граница городского округа",CITY,(0,(5,3)),1.6)
def zones_group(z):
    official=z[z.evidence.ne("legacy_unverified")].copy()
    if not len(official): return official
    cols=[x for x in ("act_number","legal_act","act","source_url") if x in official]
    field=next((x for x in cols if official[x].nunique(dropna=True)>1),cols[0] if cols else "evidence")
    groups=[]
    for _,grp in official.groupby(field,dropna=False):
        geom=grp.geometry.union_all().representative_point()
        groups.append(geom)
    return gpd.GeoDataFrame(geometry=groups,crs=TARGET_CRS)
def obj_points(ax,obj,factor=1):
    handles=[]
    for st in ("regional","unclassified","identified","federal"):
        color,shape,title,filled,size=STAT[st]
        q=obj[obj.status.eq(st)]
        pts(ax,q,color,shape,size*factor,12+(st=="identified")*2+(st=="federal")*3,filled)
    for st in STAT:
        color,shape,title,filled,size=STAT[st]
        n=int(obj.status.eq(st).sum())
        if n or st=="identified":
            handles.append(marker(f"{title} · {n}",color,shape,filled))
    return handles
def group_regions(ax,z,show_legacy=True,include_codes=False):
    handles=[]
    for k in ['legacy','landscape','regulation','special','protection','no_building']:
        p=z[z.zone_kind.eq(k)]
        if not len(p) or (k=='legacy' and not show_legacy): continue
        color,title=KINDS[k]
        shapes=p[p.geom_type.isin(['Polygon','MultiPolygon'])]
        lines=p[~p.geom_type.isin(['Polygon','MultiPolygon'])]
        if k=='legacy':
            style(shapes.boundary,ax,color=color,linewidth=1.05,linestyle='--',zorder=3)
            style(lines,ax,color=color,linewidth=1.0,linestyle='--',zorder=3)
            handles.append(line(title,color,'--',1.25))
        else:
            style(shapes,ax,facecolor=color,edgecolor=color,alpha=.33,linewidth=.9,zorder=6)
            style(shapes.boundary,ax,color=color,linewidth=1.0,zorder=7)
            style(lines,ax,color=color,linewidth=1.5,linestyle='--',zorder=7)
            handles.append(area(title,(*mc.to_rgb(color),.34),color))
        if include_codes and k!='legacy':
            for j,row in enumerate(p.itertuples()):
                if row.zone_code:
                    geom=row.geometry.representative_point()
                    label(ax,geom,row.zone_code,(-8,j%3*7-7),size=10,leader=True)
    return handles

def build_maps(out=MAPS,cache=CACHE):
    out.mkdir(parents=True,exist_ok=True)
    pskokn=Path(os.environ.get("PSKOKN_DIR",PSKOKN))
    pbf=pskokn/"данные и материалы"/"pskov_oblast.pbf"
    city=read_boundary(pskokn).to_crs(TARGET_CRS)
    city_extent=bounds(city,530)
    s=settlement_shape()
    zones=load(DATA/"city_protection_zones.geojson")
    obj=load(DATA/"city_heritage_points.geojson")
    print("ОКН:",obj.status.value_counts().to_dict(),flush=True)
    unsupported=set(obj.status)-set(STAT)
    assert not unsupported,unsupported
    routes=load(DATA/"regional_road_routes.geojson")
    assert len(routes)==5 and routes.geometry.is_valid.all()
    churches=load(DATA/"unesco_components.geojson")
    assert len(churches)==10
    church=churches.loc[churches.component_id.eq('1523-004')].geometry.iloc[0]
    place=gpd.read_file(pbf,layer="points",where="osm_id IN ("+",".join(f"'{k}'" for k in PLACES)+")").set_index("osm_id").to_crs(TARGET_CRS)
    assert len(place)==len(PLACES)
    oblast=gpd.read_file(pskokn/"pskov_okrugs.gpkg",layer="oblast_boundary").to_crs(TARGET_CRS)
    # 01: road paths are OSM network geometries. No visible connectors to snapped vertices.
    f,a=page("01","Псков и наследие области","Современные автомобильные маршруты из Пскова",bounds(oblast,8500),cache)
    style(oblast.boundary,a,color=CITY,linewidth=1.2,zorder=5)
    halo_line(a,routes,PUR,2.4)
    pts(a,place.drop(index=['27025689']),PUR,'o',60)
    pts(a,place.loc[['27025689']],RED,'D',95)
    label_set(a,place,{k:(v[0],v[1]) for k,v in PLACES.items()},13)
    distances={k:round(v) for k,v in zip(routes.to_name,routes.distance_km)}
    order=["Изборск","Печоры","Самолва","Пушкинские Горы","Великие Луки"]
    note="Длина пути из Пскова:\n"+'\n'.join(f"{n}: {distances[n]} км" for n in order)
    finish_map(f,a,[marker("Псков",RED,'D'),marker("Населённый пункт",PUR),
                    line("Маршрут по дорогам OSM",PUR),line("Граница области",CITY)],
               note,"Маршруты: сеть OpenStreetMap, 17.06.2026 • граница: рабочий слой проекта",out/"01_связи_области.png")
    # 02: urban heritage evidence and morphologies.
    registry=gpd.read_file(GP,layer='egrokn_points_city').to_crs(TARGET_CRS).set_index("registry_number")
    palace,tower,station=[registry.geometry.loc[k] for k in ["611210001500006","601510265670056","611310001490005"]]
    areas=pd.read_csv(DATA/"legal_source_vertices.csv",dtype={"download_id":str})
    pieces={}
    for key in ["0003","0001"]:
        vg=areas[areas.download_id.eq(key)]
        piece=Polygon(zip(vg.y_east_m,vg.x_north_m))
        assert piece.is_valid
        pieces[key]=series(piece,MSK60)
    extent=gpd.GeoSeries([s.iloc[0],station,palace,churches.geometry.union_all().envelope],crs=TARGET_CRS)
    f,a=page("02","Исторические слои Пскова","Крепостное ядро, храмы, торговые кварталы и железнодорожный узел",bounds(extent,420),cache)
    draw_set(a,s,False)
    style(pieces['0003'],a,facecolor=ORANGE,alpha=.45,edgecolor=ORANGE,zorder=8)
    pts(a,churches,PUR,'o',92)
    for geom,nam,off,color,shape in [(palace,"Поганкины палаты",(7,-10),ORANGE,'s'),(station,"Вокзал",(-9,6),BLUE,'D')]:
        pts(a,series(geom),color,shape,85)
        label(a,geom,nam,off,color,size=13)
    for k,nam,off in [('1523-004','Покровский угол',(-9,-12)),('1523-002','Мирожский монастырь',(-7,-8))]:
        q=churches[churches.component_id.eq(k)]
        if len(q):label(a,q.geometry.iloc[0],nam,off,size=11,leader=True)
    label(a,pieces['0003'].geometry.iloc[0].representative_point(),'Кром',(8,24),size=13,leader=True)
    finish_map(f,a,[marker("Компонент ЮНЕСКО",PUR),area("Территория Кремля",ORANGE),
                    marker("Поганкины палаты",ORANGE,'s'),marker("Железнодорожный вокзал",BLUE,'D'),
                    line("Граница поселения",SET)],
               "От речного ядра к Полонищу и вокзалу.\nМасштаб города, без привязки к отдельным дворам.",
               "Источники: ЮНЕСКО № 1523 • ЕГРОКН • приказы об охране",out/"02_исторические_слои.png")
    # 03: exact geometry of surveyed pedestrian approach; distinct from viewpoints protected by law.
    sites=load(MAPS/"03_точки_фломастер_плана.geojson")
    walk=load(DATA/"pokrova_walk.geojson")
    assert len(sites)==2 and len(walk)==1
    f,a=page("03","Покровский угол и набережная","Пешеходный подход к церкви, башне и берегу Великой",bounds(walk,215),cache)
    halo_line(a,walk,WALK,3.8)
    pts(a,sites,WALK,'^',135,15)
    pts(a,series(church),PUR,'o',85)
    pts(a,series(tower),ORANGE,'s',83)
    for row in sites.itertuples():label(a,row.geometry,row.scenario_id,(-9,-10),WALK,15,'bold')
    label(a,church,"Церковь Покрова\nот Пролома",(9,13),size=13,leader=True)
    label(a,tower,"Покровская башня",(-7,-12),size=13,leader=True)
    finish_map(f,a,[line(f"Путь S1–S2 · {round(walk.length.iloc[0])} м",WALK),
                    marker("Точка обследования",WALK,'^'),
                    marker("Церковь · ЮНЕСКО",PUR),marker("Покровская башня",ORANGE,'s')],
               "S1 — подход с ул. Свердлова.\nS2 — остановка на набережной.\nПроходимость проверяется на месте.",
               "Источники: OpenStreetMap, 17.06.2026 • ЮНЕСКО • ЕГРОКН",out/"03_покровский_угол.png")
    # 04: all exact code labels for the Pokrovsky ensemble, with original invalid contour intact.
    parts={k:series(g,MSK60) for k,g in read_boundaries().items()}
    terr=parts["TERR"]
    chart=gpd.GeoSeries([v.iloc[0].envelope for v in parts.values()],crs=TARGET_CRS)
    f,a=page("04","Охранные границы Покровского угла","Церковь Покрова от Пролома и Покровская башня · приказ № 1542",bounds(chart,130),cache)
    offs={'EOZ-1':(-13,10),'EOZ-2':(17,7),'EZRZ-1':(-18,10),'EZRZ-2':(-20,-14),
          'EZRZ-3':(15,9),'EZRZ-4':(15,-13),'EZRZ-5':(-22,2)}
    regimes=zones[zones.subject.eq('Покровский угол')].set_index('zone_code')
    for k,v in parts.items():
        if k=="TERR":continue
        txt=k.replace('EOZ','ЕОЗ').replace('EZRZ','ЕЗРЗ')
        regime=regimes.loc[txt]
        ban=regime.capital_construction.startswith('prohibited')
        color=OZ if ban else ZER
        shape=v.geometry.iloc[0]
        if not shape.is_valid:
            style(v.boundary,a,color=ZER,linewidth=2.0,linestyle='--',zorder=14)
            point=shape.boundary.representative_point()
        else:
            style(v,a,color=(*mc.to_rgb(color),.32),edgecolor=color,linewidth=1.2,zorder=6)
            point=shape.representative_point()
        label(a,point,txt,offs.get(k,(6,6)),color,12,'bold',leader=True)
    style(terr,a,facecolor='none',edgecolor=RED,linewidth=2.0,hatch='///',zorder=18)
    pts(a,sites,WALK,'^',100,21)
    for row in sites.itertuples():label(a,row.geometry,row.scenario_id,(8,-8),WALK,11,'bold')
    finish_map(f,a,[area("Новое капстроительство запрещено*",(*mc.to_rgb(OZ),.34),OZ),
                    area("Капстроительство по регламенту",(*mc.to_rgb(ZER),.34),ZER),
                    area("Территория церкви","none",RED,'///'),
                    line("ЕЗРЗ-3 · контур без заливки",ZER,'--'),marker("Точка обследования",WALK,'^')],
               "* Для ЕОЗ есть исключение по регенерации.\nЕЗРЗ-1/3/4: высоты по акту 8/11/14 м.\nТочный режим проверяется по акту.",
               "Источники: приказ Минкультуры № 1542 (2024) • приказ № 879 с изменением № 304",out/"04_охранные_границы.png")
    # 05: settlement bounds (separate from OКН territory and protection zones).
    f,a=page("05","Историческое поселение Псков","Граница территории и примеры территорий ОКН",bounds(s,380),cache)
    draw_set(a,s)
    for k,name,off in [('0003','Кремль',(8,12)),('0001','Вознесенский монастырь',(-8,-8))]:
        g=pieces[k];style(g,a,color=RED,alpha=.68,zorder=7)
        label(a,g.iloc[0].representative_point(),name,off,RED,13,leader=True)
    finish_map(f,a,[settlement_handle(),area("Территория ансамбля ОКН",RED)],
               "Историческое поселение регионального значения.\nГраница по приложению 1 к приказу № 564.",
               "Источники: приказ № 564 от 28.12.2016; координатные таблицы территорий ансамблей",out/"05_историческое_поселение.png")
    # 06: independently readable category map, including the separate identified list.
    f,a=page("06","Объекты культурного наследия Пскова","Федеральное и региональное значение; выявленные объекты",city_extent,cache)
    draw_bounds(a,city);draw_set(a,s,False)
    h=obj_points(a,obj,1.35)
    finish_map(f,a,[*h,line("Граница поселения",SET),city_handle()],
               "Точки не показывают границы территорий памятников.\nПодписано только различие категорий.",
               "Источники: федеральная выгрузка ЕГРОКН, 30.11.2026 • региональные документы по ВОКН • OSM",out/"06_егрокн_ноябрь.png")
    # 07: only known set representative marks, not the zone extents.
    zgroups=zones_group(zones)
    f,a=page("07","Наследие Пскова: обзор","Городской округ · поселение · объекты и комплекты зон",city_extent,cache)
    draw_bounds(a,city);draw_set(a,s)
    h=obj_points(a,obj,.85)
    pts(a,zgroups,RED,'s',110,19,False)
    finish_map(f,a,[settlement_handle(),*h,marker("Комплект границ зоны охраны",RED,'s',False),city_handle()],
               "Квадрат отмечает комплект границ зон охраны. Контуры и режимы см. на картах 08 и 10.",
               "Источники: приказ № 564 • ЕГРОКН и региональные акты • документированные зоны",out/"07_обзор_наследия.png")
    # 08: same municipality extent as the inventory and overview maps.
    f,a=page("08","Зоны охраны Пскова","Охват всего города · границы по найденным актам",city_extent,cache)
    draw_bounds(a,city);draw_set(a,s,False)
    hz=draw_city_regimes(a,zones)
    finish_map(f,a,[*hz,line("Граница поселения",SET),city_handle()],
               "Контуры по актам не образуют полный перечень. Карта 10: детали.\n\n*Исключения по акту.",
               "Акты № 1540–1542, 1548 и 92 • серый пунктир: рабочий слой проекта",out/"08_зоны_охраны.png")
    # Central detail is enlarged without changing the citywide locator.
    central_reference=zones[~zones.act.fillna("").str.contains("1540|1548")]
    center=bounds(gpd.GeoSeries([s.iloc[0],central_reference.geometry.union_all().envelope],crs=TARGET_CRS),390)
    f,a=page("10","Зоны охраны в центре Пскова","Сравнение режимов нового капитального строительства",center,cache)
    zx,zy,zx1,zy1=zones.total_bounds
    assert a.get_xlim()[0]<=zx<=zx1<=a.get_xlim()[1] and a.get_ylim()[0]<=zy<=zy1<=a.get_ylim()[1]
    draw_set(a,s,False)
    hz=draw_city_regimes(a,zones)
    for subject, name, offset in (
        ("Троицкий собор и Приказная палата", "Кремль", (12,12)),
        ("Мирожский монастырь", "Мирожский монастырь", (-12,-14)),
        ("Покровский угол", "Покровский угол", (13,-11)),
        ("Церковь Косьмы и Дамиана с Примостья", "Косьмы и Дамиана", (14,9)),
        ("Дом жилой, Рижский проспект, 7", "Рижский пр., 7", (-12,-9)),
    ):
        group=zones[zones.subject.eq(subject)]
        anchor=group.geometry.union_all().representative_point()
        label(a,anchor,name,offset,size=10.4,leader=True)
    finish_map(f,a,[*hz,line("Граница поселения",SET)],
               "Кремль · № 1548\nЕЗРЗ-1–6; ЕЗОПЛ\n\nМирожский монастырь · № 1540\nЗРЗ-1–4; ЗОЛ-1, ЗОЛ-2\n\nПокровский угол · № 1542\nЕОЗ-1, ЕОЗ-2; ЕЗРЗ-1–5\n\nКосьмы и Дамиана · № 1541\nЗРЗ-1, ЗРЗ-2\n\nРижский пр., 7 · № 92\nЗРЗ-1, ЗРЗ-3.1, ЗРЗ-3.2, ЗРЗ-4\n\n*Исключения по акту.",
               "Акты № 1540–1542, 1548 и 92 • серый пунктир: рабочий слой проекта",out/"10_зоны_охраны_центр.png")
    # viewpoints are plotted below in their own specified style
    build_views(out,cache,s)
    print("Экспорт:",out,flush=True)


def draw_city_regimes(ax,zones):
    legacy=zones[zones.evidence.eq("legacy_unverified")]
    show=group_regions(ax,legacy)
    regimes=zones[zones.evidence.eq("act_table")]
    for mask,clr,title in [
        (regimes.capital_construction.eq("special_conditions"),SPECIAL,"Особые условия по акту"),
        (regimes.capital_construction.eq("regulated"),ZER,"Капстроительство по регламенту"),
        (regimes.capital_construction.str.startswith("prohibited"),OZ,"Новое капстроительство запрещено*"),
    ]:
        q=regimes[mask]
        closed=q[q.display.eq("polygon")]
        opened=q[q.display.ne("polygon")]
        style(closed,ax,facecolor=clr,alpha=.40,edgecolor=clr,linewidth=1.15,zorder=7)
        landscape=closed[closed.zone_kind.eq("landscape")]
        style(landscape,ax,facecolor="none",edgecolor=clr,hatch="///",linewidth=.45,zorder=8)
        style(closed.boundary,ax,color=clr,linewidth=1.1,zorder=8)
        style(opened,ax,color=clr,linewidth=1.5,linestyle=':',zorder=8)
        show.append(area(title,(*mc.to_rgb(clr),.48),clr))
    if len(regimes[regimes.display.ne("polygon")]):
        show.append(line("Контур без заливки",DASH,":",1.4))
    if regimes.zone_kind.eq("landscape").any():
        show.append(area("Охраняемый ландшафт","none",OZ,"///"))
    return show


def build_views(out,cache,s):
    v=load(DATA/"settlement_viewpoints.geojson")
    vv=v[v.feature_type.eq('direction')]
    pan=v[v.feature_type.eq('panorama')]
    origins=v[v.feature_type.eq('origin')]
    assert len(vv) and len(pan)
    zoom=gpd.GeoSeries([s.iloc[0],v.geometry.union_all().envelope],crs=TARGET_CRS)
    f,a=page("09","Охраняемые виды Пскова","Панорамы и визуальные раскрытия · приказ № 564, приложение 2",bounds(zoom,425),cache)
    draw_set(a,s,False)
    halo_line(a,pan,BLUE,3.8,z=10)
    halo_line(a,vv,PUR,2.4,ls=(0,(7,3)),z=11)
    pts(a,origins,PUR,'^',110,19)
    for row in vv.itertuples():
        geom=row.geometry
        end=geom.interpolate(.80,normalized=True)
        b=geom.interpolate(.76,normalized=True)
        a.annotate("",xy=(end.x,end.y),xytext=(b.x,b.y),
                   arrowprops=dict(arrowstyle='-|>',mutation_scale=18,lw=2,color=PUR),zorder=17)
    for row in pan.itertuples():
        i=int(row.id[-1])
        display="П"+str(i) if row.id.startswith("P") else row.id
        point=row.geometry.interpolate({1:.32,2:.59,3:.57}.get(i,.5),normalized=True)
        label(a,point,display,(-9,-12),BLUE,13,'bold',leader=True)
    for row in origins.itertuples():
        i=int(row.id[-1])
        display="В"+str(i) if row.id.startswith("V") else row.id
        label(a,row.geometry,display,(12,10 if i in (1,3) else -10),PUR,13,'bold')
    targets=vv.drop_duplicates(subset="target")
    for row in targets.itertuples():
        endpoint=row.geometry.interpolate(1,normalized=True)
        pts(a,series(endpoint),PUR,'o',53,19)
        label(a,endpoint,row.target,(9,8),PUR,10.5,leader=True)
    note="К Троицкому собору:\nВ1 Рижский проспект\nВ2 Коммунальная улица\nВ3 Гдовское шоссе\n\nВ4 мост 50-летия Октября к Мирожскому монастырю\n\nП1 правый берег Великой\nП2 левый берег Великой\nП3 долина Псковы"
    finish_map(f,a,[line("Речная панорама",BLUE,width=3.8),line("Направление вида",PUR,(0,(7,3))),
                    marker("Ориентир места наблюдения",PUR,'^'),marker("Объект, на который направлен вид",PUR),line("Граница поселения",SET)],
               note,"Источник: приказ № 564, приложение 2, раздел 6 • ориентиры: OpenStreetMap",out/"09_охраняемые_виды.png")

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--out",type=Path,default=MAPS)
    cli.add_argument("--cache",type=Path,default=CACHE)
    args=cli.parse_args()
    build_maps(args.out,args.cache)
