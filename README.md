# 上海三天兩夜遊記

這是一個不需要安裝、不需要 build 的單頁網站。直接用靜態伺服器開 `index.html` 即可。原文保留在 `source/shanghai-2026-12-04-to-06.md`，本次沒有修改。

## Anthea 換插畫或增刪照片

心得版目前已接好 6 張水彩插畫與 20 張照片；行程版使用獨立的 4 張版畫主圖及相同 20 張照片，原檔沒有裁切或壓縮。封面與每日插畫完整顯示；相片牆保留直式、橫式比例，點照片可放大，按 Esc、關閉鈕或暗色背景可關閉。

### 心得版換插畫

| 用途 | 目前檔案 | 原始尺寸 |
| --- | --- | --- |
| 開場封面 | `assets/postcards/cover.png` | 920×293 |
| 12/4 主圖與總覽食物小圖 | `assets/postcards/day1.png` | 916×358 |
| 12/5 主圖 | `assets/postcards/day2.png` | 920×293 |
| 12/6 主圖 | `assets/postcards/day3.png` | 920×293 |
| 12/5 總覽食物小圖 | `assets/postcards/taste-day2.png` | 916×358 |
| 12/6 總覽食物小圖 | `assets/postcards/taste-day3.png` | 916×358 |

之後另存新插畫到 `assets/postcards/`，保留原檔。檔名使用英文、數字、短橫線或底線，可用 png、jpg、webp。建議仍用約 3:1 或 2.6:1 橫幅，寬度至少 920 像素；版面會跟著原圖比例變化，裝飾角標在圖外，不遮圖。

開 `index.html` 搜尋舊檔名，把對應 `<img>` 的 `src` 改為新路徑、`alt` 改成新圖畫面，`width`、`height` 填入原圖的像素寬高。12/4 的圖使用兩次，兩處都要換。封面與三天主圖另在 `assets/postcards.json` 更新同一條路徑；總覽食物圖只改 HTML。若只改設定檔，JavaScript 也會換主圖，但同步 HTML 才能在關閉 JavaScript 時顯示新圖、正確預留高度與描述。主圖設定為 `null` 或載入失敗會使用 SVG 海報備援；食物圖也有 SVG 備援。

### 增刪照片

照片放在 `assets/photos/`。開 `index.html` 搜尋 `photos-day1`、`photos-day2` 或 `photos-day3`，就是每天全文後的相片牆。每張照片是完整一組 `<button class="photo-print" ...> ... </button>`。

- 新增：複製同一天的一整組，改 `src`、`alt`、`width`、`height`，也把按鈕的 `aria-label` 改為「放大：」加同一段圖片描述。
- 刪除：刪掉那一整組按鈕即可，原圖可以保留。
- 排序：上下移動整組按鈕。照片會照 HTML 順序排列，手機兩欄、桌機三至四欄；不用手動指定直式或橫式。

保留 `loading="lazy"`、`decoding="async"` 與燈箱相關屬性。不要把照片說明加成遊記文字。變更清單後請讓維護者同步 `scripts/verify_site.py` 裡的 `ARTWORK_ALTS`、`PHOTO_ALTS`（第二輪驗收的圖檔／描述清單）並重建素材雜湊基準；否則驗證器會刻意提醒清單不同。

## 本機預覽與檢查

在本資料夾開啟終端機執行：

```sh
python3 -m http.server 8791 --bind 127.0.0.1
```

再以瀏覽器開本機的 8791 埠即可。結束時在終端機按 Ctrl+C。上線由 Tech Lead 另行處理，本次沒有建立儲存庫、部署或發布。

檢查原文和站點：

```sh
python3 scripts/verify_text.py
python3 scripts/verify_itinerary.py
python3 scripts/verify_site.py
```

`index.html` 已包含全文，即使 JavaScript 關閉也能閱讀。系統中文字型備援；沒有外部字型、分析碼或遠端腳本。地圖在可視範圍內慢速自轉，可拖曳旋轉；Day 標籤會移到當天。暫停自轉按鈕與作業系統的減少動態效果設定都有效。地圖離屏或分頁隱藏即停止繪製；不能使用 WebGL 時顯示靜態 SVG 地圖。

