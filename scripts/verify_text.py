#!/usr/bin/env python3
"""Compare source prose against HTML text without requiring third-party packages."""
from html.parser import HTMLParser
from pathlib import Path
import html
import re
import sys

ROOT = Path(__file__).resolve().parents[1]


def normalize(value):
    return re.sub(r'\s+', ' ', html.unescape(value)).strip()


class VisibleHTML(HTMLParser):
    BLOCKS = {'p', 'div', 'section', 'article', 'header', 'footer', 'main', 'nav',
              'h1', 'h2', 'h3', 'h4', 'li', 'td', 'th', 'tr', 'figure', 'figcaption', 'br'}
    VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link',
            'meta', 'param', 'source', 'track', 'wbr'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.parts = []
        self.bold_parts = []
        self.title_parts = []
        self.description = None
        self.lang = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        style = attrs.get('style', '').replace(' ', '').lower()
        inherited = bool(self.stack and self.stack[-1][1])
        excluded = inherited or tag in {'head', 'script', 'style', 'template', 'noscript'}
        excluded = excluded or 'hidden' in attrs or attrs.get('aria-hidden') == 'true'
        excluded = excluded or 'display:none' in style or 'visibility:hidden' in style
        if tag == 'html':
            self.lang = attrs.get('lang')
        if tag == 'meta' and attrs.get('name', '').lower() == 'description':
            self.description = attrs.get('content')
        if not excluded and tag in self.BLOCKS:
            self.parts.append('\n')
        if tag not in self.VOID:
            self.stack.append((tag, excluded))
        if tag in {'strong', 'b'} and not excluded:
            self.bold_parts.append([])

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for pos in range(len(self.stack) - 1, -1, -1):
            if self.stack[pos][0] == tag:
                excluded = self.stack[pos][1]
                del self.stack[pos:]
                if not excluded and tag in self.BLOCKS:
                    self.parts.append('\n')
                break

    def handle_data(self, data):
        if any(tag == 'title' for tag, _ in self.stack):
            self.title_parts.append(data)
        if not (self.stack and self.stack[-1][1]):
            self.parts.append(data)
            if self.bold_parts and any(tag in {'strong', 'b'} for tag, _ in self.stack):
                self.bold_parts[-1].append(data)


def source_units(source):
    front = {}
    if source.startswith('---\n'):
        metadata, source = source[4:].split('\n---', 1)
        for line in metadata.splitlines():
            key, sep, value = line.partition(':')
            if sep:
                front[key] = value.strip().strip('\"\'')
    source = re.sub(r'<!--.*?-->', '', source, flags=re.S)
    units = []
    for block in re.split(r'\n\s*\n', source.strip()):
        if block.lstrip().startswith('|'):
            for line in block.splitlines():
                cells = [part.strip() for part in line.strip().strip('|').split('|')]
                if all(re.fullmatch(r':?-+:?', cell) for cell in cells):
                    continue
                units.extend(cells)
        elif re.match(r'^\s*[-*+] ', block):
            units.extend(re.split(r'\n(?=\s*[-*+] )', block))
        else:
            units.append(block)
    cleaned = []
    for unit in units:
        unit = re.sub(r'^\s{0,3}#{1,6}\s+', '', unit)
        unit = re.sub(r'^\s*[-*+]\s+', '', unit)
        unit = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', unit)
        unit = re.sub(r'\*\*([^*]+)\*\*', r'\1', unit)
        unit = re.sub(r'(?<!\*)\*([^*]+)\*(?!\*)', r'\1', unit)
        unit = unit.replace('`', '')
        if normalize(unit):
            cleaned.append(normalize(unit))
    bold = [normalize(value) for value in re.findall(r'\*\*(.+?)\*\*', source, re.S)]
    return front, cleaned, bold


def main():
    source = (ROOT / 'source/shanghai-2026-12-04-to-06.md').read_text(encoding='utf-8')
    parser = VisibleHTML()
    parser.feed((ROOT / 'index.html').read_text(encoding='utf-8'))
    front, units, bold = source_units(source)
    visible = normalize(''.join(parser.parts))
    errors = []
    passed = 0
    for number, unit in enumerate(units, 1):
        if unit in visible:
            passed += 1
        else:
            errors.append(f'文字單位 {number} 缺少或變更：{unit}')
    print(f'原文文字：{passed}/{len(units)} 通過（標題、日期、段落、表格每格、清單每點）')
    strong = [normalize(''.join(parts)) for parts in parser.bold_parts]
    bold_passed = sum(any(value in item for item in strong) for value in bold)
    print(f'原文粗體：{bold_passed}/{len(bold)} 通過')
    if bold_passed != len(bold):
        errors.append('原文粗體未完整保留。')
    if normalize(''.join(parser.title_parts)) != front.get('title'):
        errors.append('title 與 front matter 不一致。')
    if parser.description != front.get('description'):
        errors.append('meta description 與 front matter 不一致。')
    if parser.lang != 'zh-Hant':
        errors.append('html lang 必須是 zh-Hant。')
    for word in ('照片建議', '待補', 'TODO'):
        if word in visible:
            errors.append(f'可見文字出現禁詞：{word}')
    print('標題／描述／語言／禁詞：' + ('FAIL' if errors else 'PASS'))
    for error in errors:
        print('FAIL:', error)
    print('verify_text: ' + ('FAIL' if errors else 'PASS'))
    return bool(errors)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError) as error:
        print(f'verify_text: FAIL ({error})')
        sys.exit(1)
