#!/usr/bin/env python3
"""Create round-six monochrome maps from verified cached tiles, without network access.

Default only writes assets/maps; --write-html also replaces the three marked
itinerary figures. The legacy round-five generator remains available separately.
"""
from pathlib import Path
import argparse
import hashlib
import html
import json
import re
from PIL import Image, ImageOps
from build_day_maps import ROOT, CACHE, OUT, project, label_text

COLORS = {1: '#ac3d2b', 2: '#234740', 3: '#366a7b'}
ORDER = {1: ['longyang', 'nanjing', 'yuyuan', 'bund', 'peoples-square', 'peace-hotel', 'laozhengxing'],
         2: ['qibao', 'tianzifang', 'jianguo', 'ruijin-road', 'bookcity', 'nanjing', 'bund'],
         3: ['shuangliao', 'jialing-road', 'sihang', 'jingan-hotel']}
NUMBERS = {1: [None, '1', '2–5', '6', '7', '8', '9'], 2: ['2–4', '5', '5', '5', '6–7', '8', '8'], 3: ['1', '3', '4', '5–6']}
SUBTITLES = {'yuyuan': '綠波廊、南翔饅頭店、豫園老街', 'qibao': '地鐵 9 號線・七寶站', 'sihang': '蘇州河'}


def make_background(panel, target):
    crop = Image.new('RGB', (panel['width'], panel['height']))
    for z, x, y in panel['tiles']:
        path = CACHE / f'{z}-{x}-{y}.png'
        with Image.open(path) as tile:
            if tile.size != (256, 256):
                raise ValueError(f'Invalid cached tile: {path.name}')
            crop.paste(tile.convert('RGB'), (x * 256 - panel['origin'][0], y * 256 - panel['origin'][1]))
    # One luminance channel drives every output color: no original OSM hues remain.
    crop = ImageOps.colorize(ImageOps.grayscale(crop), black='#514333', white='#f3e5c4')
    size = (round(panel['width'] * panel['scale']), round(panel['height'] * panel['scale']))
    crop = crop.resize(size, Image.Resampling.LANCZOS)
    crop.save(target, quality=88, optimize=True, progressive=True, subsampling=0)
    return size


def board_pixel(pixel, width, height):
    return [(pixel[0] / width - .5) * 16, .22, (pixel[1] / height - .5) * (16 * height / width)]


def configuration(day, p, places):
    width, height = round(p['width'] * p['scale']), round(p['height'] * p['scale'])
    points = []
    seen_numbers = set()
    for number, key in zip(NUMBERS[day], ORDER[day]):
        place = places[key]
        pixel = list(project(place, p))
        points.append(dict(id=key, name=label_text(key, places), subtitle=SUBTITLES.get(key, ''),
                           lon=place['lon'], lat=place['lat'], number=number, showNumber=number not in seen_numbers, source=place['source'], pixel=pixel,
                           board=board_pixel(pixel, width, height)))
        seen_numbers.add(number)
    routes = [dict(from_=a, to=b, type='metro' if day == 1 and a == 'longyang' else 'sequence',
                   label='地鐵 2 號線' if day == 1 and a == 'longyang' else '')
              for a, b in zip(ORDER[day], ORDER[day][1:])]
    for route in routes:
        route['from'] = route.pop('from_')
    airport = None
    if day in (1, 3):
        pixel = [width * .9, height * .93]
        airport = dict(label='往浦東機場', pixel=pixel, board=board_pixel(pixel, width, height),
                       direction=[1, 1])
    return dict(width=width, height=height, image=f'assets/maps/day{day}-sepia.jpg',
                board=dict(width=16, height=16 * height / width, surfaceY=.22),
                panel=p, points=points, routes=routes, airport=airport, color=COLORS[day])


