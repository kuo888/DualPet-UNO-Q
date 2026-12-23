[README.md](https://github.com/user-attachments/files/36743975/README.md)
# DualPet Plus｜會回應手勢的 UNO Q 陪讀桌寵

讀書時，我想知道什麼時候能休息，卻常在拿起手機看倒數時被通知分心。我把提醒放到桌上的 Arduino UNO Q。開始專注後就能關掉網頁，時間一到，板上的像素貓會跳起來，RGB 燈也會變色。休息時可以伸手摸摸網頁裡的小貓，板上的貓也會跟著回應。

## 使用方式

1. 在「陪讀小屋」設定專注與休息時間。專注亮綠燈、暫停亮黃燈、休息亮藍燈，計時結束時燈光輪流變色。
2. 正式專注每分鐘可獲得 1 枚金幣，每回另得 5 XP。商店有 20 項商品，包含食物、頭飾、家具和房間。10 秒示範與休息不計分。
3. 打開「隔空摸頭」，允許筆電鏡頭並先移開手一秒。手腕留在畫面側邊，手掌橫著滑過額頭，或用指腹輕搔耳根。移開手後等約 3 秒可再試。成功摸頭可增加 10 點心情和 1 XP，心情上限為 100。
4. 鏡頭不可用時，可用「手動摸頭」送出同一個互動事件。

## 系統架構

| 執行位置 | 程式 | 負責工作 |
| --- | --- | --- |
| 筆電瀏覽器 | assets/index.html | 用 MediaPipe Hand Landmarker 取得手部關鍵點，判斷觸碰位置，以 Canvas 合成手部與貓咪，播放提示音 |
| UNO Q 的 Linux 處理器 | python/main.py | 執行 WebUI 與 API，使用單調時鐘計時，管理寵物、金幣、商店與紀錄 |
| UNO Q 的 STM32 微控制器 | sketch/sketch.ino | 接收 Bridge 指令，更新 8 × 13 LED 點陣與 RGB 狀態燈 |

### 從手勢到實體表情

瀏覽器依手指位置與移動判斷是否摸到小貓，成功時送出 `POST /api/pet`。攝影機畫面留在筆電。Python 取出佇列中的動作，更新心情與經驗值，再呼叫 `Bridge.call("pet_plus", code)`。不同部位在網頁上有不同反應，板上共用摸頭動畫。

狀態碼的十位是燈光，個位是動作。例如專注結束時送出 `46`，其中 4 代表循環變色，6 代表跳躍。Python 在狀態改變時立即傳送，平時約每秒更新一次。微控制器自行播放動畫。連線後若約 3 秒沒收到更新，微控制器會顯示警示。

## 安裝與啟動

需要可執行 Arduino App Lab 的 UNO Q，以及能透過 SSH 連線的電腦。將專案放在板子的 `~/ArduinoApps/dualpet-plus`，確認該目錄直接包含 `app.yaml`、`assets`、`python` 和 `sketch`。相依設定在 `app.yaml` 與 `sketch/sketch.yaml`。

在電腦終端機執行以下指令。將 BOARD_IP 換成板子目前的 IP。此例假設 WebUI 使用 7000 埠。

```powershell
ssh -o ExitOnForwardFailure=yes -L 7700:127.0.0.1:7000 arduino@BOARD_IP
```

登入板子後，若 App 尚未執行，輸入以下指令。

```bash
arduino-app-cli app start ~/ArduinoApps/dualpet-plus
```

需要查詢 WebUI 埠號或排查錯誤時執行以下指令。

```bash
arduino-app-cli app logs ~/ArduinoApps/dualpet-plus
```

保持 SSH 視窗開著，用筆電 Chrome 或 Edge 前往 [http://localhost:7700](http://localhost:7700)。若最新紀錄中的 Local URL 埠號有變，請重新連線並把指令中的 7000 換成實際埠號。

## 驗證與限制

- 選「10 秒示範」開始後關閉網頁。保持板子供電且 App 持續執行，觀察倒數結束時的跳躍與變色。要聽提示音則需保留網頁並啟用音效。App 重新啟動會中止未完成的倒數。
- 手部模型和 WASM 從 jsDelivr、Google Storage 載入，請確認筆電可連網。手部前後遮擋由二維關鍵點與影像估算，光線變化、手腕角度或相似背景會影響輪廓。
- 板端存檔依賴目錄寫入權限。名字、部分配件與日記快取保存在原瀏覽器。控制頁無登入機制，請在可信任的網路使用。