## 檔案

- `index.html`：心得版。
- `itinerary/index.html`：可獨立分享的行程版，頁首與頁尾可切回心得版。
- `assets/style.css`：手機與桌機版面。
- `assets/main.js`：兩頁入口、各自插畫設定、相片牆與燈箱；`assets/map.js`：開場示意地圖與共用 renderer／投影／可視性／釋放函式；`assets/day-map.js`：行程版每日互動地圖與 context 管理。
- `assets/image-loader.js`：前輪保留檔，目前兩頁不再引用；路徑處理已集中在 `main.js`。
- `assets/placeholders/`：四張原創 SVG 海報。
- `assets/map-static.svg`：WebGL 不可用時的地圖。
- `assets/map-places.json`、`map-research.md`：WGS84 座標與查證來源；河道是依方位概括的裝飾曲線，不是導航地圖。
- `evidence/`：驗收紀錄與截圖；已列入忽略清單，不隨網站發布。
- `scripts/create_page.py`、`create_posters.py`、`create_static_map.py`：第一輪製作工具，不是網站開啟前要做的 build；不要重跑 create_page.py，它會覆蓋第二輪圖片整合。
- `vendor/three/`：釘版 three.js 的瀏覽器模組與 MIT 授權。

地圖座標來源 © OpenStreetMap contributors，採 ODbL 1.0。來源與各點意義見 `assets/map-research.md`。圖形為示意，不是實際比例；道路代表點不等於店家入口。

## three.js 來源與雜湊

版本 **0.180.0**，來源為 npm 官方 registry。下載時已驗證 registry 提供的 SHA-512 integrity，沒有安裝全域套件。

- Metadata: https://registry.npmjs.org/three/0.180.0
- 原始壓縮檔: https://registry.npmjs.org/three/-/three-0.180.0.tgz
- 壓縮檔 SHA-256: `ad66d724565ee29a2467277fa84daa5ed0211d6b8d446e9ef29f6bae0cd14144`
- `three.module.min.js`: `e2b5ee6bccd38fd6d8a2428546b83c5f2426d84b152ef82be8055556e3b40eb6`
- `three.core.min.js`: `61ba0df005b05991361d040d8ff670e1aadfd0ce7aeebd1fdb0725957a8957de`
- `LICENSE`: `bfe119ea4fd413f5f7ca3fcd63adb0c4a073ed39daa2fe7d3e6b769e21272601`

完整下載憑據在 `vendor/three/provenance.json`。`scripts/vendor_three.py` 只取上述兩個瀏覽器模組與 LICENSE，不執行 npm 安裝腳本。


## 行程版：改字與獨立插畫

行程版的文字來源只有 `source/itinerary-2026-12-04-to-06.md`。之後要補查證過的地址、調整提醒或修改標題，請改這份 Markdown（網頁標題與描述在檔頭的 title / description）。保留三天編號時間軸（10／8／6 站）、推薦三點與原文粗體的結構，然後在工作區執行：

```sh
python3 scripts/create_itinerary.py
python3 scripts/verify_text.py
python3 scripts/verify_itinerary.py
python3 scripts/verify_site.py
```

產生器只更新 `itinerary/index.html`，不會改心得版或來源檔。正式閱讀網站不需要執行 Python；兩頁的文字已放進 HTML。若要改版面，編輯 `assets/itinerary.css`；不要只手改行程版 HTML 的文字，下次產生時會被來源覆蓋。

兩頁的圖片設定分開：心得版改 `assets/postcards.json` 與根目錄 `index.html`；行程版改 `assets/postcards-itinerary.json`，四張現有主圖為 `assets/postcards-print/cover.jpg`、`day1.jpg`、`day2.jpg`、`day3.jpg`。這四張原始 JPEG 保持 1536×1024，頁面完整顯示 3:2，不裁切、不壓縮原圖。行程版不載入小卡水彩食物圖。

