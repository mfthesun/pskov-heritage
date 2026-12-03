
"""Единый презентационный макет: PNG RGBA 2400×1800, север сетки вверх."""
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

from .maptools import TARGET_CRS, choose_scale_distance, set_extent

DPI = 200
SIZE = (12, 9)
# Use nearly the full height of the export for the map itself.
MAP_HEIGHT = .921
MAP_WIDTH = MAP_HEIGHT * SIZE[1] / SIZE[0]
RECT = (.014, .065, MAP_WIDTH, MAP_HEIGHT)
INK = "#203142"
DIM = "#415466"
FOOT = [pe.withStroke(linewidth=2.6, foreground="#f5f8fb")]
TEXTHALO = [pe.withStroke(linewidth=2.4, foreground="white")]
ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer"
CREDIT = "Esri, HERE, Garmin, © OpenStreetMap contributors, and the GIS user community"

def wrap(s, n):
    return '\n'.join(textwrap.fill(line, n, break_long_words=False, break_on_hyphens=False) for line in s.split('\n'))

def new_map(bounds):
    fig = plt.figure(figsize=SIZE, dpi=DPI, facecolor='none')
    ax = fig.add_axes(RECT, facecolor="#e8ecf0")
    ax.set_aspect('equal', adjustable='box')
    ax.set_axis_off()
    set_extent(ax, *bounds)
    ax.set_autoscale_on(False)
    return fig, ax

def _read_esri(bounds, cache, *, native_tiles=False):
    w=1800
    h=round(w * (bounds[3]-bounds[1])/(bounds[2]-bounds[0]))
    args={"bbox":",".join(f"{n:.3f}" for n in bounds),"bboxSR":32635,"imageSR":32635,
          "size":f"{w},{h}","format":"png32","transparent":"false","f":"image"}
    tag=sha256(json.dumps(args,sort_keys=True).encode()).hexdigest()[:20]
    path=cache/f"{tag}{'-native' if native_tiles else ''}.png"
    if not path.exists():
        cache.mkdir(parents=True,exist_ok=True)
        try:
            if native_tiles:
                blob=_esri_tiles(bounds,w,h,min_native_pixels=1660)
            elif bounds[2]-bounds[0]<2300:
                raise ValueError("use Esri tiles for large-scale detail")
            else:
                with urlopen(ESRI+'/export?'+urlencode(args),timeout=15) as f:
                    blob=f.read(22_000_000)
                if not blob.startswith(b'\x89PNG\r\n\x1a\n\x00'):
                    raise RuntimeError(f"Esri не вернул PNG: {blob[:100]!r}")
        except (OSError,ValueError,RuntimeError) as err:
            if native_tiles:
                raise
            print("Esri: тот же источник, через тайлы:",err,flush=True)
            blob=_esri_tiles(bounds,w,h)
        temp=path.with_suffix(".tmp")
        temp.write_bytes(blob)
        temp.replace(path)
    return plt.imread(io.BytesIO(path.read_bytes()))

def _esri_tiles(bounds, w, h, min_native_pixels=0):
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
    if min_native_pixels:
        # Project the centre line of the actual field, not the larger tile bbox.
        # Check both directions after accounting for Web Mercator scale.
        native_x,native_y=source_pixel_counts(bounds,zoom)
        while min(native_x,native_y)<min_native_pixels and zoom<16:
            zoom+=1
            native_x,native_y=source_pixel_counts(bounds,zoom)
        if min(native_x,native_y)<min_native_pixels:
            raise ValueError(f"Esri z{zoom}: {native_x:.0f} × {native_y:.0f} исходных пикселей")
        print(f"Esri z{zoom}: {native_x:.0f} × {native_y:.0f} исходных пикселей",flush=True)
    service=ESRI.replace("server.arcgisonline.com","services.arcgisonline.com") if min_native_pixels else ESRI
    src=xyzservices.TileProvider(name="World Light Gray Base",url=service+"/tile/{z}/{y}/{x}",
                                 attribution=CREDIT,max_zoom=16)
    img,extent=cx.bounds2img(west,south,east,north,zoom=zoom,source=src,
                             n_connections=4 if min_native_pixels else 2,max_retries=2,wait=1,timeout=12)
    left,right,bottom,top=extent
    result=np.full((3,h,w),247,dtype=np.uint8)
    reproject(np.moveaxis(img[:,:,:3],-1,0),result,
              src_transform=from_bounds(left,bottom,right,top,img.shape[1],img.shape[0]),
              src_crs=3857,dst_transform=from_bounds(xmin,ymin,xmax,ymax,w,h),
              dst_crs=TARGET_CRS,resampling=Resampling.bilinear,init_dest_nodata=False)
    buf=io.BytesIO()
    Image.fromarray(np.moveaxis(result,0,-1)).save(buf,format="PNG")
    return buf.getvalue()

