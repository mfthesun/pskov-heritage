
"""Единый презентационный макет: PNG RGBA 2400×1350, север сетки вверх."""
from hashlib import sha256
from pathlib import Path
import io
import json
import textwrap
from urllib.parse import urlencode
from urllib.request import urlopen

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle

from .maptools import TARGET_CRS, set_extent, scale_bar

DPI = 150
SIZE = (16, 9)
RECT = (0.03, 0.10, 0.684, 0.785)
INK = "#203142"
DIM = "#415466"
FOOT = [pe.withStroke(linewidth=2.6, foreground="#f5f8fb")]
TEXTHALO = [pe.withStroke(linewidth=2.4, foreground="white")]
ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer"
CREDIT = "Esri, HERE, Garmin, © OpenStreetMap contributors, and the GIS user community"

def wrap(s, n):
    return '\n'.join(textwrap.fill(line, n, break_long_words=False, break_on_hyphens=False) for line in s.split('\n'))

def new_map(number, title, subtitle, bounds):
    fig = plt.figure(figsize=SIZE, dpi=DPI, facecolor='none')
    ax = fig.add_axes(RECT, facecolor="#e8ecf0")
    ax.set_aspect('equal', adjustable='box')
    ax.set_axis_off()
    set_extent(ax, *bounds)
    ax.set_autoscale_on(False)
    def head(x,y,t,size,**kw):
        return fig.text(x,y,t,fontsize=size,va='top',color=INK,fontfamily="DejaVu Sans",path_effects=FOOT,**kw)
    head(.03,.975,title,27,weight='bold')
    head(.031,.928,subtitle,14)
    head(.970,.971,number,22,weight='bold',ha='right')
    return fig, ax

def _read_esri(bounds, cache):
    w=1800
    h=round(w * (bounds[3]-bounds[1])/(bounds[2]-bounds[0]))
    args={"bbox":",".join(f"{n:.3f}" for n in bounds),"bboxSR":32635,"imageSR":32635,
          "size":f"{w},{h}","format":"png32","transparent":"false","f":"image"}
    tag=sha256(json.dumps(args,sort_keys=True).encode()).hexdigest()[:20]
    path=cache/f"{tag}.png"
    if not path.exists():
        cache.mkdir(parents=True,exist_ok=True)
        try:
            if bounds[2]-bounds[0]<2300:
                raise ValueError("use Esri tiles for large-scale detail")
            with urlopen(ESRI+'/export?'+urlencode(args),timeout=15) as f:
                blob=f.read(22_000_000)
            if not blob.startswith(b'\x89PNG\r\n\x1a\n\x00'):
                raise RuntimeError(f"Esri не вернул PNG: {blob[:100]!r}")
        except (OSError,ValueError,RuntimeError) as err:
            print("Esri: тот же источник, через тайлы:",err,flush=True)
            blob=_esri_tiles(bounds,w,h)
        temp=path.with_suffix(".tmp")
        temp.write_bytes(blob)
        temp.replace(path)
    return plt.imread(io.BytesIO(path.read_bytes()))

def _esri_tiles(bounds, w, h):
    import contextily as cx
    import numpy as np
    import xyzservices
    from PIL import Image
    from pyproj import Transformer
    from rasterio.transform import from_bounds
    from rasterio.warp import reproject, Resampling

    xmin,ymin,xmax,ymax=bounds
    trans=Transformer.from_crs(TARGET_CRS,3857,always_xy=True)
    west,south,east,north=trans.transform_bounds(xmin,ymin,xmax,ymax,densify_pts=21)
    zoom=min(16,max(5,round(np.log2(156543.03*w/(east-west)))))
    src=xyzservices.TileProvider(name="World Light Gray Base",url=ESRI+"/tile/{z}/{y}/{x}",
                                 attribution=CREDIT,max_zoom=16)
    img,extent=cx.bounds2img(west,south,east,north,zoom=zoom,source=src,
                             n_connections=2,max_retries=2,wait=1,timeout=12)
    left,right,bottom,top=extent
    result=np.full((3,h,w),247,dtype=np.uint8)
    reproject(np.moveaxis(img[:,:,:3],-1,0),result,
              src_transform=from_bounds(left,bottom,right,top,img.shape[1],img.shape[0]),
              src_crs=3857,dst_transform=from_bounds(xmin,ymin,xmax,ymax,w,h),
              dst_crs=TARGET_CRS,resampling=Resampling.bilinear,init_dest_nodata=False)
    buf=io.BytesIO()
    Image.fromarray(np.moveaxis(result,0,-1)).save(buf,format="PNG")
    return buf.getvalue()