行程版換成另一張插畫時，也在 `scripts/create_itinerary.py` 的 `PRINT_ALTS` 更新對應描述及原始尺寸，再重跑產生器，讓無 JavaScript 的 HTML 與設定檔一致；更新驗證清單前保留原圖與新素材基準。只改其中一頁的設定不會換掉另一頁的圖。所有 URL 依網站目錄解析，放在專案子路徑也有效。

行程產生器從心得版取用封面框、開場地圖區塊及原照片按鈕（含 alt、原始尺寸），依 `STATION_PHOTOS` 對照表把 20 張照片各放在指定站點下；行程版沒有每日相片牆。四個插畫圖位改讀行程版設定，正文只取行程 Markdown。照片同高並保留原比例，手機 88px、較寬畫面 112px，可換行、點擊沿用燈箱。若增刪或調整站點照片，需同步產生器與 `verify_site.py` 的獨立驗收對照表。不要重跑第一輪 `create_page.py`。

`python3 scripts/verify_itinerary.py --round3-scope` 是本輪額外的歷史範圍檢查：使用開工快照確認心得版只有新增導覽，以及來源與地圖等唯讀檔未變。日後改字請用上方不帶參數的日常檢查，不需更動或刪除第三輪證據。

## 每日互動路線地圖（第六輪）

三張暖色底圖是 `assets/maps/day1-sepia.jpg`、`day2-sepia.jpg`、`day3-sepia.jpg`，3D 頂面與靜態備援使用同一張圖。`manifest.json` 的 `interactive` 記錄單一圖面、WGS84 座標、底圖像素、板面座標與路線；舊 `days` 與 `day1.jpg` 等檔案保留第五輪歷史資料，行程版不再引用舊底圖或市區 inset。

更新文字可只執行 `python3 scripts/create_itinerary.py`；它會保留第六輪地圖。重建底圖與完整驗證使用：

```sh
python3 scripts/build_round6_maps.py --write-html
python3 scripts/create_itinerary.py
python3 scripts/verify_text.py
python3 scripts/verify_itinerary.py
python3 scripts/verify_site.py
python3 scripts/verify_day_maps.py
```

第六輪產生器只讀 `evidence/tiles-cache/`，缺圖磚就停止，沒有下載分支；預設不加 `--write-html` 時只重建地圖資產。38 張既有快取合成三圖；12/5 使用原主區的 896×1000 比例，其餘 1600×1000。不要用第五輪 `build_day_maps.py` 更新目前行程版，它是歷史工具，會回寫舊靜態圖。

每日地圖有水平拖曳旋轉、雙指縮放、＋／−／重設視角；一般滾輪與單指垂直滑動保留頁面捲動，Ctrl／⌘ 加滾輪才縮放地圖。放大時視角移向市區標點，擁擠標籤會移位並帶引線；所有標點仍列在圖下。可以用「放大靜態圖」開啟含標點的備援圖，內部可捲動，Esc 關閉。

進入可視範圍才建立場景；沒有自轉，不操作不重繪，離屏或分頁隱藏會停止。開場與每日圖共用兩個 WebGL context 的額度，必要時釋放離畫面中心最遠的場景並顯示備援，返回後重建。每日圖像素比上限 2。減少動態時每日圖預設靜態，按「啟用 3D」才建立；WebGL 不可用或初始化失敗保留靜態圖，仍可閱讀圖例與出處。

在瀏覽器開發工具讀 `window.__dayMaps`：`maps` 包含 `overview` 與三天，每張提供 `initialized`、`initializing`（每日）、`visible`、`running`、`frames`、`contextCount`；最外層提供 `liveContexts` 與 `peakContexts`。每日狀態另含 `zoom`、`yaw`、`pitch` 與 `mode`；無互動時 `running` 應為 false 且 frames 不再增加。開場示意圖自身資訊仍在 `window.__mapDebug`。