def source_pixel_counts(bounds,zoom):
    from math import hypot
    from pyproj import Transformer
    x0,y0,x1,y1=bounds
    xm,ym=(x0+x1)/2,(y0+y1)/2
    project=Transformer.from_crs(TARGET_CRS,3857,always_xy=True).transform
    west,east=project(x0,ym),project(x1,ym)
    south,north=project(xm,y0),project(xm,y1)
    metres_per_pixel=156543.03/(2**zoom)
    return (hypot(east[0]-west[0],east[1]-west[1])/metres_per_pixel,
            hypot(north[0]-south[0],north[1]-south[1])/metres_per_pixel)


def add_base(ax, cache, *, native_tiles=False):
    x0,x1=ax.get_xlim()
    y0,y1=ax.get_ylim()
    bg=_read_esri((x0,y0,x1,y1),cache,native_tiles=native_tiles)
    renderer = ax.figure.canvas.get_renderer()
    frame = ax.get_window_extent(renderer)
    if bg.shape[1] < frame.width - 1 or bg.shape[0] < frame.height - 1:
        raise ValueError(f"Недостаточное разрешение Esri: {bg.shape[:2]} vs {frame.size}")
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

def finish_map(fig, ax, handles, path):
    # Every auxiliary item sits outside the geographic frame.
    x0, x1 = ax.get_xlim()
    distance = choose_scale_distance(x1 - x0, .23)
    width = distance / (x1 - x0) * ax.get_position().width
    sx, sy = .032, .019
    marks = []
    for i in range(4):
        mark = Rectangle((sx + width*i/4, sy), width/4, .005,
                         transform=fig.transFigure,facecolor=INK if i%2==0 else 'white',edgecolor=INK,lw=.7)
        fig.add_artist(mark)
        marks.append(mark)
    unit, divisor = ('км',1000) if distance >= 1000 else ('м',1)
    for i,name in enumerate(('0', f'{distance/2/divisor:g}', f'{distance/divisor:g} {unit}')):
        marks.append(fig.text(sx + width*i/2,sy+.008,name.replace('.',','),ha='center',va='bottom',
                              color=INK,fontsize=11,path_effects=FOOT))
    nx=.949
    north=fig.text(nx,.960,'С',ha='center',va='bottom',fontsize=14,weight='bold',color=INK,path_effects=FOOT)
    arrow = ax.annotate("",xy=(nx,.952),xytext=(nx,.891),xycoords=fig.transFigure,
                        annotation_clip=False,clip_on=False,
                        arrowprops=dict(arrowstyle='-|>',mutation_scale=17,lw=1.6,color=INK,path_effects=TEXTHALO))
    arrow.arrow_patch.set_clip_on(False)
    for h in handles:
        h.set_label(wrap(h.get_label(),25))
    legend=fig.legend(handles=handles,title="Условные обозначения",title_fontsize=13.0,
                      fontsize=11.8,loc='lower left',bbox_to_anchor=(.725,.065),borderaxespad=0,
                      frameon=False,labelspacing=.67,handlelength=1.33,handletextpad=.64,
                      labelcolor=INK,alignment='left')
    legend.get_title().set_fontweight('bold')
    legend.get_title().set_color(INK)
    for a in legend.get_texts()+[legend.get_title()]: a.set_path_effects(FOOT)
    fig.canvas.draw()
    renderer=fig.canvas.get_renderer()
    frame=ax.get_window_extent(renderer)
    l=legend.get_window_extent(renderer)
    canvas=fig.bbox
    assert l.x0 > frame.x1, f"Легенда перекрывает карту: {path}"
    assert l.x1 < canvas.x1-10, f"Легенда выходит за поле: {path} {l.x1}"
    for a in [*marks, north, arrow.arrow_patch]:
        b=a.get_window_extent(renderer)
        assert not b.overlaps(frame) and not b.overlaps(l), (path,b,frame,l)
        assert canvas.contains(b.x0,b.y0) and canvas.contains(b.x1,b.y1), (path,b)
    # Store credits as PNG metadata, not visible furniture. Add them on or near the
    # image when laying out slides/reports (see docs/presentation_maps.md).
    fig.savefig(path,dpi=DPI,facecolor='none',transparent=True,
                metadata={"Description": f"Подложка: {CREDIT}"})
    plt.close(fig)