def overlay(day, config):
    w, h = config['width'], config['height']
    svg = [f'<svg class="day-map-overlay" viewBox="0 0 {w} {h}" aria-hidden="true">',
           f'<defs><marker id="day{day}-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="4" markerHeight="4" orient="auto"><path d="M 0 0 L 10 5 L 0 10 z" fill="{COLORS[day]}"/></marker></defs>']
    points = {p['id']: p for p in config['points']}
    for route in config['routes']:
        x1, y1 = points[route['from']]['pixel']; x2, y2 = points[route['to']]['pixel']
        svg.append(f'<path class="map-route {route["type"]}" data-panel="main" data-from="{route["from"]}" data-to="{route["to"]}" d="M {x1:.3f} {y1:.3f} L {x2:.3f} {y2:.3f}" marker-end="url(#day{day}-arrow)"/>')
    # Fixed label offsets alter labels only; every actual dot remains georeferenced.
    offsets = {
        'longyang': (-300, 60), 'nanjing': (-170, -215), 'yuyuan': (60, 170),
        'bund': (150, -100), 'peoples-square': (-390, 70), 'peace-hotel': (120, -210),
        'laozhengxing': (-330, 50), 'qibao': (-100, 70),
        'tianzifang': (-260, 220), 'jianguo': (-230, 135), 'ruijin-road': (-300, 50),
        'bookcity': (-450, -30), 'shuangliao': (-220, -85), 'sihang': (-80, 90),
        'jialing-road': (-180, 50), 'jingan-hotel': (-300, -100),
    }
    occupied = []
    for point in config['points']:
        key = point['id']; x, y = point['pixel']; dx, dy = offsets[key]
        subtitle = point['subtitle']
        number_text = str(point['number']) if point['number'] is not None else '轉乘'
        prefix = (number_text + '　') if point['showNumber'] else ''
        label_width = max((len(point['name']) + len(number_text)) * 34 + 40, len(subtitle) * 27 + 30)
        label_height = 96 if subtitle else 58
        lx = min(max(x + dx, 18), w - label_width - 18)
        ly = min(max(y + dy, 30), h - label_height - 28)
        candidates = [(lx, ly)] + [(xx, yy) for yy in range(30, h - label_height - 28, 30) for xx in range(18, w - label_width - 18, 30)]
        candidates.sort(key=lambda xy: (xy[0] - lx) ** 2 + (xy[1] - ly) ** 2)
        for cx, cy in candidates:
            if not any(cx < ax + aw + 12 and cx + label_width + 12 > ax and cy < ay + ah + 12 and cy + label_height + 12 > ay for ax, ay, aw, ah in occupied):
                lx, ly = cx, cy
                break
        else:
            raise ValueError(f'No non-overlapping fallback label position: {day}/{key}')
        occupied.append((lx, ly, label_width, label_height))
        svg.extend([
            f'<path class="map-leader" d="M {x:.3f} {y:.3f} L {lx+25:.3f} {ly+26:.3f}"/>',
            f'<circle class="map-location" data-panel="main" data-place="{key}" cx="{x:.3f}" cy="{y:.3f}" r="9"/>',
            f'<g class="map-label" data-label="{key}" transform="translate({lx:.3f} {ly:.3f})">',
            f'<rect width="{label_width}" height="{label_height}" rx="9"/>',
            f'<text x="16" y="40">{prefix}{html.escape(point["name"])}</text>',
        ])
        if subtitle:
            svg.append(f'<text class="map-sublabel" x="16" y="79">{html.escape(subtitle)}</text>')
        svg.append('</g>')
    if day == 1:
        svg.append('<text class="map-metro-label" x="790" y="460">地鐵 2 號線</text>')
    if config['airport']:
        svg.append('<g class="map-airport"><text x="1260" y="930">往浦東機場</text><path d="M 1480 920 L 1550 960 M 1520 957 L 1550 960 L 1538 933"/></g>')
    svg.append('</svg>')
    return '\n'.join(svg)


