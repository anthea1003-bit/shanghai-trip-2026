#!/usr/bin/env python3
"""Independently compare fixed WGS84 points, sepia pixels, SVG and 3D board data."""
from pathlib import Path
import hashlib
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
# Accepted round-five coordinates and order, independent of generator functions.
EXPECTED = {
    1: [('longyang', 121.55335, 31.2042), ('nanjing', 121.48015, 31.24025),
        ('yuyuan', 121.48775, 31.22892), ('laozhengxing', 121.4756444, 31.2351312)],
    2: [('qibao', 121.35014, 31.15387), ('tianzifang', 121.4641, 31.21023),
        ('jianguo', 121.4641173, 31.211272), ('ruijin-road', 121.4614703, 31.2129153),
        ('bookcity', 121.476964, 31.2352897)],
    3: [('shuangliao', 121.5122493, 31.2720434), ('jialing-road', 121.4292655, 31.1439386),
        ('sihang', 121.46663, 31.24222)],
}
NAMES = {'longyang': '龍陽路', 'nanjing': '南京東路', 'yuyuan': '豫園',
         'laozhengxing': '老正興（福州路）', 'qibao': '七寶老街', 'tianzifang': '田子坊',
         'jianguo': '建國中路', 'ruijin-road': '瑞金路', 'bookcity': '上海書城（福州路）',
         'shuangliao': '雙遼支路', 'jialing-road': '嘉陵路', 'sihang': '四行倉庫'}
SUBTITLES = {'yuyuan': '南翔饅頭店、綠波廊', 'qibao': '地鐵 9 號線・七寶站', 'sihang': '蘇州河'}
COLORS = {1: '#ac3d2b', 2: '#234740', 3: '#366a7b'}


def projected(lon, lat, panel):
    size = 256 * 2 ** panel['zoom']
    wx = (lon + 180) / 360 * size
    wy = (1 - math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) / math.pi) / 2 * size
    return ((wx - panel['origin'][0]) * panel['scale'] + panel['left'],
            (wy - panel['origin'][1]) * panel['scale'] + panel['top'])


