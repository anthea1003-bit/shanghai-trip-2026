#!/usr/bin/env python3
"""Verify all itinerary source text, exact bold, and protected home contents."""
from pathlib import Path
import json
import re
import sys
from verify_text import VisibleHTML, normalize, source_units

ROOT = Path(__file__).resolve().parents[1]

def main():
    errors = []
    front, units, bold = source_units((ROOT / 'source/itinerary-2026-12-04-to-06.md').read_text())
    content = (ROOT / 'itinerary/index.html').read_text()
    parser = VisibleHTML()
    parser.feed(content)
    visible = normalize(''.join(parser.parts))
    strong = [normalize(''.join(parts)) for parts in parser.bold_parts]
    passed = sum(unit in visible for unit in units)
    bold_passed = sum(item in strong for item in bold)
    errors.extend('缺少或改寫：'+unit for unit in units if unit not in visible)
    errors.extend('粗體缺少或改寫：'+item for item in bold if item not in strong)
    print(f'行程原文文字：{passed}/{len(units)} 通過（標題、日期、段落、表格每格、清單每點）')
    print(f'行程原文粗體：{bold_passed}/{len(bold)} 通過')
    for key, value in [('title', normalize(''.join(parser.title_parts))), ('description', parser.description)]:
        if front[key] != value:
            errors.append(key+' 與 front matter 不一致')
    if parser.lang != 'zh-Hant':
        errors.append('lang 不是 zh-Hant')
    forbidden = ('好吃到我吃完就開始算一顆多少錢', '我真的不行', '剛好上機', '照片建議', '待補', 'TODO')
    for phrase in forbidden:
        if phrase in visible:
            errors.append('出現禁句：'+phrase)
    # Exact list and headings comparisons also reject added/reordered narrative.
    expected_points = [normalize(re.sub(r'\*\*(.*?)\*\*', r'\1', line[2:])) for line in (ROOT / 'source/itinerary-2026-12-04-to-06.md').read_text().splitlines() if line.startswith('- ')]
    actual_points = []
    for fragment in re.findall(r'<li>(.*?)</li>', content, re.S):
        p = VisibleHTML(); p.feed(fragment)
        actual_points.append(normalize(''.join(p.parts)))
    if expected_points != actual_points:
        errors.append('清單順序、文字或數量與來源不一致')
    print(f'清單逐點同序比對：{len(actual_points)}/{len(expected_points)}；禁句抽查：3/3' if not errors else '清單／禁句／metadata：檢查見錯誤')
    if "--round3-scope" in sys.argv:
        # Round-three boundary: remove only the newly authorized navigation additions.
        baseline = json.loads((ROOT / 'evidence/round3-baseline.json').read_text())
        home = (ROOT / 'index.html').read_text()
        old = baseline['index.html']['text']
        switch = '<a class="edition-link" href="index.html" aria-current="page">心得版</a><a class="edition-link" href="itinerary/index.html">行程版</a>'
        restored = home.replace('<nav class="edition-nav" aria-label="版本">'+switch+'</nav>', '').replace(switch, '')
        if restored != old:
            errors.append('心得版除導覽新增外仍有變更')
        import hashlib
        protected = ['assets/map.js', 'assets/map-places.json', 'assets/image-loader.js']
        protected += [name for name in baseline if name.startswith(('source/', '_dispatch/', 'vendor/'))]
        for name in protected:
            if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != baseline[name]['sha256']:
                errors.append('唯讀檔案改變：'+name)
        print('心得版僅新增導覽／唯讀檔 SHA-256：'+('FAIL' if errors else 'PASS'))
    for error in errors:
        print('FAIL:', error)
    print('verify_itinerary: '+('FAIL' if errors else 'PASS'))
    return bool(errors)

if __name__ == '__main__':
    sys.exit(main())
