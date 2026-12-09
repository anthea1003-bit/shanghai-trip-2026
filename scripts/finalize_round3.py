#!/usr/bin/env python3
"""Record round-three acceptance evidence and line counts, without git."""
from pathlib import Path
import difflib
import json
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
baseline = json.loads((ROOT/'evidence/round3-baseline.json').read_text())
old_report = baseline['REPORT.md']['text']
section = '''

## 第三輪：同站新增行程版

日期：2026-12-09。狀態：行程頁面與互連已實作，靜態／HTTP 檢查通過；**瀏覽器驗收未完成，不宣稱整體驗收通過**。未執行 git、push、部署或發布。

### 目標、範圍與實作

- [x] `source/itinerary-2026-12-04-to-06.md` 逐字轉為 `itinerary/index.html`：標題與日期、三張總覽票根、三天分區條列、推薦整理明信片背面。
- [x] 使用共用復古色盤、紙張、郵戳、四張海報、食物插畫、20 張旅途照片、相同 alt、燈箱、3D 地圖與當天錨點。
- [x] 心得版頁首導覽與頁尾新增兩版切換，兩頁目前版本各有 aria-current。心得版移除本輪新增導覽後，HTML 與開工快照完全相同。
- [x] 行程版資源使用 ../assets/ 相對路徑。共用 main.js 依 import.meta.url 解析地圖資料與 postcards 設定，設定中的圖檔依網站根目錄解析，支援 Pages 專案子路徑。
- [x] README 說明修改行程 Markdown 後執行 create_itinerary.py；產生器只寫行程頁面，不寫來源或首頁。平常閱讀不需 build。
- [x] 素材內容／檔名、source、_dispatch、map.js、map-places.json、vendor 保持不變。

派工單 G 提到 image-loader.js 的相對路徑修正，但該檔不在允許修改清單；依「有衝突以不動為準」保留原檔。把原載圖函式承接到允許修改的 main.js，修正 URL 後供兩頁共用；原 image-loader.js 不再被入口引用。沒有複製成兩套執行中的 JS 或 CSS，地圖程式保持原樣。

### 驗收結果

| 驗收 | 結果與證據 |
| --- | --- |
| 心得逐字與粗體 | PASS，32/32、7/7；原 verify_text.py 未修改 |
| 行程逐字與粗體 | PASS，51/51、12/12；25/25 清單逐點同序；title／description／zh-Hant 通過 |
| 心得獨有句 | PASS，指定三句全部不存在於行程版可見文字 |
| 首頁授權範圍 | PASS，移除新增的頁首／頁尾版本導覽後，與基準逐字一致 |
| 兩頁資源／外部網址 | PASS，本地引用 92 筆；兩頁外部網址 0；不允許以 / 開頭資源；交付文字隱私掃描通過 |
| 圖像完整性 | PASS，兩頁各 26/26 素材、27 個精確 alt、28/28 圖位尺寸；原始素材 SHA-256／位元組數 26/26 未變 |
| 切換與當天錨點 | 靜態 PASS，兩頁頁首頁尾互連與 aria-current 8/8；當天 id 存在；點擊／捲動未測 |
| HTML 結構 | root 與獨立 reviewer 檢查：兩頁標籤完整配對、無重複 id |
| 子路徑 HTTP | PASS，43/43 回應 200，含兩頁與切換目標、圖片、共用 JS/CSS/JSON；見 round3-subpath-http.json；不是瀏覽器通過證據 |
| 390×844，兩頁 | **未測**：連接器未回傳，沒有整頁截圖／橫向捲動／console／naturalWidth 結果 |
| 1440×900，兩頁 | **未測**：同上；第二輪心得版桌機的未完成項目仍未解決 |
| WebGL、Day 2、燈箱與互連點擊 | **未測**：無法確認 3D 畫出、12/5 捲動、開關燈箱、Esc 焦點返回與實際兩頁往返 |
| 子路徑瀏覽器 | **未測**：僅有 HTTP 與靜態解析證據，不能替代瀏覽器 |

### 瀏覽器嘗試與截圖

先以持續 shell session 起指定 python3 http.server 8791，curl 回 HTTP 200 後呼叫 Playwright browser_navigate；持續未回傳，等待後終止工具 cell。改用 browser_tabs 的全新 isolatedContext round3 開行程頁，仍無回應，終止等待。服務日誌沒有瀏覽器 GET，不能據此判定網站本身有錯，也不能判定已成功開頁。

兩種方式失敗後停止相同路線，改用只服務工作區的子路徑預覽腳本，在 /shanghai-trip-2026/ 下逐一取得兩頁及資源。沒有讀取或暴露工作區上層。兩次預覽服務均已 Ctrl+C 結束；沒有碰 8793。本機 .playwright-mcp/ 已清理。遠端 Playwright 待處理呼叫與分頁是否已結束無法確認，未嘗試操作日常瀏覽器。

**本輪沒有成功取得截圖，故不存在可引用的 evidence/round3-*.png。** 沒有使用第二輪截圖冒充本輪證據，也沒有從 shell 啟動瀏覽器。指定的手機／桌機、子路徑視覺與互動驗收需待連接器可用後補測。

### 獨立審查與限制

實際 reviewer：獨立 gpt-6-astra subagent，未參與頁面或腳本編輯；初審及維護流程／子路徑工具複查均未發現實質問題。AGY 無可直接呼叫工具，外部 dispatcher 不在本輪授權工作區內，因此採不同模型唯讀審查，不代表 Tech Lead 已核准。另一內部 worker 只負責擴充 verify_site.py，未擔任獨立 reviewer。

殘餘風險：main.js 共用路徑與頁首導覽布局有變更，但尚未有本輪瀏覽器實測。兩頁版面、照片載入、WebGL 與燈箱仍需實機驗證；Safari、Firefox、真實手機亦未測。靜態可見文字檢查不模擬完整 CSS。

### 證據檔

- evidence/round3-verification.txt：三支驗證與歷史範圍檢查的 stdout、exit code。
- evidence/round3-subpath-http.json：43 筆子路徑 HTTP 結果。
- evidence/round3-browser-attempts.md：兩種連接器方式失敗與未測範圍。
- evidence/round3-review.md：獨立審查與複查。
- evidence/round3-rework.md：html-fragment-balance、local-http-probe-bug、browser-connector-stall；記錄修正、限制與教訓。未寫工作區外錯誤累計，無足夠依據要求新增永久規則。
- evidence/round3-baseline.json：開工快照，用於比對允許範圍與行數。

### 腳本實際輸出

{verification}

### 第三輪變更檔案與行數

與開工快照逐行比較；替換計為刪除＋新增，未使用 git。只列新增／修改的檔案；原圖與地圖程式未改。下表包含本節本身。

{changes}
'''