def add_base(ax, cache):
    x0,x1=ax.get_xlim()
    y0,y1=ax.get_ylim()
    bg=_read_esri((x0,y0,x1,y1),cache)
    ax.imshow(bg,extent=(x0,x1,y0,y1),interpolation='bilinear',zorder=0,origin='upper')
    # The raster and frame both fill the map rectangle, not the presentation slide.
    ax.add_patch(Rectangle((0,0),1,1,transform=ax.transAxes,fill=False,
                           edgecolor="#586773",linewidth=1,zorder=40))

def marker(label,color,shape='o',filled=True,size=9):
    return Line2D([],[],marker=shape,linestyle='none',markerfacecolor=color if filled else 'none',
                  markeredgecolor=color,markeredgewidth=1.5,markersize=size,label=label)

def line(label,color,ls='-',width=2.5):
    return Line2D([],[],color=color,linestyle=ls,linewidth=width,label=label)

def area(label,color,edge=None,hatch=None):
    return Patch(facecolor=color,edgecolor=edge or color,linewidth=1.3,hatch=hatch,label=label)

def label(ax,p,name,offset=(6,6),color=INK,size=13,weight='normal',leader=False):
    kw=dict(arrowprops={'arrowstyle':'-','color':color,'linewidth':.85}) if leader else {}
    return ax.annotate(name,(p.x,p.y),xytext=offset,textcoords='offset points',ha='right' if offset[0]<0 else 'left',
                       va='center',color=color,weight=weight,fontsize=size,path_effects=TEXTHALO,
                       zorder=26,annotation_clip=True,**kw)

def finish_map(fig, ax, handles, note, source, path):
    d=scale_bar(ax,loc=(.042,.045),frac=.23,fontsize=11)
    assert d>0 and ax.get_aspect()==1
    # In axes coordinates the endpoints share x exactly. The arrow shows grid north, not true north.
    ax.annotate("",xy=(.962,.938),xytext=(.962,.844),xycoords='axes fraction',
                arrowprops=dict(arrowstyle='-|>',mutation_scale=21,lw=2.0,color=INK,path_effects=TEXTHALO),zorder=43)
    ax.text(.962,.948,"С",transform=ax.transAxes,ha='center',va='bottom',fontsize=15,
            weight='bold',color=INK,path_effects=TEXTHALO,zorder=43)
    for h in handles:
        h.set_label(wrap(h.get_label(),31))
    count=len(handles)
    fontsize=15 if count<6 else 13.5 if count<9 else 11.6
    legend=fig.legend(handles=handles,title="Условные обозначения",title_fontsize=15.8,fontsize=fontsize,
                      loc='lower left',bbox_to_anchor=(.744,.100),borderaxespad=0,
                      frameon=False,labelspacing=.7,handlelength=1.62,handletextpad=.76,
                      labelcolor=INK,alignment='left')
    legend.get_title().set_fontweight('bold')
    legend.get_title().set_color(INK)
    for a in legend.get_texts()+[legend.get_title()]:a.set_path_effects(FOOT)
    note=fig.text(.748,.884,wrap(note,34),fontsize=12.3,va='top',linespacing=1.35,
                  color=DIM,path_effects=FOOT)
    fig.text(.031,.071,source,fontsize=10.4,va='top',color=DIM,path_effects=FOOT)
    fig.text(.031,.044,f"Подложка: {CREDIT}",fontsize=9.7,va='top',color=DIM,path_effects=FOOT)
    fig.canvas.draw()
    renderer=fig.canvas.get_renderer()
    l=legend.get_window_extent(renderer)
    n=note.get_window_extent(renderer)
    assert l.x1<=fig.bbox.x1 and l.y1<n.y0, f"Наложение подписей или выход легенды за границу: {path}"
    for a in fig.texts:
        b=a.get_window_extent(renderer)
        assert b.x1<=fig.bbox.x1 and b.y0>=0, f"Выход текста за холст: {a.get_text()}"
    fig.savefig(path,dpi=DPI,facecolor='none',transparent=True)
    plt.close(fig)
