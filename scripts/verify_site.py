#!/usr/bin/env python3
"""Audit local resources, exact supplied artwork metadata, and asset integrity."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
import hashlib
import json
import struct
import xml.etree.ElementTree as ET
import re
import sys
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SLOTS = ('cover', 'day1', 'day2', 'day3')
PRIVATE_TOKENS = ('/' + 'Users' + '/', '@' + 'hotmail', '@' + 'gmail')
TEXT_SUFFIXES = {'.html', '.css', '.js', '.mjs', '.json', '.md', '.py', '.svg', '.txt', '.map'}


# Exact second-round content contract. These descriptions are supplied by Anthea.
ARTWORK_ALTS = {
    'cover': '水彩插畫：黃昏的外灘與陸家嘴天際線',
    'day1': '水彩插畫：一籠冒著熱氣的小籠包和一碟醋',
    'day2': '水彩插畫：水鄉老街的石拱橋與掛著紅燈籠的老屋',
    'day3': '水彩插畫：紅磚廠房與梧桐樹，旁邊是蘇州河',
    'taste-day2': '水彩插畫：一碗芝麻湯圓、一盤白切羊肉和一只茶壺',
    'taste-day3': '水彩插畫：蔥油餅、芝麻燒餅和一碗湯麵',
}
PRINT_ALTS = {
    'cover': '復古版畫風插畫：黃昏的外灘，隔著黃浦江是東方明珠與上海中心，江上有一艘亮燈的船',
    'day1': '復古版畫風插畫：亮著燈的江南園林樓閣與牆頂的龍，前景是一籠小籠包',
    'day2': '復古版畫風插畫：水鄉老街的水道與石拱橋，兩岸掛著紅燈籠，岸邊有垂柳和殘荷',
    'day3': '復古版畫風插畫：夕陽下的蘇州河，岸邊是紅磚老房子和金黃的銀杏，前景一隻手拿著蔥油餅',
}
PHOTO_ALTS = {
    'd1-yuyuan-night': '夜裡亮燈的豫園商城樓閣，紅色飛簷襯著深藍的天',
    'd1-yanduxian': '一大碗奶白色的醃篤鮮，湯面撒著蔥花',
    'd1-huntun': '煎得金黃的餛飩，上面撒了蔥花',
    'd1-doumiao': '一盤翠綠的炒豆苗',
    'd1-shanyu': '醬色濃亮的炒鱔魚',
    'd1-bund-signal-tower': '夜裡打上燈光的外灘信號塔，兩旁是銀杏',
    'd1-lujiazui-night': '隔著黃浦江看陸家嘴夜景，江上有一艘亮著燈的遊船',
    'd2-qibao-water': '七寶老街的水道，兩岸是掛著紅燈籠的老屋，遠處一座石拱橋',
    'd2-qibao-street': '七寶老街上空掛著成串的彩色魚燈',
    'd2-tangyuan': '店門口一大鍋正在煮的湯圓',
    'd2-caotoubing': '手上拿著一塊煎得焦香的草頭餅',
    'd2-haitanggao': '紙袋裡咬開的海棠糕，露出紅豆餡',
    'd2-mutton': '一盤白切羊肉拼盤',
    'd2-weixiangzhai-noodle': '味香齋的拌麵，淋了醬和辣油、撒上蔥花',
    'd2-porkchop': '炸得金黃的豬排，旁邊一碟蘸醬',
    'd3-congyoubing': '手上拿著剛買的蔥油餅，切面露出滿滿的蔥',
    'd3-shengjian': '紙碗裡的生煎包和一只鍋貼',
    'd3-sihang': '四行倉庫的西牆，牆面留著彈孔，前方是晉元紀念廣場的石碑',
    'd3-suzhou-creek': '晴天的蘇州河，河邊是高樓和一座橋',
    'd3-suzhou-creek-sunset': '夕陽下的蘇州河，岸邊有老房子和銀杏',
}
EXPECTED_IMAGES = {f'assets/postcards/{name}.png': alt for name, alt in ARTWORK_ALTS.items()}
EXPECTED_IMAGES.update({f'assets/photos/{name}.jpg': alt for name, alt in PHOTO_ALTS.items()})
ITINERARY_IMAGES = {f'assets/postcards-print/{name}.jpg': alt for name, alt in PRINT_ALTS.items()}
ITINERARY_IMAGES.update({f'assets/photos/{name}.jpg': alt for name, alt in PHOTO_ALTS.items()})


# Station assignment is an independent acceptance contract, not generator data.
STATION_PHOTOS = {
    (1, 5): ['d1-yuyuan-night'],
    (1, 6): ['d1-bund-signal-tower', 'd1-lujiazui-night'],
    (1, 9): ['d1-yanduxian', 'd1-huntun', 'd1-doumiao', 'd1-shanyu'],
    (2, 2): ['d2-qibao-water', 'd2-qibao-street', 'd2-tangyuan', 'd2-caotoubing', 'd2-haitanggao'],
    (2, 3): ['d2-mutton'],
    (2, 7): ['d2-weixiangzhai-noodle', 'd2-porkchop'],
    (3, 1): ['d3-congyoubing'],
    (3, 3): ['d3-shengjian'],
    (3, 4): ['d3-sihang', 'd3-suzhou-creek', 'd3-suzhou-creek-sunset'],
}


def audit_station_photos(content, errors):
    seen = []
    for day, expected_count in ((1, 10), (2, 8), (3, 6)):
        timelines = re.findall(rf'<ol class="itinerary-timeline" data-day="{day}"[^>]*>(.*?)</ol>', content, re.S)
        if len(timelines) != 1:
            errors.append(f'day{day} 缺少唯一時間軸'); continue
        stops = re.findall(r'<li class="itinerary-stop" data-stop="(\d+)">(.*?)</li>', timelines[0], re.S)
        if [int(n) for n, _ in stops] != list(range(1, expected_count + 1)):
            errors.append(f'day{day} 站點編號不符')
        for number, fragment in stops:
            parser = SiteHTML(); parser.feed(fragment)
            photos = [Path(image['src']).stem for image in parser.images]
            if photos != STATION_PHOTOS.get((day, int(number)), []):
                errors.append(f'day{day}/{number} 照片對應不符')
            seen.extend(photos)
    if len(seen) != 20 or set(seen) != set(PHOTO_ALTS):
        errors.append('站點照片必須20張各一次')
    if 'photo-wall' in content or 'photo-section' in content:
        errors.append('行程版仍有每日相片牆')
    print(f'行程版照片站點對應：{len(seen)}/20；逐站比對且每張各一次')


def image_dimensions(path):
    """Read PNG, JPEG SOF, or SVG viewBox dimensions using only the stdlib."""
    data = path.read_bytes()
    if data.startswith(b'\x89PNG\r\n\x1a\n'):
        return struct.unpack('>II', data[16:24])
    if data.startswith(b'\xff\xd8'):
        offset = 2
        while offset < len(data):
            if data[offset] != 0xFF:
                raise ValueError(f'無法讀取 JPEG 標記：{path.name}')
            while data[offset] == 0xFF:
                offset += 1
            marker = data[offset]
            offset += 1
            if marker in {0xD8, 0xD9, 0x01} or 0xD0 <= marker <= 0xD7:
                continue
            length = struct.unpack('>H', data[offset:offset + 2])[0]
            if marker in {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}:
                height, width = struct.unpack('>HH', data[offset + 3:offset + 7])
                return width, height
            if length < 2 or marker == 0xDA:
                break
            offset += length
    if path.suffix == '.svg':
        svg = ET.fromstring(data)
        viewbox = svg.get('viewBox', '').replace(',', ' ').split()
        if len(viewbox) == 4:
            return tuple(float(value) for value in viewbox[2:])
        return float(svg.get('width', '0')), float(svg.get('height', '0'))
    raise ValueError(f'無法讀取圖檔尺寸：{path.relative_to(ROOT)}')


def site_relative(ref, owner):
    parts = urlsplit(ref)
    if parts.scheme or parts.netloc or not parts.path:
        return ''
    path = (owner.parent / unquote(parts.path)).resolve()
    return str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else ''


def audit_images(images, owner, errors):
    is_itinerary = owner.parent == ROOT / 'itinerary'
    expected = ITINERARY_IMAGES if is_itinerary else EXPECTED_IMAGES
    seen = set()
    valid_sizes = valid_alts = 0
    photo_order = []
    for image in images:
        src = site_relative(image.get('src', ''), owner)
        if not image.get('alt', '').strip():
            errors.append(f'圖片缺少非空 alt：{src}')
        if is_itinerary and (src.startswith('assets/postcards/') or 'taste-image' in image.get('class', '').split()):
            errors.append(f'行程版不可引用水彩主圖或食物小圖：{src}')
        if src in expected:
            seen.add(src)
            if image.get('alt') != expected[src]:
                errors.append(f'圖片 alt 與派工單不一致：{src}')
            else:
                valid_alts += 1
            if src.startswith('assets/photos/'):
                photo_order.append(src)
            else:
                fallback = site_relative(image.get('data-fallback', ''), owner)
                if not re.fullmatch(r'assets/placeholders/(cover|day1|day2|day3)\.svg', fallback) or not (ROOT / fallback).is_file():
                    errors.append(f'插畫缺少本地 SVG 備援：{src}')
        width, height = image.get('width', ''), image.get('height', '')
        if not width.isdigit() or not height.isdigit() or min(int(width or 0), int(height or 0)) < 1:
            errors.append(f'圖片缺少有效 width / height：{src}')
        elif src and not urlsplit(src).scheme and not urlsplit(src).netloc:
            path = (ROOT / unquote(urlsplit(src).path)).resolve()
            if path.is_relative_to(ROOT) and path.is_file():
                if (int(width), int(height)) != image_dimensions(path):
                    errors.append(f'圖片 width / height 不等於原圖尺寸：{src}')
                else:
                    valid_sizes += 1
        if image.get('decoding') != 'async':
            errors.append(f'圖片缺少 decoding="async"：{src}')
        # Only the cover and static map are eligible for first-screen eager loading.
        if src not in {'assets/postcards/cover.png', 'assets/postcards-print/cover.jpg', 'assets/map-static.svg'} and image.get('loading') != 'lazy':
            errors.append(f'非首屏圖片缺少 loading="lazy"：{src}')
    for src in expected.keys() - seen:
        errors.append(f'{owner.relative_to(ROOT)} 未引用派工單圖檔：{src}')
    order = [name for photos in STATION_PHOTOS.values() for name in photos] if is_itinerary else PHOTO_ALTS
    expected_order = [f'assets/photos/{name}.jpg' for name in order]
    if photo_order != expected_order:
        errors.append('相片牆照片順序或張數與派工單不一致。')
    print(f'{owner.relative_to(ROOT)}：{len(expected)} 張素材引用：{len(seen)}/{len(expected)}；精確 alt：{valid_alts} 個圖位；原圖尺寸：{valid_sizes}/{len(images)}')


def audit_integrity(errors):
    baseline = {}
    for line in (ROOT / 'evidence/assets-sha256.txt').read_text(encoding='utf-8').splitlines():
        if not line.strip():
            continue
        match = re.fullmatch(r'([0-9a-f]{64})\s+(\d+)\s+(assets/(?:photos|postcards)/[^/]+)', line)
        if not match:
            errors.append('素材 SHA-256 清單格式錯誤。')
            continue
        digest, size, relative = match.groups()
        if relative in baseline:
            errors.append(f'素材 SHA-256 清單重複：{relative}')
        baseline[relative] = (digest, int(size))
    if set(baseline) != set(EXPECTED_IMAGES):
        errors.append('素材 SHA-256 清單必須剛好包含派工單的 26 張圖。')
    actual = {str(path.relative_to(ROOT)) for folder in ('photos', 'postcards')
              for path in (ROOT / 'assets' / folder).iterdir()
              if path.is_file() and path.suffix.lower() in {'.png', '.jpg'}}
    if actual != set(EXPECTED_IMAGES):
        errors.append('素材目錄的 PNG/JPG 清單與派工單不一致。')
    passed = 0
    for relative, (digest, size) in baseline.items():
        path = ROOT / relative
        if not path.is_file():
            errors.append(f'原始素材消失：{relative}')
            continue
        data = path.read_bytes()
        if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
            errors.append(f'原始素材位元組數或 SHA-256 改變：{relative}')
        else:
            passed += 1
    print(f'原始素材位元組數與 SHA-256：{passed}/26 通過')
    round6 = json.loads((ROOT / 'evidence/round6-baseline.json').read_text())
    protected = ['index.html', 'assets/style.css'] + [f'assets/postcards-print/{slot}.jpg' for slot in SLOTS]
    unchanged = 0
    for relative in protected:
        original = round6.get(relative)
        path = ROOT / relative
        if original is None or not path.is_file():
            errors.append(f'缺少第六輪開工快照或保護檔案：{relative}')
            continue
        data = path.read_bytes()
        if len(data) != original['bytes'] or hashlib.sha256(data).hexdigest() != original['sha256']:
            errors.append(f'第六輪唯讀檔案與開工快照不一致：{relative}')
        else:
            unchanged += 1
        if relative.startswith('assets/postcards-print/') and image_dimensions(path) != (1536, 1024):
            errors.append(f'版畫圖尺寸必須為 1536×1024：{relative}')
    print(f'第六輪版畫 4 圖與心得 HTML/CSS 開工 SHA-256：{unchanged}/6 未變更')


class SiteHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs = []
        self.figures = {}
        self.current = None
        self.styles = []
        self.images = []
        self.region = None
        self.anchor = None
        self.links = []
        self.ids = set()
        self.external_links = []
        self.resource_refs = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get('id'):
            self.ids.add(attrs['id'])
        if tag in {'header', 'footer'}:
            self.region = tag
        if tag == 'a':
            self.anchor = {'attrs': attrs, 'region': self.region, 'text': ''}
        if tag == 'figure':
            self.current = attrs.get('data-postcard')
            if self.current:
                self.figures.setdefault(self.current, [])
        if tag == 'img':
            self.images.append(attrs)
        if tag == 'img' and self.current:
            self.figures[self.current].append(attrs)
        for name in ('src', 'href', 'poster', 'data-src', 'data-fallback'):
            if attrs.get(name):
                self.refs.append(attrs[name])
                if tag == 'a' and name == 'href':
                    if urlsplit(attrs[name]).scheme or urlsplit(attrs[name]).netloc:
                        self.external_links.append(attrs)
                else:
                    self.resource_refs.append(attrs[name])
        if attrs.get('srcset'):
            self.refs.extend(part.strip().split()[0] for part in attrs['srcset'].split(','))
            self.resource_refs.extend(part.strip().split()[0] for part in attrs['srcset'].split(','))
        if attrs.get('style'):
            self.styles.append(attrs['style'])

    def handle_data(self, data):
        if self.anchor is not None:
            self.anchor['text'] += data

    def handle_endtag(self, tag):
        if tag == 'a' and self.anchor is not None:
            self.links.append(self.anchor)
            self.anchor = None
        if tag in {'header', 'footer'}:
            self.region = None
        if tag == 'figure':
            self.current = None


def files_to_audit():
    files = []
    for name in ('index.html', 'README.md', 'REPORT.md', '.gitignore'):
        path = ROOT / name
        if path.is_file():
            files.append(path)
    for name in ('assets', 'vendor', 'scripts', 'itinerary'):
        path = ROOT / name
        if path.exists():
            files.extend(file for file in path.rglob('*') if file.is_file() and '__pycache__' not in file.parts)
    return files


def static_refs(path, content):
    """Return (reference, base) with browser-correct document/module resolution."""
    refs = []
    if path.suffix in {'.css', '.html'}:
        refs += [(ref, path.parent) for ref in re.findall(r'url\(\s*[\"\']?([^\)\"\']+)[\"\']?\s*\)', content)]
        refs += [(ref, path.parent) for ref in re.findall(r'@import\s+[\"\']([^\"\']+)[\"\']', content)]
    if path.suffix in {'.js', '.mjs'}:
        refs += [(ref, path.parent) for ref in re.findall(r'(?:\bfrom\s*|\bimport\s*(?:\(\s*)?)[\"\']([^\"\']+)[\"\']', content)]
        refs += [(ref, path.parent) for ref in re.findall(r'\bnew\s+URL\(\s*[\"\']([^\"\']+)[\"\']\s*,\s*import\.meta\.url\s*\)', content)]
        refs += [(ref, ROOT) for ref in re.findall(r'\bfetch\(\s*[\"\']([^\"\']+)[\"\']', content)]
        refs += [(ref, ROOT) for ref in re.findall(r'\.src\s*=\s*[\"\']([^\"\']+)[\"\']', content)]
    return refs


def main():
    errors = []
    pages = {}
    external_count = 0
    copyright_url = 'https://www.openstreetmap.org/copyright'
    for name in ('index.html', 'itinerary/index.html'):
        page = ROOT / name
        content = page.read_text(encoding='utf-8')
        parser = SiteHTML()
        parser.feed(content)
        pages[page] = parser
        resources = [ref for ref in parser.resource_refs if urlsplit(ref).scheme in {'http','https'} or urlsplit(ref).netloc]
        external_count += len(resources)
        for ref in resources:
            errors.append(f'{name} 外部資源：{ref}')
        for link in parser.external_links:
            if link.get('href') != copyright_url or 'noopener' not in link.get('rel','').split():
                errors.append(f'{name} 未授權對外連結或缺少 noopener')
    print(f'兩頁 HTML 外部資源：{external_count} 筆；對外連結僅允許 OSM copyright')

    reference_count = 0
    def check_reference(ref, owner, base=None):
        nonlocal reference_count
        ref = ref.strip()
        parts = urlsplit(ref)
        # Offline Node checks use built-in modules, not downloadable site resources.
        # Keep this narrow: only scripts/, exact builtins used here, no query/fragment.
        if (owner.parent == ROOT / 'scripts' and parts.scheme == 'node'
                and parts.path in {'assert/strict', 'fs', 'fs/promises', 'vm', 'url', 'child_process'}
                and not (parts.netloc or parts.query or parts.fragment)):
            return
        if parts.netloc or parts.scheme in {'http', 'https'}:
            errors.append(f'外部資源或連結：{owner.relative_to(ROOT)} → {ref}')
            return
        if parts.path.startswith('/'):
            errors.append(f'禁止以 / 開頭的資源路徑：{owner.relative_to(ROOT)} → {ref}')
            return
        if parts.scheme:
            if parts.scheme not in {'data', 'blob'}:
                errors.append(f'外部協定資源或連結：{owner.relative_to(ROOT)} → {ref}')
            return
        if not parts.path:
            if parts.fragment and owner in pages and unquote(parts.fragment) not in pages[owner].ids:
                errors.append(f'頁內錨點不存在：{owner.relative_to(ROOT)} → {ref}')
            return
        if '${' in ref:
            errors.append(f'未能靜態解析的本地引用：{owner.relative_to(ROOT)} → {ref}')
            return
        # ES bare specifiers need an import map; this project uses local imports only.
        base = owner.parent if base is None else base
        target = base / unquote(parts.path)
        target = target.resolve()
        reference_count += 1
        if not target.is_relative_to(ROOT):
            errors.append(f'本地引用超出網站目錄：{owner.relative_to(ROOT)} → {ref}')
        elif not target.is_file() and not (target.is_dir() and (target / 'index.html').is_file()):
            errors.append(f'本地引用不存在：{owner.relative_to(ROOT)} → {ref}')

    edition_count = 0
    for page, parser in pages.items():
        for ref in parser.refs:
            if ref != copyright_url:
                check_reference(ref, page)
        for style in parser.styles:
            for ref, base in static_refs(page, style):
                check_reference(ref, page, base)
        for region in ('header', 'footer'):
            for label, target in (('心得版', ROOT / 'index.html'), ('行程版', ROOT / 'itinerary/index.html')):
                links = [link for link in parser.links if link['region'] == region and link['text'].strip() == label]
                if len(links) != 1:
                    errors.append(f'{page.relative_to(ROOT)} {region} 必須恰有一個「{label}」連結。')
                    continue
                attrs = links[0]['attrs']
                actual = site_relative(attrs.get('href', ''), page)
                expected_current = 'page' if page == target else None
                if actual != str(target.relative_to(ROOT)) or attrs.get('aria-current') != expected_current:
                    errors.append(f'{page.relative_to(ROOT)} {region} 的「{label}」連結目的地或 aria-current 錯誤。')
                else:
                    edition_count += 1
    print(f'兩頁頁首頁尾版本連結與 aria-current：{edition_count}/8 通過')
    files = files_to_audit()
    text_files = []
    for path in files:
        if path.suffix not in TEXT_SUFFIXES and path.name not in {'.gitignore', 'LICENSE'}:
            continue
        text = path.read_text(encoding='utf-8', errors='replace')
        text_files.append(path)
        for token in PRIVATE_TOKENS:
            if token.casefold() in text.casefold():
                errors.append(f'禁止的個人資訊字串出現在：{path.relative_to(ROOT)}')
        if path.suffix in {'.html', '.css', '.js', '.mjs'}:
            for ref, base in static_refs(path, text):
                check_reference(ref, path, base)
        if path.suffix in {'.css', '.js', '.mjs'} and path.is_relative_to(ROOT / 'assets'):
            for pattern in (r'innerHTML', r'\beval\s*\(', r'\blocation\s*\.\s*(?:search|hash)\b', r'''\blocation\s*\[\s*['"](?:search|hash)['"]\s*\]'''):
                if re.search(pattern, text):
                    errors.append(f'前端禁止 API：{path.relative_to(ROOT)} → {pattern}')
    print(f'本地靜態引用：{reference_count} 筆')
    print(f'交付文字檔隱私掃描：{len(text_files)} 檔（source、_dispatch 與版本控制資料不屬交付物）')

    for filename, folder, suffix in (('postcards.json', 'postcards', 'png'), ('postcards-itinerary.json', 'postcards-print', 'jpg')):
        config_path = ROOT / 'assets' / filename
        config = json.loads(config_path.read_text(encoding='utf-8'))
        configured_count = 0
        if not isinstance(config, dict) or set(config) != set(SLOTS):
            errors.append(f'{filename} 必須恰好設定 cover、day1、day2、day3。')
        else:
            for slot, ref in config.items():
                expected_ref = f'assets/{folder}/{slot}.{suffix}'
                if ref != expected_ref:
                    errors.append(f'{filename} 與本輪指定插畫不一致：{slot}')
                    continue
                check_reference(ref, config_path, ROOT)
                configured_count += 1
        print(f'{filename} 獨立插畫設定：{configured_count}/4 張指定檔案')

    loader = ROOT / 'assets/main.js'
    loader_text = loader.read_text(encoding='utf-8') if loader.is_file() else ''
    if not all(ext in loader_text for ext in ('jpg', 'png', 'webp')):
        errors.append('main.js 未完整支援 jpg/png/webp。')
    if not ('postcard' in loader_text and ('catch' in loader_text or 'onerror' in loader_text or 'error' in loader_text)):
        errors.append('找不到插畫載入失敗的保留佔位處理。')
    if not all(token in loader_text for token in ('postcards.json', 'postcards-itinerary.json', 'itinerary-page')):
        errors.append('main.js 未依行程版使用獨立插畫設定。')
    for page, parser in pages.items():
        placeholders_passed = 0
        for slot in SLOTS:
            images = parser.figures.get(slot, [])
            expected_artwork = f'assets/postcards-print/{slot}.jpg' if page.parent == ROOT / 'itinerary' else f'assets/postcards/{slot}.png'
            valid = any('postcard-image' in image.get('class', '').split()
                        and site_relative(image.get('src', ''), page) == expected_artwork
                        and site_relative(image.get('data-fallback', ''), page) == f'assets/placeholders/{slot}.svg'
                        and (page.parent / image['data-fallback']).is_file()
                        and bool(image.get('alt')) for image in images)
            if valid and len(images) == 1:
                placeholders_passed += 1
            else:
                errors.append(f'{page.relative_to(ROOT)} 圖位 {slot} 缺少可讀取的 SVG 佔位圖、class 或 alt。')
        print(f'{page.relative_to(ROOT)}：四個圖位佔位機制：{placeholders_passed}/4 通過')
        audit_images(parser.images, page, errors)
    audit_integrity(errors)
    itinerary = (ROOT/'itinerary/index.html').read_text()
    audit_station_photos(itinerary, errors)
    interactive = json.loads((ROOT / 'assets/maps/manifest.json').read_text()).get('interactive', {})
    for day in (1,2,3):
        fragment = re.search(rf'<!-- day-map-{day}:start -->(.*?)<!-- day-map-{day}:end -->', itinerary, re.S)
        if not fragment:
            errors.append(f'day{day} 缺少路線地圖'); continue
        map_parser = SiteHTML(); map_parser.feed(fragment[1])
        images = [i for i in map_parser.images if i.get('src')==f'../assets/maps/day{day}-sepia.jpg']
        config = interactive.get(str(day), {})
        if len(images)!=1 or not images[0].get('alt') or images[0].get('width')!=str(config.get('width')) or images[0].get('height')!=str(config.get('height')) or not (ROOT/f'assets/maps/day{day}-sepia.jpg').is_file():
            errors.append(f'day{day} 底圖、alt 或尺寸不完整')
        credits = [l for l in map_parser.links if l['attrs'].get('href')==copyright_url and l['text']=='© OpenStreetMap contributors']
        if len(credits)!=1:
            errors.append(f'day{day} 缺少 OSM 出處')
        if day == 3 and ('嘉陵路' not in fragment[1] or 'jialing-road' not in fragment[1]):
            errors.append('day3 缺少嘉陵路標點')
    places = json.loads((ROOT/'assets/map-places.json').read_text())['places']
    original_places = json.loads((ROOT/'evidence/round5-before/map-places.json').read_text())['places']
    original_jialing = next(p for p in original_places if p['id'] == 'jialing-road')
    jialing = [p for p in places if p['id'] == 'jialing-road']
    if jialing != [original_jialing]:
        errors.append('兩頁共用地圖資料未原樣還原嘉陵路標點')
    if not all(token in loader_text for token in (
            "new URL('./map-places.json', import.meta.url)",
            "document.querySelector('#map-place-list')",
            'places.filter(place => place.days.includes(day)).map(place => place.name)',
            'createMap(places)')):
        errors.append('共用入口未將完整地圖資料傳給 3D 地圖與地名清單')
    original = json.loads((ROOT / 'evidence/round8-home-places.json').read_text())
    home_places = [p for p in places if not p.get('itineraryOnly')]
    if home_places != original['places']:
        errors.append('心得版使用的地點資料改變')
    lists = {str(day): '・'.join(p['name'] for p in home_places if day in p['days']) for day in (1, 2, 3)}
    if lists != original['lists']:
        errors.append('心得版地名清單改變')
    if 'data.places.filter(place => !place.itineraryOnly)' not in loader_text:
        errors.append('共用入口沒有隔離行程版專用地點')
    home_diff = subprocess.run(['git', 'diff', '--stat', '--', 'index.html'], cwd=ROOT, capture_output=True, text=True, check=True)
    if home_diff.stdout:
        errors.append('git diff --stat -- index.html 非空')
    print('心得版地點資料／三日地名清單與開工相同；git diff --stat -- index.html 為空')
    for page in pages:
        content = page.read_text()
        expected_loader = 'assets/main.js' if page.parent == ROOT else '../assets/main.js'
        if not re.search(rf'<script\b[^>]*src="{re.escape(expected_loader)}"', content):
            errors.append(f'{page.relative_to(ROOT)} 未載入共用地圖資料入口')
        for region in ('map-labels','map-place-list'):
            block = re.search(rf'<div id="{region}"[^>]*>(.*?)</div>', content, re.S)
            if block is None:
                errors.append(f'{page.relative_to(ROOT)} 缺少 {region} 容器')
            elif block[1].strip() and '嘉陵路' not in block[1]:
                errors.append(f'{page.relative_to(ROOT)} 寫死的 {region} 缺少嘉陵路')
    corrected = ROOT/'assets/maps/overview.svg'
    if not corrected.is_file() or '嘉陵路' not in corrected.read_text() or "new URL('./maps/overview.svg', import.meta.url)" not in loader_text:
        errors.append('共用靜態備援缺少或未還原嘉陵路')
    print('每日底圖／OSM 出處：3 張；嘉陵路標點存在於兩頁共用地圖資料與地名清單資料來源')
    print('提示：靜態檢查不取代瀏覽器的換圖、WebGL、可視性與網路實測。')
    for error in errors:
        print('FAIL:', error)
    print('verify_site: ' + ('FAIL' if errors else 'PASS'))
    return bool(errors)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, ET.ParseError, struct.error) as error:
        print(f'verify_site: FAIL ({error})')
        sys.exit(1)
