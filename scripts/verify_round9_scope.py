#!/usr/bin/env python3
"""Verify 09b preserves protected files and changes only authorized prose."""
from pathlib import Path
import hashlib
import json
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def head(name):
    return subprocess.check_output(['git', 'show', 'HEAD:' + name], cwd=ROOT)


def main():
    baseline = json.loads((ROOT / 'evidence/round9b-baseline.json').read_text())
    for name, digest in baseline['protected'].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
    original = json.loads(head('assets/map-places.json'))['places']
    current = json.loads((ROOT / 'assets/map-places.json').read_text())['places']
    assert current[:-1] == original, 'Existing locations changed'
    assert len(current) == len(original) + 1
    assert current[-1]['id'] == 'jingan-hotel' and current[-1]['itineraryOnly'] is True
    assert current[-1]['days'] == [3]
    allowed = {'itinerary/index.html', 'assets/day-map.js', 'assets/itinerary.css',
               'assets/map-places.json', 'assets/map-research.md', 'README.md', 'REPORT.md'}
    changes = subprocess.check_output(['git', 'diff', '--name-only'], cwd=ROOT, text=True).splitlines()
    for name in changes:
        assert name in allowed or name.startswith(('scripts/', 'assets/maps/', 'evidence/')) or name in baseline['protected'], name
    for name in ['index.html', 'assets/main.js', 'assets/map.js', 'assets/style.css', 'assets/maps/overview.svg']:
        assert (ROOT / name).read_bytes() == head(name), name
    before = head('itinerary/index.html').decode()
    after = (ROOT / 'itinerary/index.html').read_text()
    after = after.replace('<p class="lodging-note">住宿：上海靜安洲際酒店。</p>', '')
    after = after.replace('味香齋（上海書城旁）晚餐：', '味香齋晚餐：').replace('喝霸王茶姬（飯店後面）。', '喝霸王茶姬。')
    maps = r'<!-- day-map-\d:start -->.*?<!-- day-map-\d:end -->'
    assert re.sub(maps, '', after, flags=re.S) == re.sub(maps, '', before, flags=re.S), 'Unexpected prose/HTML changes outside maps'
    for day in (1, 2, 3):
        name = f'assets/maps/day{day}-sepia.jpg'
        assert (ROOT / name).read_bytes() == head(name), 'Background changed: ' + name
    protected_diff = subprocess.check_output(['git', 'diff', '--stat', '--', 'index.html', 'assets/photos', 'assets/postcards', 'assets/postcards-print'], cwd=ROOT, text=True)
    assert not protected_diff, protected_diff
    print(f'Protected opening hashes: {len(baseline["protected"])}/{len(baseline["protected"])}; source/_dispatch unchanged by 09b')
    print(f'Existing locations unchanged: {len(original)}; exactly one new itineraryOnly day-3 hotel')
    print('Outside daily map figures: exactly three authorized prose changes; no other HTML changes')
    print('Memoir HTML/JS/CSS/overview and all three sepia backgrounds byte-identical to HEAD')
    print('git diff --stat -- index.html assets/photos assets/postcards assets/postcards-print: empty')
    print('verify_round9_scope: PASS')


if __name__ == '__main__':
    main()
