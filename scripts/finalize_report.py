"""Capture final checks and maintain a compact, reproducible delivery receipt."""
from pathlib import Path
import json, subprocess, hashlib
ROOT=Path(__file__).resolve().parents[1]
E=ROOT/'assets/evidence'
log=E/'verification.txt'
log.touch()
checks=[]
for cmd in [['python3','scripts/verify_text.py'],['python3','scripts/verify_site.py'],['node','--check','assets/main.js'],['node','--check','assets/map.js'],['node','--check','assets/image-loader.js']]:
    p=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True)
    checks.append('$ '+' '.join(cmd)+'\n'+p.stdout+p.stderr+f'exit {p.returncode}\n')
    if p.returncode:raise RuntimeError(checks[-1])
log.write_text('\n'.join(checks))
sourcehash=hashlib.sha256((ROOT/'source/shanghai-2026-12-04-to-06.md').read_bytes()).hexdigest()
provenance=json.loads((ROOT/'vendor/three/provenance.json').read_text())
mapnotes=(ROOT/'assets/map-research.md').read_text()
body='''# 上海三天兩夜遊記：交付與驗收

日期：2026-12-09。狀態：本機靜態網頁完成，未發布。

## 計畫完成情形

- [x] 唯讀原文、逐字轉換、座標查證、three.js 釘版。
- [x] Hero、3D 示意圖、三天票根、三張全文明信片、結尾明信片背面。
- [x] 四張原創 SVG 海報與一行設定換圖；手機／桌機版面。
- [x] 兩支驗證腳本、兩尺寸畫面、互動、節能、fallback 與換圖實測。
- [x] 獨立只讀審查、修正、證據與報告。

沒有執行 git、建立 repo、push、部署或公開發布；沒有修改 source 或 _dispatch；沒有改寫或壓縮使用者原圖。沒有全域安裝套件。頁面只載入本地資源，使用系統字型。

## 驗收清單與實際結果

| 項目 | 結果／證據 |
| --- | --- |
| 原文逐字與粗體 | 32/32 文字單位，7/7 粗體單位；front matter title/description、zh-Hant、禁詞檢查通過 |
| 站點檢查 | 本地引用存在、HTML 無外部網址、交付文字檔無禁止個資字串、四個 SVG 圖位、設定檔通過 |
| 390×844 | scrollWidth = clientWidth = 390；完整截圖已存 |
| 1440×900 | scrollWidth = clientWidth = 1440；完整截圖已存 |
| 3D 確實繪製 | WebGL 模式；5807 個三角面；手機 canvas 352×350，抽樣 12489 個非透明像素、457 種顏色；桌機 1198×440，34909 個非透明像素、699 種顏色 |
| Day 2 跳轉 | 兩尺寸皆以 Playwright 點擊地圖 Day 2，hash = #day2；12/5 明信片頂端距視窗上緣約 52.7px |
| 離屏停止 | 手機 frames 50 → 50；桌機 frames 48 → 48；visible=false、running=false |
| 拖曳 | 暫停自轉後，手機尺寸以滑鼠拖曳 rotation 0.0075285 → 0.5355285；桌機 0.0066745 → 1.8036745 |
| 手機上下捲動 | Chromium 390×844 原生模擬 touch 手勢從 canvas 開始，scrollY 782 → 1154，未被攔截 |
| 減少動態 | 模擬 prefers-reduced-motion 並重新載入：frames 1 → 1、rotation=0、running=false、暫停按鈕隱藏 |
| 分頁隱藏 | 合成 visibilitychange 並覆寫 document.hidden，frames 4 → 4，running=false；測後恢復屬性。原生背景分頁切換未實測 |
| WebGL 替代 | 初始化前令 WebGL context 回傳 null：mode=static、canvasCount=0、fallbackVisible=true、errors=[]、無溢出 |
| 換圖 | 暫存 90×150 PNG 同時替換 cover/day1，兩圖 loaded=artwork；day1 顯示 336×560，比例 0.6 與原圖一致。還原後四圖皆 placeholder；測試圖與設定已刪除 |
| Console | 兩尺寸最終驗收 0 error。Chromium 軟體 GPU 的 ReadPixels 效能 warning 有出現，不能宣稱零 warning |
| 零 build | 標準 Python 靜態伺服器回 HTTP 200，直接開啟 index.html |
| 清理 | HTTP 伺服器以 Ctrl+C 結束，Playwright 測試頁關閉，.playwright-mcp 已刪除 |

原圖依原比例呈現；封面本身有 1.5° 紙張旋轉，所以 getBoundingClientRect 的外框比值不等同圖片比例，並非拉伸。README 說明建議比例、尺寸、右下郵票安全區，以及四個檔名設定。

## 截圖與證據

為遵守只允許 assets/** 等路徑的寫入清單，evidence 放在 assets/evidence/，未另建工作區根目錄 evidence/。

- [桌機完整頁面](assets/evidence/desktop-1440x900.png)
- [手機完整頁面](assets/evidence/mobile-390x844.png)
- [手機 Hero 原尺寸](assets/evidence/mobile-hero.png)
- [3D 地圖細節](assets/evidence/map-detail.png)
- [WebGL 關閉的替代地圖](assets/evidence/webgl-fallback.png)
- [直式測試圖換入封面](assets/evidence/portrait-swap.png)
- [瀏覽器測量與網路紀錄](assets/evidence/browser-checks.json)
- [驗證腳本 stdout 與 exit code](assets/evidence/verification.txt)

## 獨立審查與限制

實際 reviewer：獨立 gpt-6-astra 子代理，未參與頁面製作。檢查全文對照、程式與既有畫面證據。agy 工具在本次工具集合不可用，且本次禁止工作區以外的派工與檔案操作，因此採不同模型的只讀審查，未呼叫 Claude CLI、未向外部 Tech Lead 派工。Tech Lead 的後續發布及最終核准不在本次執行範圍。

審查發現：換圖 loader 只接受英數／底線／連字號，驗證器原先較寬鬆。已統一兩處規則並在 README 說明；合法三案例與非法四案例的最小檢查通過。獨立 reviewer 再次只讀核對後確認 P2 已解決，finding 關閉。

未做／實測限制：

- 沒有在真實 iPhone、Android、Safari 或 Firefox 實測；本次是獨立無頭 Chromium。
- 沒有實測原生背景分頁 visibility 切換；只驗證合成事件後停止計數。IntersectionObserver 離屏為真實捲動測試。
- 換圖實際使用 PNG 直式測試圖；jpg/webp 共用相同 Image.decode 流程，但未逐一放入兩種格式的樣本。橫式 SVG 海報已實際呈現。
- 減少動態的重新載入情境通過；執行中切換時曾看到偵錯旗標未即時更新，因此已讓 frame tick 同步設定。最終採重載結果，未把執行中切換列為完整驗收。
- 尚未取得 Anthea 的最終插畫；目前四張原創幾何 SVG 是完整預設畫面。
- 地圖是可旋轉的示意陸地，不是上海行政邊界；河道為概括曲線，沒有繪製未證實的交通路線。市中心接近的標點可能聚集；重疊的浮動名稱會隱藏，三日清單仍列出所有採用地名。
- 嘉陵菜市場等未取得可靠唯一位置的地方沒有標點，詳見下方原因。
- 驗證器的「可見文字」是 HTMLParser 可見節點檢查，不模擬完整 CSS；另以瀏覽器檢視版面。隱私掃描範圍為本次交付物，沒有把唯讀 source/_dispatch 當成網站交付內容。

## 修正紀錄與教訓

- `initial-render-gap`：第一輪完整截圖看到離屏圖位未載入，以及 3D 首次繪圖前空白。改為直接載入四張小型 SVG，並在第一個 WebGL frame 成功後才隱藏靜態地圖。最終截圖已重新驗收。
- `asset-validation-mismatch`：獨立審查找到設定驗證與實際載入接受的檔名不一致，已統一白名單與文件。
- `mobile-heading-collision`：手機原尺寸畫面確認英文大標與郵戳過近，縮小手機英文標題並重新截圖、確認 390px 無橫向溢出。
- 座標研究的 Overpass 端點拒絕查詢，改讀 OpenStreetMap 官方唯讀 API，不猜測座標、不重試繞過拒絕。

這些是本次範圍內修正；未修改全域規則或外部錯誤統計檔，不需要新增永久規則。

## 驗證命令實際輸出

```text
CHECK_OUTPUT
```

## three.js 版本、來源、SHA-256

釘版 0.180.0；MIT。npm 官方 registry 的 SHA-512 integrity 已先核對，再從壓縮檔只讀取兩個 module 與授權。沒有 npm install、沒有執行供應商安裝腳本。

- [官方版本 metadata](https://registry.npmjs.org/three/0.180.0)
- [官方壓縮檔](https://registry.npmjs.org/three/-/three-0.180.0.tgz)
- 原始壓縮檔 SHA-256：`ARCHIVE_HASH`

HASH_TABLE

完整憑據：vendor/three/provenance.json。網站不會向 registry 發出請求。

## 地圖標點座標與來源

MAP_NOTES

## 變更檔案與行數

全部為本次新增；本來存在的 assets/postcards/ 目錄保留空白。圖片是二進位，以位元組數列出；其餘以文字行數列出。未使用 git diff。

FILE_TABLE

唯讀原文目前 SHA-256：`SOURCE_HASH`。本次所有寫入均落在核准交付路徑，原文未修改。
'''
body=body.replace('CHECK_OUTPUT','\n'.join(checks).rstrip()).replace('ARCHIVE_HASH',provenance['archive_sha256']).replace('SOURCE_HASH',sourcehash).replace('MAP_NOTES',mapnotes.removeprefix('# 地圖標點查證\n'))
body=body.replace('HASH_TABLE','| 檔案 | SHA-256 |\n| --- | --- |\n'+'\n'.join(f'| {name} | `{value}` |' for name,value in provenance['files_sha256'].items()))
files=[ROOT/'index.html',ROOT/'README.md',ROOT/'REPORT.md',ROOT/'.gitignore']
for folder in ['assets','scripts','vendor']:
    files += [p for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts]
report=ROOT/'REPORT.md'
for _ in range(4):
    rows=['| 檔案 | 行數／大小 |','| --- | --- |']
    for p in sorted(files):
        if p.suffix=='.png': count=f'{p.stat().st_size:,} bytes（二進位）'
        else: count=f'{len(p.read_text().splitlines())} 行'
        rows.append(f'| `{p.relative_to(ROOT)}` | {count} |')
    report.write_text(body.replace('FILE_TABLE','\n'.join(rows)))
print('\n'.join(checks))
print('REPORT.md updated.')