def main():
    manifest = json.loads((ROOT / 'assets/maps/manifest.json').read_text())
    page = (ROOT / 'itinerary/index.html').read_text()
    errors, cached_tiles = [], set()
    for day, accepted in EXPECTED.items():
        conf = manifest['interactive'][str(day)]
        panel = conf['panel']; w, h = conf['width'], conf['height']
        fragment = re.search(rf'<!-- day-map-{day}:start -->(.*?)<!-- day-map-{day}:end -->', page, re.S)
        if not fragment:
            errors.append(f'day{day}: missing map'); continue
        content = fragment[1]
        svg = ET.fromstring(re.search(r'<svg\b.*?</svg>', content, re.S)[0])
        if svg.get('viewBox') != f'0 0 {w} {h}':
            errors.append(f'day{day}: incorrect SVG viewBox')
        image = ROOT / conf['image']
        if conf['image'] != f'assets/maps/day{day}-sepia.jpg' or f'src="../{conf["image"]}"' not in content:
            errors.append(f'day{day}: 3D and static fallback do not share sepia background')
        if hashlib.sha256(image.read_bytes()).hexdigest() != conf['sha256'] or image.stat().st_size != conf['bytes']:
            errors.append(f'day{day}: background hash or byte size mismatch')
        with Image.open(image) as im:
            if im.size != (w, h):
                errors.append(f'day{day}: background dimensions mismatch')
            # Lossy JPEG has tiny quantization errors; sample uniformly and allow
            # 3 levels while rejecting multicolored backgrounds.
            sample_image = im.convert('RGB').resize((200, 125))
            samples = [sample_image.getpixel((x,y)) for y in range(125) for x in range(200)]
            warm = sum(r + 3 >= g and g + 3 >= b for r, g, b in samples) / len(samples)
            if warm < .995:
                errors.append(f'day{day}: background is not a single warm palette ({warm:.2%})')
        ids = [row[0] for row in accepted]
        if [p['id'] for p in conf['points']] != ids or panel['ids'] != ids or panel['name'] != 'main':
            errors.append(f'day{day}: incorrect marker order or unwanted inset')
        if len(conf['points']) != len(accepted) or len(list(svg.iter('circle'))) != len(accepted):
            errors.append(f'day{day}: unexpected or missing points')
        if conf['board'] != {'width': 16, 'height': 16 * h / w, 'surfaceY': .22}:
            errors.append(f'day{day}: incorrect board dimensions')
        if conf['color'] != COLORS[day]:
            errors.append(f'day{day}: incorrect day color')
        max_error = 0
        for number, (key, lon, lat) in enumerate(accepted, 1):
            matches = [p for p in conf['points'] if p['id'] == key]
            dots = [n for n in svg.iter('circle') if n.get('data-place') == key]
            if len(matches) != 1 or len(dots) != 1:
                errors.append(f'day{day}/{key}: point missing or duplicated'); continue
            p, dot = matches[0], dots[0]
            if (p['lon'], p['lat']) != (lon, lat) or p['number'] != number or p['name'] != NAMES[key] or p['subtitle'] != SUBTITLES.get(key, ''):
                errors.append(f'day{day}/{key}: coordinate, name, number or subtitle changed')
            x, y = projected(lon, lat, panel)
            px, py = p['pixel']
            bx, by, bz = p['board']
            back_x = (bx / conf['board']['width'] + .5) * w
            back_y = (bz / conf['board']['height'] + .5) * h
            sx, sy = float(dot.get('cx')), float(dot.get('cy'))
            deltas = [math.hypot(px-x, py-y), math.hypot(back_x-x, back_y-y), math.hypot(sx-x, sy-y), math.hypot(back_x-sx, back_y-sy)]
            error = max(deltas); max_error = max(max_error, error)
            if error > 3 or by != .22 or not (0 <= x <= w and 0 <= y <= h) or dot.get('transform'):
                errors.append(f'day{day}/{key}: incorrect pixel/board/SVG position ({error:.4f} px)')
            labels = [n for n in svg.iter('g') if n.get('data-label') == key]
            if len(labels) != 1 or NAMES[key] not in ''.join(labels[0].itertext()):
                errors.append(f'day{day}/{key}: missing fallback label')
            print(f'day{day}/{number} {NAMES[key]} ({key}): lon={lon}, lat={lat}; pixel=({x:.3f},{y:.3f}); board=({bx:.6f},{by:.2f},{bz:.6f}); SVG/3D error={error:.4f}px')
        routes = [p for p in svg.iter('path') if p.get('data-from')]
        pairs = list(zip(ids, ids[1:]))
        if [(p.get('data-from'), p.get('data-to')) for p in routes] != pairs or [(p['from'], p['to']) for p in conf['routes']] != pairs:
            errors.append(f'day{day}: route order mismatch')
        for index, (a, b) in enumerate(pairs):
            kind = 'metro' if day == 1 and a == 'longyang' else 'sequence'
            if conf['routes'][index]['type'] != kind or kind not in routes[index].get('class', '').split():
                errors.append(f'day{day}/{a}: incorrect route type')
            label = '地鐵 2 號線' if kind == 'metro' else ''
            if conf['routes'][index]['label'] != label:
                errors.append(f'day{day}/{a}: incorrect route caption')
        if day == 1 and '地鐵 2 號線' not in content:
            errors.append('day1: missing metro label')
        if day == 2 and '地鐵 9 號線・七寶站' not in content:
            errors.append('day2: missing Qibao subway caption')
        if day == 3 and '蘇州河' not in content:
            errors.append('day3: missing Suzhou River subtitle')
        if bool(conf['airport']) != (day in (1, 3)) or ('往浦東機場' in content) != (day in (1, 3)):
            errors.append(f'day{day}: airport edge arrow mismatch')
        for required in ('class="day-map-fallback"', 'class="day-map-labels"', '線條只表示前後順序，不是實際路徑', 'https://www.openstreetmap.org/copyright', '© OpenStreetMap contributors'):
            if required not in content:
                errors.append(f'day{day}: missing {required}')
        for action in ('zoom-in', 'zoom-out', 'reset', 'enable'):
            if not re.search(rf'<button\b[^>]*data-map-action="{action}"[^>]*aria-label="[^"]+"', content):
                errors.append(f'day{day}: missing accessible {action} button')
        ox, oy = panel['origin']; z = panel['zoom']; pw, ph = panel['width'], panel['height']
        required_tiles = {(z, x, y) for x in range(ox // 256, (ox + pw - 1) // 256 + 1) for y in range(oy // 256, (oy + ph - 1) // 256 + 1)}
        if required_tiles != {tuple(t) for t in panel['tiles']}:
            errors.append(f'day{day}: cached tile coverage mismatch')
        for tile in required_tiles:
            if not (ROOT / 'evidence/tiles-cache' / '{}-{}-{}.png'.format(*tile)).is_file():
                errors.append(f'day{day}: missing cached tile {tile}')
        cached_tiles.update(required_tiles)
        if not math.isclose(w / h, panel['width'] / panel['height'], abs_tol=1e-12):
            errors.append(f'day{day}: stretched map ratio')
        print(f'day{day}: {len(accepted)} points; {w}x{h}; max error={max_error:.4f}px; warm palette={warm:.2%}; {image.stat().st_size} bytes; sha256={conf["sha256"]}')
    if manifest['round6']['downloaded_tiles'] != 0 or len(cached_tiles) != manifest['round6']['unique_cached_tiles']:
        errors.append('Round-six cached tile or download count mismatch')
    print(f'Cached tiles used: {len(cached_tiles)}; downloads: 0; maximum accepted equivalent error: 3px')
    for error in errors:
        print('FAIL:', error)
    print('verify_day_maps: ' + ('FAIL' if errors else 'PASS'))
    return bool(errors)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, IndexError, TypeError, ET.ParseError) as error:
        print(f'verify_day_maps: FAIL ({error})'); sys.exit(1)
