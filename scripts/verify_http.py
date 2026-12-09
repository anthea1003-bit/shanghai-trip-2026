#!/usr/bin/env python3
"""HTTP-only resource evidence; does not claim browser rendering or interaction."""
import json
from urllib.request import urlopen
from urllib.parse import urljoin, urlsplit
from verify_site import SiteHTML, ROOT, static_refs

BASE = 'http://127.0.0.1:8791/shanghai-trip-2026/'
records = []
seen = {}

def fetch(url):
    if url in seen:
        return seen[url]
    if not url.startswith(BASE):
        raise ValueError('Resource escaped project prefix: '+url)
    with urlopen(url, timeout=15) as response:
        content = response.read()
        assert response.status == 200
        records.append({'path':url.removeprefix(BASE), 'status':response.status, 'bytes':len(content)})
        seen[url] = content.decode() if response.headers.get_content_type() in {'text/html', 'text/css', 'text/javascript', 'application/javascript', 'application/json'} else None
        return seen[url]

for page in ('index.html', 'itinerary/index.html'):
    text = fetch(BASE+page)
    parser = SiteHTML(); parser.feed(text)
    for ref in parser.refs:
        if ref.startswith('#'):
            continue
        fetch(urljoin(BASE+page, ref))
# Shared module graph, configuration data, and configured artwork.
for rel in ('assets/main.js', 'assets/map.js', 'vendor/three/three.module.min.js', 'vendor/three/three.core.min.js', 'assets/style.css', 'assets/itinerary.css'):
    path = ROOT / rel
    fetch(BASE+rel)
    for ref, base in static_refs(path, path.read_text()):
        relative = str((base / ref).resolve().relative_to(ROOT))
        fetch(urljoin(BASE, relative))
for rel in ('assets/postcards.json', 'assets/map-places.json'):
    fetch(BASE+rel)
config = json.loads((ROOT/'assets/postcards.json').read_text())
for ref in config.values():
    if ref:
        fetch(BASE+ref)
result={'scope':'HTTP resource checks only; browser verification unavailable', 'prefix':'/shanghai-trip-2026/', 'requests':records, 'passed':len(records)}
(ROOT/'evidence/round3-subpath-http.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(f'子路徑 HTTP：{len(records)}/{len(records)} 回應 200；包含兩頁、相互連結目標、圖檔、共用 JS/CSS/JSON；不代表瀏覽器驗收。')