每日地圖編號對應時間軸的站號，沒有可靠座標的站點跳號；同一站有多個可靠地點時沿用同號。12/4 豫園區合併為 2–5，龍陽路為不編號轉乘點（↔），龍陽路到 1 南京東路維持地鐵 2 號線實線，另有 6 外灘、7 人民廣場、8 和平飯店、9 老正興。12/5 為 2 七寶、5 田子坊／建國中路／瑞金路、6 上海書城、8 南京東路／外灘；七寶保留「地鐵 9 號線・七寶站」。12/6 為 1 雙遼支路、3 嘉陵路、4 四行倉庫（蘇州河）。其他連線只表示前後順序，機場箭頭保留。

## 第七輪：每日地圖預設視角與恢復

相機與舞台的唯一參數來源為 `assets/day-map.js` 的 `DEFAULT_VIEW`，`defaultLayout()` 與 `applyDayCamera()` 同時供瀏覽器和離線檢查使用：俯角 50°、水平偏轉 20°、板面投影寬度 92%。舞台依板面投影比例調高，至少 300px；不加入入場動畫，維持按需繪製。數字小牌固定 32px、字級 17px，碰撞時移位加引線，原座標不移；點編號或放大可看地名與副標。鍵盤可使用左右旋轉按鈕；聚焦 canvas 後支援左右鍵、＋／−、Home 重設。

每日控制按鈕在 HTML 預設 disabled，首個可見 3D frame 成功後才啟用；manifest／初始化失敗仍可使用靜態圖與燈箱。context lost 會顯示備援，200ms 後若仍可見就重建；分頁返回可見時也會嘗試，包含開場示意圖在內最多兩個 context。永久初始化失敗可由「啟用 3D」手動重試。照片與靜態地圖燈箱先綁定，再啟動地圖網路請求。

`window.__dayMaps.maps` 每張（含 overview）另提供 `contextLostCount`、`rebuildCount`、`buttonsEnabled`；重建次數只計成功建立過之後再次成功的場景，不把第一次初始化算重建。每日 controls 等首幀成功；overview 的 buttonsEnabled 表示自轉按鈕可見且場景存在（減少動態下為 false）。數字小牌的 `aria-label` 含完整地名與副標。

離線檢查（無下載、無新增套件）：

```sh
node scripts/verify_day_map_view.mjs
node scripts/verify_day_map_lifecycle.mjs
```

第一支使用實際 THREE 相機及獨立正交投影方程，檢查三日 375／768／1024 舞台寬與額外 279／301 窄舞台的四角、每個編號與不重疊小牌；第二支以模擬 DOM／GPU 邊界執行真實模組，檢查恢復、配額、初始化失敗、按鈕、閒置繪圖與慢網路燈箱。它們不代表實際 Safari、觸控或畫面驗收。第七輪 Playwright 導航無回應，這些實機項目仍待 Tech Lead 驗收；本輪不含發布。

地圖 HTML 產生器 `build_round6_maps.py` 已同步停用屬性與旋轉按鈕；本輪只讀呼叫 figure 核對輸出，未重建或修改任何圖檔。


## 第八輪：時間軸與心得版隔離

新增外灘、人民廣場、和平飯店的 OSM 官方查證資料，來源與範圍代表點的限制記在 `assets/map-research.md`，原始回應保留於 `evidence/round8-osm-*`。三個新點皆有 `itineraryOnly: true`，`main.js` 在把資料送進心得版地圖或地名清單前先排除；原有地點、心得 HTML、CSS、靜態備援及 `map.js` 保持不變。行程版每日站號由 `build_round6_maps.py` 的站點表指定，不能用圖釘陣列位置重新編號。

範圍牌 2–5 寬 44px、單號／轉乘牌寬 32px，碰撞檢查使用相同寬度；預設板面投影仍為 92%。新增點都在既有底圖範圍，使用原 38 張快取，新增下載 0 張。逐字、站點照片、地圖來源與編號、五種舞台寬度及離線生命週期檢查請跑上方六支驗證腳本；生命週期腳本會在需要時以 Node 內建旗標重啟自身，不下載套件。

第八輪的 Playwright 連接器導航多分鐘無回應，**未做畫面驗收**。375px／平板版面、真實 WebGL 數字、燈箱觸控及心得版畫面回歸仍未測；離線檢查不等於真實瀏覽器通過。修改僅在本機，未發布。
