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
# Accepted WGS84 coordinates and timeline numbering, independent of generator functions.
EXPECTED = {
    1: [('longyang', 121.55335, 31.2042), ('nanjing', 121.48015, 31.24025),
        ('yuyuan', 121.48775, 31.22892), ('bund', 121.4860368, 31.2403257),
        ('peoples-square', 121.4719913, 31.2329981), ('peace-hotel', 121.4837495, 31.2414194), ('laozhengxing', 121.4756444, 31.2351312)],
    2: [('qibao', 121.35014, 31.15387), ('tianzifang', 121.4641, 31.21023),
        ('jianguo', 121.4641173, 31.211272), ('ruijin-road', 121.4614703, 31.2129153),
        ('bookcity', 121.476964, 31.2352897), ('nanjing', 121.48015, 31.24025),
        ('bund', 121.4860368, 31.2403257)],
    3: [('shuangliao', 121.5122493, 31.2720434), ('jialing-road', 121.4292655, 31.1439386),
        ('sihang', 121.46663, 31.24222), ('jingan-hotel', 121.4486843, 31.2464778)],
}
NUMBERS = {1: [None, '1', '2–5', '6', '7', '8', '9'], 2: ['2–4', '5', '5', '5', '6–7', '8', '8'], 3: ['1', '3', '4', '5–6']}
NAMES = {'bund': '外灘', 'peoples-square': '人民廣場', 'peace-hotel': '和平飯店', 'longyang': '龍陽路', 'nanjing': '南京東路', 'yuyuan': '豫園',
         'laozhengxing': '老正興（福州路）', 'qibao': '七寶老街', 'tianzifang': '田子坊',
         'jianguo': '建國中路', 'ruijin-road': '瑞金路', 'bookcity': '上海書城（福州路）',
         'shuangliao': '雙遼支路', 'jialing-road': '嘉陵路', 'sihang': '四行倉庫', 'jingan-hotel': '上海靜安洲際酒店'}
