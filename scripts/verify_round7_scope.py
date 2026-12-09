#!/usr/bin/env python3
"""Read-only round-seven scope check against the captured start and git HEAD."""
from pathlib import Path
import hashlib
import json
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
baseline = json.loads((ROOT / 'evidence/round7-baseline.json').read_text())
allowed = {'assets/day-map.js', 'assets/map.js', 'assets/main.js', 'assets/itinerary.css',
           'assets/style.css', 'itinerary/index.html', 'assets/maps/manifest.json', 'README.md', 'REPORT.md'}
changes = []
for name, digest in baseline.items():
    path = ROOT / name
    if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        changes.append(name)
        assert name in allowed or name.startswith(('scripts/', 'evidence/')), name
        assert path.suffix.lower() not in {'.jpg', '.jpeg', '.png', '.webp', '.svg', '.gif'}, name
for path in ROOT.rglob('*'):
    if not path.is_file() or '.git' in path.parts:
        continue
    name = str(path.relative_to(ROOT))
    if name not in baseline:
        assert name.startswith(('scripts/', 'evidence/')), name
        assert path.suffix.lower() not in {'.jpg', '.jpeg', '.png', '.webp', '.svg', '.gif'}, name
# The complete pre-existing document must survive after removing only control buttons.
original = subprocess.check_output(['git', 'show', 'HEAD:itinerary/index.html'], cwd=ROOT, text=True)
current = (ROOT / 'itinerary/index.html').read_text()
def without_controls(html):
    def strip_map(match):
        return re.sub(r'<button\b[^>]*data-map-action="[^"]+"[^>]*>.*?</button>\n?', '', match[0], flags=re.S)
    return re.sub(r'<!-- day-map-\d:start -->.*?<!-- day-map-\d:end -->', strip_map, html, flags=re.S)
assert without_controls(current) == without_controls(original), 'HTML changed beyond map buttons'
for name in ('index.html', 'assets/style.css', 'assets/maps/manifest.json'):
    assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == baseline[name], name
print(f'Baseline files: {len(baseline)}; changed existing files: {len(changes)}')
print('Protected homepage HTML/CSS, source, _dispatch, all existing images: unchanged')
print('itinerary/index.html: only map action buttons differ from HEAD')
print('New files: scripts/ and evidence/ only; no new images')
print('verify_round7_scope: PASS')
