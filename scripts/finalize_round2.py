"""Append the round-two receipt without altering the first-round record."""
from pathlib import Path
import json,difflib
root=Path(__file__).resolve().parents[1]
e=root/'evidence'
base=json.loads((e/'round2-baseline.json').read_text())
verification=(e/'round2-verification.txt').read_text()
report=root/'REPORT.md'
original=report.read_text().split('\n## 第二輪：')[0]
body='''
## 第二輪：插畫與旅途照片整合

日期：2026-12-09。**圖片整合已完成；靜態檢查與手機驗收通過；桌機完整瀏覽器驗收未通過，不能視為全項驗收完成。** 未發布，未執行任何 git 指令；8793 預覽服務未動。

### 目標、範圍與完成內容

將提供的 6 張插畫、20 張照片接入同一個 index.html；驗收為原文逐字不變、圖片原比例／精確 alt／正確尺寸／完整性、無外部資源、兩尺寸及燈箱互動。未新增遊記敘事。

- 封面改為完整橫幅明信片；每天主圖按原圖比例，粗框與角標移到圖外；手機保留小郵戳。
- 三天總覽新增食物插畫；12/4 共用小籠包，合計 27 個插畫／照片 img 圖位、26 個不同素材。
- 當日全文後分別加 7／8／5 張照片。白邊、自然比例、依 HTML 次序排列；手機兩欄，桌機三至四欄。
- 原生 dialog 燈箱提供關閉鈕、Escape、背景關閉、Tab／Shift+Tab 焦點管理與回到原縮圖。放大圖受視窗尺寸限制。減少動態設定下不做動畫。
- 靜態 HTML 直接引用真圖，保留 lazy／async；所有 28 個靜態 img（含地圖）有正確原始尺寸。SVG 備援與四 key 插畫設定保留。
- 加入指定頁尾圖片說明，README 更新換插畫與增刪照片方法。
- 第一輪 assets/evidence 整個搬到根目錄 evidence，並加入 .gitignore。第一輪報告中的舊證據路徑請改看同名 evidence 檔案；這不代表部署工具會自動排除所有文件，發布仍由 Tech Lead 決定。
- source、_dispatch、26 張原圖、assets/map.js、map-places.json、map-static.svg 與 vendor 全部未修改。地圖 img 的尺寸／lazy／async 屬 index.html 標記，沒有更改地圖功能。

### 驗收逐項結果

- [x] verify_text exit 0：32/32 原文、7/7 粗體；腳本未修改或放寬。另比對三天 story HTML 與結尾 section 完全相同，source SHA-256 與第一輪相同。
- [x] verify_site exit 0：26/26 引用存在、27 個圖位精確 alt、28/28 原圖尺寸、26/26 bytes＋SHA-256、0 HTML 外部網址、交付文字檔隱私掃描。
- [x] 開工先記錄 evidence/assets-sha256.txt，收工由 verify_site 再核對；原檔未壓縮、裁切、改名或移動。
- [x] 390×844：scrollWidth=clientWidth=390；26 張不同素材全部 naturalWidth>0。封面＋三天主圖四個圖位比例誤差最大約 0.0082%，低於 2%。派工單表格共四個大圖圖位，沒有增造第五張。
- [x] 手機：Enter 可開燈箱，圖在視窗內；Tab 與 Shift+Tab 留在關閉鈕；Esc 與關閉鈕可關，焦點回到原縮圖。背景關閉以 DOM click 事件驗證，未完成原生滑鼠背景點擊。
- [x] 手機：Playwright 點地圖 Day 2 後 hash=#day2，12/5 頂部距視窗頂約 53.2px；WebGL 實際繪製 5807 三角面，地圖近照確認非空白。離屏旗標 running=false。
- [x] 手機正常驗收 console 0 error；Chromium 留有既有 WebGL 驅動效能 warning，詳見 console 檔。
- [ ] 1440×900 完整驗收：靜態尺寸無橫向溢出，四個大圖比例誤差最大約 0.0038%；但兩次快取重載出現本機 ERR_CONNECTION_RESET／ERR_SOCKET_NOT_CONNECTED，涉及模組及少數照片。最後一次只有 23/26 素材成功、地圖未初始化，因此桌機截圖**不是通過證據**。
- [ ] 桌機燈箱、Esc 焦點返回、Day 2、WebGL 與 console 零 error：尚未成功完成；不可沿用手機結果視為桌機已測。
- [ ] 本輪未完成瀏覽器的圖片載入失敗 SVG 備援、prefers-reduced-motion 實測；只完成對應程式與 CSS 靜態檢查。也未做 Safari、Firefox、真實手機或螢幕閱讀器測試。

### 瀏覽器與傳輸量證據

只使用 Playwright 連接器，沒有操作日常瀏覽器或從 shell 啟動瀏覽器。本機用指定 python3 http.server 8791 並經 curl 確認 HTTP 200。未碰 8793。收工已用 Ctrl+C 結束本次 8791 服務，刪除 .playwright-mcp/ 暫存；連接器分頁關閉呼叫未回傳，無法確認分頁已關閉。

| 尺寸 | 首屏傳輸 | 全部載入傳輸 | 說明 |
| --- | --- | --- | --- |
| 390×844 | 3,792.034 KB | 10,500.882 KB | 冷載入實測，KB=1000 bytes；包含 HTML 與 resource transferSize，不是只計圖片。首屏包含瀏覽器預取的 lazy 圖片；兩數為最後補強 Tab 焦點前量測，後續只有小段 main.js 焦點處理變更，未重新取得最終冷載數值。 |
| 1440×900 | 未取得有效數值 | 未取得有效數值 | 快取重載且有連線失敗，不能把記錄中的低傳輸量當完整冷載結果。 |

截圖與量測檔：

- evidence/round2-mobile-390x844.png：最終手機整頁，圖片載完且地圖捲入視窗後重截。
- evidence/round2-mobile-hero.png、round2-mobile-map.png、round2-mobile-lightbox.png：手機局部。
- evidence/round2-desktop-1440x900.png：桌機整頁，**未通過／有資源載入失敗**，保留供診斷。
- evidence/round2-desktop-hero.png：桌機 Hero 視覺記錄，不能替代完整驗收。
- evidence/round2-mobile-first-screen.json、round2-mobile-loaded.json、round2-mobile-interactions.json。
- evidence/round2-desktop-first-screen.json、round2-desktop-loaded.json：失敗回合診斷，非通過資料。
- evidence/round2-mobile-console.txt、round2-desktop-console.txt。
- evidence/round2-verification.txt、assets-sha256.txt、round2-review.md、round2-rework.md。

### 獨立審查與限制

採不同模型 gpt-6-astra subagent 唯讀審查，已讀程式與手機截圖，未發現圖片整合的阻擋或重要缺陷；Tab 修正與 README 路徑再複查通過。AGY／Tech Lead 本輪沒有可直接呼叫的審查介面，且工作區外 dispatcher 不在授權範圍，因此採不同模型替代；未把它宣稱為 Tech Lead 已核准。root 完成手機瀏覽器證據驗證，桌機仍待重驗。

兩次桌機重載失敗後停止相同嘗試，改嘗試全新隔離 context／停用快取；後續 Playwright 呼叫持續無回應，相關批次終止，沒有拿失敗畫面冒充完成。詳細重做分類：dialog-focus-escape、offscreen-webgl-capture、cached-local-connection-reset、browser-batch-stall，見 round2-rework.md。未寫工作區外錯誤累計；尚無充分證據需升級永久規則。

殘餘風險：桌機完整實測、最終版本冷載傳輸量、真實背景點擊、SVG 失敗備援與減少動態需在連接器恢復後補驗。網站本身沒有外部依賴，原圖保持使用者提供的大小，完整載入約 10.5 MB；沒有擅自壓縮。

### 兩支腳本實際輸出

```text
'''+verification+'''```

### 第二輪變更檔案與行數

下列以開工快照與收工文字逐行比較（未用 git）；替換計為刪除＋新增。README／REPORT 的舊內容仍可從快照查證。驗證截圖為二進位，不以行數計。

<!-- ROUND2_FILE_TABLE -->
'''
report.write_text(original+body)
for _ in range(3):
 rows=['| 檔案 | 收工總行數 | 新增／刪除 |','| --- | ---: | ---: |']
 names=['index.html','assets/style.css','assets/main.js','assets/image-loader.js','assets/postcards.json','scripts/verify_site.py','scripts/connect_images.py','scripts/finalize_round2.py','README.md','REPORT.md','.gitignore']
 for name in names:
  after=(root/name).read_text().splitlines(); before=base.get(name,'').splitlines()
  diff=list(difflib.ndiff(before,after))
  rows.append(f'| `{name}` | {len(after)} | +{sum(x.startswith("+ ") for x in diff)} / −{sum(x.startswith("- ") for x in diff)} |')
 evidence=list(sorted(p for p in e.iterdir() if p.name.startswith('round2-') or p.name=='assets-sha256.txt'))
 for p in evidence:
  if p.suffix=='.png': rows.append(f'| `evidence/{p.name}` | 二進位 {p.stat().st_size:,} bytes | 新增 |')
  else: rows.append(f'| `evidence/{p.name}` | {len(p.read_text().splitlines())} | 新增 |')
 report.write_text(original+body.replace('<!-- ROUND2_FILE_TABLE -->','\n'.join(rows)))
print('REPORT.md round two appended; desktop acceptance explicitly incomplete.')