SUBTITLES = {'yuyuan': '綠波廊、南翔饅頭店、豫園老街', 'qibao': '地鐵 9 號線・七寶站', 'sihang': '蘇州河'}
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
    places = {p['id']: p for p in json.loads((ROOT / 'assets/map-places.json').read_text())['places']}
    for key in ['bund', 'peoples-square', 'peace-hotel', 'jingan-hotel']:
        if places[key].get('itineraryOnly') is not True:
            errors.append(f'{key}: missing itinerary-only flag')
    # Re-read downloaded official OSM data, including way membership, instead of
    # accepting coordinates copied into the manifest as evidence.
    for area, key, node_id, way_id, accepted_name in [('bund', 'bund', '11290954427', None, '外滩'), ('peoples-square', 'peoples-square', '5016693622', '404709025', '人民广场'), ('bund', 'peace-hotel', '1883880205', '177998987', '和平饭店')]:
        osm = ET.parse(ROOT / f'evidence/round8-osm-{area}.xml').getroot()
        node = osm.find(f"node[@id='{node_id}']")
        obj = osm.find(f"way[@id='{way_id}']") if way_id else node
        tags = {t.get('k'): t.get('v') for t in obj.findall('tag')}
        if tags.get('name') != accepted_name or (float(node.get('lon')), float(node.get('lat'))) != (places[key]['lon'], places[key]['lat']):
            errors.append(f'{key}: OSM name or raw coordinates differ')
        if way_id and node_id not in [n.get('ref') for n in obj.findall('nd')]:
            errors.append(f'{key}: representative node outside source way')
        if places[key]['source'] != f'https://www.openstreetmap.org/{obj.tag}/{obj.get("id")}':
            errors.append(f'{key}: incorrect source object URL')
    hotel = ET.parse(ROOT / 'evidence/round9b-osm-hotel.xml').getroot().find("node[@id='6448941985']")
    tags = {t.get('k'): t.get('v') for t in hotel.findall('tag')}
    if (tags.get('name:en'), tags.get('tourism')) != ("Intercontinental Shanghai Jing' An", 'hotel'):
        errors.append('hotel: official OSM name/type mismatch')
    if (float(hotel.get('lon')), float(hotel.get('lat'))) != (places['jingan-hotel']['lon'], places['jingan-hotel']['lat']):
        errors.append('hotel: official OSM coordinate mismatch')
    if places['jingan-hotel']['source'] != 'https://www.openstreetmap.org/node/6448941985':
        errors.append('hotel: source object mismatch')
    for day, accepted in EXPECTED.items():
        timeline = re.search(rf'<ol\b[^>]*class="itinerary-timeline"[^>]*data-day="{day}"[^>]*>(.*?)</ol>', page, re.S)
        expected_count = {1: 10, 2: 8, 3: 6}[day]
        stops = re.findall(r'<li\b[^>]*data-stop="(\d+)"[^>]*>(.*?)</li>', timeline[1], re.S) if timeline else []
        if [int(n) for n, _ in stops] != list(range(1, expected_count + 1)):
            errors.append(f'day{day}: missing or unordered timeline stations')
        stop_text = {n: re.sub(r'<[^>]+>', '', body) for n, body in stops}
        station_words = {1: {'1': '南京東路', '2': '豫園', '3': '綠波廊', '4': '南翔饅頭店', '5': '豫園老街', '6': '外灘', '7': '人民廣場', '8': '和平飯店', '9': '老正興'},
                         2: {'2': '七寶老街', '5': '田子坊', '6': '上海書城', '8': '南京東路、外灘'},
                         3: {'1': '雙遼支路', '3': '嘉陵市場', '4': '四行倉庫', '5': '霸王茶姬（飯店後面）', '6': '回飯店拿行李'}}[day]
        for number, word in station_words.items():
            if word not in stop_text.get(number, ''):
                errors.append(f'day{day}/{number}: timeline location mismatch for {word}')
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
        seen_numbers = set()
        for number, (key, lon, lat) in zip(NUMBERS[day], accepted):
            matches = [p for p in conf['points'] if p['id'] == key]
            dots = [n for n in svg.iter('circle') if n.get('data-place') == key]
            if len(matches) != 1 or len(dots) != 1:
                errors.append(f'day{day}/{key}: point missing or duplicated'); continue
            p, dot = matches[0], dots[0]
            if p.get('source') != places[key]['source']:
                errors.append(f'day{day}/{key}: missing or changed coordinate source')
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
            show_number = number not in seen_numbers
            seen_numbers.add(number)
            if p.get('showNumber') != show_number:
                errors.append(f'day{day}/{key}: duplicate or missing number badge')
            label_number = str(number) if number is not None else '轉乘'
            prefix = label_number + '　' if show_number else ''
            if len(labels) == 1 and not ''.join(labels[0].itertext()).strip().startswith(prefix + NAMES[key]):
                errors.append(f'day{day}/{key}: static label number mismatch')
            if f'<span>{prefix}{NAMES[key]}' not in content:
                errors.append(f'day{day}/{key}: numbered stop list mismatch')
            print(f'day{day}/{label_number} → {NAMES[key]} ({key}): lon={lon}, lat={lat}; pixel=({x:.3f},{y:.3f}); board=({bx:.6f},{by:.2f},{bz:.6f}); SVG/3D error={error:.4f}px; source={p["source"]}')
        if day == 3 and '<span>5–6　上海靜安洲際酒店、霸王茶姬</span>' not in content:
            errors.append('day3: missing combined hotel/tea stop list entry')
        label_boxes = []
        for label in (n for n in svg.iter('g') if n.get('data-label')):
            lx, ly = map(float, re.fullmatch(r'translate\(([-.\d]+) ([-.\d]+)\)', label.get('transform')).groups())
            rect = label.find('rect'); lw, lh = float(rect.get('width')), float(rect.get('height'))
            if not (0 <= lx <= w - lw and 0 <= ly <= h - lh):
                errors.append(f'day{day}: fallback label off canvas')
            if any(lx < ax + aw and lx + lw > ax and ly < ay + ah and ly + lh > ay for ax, ay, aw, ah in label_boxes):
                errors.append(f'day{day}: fallback label overlap')
            label_boxes.append((lx, ly, lw, lh))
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
    if manifest['round9']['downloaded_tiles'] != 0 or len(cached_tiles) != manifest['round9']['unique_cached_tiles']:
        errors.append('Round-nine cached tile or download count mismatch')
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
