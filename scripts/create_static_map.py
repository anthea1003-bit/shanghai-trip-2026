"""Accessible SVG alternative, using the same verified points and projection as 3D."""
import json, math, html
from pathlib import Path
root=Path(__file__).resolve().parents[1]
places=json.loads((root/'assets/map-places.json').read_text())['places']
def project(lon,lat):
    def c(d,s): return math.copysign(math.log1p(abs(d)/.012)*s,d)
    return 600+c(lon-121.477,1.6)*70,260-c(lat-31.228,1.5)*50
colors=['#ac3d2b','#234740','#366a7b']
items=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 530" role="img" aria-label="上海三日示意地圖">','<path d="M150 100L350 30 750 35 1040 140 1070 440 750 490 250 470 130 310Z" fill="#c3ae7e" transform="translate(0 16)"/>','<path d="M150 100L350 30 750 35 1040 140 1070 440 750 490 250 470 130 310Z" fill="#e5d5ab" stroke="#b19a68" stroke-width="2"/>']
for coords,width in [([(121.443,31.168),(121.464,31.186),(121.486,31.204),(121.499,31.224),(121.503,31.243),(121.518,31.260),(121.54,31.28)],23), ([(121.414,31.251),(121.440,31.245),(121.454,31.243),(121.465,31.241),(121.477,31.245),(121.493,31.246),(121.505,31.245)],11)]:
    d='M'+' L'.join(' '.join(str(round(v,1)) for v in project(*p)) for p in coords)
    items.append(f'<path d="{d}" fill="none" stroke="#6c9c9b" stroke-width="{width}" stroke-linejoin="round"/>')
show={'airport','qibao','yuyuan','nanjing','tianzifang','sihang','shuangliao','jialing-road','longyang'}
for p in places:
    x,y=project(p['lon'],p['lat'])
    for i,day in reversed(list(enumerate(p['days']))):
        items.append(f'<circle cx="{x}" cy="{y}" r="{7+i*4}" fill="{colors[day-1]}" stroke="#fff9e9" stroke-width="2"><title>{html.escape(p["name"])} · Day {day}</title></circle>')
    if p['id'] in show:
        off=23 if p['id'] in ['yuyuan','tianzifang'] else -17
        items.append(f'<text x="{x}" y="{y+off}" text-anchor="middle" font-family="sans-serif" font-weight="bold" font-size="17" fill="#234740" stroke="#eee3c9" stroke-width="4" paint-order="stroke">{html.escape(p["name"])}</text>')
items.append('<text x="95" y="70" font-family="serif" font-size="20" fill="#234740">N ↑</text><text x="845" y="180" font-family="sans-serif" font-size="14" fill="#234740">黃浦江</text><text x="385" y="153" font-family="sans-serif" font-size="14" fill="#234740">蘇州河</text></svg>')
(root/'assets/map-static.svg').write_text('\n'.join(items))
print('Created static map with 17 verified points.')
