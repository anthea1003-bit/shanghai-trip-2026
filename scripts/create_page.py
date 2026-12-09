"""One-time authoring helper. The delivered HTML needs no build step."""
import re, html
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
raw = (ROOT/'source/shanghai-2026-12-04-to-06.md').read_text()
_, front, body = raw.split('---',2)
meta = dict(re.findall(r'^(title|description): "(.*)"$',front,re.M))
def inline(t):
    return re.sub(r'\*\*(.+?)\*\*',r'<strong>\1</strong>',html.escape(t))
clean = re.sub(r'<!--.*?-->','',body,flags=re.S)
sections = re.split(r'^## ',clean,flags=re.M)
first = sections[0].strip().split('\n\n')
title=first[0].removeprefix('# ')
date=first[1]
intro=first[2]
rows = [line.strip('| ').split(' | ') for line in clean.splitlines() if line.startswith('|') and '---' not in line]
alts=['豫園的窗景，或建國中路往瑞金路的街景。','點春一帶的龍牆、南翔蟹黃小籠。','七寶水邊、建國中路的低樓與楓樹、上海書城外觀。','雙遼支路蔥油餅、嘉陵羌餅、蘇州河岸。']
def figure(key,alt,cover=False):
    extra = 'fetchpriority="high"' if cover else 'decoding="async"'
    cls = 'cover-poster' if cover else ''
    return f'<figure class="poster {cls}" data-postcard="{key}"><img class="postcard-image" src="assets/placeholders/{key}.svg" alt="{alt}" width="1200" height="700" {extra}><span class="poster-corner" aria-hidden="true">SHANGHAI<br>2026</span></figure>'
overview=''
for i,row in enumerate(rows[1:],1):
    overview+=f'<a class="ticket day-{i}" href="#day{i}"><span class="ticket-top"><span>DAY 0{i}</span><span>{inline(row[0])}</span></span><dl><dt>{rows[0][1]}</dt><dd>{inline(row[1])}</dd><dt>{rows[0][2]}</dt><dd>{inline(row[2])}</dd></dl><span class="ticket-foot" aria-hidden="true">SHANGHAI <span>↗</span></span></a>\n'
days=''
for i,section in enumerate(sections[1:4],1):
    parts=section.strip().split('\n\n')
    paragraphs='\n'.join('<p>'+inline(p.strip())+'</p>' for p in parts[1:] if p.strip())
    days+=f'''<article class="postcard day-{i}" id="day{i}" aria-labelledby="day{i}-title">
<div class="postcard-edge"></div>
<div class="postcard-heading"><span class="day-index" aria-hidden="true">0{i}</span><div><p class="eyebrow">DAY 0{i} · SHANGHAI</p><h2 id="day{i}-title">{inline(parts[0])}</h2></div><span class="postmark" aria-hidden="true">上海<br><b>12.0{i+3}</b><br>2026</span></div>
{figure('day'+str(i),alts[i])}
<div class="story">{paragraphs}</div>
<div class="postcard-bottom" aria-hidden="true"><span>SHANGHAI / 2026</span><span>0{i} — 03</span></div>
</article>\n'''
closing=sections[4].strip().split('\n\n')
points=''.join('<li>'+inline(line.removeprefix('- '))+'</li>' for line in closing[1].splitlines())
page=f'''<!doctype html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(meta['title'])}</title>
<meta name="description" content="{html.escape(meta['description'],quote=True)}">
<meta name="theme-color" content="#f3ebd8">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'self'">
<link rel="icon" href="assets/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="assets/style.css">
<script type="module" src="assets/main.js"></script>
</head>
<body>
<a class="skip-link" href="#travel-story">跳至遊記</a>
<header class="masthead"><a class="brand" href="#top" aria-label="上海遊記首頁">上海 <span>SHANGHAI</span></a><nav aria-label="每日遊記"><a href="#day1">Day 1</a><a href="#day2">Day 2</a><a href="#day3">Day 3</a></nav><span class="masthead-year">DEC. 2026</span></header>
<main id="top">
<section class="hero" aria-labelledby="title">
<div class="hero-word" aria-hidden="true">SHANGHAI<span>上海</span></div>
<div class="hero-grid"><div class="hero-copy"><p class="date-line">{inline(date)}</p><h1 id="title">{inline(title)}</h1><p class="intro">{inline(intro)}</p></div><div class="cover-wrap">{figure('cover',alts[0],True)}<div class="cover-caption" aria-hidden="true"><span>04 — 06 DECEMBER</span><span>三天兩夜 / 上海</span></div></div></div>
<div class="journey-map" aria-labelledby="map-title"><div class="map-heading"><div><p class="eyebrow">SHANGHAI · 2026</p><h2 id="map-title">三天的足跡</h2></div><p>示意地圖，非實際比例</p></div>
<div class="map-stage" id="map-stage"><img id="map-fallback" src="assets/map-static.svg" alt="上海三日示意地圖：七寶在市區西側，浦東機場在東南側，黃浦江與蘇州河穿過市區。"><div id="map-labels" aria-hidden="true"></div></div>
<div class="map-toolbar"><nav class="day-links" aria-label="地圖每日遊記"><a class="day-1" href="#day1"><i></i>Day 1 <span>12/4</span></a><a class="day-2" href="#day2"><i></i>Day 2 <span>12/5</span></a><a class="day-3" href="#day3"><i></i>Day 3 <span>12/6</span></a></nav><button id="rotation-toggle" type="button" hidden aria-pressed="false">暫停自轉</button></div>
<div id="map-place-list" class="map-place-list"></div><p class="map-credit">© OpenStreetMap contributors</p>
</div>
</section>
<section class="overview" aria-labelledby="overview-title"><div class="section-label"><h2 id="overview-title">三天兩夜</h2><span>日期 / 2026.12.04–12.06</span></div><div class="tickets">{overview}</div></section>
<div class="daily-stories" id="travel-story">{days}</div>
<section class="closing" aria-labelledby="closing-title"><div class="airmail"></div><div class="closing-header"><p class="eyebrow">SHANGHAI · 下一趟</p><span class="stamp" aria-hidden="true">上海<br><b>SH</b><br>2026</span></div><h2 id="closing-title">{inline(closing[0])}</h2><ol>{points}</ol><div class="closing-signoff" aria-hidden="true">SHANGHAI / 2026</div></section>
</main>
<footer><a href="#top">SHANGHAI <span>↑</span></a><span>2026.12.04 — 12.06</span></footer>
</body>
</html>
'''
# Footer sign-off is interface decoration, not additional travel narrative.
(ROOT/'index.html').write_text(page)
print('Created static index.html from source markdown.')