def figure(day, config):
    names = [p['name'] + {'sihang': '、蘇州河', 'jingan-hotel': '、霸王茶姬'}.get(p['id'], '') for p in config['points']]
    labels = [((str(p['number']) if p['number'] is not None else '轉乘') + '　' if p['showNumber'] else '') + name for p, name in zip(config['points'], names)]
    description = f'12/{day+3} 路線地圖：' + ' → '.join(labels)
    chips = ''.join(f'<span>{html.escape(label)}</span>' for label in labels)
    w, h = config['width'], config['height']
    return f'''<!-- day-map-{day}:start -->
<figure class="day-map" data-day-map="{day}" aria-labelledby="day{day}-map-title">
<figcaption id="day{day}-map-title">路線地圖</figcaption>
<div class="day-map-viewport" role="group" aria-label="12/{day+3} 互動路線地圖">
<div class="day-map-fallback"><span class="day-map-canvas"><img src="../{config['image']}" alt="{description}" width="{w}" height="{h}" loading="lazy" decoding="async">
{overlay(day, config)}</span></div>
<div class="day-map-labels" aria-hidden="true"></div>
</div>
<div class="day-map-controls" role="group" aria-label="地圖視角">
<button type="button" data-map-action="zoom-in" disabled aria-label="放大地圖">＋</button>
<button type="button" data-map-action="zoom-out" disabled aria-label="縮小地圖">−</button>
<button type="button" data-map-action="rotate-left" disabled aria-label="向左轉地圖">↶</button>
<button type="button" data-map-action="rotate-right" disabled aria-label="向右轉地圖">↷</button>
<button type="button" data-map-action="reset" disabled aria-label="重設地圖視角">重設視角</button>
<button type="button" data-map-action="enable" aria-label="啟用互動 3D 地圖" hidden>啟用 3D</button>
<button class="day-map-open" type="button" aria-haspopup="dialog" aria-controls="photo-lightbox" aria-label="放大：{description}">放大靜態圖</button>
</div>
<div class="day-map-stops">{chips}</div>
<div class="day-map-legend"><span>編號＝順序</span><span class="legend-sequence">虛線＝前後順序</span><span class="legend-metro">實線＝文字寫明的地鐵</span></div>
<p class="day-map-note">線條只表示前後順序，不是實際路徑</p>
<p class="day-map-credit"><a href="https://www.openstreetmap.org/copyright" rel="noopener">© OpenStreetMap contributors</a></p>
</figure>
<!-- day-map-{day}:end -->'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write-html', action='store_true')
    args = parser.parse_args()
    places = {p['id']: p for p in json.loads((ROOT / 'assets/map-places.json').read_text())['places']}
    manifest_path = OUT / 'manifest.json'
    manifest = json.loads(manifest_path.read_text())
    # All newly verified points fit the existing extents; retain their exact origin
    # and cached tiles. Only the ordered stop membership changes.
    panels = {day: dict(manifest['interactive'][str(day)]['panel'], ids=ORDER[day]) for day in ORDER}
    interactive = {}
    all_tiles = set()
    for day, p in panels.items():
        config = configuration(day, p, places)
        path = ROOT / config['image']
        if make_background(p, path) != (config['width'], config['height']):
            raise ValueError('Background size mismatch')
        config['sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
        config['bytes'] = path.stat().st_size
        config['colorization'] = {'method': 'luminance-duotone', 'black': '#514333', 'white': '#f3e5c4'}
        interactive[str(day)] = config
        all_tiles.update(tuple(tile) for tile in p['tiles'])
        print(f'day{day}-sepia.jpg: {config["width"]}x{config["height"]}; {config["bytes"]} bytes; {len(config["points"])} markers')
    manifest['interactive'] = interactive
    manifest['round9'] = {'downloaded_tiles': 0, 'unique_cached_tiles': len(all_tiles), 'timeline_numbers': NUMBERS}
    manifest['round6'] = {'downloaded_tiles': 0, 'unique_cached_tiles': len(all_tiles), 'board_coordinates': '[x,y,z]; north is -z; board width 16'}
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    if args.write_html:
        path = ROOT / 'itinerary/index.html'
        page = path.read_text()
        for day in (1, 2, 3):
            pattern = rf'<!-- day-map-{day}:start -->.*?<!-- day-map-{day}:end -->'
            page, count = re.subn(pattern, lambda _: figure(day, interactive[str(day)]), page, flags=re.S)
            if count != 1:
                raise ValueError(f'Expected one marked day {day} map')
        path.write_text(page)
        print('3 itinerary figures updated')
    print(f'Round 9: {len(all_tiles)} cached tiles; 0 downloads; no source/image originals modified')


if __name__ == '__main__':
    main()
