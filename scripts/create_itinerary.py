#!/usr/bin/env python3
"""Regenerate itinerary prose and independently configured print-style artwork."""
from pathlib import Path
import html
import json
import re
from verify_text import source_units

ROOT = Path(__file__).resolve().parents[1]
PRINT_ALTS = {
    'cover': '復古版畫風插畫：黃昏的外灘，隔著黃浦江是東方明珠與上海中心，江上有一艘亮燈的船',
    'day1': '復古版畫風插畫：亮著燈的江南園林樓閣與牆頂的龍，前景是一籠小籠包',
    'day2': '復古版畫風插畫：水鄉老街的水道與石拱橋，兩岸掛著紅燈籠，岸邊有垂柳和殘荷',
    'day3': '復古版畫風插畫：夕陽下的蘇州河，岸邊是紅磚老房子和金黃的銀杏，前景一隻手拿著蔥油餅',
}

def inline(text):
    return re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', html.escape(text))

def main():
    raw = (ROOT / 'source/itinerary-2026-12-04-to-06.md').read_text()
    meta, _, _ = source_units(raw)
    body = raw.split('\n---', 1)[1].strip()
    sections = re.split(r'^## ', body, flags=re.M)
    opening = sections[0].strip().split('\n\n')
    title, date = opening[0].removeprefix('# '), opening[1]
    rows = [[c.strip() for c in line.strip('| ').split('|')] for line in opening[2].splitlines() if not re.match(r'\|\s*---', line)]
    home = (ROOT / 'index.html').read_text()
    artwork = json.loads((ROOT / 'assets/postcards-itinerary.json').read_text())
    def print_artwork(markup, slot):
        def replace_image(match):
            image = match[0]
            for attr, value in {'src': artwork[slot], 'alt': PRINT_ALTS[slot], 'width': '1536', 'height': '1024'}.items():
                image = re.sub(rf'\b{attr}="[^"]*"', f'{attr}="{html.escape(value, quote=True)}"', image)
            return image
        return re.sub(r'<img\b[^>]+>', replace_image, markup, count=1)
    def extract(pattern):
        return re.search(pattern, home, re.S).group(0)
    head = extract(r'<!doctype html>.*?</head>')
    head = re.sub(r'<title>.*?</title>', '<title>'+html.escape(meta['title'])+'</title>', head)
    head = re.sub(r'<meta name="description"[^>]+>', '<meta name="description" content="'+html.escape(meta['description'], quote=True)+'">', head)
    head = head.replace('</head>', '<link rel="stylesheet" href="assets/itinerary.css">\n</head>')
    header = extract(r'<header.*?</header>')
    footer = extract(r'<footer>.*?</footer>')
    def edition(markup):
        return markup.replace('href="index.html" aria-current="page"', 'href="../index.html"').replace('href="itinerary/index.html"', 'href="index.html" aria-current="page"').replace('每日遊記', '每日行程').replace('上海遊記首頁', '上海行程首頁')
    cover = print_artwork(extract(r'<div class="cover-wrap">.*?</div></div>'), 'cover')
    map_html = extract(r'<div class="journey-map".*?</section>').removesuffix('</section>').replace('三天的足跡', '路線').replace('每日遊記', '每日行程')
    tickets = []
    for i, row in enumerate(rows[1:], 1):
        tickets.append(f'<a class="ticket day-{i}" href="#day{i}"><span class="ticket-top"><span>DAY 0{i}</span><span>{inline(rows[0][0])} / {inline(row[0])}</span></span><dl><dt>{inline(rows[0][1])}</dt><dd>{inline(row[1])}</dd><dt class="taste-label">{inline(rows[0][2])}</dt><dd><span>{inline(row[2])}</span></dd></dl><span class="ticket-foot" aria-hidden="true">SHANGHAI <span>↗</span></span></a>')
    days = []
    for i, section in enumerate(sections[1:4], 1):
        parts = section.strip().split('\n\n')
        groups = []
        for j in range(1, len(parts), 2):
            points = ''.join('<li>'+inline(line.removeprefix('- '))+'</li>' for line in parts[j+1].splitlines())
            groups.append(f'<section class="itinerary-group" aria-labelledby="day{i}-group{j}"><h3 id="day{i}-group{j}">{inline(parts[j])}</h3><ul>{points}</ul></section>')
        figure = print_artwork(extract(r'<figure class="poster [^"]*" data-postcard="day'+str(i)+r'">.*?</figure>'), f'day{i}')
        photos = extract(r'<section class="photo-section" aria-labelledby="photos-day'+str(i)+r'">.*?</section>')
        days.append(f'''<article class="postcard day-{i}" id="day{i}" aria-labelledby="day{i}-title">
<div class="postcard-edge"></div>
<div class="postcard-heading"><span class="day-index" aria-hidden="true">0{i}</span><div><p class="eyebrow">DAY 0{i} · SHANGHAI</p><h2 id="day{i}-title">{inline(parts[0])}</h2></div><span class="postmark" aria-hidden="true">上海<br><b>12.0{i+3}</b><br>2026</span></div>
{figure}
<div class="itinerary-groups">{chr(10).join(groups)}</div>
{photos}
<div class="postcard-bottom" aria-hidden="true"><span>SHANGHAI / 2026</span><span>0{i} — 03</span></div>
</article>''')
    closing = sections[4].strip().split('\n\n')
    points = ''.join('<li>'+inline(line.removeprefix('- '))+'</li>' for line in closing[1].splitlines())
    page = f'''{head}
<body class="itinerary-page">
<a class="skip-link" href="#travel-itinerary">行程版</a>
{edition(header)}
<main id="top">
<section class="hero" aria-labelledby="title">
<div class="hero-word" aria-hidden="true">SHANGHAI<span>上海</span></div>
<div class="hero-grid"><div class="hero-copy"><p class="date-line">{inline(date)}</p><h1 id="title">{inline(title)}</h1></div>{cover}</div>
{map_html}</section>
<section class="overview" aria-labelledby="overview-title"><div class="section-label"><h2 id="overview-title">路線</h2><span>2026.12.04–12.06</span></div><div class="tickets">{chr(10).join(tickets)}</div></section>
<div class="daily-stories" id="travel-itinerary">{chr(10).join(days)}</div>
<section class="closing" aria-labelledby="closing-title"><div class="airmail"></div><div class="closing-header"><p class="eyebrow">SHANGHAI</p><span class="stamp" aria-hidden="true">上海<br><b>SH</b><br>2026</span></div><h2 id="closing-title">{inline(closing[0])}</h2><ol>{points}</ol></section>
</main>
{edition(footer)}
{extract(r'<dialog.*?</dialog>')}
</body>
</html>
'''
    page = re.sub(r'((?:src|href|data-fallback)=")assets/', r'\1../assets/', page)
    # Preserve the street-map feature on routine prose regeneration. This uses
    # existing local backgrounds only; tile downloads remain an explicit command.
    if (ROOT / 'assets/maps/manifest.json').is_file():
        from build_day_maps import insert_maps
        manifest = json.loads((ROOT / 'assets/maps/manifest.json').read_text())
        places = {p['id']:p for p in json.loads((ROOT / 'assets/map-places.json').read_text())['places']}
        page = insert_maps(page, {int(k):v for k,v in manifest['days'].items()}, places)
        # Keep round-six map controls, sepia fallback and coordinate data when
        # refreshing prose; do not silently restore the old static-only figures.
        if 'interactive' in manifest:
            from build_round6_maps import figure
            for day in (1, 2, 3):
                pattern = rf'<!-- day-map-{day}:start -->.*?<!-- day-map-{day}:end -->'
                page, count = re.subn(pattern, lambda _: figure(day, manifest['interactive'][str(day)]), page, flags=re.S)
                if count != 1:
                    raise ValueError(f'Expected one marked day {day} map')
    (ROOT / 'itinerary').mkdir(exist_ok=True)
    (ROOT / 'itinerary/index.html').write_text(page)
    print('Created itinerary/index.html; home content unchanged.')

if __name__ == '__main__':
    main()
