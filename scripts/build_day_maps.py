#!/usr/bin/env python3
"""Build cached OSM street backgrounds and editable, projected HTML/SVG overlays."""
from pathlib import Path
import argparse
import hashlib
import html
import io
import json
import math
import re
import time
import urllib.request
from PIL import Image, ImageEnhance

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'assets/maps'
CACHE = ROOT / 'evidence/tiles-cache'
SOURCE = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'
UA = 'static-trip-map-builder/1.0'


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('Tile server redirected; stopping without following')


ORDER = {
    1: ['longyang', 'nanjing', 'yuyuan', 'laozhengxing'],
    2: ['qibao', 'tianzifang', 'jianguo', 'ruijin-road', 'bookcity'],
    3: ['shuangliao', 'jialing-road', 'sihang'],
}


def world(lon, lat, zoom):
    size = 256 * 2 ** zoom
    latitude = math.radians(lat)
    return ((lon + 180) / 360 * size,
            (1 - math.asinh(math.tan(latitude)) / math.pi) / 2 * size)


def inverse(x, y, zoom):
    size = 256 * 2 ** zoom
    return [x / size * 360 - 180,
            math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / size))))]


def project(place, panel):
    x, y = world(place['lon'], place['lat'], panel['zoom'])
    return (panel['left'] + (x - panel['origin'][0]) * panel['scale'],
            panel['top'] + (y - panel['origin'][1]) * panel['scale'])


