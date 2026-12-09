#!/usr/bin/env python3
"""Verify all itinerary source text, exact bold, and protected home contents."""
from pathlib import Path
from html.parser import HTMLParser
import json
import re
import sys
from verify_text import VisibleHTML, normalize, source_units

ROOT = Path(__file__).resolve().parents[1]

class ProsePositions(HTMLParser):
    """Require visible main text to occupy a checked prose field or a UI slot.

    Map figures have their own content/coordinate verifier. Everything else is
    checked here by semantic location, independently of the page generator.
    """
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.unexpected = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag not in VisibleHTML.VOID:
            self.stack.append((tag, attrs))

    def handle_endtag(self, tag):
        for index in range(len(self.stack)-1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        text = normalize(data)
        if not text or not any(tag == 'main' for tag, _ in self.stack):
            return
        classes = lambda attrs: set(attrs.get('class', '').split())
        for tag, attrs in self.stack:
            if tag in {'script', 'style', 'template', 'noscript'} or 'hidden' in attrs or attrs.get('aria-hidden') == 'true':
                return
            # These complete fields already undergo exact text comparisons.
            if attrs.get('id') in {'title', 'day1-title', 'day2-title', 'day3-title', 'closing-title'}:
                return
            if classes(attrs) & {'date-line', 'lodging-note', 'itinerary-stop', 'day-map', 'journey-map'}:
                return
        if any('closing' in classes(attrs) for _, attrs in self.stack) and any(tag == 'li' for tag, _ in self.stack):
            return
        if any('ticket' in classes(attrs) for _, attrs in self.stack):
            if any(tag in {'dt', 'dd'} for tag, _ in self.stack):
                return
            # Date cells are compared above; DAY labels are fixed interface text.
            if any('ticket-top' in classes(attrs) for _, attrs in self.stack):
                if re.fullmatch(r'DAY 0[123]|日期 / 12/[456]（[五六日]）', text):
                    return
        tag, attrs = self.stack[-1]
        if tag == 'p' and 'eyebrow' in classes(attrs) and re.fullmatch(r'SHANGHAI|DAY 0[123] · SHANGHAI', text):
            return
        if attrs.get('id') == 'overview-title' and text == '路線':
            return
        if tag == 'span' and len(self.stack) > 1 and 'section-label' in classes(self.stack[-2][1]) and text == '2026.12.04–12.06':
            return
        self.unexpected.append(text)

def main():
    errors = []
    source = (ROOT / 'source/itinerary-2026-12-04-to-06.md').read_text()
    # The shared memoir parser handles bullets; normalize only the list syntax,
    # never the words, so every numbered source line remains an independent unit.
    front, units, bold = source_units(re.sub(r'^\d+\. ', '- ', source, flags=re.M))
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
    def plain(fragment):
        p = VisibleHTML(); p.feed(fragment)
        return normalize(''.join(p.parts))
    def markdown_plain(fragment):
        return normalize(re.sub(r'\*\*(.*?)\*\*', r'\1', fragment))
    def one(pattern, label):
        matches = re.findall(pattern, content, re.S)
        if len(matches) != 1:
            errors.append(label+' 必須恰好出現一次')
        return matches[0] if matches else ''

    # Exact equality (not substring presence) rejects reordered or added prose.
    narrative = []
    expected_headings = re.findall(r'^#{1,2} (.+)$', source, flags=re.M)
    for heading_id, expected in zip(['title', 'day1-title', 'day2-title', 'day3-title', 'closing-title'], expected_headings):
        fragment = one(r'<h[12] id="'+heading_id+r'">(.*?)</h[12]>', heading_id)
        narrative.append(fragment)
        if plain(fragment) != markdown_plain(expected):
            errors.append(heading_id+' 標題逐字不符')
    date = one(r'<p class="date-line">(.*?)</p>', '日期行')
    narrative.append(date)
    if plain(date) != markdown_plain(re.search(r'^\*\*2026.+$', source, re.M)[0]):
        errors.append('日期行逐字不符')

    lodging = one(r'<p class="lodging-note">(.*?)</p>', '住宿註記')
    narrative.append(lodging)
    if plain(lodging) != re.search(r'^住宿：.+$', source, re.M)[0]:
        errors.append('住宿註記逐字不符')
    if not re.search(r'<p class="date-line">.*?</p>\s*<p class="lodging-note">', content, re.S):
        errors.append('住宿註記未緊接日期行')

    rows = [[cell.strip() for cell in line.strip('| ').split('|')] for line in source.splitlines()
            if line.startswith('|') and not re.match(r'\|\s*---', line)]
    tickets = re.findall(r'<a class="ticket day-\d".*?</a>', content, re.S)
    if len(tickets) != 3:
        errors.append('總覽必須恰好三天')
    for day, (ticket, row) in enumerate(zip(tickets, rows[1:]), 1):
        date_cell = re.search(r'<span>DAY 0\d</span><span>(.*?)</span>', ticket, re.S)
        fields = re.findall(r'<dt(?: class="[^"]*")?>(.*?)</dt><dd>(.*?)</dd>', ticket, re.S)
        actual = [plain(date_cell[1]) if date_cell else '', *[plain(v) for pair in fields for v in pair]]
        expected = [markdown_plain(rows[0][0]+' / '+row[0]), markdown_plain(rows[0][1]), markdown_plain(row[1]), markdown_plain(rows[0][2]), markdown_plain(row[2])]
        if actual != expected:
            errors.append(f'Day {day} 總覽表格每格逐字不符')
        narrative.append(ticket)
    print('總覽表格逐格同序比對：12 格（含 3 格欄名）')

    sections = re.split(r'^## ', source, flags=re.M)[1:]
    total = 0
    for day, (section, required) in enumerate(zip(sections[:3], [10, 8, 6]), 1):
        expected = [(n, markdown_plain(copy)) for n, copy in re.findall(r'^(\d+)\. (.+)$', section, re.M)]
        timeline = one(r'<ol class="itinerary-timeline" data-day="'+str(day)+r'"[^>]*>(.*?)</ol>', f'Day {day} 時間軸')
        items = re.findall(r'<li class="itinerary-stop" data-stop="(\d+)">(.*?)</li>', timeline, re.S)
        actual = [(n, plain(fragment)) for n, fragment in items]
        if len(expected) != required or [int(n) for n, _ in expected] != list(range(1, required+1)):
            errors.append(f'Day {day} 來源編號必須為 1–{required}')
        if actual != expected:
            errors.append(f'Day {day} 編號項目數量、順序或逐字內容不符')
        for n, fragment in items:
            number = re.findall(r'<span class="stop-number" aria-hidden="true">(\d+)</span>', fragment)
            if number != [n]:
                errors.append(f'Day {day} 第 {n} 站可見編號不符')
        narrative.append(timeline)
        total += len(items)
        print(f'Day {day} 編號清單逐點同序比對：{len(items)}/{required}')
    closing = one(r'<section class="closing".*?<ol>(.*?)</ol>', '最後一節')
    expected_closing = [markdown_plain(line[2:]) for line in sections[3].splitlines() if line.startswith('- ')]
    actual_closing = [plain(fragment) for fragment in re.findall(r'<li>(.*?)</li>', closing, re.S)]
    if actual_closing != expected_closing or len(expected_closing) != 3:
        errors.append('最後一節三點逐字、順序或數量不符')
    narrative.append(closing)
    exact_bold = []
    for fragment in narrative:
        p = VisibleHTML(); p.feed(fragment)
        exact_bold.extend(normalize(''.join(part)) for part in p.bold_parts)
    if exact_bold != bold:
        errors.append('原文粗體數量、順序或逐字內容不符')
    if len(re.findall(r'<li\b', content)) != total + len(actual_closing):
        errors.append('出現來源以外的清單項目')
    if 'photo-wall' in content or 'itinerary-group' in content:
        errors.append('仍含舊版相片牆或分類小標結構')
    positions = ProsePositions()
    positions.feed(content)
    errors.extend('原文與介面欄位外多出文字：'+text for text in positions.unexpected)
    print('正文文字位置：'+('FAIL' if positions.unexpected else 'PASS'))
    print(f'清單逐點同序比對：{total+len(actual_closing)}/27；原文粗體嚴格同序：{len(exact_bold)}/{len(bold)}')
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