# Write the report before the final privacy audit.
report = ROOT/'REPORT.md'
report.write_text(old_report+section.format(verification='待執行最終檢查。',changes='待彙整。'))
outputs=[]
for args in [('scripts/verify_text.py',), ('scripts/verify_itinerary.py',), ('scripts/verify_itinerary.py','--round3-scope'), ('scripts/verify_site.py',)]:
    result=subprocess.run([sys.executable,*args],cwd=ROOT,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'},capture_output=True,text=True)
    outputs.append('$ python3 '+' '.join(args)+'\n'+result.stdout+result.stderr+f'exit {result.returncode}\n')
    if result.returncode:
        print(outputs[-1]);raise SystemExit(result.returncode)
verification='\n'.join(outputs)
(ROOT/'evidence/round3-verification.txt').write_text(verification)

def changes():
    rows=['| 檔案 | 總行數 | 新增／刪除 |','| --- | ---: | ---: |']
    paths=[ROOT/'index.html',ROOT/'README.md',ROOT/'REPORT.md']
    for folder in ('assets','scripts','itinerary'):
        paths += [p for p in (ROOT/folder).rglob('*') if p.is_file() and p.suffix in {'.js','.css','.py','.html'} and '__pycache__' not in p.parts]
    paths += list((ROOT/'evidence').glob('round3-*'))
    for path in sorted(set(paths)):
        rel=str(path.relative_to(ROOT)); text=path.read_text();before=baseline.get(rel,{}).get('text') or ''
        if rel in baseline and before==text:continue
        added=removed=0
        for tag,i,j,k,l in difflib.SequenceMatcher(None,before.splitlines(),text.splitlines()).get_opcodes():
            if tag in ('replace','insert'):added+=l-k
            if tag in ('replace','delete'):removed+=j-i
        rows.append(f'| `{rel}` | {len(text.splitlines())} | +{added} / −{removed} |')
    return '\n'.join(rows)

for _ in range(4):
    report.write_text(old_report+section.format(verification='```text\n'+verification+'```',changes=changes()))
print(verification)
print('REPORT.md third-round evidence appended; browser checks remain unverified.')
