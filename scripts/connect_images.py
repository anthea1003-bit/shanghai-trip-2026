"""One-time round-two HTML integration; original image files are read-only."""
from pathlib import Path
import re, json, struct

ROOT=Path(__file__).resolve().parents[1]
art={
 'cover':('水彩插畫：黃昏的外灘與陸家嘴天際線',920,293),
 'day1':('水彩插畫：一籠冒著熱氣的小籠包和一碟醋',916,358),
 'day2':('水彩插畫：水鄉老街的石拱橋與掛著紅燈籠的老屋',920,293),
 'day3':('水彩插畫：紅磚廠房與梧桐樹，旁邊是蘇州河',920,293),
 'taste-day2':('水彩插畫：一碗芝麻湯圓、一盤白切羊肉和一只茶壺',916,358),
 'taste-day3':('水彩插畫：蔥油餅、芝麻燒餅和一碗湯麵',916,358),
}
photos=[
 ('d1-yuyuan-night','夜裡亮燈的豫園商城樓閣，紅色飛簷襯著深藍的天'),
 ('d1-yanduxian','一大碗奶白色的醃篤鮮，湯面撒著蔥花'),
 ('d1-huntun','煎得金黃的餛飩，上面撒了蔥花'),
 ('d1-doumiao','一盤翠綠的炒豆苗'),
 ('d1-shanyu','醬色濃亮的炒鱔魚'),
 ('d1-bund-signal-tower','夜裡打上燈光的外灘信號塔，兩旁是銀杏'),
 ('d1-lujiazui-night','隔著黃浦江看陸家嘴夜景，江上有一艘亮著燈的遊船'),
 ('d2-qibao-water','七寶老街的水道，兩岸是掛著紅燈籠的老屋，遠處一座石拱橋'),
 ('d2-qibao-street','七寶老街上空掛著成串的彩色魚燈'),
 ('d2-tangyuan','店門口一大鍋正在煮的湯圓'),
 ('d2-caotoubing','手上拿著一塊煎得焦香的草頭餅'),
 ('d2-haitanggao','紙袋裡咬開的海棠糕，露出紅豆餡'),
 ('d2-mutton','一盤白切羊肉拼盤'),
 ('d2-weixiangzhai-noodle','味香齋的拌麵，淋了醬和辣油、撒上蔥花'),
 ('d2-porkchop','炸得金黃的豬排，旁邊一碟蘸醬'),
 ('d3-congyoubing','手上拿著剛買的蔥油餅，切面露出滿滿的蔥'),
 ('d3-shengjian','紙碗裡的生煎包和一只鍋貼'),
 ('d3-sihang','四行倉庫的西牆，牆面留著彈孔，前方是晉元紀念廣場的石碑'),
 ('d3-suzhou-creek','晴天的蘇州河，河邊是高樓和一座橋'),
 ('d3-suzhou-creek-sunset','夕陽下的蘇州河，岸邊有老房子和銀杏'),
]
def jpeg_size(path):
 b=path.read_bytes(); i=2
 while i<len(b):
  if b[i]!=255: i+=1; continue
  marker=b[i+1]; i+=2
  if marker in (216,217): continue
  n=int.from_bytes(b[i:i+2],'big')
  if marker in (192,193,194):
   h,w=struct.unpack('>HH',b[i+3:i+7]); return w,h
  i+=n
 raise ValueError(path)

def artwork(key, cls='postcard-image'):
 alt,w,h=art[key]; fallback=key if key in ('cover','day1','day2','day3') else 'day1'
 loading='fetchpriority="high"' if key=='cover' else 'loading="lazy"'
 return f'<img class="{cls}" src="assets/postcards/{key}.png" data-fallback="assets/placeholders/{fallback}.svg" alt="{alt}" width="{w}" height="{h}" {loading} decoding="async">'

page=(ROOT/'index.html').read_text()
if 'photo-wall' in page: raise SystemExit('Already connected; edit index.html directly for later changes.')
for key in ('cover','day1','day2','day3'):
 page=re.sub(r'(<figure[^>]+data-postcard="'+key+r'">)<img[^>]+>',lambda m:m[1]+artwork(key),page)
page=page.replace('id="map-fallback"','id="map-fallback" width="1200" height="530" loading="lazy" decoding="async"')
keys=iter(['day1','taste-day2','taste-day3'])
page=page.replace('<dt>那天記住的味道</dt>','<dt class="taste-label">那天記住的味道</dt>')
page=re.sub(r'(<dt class="taste-label">那天記住的味道</dt><dd>)([^<]+)(</dd>)',lambda m:m[1]+artwork(next(keys),'taste-image')+'<span>'+m[2]+'</span>'+m[3],page)
for day in (1,2,3):
 items=[]
 for name,alt in photos:
  if not name.startswith(f'd{day}-'): continue
  w,h=jpeg_size(ROOT/f'assets/photos/{name}.jpg')
  items.append(f'<button class="photo-print" type="button" aria-haspopup="dialog" aria-controls="photo-lightbox" aria-label="放大：{alt}"><img src="assets/photos/{name}.jpg" alt="{alt}" width="{w}" height="{h}" loading="lazy" decoding="async"></button>')
 gallery=f'<section class="photo-section" aria-labelledby="photos-day{day}"><h3 id="photos-day{day}">PHOTOS</h3><div class="photo-wall">\n'+'\n'.join(items)+'\n</div></section>\n'
 start=page.index(f'<article class="postcard day-{day}"')
 pos=page.index('<div class="postcard-bottom"',start)
 page=page[:pos]+gallery+page[pos:]
page=page.replace('</footer>','<p class="image-credit">插畫為示意，照片為旅途實拍</p></footer>')
page=page.replace('</body>','<dialog id="photo-lightbox" class="lightbox" aria-label="旅途照片放大檢視"><div class="lightbox-pane"><button class="lightbox-close" type="button" aria-label="關閉照片" autofocus><span aria-hidden="true">×</span></button><div class="lightbox-image"></div></div></dialog>\n</body>')
(ROOT/'index.html').write_text(page)
(ROOT/'assets/postcards.json').write_text(json.dumps({k:f'assets/postcards/{k}.png' for k in ('cover','day1','day2','day3')},indent=2)+'\n')
