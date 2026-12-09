#!/usr/bin/env python3
"""Compare against this round's start, including already-edited read-only source."""
from pathlib import Path
import hashlib
import json
import subprocess

ROOT = Path(__file__).resolve().parents[1]
ALLOWED = {'itinerary/index.html', 'assets/itinerary.css', 'assets/main.js', 'assets/day-map.js',
           'assets/map-places.json', 'assets/map-research.md', 'README.md', 'REPORT.md'}

def allowed(name):
    return name in ALLOWED or name.startswith(('assets/maps/', 'scripts/', 'evidence/'))

def main():
    baseline = json.loads((ROOT / 'evidence/round8-baseline.json').read_text())
    changed = []
    source_update = json.loads((ROOT / 'evidence/round8-source-update.json').read_text())
    errors = []
    for name, digest in baseline.items():
        path = ROOT / name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            changed.append(name)
            if name == source_update['path']:
                current = path.read_text()
                old = current.replace(source_update['only_change']['after'], source_update['only_change']['before'])
                if (hashlib.sha256(path.read_bytes()).hexdigest() != source_update['current_sha256']
                        or hashlib.sha256(old.encode()).hexdigest() != digest):
                    errors.append('Source has a change beyond the disclosed concurrent punctuation edit')
            elif not allowed(name):
                errors.append('Protected file changed: ' + name)
    for path in ROOT.rglob('*'):
        if not path.is_file() or any(part in ('.git', '__pycache__', '.playwright-mcp') for part in path.parts):
            continue
        name = str(path.relative_to(ROOT))
        if name not in baseline and not allowed(name):
            errors.append('Unauthorized new file: ' + name)
    for name in ('index.html', 'assets/map.js', 'assets/style.css', 'assets/maps/overview.svg'):
        if name in changed:
            errors.append('Memoir dependency changed: ' + name)
    diff = subprocess.run(['git', 'diff', '--stat', '--', 'index.html'], cwd=ROOT,
                          capture_output=True, text=True, check=True).stdout
    if diff:
        errors.append('Memoir HTML git diff is nonempty')
    places = json.loads((ROOT / 'assets/map-places.json').read_text())['places']
    original = json.loads((ROOT / 'evidence/round8-home-places.json').read_text())['places']
    if places[:len(original)] != original:
        errors.append('Original places changed or reordered')
    added = places[len(original):]
    if {p['id'] for p in added} != {'bund', 'peoples-square', 'peace-hotel'} or not all(p.get('itineraryOnly') is True for p in added):
        errors.append('New points lack itinerary-only scope or include unauthorized locations')
    print(f'Opening baseline: {len(baseline)} files; scoped changes: {len(changed)}')
    print('Source: disclosed concurrent punctuation update only; reverse-in-memory hash matches opening baseline')
    print('Other source/_dispatch/photos/postcards/vendor unchanged from opening baseline')
    print('Memoir HTML/CSS/map.js/overview.svg unchanged; git diff --stat -- index.html: empty')
    print(f'Original locations unchanged: {len(original)}; additions restricted to itinerary: {len(added)}')
    for error in errors:
        print('FAIL:', error)
    print('verify_round8_scope: ' + ('FAIL' if errors else 'PASS'))
    return bool(errors)

if __name__ == '__main__':
    raise SystemExit(main())