def panel(name, ids, zoom, width, height, left, top, scale, places):
    points = [world(places[key]['lon'], places[key]['lat'], zoom) for key in ids]
    ox = math.floor((min(x for x, y in points) + max(x for x, y in points) - width) / 2)
    oy = math.floor((min(y for x, y in points) + max(y for x, y in points) - height) / 2)
    tiles = [[zoom, x, y] for x in range(ox // 256, (ox + width - 1) // 256 + 1)
             for y in range(oy // 256, (oy + height - 1) // 256 + 1)]
    return dict(name=name, ids=ids, zoom=zoom, width=width, height=height,
                left=left, top=top, scale=scale, origin=[ox, oy], tiles=tiles,
                corners={label: inverse(x, y, zoom) for label, x, y in [
                    ('NW', ox, oy), ('NE', ox + width, oy),
                    ('SE', ox + width, oy + height), ('SW', ox, oy + height)]})


def plan(places):
    return {
        1: [panel('main', ORDER[1], 13, 1200, 750, 0, 0, 4/3, places)],
        2: [panel('main', ORDER[2], 12, 560, 625, 0, 0, 1.6, places),
            panel('inset', ORDER[2][1:], 14, 440, 625, 896, 0, 1.6, places)],
        3: [panel('main', ORDER[3], 12, 1000, 625, 0, 0, 1.6, places)],
    }


def fetch_tiles(panels, offline=False):
    tiles = sorted({tuple(tile) for items in panels.values() for p in items for tile in p['tiles']})
    if len(tiles) > 80:
        raise ValueError(f'Tile budget exceeded: {len(tiles)} > 80')
    CACHE.mkdir(parents=True, exist_ok=True)
    missing = [t for t in tiles if not (CACHE / '{}-{}-{}.png'.format(*t)).exists()]
    # Round 05 already fetched 56 tiles. Round 05b permits at most 40 more,
    # including interrupted/repeated runs, not 40 new requests on each run.
    if len(missing) > 40 or len(list(CACHE.glob('*.png'))) + len(missing) > 96:
        raise ValueError('Round 05b cumulative additional tile budget exceeded')
    downloaded = []
    last_request = 0
    for z, x, y in tiles:
        target = CACHE / f'{z}-{x}-{y}.png'
        if target.exists():
            with Image.open(target) as image:
                if image.size != (256, 256):
                    raise ValueError(f'Invalid cached tile: {target.name}')
            continue
        if offline:
            raise ValueError(f'Offline cache miss: {target.name}')
        time.sleep(max(0, 0.25 - (time.monotonic() - last_request)))
        url = SOURCE.format(z=z, x=x, y=y)
        # No retries, parallel requests, mirrors, redirects, or cache bypass headers.
        request = urllib.request.Request(url, headers={'User-Agent': UA})
        last_request = time.monotonic()
        with urllib.request.build_opener(NoRedirect).open(request, timeout=30) as response:
            if response.status != 200 or response.url != url:
                raise ValueError('Tile server refused or redirected; stopping')
            data = response.read()
        with Image.open(io.BytesIO(data)) as image:
            image.load()
            if image.size != (256, 256) or image.format != 'PNG':
                raise ValueError('Unexpected tile response; stopping')
        target.write_bytes(data)
        downloaded.append(url)
        with (ROOT / 'evidence/round5-tile-downloads.jsonl').open('a') as log:
            log.write(json.dumps({'url': url, 'bytes': len(data),
                                  'sha256': hashlib.sha256(data).hexdigest()}) + '\n')
    return tiles, downloaded


def background(panels, target):
    canvas = Image.new('RGB', (1600, 1000), '#f3ead7')
    for p in panels:
        crop = Image.new('RGB', (p['width'], p['height']))
        for z, x, y in p['tiles']:
            with Image.open(CACHE / f'{z}-{x}-{y}.png') as tile:
                crop.paste(tile.convert('RGB'), (x*256-p['origin'][0], y*256-p['origin'][1]))
        crop = ImageEnhance.Color(crop).enhance(0.75)
        crop = Image.blend(crop, Image.new('RGB', crop.size, '#f5e9cf'), 0.07)
        crop = crop.resize((round(p['width']*p['scale']), round(p['height']*p['scale'])), Image.Resampling.LANCZOS)
        canvas.paste(crop, (p['left'], p['top']))
    canvas.save(target, quality=87, optimize=True, progressive=True, subsampling=0)
    if target.stat().st_size > 500_000:
        canvas.save(target, quality=80, optimize=True, progressive=True)


def label_text(key, places):
    return {'laozhengxing': '老正興（福州路）', 'bookcity': '上海書城（福州路）'}.get(key, places[key]['name'])


def overlay(day, panels, places):
    svg = [f'<svg class="day-map-overlay" viewBox="0 0 1600 1000" aria-hidden="true">',
           f'<defs><marker id="day{day}-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="4" markerHeight="4" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#8e493a"/></marker></defs>']
    for p in panels:
        points = {key: project(places[key], p) for key in p['ids']}
        if day == 2 and p['name'] == 'main':
            inset = panels[1]
            west,north = inset['corners']['NW']; east,south = inset['corners']['SE']
            x1,y1 = project({'lon':west,'lat':north}, p)
            x2,y2 = project({'lon':east,'lat':south}, p)
            svg.append(f'<rect class="map-inset-area" x="{x1:.2f}" y="{y1:.2f}" width="{x2-x1:.2f}" height="{y2-y1:.2f}"/>')
        if p['name'] == 'inset':
            svg.append('<path class="map-panel-border" d="M 896 0 V 1000"/>')
        for a, b in zip(p['ids'], p['ids'][1:]):
            x1,y1 = points[a]; x2,y2 = points[b]
            length = math.hypot(x2-x1,y2-y1)
            ux,uy = (x2-x1)/length,(y2-y1)/length
            kind = 'metro' if day == 1 and a == 'longyang' else 'sequence'
            svg.append(f'<path class="map-route {kind}" data-panel="{p["name"]}" data-from="{a}" data-to="{b}" d="M {x1+ux*10:.2f} {y1+uy*10:.2f} L {x2-ux*10:.2f} {y2-uy*10:.2f}" marker-end="url(#day{day}-arrow)"/>')
        for key in p['ids']:
            x,y = points[key]; number = ORDER[day].index(key)+1
            svg.append(f'<circle class="map-location" data-panel="{p["name"]}" data-place="{key}" cx="{x:.2f}" cy="{y:.2f}" r="9"/>')
            # The main day-two panel keeps the close city points as exact dots;
            # all four numbered names are expanded in the adjacent inset.
            if day == 2 and p['name'] == 'main' and key != 'qibao':
                continue
            offsets = {
                'longyang': (-300, 60), 'nanjing': (30, -86), 'yuyuan': (80, 62),
                'laozhengxing': (-180, 110), 'qibao': (-100, 70),
                'tianzifang': (40, 100), 'jianguo': (40, 5), 'ruijin-road': (-170, -100),
                'bookcity': (-260, -80), 'shuangliao': (-220, -85), 'sihang': (-80, 90),
                'jialing-road': (-180, 50),
            }
            dx,dy = offsets[key]; lx,ly = x+dx,y+dy
            name = label_text(key, places)
            sub = {'yuyuan':'南翔饅頭店、綠波廊', 'sihang':'蘇州河',
                   'qibao':'地鐵 9 號線・七寶站'}.get(key)
            width = max(len(name)*34+60, len(sub or '')*27+30)
            lx = min(max(lx, p['left']+18), p['left']+p['width']*p['scale']-width-18)
            ly = min(max(ly, 30), 875)
            height = 96 if sub else 58
            svg.extend([f'<path class="map-leader" d="M {x:.2f} {y:.2f} L {lx+25:.2f} {ly+26:.2f}"/>',
                        f'<g class="map-label" data-label="{key}" transform="translate({lx:.2f} {ly:.2f})">',
                        f'<rect width="{width}" height="{height}" rx="9"/>',
                        f'<text x="16" y="40">{number}　{html.escape(name)}</text>'])
            if sub:
                svg.append(f'<text class="map-sublabel" x="16" y="79">{sub}</text>')
            svg.append('</g>')
    if day == 1:
        svg.append('<text class="map-metro-label" x="720" y="460">地鐵 2 號線</text>')
    if day in (1,3):
        svg.append('<g class="map-airport"><text x="1260" y="930">往浦東機場</text><path d="M 1480 920 L 1550 960 M 1520 957 L 1550 960 L 1538 933"/></g>')
    svg.append('</svg>')
    return '\n'.join(svg)


def figure(day, panels, places):
    names = [label_text(key, places) for key in ORDER[day]]
    if day == 3:
        names[-1] += '、蘇州河'
    description = f'12/{day+3} 路線地圖：' + ' → '.join(f'{i} {name}' for i,name in enumerate(names,1))
    chips = ''.join(f'<span>{i}　{html.escape(name)}</span>' for i,name in enumerate(names,1))
    inset_legend = '<span>框線＝市區放大範圍</span>' if day == 2 else ''
    return f'''<!-- day-map-{day}:start -->
<figure class="day-map" data-day-map="{day}" aria-labelledby="day{day}-map-title">
<figcaption id="day{day}-map-title">路線地圖</figcaption>
<button class="day-map-open" type="button" aria-haspopup="dialog" aria-controls="photo-lightbox" aria-label="放大：{description}">
<span class="day-map-canvas"><img src="../assets/maps/day{day}.jpg" alt="{description}" width="1600" height="1000" loading="lazy" decoding="async">
{overlay(day, panels, places)}</span></button>
<div class="day-map-stops">{chips}</div>
<div class="day-map-legend"><span>編號＝順序</span><span class="legend-sequence">虛線＝前後順序</span><span class="legend-metro">實線＝文字寫明的地鐵</span>{inset_legend}</div>
<p class="day-map-note">線條只表示前後順序，不是實際路徑</p>
<p class="day-map-credit"><a href="https://www.openstreetmap.org/copyright" rel="noopener">© OpenStreetMap contributors</a></p>
</figure>
<!-- day-map-{day}:end -->'''


def insert_maps(page, panels, places):
    for day in (1,2,3):
        fragment = figure(day, panels[day], places)
        pattern = rf'<!-- day-map-{day}:start -->.*?<!-- day-map-{day}:end -->'
        if re.search(pattern, page, re.S):
            page = re.sub(pattern, lambda _: fragment, page, flags=re.S)
        else:
            pattern = rf'(<figure class="poster [^"]*" data-postcard="day{day}">.*?</figure>)'
            page, count = re.subn(pattern, lambda m: m[0]+'\n'+fragment, page, flags=re.S)
            if count != 1:
                raise ValueError(f'Expected one day {day} poster')
    return page


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline', action='store_true', help='Use cached tiles only; never access network')
    parser.add_argument('--plan', action='store_true', help='Print tile plan without downloads or writes')
    args = parser.parse_args()
    places = {p['id']: p for p in json.loads((ROOT/'assets/map-places.json').read_text())['places']}
    panels = plan(places)
    if args.plan:
        print(json.dumps(panels, ensure_ascii=False, indent=2)); return
    tiles, downloaded = fetch_tiles(panels, args.offline)
    OUT.mkdir(exist_ok=True)
    for day, items in panels.items():
        background(items, OUT/f'day{day}.jpg')
    manifest = {'width':1600, 'height':1000, 'source':SOURCE, 'user_agent':UA,
                'unique_tiles':len(tiles), 'days':panels,
                'images': {str(day): {'sha256': hashlib.sha256((OUT/f'day{day}.jpg').read_bytes()).hexdigest(),
                                      'bytes': (OUT/f'day{day}.jpg').stat().st_size}
                           for day in panels}}
    (OUT/'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n')
    path = ROOT/'itinerary/index.html'
    path.write_text(insert_maps(path.read_text(), panels, places))
    # Restore the original verified Jialing point in the local fallback as well.
    fallback = (ROOT/'assets/map-static.svg').read_text()
    (OUT/'overview.svg').write_text(fallback)
    print(f'{len(tiles)} unique tiles; {len(downloaded)} downloaded; 3 maps generated')


if __name__ == '__main__':
    main()
