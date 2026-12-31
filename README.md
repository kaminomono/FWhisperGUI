# FWhisperGUI 語音轉錄工具

Windows 用的語音轉文字圖形介面：以 faster-whisper 等本機辨識引擎把影片、直播存檔轉成字幕，並提供校對、修正字典、AI 校正 / 翻譯 / 整理（摘要）等後製功能。主要為 VTuber 直播存檔（日文）的字幕與整理而設計。

> 本程式只是「工具」，不包含、也不散布任何影音內容、字幕、歌詞或模型權重。請先閱讀下方的「[著作權與使用者責任](#著作權與使用者責任)」。

---

## 功能概要

- **轉錄**：faster-whisper（tiny ~ large-v3、kotoba-whisper）、Haas-JA（speech.cpp）、Cohere Transcribe 2（CrispASR）；人聲分離、自動增益、VAD、辨識幻覺過濾、自動斷句
- **加入網址**：透過 yt-dlp 下載音訊（與字幕）後直接轉錄
- **校對視窗**：逐段播放原音、修改、分割 / 合併、重新辨識、修正字典
- **AI 後製**（本機 llama-server 或雲端 API）：AI 校正、雙語字幕翻譯、整理（整體摘要、內容時間軸、主題分析、YouTube 章節、歌單）
- **待補清單**：整理後列出需要使用者確認的資料（曲名、原唱、遊戲名詞、聽不清楚的名稱），補完只重跑受影響的段落
- **多人連動**：依聲音標註說話者（可從單人音檔建立聲音樣本），整理時寫出是哪一位說的；輸出 `.spk.srt`
- **網頁版報告**：整理結果另存 `.summary.html`（節奏、說話比例、表格、關係圖）
- 字幕全文搜尋、模型比較測試、辨識模型清單（線上更新 / 自訂模型）

## 系統需求

- Windows 10 / 11（64 位元）
- Python 3.9 以上（找不到時，程式會詢問是否用 winget 安裝 Python 3.12）
- 建議 NVIDIA 顯示卡（CUDA 12）；沒有也能用 CPU 執行，只是比較慢
- 磁碟空間：執行環境約 2 ~ 3 GB，另加模型（每個數百 MB ~ 數 GB）

## 安裝與使用

1. 從 [Releases](../../releases) 下載 `FWhisperGUI.exe`。
2. 第一次執行時，按主視窗的「安裝 / 修復環境」，程式會在 `%LOCALAPPDATA%\FWhisperGUI\venv` 建立執行環境並安裝所需套件。
3. 加入影音檔（可拖曳）或按「加入網址...」，選擇模型後按「開始轉錄」。
4. 需要 Haas-JA、Cohere Transcribe、人聲分離、本機 AI 時，到「擴充元件...」安裝；yt-dlp / deno 在「加入網址」視窗的「工具」區下載或指定位置。

### 從原始碼執行 / 自行打包

```bat
py whisper_gui.py
```

打包成單一 exe：執行 `build_exe.bat`，會自動建立打包環境並輸出 `FWhisperGUI.exe`。也可以手動打包：

```bat
py -m pip install pyinstaller tkinterdnd2
py -m PyInstaller --onefile --windowed --name FWhisperGUI whisper_gui.py
```

散布 exe 時，請一併附上 `LICENSE`、`THIRD_PARTY_NOTICES.txt` 與 [`licenses/`](licenses) 裡的授權原文。若用不同版本的 Python 打包，請把 `licenses/Python-LICENSE.txt` 換成該 Python 安裝目錄裡的 `LICENSE.txt`。

## 資料存放位置與隱私

所有設定與下載的元件都在 `%LOCALAPPDATA%\FWhisperGUI`：

| 位置 | 內容 |
| --- | --- |
| `settings.json` | 設定。**雲端 AI 的 API Key 以明文儲存**，請勿分享此檔案 |
| `venv\` | Python 執行環境 |
| `models\`、`speech.cpp\`、`crispasr\`、`llama.cpp\`、`tools\` | 模型與外部執行檔 |
| `dicts\` | 修正字典、翻譯術語表（`.terms`）、遊戲名詞（`.games`） |
| `members.json`、`voices.json` | 成員表與聲音樣本。**聲音樣本是由聲音算出的聲紋向量（不是錄音），可用來辨認說話者，只存在你的電腦，請勿分享** |
| `spkcache\` | 聲紋計算的暫存，可以刪除 |
| `lyrics\` | 歌詞資料夾（預設位置，可在 AI 設定修改） |

- 轉錄、校對、本機 AI 都在你的電腦上處理，不會上傳。
- **使用雲端 AI（OpenAI 相容 API、Claude、Gemini）、Google 翻譯、DeepL 時，字幕文字會傳送到該服務**，並依該服務的條款與計費處理。
- 使用 cookies（會員影片）時，cookies 檔案含有你的帳號登入資訊，請勿分享。
- 本程式不蒐集任何使用資料。**啟動時會連線 GitHub 檢查新版本與辨識模型清單（各自每天最多一次，不傳送你的檔案或字幕）**；其他連線（Hugging Face、PyPI、YouTube 等）只在你使用相關功能時發生。

---

## 著作權與使用者責任

> 以下為一般性說明，不構成法律意見。各國法律不同，如有疑問請洽詢專業人士。

### 1. 本程式的授權

FWhisperGUI 的原始碼以 [MIT License](LICENSE) 授權，Copyright (c) 2026 kaminomono。你可以自由使用、修改、散布，但需保留著作權與授權聲明。本程式依「現狀」提供，不負任何擔保責任。

### 2. 本程式不包含、也不散布的東西

本 repo 與 Releases **不包含**：

- 任何影片、音訊、直播存檔
- 任何字幕、轉錄結果、整理結果
- 任何**歌詞**
- 任何模型權重（Whisper、Haas-JA、Cohere、人聲分離、LLM 等）
- yt-dlp、deno、llama.cpp、speech.cpp、CrispASR 等外部執行檔

這些都是使用者按下對應按鈕時，由程式從各自的官方來源下載到使用者自己的電腦。各元件的授權見 [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt)。

### 3. 你處理的內容，著作權屬於原權利人

- 你用本程式轉錄、翻譯、整理的影片與直播，著作權屬於原創作者（主播、所屬公司、平台上的權利人等）。
- 本程式產生的**字幕、翻譯、摘要都是根據原作品產生的內容**。你自己觀看、搜尋、學習等**個人、非營利的使用**，一般屬於著作權法允許的範圍（例如台灣著作權法第 51 條、第 65 條，日本著作權法第 30 條）。
- **公開散布**（上傳到 YouTube 或其他網站、做成剪輯、分享字幕檔、放到網路上等）通常需要取得權利人的授權，或確認符合該權利人公開的二次創作規範（許多 VTuber 事務所都有公布）。

### 4. 歌詞

- 歌詞受著作權保護。
- **本程式不會自動上網搜尋或下載歌詞**，也不提供繞過網站複製保護的功能。「補歌詞」只使用你自己準備、放在歌詞資料夾或貼上的歌詞；「搜尋歌詞」按鈕只是用瀏覽器打開一般的搜尋結果。
- 轉錄時，唱歌段落的字幕本身就含有（辨識出來的）歌詞。
- **含有歌詞的字幕、歌詞資料夾請只供個人使用，不要公開散布**。
- 曲名、歌手名本身不受著作權保護，歌單可以分享；整理（摘要）的唱歌段落只寫「演唱 ♪ 曲名」，不描述歌詞內容。

### 5. 下載影音（yt-dlp）

- 「加入網址」與「從留言 / 概要欄找歌單」透過 yt-dlp 存取影音平台。
- 請只下載你有權使用的內容，並遵守各平台的服務條款（例如 YouTube 的服務條款對下載有所限制）。
- 會員限定內容請勿以任何形式再散布。
- 本程式的作者不鼓勵、也不協助任何侵害著作權或違反平台規定的使用方式。

### 6. AI 產生的內容

- AI 校正、翻譯、整理的結果可能有錯（聽錯的名稱、錯誤的曲名、不正確的摘要）。公開使用前請自行確認，並對公開的內容負責。
- 使用雲端 AI 時，依該服務的使用條款處理你的資料與產出。

### 7. 聲音樣本（聲紋）

聲紋可以用來辨認特定的人，在某些國家屬於受保護的個人資料。請只用於整理自己有權處理的內容，不要用來辨認私人身分，也不要公開或轉交他人的聲音樣本。

### 8. 模型的授權

各模型由其作者以各自的授權發布，有些限制商業用途。本程式只是依你的操作下載並執行模型，**使用前請確認該模型的授權是否符合你的用途**（主要模型的授權整理在 [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt)）。自訂模型與本機 AI 的 `.gguf` 由你自行選用，請自行確認授權。

### 9. 商標

YouTube、Twitch、TwitCasting、Whisper、Gemini、Claude、ChatGPT 等名稱是各自權利人的商標。本程式與這些公司或服務沒有任何隸屬、合作或背書關係，提及名稱只是為了說明相容性。

### 10. 權利人聯絡

如果你是權利人，認為本 repo 的內容侵害了你的權利，請在 [Issues](../../issues) 聯絡，我會盡快確認並處理。

---

## 與 live-caption 的關係

[live-caption](https://github.com/kaminomono/live-caption) 是同一作者的即時字幕瀏覽器擴充功能。兩者共用部分元件的安裝位置（人聲分離、Haas-JA、Cohere、llama.cpp）、修正字典與翻譯術語表（含頻道區段），以及辨識模型清單，任一邊安裝過就能直接使用。

## 參考來源與致謝

- [VocaLume](https://github.com/4yuying/VocaLume)（Clark，VocaLume Noncommercial License 1.0）：辨識幻覺過濾、誤聽詞建議等功能參考了它的設計構想。v20261222v7 起的程式碼與規則為本專案自行撰寫，不含 VocaLume 的原始碼。
- [Ultimate Vocal Remover](https://github.com/Anjok07/ultimatevocalremovergui)：人聲分離模型 Kim_Vocal_2 的來源社群，分離參數依其公開的模型資料設定。

本專案與上述專案均無隸屬關係。

## 授權

- 本程式：[MIT License](LICENSE)
- 第三方元件與模型：[THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt)，授權原文在 [licenses/](licenses)
