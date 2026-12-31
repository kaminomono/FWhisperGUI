# -*- coding: utf-8 -*-
# faster-whisper 通用圖形化介面 v3 (Windows)
import os, sys, json, subprocess, threading, queue, ctypes, shutil, glob, webbrowser, re, difflib, time, html, pathlib
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk, filedialog, messagebox, simpledialog
try:
    # 拖曳檔案支援(選用);未安裝時程式照常執行,只是無法拖曳
    from tkinterdnd2 import TkinterDnD, DND_FILES
except Exception:
    TkinterDnD = DND_FILES = None
DND_OK = False  # App 啟動時載入 tkdnd 成功才會設為 True

APP_NAME = "FWhisperGUI"
APP_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), APP_NAME)
VENV_DIR = os.path.join(APP_DIR, "venv")
VENV_PY = os.path.join(VENV_DIR, "Scripts", "python.exe")
MODEL_DIR = os.path.join(APP_DIR, "models")
WORKER_PATH = os.path.join(APP_DIR, "worker.py")
CFG_PATH = os.path.join(APP_DIR, "job.json")
WORKER_PAUSE_FLAG = os.path.join(APP_DIR, "pause.flag")  # 有這個檔時轉錄程序暫停
SETTINGS_PATH = os.path.join(APP_DIR, "settings.json")
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
MEDIA_EXT = (".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".wma",
             ".mp4", ".mkv", ".ts", ".flv", ".mov", ".webm", ".avi", ".m4s")
TEMPS = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]

MODELS = [
    ("tiny", 1, "最快、準確度最低"),
    ("base", 1, "很快、準確度低"),
    ("small", 2, "快、準確度中等(CPU 建議上限)"),
    ("medium", 3, "較準、較慢"),
    ("large-v2", 5, "large-v3 幻覺較多時的替代選擇"),
    ("large-v3-turbo", 3, "接近 large-v3、速度快(不支援翻譯)"),
    ("large-v3", 5, "準確度最高、最吃資源"),
    ("kotoba-whisper-v2.0", 3, "日文專用(只能辨識日文,日文錯字比 large-v3 少、速度接近 turbo)"),
    # 擴充引擎(需先在「擴充元件」安裝;沒有逐字時間)
    ("cohere2-nano-gguf", 1, "擴充引擎 Cohere Transcribe 2 Nano:多語、輕快"),
    ("cohere2-gguf", 3, "擴充引擎 Cohere Transcribe 2(2B):多語、較準"),
    ("haas-ja", 1, "擴充引擎 Haas-JA v1.5:日文專用、最快最準(可去除贅詞),用 Vulkan 顯示卡"),
    ("haas-ja-v1.0", 1, "擴充引擎 Haas-JA 舊版 v1.0:日文專用"),
]
JA_ONLY = {"kotoba-whisper-v2.0", "haas-ja", "haas-ja-v1.0"}  # 只能辨識日文的模型(線上清單 / 自訂模型的 ja 也會加進來)
LANGS = [("自動偵測", None), ("中文 zh", "zh"), ("日文 ja", "ja"), ("英文 en", "en"),
         ("韓文 ko", "ko"), ("粵語 yue", "yue"), ("西班牙文 es", "es"), ("法文 fr", "fr"),
         ("德文 de", "de"), ("俄文 ru", "ru"), ("泰文 th", "th"), ("越南文 vi", "vi"),
         ("印尼文 id", "id")]
PRESETS = {
    "通用(直播/長錄檔)": dict(beam=5, vad=True, cond=False, tfall=True, word=False),
    "會議/對話": dict(beam=5, vad=True, cond=True, tfall=True, word=False),
    "歌回/背景音樂": dict(beam=5, vad=False, cond=False, tfall=True, word=False),
    "最穩定(temperature=0)": dict(beam=5, vad=True, cond=False, tfall=False, word=False),
    "快速預覽": dict(beam=1, vad=True, cond=False, tfall=False, word=False),
}
DEFAULT_PRESET = "通用(直播/長錄檔)"
FORMATS = [("srt", "SRT"), ("txt", "TXT"), ("txt_ts", "TXT+時間戳(適合貼給AI)"),
           ("vtt", "VTT"), ("json", "JSON")]

TIP_PRESET = ("一鍵套用適合該用途的參數組合(僅「手動」模式可選,自動模式固定使用「通用」):\n"
              "• 通用:預設值,不參考前文以避免重複幻覺\n"
              "• 會議/對話:參考前文,句子較連貫\n"
              "• 歌回/背景音樂:關閉 VAD,避免歌聲被當成非語音而切掉\n"
              "• 最穩定:溫度固定為 0,結果較可重現,但困難片段不會自動重試\n"
              "• 快速預覽:Beam=1,速度最快、準確度較低")
TIP_CT = ("模型運算的數值精度:\n"
          "• float16:GPU 標準選擇,準確度最好\n"
          "• int8_float16:GPU 上更省 VRAM,準確度略降\n"
          "• int8:CPU 常用,最省記憶體\n"
          "• float32:最吃資源,一般不需要\n"
          "不確定就使用「自動」模式。")
TIP_BEAM = ("解碼時同時保留的候選路徑數量。\n"
            "數值越大通常越準確但越慢;1 = 最快(貪婪搜尋)。\n"
            "預設 5,多數情況不需要調整。")
TIP_BATCH = ("GPU 一次同時處理的音訊片段數。\n"
             "越大越快,但越吃 VRAM;出現記憶體不足(out of memory)時請調小。\n"
             "1 = 不使用批次;CPU 模式固定為 1。")
TIP_VAD = "用語音偵測跳過靜音與雜音,可減少幻覺並加速;但演唱或音樂較多的內容可能被誤切。"
TIP_COND = "讓模型參考前一段文字,句子較連貫;但長音檔遇到靜音或噪音時較容易陷入重複循環。"
TIP_TFALL = "某段解碼品質不佳時,自動用較高溫度重試;關閉則固定溫度 0。"
TIP_WORD = "輸出逐字時間戳,速度較慢,一般字幕用不到。"
TIP_RESEG = ("把過長的字幕切短、過短的合併成適合閱讀的長度:\n"
             "• 優先在標點、說話停頓、詞與詞之間切開,不會切斷英文單字\n"
             "• 字數以中日文全形字為 1、英文半形字為 0.5 計算\n"
             "• 開啟後轉錄會自動使用逐字時間戳(稍慢),時間點較準確,\n"
             "  逐字時間存在同名 .json(開啟斷句時不論是否勾選 JSON 都會輸出),\n"
             "  之後用「重新斷句既有字幕」換設定重切、或在校對時分割都會用到\n"
             "• 允許兩行:每段最多兩行,每行不超過設定字數\n"
             "• 被停頓切開、還沒講完的句子會接回來(結尾是日文助詞、て形、連接詞、逗號,\n"
             "  或中文的「的、因為、然後」等),合併後仍不超過字數與秒數上限")
TIP_GARBAGE = ("丟掉 Whisper 常見的辨識幻覺:\n"
               "• 只有標點、只有一個助詞(が、の、は…)\n"
               "• 字數遠超過那段時間說得出的量、同一片段一直重複(解碼迴圈)\n"
               "• 字幕組浮水印(「字幕由…」「請不吝點贊訂閱」等)\n"
               "• 片尾幻覺「ご視聴ありがとうございました」等:有逐字時間且說話時間短到說不完這句才丟,\n"
               "  真的在結尾說謝謝收看不會被誤刪\n"
               "每個檔案丟掉了哪些會寫在日誌")
SEP_MODES = [("關閉", "off"), ("自動(偵測到背景音樂才分離)", "auto"), ("全部分離", "on")]
TIP_SEP = ("人聲分離:辨識前把背景音樂、伴奏去掉,只留人聲(移植自 live-caption,模型 Kim_Vocal_2):\n"
           "• 自動:每 30 秒試分離一小段,伴奏能量佔 35% 以上才整段分離,適合偶爾有 BGM、唱歌的直播\n"
           "• 全部分離:整個檔案都分離,適合歌回、整場都有背景音樂\n"
           "只影響辨識,不改原檔;有 NVIDIA 顯示卡時很快,只用 CPU 時長檔案會花較多時間\n"
           "需要先在「擴充元件...」安裝")
TIP_LEVEL = ("辨識用自動增益:依前後 20 秒的說話音量,把偏小的聲音放大(最多 16 倍),\n"
             "主播講話忽大忽小、ASMR 氣音、悄悄話時比較不會漏字。\n"
             "只影響辨識,不改原檔;音量正常的檔案不會有任何改變")
TIP_DICT = ("修正字典:轉錄後自動把常錯的詞換成正確寫法。\n"
            "按「編輯」用表格新增/修改規則,輸入時會即時檢查格式,並可輸入句子測試效果。\n"
            "• 替換:錯字 → 正確,多種錯法用 | 分隔\n"
            "• 正規式:進階用法,可用 \\1 引用括號內容\n"
            "• 熱詞:轉錄時提示模型優先使用的人名、專有名詞\n"
            "規則在 OpenCC 繁體轉換之後依表格順序套用。")

DICT_DIR = os.path.join(APP_DIR, "dicts")
CLIP_PATH = os.path.join(APP_DIR, "clip.py")
DICT_TEMPLATE = ("# FWhisperGUI 修正字典(建議用程式內的字典編輯器修改)\n"
                 "# 錯字 => 正確\n"
                 "# 錯1|錯2 => 正確\n"
                 "# re:正規式 => 取代\n"
                 "# +熱詞(轉錄時提示模型)\n"
                 "# 緊接在規則上一行的 # 註解會當成該規則的備註\n\n")

# 字典解析與套用:GUI 用 exec 載入,worker 直接併入程式碼,兩邊共用同一份
DICT_CODE = r'''
import os, re

GROUP_REF = re.compile(r"\\(\d+)|\\g<([^>]*)>")

def bad_group_ref(p, repl):
    # 檢查取代字串引用的群組是否存在,避免套用時才出錯
    for m in GROUP_REF.finditer(repl):
        g = m.group(1) or m.group(2)
        if g.isdigit():
            if int(g) > p.groups: return g
        elif g not in p.groupindex:
            return g
    return None

def parse_dict_text(text):
    rules, hot, errs = [], [], []
    for no, ln in enumerate(text.splitlines(), 1):
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        if ln.startswith("+"):
            if ln[1:].strip(): hot.append(ln[1:].strip())
            continue
        if "=>" not in ln:
            errs.append(f"第 {no} 行缺少 =>: {ln}")
            continue
        a, b = ln.split("=>", 1)
        a, b = a.strip(), b.strip()
        if a.startswith("re:"):
            try:
                p = re.compile(a[3:])
                g = bad_group_ref(p, b)
                if p.search("") is not None:  # 與 live-caption 相同:會匹配空字串的正規式會插入到每個字之間
                    errs.append(f"第 {no} 行正規式會匹配空字串: {ln}")
                elif g: errs.append(f"第 {no} 行引用了不存在的群組 {g}: {ln}")
                else: rules.append((p, b))
            except re.error as e:
                errs.append(f"第 {no} 行正規式錯誤({e}): {ln}")
        else:
            for w in a.split("|"):
                if w.strip(): rules.append((w.strip(), b))
    return rules, hot, errs

def load_dict(path):
    if not path or not os.path.exists(path):
        return [], [], []
    with open(path, encoding="utf-8-sig") as f:
        return parse_dict_text(f.read())

def terms_path(dict_path):
    # 翻譯術語表:與字典同名的 .terms(與 live-caption 共用)
    return os.path.splitext(dict_path)[0] + ".terms"

CH_HEAD = re.compile(r"^\[\s*(?:頻道|频道|channel)\s*[:：]?\s*(.*?)\s*\]$", re.I)
CH_SITE = {"youtube": "youtube", "twitch": "twitch", "twitcasting": "twitcasting", "其他": "other", "other": "other",
           "全部": "", "all": ""}
CH_SITE_NAME = {"": "全部", "youtube": "YouTube", "twitch": "Twitch", "twitcasting": "TwitCasting", "other": "其他"}


def parse_channel(head):
    """[頻道 平台|名稱|@handle 或 ID](live-caption v1.25.1)→ dict(site, name, id);也接受 v1.25.0 的 [頻道 名稱|@handle]"""
    parts = [x.strip() for x in re.split(r"[|｜]", head)]
    site = ""
    if parts and parts[0].lower() in CH_SITE:
        site = CH_SITE[parts.pop(0).lower()]
        name, cid = (parts + ["", ""])[:2]
    else:  # 舊格式:名稱與 @handle 混在一起
        name = next((x for x in parts if x and not x.startswith("@") and not re.fullmatch(r"UC[\w-]{20,}", x)), "")
        cid = next((x for x in parts if x.startswith("@") or re.fullmatch(r"UC[\w-]{20,}", x)), "")
    return dict(site=site, name=name, id=cid) if (site or name or cid) else None


def is_terms_head(ln):
    ln = ln.strip()
    return bool(CH_HEAD.match(ln)) or ln in ("[全部]", "[all]")


def parse_terms(text):
    """翻譯術語表:每行「原文 => 譯名 #備註」(也接受 原文->譯名);# 開頭為註解。與 live-caption 相同規則:
    [頻道 平台|名稱|@handle 或頻道 ID] 之後的術語只用在那個頻道(t["ch"]),[全部] 回到一般術語"""
    out, ch = [], None
    for ln in (text or "").splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"): continue
        m = CH_HEAD.match(ln)
        if m or ln in ("[全部]", "[all]"):
            ch = parse_channel(m.group(1)) if m else None
            continue
        note = ""
        if " #" in ln: ln, note = ln.split(" #", 1)
        sep = "=>" if "=>" in ln else ("->" if "->" in ln else None)
        if not sep: continue
        a, b = (x.strip() for x in ln.split(sep, 1))
        if a and b:
            t = dict(src=a, dst=b, note=note.strip())
            if ch: t["ch"] = dict(ch)
            out.append(t)
    return out


def term_channels(terms):
    """術語表裡有哪些頻道區段(依出現順序,不重複)"""
    out = []
    for t in terms:
        ch = t.get("ch")
        if ch and ch not in out: out.append(ch)
    return out


def chan_label(ch):
    site = CH_SITE_NAME.get(ch.get("site", ""), "") if ch.get("site") else ""
    return " / ".join(x for x in (site, ch.get("name", ""), ch.get("id", "")) if x)


def chan_key(ch):
    return "|".join((ch.get("site", ""), ch.get("name", ""), ch.get("id", "")))


def gnorm(s):
    # 術語比對:大小寫、全形 / 半形、半形片假名視為相同(與 live-caption v1.25.0 相同)
    import unicodedata
    return unicodedata.normalize("NFKC", str(s or "")).lower()


URL_RE = re.compile(r"https?://\S+|www\.\S+", re.I)


def path_chan(path):
    """本機檔案的頻道線索:路徑上的資料夾名稱、檔名;檔名有 YouTube 影片 ID 時平台視為 YouTube"""
    p = os.path.abspath(path or "")
    parts = [x for x in re.split(r"[\\/]+", p) if x]
    name = os.path.splitext(parts[-1])[0] if parts else ""
    site = "youtube" if re.search(r"(?:^|[-_ \[(])[\w-]{11}(?:[\])]|$)", name) and re.search(r"[A-Za-z]", name[-11:]) else ""
    return dict(site=site, text=gnorm(" ".join(parts)))


def chan_hit(ch, info):
    """術語的頻道條件是否符合這個檔案:有填 @handle / ID 或名稱時,出現在路徑或檔名(部分符合即可)就算;
    只填平台時,只在確定是那個平台時才用;平台確定而且不同就不用"""
    if not ch or not info: return False
    if info.get("key"): return info["key"] == chan_key(ch)  # 手動指定頻道
    site = info.get("site", "")
    if ch.get("site") and site and ch["site"] != site: return False
    cid, nm = gnorm(ch.get("id", "")).lstrip("@"), gnorm(ch.get("name", ""))
    txt = info.get("text", "")
    if not cid and not nm: return bool(ch.get("site")) and ch.get("site") == site
    return (len(cid) >= 3 and cid in txt) or (len(nm) >= 2 and nm in txt)


def active_terms(terms, info=None):
    """這個檔案要用的術語:符合的頻道專用術語在前(同原文時取代一般術語),其他頻道的不用"""
    mine, gen = [], []
    for t in terms:
        if not t.get("ch"): gen.append(t)
        elif chan_hit(t["ch"], info): mine.append(t)
    seen = {gnorm(t["src"]) for t in mine}
    return mine + [t for t in gen if gnorm(t["src"]) not in seen]


def hit_terms(text, terms):
    """這段文字裡出現的術語(忽略大小寫 / 全半形 / 半形片假名;網址裡的字不算);長的優先,短詞包含在已命中的長詞裡就略過"""
    nt = gnorm(URL_RE.sub(" ", text or ""))
    out = []
    for t in sorted(terms, key=lambda t: -len(t["src"])):
        s = gnorm(t["src"])
        if s and s in nt and not any(s in gnorm(o["src"]) for o in out): out.append(t)
    return out

def load_terms(dict_path):
    if not dict_path: return []
    try:
        with open(terms_path(dict_path), encoding="utf-8-sig") as f: return parse_terms(f.read())
    except OSError:
        return []

def apply_dict(text, rules):
    for a, b in rules:
        try:
            text = a.sub(b, text) if hasattr(a, "sub") else text.replace(a, b)
        except Exception:
            pass  # 單條規則出錯時略過,不影響整個檔案
    return text
'''
exec(DICT_CODE)

# 斷句:把過長的字幕切短、過短的合併;GUI 用 exec 載入,worker 直接併入,兩邊共用
# 一段 = dict(start, end, text, words=[[開始, 結束, 字詞], ...](選填,逐字時間戳))
# 字數以全形為 1、半形為 0.5 計算,中日文與英文可共用同一個上限
RESEG_CODE = r'''
import unicodedata, json, re

PUNCT_STRONG = set("。！？!?…⋯♪.")  # 含注音輸入法常用的 ⋯(U+22EF) 與半形 ...
PUNCT_WEAK = set("，、,;；:：")
WIDE_EXTRA = set("…⋯―—")  # Unicode 寬度不明確,但在中日文字型中佔全形

def is_wide(ch):
    return ch in WIDE_EXTRA or unicodedata.east_asian_width(ch) in "WF"

def width(s):
    return sum(1.0 if is_wide(c) else 0.5 for c in s if c != "\n")

def join_text(a, b):
    # 中日文直接相接,英文之間補空白
    a, b = a.rstrip(), b.lstrip()
    if not a or not b: return a + b
    return a + ("" if is_wide(a[-1]) or is_wide(b[0]) else " ") + b

def flat(text):
    parts = text.split("\n")
    out = parts[0]
    for p in parts[1:]: out = join_text(out, p)
    return out

def _raw(seg):
    # 逐字資料:每個字在原始文字中的起始位置(去掉開頭空白後)
    ws = seg.get("words") or []
    raw = "".join(w[2] for w in ws)
    lead = len(raw) - len(raw.lstrip())
    starts, pos = [], 0
    for w in ws:
        starts.append(pos - lead); pos += len(w[2])
    return ws, starts, len(raw.strip())

def split_time(seg, text, p):
    """在 text 第 p 個字前切開,回傳 (左段結束, 右段開始, 逐字切點索引或 None)"""
    ws, starts, rl = _raw(seg)
    if len(ws) >= 2 and rl and text:
        r = p * rl / len(text)  # 文字經過繁體轉換/字典後長度可能不同,用比例對應
        b = min(range(1, len(ws)), key=lambda k: abs(starts[k] - r))
        return ws[b - 1][1], ws[b][0], b
    tw = width(text) or 1
    t = seg["start"] + (seg["end"] - seg["start"]) * width(text[:p]) / tw
    return t, t, None

def _cands(seg, text, pause):
    n, c = len(text), {}
    for p in range(1, n):
        a, b = text[p - 1], text[p]
        if a.isascii() and a.isalnum() and b.isascii() and b.isalnum(): continue  # 不切開英文單字
        if b in PUNCT_STRONG or b in PUNCT_WEAK: continue  # 標點不放到下一段開頭
        if a in ".," and p >= 2 and text[p - 2].isdigit() and b.isdigit(): continue  # 不切開 3.5、1,000
        if a in PUNCT_STRONG: s = 10
        elif a in PUNCT_WEAK: s = 6
        elif a == " " or b == " ": s = 3
        else: s = 1
        c[p] = s
    ws, starts, rl = _raw(seg)
    if rl and n:
        for k in range(1, len(ws)):
            p = round(starts[k] * n / rl)
            if p not in c: continue
            c[p] += 2  # 模型的詞邊界,避免把一個詞切成兩半
            if ws[k][0] - ws[k - 1][1] >= pause:
                c[p] += 8  # 說話停頓處優先切開
    return c

def _best(text, c):
    tw = width(text) or 1
    best, bs = None, None
    for p, s in c.items():
        if not text[:p].strip() or not text[p:].strip(): continue
        sc = s - 16 * abs(width(text[:p]) / tw - 0.5)  # 標點/停頓優先,同時盡量平均
        if bs is None or sc > bs: best, bs = p, sc
    return best

def _split(seg, maxu, maxdur, pause, depth=0):
    text = seg["text"]
    if (width(text) <= maxu and seg["end"] - seg["start"] <= maxdur) or len(text) < 2 or depth > 30:
        return [seg]
    p = _best(text, _cands(seg, text, pause))
    if p is None: return [seg]
    le, rs, b = split_time(seg, text, p)
    le = min(max(le, seg["start"]), seg["end"]); rs = min(max(rs, le), seg["end"])
    L = dict(start=seg["start"], end=le, text=text[:p].strip())
    R = dict(start=rs, end=seg["end"], text=text[p:].strip())
    ws = seg.get("words")
    if ws:
        if b is None: b = sum(1 for w in ws if (w[0] + w[1]) / 2 < le)
        L["words"], R["words"] = ws[:b], ws[b:]
    return _split(L, maxu, maxdur, pause, depth + 1) + _split(R, maxu, maxdur, pause, depth + 1)

def _merge(segs, maxu, maxdur, min_dur=1.0, min_w=2):
    out = []
    for s in segs:
        if out:
            pv = out[-1]
            short = min(s["end"] - s["start"], pv["end"] - pv["start"]) < min_dur or \
                min(width(s["text"]), width(pv["text"])) < min_w
            # 上一段已經是完整句子(句號、問號等結尾):除非有一段只有一兩個字,否則不跨句合併
            if pv["text"].rstrip()[-1:] in PUNCT_STRONG and min(width(s["text"]), width(pv["text"])) >= 3:
                short = False
            jt = join_text(pv["text"], s["text"])
            if short and s["start"] - pv["end"] < 1.0 and width(jt) <= maxu and s["end"] - pv["start"] <= maxdur:
                m = dict(start=pv["start"], end=s["end"], text=jt)
                if pv.get("words") or s.get("words"): m["words"] = (pv.get("words") or []) + (s.get("words") or [])
                out[-1] = m
                continue
        out.append(s)
    return out

KANA = re.compile(r"[\u3040-\u30ff]")
HAN = re.compile(r"[\u3400-\u9fff]")

def sentence_done(text, lang=None):
    """這段看起來是否已經講完(參考 live-caption 的規則斷句):
    結尾是日文助詞、て形、連接詞、逗號,或中文的「的、因為、然後」等,視為還沒講完"""
    t = re.sub(r"[\s」』）)\"'”]+$", "", flat(text).strip())
    if not t: return True
    if re.search(r"[。．.！!？?…⋯♪～〜]$", t): return True
    if lang == "ja" or KANA.search(t):
        return not re.search(r"(は|が|を|に|で|と|も|へ|の|て|って|けど|けれど|から|ので|のに|し|たり|ながら|という|とか|みたいな|、|，|,)$", t)
    if lang in ("zh", "yue") or HAN.search(t[-1]):
        return not re.search(r"([，、,]|的|和|跟|但|但是|是|在|就|因為|所以|然後|如果)$", t)
    if lang == "ko": return not re.search(r"[,，]$|(고|서|는데|지만|면)$", t)
    return not re.search(r"([,，;:]|\b(and|but|or|so|because|the|a|an|to|of|in|on|with|that|if|when|for))$", t, re.I)

def join_unfinished(segs, maxu, maxdur, lang=None, gap=0.8):
    # 上一段還沒講完、間隔很短,且合併後不超過字數 / 秒數上限 → 接成一段(時間取兩段的頭尾,不重新估算)
    out = []
    for s in segs:
        if out:
            pv = out[-1]
            jt = join_text(pv["text"], s["text"])
            if not sentence_done(pv["text"], lang) and s["start"] - pv["end"] < gap \
                    and width(jt) <= maxu and s["end"] - pv["start"] <= maxdur:
                m = dict(start=pv["start"], end=s["end"], text=jt)
                if pv.get("words") or s.get("words"): m["words"] = (pv.get("words") or []) + (s.get("words") or [])
                out[-1] = m
                continue
        out.append(s)
    return out

def wrap2(text, linew, seg=None):
    # 超過一行的寬度時,在最適合的位置斷成兩行(有逐字資料時避開詞的中間)
    if width(text) <= linew: return text
    c = _cands(dict(seg or {}, text=text), text, 9e9)
    fit = {p: s for p, s in c.items() if width(text[:p]) <= linew and width(text[p:]) <= linew}
    p = _best(text, fit or c)  # 優先選兩行都不超過字數的位置
    return text if p is None else text[:p].rstrip() + "\n" + text[p:].lstrip()

def json_text(meta, segs):
    # 一段一行,含逐字時間時檔案仍精簡、可閱讀
    head = json.dumps(meta, ensure_ascii=False)[:-1]
    body = ",\n".join(" " + json.dumps(s, ensure_ascii=False) for s in segs)
    return head + (", " if meta else "") + '"segments": [\n' + body + "\n]}\n"

def resegment(segs, maxw=20, maxdur=7.0, two_lines=False, pause=0.5, lang=None):
    maxu = maxw * 2 - 2 if two_lines else maxw  # 兩行時預留一點空間,換行才有餘地避開詞的中間
    # 先把有逐字時間、間隔很短、且上一段不是句尾的段落接回整句,換設定重切時結果才一致
    flowed = []
    for s in segs:
        s = dict(s); s["text"] = flat(s["text"])
        if not s["text"]: continue
        if flowed:
            pv = flowed[-1]
            if pv.get("words") and s.get("words") and s["start"] - pv["end"] < pause \
                    and pv["text"][-1] not in PUNCT_STRONG and s["end"] - pv["start"] <= 30:
                flowed[-1] = dict(start=pv["start"], end=s["end"], text=join_text(pv["text"], s["text"]),
                                  words=pv["words"] + s["words"])
                continue
        flowed.append(s)
    out = []
    for s in flowed:
        out += _split(s, maxu, maxdur, pause)
    out = _merge(out, maxu, maxdur)
    out = join_unfinished(out, maxu, maxdur, lang)  # 被停頓切開、還沒講完的句子接回來
    for s in out:
        s["text"] = wrap2(s["text"], maxw, s) if two_lines else s["text"]
    return out
'''
exec(RESEG_CODE)

# 誤聽建議(移植自 live-caption):字幕裡出現跟字典「正確寫法 / 熱詞」很像、但不完全相同的寫法時記錄下來,
# 讓使用者一鍵加成替換規則。平假名與片假名視為相同,用編輯距離判斷「差一點點」
SUGGEST_CODE = r'''
import os, re, json, time, unicodedata

SKIP_CH = re.compile(r"[\s\W_]", re.UNICODE)

def to_kata(s):
    s = unicodedata.normalize("NFKC", s)
    return "".join(chr(ord(c) + 0x60) if "ぁ" <= c <= "ゖ" else c for c in s)

def lev(a, b):
    if a == b: return 0
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]

class SuggestStore:
    """suggest.json:{字典名稱: {"items": {聽錯的寫法: {right, n, ex, t, src}}, "ignore": [...]}}"""
    def __init__(self, path):
        self.path = path
        try:
            with open(path, encoding="utf-8") as f: self.data = json.load(f)
        except Exception:
            self.data = {}

    def save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f: json.dump(self.data, f, ensure_ascii=False)
        os.replace(tmp, self.path)

    @staticmethod
    def targets(rules, hot):
        return set(hot) | {b for a, b in rules if not hasattr(a, "sub")}

    def scan(self, dname, text, rules, hot, src=""):
        """掃描一句,回傳這句找到的 {聽錯的寫法: 正確寫法}"""
        if not dname or not text: return {}
        targets = self.targets(rules, hot)
        known = {a for a, b in rules if not hasattr(a, "sub")}
        d = self.data.setdefault(dname, {"items": {}, "ignore": []})
        ign = set(d["ignore"])
        ktext, found = to_kata(text), {}
        chars = set(ktext)
        for t in targets:
            n = len(t)
            if n < 3 or n > 12 or t.isascii(): continue
            kt = to_kata(t)
            if sum(c in chars for c in set(kt)) < len(set(kt)) * 0.5: continue  # 快速排除:一半以上的字沒出現
            mask = set()
            for m in re.finditer(re.escape(t), text): mask.update(range(m.start(), m.end()))
            lim = 1 if n <= 5 else 2
            cand = []
            for L in (n - 1, n, n + 1):
                for i in range(0, len(text) - L + 1):
                    w = text[i:i + L]
                    if w == t or any(k in mask for k in range(i, i + L)) or SKIP_CH.search(w): continue
                    kw = ktext[i:i + L]
                    if kw[0] != kt[0] and kw[-1] != kt[-1]: continue  # 頭或尾的字相同才可能是同一個詞
                    dist = lev(kw, kt)
                    if dist > lim: continue
                    cand.append((dist, abs(L - n), -L, i, L, w))
            used = set()
            for dist, _, _, i, L, w in sorted(cand):  # 同一個位置只留最像的一個
                span = set(range(i, i + L))
                if span & used: continue
                used |= span
                if w in known or w in ign or w in targets: continue
                if w not in found or dist < found[w][1]: found[w] = (t, dist)
        items = d["items"]
        for w, (t, dist) in found.items():
            it = items.setdefault(w, {"right": t, "n": 0, "ex": ""})
            it.update(right=t, ex=text[:80], t=time.time(), src=src); it["n"] += 1
        if len(items) > 200:  # 只留最近的 200 筆
            for k in sorted(items, key=lambda k: items[k].get("t", 0))[:len(items) - 200]: items.pop(k, None)
        return {w: v[0] for w, v in found.items()}

    def items(self, dname, rules):
        known = {a for a, b in rules if not hasattr(a, "sub")}
        d = self.data.get(dname) or {"items": {}}
        out = [dict(wrong=w, **v) for w, v in d["items"].items() if w not in known]
        return sorted(out, key=lambda x: (-x["n"], -x.get("t", 0)))

    def drop(self, dname, wrong, ignore=False):
        d = self.data.setdefault(dname, {"items": {}, "ignore": []})
        d["items"].pop(wrong, None)
        if ignore and wrong not in d["ignore"]: d["ignore"] = (d["ignore"] + [wrong])[-500:]
'''
exec(SUGGEST_CODE)
SUGGEST_PATH = os.path.join(APP_DIR, "suggest.json")

# 已有字幕直接使用:找影片旁邊的字幕檔(yt-dlp 下載的 標題.ja.vtt 等)或影片內嵌的文字字幕
# YouTube 自動產生的字幕每一句會重複出現(滾動顯示),讀取時自動整理成不重複的句子
SUBS_CODE = r'''
import os, re, glob

SUB_TS = re.compile(r"(\d+):(\d\d):(\d\d)[,.](\d{1,3})|(\d+):(\d\d)[,.](\d{1,3})")
SUB_TAG = re.compile(r"<[^>]*>")

def _sec(s):
    m = SUB_TS.search(s)
    if not m: raise ValueError(s)
    if m.group(1) is not None:
        h, mi, se, ms = m.group(1), m.group(2), m.group(3), m.group(4)
    else:
        h, mi, se, ms = 0, m.group(5), m.group(6), m.group(7)
    return int(h) * 3600 + int(mi) * 60 + int(se) + int(ms.ljust(3, "0")) / 1000

def parse_cues(text):
    """SRT / VTT 文字 → [(開始, 結束, [各行原文])]
    逐行讀取:時間行開始一個 cue,直到真正的空行為止(YouTube 自動字幕會用「只有空白」的行當佔位,不能當成分隔)"""
    out, cur = [], None
    for ln in text.replace("\r\n", "\n").replace("\ufeff", "").split("\n"):
        if "-->" in ln:
            if cur and cur[2] and cur[2][-1].strip().isdigit(): cur[2].pop()  # 少了空行時,SRT 的編號會黏在上一句
            a, z = ln.split("-->", 1)
            try: cur = (_sec(a), _sec(z.strip().split()[0]), [])
            except (ValueError, IndexError): cur = None; continue
            out.append(cur)
        elif ln == "":
            cur = None
        elif cur is not None:
            cur[2].append(ln)
    return out

def is_auto_vtt(text):
    # YouTube 自動字幕的特徵:行內有逐字時間標籤 <00:00:01.234><c>
    return bool(re.search(r"<\d\d:\d\d:\d\d\.\d{3}><c>", text))

def cues_to_segs(text):
    """回傳 (段落清單, 是否為自動字幕)"""
    auto = is_auto_vtt(text)
    segs = []
    for a, b, lines in parse_cues(text):
        lines = [SUB_TAG.sub("", x).replace("&nbsp;", " ").replace("&amp;", "&").strip() for x in lines]
        lines = [x for x in lines if x]
        if not lines: continue
        if auto:
            if b - a < 0.05: continue          # 只停留 10 毫秒的過場 cue
            t = lines[-1]                       # 每個 cue 的最後一行才是新說的話
            if segs and t == segs[-1]["text"]:  # 滾動造成的重複
                segs[-1]["end"] = b; continue
        else:
            t = "\n".join(lines)
        segs.append({"start": a, "end": b, "text": t})
    return segs, auto

ISO3 = {"jpn": "ja", "zho": "zh", "chi": "zh", "cmn": "zh", "eng": "en", "kor": "ko", "spa": "es", "fra": "fr",
        "fre": "fr", "deu": "de", "ger": "de", "rus": "ru", "tha": "th", "vie": "vi", "ind": "id", "yue": "yue"}

def lang_match(tag, lang):
    tag = tag.lower()
    tag = ISO3.get(tag, tag)  # MKV 內嵌字幕用三個字母的語言代碼(jpn、chi…)
    if not lang: return True
    if lang == "zh": return tag.startswith(("zh", "cmn"))
    return tag == lang or tag.startswith(lang + "-") or tag.startswith(lang + "_")

def find_sidecar_subs(media, lang):
    """影片旁邊的字幕檔:標題.srt、標題.ja.vtt、標題.zh-TW.srt…;回傳符合語言的路徑清單(人工字幕優先)"""
    stem = os.path.splitext(media)[0]
    found = []
    for p in glob.glob(glob.escape(stem) + ".*"):
        low = p.lower()
        if not low.endswith((".srt", ".vtt")) or low.endswith(".partial.srt"): continue
        mid = p[len(stem):-4].strip(".")          # 例:"ja"、"zh-TW"
        # 只用有語言標記的字幕(yt-dlp 的命名方式);沒標記的「標題.srt」多半是本程式自己的輸出
        if not mid or not re.fullmatch(r"[A-Za-z]{2,3}([-_][A-Za-z0-9]+)*", mid): continue
        if mid.lower() in ("mp4", "mkv", "m4a", "mp3", "wav", "ts", "flv", "mov", "avi", "ogg", "aac", "wma"): continue
        if mid.lower() in ("bi", "orig"): continue  # 本程式產生的雙語字幕 / AI 校正前的原始字幕
        if not lang_match(mid, lang): continue
        found.append(p)
    return found

def embedded_subs(media, lang):
    """影片內嵌的文字字幕(MKV / MP4 的 SRT、ASS、mov_text);圖片字幕無法使用"""
    import av
    segs = []
    with av.open(media) as c:
        streams = [s for s in c.streams.subtitles
                   if lang_match((s.metadata or {}).get("language", "") or "", lang) or not lang]
        if not streams: return None
        st = streams[0]
        for pkt in c.demux(st):
            if pkt.pts is None: continue
            try: subs = pkt.decode()
            except Exception: continue
            for sub in subs:
                start = float(pkt.pts * st.time_base)
                dur = float(pkt.duration * st.time_base) if pkt.duration else 3.0
                for r in getattr(sub, "rects", None) or [sub]:
                    t = getattr(r, "text", None) or ""
                    ass = getattr(r, "ass", None) or ""
                    if isinstance(t, bytes): t = t.decode("utf-8", "replace")
                    if isinstance(ass, bytes): ass = ass.decode("utf-8", "replace")
                    if not t and ass:
                        t = ass.split(",", 8)[-1] if ass.count(",") >= 8 else ass
                        t = re.sub(r"\{[^}]*\}", "", t).replace("\\N", "\n").replace("\\n", "\n")
                    t = SUB_TAG.sub("", t).strip()
                    if t: segs.append({"start": start, "end": start + dur, "text": t})
    return segs or None
'''
exec(SUBS_CODE)

# 擴充元件的安裝位置(與 live-caption 共用,任一邊安裝過就能直接使用);GUI 與 venv 共用,不需要 numpy
EXT_PATHS_CODE = r'''
import os, re, json, shutil, subprocess
FW_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "FWhisperGUI")
CRISP_DIR = os.path.join(FW_DIR, "crispasr")              # Cohere Transcribe 2 的執行程式 CrispASR
GGUF_DIR = os.path.join(FW_DIR, "models", "cohere-gguf")  # Cohere 的 GGUF 模型(第一次使用時下載)
SPEECH_DIR = os.path.join(FW_DIR, "speech.cpp")            # Haas-JA 的執行程式 speech.cpp
SEP_DIR = os.path.join(FW_DIR, "models", "vocal-sep")      # 人聲分離模型
SEP_MODEL = os.path.join(SEP_DIR, "Kim_Vocal_2.onnx")
SEP_URL = "https://github.com/TRvlvr/model_repo/releases/download/all_public_uvr_models/Kim_Vocal_2.onnx"
SEP_SIZE = 66759214
HAAS_MODEL = "haas-ja-v1.5"  # 「haas-ja」= v1.5(需要 speech.cpp 0.20.0 以上;太舊時暫用 v1.0 並提示更新)
PAUSE_FLAG = os.environ.get("FW_PAUSE_FLAG", "")  # GUI 按「暫停」時建立這個檔


def pause_point():
    # 在安全的位置(段落之間)檢查暫停;按「繼續」刪掉旗標檔後接著做
    if not PAUSE_FLAG: return
    import time
    while os.path.exists(PAUSE_FLAG): time.sleep(0.5)
# 名稱 → 設定;q8_0 與原始 BF16 幾乎相同,大小約一半
COHERE = {
    "cohere2-nano-gguf": dict(repo="cstr/cohere-transcribe-2.0-nano-GGUF",
                              file="cohere-transcribe-2-nano-q8_0.gguf", size="504MB"),
    "cohere2-gguf": dict(repo="cstr/cohere-transcribe-2.0-GGUF",
                         file="cohere-transcribe-2-q8_0.gguf", size="2.3GB"),
}
# speech.cpp 的模型(與 live-caption 的 models.json 相同):id = speech.cpp 模型名稱、min = 需要的 speech.cpp 版本、
# fallback = 版本太舊時暫用的模型、ja = 只限日文、modes = 有「去除贅詞」模式、keywords = 支援自訂詞彙
SPEECH = {
    "haas-ja": dict(id=HAAS_MODEL, min="0.20.0", fallback="haas-ja-v1.0", ja=True, modes=True, keywords=True),
    "haas-ja-v1.0": dict(id="haas-ja-v1.0", min="0.9.4", ja=True, keywords=True),
}
SPEECH_MIN = {"haas-ja-v1.0": "0.9.4"}
EXTRA_WHISPER = {}  # 線上清單 / 自訂模型加入的 Whisper 模型:名稱 → Hugging Face repo(CTranslate2 格式)
CATALOG_PATH = os.path.join(FW_DIR, "model_catalog.json")  # GUI 整理好的模型清單(線上清單 + 自訂模型)
EXT_MODELS = set(COHERE) | set(SPEECH)  # 不是 Whisper 的外部辨識引擎


def load_catalog():
    """讀 GUI 寫好的模型清單,加入新的 speech.cpp / Whisper 模型(清單有的就以清單為準)"""
    try:
        cat = json.load(open(CATALOG_PATH, encoding="utf-8"))
    except Exception:
        return
    for e in cat.get("asr") or []:
        n = e.get("name")
        if not n: continue
        if e.get("kind") == "speech" and e.get("id"):
            SPEECH[n] = {k: e[k] for k in ("id", "min", "fallback", "ja", "modes", "keywords") if e.get(k)}
        elif e.get("kind") == "whisper" and e.get("repo"):
            EXTRA_WHISPER[n] = e["repo"]
    EXT_MODELS.update(SPEECH)


load_catalog()

def crisp_exe():
    if not os.path.isdir(CRISP_DIR): return None
    for d, _, fs in os.walk(CRISP_DIR):
        if "crispasr.exe" in fs: return os.path.join(d, "crispasr.exe")
        if "crispasr" in fs and os.name != "nt": return os.path.join(d, "crispasr")
    return None

def haas_binary():
    la = os.environ.get("LOCALAPPDATA", "")
    for p in (os.path.join(SPEECH_DIR, "speech.exe"), os.path.join(la, "Programs", "speech.cpp", "current", "speech.exe"),
              shutil.which("speech")):
        if p and os.path.exists(p): return p
    return None

def ext_ready(name):
    return bool(haas_binary()) if name in SPEECH else bool(crisp_exe())


_SPEECH_VER = {}


def speech_version():
    """speech.cpp 的版本(例如 "0.20.0");沒有安裝回傳 None。依執行檔修改時間快取"""
    exe = haas_binary()
    if not exe: return None
    key = (exe, os.path.getmtime(exe))
    if key not in _SPEECH_VER:
        try:
            o = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=15,
                               creationflags=0x08000000 if os.name == "nt" else 0).stdout
            m = re.search(r"speech\.cpp\s+(\d+(?:\.\d+)*)", o or "")
            _SPEECH_VER[key] = m.group(1) if m else "0"
        except Exception:
            _SPEECH_VER[key] = "0"
    return _SPEECH_VER[key]


def ver_ge(a, b):
    x = [int(v) for v in re.findall(r"\d+", str(a or "0"))]
    y = [int(v) for v in re.findall(r"\d+", str(b or "0"))]
    n = max(len(x), len(y))
    return x + [0] * (n - len(x)) >= y + [0] * (n - len(y))


def speech_pick(name, notify=print):
    """要啟動的 speech.cpp 模型:版本不夠時改用 fallback(並提示更新);回傳 (模型 id, 有沒有去除贅詞模式)"""
    info = SPEECH.get(name) or dict(id=name)
    v, mid = speech_version(), info.get("id") or name
    need = info.get("min") or SPEECH_MIN.get(mid, "0")
    if ver_ge(v, need): return mid, bool(info.get("modes"))
    tip = f"speech.cpp {v} 太舊,{mid} 需要 {need} 以上:請到「擴充元件...」按 Haas-JA 的「安裝 / 更新」"
    fb = info.get("fallback")
    if fb and ver_ge(v, SPEECH_MIN.get(fb, "0")):
        notify(tip + f";這次暫用 {fb}")
        return fb, False
    raise RuntimeError(tip)

def gguf_downloaded(name):
    return os.path.exists(os.path.join(GGUF_DIR, COHERE[name]["file"]))

def sep_model_ok():
    return os.path.isfile(SEP_MODEL) and os.path.getsize(SEP_MODEL) >= SEP_SIZE * 0.9
'''
exec(EXT_PATHS_CODE)


# 擴充辨識引擎與聲音前處理(移植自 live-caption 的 asr_ext.py、vocal_sep.py、Leveler)
# 只在 venv 執行(需要 numpy、faster-whisper);轉錄、校對重新辨識、模型比較共用
EXT_CODE = r'''
import io, re, json, time, uuid, wave, socket, threading, subprocess, collections, urllib.request
import numpy as np
SR = 16000

def wav_bytes(audio):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())
    return b.getvalue()

def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close()
    return p

def guess_lang(text):
    # 沒指定語言時依文字判斷(繁體轉換用)
    if re.search(r"[\u3040-\u30ff]", text): return "ja"
    if re.search(r"[\uac00-\ud7af]", text): return "ko"
    if re.search(r"[\u4e00-\u9fff]", text): return "zh"
    return "en"

def _dirsize(p):
    t = 0
    for r, _, fs in os.walk(p):
        for f in fs:
            try: t += os.path.getsize(os.path.join(r, f))
            except OSError: pass
    return t

class ExtBackend:
    """Cohere Transcribe 2(CrispASR)/ Haas-JA(speech.cpp):在本機啟動 HTTP 辨識服務,
    以 /v1/audio/transcriptions 辨識一段聲音;失敗時自動重啟服務再試一次"""

    def __init__(self, name, dev="auto", threads=4, low=True, notify=print, timeout=120, mode=""):
        self.name, self.dev, self.threads, self.low, self.notify, self.timeout = name, dev, threads, low, notify, timeout
        self.haas = name in SPEECH  # speech.cpp 的模型(Haas-JA 等)
        self.mode, self.modes = mode, False  # mode = "intended":去除贅詞(Haas-JA v1.5)
        self.keywords = bool((SPEECH.get(name) or {}).get("keywords"))
        self.proc = self.url = None
        self.tail = collections.deque(maxlen=30)
        self.start()

    def gguf(self):
        c = COHERE[self.name]
        os.makedirs(GGUF_DIR, exist_ok=True)
        path = os.path.join(GGUF_DIR, c["file"])
        if not os.path.exists(path):
            self.notify(f"首次使用 {self.name},下載模型 {c['size']}(只需一次)...")
            os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
            stop = threading.Event()
            def watch():
                while not stop.wait(3):
                    self.notify(f"下載 {self.name} 模型中,已下載 {_dirsize(GGUF_DIR) / 1024**2:.0f} MB / {c['size']}")
            threading.Thread(target=watch, daemon=True).start()
            try:
                from huggingface_hub import hf_hub_download
                hf_hub_download(c["repo"], c["file"], local_dir=GGUF_DIR)
            finally:
                stop.set()
        return path

    def start(self, wait=900):
        exe = haas_binary() if self.haas else crisp_exe()
        if not exe:
            raise RuntimeError(f"找不到 {'speech.cpp' if self.haas else 'CrispASR'},請到主視窗「擴充元件...」安裝")
        if self.haas:
            # 首次會自動下載模型(約 680MB),所以等比較久
            mid, self.modes = speech_pick(self.name, self.notify)
            cmd = [exe, "serve", mid, "--host", "127.0.0.1", "--port", "0",
                   "--device", "cpu" if self.dev == "cpu" else "auto", "--threads", str(self.threads)]
            self.url = None
        else:
            port = free_port()
            cmd = [exe, "--server", "-m", self.gguf(), "--backend", "cohere_v2",
                   "--host", "127.0.0.1", "--port", str(port), "-t", str(self.threads)]
            if self.dev == "cpu": cmd.append("--no-gpu")
            self.url = f"http://127.0.0.1:{port}"
        flags = 0
        if os.name == "nt":
            flags = 0x08000000 | (0x00004000 if self.low else 0)  # 無視窗 + 低於正常優先序
        self.ready = threading.Event()
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                     creationflags=flags, text=True, encoding="utf-8", errors="replace")
        threading.Thread(target=self._drain, daemon=True).start()
        t0 = time.time()
        while time.time() - t0 < wait:
            if self.proc.poll() is not None:
                raise RuntimeError(f"{self.name} 啟動失敗(結束碼 {self.proc.returncode}):" + " / ".join(list(self.tail)[-3:]))
            if self.haas:
                if self.ready.wait(0.5): return
                continue
            try:
                with urllib.request.urlopen(self.url + "/health", timeout=2) as r:
                    if r.status == 200 and json.loads(r.read() or b"{}").get("status", "ok") == "ok":
                        return
            except Exception:
                pass
            time.sleep(0.5)
        self.close()
        raise RuntimeError(f"{self.name} 啟動逾時")

    def _drain(self):
        # 持續讀掉輸出(避免管線塞滿卡住),保留最後幾行做錯誤訊息;下載進度轉給介面顯示
        last = 0
        try:
            for line in self.proc.stdout:
                line = line.strip()
                if not line: continue
                self.tail.append(line[-200:])
                m = re.search(r"Ready at (http://127\.0\.0\.1:\d+)", line)
                if m and self.haas and not self.ready.is_set():
                    self.url = m.group(1); self.ready.set()
                elif re.search(r"%|fetch|download", line, re.I) and time.time() - last > 2:
                    last = time.time()
                    self.notify(f"{self.name}:" + line[-80:])
        except Exception:
            pass

    def _post(self, audio, lang, hot):
        bd = "----fw" + uuid.uuid4().hex
        parts = []
        def field(k, v):
            parts.append(f'--{bd}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
        if self.haas:
            if (SPEECH.get(self.name) or {}).get("ja"): field("language", "ja")
            elif lang: field("language", lang)
        elif lang:
            field("language", lang)
        field("response_format", "json")
        if self.haas and self.modes and self.mode == "intended":
            field("transcript_mode", "intended")  # Haas-JA v1.5:去除贅詞(えーと、あの)與講錯重說
        if hot and self.haas:
            if self.keywords:
                for w in hot[:50]: field("keywords[]", w.replace("\n", " "))
        elif hot:
            field("hotwords", ",".join(w.replace(",", " ").replace("\n", " ") for w in hot[:50]))
        parts.append(f'--{bd}\r\nContent-Disposition: form-data; name="file"; filename="a.wav"\r\n'
                     f'Content-Type: audio/wav\r\n\r\n'.encode() + wav_bytes(audio) + b"\r\n")
        parts.append(f"--{bd}--\r\n".encode())
        req = urllib.request.Request(self.url + "/v1/audio/transcriptions", data=b"".join(parts),
                                     headers={"Content-Type": "multipart/form-data; boundary=" + bd})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            return json.loads(r.read().decode("utf-8")).get("text", "").strip()

    def transcribe(self, audio, lang=None, hot=None):
        """回傳 (文字, 語言);lang=None 時由模型自動判斷"""
        try:
            text = self._post(audio, lang, hot)
        except Exception as e:
            self.notify(f"{self.name} 辨識失敗({e}),重新啟動服務後再試一次")
            self.close()
            self.start(wait=300)
            text = self._post(audio, lang, hot)
        return text, "ja" if self.haas and (SPEECH.get(self.name) or {}).get("ja") else (lang or guess_lang(text))

    def close(self):
        if self.proc and self.proc.poll() is None:
            self.proc.kill()
            try: self.proc.wait(5)
            except Exception: pass
        self.proc = None

# ---------- 人聲分離:UVR 的 MDX-Net「Kim_Vocal_2」(ONNX),參數依 UVR model_data ----------
N_FFT, HOP, DIM_F, DIM_T, COMPENSATE = 7680, 1024, 3072, 256, 1.009
SR_MODEL = 44100

def sep_available():
    """回傳 (可用, 原因)"""
    try:
        import onnxruntime  # noqa: F401
    except Exception:
        return False, "尚未安裝 onnxruntime(到主視窗「擴充元件...」安裝人聲分離)"
    if not sep_model_ok():
        return False, "尚未下載人聲分離模型(到主視窗「擴充元件...」安裝人聲分離)"
    return True, ""

def resample(x, sr_from, sr_to):
    # FFT 重新取樣(一次最多幾十秒,夠快;不需要額外套件)
    n = len(x)
    if n == 0 or sr_from == sr_to: return x.astype(np.float32)
    m = int(round(n * sr_to / sr_from))
    X = np.fft.rfft(x)
    k = m // 2 + 1
    Y = np.zeros(k, dtype=np.complex128)
    c = min(k, len(X)); Y[:c] = X[:c]
    return (np.fft.irfft(Y, m) * (m / n)).astype(np.float32)

def rms(x):
    return float(np.sqrt(np.mean(x * x))) if len(x) else 0.0

class Separator:
    def __init__(self, log=print):
        import onnxruntime as ort
        prov = ["CPUExecutionProvider"]
        if "CUDAExecutionProvider" in ort.get_available_providers():
            try:
                if hasattr(ort, "preload_dlls"): ort.preload_dlls()  # 載入 pip 安裝的 CUDA / cuDNN
            except Exception as e:
                log(f"人聲分離:載入 CUDA 函式庫失敗({e}),改用 CPU")
            prov = ["CUDAExecutionProvider", "CPUExecutionProvider"]
        so = ort.SessionOptions(); so.log_severity_level = 3
        self.sess = ort.InferenceSession(SEP_MODEL, sess_options=so, providers=prov)
        self.device = "GPU" if self.sess.get_providers()[0] == "CUDAExecutionProvider" else "CPU"
        self.inp = self.sess.get_inputs()[0].name
        self.window = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(N_FFT) / N_FFT)).astype(np.float32)  # periodic hann
        self.trim = N_FFT // 2
        self.chunk = HOP * (DIM_T - 1)
        self.gen = self.chunk - 2 * self.trim

    # 與 torch.stft / istft(center=True、reflect、hann)相同的計算
    def stft(self, x):
        p = N_FFT // 2
        xp = np.pad(x, ((0, 0), (p, p)), mode="reflect")
        frames = 1 + (xp.shape[1] - N_FFT) // HOP
        idx = np.arange(N_FFT)[None, :] + HOP * np.arange(frames)[:, None]
        return np.fft.rfft(xp[:, idx] * self.window, axis=-1).transpose(0, 2, 1)

    def istft(self, spec, length):
        fr = np.fft.irfft(spec.transpose(0, 2, 1), n=N_FFT, axis=-1) * self.window
        C, frames, _ = fr.shape
        total = N_FFT + HOP * (frames - 1)
        out = np.zeros((C, total), dtype=np.float32); wsum = np.zeros(total, dtype=np.float32)
        w2 = self.window ** 2
        for i in range(frames):
            out[:, i * HOP:i * HOP + N_FFT] += fr[:, i]
            wsum[i * HOP:i * HOP + N_FFT] += w2
        out /= np.maximum(wsum, 1e-8)
        p = N_FFT // 2
        return out[:, p:p + length]

    def run_chunk(self, mix):
        spec = self.stft(mix)[:, :DIM_F]
        x = np.stack([spec.real, spec.imag], axis=1).reshape(1, 4, DIM_F, -1).astype(np.float32)
        y = self.sess.run(None, {self.inp: x})[0].reshape(2, 2, DIM_F, -1)
        full = np.zeros((2, N_FFT // 2 + 1, y.shape[-1]), dtype=np.complex64)
        full[:, :DIM_F] = y[:, 0] + 1j * y[:, 1]
        return self.istft(full, mix.shape[1])

    def separate(self, audio16):
        """16kHz 單聲道 → 只留人聲的 16kHz 單聲道(升到 44.1kHz、複製成兩聲道 → 分離 → 平均降回)"""
        n16 = len(audio16)
        x = resample(audio16, SR, SR_MODEL)
        n = len(x)
        pad = self.gen - n % self.gen if n % self.gen else 0
        mix = np.concatenate([np.zeros(self.trim, np.float32), x, np.zeros(pad + self.trim, np.float32)])
        mix = np.stack([mix, mix])
        out = np.zeros((2, n + pad), dtype=np.float32)
        for i in range(0, n + pad, self.gen):
            res = self.run_chunk(mix[:, i:i + self.chunk])
            out[:, i:i + self.gen] = res[:, self.trim:self.trim + self.gen]
        y = resample(out[:, :n].mean(axis=0) * COMPENSATE, SR_MODEL, SR)[:n16]
        if len(y) < n16: y = np.pad(y, (0, n16 - len(y)))
        return y.astype(np.float32)

def acc_ratio(mix, voc):
    # 伴奏(背景音樂)佔的能量比例
    m = rms(mix)
    return 1 - (rms(voc) / m) ** 2 if m > 1e-6 else 0.0

def separate_audio(audio, mode, sep, progress=None, block=30.0, ctx=1.0):
    """長音檔人聲分離,每 30 秒一塊(前後多取 1 秒避免接縫);回傳 (聲音, 分離的塊數, 總塊數)
    on:全部分離;auto:先試分離這塊中間 6 秒,伴奏能量 ≥35% 才整塊分離,
    之後進入「音樂模式」每塊都分離,直到某塊伴奏 <15% 為止(沿用 live-caption 的判斷)"""
    n, B, C = len(audio), int(block * SR), int(ctx * SR)
    out = audio.copy()
    used, total, music = 0, (n + B - 1) // B, False
    for k, s in enumerate(range(0, n, B)):
        pause_point()
        e = min(s + B, n)
        if mode == "auto" and not music:
            m = (s + e) // 2
            probe = audio[max(s, m - 3 * SR):min(e, m + 3 * SR)]
            if rms(probe) < 1e-4 or acc_ratio(probe, sep.separate(probe)) < 0.35:
                if progress: progress((k + 1) / total)
                continue
            music = True
        a0, a1 = max(0, s - C), min(n, e + C)
        v = sep.separate(audio[a0:a1])[s - a0:s - a0 + (e - s)]
        if mode == "auto" and acc_ratio(audio[s:e], v) < 0.15:
            music = False  # 背景音樂已停止,這塊用原本的聲音
        else:
            out[s:e] = v; used += 1
        if progress: progress((k + 1) / total)
    return out, used, total

def level_audio(audio, frame=800, floor=0.0008, target=0.15, max_gain=16.0, win=20.0):
    """辨識用自動增益(只影響辨識,不改原檔):依前後 20 秒有聲音片段的音量(第 90 百分位)
    把偏小的聲音放大到約 -16 dBFS,最多 16 倍;回傳 (聲音, 有聲音部分的平均倍率)"""
    n = len(audio) // frame
    if n == 0: return audio, 1.0
    f = audio[:n * frame].reshape(n, frame)
    lv = np.sqrt((f * f).mean(axis=1))
    W, step = int(win * SR / frame), max(int(5 * SR / frame), 1)
    cs = np.arange(0, n, step)
    gs = []
    for c in cs:
        act = lv[max(0, c - W // 2):c + W // 2]
        act = act[act > floor]
        # 有聲音的時間不到 3 秒:不調整(避免連雜音一起放大)
        gs.append(1.0 if len(act) < 60 else min(max_gain, max(1.0, target / max(float(np.percentile(act, 90)), 1e-6))))
    gs = np.array(gs, dtype=np.float32)
    if gs.max() <= 1.01: return audio, 1.0
    out = np.empty_like(audio)
    pos = (cs * frame + frame // 2).astype(np.float64)
    step_s = 1 << 20  # 分段計算,長音檔也不會多吃記憶體
    for i in range(0, len(audio), step_s):
        idx = np.arange(i, min(i + step_s, len(audio)), dtype=np.float64)
        out[i:i + len(idx)] = np.clip(audio[i:i + len(idx)] * np.interp(idx, pos, gs).astype(np.float32), -1, 1)
    act = lv > floor
    avg = float(np.interp(np.flatnonzero(act) * frame, pos, gs).mean()) if act.any() else 1.0
    return out, avg

def speech_chunks(audio, max_s=12.0, gap=0.6, min_s=0.3):
    """語音偵測切段(擴充引擎沒有長音檔時間軸):靜音 0.6 秒以上分開,合併成最長 12 秒;
    連續說話超過 12 秒時,在 8~12 秒之間最小聲的地方切開"""
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    ts = get_speech_timestamps(audio, vad_options=VadOptions(min_silence_duration_ms=int(gap * 1000), speech_pad_ms=200))
    mx, out, cur = int(max_s * SR), [], None
    for t in ts:
        s, e = t["start"], t["end"]
        if cur and s - cur[1] < gap * SR and e - cur[0] <= mx:
            cur[1] = e
        else:
            if cur: out.append(cur)
            cur = [s, e]
    if cur: out.append(cur)
    res = []
    for s, e in out:
        while e - s > mx:
            lo, hi = s + int(mx * 2 / 3), s + mx
            fr = audio[lo:hi][:(hi - lo) // 800 * 800].reshape(-1, 800)
            cut = lo + int(np.argmin((fr * fr).mean(axis=1))) * 800 + 400 if len(fr) else hi
            res.append((s, cut)); s = cut
        if e - s >= min_s * SR: res.append((s, e))
    return res

def decode_range(path, start=0.0, end=None):
    # 只解碼需要的時段,轉成 16 kHz 單聲道;end=None 讀到結尾
    import av
    with av.open(path) as c:
        st = c.streams.audio[0]
        if start > 1: c.seek(int((start - 1) / st.time_base), stream=st)
        rs = av.AudioResampler(format="flt", layout="mono", rate=SR)
        parts, first = [], None
        for fr in c.decode(st):
            if fr.time is None: continue
            if fr.time + fr.samples / fr.sample_rate < start: continue
            if end is not None and fr.time > end: break
            if first is None: first = fr.time
            for o in rs.resample(fr): parts.append(o.to_ndarray().reshape(-1))
        for o in rs.resample(None): parts.append(o.to_ndarray().reshape(-1))
    x = np.concatenate(parts).astype(np.float32) if parts else np.zeros(0, np.float32)
    skip = int(max(start - (first or start), 0) * SR)
    return x[skip: skip + int((end - start) * SR)] if end is not None else x[skip:]

def add_nvidia_dll_path():
    # pip 安裝的 CUDA / cuDNN DLL 加入搜尋路徑
    import site
    for b in set(site.getsitepackages() + [site.getusersitepackages()]):
        nv = os.path.join(b, "nvidia")
        if os.path.isdir(nv):
            for d in os.listdir(nv):
                p = os.path.join(nv, d, "bin")
                if os.path.isdir(p):
                    os.environ["PATH"] = p + os.pathsep + os.environ.get("PATH", "")
                    try: os.add_dll_directory(p)
                    except Exception: pass
'''
EXT_CODE = EXT_PATHS_CODE + EXT_CODE


# ---------------- 辨識模型清單(與 live-caption 的 models.json 相同) ----------------
# 內建一份;每天檢查一次 GitHub 上 live-caption 的 models.json,比內建的新就改用線上的(模型出新版時不必更新程式)。
# 另外可以自訂模型:每行「whisper 名稱 HF-repo」或「speech 名稱 speech.cpp模型名稱 [ja] [keywords] [modes]」
MODELS_URL = "https://raw.githubusercontent.com/kaminomono/live-caption/main/models.json"
MODELS_REMOTE = os.path.join(APP_DIR, "models_remote.json")
MODEL_SCHEMA = 1
MODEL_KINDS = ("whisper", "speech", "cohere")
BUNDLED_MODELS = json.loads(r'''{
 "schema": 1,
 "updated": "2026-12-19",
 "about": "辨識模型清單(v1.22.0)。擴充功能會讀 GitHub main 分支的這個檔案,模型出新版時只要更新這裡,不必更新整個擴充功能。kind:whisper(faster-whisper,repo 空白 = 內建名稱)/ speech(speech.cpp 的模型名稱 id,min = 需要的 speech.cpp 版本,fallback = 版本太舊時暫用的模型)/ cohere(CrispASR GGUF)。ja = 只限日文;modes = 有「去除贅詞」模式;keywords = 支援自訂詞彙。",
 "asr": [
  {
   "name": "tiny",
   "kind": "whisper"
  },
  {
   "name": "base",
   "kind": "whisper"
  },
  {
   "name": "small",
   "kind": "whisper"
  },
  {
   "name": "medium",
   "kind": "whisper"
  },
  {
   "name": "large-v2",
   "kind": "whisper"
  },
  {
   "name": "large-v3-turbo",
   "kind": "whisper"
  },
  {
   "name": "large-v3",
   "kind": "whisper"
  },
  {
   "name": "kotoba-whisper-v2.0",
   "kind": "whisper",
   "repo": "kotoba-tech/kotoba-whisper-v2.0-faster",
   "ja": true,
   "note": "日文特化 Whisper,只限日文"
  },
  {
   "name": "haas-ja",
   "kind": "speech",
   "id": "haas-ja-v1.5",
   "min": "0.20.0",
   "fallback": "haas-ja-v1.0",
   "ja": true,
   "modes": true,
   "keywords": true,
   "size": "約 680MB",
   "note": "Haas-JA v1.5 日文最快最準,只限日文,需另外安裝"
  },
  {
   "name": "haas-ja-v1.0",
   "kind": "speech",
   "id": "haas-ja-v1.0",
   "min": "0.9.4",
   "ja": true,
   "keywords": true,
   "size": "約 660MB",
   "note": "Haas-JA 舊版 v1.0,只限日文,需另外安裝"
  },
  {
   "name": "cohere2-gguf",
   "kind": "cohere",
   "note": "Cohere Transcribe 2,14 種語言,準確度高,需另外安裝"
  },
  {
   "name": "cohere2-nano-gguf",
   "kind": "cohere",
   "note": "Cohere Transcribe 2 Nano,較輕較快,需另外安裝"
  }
 ]
}
''')
EXTRA_MODELS = []  # 線上清單 / 自訂模型新增的模型(名稱, VRAM, 說明),接在 MODELS 後面
CUSTOM_TEMPLATE = ("# 自訂辨識模型:每行一個,# 開頭是註解\n"
                   "#   whisper 名稱 Hugging-Face-repo(CTranslate2 格式)\n"
                   "#   speech 名稱 speech.cpp的模型名稱 [ja] [keywords] [modes]\n"
                   "# ja = 只限日文、keywords = 支援自訂詞彙(熱詞)、modes = 有「去除贅詞」模式;haas-ja 開頭的會自動加上\n"
                   "# 例:whisper my-kotoba kotoba-tech/kotoba-whisper-v2.2-faster ja\n"
                   "#     speech haas-test haas-ja-v1.5\n")


def clean_model(e):
    if not isinstance(e, dict) or not re.match(r"^\w[\w.\-]{0,63}$", str(e.get("name") or "")) or e.get("kind") not in MODEL_KINDS:
        return None
    o = dict(name=e["name"], kind=e["kind"])
    for k in ("id", "repo", "min", "fallback", "size", "note"):
        if isinstance(e.get(k), str) and len(e[k]) < 200: o[k] = e[k]
    for k in ("ja", "modes", "keywords"):
        if e.get(k): o[k] = True
    if o["kind"] == "speech" and not re.match(r"^[\w.:\-]+$", o.get("id") or ""): return None
    if o.get("repo") and not re.match(r"^[\w.\-]+/[\w.\-]+$", o["repo"]): return None
    return o


def cat_valid(c):
    return isinstance(c, dict) and isinstance(c.get("asr"), list) and isinstance(c.get("updated"), str) \
        and int(c.get("schema") or 0) <= MODEL_SCHEMA and any(clean_model(e) for e in c["asr"])


def parse_custom_models(text):
    """自訂模型(與 live-caption 的 parseCustomModels 相同);回傳 (清單, 錯誤訊息)"""
    out, errors = [], []
    for i, ln in enumerate(str(text or "").splitlines(), 1):
        t = ln.strip()
        if not t or t.startswith("#"): continue
        kind, name, src, *flags = t.split() + ["", "", ""][:max(0, 3 - len(t.split()))]
        k, f = kind.lower(), [x.lower() for x in flags]
        if k not in ("whisper", "speech") or not name or not src:
            errors.append(f"第 {i} 行:格式是「whisper 名稱 repo」或「speech 名稱 模型名稱」"); continue
        e = dict(name=name, kind=k, repo=src) if k == "whisper" else dict(name=name, kind=k, id=src)
        haas = k == "speech" and src.lower().startswith("haas-ja")
        if "ja" in f or haas: e["ja"] = True
        if "keywords" in f or haas: e["keywords"] = True
        if "modes" in f or (haas and "v1.5" in src): e["modes"] = True
        e["note"] = "自訂:" + src
        c = clean_model(e)
        if c: out.append(dict(c, custom=True))
        else: errors.append(f"第 {i} 行:名稱或來源的格式不正確")
    return out, errors


def load_remote_models():
    try:
        j = json.load(open(MODELS_REMOTE, encoding="utf-8"))
        return j if isinstance(j, dict) else {}
    except Exception:
        return {}


def model_catalog(custom_text=""):
    """目前使用的模型清單:線上的比內建的新就用線上的,再加上自訂模型"""
    rm = load_remote_models()
    remote = rm.get("cat") if cat_valid(rm.get("cat")) and rm["cat"]["updated"] > BUNDLED_MODELS["updated"] else None
    base = remote or BUNDLED_MODELS
    asr = [x for x in (clean_model(e) for e in base["asr"]) if x]
    cu, errors = parse_custom_models(custom_text)
    names = {e["name"] for e in asr}
    for e in cu:
        if e["name"] in names: errors.append(f"{e['name']}:跟清單裡的模型同名,已略過")
        else: asr.append(e); names.add(e["name"])
    return dict(asr=asr, updated=base["updated"], source="remote" if remote else "bundled", bundled=BUNDLED_MODELS["updated"],
                checked=rm.get("checkedAt", 0), errors=errors)


def apply_catalog(custom_text=""):
    """套用模型清單:寫給轉錄程式讀的 model_catalog.json、更新可選的模型;回傳 model_catalog() 的結果"""
    cat = model_catalog(custom_text)
    try:
        os.makedirs(FW_DIR, exist_ok=True)
        write_text(CATALOG_PATH, json.dumps(dict(asr=cat["asr"], updated=cat["updated"]), ensure_ascii=False, indent=1))
    except Exception:
        pass
    load_catalog()
    for n in [n for n in SPEECH if n not in {e["name"] for e in cat["asr"] if e["kind"] == "speech"} | {"haas-ja", "haas-ja-v1.0"}]:
        SPEECH.pop(n, None); EXT_MODELS.discard(n)  # 已從清單移除的
    known = {m[0] for m in MODELS}
    EXTRA_MODELS[:] = [(e["name"], 1 if e["kind"] == "speech" else 3, ("擴充引擎 " if e["kind"] == "speech" else "") + (e.get("note") or e.get("id") or e.get("repo") or ""))
                       for e in cat["asr"] if e["name"] not in known and e["kind"] in ("whisper", "speech")]
    for e in cat["asr"]:
        if e.get("ja"): JA_ONLY.add(e["name"])
    return cat


def fetch_remote_models():
    """下載線上的 models.json;回傳 (成功?, 訊息)"""
    try:
        req = urllib.request.Request(MODELS_URL, headers={"User-Agent": "FWhisperGUI", "Cache-Control": "no-cache"})
        with urllib.request.urlopen(req, timeout=15) as r:
            c = json.loads(r.read().decode("utf-8"))
        if int(c.get("schema") or 0) > MODEL_SCHEMA: return False, "線上模型清單需要較新版的 FWhisperGUI,請先更新程式"
        if not cat_valid(c): return False, "線上模型清單格式不正確"
        os.makedirs(APP_DIR, exist_ok=True)
        write_text(MODELS_REMOTE, json.dumps(dict(cat=c, checkedAt=time.time()), ensure_ascii=False, indent=1))
        return True, f"線上模型清單 {c['updated']}"
    except Exception as e:
        return False, f"無法讀取線上模型清單:{e}"

# 校對視窗播放用:常駐於 venv,讀 stdin 指令,把指定時段解碼成 wav
CLIP_CODE = r'''
import sys, json, wave, av
import numpy as np
cur = {"path": None, "c": None}
RATE = 22050

def loudness(data, gain, norm):
    # 自動音量:把這段拉到約 -20 dBFS(最多放大 20 倍);再乘上使用者音量
    x = np.frombuffer(data, np.int16).astype(np.float32) / 32768
    if norm and x.size:
        rms = float(np.sqrt(np.mean(x * x)))
        if rms > 1e-5: x *= min(0.1 / rms, 20.0)
    x *= gain
    # 軟性限幅:超過 0.9 的部分平滑壓縮,放大後也不會爆音
    a = np.abs(x); over = a > 0.9
    x[over] = np.sign(x[over]) * (0.9 + 0.1 * np.tanh((a[over] - 0.9) / 0.1))
    return (x * 32767).astype(np.int16).tobytes()

def clip(path, start, end, out, gain=1.0, norm=False):
    if cur["path"] != path:
        if cur["c"]: cur["c"].close()
        cur["c"], cur["path"] = av.open(path), path
    c = cur["c"]; st = c.streams.audio[0]
    c.seek(int(max(start - 1, 0) / st.time_base), stream=st)
    rs = av.AudioResampler(format="s16", layout="mono", rate=RATE)
    buf, first = bytearray(), None
    for fr in c.decode(st):
        if fr.time is None: continue
        if fr.time + fr.samples / fr.sample_rate < start: continue
        if fr.time > end: break
        if first is None: first = fr.time
        for o in rs.resample(fr): buf += o.to_ndarray().tobytes()
    for o in rs.resample(None): buf += o.to_ndarray().tobytes()
    skip = int(max(start - (first or start), 0) * RATE) * 2
    data = bytes(buf[skip: skip + int((end - start) * RATE) * 2])
    if gain != 1.0 or norm: data = loudness(data, gain, norm)
    with wave.open(out, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(data)
for line in sys.stdin:
    try:
        q = json.loads(line)
        clip(q["file"], q["start"], q["end"], q["out"], q.get("gain", 1.0), q.get("norm", False))
        print(json.dumps({"ok": True}), flush=True)
    except Exception as e:
        print(json.dumps({"ok": False, "err": str(e)}, ensure_ascii=False), flush=True)
'''

# 校對視窗「重新辨識這段」:常駐於 venv,讀 stdin 指令,用指定模型辨識某個時段;
# 模型載入一次後保留,換模型才重新載入;結果同樣套用繁體轉換與修正字典
REASR_PATH = os.path.join(APP_DIR, "reasr.py")
REASR_CODE = r'''
import sys, os, json
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
def out(**k): print(json.dumps(k, ensure_ascii=False), flush=True)
add_nvidia_dll_path()
if os.name == "nt":
    try:
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)
    except Exception: pass
import atexit
import numpy as np, av
from faster_whisper import WhisperModel
from faster_whisper.utils import download_model
MODEL_REPOS = {"kotoba-whisper-v2.0": "kotoba-tech/kotoba-whisper-v2.0-faster"}
MODEL_REPOS.update(globals().get("EXTRA_WHISPER") or {})  # 線上清單 / 自訂模型的 Whisper 模型
cache = {"key": None, "m": None, "dev": None}
ext = {"key": None, "b": None}
sep_cache = {}
cc = {}

def free_other(kind):
    # 換成另一種引擎時先釋放原本的,避免顯示卡記憶體同時被兩個模型佔用
    if kind == "ext" and cache["m"] is not None:
        cache.update(key=None, m=None, dev=None)
    if kind == "whisper" and ext["b"] is not None:
        ext["b"].close(); ext.update(key=None, b=None)

def ext_model(q):
    key = (q["model"], q["device"])
    if ext["key"] == key:
        ext["b"].mode = q.get("haas_mode", ""); return ext["b"]
    free_other("ext")
    if ext["b"]: ext["b"].close()
    out(type="status", text=f"啟動 {q['model']} 辨識服務...")
    ext["b"] = ExtBackend(q["model"], q["device"], max(4, (os.cpu_count() or 4) // 2),
                          notify=lambda t: out(type="status", text=t))
    ext["b"].mode = q.get("haas_mode", "")
    ext["key"] = key
    return ext["b"]
atexit.register(lambda: ext["b"] and ext["b"].close())

def prep(q, audio):
    # 人聲分離 / 自動增益(主視窗的設定);短片段直接整段處理
    mode = q.get("sep", "off")
    if mode != "off":
        ok, why = sep_available()
        if not ok:
            out(type="status", text=f"人聲分離無法使用:{why}")
        else:
            if "s" not in sep_cache:
                out(type="status", text="載入人聲分離模型...")
                sep_cache["s"] = Separator(lambda t: out(type="status", text=t))
            voc = sep_cache["s"].separate(audio)
            if mode == "on" or acc_ratio(audio, voc) >= 0.35: audio = voc
    if q.get("level"):
        audio, _ = level_audio(audio)
    return audio

def model(q):
    key = (q["model"], q["device"], q["compute_type"])
    if cache["key"] == key: return cache["m"]
    free_other("whisper")
    cache.update(key=None, m=None)
    target = os.path.join(q["model_dir"], q["model"])
    if not os.path.exists(os.path.join(target, ".complete")):
        out(type="status", text=f"首次使用 {q['model']},下載模型中(只需一次)...")
        download_model(MODEL_REPOS.get(q["model"], q["model"]), output_dir=target)
        open(os.path.join(target, ".complete"), "w").close()
    out(type="status", text=f"載入模型 {q['model']}...")
    dev = q["device"]
    try:
        m = WhisperModel(target, device=dev, compute_type=q["compute_type"])
    except Exception:
        if dev == "cpu": raise
        dev = "cpu"; m = WhisperModel(target, device="cpu", compute_type="int8")
    cache.update(key=key, m=m, dev=dev)
    return m

for line in sys.stdin:
    try:
        q = json.loads(line)
        audio = decode_range(q["file"], q["start"], q["end"])
        if not len(audio): raise RuntimeError("讀不到這段的聲音")
        audio = prep(q, audio)
        if q["model"] in EXT_MODELS:
            b = ext_model(q)
            out(type="status", text=f"{q['model']} 辨識中...")
            text, lang = b.transcribe(audio, q.get("lang"), q.get("hot_list"))
            if q.get("trad") and lang in ("zh", "yue"):
                try:
                    if not cc:
                        from opencc import OpenCC
                        cc.update(zh=OpenCC("s2twp"), yue=OpenCC("s2hk"))
                    text = cc[lang].convert(text)
                except Exception: pass
            rules, _, _ = load_dict(q.get("dict_path"))
            if rules: text = apply_dict(text, rules)
            # 擴充引擎沒有逐字時間
            out(type="result", ok=True, text=text, words=[], model=q["model"], device=b.dev)
            continue
        m = model(q)
        out(type="status", text=f"{q['model']} 辨識中...")
        kw = dict(language=q.get("lang"), beam_size=q.get("beam", 5), vad_filter=False,
                  condition_on_previous_text=False, initial_prompt=q.get("prompt") or None,
                  temperature=[0.0, 0.2, 0.4], word_timestamps=True)
        if q.get("hotwords"): kw["hotwords"] = q["hotwords"]
        try:
            gen, info = m.transcribe(audio, **kw)
        except TypeError:
            kw.pop("hotwords", None); gen, info = m.transcribe(audio, **kw)
        segs = list(gen)
        text = "".join(s.text for s in segs).strip()
        lang = q.get("lang") or info.language
        if q.get("trad") and lang in ("zh", "yue"):
            try:
                if not cc:
                    from opencc import OpenCC
                    cc.update(zh=OpenCC("s2twp"), yue=OpenCC("s2hk"))
                text = cc[lang].convert(text)
            except Exception: pass
        rules, _, _ = load_dict(q.get("dict_path"))
        if rules: text = apply_dict(text, rules)
        words = [[round(w.start + q["start"], 3), round(w.end + q["start"], 3), w.word]
                 for s in segs for w in (s.words or [])]
        out(type="result", ok=True, text=text, words=words, model=q["model"], device=cache["dev"])
    except Exception as e:
        out(type="result", ok=False, err=str(e))
'''
REASR_CODE = DICT_CODE + EXT_CODE + REASR_CODE

# 辨識幻覺過濾:worker 與模型比較測試共用
GARBAGE_CODE = r'''
import re, unicodedata
# 以「這段時間內人說不說得出來」判斷,門檻都由語速推算:
#   全形字(中日韓)算 1、半形字算 0.5;一般說話約每秒 7~10 字,很快的約 14 字
MAX_RATE = 20.0       # 每秒超過這個字數,不可能是真的說話
LOOP_RATE = 10.0      # 重複的內容用較低的標準:一直重複還說得比這快,就是解碼迴圈
RATE_SLACK = 1.5      # 時間戳可能偏短,計算時多給幾秒
SIGNOFF_RATE = 14.0   # 說完一句片尾問候最快的語速
# 字幕檔的製作者標示,正常說話不會出現
CREDIT_MARKS = ("字幕由", "字幕志願者", "中文字幕", "請不吝點贊訂閱", "Amara.org", "MING PAO")
# 片尾問候:安靜片段常被腦補成這些;整句都是才算
SIGNOFF = re.compile(
    r"(最後まで)?ご(視聴|清聴|覧)(いただき|頂き)?(まして)?(誠に|本当に)?(ありがとう|有難う)ござい(ます|ました)"
    r"|(チャンネル|高評価|と|の|も|を|ご)*登録(と|も|を|の|高評価|ぜひ|どうぞ)*(よろしく)?お(願い|ねがい)(いた)?します"
    r"|thank(s|you)(somuch|all)?for(watching|viewing)|please(likeand)?subscribe"
    r"|(謝謝|感謝)(大家|各位|您)?的?(觀看|收看|收聽)", re.I)
# 只有一個平假名時,這些可能是真的應聲或語氣,保留
LONE_KANA_OK = set("あいうえおんねなよわふへは")

def speech_units(s):
    return sum(1.0 if unicodedata.east_asian_width(c) in "WF" else 0.5 for c in s)

def repeat_run(s):
    """找最長的連續重複區段,回傳 (區段文字, 一次重複的長度);至少重複 5 次才算,沒有回傳 ("", 0)"""
    best = ("", 0)
    for p in range(1, len(s) // 5 + 1):
        start = 0
        for i in range(p, len(s) + 1):
            if i < len(s) and s[i] == s[i - p]: continue
            if i - start >= p * 5 and i - start > len(best[0]): best = (s[start:i], p)
            start = i - p + 1
    return best

def is_garbage(text, audio_sec=None, speech_sec=None):
    """是辨識幻覺時回傳原因,否則 None。audio_sec = 這段的長度;speech_sec = 實際說話的秒數(有逐字時間才知道,None = 不確定)"""
    t = flat(text).strip()
    core = "".join(c for c in t if c.isalnum() or c == "ー")
    if not core.strip("ー"): return "只有標點"
    if any(m in t for m in CREDIT_MARKS): return "字幕組浮水印"
    if len(core) == 1 and "ぁ" <= core <= "ん" and core not in LONE_KANA_OK: return "單獨一個助詞"
    # 沒有逐字時間就無法確認是否真的有人說,為了不誤刪真正的結尾問候就不處理
    if speech_sec is not None and SIGNOFF.fullmatch(core) and speech_sec < speech_units(core) / SIGNOFF_RATE:
        return "片尾幻覺"
    run, period = repeat_run(core)
    if period == 1 and len(run) >= 15 and len(run) >= len(core) * 0.8: return "一直重複同一個字"
    if audio_sec:
        if run and speech_units(run) > LOOP_RATE * (audio_sec + RATE_SLACK): return "解碼迴圈(同一片段重複)"
        if speech_units(core) > MAX_RATE * (audio_sec + RATE_SLACK): return "字數遠超過這段時間說得出的量"
    # 連續相同的符號只算一個(「えー……」「すごい！！！」是正常字幕)
    marks = sum(1 for a, b in zip(t, " " + t) if a != b and not a.isspace() and not a.isalnum() and a != "ー")
    if marks > len(core) * 2: return "大部分是符號"
    return None
'''

WORKER_CODE = r'''
import sys, os, json, site, time, threading, atexit, types
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
cfg = json.load(open(sys.argv[1], encoding="utf-8"))

def emit(**k):
    print(json.dumps(k, ensure_ascii=False), flush=True)

def status(text, busy=True):
    emit(type="status", text=text, busy=busy)

if os.name == "nt" and cfg.get("low_priority", True):
    # 降低優先序:轉錄時不搶錄影程式、遊戲、瀏覽器的 CPU 時間(顯示卡運算不受影響)
    try:
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)  # BELOW_NORMAL
    except Exception:
        pass

status("載入 faster-whisper 函式庫中,請稍候...")
for b in set(site.getsitepackages() + [site.getusersitepackages()]):
    nv = os.path.join(b, "nvidia")
    if os.path.isdir(nv):
        for d in os.listdir(nv):
            p = os.path.join(nv, d, "bin")
            if os.path.isdir(p):
                os.environ["PATH"] = p + os.pathsep + os.environ.get("PATH", "")
                try: os.add_dll_directory(p)
                except Exception: pass

from faster_whisper import WhisperModel
from faster_whisper.audio import decode_audio
from faster_whisper.utils import download_model
try:
    from faster_whisper.utils import _MODELS
except Exception:
    _MODELS = {}
try:
    from faster_whisper import BatchedInferencePipeline
except Exception:
    BatchedInferencePipeline = None

EXTS = {"srt": ".srt", "vtt": ".vtt", "txt": ".txt", "txt_ts": ".ts.txt", "json": ".json"}
# 不在 faster-whisper 內建清單的模型:顯示名稱 → HuggingFace 位置
MODEL_REPOS = {"kotoba-whisper-v2.0": "kotoba-tech/kotoba-whisper-v2.0-faster"}
MODEL_REPOS.update(globals().get("EXTRA_WHISPER") or {})  # 線上清單 / 自訂模型的 Whisper 模型

def dirsize(p):
    t = 0
    for r, _, fs in os.walk(p):
        for f in fs:
            try: t += os.path.getsize(os.path.join(r, f))
            except OSError: pass
    return t

def ensure_model(name):
    target = os.path.join(cfg["model_dir"], name)
    flag = os.path.join(target, ".complete")
    if os.path.exists(flag):
        return target
    status("連線 HuggingFace 查詢模型資訊中。首次下載前會停頓數秒到數十秒,並非當機,請耐心等候...")
    emit(type="log", msg=f"首次使用 {name},需要下載模型。HuggingFace 的「未登入」警告可忽略。")
    state = {"total": 0}
    t0 = time.time()
    stop = threading.Event()
    def watch():
        last_cur, last_t = 0, time.time()
        while not stop.is_set():
            cur = dirsize(target) if os.path.isdir(target) else 0
            now = time.time()
            speed = (cur - last_cur) / max(now - last_t, 0.001) / 1024**2
            tot = state["total"]
            emit(type="dl", cur=cur, total=tot, pct=min(cur / tot, 1.0) if tot else 0,
                 elapsed=int(now - t0), speed=max(speed, 0.0))
            last_cur, last_t = cur, now
            stop.wait(2)
    threading.Thread(target=watch, daemon=True).start()
    try:
        repo = MODEL_REPOS.get(name) or _MODELS.get(name, name)
        try:
            from huggingface_hub import HfApi
            info = HfApi().model_info(repo, files_metadata=True)
            state["total"] = sum((s.size or 0) for s in info.siblings)
            emit(type="log", msg=f"模型大小約 {state['total']/1024**3:.2f} GB,開始下載(僅需下載一次)")
        except Exception as e:
            emit(type="log", msg=f"無法取得模型大小({e}),仍將嘗試下載")
        download_model(MODEL_REPOS.get(name, name), output_dir=target)
    finally:
        stop.set()
    open(flag, "w").close()
    emit(type="dlend")
    return target

def load(path, device, ctype):
    status(f"載入模型到 {device.upper()} 中({ctype}),請稍候...")
    emit(type="log", msg=f"載入模型到 {device} ({ctype})...")
    # CPU 執行緒:約等於實體核心數(邏輯核心 ÷ 2),至少 4;顯示卡模式用預設值
    threads = max(4, (os.cpu_count() or 4) // 2) if device == "cpu" else 0
    return WhisperModel(path, device=device, compute_type=ctype, cpu_threads=threads)

def warmup(m):
    # 缺 cuDNN / CUDA 不相容等錯誤通常在第一次推論才出現,先用 1 秒靜音試跑
    import numpy as np
    gen, _ = m.transcribe(np.zeros(16000, dtype=np.float32), language="en",
                          beam_size=1, vad_filter=False, without_timestamps=True)
    for _ in gen: pass

def is_oom(e):
    s = str(e).lower()
    return "out of memory" in s or "alloc_failed" in s

EXT = cfg["model"] in EXT_MODELS  # Cohere / Haas-JA 等外部辨識引擎
backend = None
if EXT:
    # 外部引擎:啟動本機 HTTP 辨識服務(子程序,結束時一併關閉)
    status(f"啟動 {cfg['model']} 辨識服務中(第一次使用會先下載模型)...")
    device = cfg["device"]
    backend = ExtBackend(cfg["model"], device, max(4, (os.cpu_count() or 4) // 2), cfg.get("low_priority", True),
                         notify=lambda t: status(t), mode=cfg.get("haas_mode", ""))
    atexit.register(backend.close)
    model = batched = None
    emit(type="log", msg=f"{cfg['model']} 辨識服務已啟動;此引擎沒有逐字時間,斷句依字數估算時間")
else:
    model_path = ensure_model(cfg["model"])
    device, ctype = cfg["device"], cfg["compute_type"]
    try:
        model = load(model_path, device, ctype)
        if device != "cpu":
            status("測試 GPU 運算是否正常...")
            warmup(model)
    except Exception as e:
        if device != "cpu":
            emit(type="log", msg=f"GPU 載入或運算失敗({e}),改用 CPU int8")
            model = None
            device, ctype = "cpu", "int8"
            cfg["batch_size"] = 1
            model = load(model_path, device, ctype)
        else:
            raise

    batched = None
    if cfg["batch_size"] > 1 and device == "cuda" and BatchedInferencePipeline:
        if cfg["vad"]:
            batched = BatchedInferencePipeline(model=model)
        else:
            # 批次模式必須依賴 VAD 切段,關閉 VAD 時改用一般模式
            emit(type="log", msg="已關閉 VAD,批次模式無法使用,改用一般模式(批次大小 1)")
            cfg["batch_size"] = 1

# 人聲分離:辨識前把背景音樂 / 伴奏去掉(只影響辨識,不改原檔)
sep = None
if cfg.get("sep", "off") != "off":
    ok_, why = sep_available()
    if not ok_:
        emit(type="log", msg=f"人聲分離無法使用:{why};用原本的聲音辨識")
    else:
        status("載入人聲分離模型...")
        try:
            sep = Separator(lambda t: emit(type="log", msg=t))
            emit(type="log", msg=f"人聲分離模型就緒({sep.device}),模式:{'自動(偵測到背景音樂才分離)' if cfg['sep'] == 'auto' else '全部分離'}")
        except Exception as e:
            emit(type="log", msg=f"人聲分離模型載入失敗({e}),用原本的聲音辨識")

# 偵測為中文時以 OpenCC 轉為繁體(僅轉錄任務)
cc = {}
if cfg.get("trad") and cfg["task"] == "transcribe":
    try:
        from opencc import OpenCC
        cc = {"zh": OpenCC("s2twp"), "yue": OpenCC("s2hk")}
    except Exception as e:
        emit(type="log", msg=f"未安裝 OpenCC,繁體轉換停用(請按「安裝 / 修復環境」補裝): {e}")

# 修正字典:替換規則在轉錄後套用,熱詞在轉錄時提示模型
rules, hot, errs = load_dict(cfg.get("dict_path"))
if cfg.get("dict_path"):
    emit(type="log", msg=f"修正字典 {os.path.basename(cfg['dict_path'])}:{len(rules)} 條替換規則,{len(hot)} 個熱詞")
for x in errs:
    emit(type="log", msg=f"  字典規則略過: {x}")

def ts(t, sep=","):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02}{sep}{ms:03}"

class atomic_open:
    # 先寫入 .tmp,完整寫完才改名,避免殘缺檔被「略過已有輸出」誤判為完成
    def __init__(self, path):
        self.path, self.tmp = path, path + ".tmp"
    def __enter__(self):
        self.f = open(self.tmp, "w", encoding="utf-8")
        return self.f
    def __exit__(self, et, ev, tb):
        self.f.close()
        if et is None:
            os.replace(self.tmp, self.path)
        else:
            try: os.remove(self.tmp)
            except OSError: pass

def write_out(base, segs, fmts, info, lang):
    if "srt" in fmts:
        with atomic_open(base + ".srt") as f:
            for i, s in enumerate(segs, 1):
                f.write(f"{i}\n{ts(s['start'])} --> {ts(s['end'])}\n{s['text']}\n\n")
    if "vtt" in fmts:
        with atomic_open(base + ".vtt") as f:
            f.write("WEBVTT\n\n")
            for s in segs:
                f.write(f"{ts(s['start'], '.')} --> {ts(s['end'], '.')}\n{s['text']}\n\n")
    if "txt" in fmts:
        with atomic_open(base + ".txt") as f:
            f.write("\n".join(flat(s["text"]) for s in segs))  # 兩行字幕在 TXT 中接回一行
    if "txt_ts" in fmts:
        with atomic_open(base + ".ts.txt") as f:
            f.write("\n".join(f"[{ts(s['start'])[:8]}] {flat(s['text'])}" for s in segs))
    if "json" in fmts:
        with atomic_open(base + ".json") as f:
            f.write(json_text({"language": lang, "duration": info.duration}, segs))

def clean(segs):
    if cfg.get("blacklist"):
        # 過濾辨識幻覺;有逐字時間時用實際說話秒數判斷片尾幻覺
        kept, why = [], {}
        for s in segs:
            ws = s.get("words")
            speech = sum(max(w[1] - w[0], 0) for w in ws) if ws else None
            r = is_garbage(s["text"], s["end"] - s["start"], speech)
            if r: why[r] = why.get(r, 0) + 1
            else: kept.append(s)
        if why:
            emit(type="log", msg="  過濾幻覺:" + "、".join(f"{k} {v} 段" for k, v in why.items()))
        segs = kept
    if cfg.get("dedupe"):
        out, run = [], 1
        for s in segs:
            if out and s["text"] == out[-1]["text"]:
                run += 1
                if run > 2:
                    out[-1]["end"] = s["end"]
                    continue
            else:
                run = 1
            out.append(s)
        segs = out
    return segs

def run_one(audio, kw, bs, idx, n, part, lang):
    # 執行一次轉錄;邊轉邊寫入 .partial.srt,停止或當掉時仍保留已完成部分
    kw = dict(kw)
    target = model
    if bs > 1 and batched:
        target = batched
        kw["batch_size"] = bs
    while True:
        try:
            gen, info = target.transcribe(audio, **kw)
            break
        except TypeError as e:
            # 舊版 faster-whisper 不支援的參數移除後重試
            bad = [k for k in ("condition_on_previous_text", "hotwords") if k in kw and k in str(e)]
            if bad:
                kw.pop(bad[0])
            else:
                raise
    status(f"[{idx+1}/{n}] 轉錄中...", busy=False)
    conv = cc.get(lang or info.language)
    segs = []
    with open(part, "w", encoding="utf-8") as pf:
        for s in gen:
            pause_point()
            text = s.text.strip()
            if conv: text = conv.convert(text)
            if rules: text = apply_dict(text, rules)
            seg = {"start": s.start, "end": s.end, "text": text}
            if getattr(s, "words", None):
                # 保留模型原始的逐字時間(轉換前的文字),供斷句與之後重新斷句使用
                seg["words"] = [[round(w.start, 3), round(w.end, 3), w.word] for w in s.words]
            segs.append(seg)
            pf.write(f"{len(segs)}\n{ts(s.start)} --> {ts(s.end)}\n{text}\n\n"); pf.flush()
            if info.duration:
                emit(type="progress", value=(idx + min(s.end / info.duration, 1)) / n, name=f"[{idx+1}/{n}]")
    return segs, info

def prep_audio(audio, idx, n):
    # 人聲分離 → 辨識用自動增益;時間長度不變,字幕時間軸照樣對得上
    if sep is not None:
        t0 = time.time()
        audio, used, tot = separate_audio(audio, cfg["sep"], sep, progress=lambda v: emit(
            type="progress", value=(idx + v) / n, name=f"[{idx+1}/{n}]", label="人聲分離"))
        emit(type="log", msg=f"  人聲分離:{used}/{tot} 塊(每塊 30 秒)" + ("有背景音樂而" if cfg["sep"] == "auto" else "")
             + f"分離,耗時 {time.time()-t0:.0f} 秒")
    if cfg.get("level"):
        audio, g = level_audio(audio)
        emit(type="log", msg=f"  辨識用自動增益:說話音量偏小,平均放大 {g:.1f} 倍" if g > 1.05
             else "  辨識用自動增益:音量正常,不需放大")
    return audio

def run_ext(audio, idx, n, part, lang):
    # 外部引擎沒有長音檔時間軸:先用語音偵測切成 12 秒以內的段落,一段一段送去辨識
    status(f"[{idx+1}/{n}] 語音偵測切段中...")
    chunks = speech_chunks(audio)
    dur = len(audio) / SR
    status(f"[{idx+1}/{n}] {cfg['model']} 辨識中(共 {len(chunks)} 段)...", busy=False)
    segs, langs = [], collections.Counter()
    with open(part, "w", encoding="utf-8") as pf:
        for s_, e_ in chunks:
            pause_point()
            text, lg = backend.transcribe(audio[s_:e_], lang, hot)
            text = text.strip()
            if text:
                langs[lg] += 1
                segs.append({"start": s_ / SR, "end": e_ / SR, "text": text})
                pf.write(f"{len(segs)}\n{ts(s_ / SR)} --> {ts(e_ / SR)}\n{text}\n\n"); pf.flush()
            emit(type="progress", value=(idx + min(e_ / max(len(audio), 1), 1)) / n, name=f"[{idx+1}/{n}]")
    # 沒指定語言時以多數段落的語言為準,避免只有漢字的日文句子被當成中文轉繁體
    lg = lang or (langs.most_common(1)[0][0] if langs else "")
    conv = cc.get(lg)
    for sg in segs:
        if conv: sg["text"] = conv.convert(sg["text"])
        if rules: sg["text"] = apply_dict(sg["text"], rules)
    return segs, types.SimpleNamespace(duration=dur, language=lg)

def suggest_scan(segs, src):
    # 誤聽建議:掃描這個檔案的字幕,找跟字典正確寫法很像的詞,存到 suggest.json 讓字典編輯器列出
    dp = cfg.get("dict_path")
    if not dp or not cfg.get("suggest", True) or not (rules or hot): return
    try:
        store = SuggestStore(cfg["suggest_path"])  # 每次重新讀取,保留 GUI 剛做的「忽略」
        dname = os.path.splitext(os.path.basename(dp))[0]
        t0, found = time.time(), {}
        for s in segs:
            found.update(store.scan(dname, flat(s["text"]), rules, hot, src))
            if time.time() - t0 > 30:  # 太久就先停,不拖慢批次轉錄
                emit(type="log", msg="  誤聽建議掃描超過 30 秒,只掃描了前面的部分"); break
        store.save()
        if found:
            emit(type="log", msg=f"  誤聽建議 {len(found)} 個(例:" + "、".join(f"{w}→{r}" for w, r in list(found.items())[:3])
                 + "),可到字典編輯器的「誤聽建議」一鍵加入")
    except Exception as e:
        emit(type="log", msg=f"  誤聽建議掃描失敗: {e}")

def use_existing_subs(path, base, out_dir):
    """影片已有字幕時直接使用:人工字幕優先,自動產生的字幕要勾選才用;成功回傳 True"""
    import types
    lang = cfg["language"]
    own = {os.path.normcase(os.path.abspath(base + e)) for e in (".srt", ".vtt")}
    src = segs = None; auto = False; auto_only = None
    for p in find_sidecar_subs(path, lang):
        if os.path.normcase(os.path.abspath(p)) in own: continue
        try:
            s_, a_ = cues_to_segs(open(p, encoding="utf-8-sig", errors="replace").read())
        except Exception:
            continue
        if not s_: continue
        if a_ and not cfg.get("use_auto_subs"):
            auto_only = p; continue
        if segs is None or (auto and not a_):
            src, segs, auto = p, s_, a_
    if segs is None:
        try: segs = embedded_subs(path, lang)
        except Exception: segs = None
        if segs: src = "影片內嵌字幕"
    if not segs:
        if auto_only:
            emit(type="log", msg=f"  只找到自動產生的字幕 {os.path.basename(auto_only)}(未勾選使用),改用語音辨識")
        return False
    status(f"使用既有字幕:{os.path.basename(src)}")
    conv = cc.get(lang) if lang else None
    for s in segs:
        t = s["text"]
        if conv: t = conv.convert(t)
        if rules: t = apply_dict(t, rules)
        s["text"] = t
    before = len(segs)
    if cfg.get("reseg"):
        segs = resegment(segs, cfg["reseg_w"], cfg["reseg_dur"], cfg["reseg_two"], lang=lang)
    os.makedirs(out_dir, exist_ok=True)
    write_out(base, segs, list(cfg["formats"]), types.SimpleNamespace(duration=segs[-1]["end"]), lang or "")
    emit(type="log", msg=f"  使用{'自動產生的' if auto else ''}字幕 {os.path.basename(src)},略過語音辨識({before} 段"
         + (f",斷句後 {len(segs)} 段" if cfg.get("reseg") else "") + ")")
    suggest_scan(segs, os.path.basename(path))
    return True

n = len(cfg["files"])
ok = fail = skip = 0
audio_sec = 0.0  # 這次轉錄完成的影片總長度(算速度用)
bases = cfg.get("bases") or []
cur_bs = cfg["batch_size"]
for idx, path in enumerate(cfg["files"]):
    if idx < len(bases):
        base = bases[idx]
        out_dir = os.path.dirname(base)
    else:
        out_dir = cfg["out_dir"] or os.path.dirname(path)
        base = os.path.join(out_dir, os.path.splitext(os.path.basename(path))[0])
    part = base + ".partial.srt"
    emit(type="log", msg=f"[{idx+1}/{n}] {os.path.basename(path)}")
    if cfg.get("skip_existing") and all(os.path.exists(base + EXTS[f]) for f in cfg["formats"]):
        emit(type="log", msg="  輸出已存在,略過")
        skip += 1
        emit(type="progress", value=(idx + 1) / n)
        continue
    try:
        if cfg.get("use_subs") and use_existing_subs(path, base, out_dir):
            ok += 1
            emit(type="filedone", path=path)
            emit(type="progress", value=(idx + 1) / n, name=f"[{idx+1}/{n}]")
            continue
        status(f"[{idx+1}/{n}] 解碼音訊中(長檔案需要一些時間)...")
        audio = decode_audio(path, sampling_rate=16000)
        audio = prep_audio(audio, idx, n)
        lang = cfg["language"]
        if lang is None and not EXT:
            status(f"[{idx+1}/{n}] 偵測語言中...")
            try:
                try: lang, prob, _ = model.detect_language(audio, language_detection_segments=3)
                except TypeError: lang, prob, _ = model.detect_language(audio)
                emit(type="log", msg=f"  偵測語言: {lang} (信心 {prob:.2f})" + (",信心偏低,建議手動指定語言" if prob < 0.6 else ""))
            except Exception as e:
                emit(type="log", msg=f"  語言偵測失敗,交由模型自行判斷: {e}")
                lang = None
        prompt = cfg["prompt"]
        if not prompt and cfg.get("trad") and cfg["task"] == "transcribe" and lang in ("zh", "yue"):
            prompt = "以下是繁體中文的句子。"
        kw = dict(language=lang, task=cfg["task"], beam_size=cfg["beam_size"],
                  vad_filter=cfg["vad"], word_timestamps=cfg["word_ts"] or bool(cfg.get("reseg")),
                  initial_prompt=prompt or None,
                  condition_on_previous_text=cfg["cond_prev"],
                  temperature=cfg["temperature"])
        if hot:
            kw["hotwords"] = " ".join(hot)
        status(f"[{idx+1}/{n}] 準備轉錄中...")
        os.makedirs(out_dir, exist_ok=True)
        t0 = time.time()
        while True:
            try:
                if EXT:
                    segs, info = run_ext(audio, idx, n, part, lang)
                    break
                segs, info = run_one(audio, kw, cur_bs, idx, n, part, lang)
                break
            except Exception as e:
                # 顯示記憶體不足時批次減半重試,降低後的批次大小沿用到後續檔案
                if device == "cuda" and is_oom(e) and batched and cur_bs > 1:
                    cur_bs = max(cur_bs // 2, 1)
                    emit(type="log", msg=f"  顯示記憶體不足,批次大小降為 {cur_bs} 後重新轉錄此檔")
                    status(f"[{idx+1}/{n}] 記憶體不足,降低批次大小重試中...")
                    continue
                raise
        before = len(segs)
        segs = clean(segs)
        cleaned = len(segs)
        if cfg.get("reseg"):
            segs = resegment(segs, cfg["reseg_w"], cfg["reseg_dur"], cfg["reseg_two"], lang=lang or info.language)
        # 自動斷句時一律輸出 JSON:逐字時間存在裡面,之後重新斷句、校對分割才會精準
        fmts = list(cfg["formats"]) + (["json"] if cfg.get("reseg") and "json" not in cfg["formats"] else [])
        write_out(base, segs, fmts, info, lang or info.language)
        try: os.remove(part)
        except OSError: pass
        suggest_scan(segs, os.path.basename(path))
        emit(type="log", msg=f"  完成,長度 {info.duration:.0f}s,耗時 {time.time()-t0:.1f}s,{len(segs)} 段(清理掉 {before-cleaned} 段)"
             + (f",斷句 {cleaned} → {len(segs)} 段" if cfg.get("reseg") else ""))
        ok += 1
        audio_sec += info.duration or 0
    except Exception as e:
        emit(type="log", msg=f"  失敗: {e}")
        if os.path.exists(part):
            if os.path.getsize(part) > 0:
                emit(type="log", msg=f"  已完成的部分保留在 {part}")
            else:
                try: os.remove(part)
                except OSError: pass
        fail += 1
    emit(type="filedone", path=path)  # 通知 GUI 更新清單的完成標示
    emit(type="progress", value=(idx + 1) / n, name=f"[{idx+1}/{n}]")
emit(type="done", ok=ok, fail=fail, skip=skip, audio=audio_sec)
sys.exit(1 if fail else 0)
'''
WORKER_CODE = (DICT_CODE + RESEG_CODE + SUGGEST_CODE + SUBS_CODE  # 字典、斷句、誤聽建議、字幕解析 GUI 與 worker 共用
               + GARBAGE_CODE + EXT_CODE + WORKER_CODE)  # 幻覺過濾、擴充引擎與聲音前處理

# 擴充元件安裝(移植自 live-caption 的 setup_sep.py、setup_cohere.py、setup_env.py --haas),在 venv 執行
#   python setup_ext.py sep | cohere | cohere-model <名稱> | haas  [--force]
SETUP_PATH = os.path.join(APP_DIR, "setup_ext.py")
SETUP_CODE = r'''
import sys, zipfile, tempfile, hashlib
FORCE = "--force" in sys.argv
UA = {"User-Agent": "FWhisperGUI-setup"}
PIP = [sys.executable, "-m", "pip", "install", "--upgrade", "--disable-pip-version-check", "--progress-bar", "off"]
CRISP_REPO, SPEECH_REPO, SPEECH_FALLBACK = "CrispStrobe/CrispASR", "nyosegawa/speech.cpp", "v0.20.0"  # Haas-JA v1.5 需要 0.20.0 以上

def say(t): print(t, flush=True)

def nvidia():
    if shutil.which("nvidia-smi"): return True
    return any(os.path.exists(p) for p in (r"C:\Windows\System32\nvidia-smi.exe",
                                           r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe"))

def fetch(url, dest=None, label=""):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        if dest is None: return r.read()
        total, done, last = int(r.headers.get("Content-Length") or 0), 0, 0
        with open(dest, "wb") as f:
            while True:
                b = r.read(1 << 20)
                if not b: break
                f.write(b); done += len(b)
                if time.time() - last > 2:
                    last = time.time()
                    say(f"   下載{label} {done / total * 100:.0f}%({done >> 20} / {total >> 20} MB)" if total
                        else f"   下載{label} {done >> 20} MB")
    return True

def pip_has(name):
    return subprocess.run([sys.executable, "-m", "pip", "show", name], capture_output=True).returncode == 0

def install_sep():
    gpu = nvidia()
    want, other = ("onnxruntime-gpu", "onnxruntime") if gpu else ("onnxruntime", "onnxruntime-gpu")
    say(f"── 人聲分離:安裝 {want}({'NVIDIA 顯示卡' if gpu else '沒有 NVIDIA 顯示卡,用 CPU'})")
    if pip_has(other):
        # 兩個版本同時安裝會互相覆蓋,先移除另一個
        subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", other])
    if subprocess.run(PIP + ["onnxruntime-gpu[cuda,cudnn]" if gpu else "onnxruntime"]).returncode != 0:
        say(f"✗ {want} 安裝失敗"); return 1
    say("── 人聲分離模型 Kim_Vocal_2(約 66MB)")
    if FORCE or not (os.path.isfile(SEP_MODEL) and os.path.getsize(SEP_MODEL) == SEP_SIZE):
        os.makedirs(SEP_DIR, exist_ok=True)
        tmp = SEP_MODEL + ".part"
        fetch(SEP_URL, tmp, " Kim_Vocal_2")
        os.replace(tmp, SEP_MODEL)
    else:
        say("   ✓ 模型已下載")
    try:
        s = Separator(lambda t: say("   " + t))
        s.separate(np.zeros(SR, np.float32))  # 試跑一次,確認能用
    except Exception as e:
        say(f"✗ 模型載入測試失敗:{e}"); return 1
    say(f"✓ 人聲分離可用({s.device})" + ("" if s.device == "GPU" or not gpu else ";GPU 載入失敗,改用 CPU(較慢)"))
    return 0

def install_crisp():
    say("── Cohere Transcribe 2:CrispASR 執行程式")
    vfile = os.path.join(CRISP_DIR, "live-caption-version.json")  # 與 live-caption 相同的版本紀錄
    kind = "cuda" if nvidia() else "vulkan"
    try:
        rel = json.loads(fetch(f"https://api.github.com/repos/{CRISP_REPO}/releases/latest"))
    except Exception as e:
        if crisp_exe():
            say(f"⚠ 查詢最新版失敗({e}),沿用已安裝的版本"); return 0
        say(f"✗ 查詢最新版失敗:{e}"); return 1
    tag = rel["tag_name"]
    try: cur = json.load(open(vfile, encoding="utf-8"))
    except Exception: cur = {}
    if crisp_exe() and cur.get("tag") == tag and kind in str(cur.get("kind")) and not FORCE:
        say(f"✓ CrispASR {tag}({kind})已是最新版"); return 0
    want = f"crispasr-windows-x86_64-{kind}.zip"
    assets = rel.get("assets", [])
    asset = next((a for a in assets if a["name"] == want), None) \
        or next((a for a in assets if a["name"] == "crispasr-windows-x86_64-cpu.zip"), None)
    if not asset:
        say(f"✗ {tag} 沒有 {want}"); return 1
    say(f"   下載 {asset['name']}({tag})")
    with tempfile.TemporaryDirectory() as tmp:
        zp = os.path.join(tmp, asset["name"])
        fetch(asset["browser_download_url"], zp)
        out = os.path.join(tmp, "x")
        zipfile.ZipFile(zp).extractall(out)
        root = next((d for d, _, fs in os.walk(out) if "crispasr.exe" in fs), None)
        if not root:
            say("✗ 壓縮檔裡沒有 crispasr.exe"); return 1
        if os.path.exists(CRISP_DIR):
            try: shutil.rmtree(CRISP_DIR)
            except OSError:
                say("✗ 舊版 CrispASR 正在執行(轉錄中或 live-caption 字幕服務使用中),請先停止後再安裝"); return 1
        shutil.move(root, CRISP_DIR)
    json.dump(dict(tag=tag, kind=asset["name"]), open(vfile, "w", encoding="utf-8"), ensure_ascii=False)
    say(f"✓ 已安裝 CrispASR {tag} 到 {CRISP_DIR}")
    say("   模型在第一次使用時自動下載,也可以按「下載模型」先下載")
    return 0

def fetch_gguf(name):
    c = COHERE[name]
    os.makedirs(GGUF_DIR, exist_ok=True)
    if os.path.exists(os.path.join(GGUF_DIR, c["file"])):
        say(f"✓ {name} 模型已下載"); return 0
    say(f"── 下載 {name} 模型({c['file']},{c['size']})")
    os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
    stop = threading.Event()
    def watch():
        while not stop.wait(3): say(f"   已下載 {_dirsize(GGUF_DIR) / 1024**2:.0f} MB / {c['size']}")
    threading.Thread(target=watch, daemon=True).start()
    try:
        from huggingface_hub import hf_hub_download
        hf_hub_download(c["repo"], c["file"], local_dir=GGUF_DIR)
    finally:
        stop.set()
    say(f"✓ {name} 模型下載完成"); return 0

def latest_speech_tag():
    try:
        return json.loads(fetch(f"https://api.github.com/repos/{SPEECH_REPO}/releases/latest"))["tag_name"]
    except Exception:
        try:  # API 被擋或超過次數限制時,改從 releases/latest 的轉址取得版本
            req = urllib.request.Request(f"https://github.com/{SPEECH_REPO}/releases/latest", headers=UA)
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.geturl().rstrip("/").rsplit("/", 1)[-1]
        except Exception:
            return SPEECH_FALLBACK  # 都失敗時使用已驗證可用的版本

def install_haas():
    """下載 speech.cpp Windows Vulkan 版(核對 SHA256SUMS),再預先下載 Haas-JA 模型"""
    say("── Haas-JA 日文辨識引擎(speech.cpp)")
    if os.name != "nt":
        say("✗ 只支援 Windows"); return 1
    if not os.path.exists(os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "vulkan-1.dll")):
        say("✗ 找不到 vulkan-1.dll:請先安裝 / 更新顯示卡驅動程式(NVIDIA / AMD / Intel)"); return 1
    exe = os.path.join(SPEECH_DIR, "speech.exe")
    tag = latest_speech_tag(); ver = tag.lstrip("v")
    cur = subprocess.run([exe, "--version"], capture_output=True, text=True).stdout.strip() if os.path.exists(exe) else ""
    if cur.startswith(f"speech.cpp {ver},") and not FORCE:
        say(f"✓ speech.cpp {ver} 已是最新版")
    else:
        archive = f"speech-{ver}-windows-x64-vulkan.zip"
        base = f"https://github.com/{SPEECH_REPO}/releases/download/{tag}"
        sums = fetch(base + "/SHA256SUMS").decode()
        expected = next((ln.split()[0].lower() for ln in sums.splitlines()
                         if len(ln.split()) == 2 and ln.split()[1].lstrip("*") == archive), None)
        if not expected:
            say(f"✗ SHA256SUMS 沒有 {archive}"); return 1
        with tempfile.TemporaryDirectory() as tmp:
            zp = os.path.join(tmp, archive)
            say(f"   下載 {archive}")
            fetch(f"{base}/{archive}", zp)
            h = hashlib.sha256()
            with open(zp, "rb") as f:
                for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
            if h.hexdigest() != expected:
                say("✗ 檔案雜湊不符,已取消安裝"); return 1
            out = os.path.join(tmp, "unpacked")
            zipfile.ZipFile(zp).extractall(out)
            if os.path.exists(SPEECH_DIR):
                try: shutil.rmtree(SPEECH_DIR)
                except OSError:
                    say("✗ speech.cpp 正在執行(轉錄中或 live-caption 字幕服務使用中),請先停止後再安裝"); return 1
            shutil.move(out, SPEECH_DIR)
        say(f"✓ 已安裝 speech.cpp {ver} 到 {SPEECH_DIR}")
    say(f"── 下載 Haas-JA 模型 {HAAS_MODEL}(約 680MB,已下載會略過)")
    p = subprocess.Popen([exe, "pull", HAAS_MODEL], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, encoding="utf-8", errors="replace")
    last = 0
    for line in p.stdout:
        if time.time() - last > 2 and line.strip():
            last = time.time(); say("   " + line.strip()[-100:])
    if p.wait() != 0:
        say("✗ 模型下載失敗,可稍後重新安裝;第一次使用時也會自動下載"); return 1
    say("✓ Haas-JA 安裝完成:模型選「haas-ja」即可使用")
    return 0

LLAMA_DIR = os.path.join(FW_DIR, "llama.cpp")  # 與 live-caption 共用

def install_llama():
    """下載官方 llama.cpp 的 Windows 版 llama-server:NVIDIA → CUDA 12.4 版(含 cudart),其他 → Vulkan 版,都沒有 → CPU 版"""
    say("── llama-server(本機 AI)")
    if os.name != "nt":
        say("✗ 只支援 Windows"); return 1
    kind = "cuda-12.4" if nvidia() else "vulkan" if os.path.exists(
        os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "vulkan-1.dll")) else "cpu"
    say(f"   查詢最新版本(顯示卡類型:{kind})...")
    pat = re.compile(rf"^llama-(b\d+)-bin-win-{re.escape(kind)}-x64\.zip$")
    tag = files = None
    for rel in json.loads(fetch("https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=15")):
        if rel.get("draft") or rel.get("prerelease"): continue
        assets = {a["name"]: a for a in rel.get("assets", [])}
        main = next((a for n, a in assets.items() if pat.match(n)), None)
        if not main: continue
        need = [main]
        if kind.startswith("cuda"):
            rt = assets.get(f"cudart-llama-bin-win-{kind}-x64.zip")
            if not rt: continue
            need.append(rt)
        tag = pat.match(main["name"]).group(1)
        files = [(a["name"], a["browser_download_url"], (a.get("digest") or "")[7:].lower() if (a.get("digest") or "").startswith("sha256:") else None) for a in need]
        break
    if not files:
        say(f"✗ 最近的版本裡找不到 Windows {kind} 版"); return 1
    vf = os.path.join(LLAMA_DIR, "live-caption-version.json")
    try: cur = json.load(open(vf, encoding="utf-8"))
    except Exception: cur = {}
    if os.path.isfile(os.path.join(LLAMA_DIR, "llama-server.exe")) and cur.get("tag") == tag and cur.get("kind") == kind and not FORCE:
        say(f"✓ llama-server 已是最新版 {tag}({kind})"); return 0
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "unpacked"); os.makedirs(out)
        for name, url, sha in files:
            zp = os.path.join(tmp, name)
            say(f"   下載 {name}")
            fetch(url, zp)
            if sha:
                h = hashlib.sha256()
                with open(zp, "rb") as f:
                    for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
                if h.hexdigest() != sha:
                    say(f"✗ {name} 雜湊不符,已取消安裝"); return 1
            zipfile.ZipFile(zp).extractall(out)
        root = next((d for d, _, fs in os.walk(out) if "llama-server.exe" in fs), None)
        if not root:
            say("✗ 壓縮檔裡沒有 llama-server.exe"); return 1
        if root != out:  # cudart 的 DLL 解壓在最外層,一起搬進 llama-server.exe 所在資料夾
            for n in os.listdir(out):
                q = os.path.join(out, n)
                if os.path.isfile(q) and not os.path.exists(os.path.join(root, n)): shutil.move(q, root)
        json.dump(dict(tag=tag, kind=kind, at=time.strftime("%Y-%m-%d %H:%M")),
                  open(os.path.join(root, "live-caption-version.json"), "w", encoding="utf-8"), ensure_ascii=False)
        # 先把舊版改名:被執行中的 llama-server 鎖住時會失敗,舊版完整保留
        old = None
        if os.path.exists(LLAMA_DIR):
            old = LLAMA_DIR + ".old-" + str(int(time.time()))
            try: os.rename(LLAMA_DIR, old)
            except OSError:
                say("✗ 舊版 llama-server 正在執行(本程式或 live-caption),請先關閉再更新"); return 1
        try:
            shutil.move(root, LLAMA_DIR)
        except Exception:
            shutil.rmtree(LLAMA_DIR, ignore_errors=True)
            if old: os.rename(old, LLAMA_DIR)
            raise
        if old: shutil.rmtree(old, ignore_errors=True)
    say(f"✓ 已安裝 llama-server {tag}({kind})到 {LLAMA_DIR}")
    say("   到「AI 設定」選「內建啟動」並指定 GGUF 模型檔即可使用")
    return 0

if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    try:
        rc = {"sep": install_sep, "cohere": install_crisp, "haas": install_haas, "llama": install_llama}[a[0]]() if a[0] != "cohere-model" \
            else fetch_gguf(a[1])
    except Exception as e:
        say(f"✗ 安裝失敗:{e}"); rc = 1
    sys.exit(rc)
'''
SETUP_CODE = EXT_CODE + SETUP_CODE

# 模型比較測試(移植自 live-caption 的 asr_bench.py):同一段聲音交給多個模型辨識,輸出可以邊聽邊比對的 HTML 報告
BENCH_PATH = os.path.join(APP_DIR, "bench.py")
BENCH_DIR = os.path.join(APP_DIR, "bench")
BENCH_CODE = r'''
import sys, base64, html, datetime, gc
cfg = json.load(open(sys.argv[1], encoding="utf-8"))
def emit(**k): print(json.dumps(k, ensure_ascii=False), flush=True)
def status(t): emit(type="status", text=t)
def log(t): emit(type="log", msg=t)
if os.name == "nt" and cfg.get("low_priority", True):
    try:
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)
    except Exception: pass
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
add_nvidia_dll_path()
status("載入 faster-whisper 函式庫中...")
from faster_whisper import WhisperModel
from faster_whisper.utils import download_model
MODEL_REPOS = {"kotoba-whisper-v2.0": "kotoba-tech/kotoba-whisper-v2.0-faster"}
MODEL_REPOS.update(globals().get("EXTRA_WHISPER") or {})  # 線上清單 / 自訂模型的 Whisper 模型
LANG = cfg.get("language")

def pick_chunks(audio, n, quiet_n):
    # 有人聲:語音偵測的段落(最長 12 秒,跟轉錄時外部引擎的切法相同),平均取 n 段
    chunks = [c for c in speech_chunks(audio) if c[1] - c[0] >= SR]
    if len(chunks) > n:
        idx = np.linspace(0, len(chunks) - 1, n).round().astype(int)
        chunks = [chunks[i] for i in sorted(set(idx))]
    speech = [["人聲", s, e] for s, e in chunks]
    # 沒人聲但有聲音(音樂、音效):5 秒視窗裡人聲 < 5%、音量夠大,測試會不會無中生有
    mask = np.zeros(len(audio), dtype=bool)
    for s, e in speech_chunks(audio): mask[s:e] = True
    w, quiet = SR * 5, []
    cands = [i for i in range(0, len(audio) - w, w) if mask[i:i + w].mean() < 0.05 and rms(audio[i:i + w]) > 0.01]
    if cands and quiet_n:
        for i in np.linspace(0, len(cands) - 1, min(quiet_n, len(cands))).round().astype(int):
            quiet.append(["無人聲", cands[i], cands[i] + w])
    return speech + quiet

def gpu_used_mb():
    smi = shutil.which("nvidia-smi") or r"C:\Windows\System32\nvidia-smi.exe"
    try:
        r = subprocess.run([smi, "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=10, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return int(r.stdout.strip().splitlines()[0])
    except Exception:
        return None

def load_whisper(name):
    target = os.path.join(cfg["model_dir"], name)
    if not os.path.exists(os.path.join(target, ".complete")):
        status(f"首次使用 {name},下載模型中(只需一次)...")
        download_model(MODEL_REPOS.get(name, name), output_dir=target)
        open(os.path.join(target, ".complete"), "w").close()
    dev, ct = cfg["device"], cfg["compute_type"]
    try:
        m = WhisperModel(target, device=dev, compute_type=ct)
        if dev != "cpu":
            list(m.transcribe(np.zeros(SR, np.float32), language="en", beam_size=1, without_timestamps=True)[0])
    except Exception as e:
        if dev == "cpu": raise
        log(f"   GPU 載入失敗({e}),改用 CPU int8")
        dev, ct = "cpu", "int8"
        m = WhisperModel(target, device="cpu", compute_type="int8")
    return m, dev, ct

def run_whisper(m, a):
    gen, info = m.transcribe(a, language=LANG, beam_size=5, vad_filter=False, condition_on_previous_text=False,
                             without_timestamps=True, temperature=[0.0, 0.2, 0.4])
    return "".join(s.text for s in gen).strip(), LANG or info.language

cc = {}
def to_trad(text, lang):
    if not cfg.get("trad") or lang not in ("zh", "yue"): return text
    try:
        if not cc:
            from opencc import OpenCC
            cc.update(zh=OpenCC("s2twp"), yue=OpenCC("s2hk"))
        return cc[lang].convert(text)
    except Exception:
        return text

def main():
    src = os.path.basename(cfg["file"])
    st, en = cfg.get("start") or 0.0, cfg.get("end")
    status(f"解碼 {src} 中...")
    audio = decode_range(cfg["file"], st, en)
    if not len(audio): raise RuntimeError("讀不到聲音")
    if cfg.get("level"):
        audio, g = level_audio(audio)
        log(f"辨識用自動增益:平均放大 {g:.1f} 倍")
    status("挑選測試片段中...")
    clips = pick_chunks(audio, cfg.get("n", 20), cfg.get("quiet_n", 5))
    if not clips: raise RuntimeError("找不到可以測試的片段(整段都沒有聲音?)")
    pcm = [audio[s:e] for _, s, e in clips]
    mode = cfg.get("sep", "off")
    if mode != "off":
        ok, why = sep_available()
        if not ok:
            log(f"人聲分離無法使用:{why}")
        else:
            status("人聲分離中...")
            sp, k = Separator(log), 0
            for i, a in enumerate(pcm):
                v = sp.separate(a)
                if mode == "on" or acc_ratio(a, v) >= 0.35:
                    pcm[i] = v; clips[i][0] += "(已分離)"; k += 1
            log(f"人聲分離:{k}/{len(pcm)} 段分離")
    total_sec = sum(len(a) for c, a in zip(clips, pcm) if c[0].startswith("人聲")) / SR
    log(f"共 {len(clips)} 段(人聲 {total_sec:.0f} 秒),測試模型:{', '.join(cfg['models'])}")
    results, stats = {}, {}
    steps, done = len(cfg["models"]) * len(clips), 0
    for name in cfg["models"]:
        log(f"=== {name} ===")
        gc.collect(); time.sleep(1.5)  # 等驅動回收上一個模型的顯示卡記憶體,才量得準
        base = gpu_used_mb()
        t0 = time.time()
        status(f"載入 {name} 中...")
        try:
            if name in EXT_MODELS:
                obj = ExtBackend(name, cfg.get("ext_device", "auto"), max(4, (os.cpu_count() or 4) // 2),
                                 cfg.get("low_priority", True), notify=status)
                dev, ct = obj.dev, "gguf" if name not in SPEECH else "speech.cpp"
            else:
                obj, dev, ct = load_whisper(name)
        except Exception as e:
            log(f"   載入失敗:{e}")
            stats[name] = dict(error=str(e)); done += len(clips)
            continue
        load_s = time.time() - t0
        used = gpu_used_mb()
        vram = (used - base) if base is not None and used is not None else None
        res, infer_s = [], 0.0
        for i, ((kind, s, e), a) in enumerate(zip(clips, pcm)):
            status(f"{name}:{i + 1}/{len(clips)}")
            t = time.time()
            try:
                text, lg = obj.transcribe(a, LANG, None) if name in EXT_MODELS else run_whisper(obj, a)
                text = to_trad(text, lg)
            except Exception as ex:
                text = f"[錯誤] {ex}"
            dt = time.time() - t
            if kind.startswith("人聲"): infer_s += dt
            garbage = bool(text) and bool(is_garbage(text, len(a) / SR))
            res.append((text, dt, garbage))
            done += 1
            emit(type="progress", value=done / steps, name=name, label="比較測試")
        quiet_hits = sum(1 for (kind, s, e), (t, dt, g) in zip(clips, res) if kind.startswith("無人聲") and t and not g)
        results[name] = res
        stats[name] = dict(load=load_s, infer=infer_s, rtf=total_sec / infer_s if infer_s else 0, vram=vram,
                           quiet=quiet_hits, quiet_n=sum(1 for c in clips if c[0].startswith("無人聲")), ct=ct, dev=dev)
        log(f"   載入 {load_s:.1f} 秒,辨識 {infer_s:.1f} 秒(比即時快 {stats[name]['rtf']:.1f} 倍)")
        if name in EXT_MODELS: obj.close()
        del obj
    path = write_report(src, st, clips, pcm, results, stats)
    emit(type="report", path=path)

def write_report(src, st, clips, pcm, results, stats):
    models = cfg["models"]
    os.makedirs(cfg["out_dir"], exist_ok=True)
    path = os.path.join(cfg["out_dir"], datetime.datetime.now().strftime("report-%Y%m%d-%H%M%S.html"))
    e = html.escape
    rows = []
    for i, ((kind, s, _), a) in enumerate(zip(clips, pcm)):
        cells = []
        for m in models:
            if m not in results:
                cells.append("<td class=err>—</td>"); continue
            t, dt, g = results[m][i]
            cls = "g" if g else ("q" if kind.startswith("無人聲") and t else "")
            cells.append(f"<td class='{cls}'>{e(t) or '<i>(無輸出)</i>'}<div class=ms>{dt * 1000:.0f} ms</div></td>")
        at = st + s / SR
        rows.append(f"<tr class='{'quiet' if kind.startswith('無人聲') else ''}'><td class=src>{i + 1}. {e(kind)}<br>"
                    f"<small>@{int(at // 3600)}:{int(at % 3600 // 60):02d}:{at % 60:04.1f}</small><br>"
                    f"<audio controls preload=none src='data:audio/wav;base64,{base64.b64encode(wav_bytes(a)).decode()}'></audio></td>"
                    f"{''.join(cells)}</tr>")
    head = "".join(f"<th>{e(m)}</th>" for m in models)
    summ = []
    for m in models:
        s = stats.get(m, {})
        if "error" in s:
            summ.append(f"<tr><td>{e(m)}</td><td colspan=6 class=err>載入失敗:{e(s['error'])}</td></tr>"); continue
        summ.append(f"<tr><td>{e(m)}</td><td>{e(str(s['dev']))} / {e(str(s['ct']))}</td><td>{s['load']:.1f} 秒</td>"
                    f"<td>{s['infer']:.1f} 秒</td><td>{s['rtf']:.1f} 倍</td>"
                    f"<td>{'' if s['vram'] is None else str(s['vram']) + ' MB'}</td><td>{s['quiet']} / {s['quiet_n']}</td></tr>")
    opts = []
    if cfg.get("sep", "off") != "off": opts.append("人聲分離:" + ("全部" if cfg["sep"] == "on" else "自動"))
    if cfg.get("level"): opts.append("自動增益")
    doc = f"""<!doctype html><meta charset=utf-8><title>辨識模型比較 {e(src)}</title>
<style>body{{font:14px/1.5 system-ui,'Microsoft JhengHei';margin:16px;background:#1e1e1e;color:#ddd}}
table{{border-collapse:collapse;width:100%;margin-bottom:12px}}td,th{{border:1px solid #444;padding:6px;vertical-align:top}}
th{{background:#2a2a2a;position:sticky;top:0}}.src{{width:260px}}audio{{width:250px;height:32px}}
.ms{{color:#888;font-size:12px}}.g{{color:#888;text-decoration:line-through}}.q{{background:#4a2a2a}}
tr.quiet td.src{{background:#2a2a3a}}.err{{color:#e57373}}small{{color:#999}}</style>
<h2>辨識模型比較:{e(src)}</h2>
<p>語言:{e(LANG or '自動')} · {datetime.datetime.now():%Y-%m-%d %H:%M}{(' · ' + '、'.join(opts)) if opts else ''}</p>
<table><tr><th>模型</th><th>裝置 / 精度</th><th>載入時間</th><th>辨識總時間(人聲段)</th><th>比即時快</th><th>顯示卡記憶體增加</th><th>無人聲段有輸出</th></tr>{''.join(summ)}</table>
<p><small>刪除線 = 「過濾辨識幻覺」會丟掉的輸出;紅底 = 判斷沒有人聲卻輸出文字(也可能是歌聲或悄悄話,請播放確認)。
不套用修正字典與熱詞,比較模型本身。顯示卡記憶體是載入前後整張卡的差值,同時開著的其他程式會影響數字。</small></p>
<table><tr><th>片段</th>{head}</tr>{''.join(rows)}</table>"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(doc)
    return path

try:
    main()
except Exception as ex:
    log(f"比較測試失敗:{ex}")
    sys.exit(1)
'''
BENCH_CODE = RESEG_CODE + GARBAGE_CODE + EXT_CODE + BENCH_CODE


def clean_env():
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("_PYI") and k not in ("PYTHONHOME", "PYTHONPATH", "_MEIPASS2",
                                                     "TCL_LIBRARY", "TK_LIBRARY")}
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _py_ok(cmd):
    try:
        r = subprocess.run(cmd + ["-c", "import sys,venv,ensurepip;print(sys.executable);"
                                        "sys.exit(0 if sys.version_info>=(3,9) else 1)"],
                           capture_output=True, text=True, timeout=30, env=clean_env(),
                           creationflags=NOWIN)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip().splitlines()[-1]
    except Exception:
        pass
    return None


def find_python():
    # 打包成 exe 後 sys.executable 指向 exe 本身,必須另外尋找系統 Python
    if not getattr(sys, "frozen", False):
        return sys.executable
    for cmd in (["py", "-3"], ["python"]):
        p = _py_ok(cmd)
        if p: return p
    pats = [os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Python", "Python3*", "python.exe"),
            r"C:\Program Files\Python3*\python.exe", r"C:\Python3*\python.exe"]
    for pat in pats:
        for c in sorted(glob.glob(pat), reverse=True):
            p = _py_ok([c])
            if p: return p
    return None


def find_nvidia_smi():
    p = shutil.which("nvidia-smi")
    if p: return p
    for c in (r"C:\Windows\System32\nvidia-smi.exe",
              r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe"):
        if os.path.exists(c): return c
    return None


def get_ram_gb():
    class MS(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]
    try:
        m = MS(); m.dwLength = ctypes.sizeof(MS)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return m.ullTotalPhys / 1024**3
    except Exception:
        return 0.0


def detect_hw():
    hw = {"gpu": None, "vram": 0.0, "driver": "", "cuda_ver": "", "ram": get_ram_gb(),
          "cores": os.cpu_count() or 1}
    smi = find_nvidia_smi()
    if smi:
        try:
            out = subprocess.run([smi, "--query-gpu=name,memory.total,driver_version",
                                  "--format=csv,noheader,nounits"], capture_output=True,
                                 text=True, timeout=15, creationflags=NOWIN).stdout.strip()
            best = None
            for line in out.splitlines():
                name, mem, drv = [x.strip() for x in line.split(",")]
                if best is None or float(mem) > best[1]:
                    best = (name, float(mem), drv)
            if best:
                hw["gpu"], hw["vram"], hw["driver"] = best[0], best[1] / 1024, best[2]
            full = subprocess.run([smi], capture_output=True, text=True, timeout=15,
                                  creationflags=NOWIN).stdout
            if "CUDA Version:" in full:
                hw["cuda_ver"] = full.split("CUDA Version:")[1].split()[0]
        except Exception:
            pass
    return hw


def recommend(hw):
    if hw["gpu"]:
        v = hw["vram"]
        if v >= 10: return "large-v3", "cuda", "float16", 8
        if v >= 6:  return "large-v3-turbo", "cuda", "float16", 4
        if v >= 4:  return "large-v3-turbo", "cuda", "int8_float16", 2
        return "small", "cuda", "int8_float16", 1
    if hw["ram"] >= 16 and hw["cores"] >= 8: return "small", "cpu", "int8", 1
    return "base", "cpu", "int8", 1


def assign_bases(files, out_dir):
    # 決定每個檔案的輸出路徑(不含副檔名),避免同名不同副檔名或不同子資料夾互相覆蓋
    key = lambda p: os.path.normcase(os.path.abspath(p))
    d_of = lambda p: out_dir or os.path.dirname(p)
    stem = lambda p: os.path.splitext(os.path.basename(p))[0]
    cnt_stem, cnt_full = {}, {}
    for p in files:
        k1 = key(os.path.join(d_of(p), stem(p))); cnt_stem[k1] = cnt_stem.get(k1, 0) + 1
        k2 = key(os.path.join(d_of(p), os.path.basename(p))); cnt_full[k2] = cnt_full.get(k2, 0) + 1
    bases, used, renamed = [], set(), []
    for p in files:
        d, name = d_of(p), stem(p)
        if cnt_stem[key(os.path.join(d, name))] > 1:
            name = os.path.basename(p)  # a.mp4 → a.mp4.srt
            if cnt_full[key(os.path.join(d, name))] > 1:
                name = os.path.basename(os.path.dirname(p)) + "_" + name
        b, i = os.path.join(d, name), 2
        while key(b) in used:
            b = os.path.join(d, f"{name}_{i}"); i += 1
        used.add(key(b)); bases.append(b)
        if name != stem(p): renamed.append((p, b))
    return bases, renamed


TS_RE = re.compile(r"(\d+):(\d\d):(\d\d)[,.](\d{1,3})")
TXT_TS_RE = re.compile(r"^(\[\d\d:\d\d:\d\d\] )(.*)$")


def parse_ts(s):
    h, m, sec, ms = TS_RE.match(s.strip()).groups()
    return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms.ljust(3, "0")) / 1000


def fmt_ts(t, sep=","):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02}{sep}{ms:03}"


def parse_srt(path):
    segs = []
    with open(path, encoding="utf-8-sig") as f:
        blocks = re.split(r"\n\s*\n", f.read().replace("\r\n", "\n").strip())
    for b in blocks:
        lines = b.split("\n")
        i = next((k for k, x in enumerate(lines) if "-->" in x), None)
        if i is None: continue
        a, z = lines[i].split("-->")
        try:
            segs.append({"start": parse_ts(a), "end": parse_ts(z.split()[0]),
                         "text": "\n".join(lines[i + 1:]).strip()})
        except Exception:
            continue
    return segs


def write_text(path, text):
    # 原子寫入(不再保留 .bak;校對視窗用 Ctrl+Z 復原,批次操作用「復原上次批次操作」)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(path + ".tmp", path)


def srt_text(segs):
    return "".join(f"{i}\n{fmt_ts(s['start'])} --> {fmt_ts(s['end'])}\n{s['text']}\n\n"
                   for i, s in enumerate(segs, 1))


def sub_base(path):
    # 字幕檔路徑 → 輸出 base(去掉 .srt / .ts.txt 等)
    low = path.lower()
    for ext in (".ts.txt", ".partial.srt", ".srt", ".vtt", ".txt", ".json"):
        if low.endswith(ext): return path[:-len(ext)]
    return os.path.splitext(path)[0]


def sub_family(srt_path):
    # 一份字幕連同會被同步更新的同名檔案
    b = sub_base(srt_path)
    return [srt_path] + [b + e for e in (".txt", ".ts.txt", ".vtt", ".json") if os.path.exists(b + e)]


UNDO_DIR = os.path.join(APP_DIR, "undo")  # 批次操作的暫存備份,程式關閉時清除


def ime_composing():
    """Windows 輸入法是否正在組字(文字底下有虛線、尚未送出)"""
    try:
        u, imm = ctypes.windll.user32, ctypes.windll.imm32
        u.GetFocus.restype = ctypes.c_void_p
        imm.ImmGetContext.argtypes = [ctypes.c_void_p]; imm.ImmGetContext.restype = ctypes.c_void_p
        imm.ImmGetCompositionStringW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
        imm.ImmGetCompositionStringW.restype = ctypes.c_long
        imm.ImmReleaseContext.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        h = u.GetFocus()
        c = imm.ImmGetContext(h)
        if not c: return False
        try:
            return imm.ImmGetCompositionStringW(c, 0x0008, None, 0) > 0  # GCS_COMPSTR
        finally:
            imm.ImmReleaseContext(h, c)
    except Exception:
        return False


def bind_key(widget, seq, callback, wait_commit=True):
    """綁定 Enter/方向鍵等快捷鍵,但避開輸入法:
    組字中(選字、按 Enter 確認)時不觸發;Enter 會稍等一下,若輸入法剛送出文字就只當作選字"""
    def handler(e):
        if getattr(e, "keycode", 0) == 229 or ime_composing():  # 229 = VK_PROCESSKEY,按鍵由輸入法處理
            return
        if not wait_commit:
            callback(); return "break"
        before = widget.get()
        def later():
            try:
                if widget.get() != before: return  # 輸入法剛把選好的字送進來 → 這次 Enter 只是確認選字
            except tk.TclError:
                return
            callback()
        widget.after(60, later)
        return "break"
    widget.bind(seq, handler)


def fix_file(path, rules):
    """把字典套用到既有字幕檔,回傳修改的段數;只改文字,不動編號與時間軸"""
    low = path.lower()
    if low.endswith(".json"):
        d = json.load(open(path, encoding="utf-8-sig"))
        n = 0
        for s in d.get("segments", []):
            t = apply_dict(s["text"], rules)
            if t != s["text"]: s["text"] = t; n += 1
        if n: write_text(path, json_text({k: v for k, v in d.items() if k != "segments"}, d["segments"]))
        return n
    lines = open(path, encoding="utf-8-sig").read().replace("\r\n", "\n").split("\n")
    n = 0
    for i, ln in enumerate(lines):
        if not ln.strip() or "-->" in ln or ln.strip().isdigit() or ln.startswith("WEBVTT"):
            continue
        m = TXT_TS_RE.match(ln)
        head, body = (m.group(1), m.group(2)) if m else ("", ln)
        t = apply_dict(body, rules)
        if t != body: lines[i] = head + t; n += 1
    if n: write_text(path, "\n".join(lines))
    return n


def sync_siblings(srt_path, segs):
    """校對存檔後,同步更新同名的 TXT / TXT+時間戳 / VTT / JSON,以及標註說話者的 .spk.srt"""
    base, done = sub_base(srt_path), []
    if os.path.exists(base + ".spk.srt"): done += write_spk_files(srt_path, segs, spk_bi_on())
    p = base + ".txt"
    if os.path.exists(p):
        write_text(p, "\n".join(flat(s["text"]) for s in segs)); done.append(p)
    p = base + ".ts.txt"
    if os.path.exists(p):
        write_text(p, "\n".join(f"[{fmt_ts(s['start'])[:8]}] {flat(s['text'])}" for s in segs)); done.append(p)
    p = base + ".vtt"
    if os.path.exists(p):
        write_text(p, "WEBVTT\n\n" + "".join(f"{fmt_ts(s['start'], '.')} --> {fmt_ts(s['end'], '.')}\n{s['text']}\n\n"
                                            for s in segs)); done.append(p)
    p = base + ".json"
    if os.path.exists(p):
        try:
            d = json.load(open(p, encoding="utf-8-sig"))
            if not any(s.get("words") for s in segs):
                attach_words(segs, p)  # 保留原本的逐字時間,之後仍可重新斷句
            out = [dict(start=s["start"], end=s["end"], text=s["text"], **({"words": s["words"]} if s.get("words") else {}))
                   for s in segs]
            write_text(p, json_text({k: v for k, v in d.items() if k != "segments"}, out)); done.append(p)
        except Exception:
            pass
    return done


def attach_words(segs, json_path):
    """從同名 JSON 取出逐字時間,依時間分配到每一段;沒有逐字資料時回傳 False"""
    try:
        d = json.load(open(json_path, encoding="utf-8-sig"))
    except Exception:
        return False
    pool = sorted((w for s in d.get("segments", []) for w in (s.get("words") or [])), key=lambda w: w[0])
    if not pool: return False
    i = 0
    for s in sorted(segs, key=lambda x: x["start"]):
        # 以字的中點落在哪一段為準;兩邊都是依時間排序,一次掃描即可
        while i < len(pool) and (pool[i][0] + pool[i][1]) / 2 < s["start"] - 0.05: i += 1
        j = i
        while j < len(pool) and (pool[j][0] + pool[j][1]) / 2 <= s["end"] + 0.05: j += 1
        s["words"], i = pool[i:j], j
    return True


def reseg_file(srt_path, maxw, maxdur, two):
    """對既有 SRT 重新斷句(有同名 JSON 逐字時間時更精準),回傳 (原段數, 新段數, 是否用了逐字時間)"""
    segs = parse_srt(srt_path)
    exact = attach_words(segs, sub_base(srt_path) + ".json")
    new = resegment(segs, maxw, maxdur, two)
    write_text(srt_path, srt_text(new))
    sync_siblings(srt_path, new)
    return len(segs), len(new), exact


def find_media(srt_path):
    base = sub_base(srt_path)
    if os.path.splitext(base)[1].lower() in MEDIA_EXT and os.path.exists(base):
        return base  # 檔名衝突時的 a.mp4.srt
    for e in MEDIA_EXT:
        for c in (base + e, base + e.upper()):
            if os.path.exists(c): return c
    return None


# ---------- 螢幕縮放 / 視窗大小 ----------
# Windows 顯示縮放(125%、150%...)時字會變大,但程式裡寫死的像素尺寸不會跟著變,
# 會造成內容被切掉;所有像素尺寸都經過 px() 換算,視窗大小也會限制在螢幕可用範圍內
SC = 1.0  # 縮放倍率(96 DPI = 1.0),App 啟動時依實際螢幕設定


def set_dpi_aware():
    # 讓 Windows 回報真實 DPI(否則系統會把整個視窗放大成模糊的影像,且視窗可能超出螢幕)
    try: ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try: ctypes.windll.user32.SetProcessDPIAware()
        except Exception: pass


def px(n):
    return int(round(n * SC))


def work_area(win):
    """螢幕可用範圍(扣掉工作列),回傳 (x, y, 寬, 高)"""
    try:
        class RECT(ctypes.Structure):
            _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long), ("r", ctypes.c_long), ("b", ctypes.c_long)]
        r = RECT()
        if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(r), 0):  # SPI_GETWORKAREA
            return r.l, r.t, r.r - r.l, r.b - r.t
    except Exception:
        pass
    return 0, 0, win.winfo_screenwidth(), win.winfo_screenheight() - px(48)


def fit_window(win, w, h, parent=None, min_w=0, min_h=0):
    """設定視窗大小:依縮放倍率放大、至少容納內容的寬度、不超過螢幕可用範圍,並確保整個視窗在螢幕內"""
    win.update_idletasks()
    ax, ay, aw, ah = work_area(win)
    frame = px(40)  # 標題列與邊框的預留空間
    if min_w or min_h:  # 最小尺寸也不能超過螢幕,否則小螢幕上視窗會被撐出畫面
        win.minsize(min(px(min_w), aw - px(16)), min(px(min_h), ah - frame))
    w = min(max(px(w), win.winfo_reqwidth()), aw - px(16))
    h = min(px(h), ah - frame)
    if parent is not None:
        x, y = parent.winfo_rootx() + px(30), parent.winfo_rooty() + px(10)
    else:
        x, y = ax + (aw - w) // 2, ay + max((ah - frame - h) // 3, 0)
    x = min(max(x, ax), ax + aw - w - px(16))
    y = min(max(y, ay), ay + ah - h - frame)
    win.geometry(f"{w}x{h}+{max(x, ax)}+{max(y, ay)}")


class ScrollBody(ttk.Frame):
    """主視窗內容的容器:視窗比內容矮時(小螢幕、高縮放)自動出現垂直捲軸,夠高時內容照常撐滿"""

    def __init__(self, master):
        outer = ttk.Frame(master); outer.pack(fill="both", expand=True)
        bg = ttk.Style().lookup("TFrame", "background") or master.cget("background")
        self.canvas = tk.Canvas(outer, highlightthickness=0, borderwidth=0, background=bg)
        self.vsb = ttk.Scrollbar(outer, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        super().__init__(self.canvas)
        self.item = self.canvas.create_window(0, 0, window=self, anchor="nw")
        self.shown = False
        self.canvas.bind("<Configure>", self.fit)
        self.bind("<Configure>", self.fit)
        master.bind_all("<MouseWheel>", self.wheel, add="+")

    def fit(self, _=None):
        cw, ch, need = self.canvas.winfo_width(), self.canvas.winfo_height(), self.winfo_reqheight()
        if int(self.canvas.cget("width")) != self.winfo_reqwidth():
            self.canvas.configure(width=self.winfo_reqwidth())  # 讓視窗知道內容需要多寬
        if cw <= 1: return
        self.canvas.itemconfigure(self.item, width=cw, height=max(ch, need))
        self.canvas.configure(scrollregion=(0, 0, cw, max(ch, need)))
        want = need > ch + 2
        if want and not self.shown:
            self.vsb.pack(side="right", fill="y"); self.shown = True
        elif not want and self.shown:
            self.vsb.pack_forget(); self.shown = False; self.canvas.yview_moveto(0)

    def wheel(self, e):
        # 只在主視窗、且游標不在本身可捲動的元件上時捲動整個頁面
        try:
            w = e.widget
            if not self.shown or w.winfo_toplevel() is not self.winfo_toplevel(): return
            if w.winfo_class() in ("Listbox", "Text", "Treeview", "TCombobox", "TSpinbox"): return
            self.canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")
        except Exception:
            pass


# ---------- 輸入法送出的字元修正 ----------
# Tk 在 Windows 的問題:輸入法送出的半形符號/英文,字碼剛好等於特殊按鍵的代碼時會被當成那個按鍵,
# 例如「.」= Delete(字打不出來,還會刪掉游標後的字)、「(」= ↓、「&」= ↑、「-」= Insert、
# 小寫 p~z = F1~F11。在所有輸入欄位最前面攔截這種事件,直接把字插入
IME_TAG = "ImeCharFix"
NAV_KEYS = {"Prior", "Next", "End", "Home", "Left", "Up", "Right", "Down", "Select", "Print", "Execute",
            "Snapshot", "Insert", "Delete", "Help", "Win_L", "Win_R", "App"}
KEYLOG = os.path.join(APP_DIR, "keylog.on")  # 除錯用:這個檔案存在時,把輸入欄位收到的按鍵記錄到 keylog.txt


def ime_char_fix(e):
    ch = e.char
    if os.path.exists(KEYLOG):
        try:
            with open(os.path.join(APP_DIR, "keylog.txt"), "a", encoding="utf-8") as f:
                f.write(f"keysym={e.keysym} keycode={e.keycode} char={ch!r} send_event={getattr(e, 'send_event', None)} "
                        f"state={e.state} composing={ime_composing()}\n")
        except Exception:
            pass
    if len(ch) == 1 and ch.isprintable() and (e.keysym in NAV_KEYS or re.fullmatch(r"F\d+", e.keysym)):
        w = e.widget
        try:
            if str(w.cget("state")) in ("readonly", "disabled"): return "break"
            if w.winfo_class() == "Text":  # 多行文字框(字典純文字模式)
                if w.tag_ranges("sel"): w.delete("sel.first", "sel.last")
                w.insert("insert", ch); w.see("insert")
                w.event_generate("<<Modified>>")
                return "break"
            if w.selection_present(): w.delete("sel.first", "sel.last")
            w.insert("insert", ch)
            for proc in ("ttk::entry::See", "tk::EntrySeeInsert"):  # 讓游標保持在可見範圍(ttk / tk 各自的內建程序)
                try: w.tk.call(proc, w._w, *(["insert"] if proc.startswith("ttk") else [])); break
                except tk.TclError: pass
        except Exception:
            pass
        return "break"


def install_ime_fix(top):
    """替 top 底下所有文字輸入欄位加上輸入法字元修正"""
    top.bind_class(IME_TAG, "<KeyPress>", ime_char_fix)
    stack = [top]
    while stack:
        w = stack.pop()
        if isinstance(w, tk.Toplevel) and w is not top: continue  # 其他視窗各自安裝
        stack += w.winfo_children()
        if w.winfo_class() in ("TEntry", "Entry", "TSpinbox", "Spinbox", "TCombobox", "Text") and IME_TAG not in w.bindtags():
            w.bindtags((IME_TAG,) + w.bindtags())


class Tip:
    def __init__(self, widget, text):
        self.w, self.text, self.tw = widget, text, None
        widget.bind("<Enter>", self.show, add="+")
        widget.bind("<Leave>", self.hide, add="+")
        widget.bind("<ButtonPress>", self.hide, add="+")

    def show(self, _=None):
        if self.tw: return
        x = self.w.winfo_rootx() + px(16)
        y = self.w.winfo_rooty() + self.w.winfo_height() + px(4)
        self.tw = tk.Toplevel(self.w)
        self.tw.wm_overrideredirect(True)
        tk.Label(self.tw, text=self.text, justify="left", background="#ffffe0", relief="solid",
                 borderwidth=1, wraplength=px(400), padx=8, pady=5).pack()
        # 提示框不超出螢幕右邊與下緣
        self.tw.update_idletasks()
        ax, ay, aw, ah = work_area(self.w)
        x = max(min(x, ax + aw - self.tw.winfo_reqwidth() - px(4)), ax)
        if y + self.tw.winfo_reqheight() > ay + ah:
            y = self.w.winfo_rooty() - self.tw.winfo_reqheight() - px(4)
        self.tw.wm_geometry(f"+{x}+{y}")

    def hide(self, _=None):
        if self.tw:
            self.tw.destroy(); self.tw = None


def help_icon(parent, text):
    lb = tk.Label(parent, text="?", fg="white", bg="#4a90d9", font=("Segoe UI", 8, "bold"),
                  width=2, cursor="question_arrow")
    Tip(lb, text)
    return lb


def cell(parent, r, c, make, tip=None, colspan=1):
    fr = ttk.Frame(parent)
    fr.grid(row=r, column=c, columnspan=colspan, sticky="w", padx=4, pady=1)
    w = make(fr); w.pack(side="left")
    if tip: help_icon(fr, tip).pack(side="left", padx=3)
    return w


def diff_pair(old, new):
    """找出修改前後不同的片段,至少保留 2 個字的前後文,避免單字替換誤傷"""
    ops = [o for o in difflib.SequenceMatcher(None, old, new).get_opcodes() if o[0] != "equal"]
    if not ops: return "", ""
    i1, i2, j1, j2 = ops[0][1], ops[-1][2], ops[0][3], ops[-1][4]
    while i2 - i1 < 2 and (i1 > 0 or i2 < len(old)):
        if i1 > 0: i1 -= 1; j1 -= 1
        else: i2 += 1; j2 += 1
    return old[i1:i2], new[j1:j2]


NL = "⏎"  # 多行字幕在單行編輯框中的換行符號
MARK_DONE, MARK_PART = "#2e7d32", "#b36b00"  # 檔案清單:已有字幕 / 只有部分字幕


def enable_drop(widget, callback):
    """把 widget 設為檔案拖放目標,callback 收到路徑清單;tkinterdnd2 不可用時略過"""
    if not DND_OK: return False
    try:
        widget.drop_target_register(DND_FILES)
        def on_drop(e):
            try: callback([p for p in widget.tk.splitlist(e.data) if p])
            except Exception as ex: messagebox.showerror("錯誤", f"拖曳處理失敗: {ex}")
            return e.action
        widget.dnd_bind("<<Drop>>", on_drop)
        return True
    except Exception:
        return False


# ---------- 字典規則(表格編輯器用) ----------
# 一條規則 = dict(kind=替換/正規式/熱詞/無效, wrong=錯誤寫法, right=正確寫法, hot=同時為熱詞, note=備註)
KINDS = ("替換", "正規式", "熱詞")


def make_row(kind="替換", wrong="", right="", hot=False, note=""):
    return dict(kind=kind, wrong=wrong, right=right, hot=hot, note=note)


def row_key(r):
    return (r["kind"], r["wrong"], r["right"])


def parse_rows(text):
    """字典文字 → 規則清單;規則上一行緊接的 # 註解當作備註"""
    rows, note = [], []
    for ln in text.splitlines():
        s = ln.strip()
        if not s:
            note = []; continue
        if s.startswith("#"):
            note.append(s[1:].strip()); continue
        nt = " / ".join(note); note = []
        if s.startswith("+"):
            w = s[1:].strip()
            if not w: continue
            prev = rows[-1] if rows else None
            if prev and prev["kind"] == "替換" and prev["right"] == w and not prev["hot"] and not nt:
                prev["hot"] = True  # 緊接在替換規則後的同名熱詞 → 視為該規則的熱詞勾選
            else:
                rows.append(make_row("熱詞", "", w, True, nt))
        elif "=>" in s:
            a, b = (x.strip() for x in s.split("=>", 1))
            if a.startswith("re:"): rows.append(make_row("正規式", a[3:], b, False, nt))
            else: rows.append(make_row("替換", a, b, False, nt))
        else:
            rows.append(make_row("無效", s, "", False, nt))
    return rows


def row_lines(r):
    out = [f"# {r['note']}"] if r["note"] else []
    k = r["kind"]
    if k == "替換":
        out.append(f"{r['wrong']} => {r['right']}")
        if r["hot"] and r["right"]: out.append(f"+{r['right']}")
    elif k == "正規式":
        out.append(f"re:{r['wrong']} => {r['right']}")
    elif k == "熱詞":
        out.append(f"+{r['right']}")
    else:
        out += [f"# 無效: {r['wrong']}", ""]  # 保留原文但不生效;空行避免被當成下一條的備註
    return out


def rows_to_text(rows):
    lines = [DICT_TEMPLATE.rstrip("\n"), ""]
    for r in rows: lines += row_lines(r)
    return "\n".join(lines).rstrip("\n") + "\n"


def check_rule(r, rows=None, skip=None):
    """檢查一條規則,回傳 (錯誤清單, 警告清單);有錯誤的規則不會生效"""
    err, warn = [], []
    k, w, rt = r["kind"], r["wrong"], r["right"]
    if k == "無效":
        return ["格式錯誤,這行不會生效,請修正或刪除"], []
    if any("\n" in x for x in (w, rt, r["note"])):
        err.append("不可包含換行")
    if k == "熱詞":
        if not rt: err.append("請填寫熱詞")
    else:
        if not w: err.append("請填寫錯誤寫法")
        if "=>" in w: err.append("錯誤寫法不可包含 =>")
    if k == "替換" and w:
        alts = [a.strip() for a in w.split("|")]
        if any(not a for a in alts): err.append("「|」前後不可空白")
        if w.startswith(("#", "+", "re:")): err.append("錯誤寫法不可用 # + re: 開頭(會被當成註解/熱詞/正規式)")
        if rt in alts: err.append("正確寫法與錯誤寫法相同")
        if any(len(a) == 1 for a in alts):
            warn.append("單一個字的替換會改到所有出現處,建議加上前後文")
        if any(a and a != rt and a in rt for a in alts):
            warn.append("正確寫法包含錯誤寫法,對同一份字幕重複套用會變成疊字(例:馬力→馬力歐 套兩次成 馬力歐歐)")
        if not rt: warn.append("正確寫法空白 = 刪除這個詞")
    if k == "正規式" and w:
        try:
            p = re.compile(w)
            if p.search("") is not None: err.append("正規式會匹配空字串,會插入到每個字之間")
            g = bad_group_ref(p, rt)
            if g: err.append(f"正確寫法引用了不存在的群組 {g}")
        except re.error as e:
            err.append(f"正規式錯誤: {e}")
    if rows:
        mine = set(a.strip() for a in w.split("|")) if k == "替換" else {w if k == "正規式" else rt}
        for i, o in enumerate(rows):
            if i == skip or o["kind"] != k: continue
            other = set(a.strip() for a in o["wrong"].split("|")) if k == "替換" else {o["wrong"] if k == "正規式" else o["right"]}
            if mine & other - {""}:
                warn.append(f"與第 {i + 1} 條重複"); break
    return err, warn


def append_rule(path, r):
    """在字典檔尾端追加一條規則(保留檔案其他內容)"""
    data = b""
    if os.path.exists(path):
        with open(path, "rb") as f: data = f.read()
    with open(path, "a", encoding="utf-8") as f:
        if not data: f.write(DICT_TEMPLATE)
        elif not data.endswith(b"\n"): f.write("\n")
        f.write("\n".join(row_lines(r)) + "\n")


class DictEditor(tk.Toplevel):
    """修正字典的表格編輯器;仍存成 txt,舊字典直接可用"""

    def __init__(self, app, path):
        super().__init__(app)
        self.app = app
        self.withdraw()  # 先隱藏,排版完成並決定大小後再顯示
        self.path, self.rows, self.dirty, self.mtime, self.snap, self.cur = None, [], False, 0, set(), None
        self.build()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.bind("<FocusIn>", lambda e: (self.check_external(), self.update_sug_count()) if e.widget is self else None)
        install_ime_fix(self)
        fit_window(self, 980, 700, parent=app)
        self.deiconify()
        self.load(path)

    def build(self):
        pad = dict(padx=6, pady=3)
        bar = ttk.Frame(self); bar.pack(fill="x", **pad)
        ttk.Label(bar, text="字典").pack(side="left")
        self.dict_cb = ttk.Combobox(bar, state="readonly", width=24); self.dict_cb.pack(side="left", padx=4)
        self.dict_cb.bind("<<ComboboxSelected>>", lambda e: self.switch(self.dict_cb.get()))
        ttk.Button(bar, text="新增字典", command=self.new_dict).pack(side="left", padx=2)
        ttk.Button(bar, text="以記事本開啟", command=self.open_notepad).pack(side="left", padx=2)
        ttk.Button(bar, text="刪除字典", command=self.delete_dict).pack(side="left", padx=2)
        bar = ttk.Frame(self); bar.pack(fill="x", **pad)
        self.btn_mode = ttk.Button(bar, text="純文字模式", command=self.toggle_mode)
        self.btn_mode.pack(side="left")
        Tip(self.btn_mode, "在表格與純文字之間切換:純文字模式可以直接編輯或貼上整份字典,\n"
                           "輸入時即時列出格式錯誤;純文字模式下儲存會原樣保留你寫的註解")
        self.btn_sug = ttk.Button(bar, text="誤聽建議", command=self.open_suggest)
        self.btn_sug.pack(side="left", padx=4)
        Tip(self.btn_sug, "轉錄時自動找出字幕裡跟字典正確寫法很像、可能是聽錯的寫法\n"
                          "(平假名 / 片假名視為相同),可以一鍵加成替換規則;也能掃描既有的字幕檔")
        b = ttk.Button(bar, text="翻譯術語表...", command=lambda: self.path and TermsWindow(self, self.path)); b.pack(side="left", padx=4)
        Tip(b, "這份字典的翻譯術語表(名稱.terms,與 live-caption 共用):固定人名、梗、遊戲用語的譯法")
        b = ttk.Button(bar, text="頻道區段...", command=lambda: self.path and ChannelDialog(self, self.path)); b.pack(side="left")
        Tip(b, "只用在某個頻道的術語(例:成員名、頻道專屬的梗),寫進翻譯術語表的 [頻道 …] 區段(與 live-caption 共用)")
        b = ttk.Button(bar, text="遊戲名詞...", command=lambda: self.path and GamesWindow(self, self.path)); b.pack(side="left", padx=4)
        Tip(b, "遊戲實況用的角色名、地名、道具等譯名(名稱.games);標題 / 檔名有遊戲名稱或關鍵字時自動套用")
        self.filter = ttk.Entry(bar, width=20); self.filter.pack(side="right")
        ttk.Label(bar, text="篩選").pack(side="right", padx=4)
        self.filter.bind("<KeyRelease>", lambda e: self.refresh())

        fr = ttk.Frame(self); fr.pack(fill="both", expand=True, **pad)
        cols = (("no", "#", 45), ("kind", "類型", 70), ("wrong", "錯誤寫法", 260), ("right", "正確寫法", 260),
                ("hot", "熱詞", 45), ("note", "備註", 220))
        self.tree = ttk.Treeview(fr, columns=[c[0] for c in cols], show="headings", selectmode="browse", height=4)
        tree_frame = fr
        for c, t, w in cols:
            self.tree.heading(c, text=t); self.tree.column(c, width=px(w), anchor="w", stretch=c in ("wrong", "right", "note"))
        self.tree.tag_configure("bad", background="#ffd6d6")
        self.tree.tag_configure("warn", background="#fff3c4")
        sb = ttk.Scrollbar(fr, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True); sb.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        self.tree.bind("<Delete>", lambda e: self.delete())

        f = form_frame = ttk.LabelFrame(self, text="規則內容"); f.pack(fill="x", **pad)
        ttk.Label(f, text="類型").grid(row=0, column=0, sticky="e", padx=4)
        self.kind = ttk.Combobox(f, values=KINDS, state="readonly", width=8); self.kind.set("替換")
        self.kind.grid(row=0, column=1, sticky="w")
        self.kind.bind("<<ComboboxSelected>>", lambda e: self.on_kind())
        self.lbl_wrong = ttk.Label(f, text="錯誤寫法"); self.lbl_wrong.grid(row=0, column=2, sticky="e", padx=4)
        self.e_wrong = ttk.Entry(f, width=30); self.e_wrong.grid(row=0, column=3, sticky="w")
        ttk.Label(f, text="→ 正確寫法").grid(row=0, column=4, sticky="e", padx=4)
        self.e_right = ttk.Entry(f, width=30); self.e_right.grid(row=0, column=5, sticky="w")
        self.hot = tk.BooleanVar(value=False)
        self.cb_hot = ttk.Checkbutton(f, text="同時設為熱詞", variable=self.hot, command=self.validate)
        self.cb_hot.grid(row=1, column=1, columnspan=2, sticky="w")
        ttk.Label(f, text="備註").grid(row=1, column=2, sticky="e", padx=4)
        self.e_note = ttk.Entry(f, width=30); self.e_note.grid(row=1, column=3, sticky="w", pady=2)
        self.hint = ttk.Label(f, text="", wraplength=px(900), justify="left")
        self.hint.grid(row=2, column=0, columnspan=6, sticky="w", padx=4, pady=2)
        for e in (self.e_wrong, self.e_right, self.e_note):
            e.bind("<KeyRelease>", lambda ev: self.validate())
            bind_key(e, "<Return>", self.add_or_update)  # 避開輸入法選字的 Enter
        row = ttk.Frame(f); row.grid(row=3, column=0, columnspan=6, sticky="w", pady=3)
        self.btn_add = ttk.Button(row, text="新增規則 (Enter)", command=self.add)
        self.btn_add.pack(side="left", padx=2)
        self.btn_upd = ttk.Button(row, text="更新選取", command=self.update_sel)
        self.btn_upd.pack(side="left", padx=2)
        ttk.Button(row, text="刪除 (Del)", command=self.delete).pack(side="left", padx=2)
        self.btn_up = ttk.Button(row, text="上移", command=lambda: self.shift(-1)); self.btn_up.pack(side="left", padx=2)
        self.btn_dn = ttk.Button(row, text="下移", command=lambda: self.shift(1)); self.btn_dn.pack(side="left", padx=2)
        ttk.Button(row, text="清空表單", command=self.clear_form).pack(side="left", padx=2)

        f = test_frame = ttk.LabelFrame(self, text="測試(輸入一句話,即時顯示套用目前規則的結果,不必先儲存)"); f.pack(fill="x", **pad)
        self.e_test = ttk.Entry(f); self.e_test.pack(fill="x", padx=4, pady=2)
        self.e_test.bind("<KeyRelease>", lambda e: self.run_test())
        self.test_out = ttk.Label(f, text="", foreground="#0b5394", wraplength=px(900), justify="left")
        self.test_out.pack(anchor="w", padx=4, pady=2)

        bar = ttk.Frame(self); bar.pack(fill="x", **pad)
        ttk.Button(bar, text="儲存 (Ctrl+S)", command=self.save).pack(side="left")
        ttk.Button(bar, text="關閉", command=self.on_close).pack(side="left", padx=4)
        self.status = ttk.Label(bar, text="", foreground="#0b5394"); self.status.pack(side="left", padx=8)

        # 純文字模式:預設不顯示,切換時取代表格、規則表單與測試區
        self.text_frame = tf = ttk.Frame(self)
        self.text_err = ttk.Label(tf, text="", foreground="#c00000", justify="left")
        self.text_err.pack(side="bottom", anchor="w", fill="x")
        self.text = tk.Text(tf, undo=True, wrap="none", font=("Consolas", 11), height=4)
        tsb = ttk.Scrollbar(tf, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=tsb.set)
        self.text.pack(side="left", fill="both", expand=True); tsb.pack(side="right", fill="y")
        self.text.bind("<<Modified>>", self.on_text_change)
        self.text_err.bind("<Configure>", lambda e: self.text_err.configure(wraplength=max(e.width - px(8), px(200))))
        self.text_mode, self.text_orig = False, ""
        self.frames = (tree_frame, form_frame, test_frame)

        # 下方的固定區塊改為靠底排列、表格最後排:視窗變矮時縮的是表格,儲存/關閉按鈕不會被擠出畫面
        for w_ in (form_frame, test_frame, bar, tree_frame): w_.pack_forget()
        bar.pack(side="bottom", fill="x", **pad)
        test_frame.pack(side="bottom", fill="x", **pad)
        form_frame.pack(side="bottom", fill="x", **pad)
        tree_frame.pack(fill="both", expand=True, **pad)
        # 提示文字跟著視窗寬度換行
        for lbl in (self.hint, self.test_out):
            lbl.master.bind("<Configure>", lambda e, l=lbl: l.configure(wraplength=max(e.width - px(16), px(200))), add="+")
        self.bind("<Control-s>", lambda e: (self.save(), "break")[1])
        if enable_drop(self, self.on_drop):
            self.status.config(text="可拖曳其他字典 .txt 進來合併")
        self.on_kind()

    # ---------- 檔案 ----------
    def load(self, path):
        try:
            text = open(path, encoding="utf-8-sig").read() if os.path.exists(path) else ""
        except Exception as e:
            return messagebox.showerror("錯誤", f"無法讀取字典: {e}", parent=self)
        self.path, self.rows, self.dirty, self.cur = path, parse_rows(text), False, None
        self.mtime = os.path.getmtime(path) if os.path.exists(path) else 0
        self.snap = {row_key(r) for r in self.rows}
        name = os.path.splitext(os.path.basename(path))[0]
        self.title(f"修正字典 - {name}")
        self.app.refresh_dicts()
        self.dict_cb["values"] = [n for n in self.app.dict_cb["values"] if n != self.app.NO_DICT]
        self.dict_cb.set(name)
        self.clear_form(); self.refresh(); self.run_test()
        if self.text_mode: self.set_text(text)
        self.update_sug_count()
        bad = sum(1 for r in self.rows if check_rule(r)[0])
        self.status.config(text=f"共 {len(self.rows)} 條規則" + (f",{bad} 條有錯誤(紅色)" if bad else ""))

    def save(self):
        if not self.path: return
        if self.text_mode: return self.save_text()
        self.check_external()
        try:
            write_text(self.path, rows_to_text(self.rows))
        except Exception as e:
            return messagebox.showerror("錯誤", f"儲存失敗: {e}", parent=self)
        self.mtime, self.dirty = os.path.getmtime(self.path), False
        self.snap = {row_key(r) for r in self.rows}
        self.status.config(text=f"已儲存 {len(self.rows)} 條規則")

    def check_external(self):
        # 字典被其他地方修改(例如校對視窗的「加入字典」)時,把外部新增的規則併進來
        if not self.path or not os.path.exists(self.path) or self.text_mode: return  # 純文字模式在儲存時再確認
        mt = os.path.getmtime(self.path)
        if mt == self.mtime: return
        self.mtime = mt
        ext = parse_rows(open(self.path, encoding="utf-8-sig").read())
        if not self.dirty:
            self.rows = ext
        else:
            have = {row_key(r) for r in self.rows}
            self.rows += [r for r in ext if row_key(r) not in self.snap and row_key(r) not in have]
        self.snap = {row_key(r) for r in ext}
        self.refresh(); self.run_test()
        self.status.config(text="已載入在其他地方新增的規則")

    def confirm_discard(self):
        if self.text_mode and self.text_get() != self.text_orig: self.dirty = True
        if not self.dirty: return True
        r = messagebox.askyesnocancel("尚未儲存", "字典已修改,是否先儲存?", parent=self)
        if r is None: return False
        if r: self.save()
        return True

    def switch(self, name):
        p = os.path.join(DICT_DIR, name + ".txt")
        if p == self.path: return
        if not self.confirm_discard():
            self.dict_cb.set(os.path.splitext(os.path.basename(self.path))[0]); return
        self.load(p)

    def new_dict(self):
        if not self.confirm_discard(): return
        p = self.app.new_dict(parent=self)
        if p: self.load(p)

    def open_notepad(self):
        if self.dirty and messagebox.askyesno("提示", "先儲存目前的修改?", parent=self): self.save()
        try: os.startfile(self.path)
        except Exception: subprocess.Popen(["notepad", self.path])

    def on_close(self):
        if not self.confirm_discard(): return
        self.app.dict_editor = None
        self.destroy()

    def on_drop(self, paths):
        if self.text_mode and not self.toggle_mode(): return
        added = 0
        have = {row_key(r) for r in self.rows}
        for p in paths:
            if not p.lower().endswith(".txt"): continue
            for r in parse_rows(open(p, encoding="utf-8-sig").read()):
                if r["kind"] != "無效" and row_key(r) not in have:
                    self.rows.append(r); have.add(row_key(r)); added += 1
        if added: self.dirty = True; self.refresh(); self.run_test()
        self.status.config(text=f"已合併 {added} 條規則(重複的略過),記得儲存" if added else "沒有可合併的新規則")

    def delete_dict(self):
        if not self.path: return
        name = os.path.splitext(os.path.basename(self.path))[0]
        if not messagebox.askyesno("刪除字典", f"刪除字典「{name}」?\n檔案會改名為 .deleted 保留在字典資料夾,需要時可以改回 .txt 復原。",
                                   parent=self):
            return
        dst = self.path + ".deleted"
        if os.path.exists(dst): dst = self.path + time.strftime(".%Y%m%d_%H%M%S") + ".deleted"
        try:
            os.replace(self.path, dst)
            tp = terms_path(self.path)
            if os.path.exists(tp): os.replace(tp, dst[:-len(".deleted")].replace(".txt", ".terms", 1) + ".deleted")  # 術語表一起備份
        except Exception as e:
            return messagebox.showerror("錯誤", f"刪除失敗: {e}", parent=self)
        self.dirty = False
        if self.app.dict_cb.get() == name: self.app.dict_cb.set(self.app.NO_DICT)
        self.app.refresh_dicts()
        rest = [n for n in self.app.dict_cb["values"] if n != self.app.NO_DICT]
        self.app.logp(f"已刪除字典「{name}」(備份為 {os.path.basename(dst)})")
        if rest:
            self.load(os.path.join(DICT_DIR, rest[0] + ".txt"))
            self.status.config(text=f"已刪除「{name}」,備份為 {os.path.basename(dst)}")
        else:
            self.app.dict_editor = None; self.destroy()

    # ---------- 純文字模式 ----------
    def text_get(self):
        return self.text.get("1.0", "end-1c")

    def set_text(self, t):
        self.text.delete("1.0", "end"); self.text.insert("1.0", t)
        self.text.edit_reset(); self.text.edit_modified(False)
        self.text_orig = t
        self.check_text()

    def toggle_mode(self):
        """切換表格 / 純文字;回傳 False 表示純文字有格式錯誤而沒有切回表格"""
        if not self.text_mode:
            # 沒改過就用檔案原文(保留你寫的註解與排版);表格改過則用表格內容產生
            raw = ""
            if not self.dirty and self.path and os.path.exists(self.path):
                raw = open(self.path, encoding="utf-8-sig").read()
            for f in self.frames: f.pack_forget()
            self.text_frame.pack(fill="both", expand=True, padx=6, pady=3)
            self.text_mode = True
            self.set_text(raw or rows_to_text(self.rows))
            if self.dirty: self.text_orig = None  # 表格的修改尚未存檔,仍算未儲存
            self.btn_mode.config(text="表格模式"); self.filter.config(state="disabled")
            self.text.focus_set()
            return True
        t = self.text_get()
        if t != self.text_orig:
            errs = parse_dict_text(t)[2]
            if errs and not messagebox.askyesno("格式錯誤", f"有 {len(errs)} 行格式錯誤:\n" + "\n".join(errs[:5])
                                               + "\n\n仍要切回表格嗎?(錯誤的行會標成紅色)", parent=self):
                return False
            self.rows = parse_rows(t); self.dirty = True
        self.text_frame.pack_forget()
        tree_f, form_f, test_f = self.frames
        test_f.pack(side="bottom", fill="x", padx=6, pady=3)
        form_f.pack(side="bottom", fill="x", padx=6, pady=3)
        tree_f.pack(fill="both", expand=True, padx=6, pady=3)
        self.text_mode = False
        self.btn_mode.config(text="純文字模式"); self.filter.config(state="normal")
        self.cur = None; self.refresh(); self.run_test()
        return True

    def on_text_change(self, _=None):
        if not self.text.edit_modified(): return
        self.text.edit_modified(False)
        if getattr(self, "_chk", None): self.after_cancel(self._chk)
        self._chk = self.after(300, self.check_text)  # 停止輸入 0.3 秒後才檢查,打字不卡

    def check_text(self):
        self._chk = None
        t = self.text_get()
        rules, hot, errs = parse_dict_text(t)
        self.text.tag_remove("bad", "1.0", "end")
        for e in errs:
            m = re.match(r"第 (\d+) 行", e)
            if m: self.text.tag_add("bad", f"{m.group(1)}.0", f"{m.group(1)}.end")
        self.text.tag_configure("bad", background="#ffd6d6")
        changed = t != self.text_orig
        self.text_err.config(
            text=(f"✗ {len(errs)} 行格式錯誤(紅底):" + ";".join(errs[:3]) + ("…" if len(errs) > 3 else ""))
            if errs else f"✓ 格式正確:{len(rules)} 條替換規則、{len(hot)} 個熱詞" + ("(尚未儲存)" if changed else ""),
            foreground="#c00000" if errs else "#2e7d32")

    def save_text(self):
        t = self.text_get()
        if self.path and os.path.exists(self.path) and os.path.getmtime(self.path) != self.mtime and \
                not messagebox.askyesno("字典已被修改", "這份字典在其他地方(校對視窗、live-caption)被修改過,\n"
                                                    "要用目前的內容覆蓋嗎?", parent=self):
            return
        try:
            write_text(self.path, t if t.endswith("\n") else t + "\n")
        except Exception as e:
            return messagebox.showerror("錯誤", f"儲存失敗: {e}", parent=self)
        self.rows = parse_rows(t)
        self.mtime, self.dirty, self.text_orig = os.path.getmtime(self.path), False, t
        self.snap = {row_key(r) for r in self.rows}
        self.check_text()
        self.status.config(text=f"已儲存(純文字,原樣保留註解)")

    # ---------- 誤聽建議 ----------
    def cur_rules(self):
        src = self.text_get() if self.text_mode else rows_to_text(self.rows)
        rules, hot, _ = parse_dict_text(src)
        return rules, hot

    def dname(self):
        return os.path.splitext(os.path.basename(self.path))[0] if self.path else ""

    def update_sug_count(self):
        try:
            n = len(SuggestStore(SUGGEST_PATH).items(self.dname(), self.cur_rules()[0]))
        except Exception:
            n = 0
        self.btn_sug.config(text=f"誤聽建議 ({n})" if n else "誤聽建議")

    def open_suggest(self):
        SuggestWindow(self)

    # ---------- 表格 ----------
    def refresh(self):
        q = self.filter.get().strip()
        self.tree.delete(*self.tree.get_children())
        for i, r in enumerate(self.rows):
            if q and not any(q in r[k] for k in ("wrong", "right", "note")): continue
            err, warn = check_rule(r, self.rows, i)
            hot = "✓" if r["hot"] or r["kind"] == "熱詞" else ""
            self.tree.insert("", "end", iid=str(i), values=(i + 1, r["kind"], r["wrong"], r["right"], hot, r["note"]),
                             tags=("bad",) if err else ("warn",) if warn else ())
        st = "disabled" if q else "normal"  # 篩選時不能上下移,避免順序錯亂
        self.btn_up.config(state=st); self.btn_dn.config(state=st)
        if self.cur is not None and self.tree.exists(str(self.cur)):
            self.tree.selection_set(str(self.cur)); self.tree.see(str(self.cur))

    def on_select(self, _=None):
        sel = self.tree.selection()
        if not sel: return
        self.cur = int(sel[0])
        r = self.rows[self.cur]
        self.kind.set(r["kind"] if r["kind"] in KINDS else "替換")
        for e, v in ((self.e_wrong, r["wrong"]), (self.e_right, r["right"]), (self.e_note, r["note"])):
            e.config(state="normal"); e.delete(0, "end"); e.insert(0, v)
        self.hot.set(r["hot"])
        self.on_kind()

    def form_row(self):
        k = self.kind.get()
        return make_row(k, "" if k == "熱詞" else self.e_wrong.get().strip(), self.e_right.get().strip(),
                        self.hot.get() if k == "替換" else k == "熱詞", self.e_note.get().strip())

    def on_kind(self):
        k = self.kind.get()
        self.e_wrong.config(state="disabled" if k == "熱詞" else "normal")
        self.cb_hot.config(state="normal" if k == "替換" else "disabled")
        self.lbl_wrong.config(text={"正規式": "正規式", "熱詞": "(不需填)"}.get(k, "錯誤寫法"))
        self.validate()

    def validate(self):
        r = self.form_row()
        err, warn = check_rule(r, self.rows, self.cur)
        if err: self.hint.config(text="✗ " + ";".join(err), foreground="#c00000")
        elif warn: self.hint.config(text="⚠ " + ";".join(warn), foreground="#b36b00")
        else: self.hint.config(text="✓ 格式正確" if (r["wrong"] or r["right"]) else "", foreground="#2e7d32")
        st = "disabled" if err else "normal"
        self.btn_add.config(state=st)
        self.btn_upd.config(state=st if self.cur is not None else "disabled")
        return not err

    def add_or_update(self):
        # 表單 Enter:有選取列時更新該列,否則新增
        if self.cur is not None: self.update_sel()
        else: self.add()

    def add(self):
        if not self.validate(): return self.bell()
        self.rows.append(self.form_row()); self.cur = len(self.rows) - 1; self.dirty = True
        self.refresh(); self.run_test(); self.clear_form(keep_kind=True)
        self.status.config(text=f"已新增第 {len(self.rows)} 條(尚未儲存)")

    def update_sel(self):
        if self.cur is None or not self.validate(): return self.bell()
        self.rows[self.cur] = self.form_row(); self.dirty = True
        self.refresh(); self.run_test()
        self.status.config(text=f"已更新第 {self.cur + 1} 條(尚未儲存)")

    def delete(self):
        if self.cur is None: return
        del self.rows[self.cur]; self.dirty = True
        self.cur = min(self.cur, len(self.rows) - 1) if self.rows else None
        self.refresh(); self.run_test()
        if self.cur is not None: self.on_select()
        else: self.clear_form()

    def shift(self, d):
        i = self.cur
        if i is None or not (0 <= i + d < len(self.rows)): return
        self.rows[i], self.rows[i + d] = self.rows[i + d], self.rows[i]
        self.cur, self.dirty = i + d, True
        self.refresh(); self.run_test()

    def clear_form(self, keep_kind=False):
        if not keep_kind: self.kind.set("替換")
        self.cur = None
        self.tree.selection_remove(*self.tree.selection())
        for e in (self.e_wrong, self.e_right, self.e_note):
            e.config(state="normal"); e.delete(0, "end")
        self.hot.set(False); self.on_kind()
        (self.e_right if self.kind.get() == "熱詞" else self.e_wrong).focus_set()

    def run_test(self):
        s = self.e_test.get()
        if not s: return self.test_out.config(text="")
        hits, t = [], s
        for i, r in enumerate(self.rows):
            if check_rule(r)[0] or r["kind"] == "熱詞": continue
            rules, _, _ = parse_dict_text("\n".join(row_lines(r)))
            t2 = apply_dict(t, rules)
            if t2 != t: hits.append(str(i + 1)); t = t2
        self.test_out.config(text=f"結果:{t}" + (f"    (套用第 {', '.join(hits)} 條)" if hits else "    (沒有規則命中)"))


def read_sub_texts(path):
    """讀字幕 / 文字檔的每一句(SRT、VTT、TXT、TXT+時間戳、JSON)"""
    low = path.lower()
    if low.endswith(".srt"):
        return [flat(s["text"]) for s in parse_srt(path)]
    if low.endswith(".json"):
        d = json.load(open(path, encoding="utf-8-sig"))
        return [flat(s.get("text", "")) for s in d.get("segments", [])]
    out = []
    for ln in open(path, encoding="utf-8-sig").read().splitlines():
        ln = ln.strip()
        if not ln or "-->" in ln or ln.isdigit() or ln.startswith("WEBVTT"): continue
        m = TXT_TS_RE.match(ln)
        out.append(m.group(2) if m else ln)
    return out


class SuggestWindow(tk.Toplevel):
    """誤聽建議清單:字幕裡跟字典正確寫法很像的寫法,勾選後加成替換規則或忽略"""

    def __init__(self, ed):
        super().__init__(ed)
        self.ed = ed
        self.withdraw()
        self.title(f"誤聽建議 - {ed.dname()}")
        self.build()
        install_ime_fix(self)
        fit_window(self, 860, 480, parent=ed, min_w=560, min_h=300)
        self.deiconify()
        self.reload()

    def build(self):
        pad = dict(padx=6, pady=3)
        ttk.Label(self, justify="left", wraplength=px(820), text=(
            "轉錄時(或按「掃描字幕檔」時)找到跟字典「正確寫法 / 熱詞」很像的寫法,可能是 Whisper 聽錯了。"
            "選取後按「加入為替換規則」,以後就會自動改正;不是聽錯的就按「忽略」,之後不再提示。"
            "(平假名 / 片假名視為相同;只比對 3~12 個字的非英文詞)")).pack(fill="x", **pad)
        bar = ttk.Frame(self); bar.pack(side="bottom", fill="x", **pad)
        ttk.Button(bar, text="加入為替換規則", command=self.add).pack(side="left")
        ttk.Button(bar, text="忽略", command=self.ignore).pack(side="left", padx=4)
        ttk.Button(bar, text="掃描字幕檔...", command=self.scan).pack(side="left", padx=4)
        ttk.Button(bar, text="關閉", command=self.destroy).pack(side="right")
        self.status = ttk.Label(self, text="", foreground="#0b5394")
        self.status.pack(side="bottom", anchor="w", **pad)
        fr = ttk.Frame(self); fr.pack(fill="both", expand=True, **pad)
        cols = (("wrong", "可能聽錯的寫法", 150), ("right", "建議改成", 150), ("n", "次數", 50),
                ("ex", "例句", 330), ("src", "出現的檔案", 160))
        self.tree = ttk.Treeview(fr, columns=[c[0] for c in cols], show="headings", selectmode="extended", height=4)
        for c, t, w in cols:
            self.tree.heading(c, text=t); self.tree.column(c, width=px(w), anchor="w", stretch=c in ("ex", "src"))
        sb = ttk.Scrollbar(fr, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True); sb.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda e: self.add())

    def store(self):
        return SuggestStore(SUGGEST_PATH)  # 每次重新讀取:轉錄中的 worker 可能剛新增

    def reload(self):
        self.tree.delete(*self.tree.get_children())
        items = self.store().items(self.ed.dname(), self.ed.cur_rules()[0])
        for it in items:
            self.tree.insert("", "end", iid=it["wrong"],
                             values=(it["wrong"], it["right"], it["n"], it.get("ex", ""), it.get("src", "")))
        if not self.status.cget("text") or not items:
            self.status.config(text=f"共 {len(items)} 個建議" if items else
                               "目前沒有建議(轉錄時選了這份字典才會記錄,也可以按「掃描字幕檔」掃描既有字幕)")
        self.ed.update_sug_count()

    def picked(self):
        sel = list(self.tree.selection())
        if not sel: self.status.config(text="請先在清單中選取(可按住 Ctrl / Shift 多選)")
        return sel

    def add(self):
        sel = self.picked()
        if not sel: return
        if self.ed.text_mode and not self.ed.toggle_mode(): return
        st, d = self.store(), self.ed.dname()
        added = 0
        for w in sel:
            right = self.tree.set(w, "right")
            r = make_row("替換", w, right, note="誤聽建議")
            if not check_rule(r)[0]:
                self.ed.rows.append(r); added += 1
            st.drop(d, w)
        st.save()
        if added:
            self.ed.dirty = True; self.ed.refresh(); self.ed.run_test()
            self.ed.status.config(text=f"已從誤聽建議加入 {added} 條替換規則(尚未儲存)")
        self.status.config(text=f"已加入 {added} 條,回到字典編輯器按「儲存」後生效")
        self.reload()

    def ignore(self):
        sel = self.picked()
        if not sel: return
        st, d = self.store(), self.ed.dname()
        for w in sel: st.drop(d, w, ignore=True)
        st.save()
        self.status.config(text=f"已忽略 {len(sel)} 個,之後不再提示")
        self.reload()

    def scan(self):
        fs = filedialog.askopenfilenames(parent=self, title="選擇要掃描的字幕",
                                         filetypes=[("字幕 / 文字", "*.srt *.vtt *.txt *.json"), ("全部", "*.*")])
        if not fs: return
        rules, hot = self.ed.cur_rules()
        if not (rules or hot):
            return self.status.config(text="這份字典還沒有任何替換規則或熱詞,無法比對")
        st, d, found = self.store(), self.ed.dname(), {}
        self.config(cursor="watch"); self.update()
        try:
            for f in fs:
                for t in read_sub_texts(f):
                    found.update(st.scan(d, t, rules, hot, os.path.basename(f)))
            st.save()
        except Exception as e:
            self.status.config(text=f"掃描失敗: {e}")
        finally:
            self.config(cursor="")
        self.reload()
        self.status.config(text=f"掃描 {len(fs)} 個檔案,找到 {len(found)} 個可能聽錯的寫法"
                                "(已在字典裡、或之前按過忽略的不會列出)")


class ProofWindow(tk.Toplevel):
    """字幕校對視窗:逐段播放原音、修改文字、加入字典"""
    HELP = ("Enter / ↓ 下一段 | ↑ 上一段 | F5 從頭播放 | F6 暫停/繼續 | Esc 停止 | F7 設為開始 | F8 設為結束 | "
            "Ctrl+Enter 游標處分割 | Ctrl+M 與下一段合併 | Ctrl+Z 復原 | Ctrl+Y 重做 | Ctrl+D 加入字典 | "
            "Ctrl+R 用其他模型重新辨識 | Ctrl+F 尋找 | Ctrl+S 儲存 | 紫色 = 有 AI 校正建議")

    def __init__(self, app, path, media=None):
        super().__init__(app)
        self.app = app
        self.path, self.media, self.segs = None, None, []
        self.cur, self.dirty, self.orig = None, False, {}
        self.undo_stack, self.redo_stack = [], []
        self.clip_proc, self.clip_lock, self.play_id = None, threading.Lock(), 0
        self.asr_proc, self.asr_lock, self.asr_busy = None, threading.Lock(), False  # 重新辨識用的常駐程式
        self.ai_items, self.ai_meta, self.ai_win, self.ai_busy = [], {}, None, False  # AI 校正建議
        self.pb, self.tick_id = None, None  # 播放狀態(範圍、起點、是否暫停)與進度更新計時器
        self.build()
        install_ime_fix(self)
        fit_window(self, 1050, 800, parent=app, min_w=760, min_h=480)
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.load(path, media)

    def build(self):
        pad = dict(padx=6, pady=3)
        # 工具列拆成幾列、每列不要太寬,螢幕較窄或縮放較大時右邊的按鈕才不會被切掉
        bar = ttk.Frame(self); bar.pack(fill="x", **pad)
        # 依主視窗檔案清單的順序切換到上一個/下一個已有字幕的檔案
        ttk.Button(bar, text="◀ 上一個檔案", command=lambda: self.nav(-1)).pack(side="left")
        ttk.Button(bar, text="下一個檔案 ▶", command=lambda: self.nav(1)).pack(side="left", padx=(2, 10))
        ttk.Button(bar, text="開啟字幕", command=self.open_other).pack(side="left")
        ttk.Button(bar, text="儲存", command=self.save).pack(side="left", padx=4)
        ttk.Button(bar, text="↶ 復原", width=7, command=self.undo).pack(side="left")
        ttk.Button(bar, text="↷ 重做", width=7, command=self.redo).pack(side="left", padx=(2, 4))
        self.sync = tk.BooleanVar(value=True)
        ttk.Checkbutton(bar, text="同步更新同名 TXT/VTT/JSON", variable=self.sync).pack(side="left", padx=6)
        self.btn_bi, self.edited = ttk.Button(bar, text="更新雙語字幕", command=self.bi_update), False  # 雙語字幕是舊的時候才顯示
        Tip(self.btn_bi, "字幕存檔後,雙語字幕(.bi.srt)還是舊的內容。\n按這裡只重翻原文改過(或上次沒翻好)的句子,其他譯文與手動改過的譯文都保留;\n"
                         "要換語言或全部重翻,請用主視窗的「對既有字幕執行...」")

        bar = ttk.Frame(self); bar.pack(fill="x", **pad)
        ttk.Button(bar, text="套用目前字典", command=self.apply_cur_dict).pack(side="left")
        ttk.Button(bar, text="重新斷句", command=self.reseg_all).pack(side="left", padx=4)
        ttk.Button(bar, text="整份字幕平移...", command=self.shift_dialog).pack(side="left")
        self.btn_ai = ttk.Button(bar, text="AI 校正...", command=self.ai_open); self.btn_ai.pack(side="left", padx=4)
        Tip(self.btn_ai, "讓 AI 找出聽錯的字並提出修正建議,逐條確認後採用(Ctrl+Z 可復原);\n"
                         "主視窗批次產生的建議也會在這裡列出")
        b = ttk.Button(bar, text="補歌詞...", command=lambda: self.lyrics_open()); b.pack(side="left")
        Tip(b, "歌回:把歌詞逐句對齊到唱歌的時段,逐首確認後採用(Ctrl+Z 可復原);\n歌單來自「整理」(歌回),也可以自己新增")
        b = ttk.Button(bar, text="說話者...", command=self.speakers_open); b.pack(side="left", padx=4)
        Tip(b, "多人連動:確認成員、依聲音標出誰在說話、整理暱稱與聽錯的寫法")
        self.btn_voice = ttk.Button(bar, text="加入聲音樣本...", command=self.voice_add)  # 單人直播才顯示
        Tip(self.btn_voice, "單人直播:把這場的聲音存成這位主播的聲音樣本,之後多人連動就能自動標出他說的話(試聽確認後才會存)")
        ttk.Button(bar, text="選擇媒體檔", command=self.pick_media).pack(side="right")
        self.media_lbl = ttk.Label(bar, text=""); self.media_lbl.pack(side="right", padx=6)

        bar = ttk.Frame(self); bar.pack(fill="x", **pad)
        ttk.Label(bar, text="尋找").pack(side="left")
        self.find = ttk.Entry(bar, width=18); self.find.pack(side="left", padx=4)
        ttk.Label(bar, text="取代為").pack(side="left")
        self.repl = ttk.Entry(bar, width=18); self.repl.pack(side="left", padx=4)
        ttk.Button(bar, text="下一個", command=self.find_next).pack(side="left", padx=2)
        ttk.Button(bar, text="全部取代", command=self.replace_all).pack(side="left", padx=2)
        ttk.Button(bar, text="加入字典", command=lambda: self.add_dict(self.find.get(), self.repl.get())).pack(side="left", padx=2)
        bind_key(self.find, "<Return>", self.find_next)

        # 下方的固定區塊先排(靠底),中間的表格吃剩下的空間:視窗變矮時縮的是表格,按鈕不會被切掉
        self.status = ttk.Label(self, text="", foreground="#0b5394"); self.status.pack(side="bottom", anchor="w", padx=8, pady=2)
        low = ttk.Frame(self); low.pack(side="bottom", fill="x", **pad)

        fr = ttk.Frame(self); fr.pack(fill="both", expand=True, **pad)
        self.tree = ttk.Treeview(fr, columns=("no", "start", "end", "spk", "text"), show="headings", selectmode="browse", height=4)
        for c, t, w in (("no", "#", 55), ("start", "開始", 95), ("end", "結束", 95), ("spk", "說話者", 90), ("text", "文字", 670)):
            self.tree.heading(c, text=t); self.tree.column(c, width=px(w), stretch=(c == "text"), anchor="w")
        self.tree.tag_configure("edited", background="#fff3c4")
        self.tree.tag_configure("ai", background="#ece2ff")  # 有 AI 校正建議的段落
        sb = ttk.Scrollbar(fr, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True); sb.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        self.tree.bind("<Double-1>", lambda e: self.play())

        fr = low
        self.edit = ttk.Entry(fr, font=("Microsoft JhengHei UI", 13)); self.edit.pack(fill="x", pady=2)
        row = ttk.Frame(fr); row.pack(fill="x")
        ttk.Button(row, text="修改加入字典 (Ctrl+D)", command=self.add_dict_from_edit).pack(side="left")
        ttk.Button(row, text="游標處分割 (Ctrl+Enter)", command=self.split_here).pack(side="left", padx=4)
        ttk.Button(row, text="與下一段合併 (Ctrl+M)", command=self.merge_next).pack(side="left")
        # 多人連動:這一段是誰說的(Alt+1~9 = 第幾位成員,Alt+0 = 不標註)
        self.spk_fr = ttk.Frame(row); self.spk_win = None
        ttk.Label(self.spk_fr, text="說話者").pack(side="left")
        self.spk_cb = ttk.Combobox(self.spk_fr, state="readonly", width=12); self.spk_cb.pack(side="left", padx=(3, 0))
        self.spk_cb.bind("<<ComboboxSelected>>", lambda e: self.spk_set(self.spk_cb.current()))
        Tip(self.spk_cb, "這一段是誰說的;不確定就選「(不標註)」。快捷鍵:Alt+1~9 = 第幾位成員,Alt+0 = 不標註")
        # 用其他模型重新辨識這一段(聽錯的地方不用整檔重轉)
        self.btn_reasr = ttk.Button(row, text="重新辨識 (Ctrl+R)", command=self.reasr)
        self.btn_reasr.pack(side="left", padx=(12, 2))
        self.reasr_cb = ttk.Combobox(row, values=self.app.model_names, state="readonly", width=20)
        self.reasr_cb.set(self.app.reasr_model or "large-v3")
        self.reasr_cb.pack(side="left")
        self.reasr_cb.bind("<<ComboboxSelected>>", lambda e: setattr(self.app, "reasr_model", self.reasr_cb.get()))
        Tip(self.btn_reasr, "用右邊選的模型重新辨識這一段的聲音,顯示結果讓你比對後決定要不要採用。\n"
                            "第一次會載入模型(數秒~數十秒),之後同一個模型就很快;\n"
                            "會參考上一段的文字與修正字典的熱詞,結果同樣套用繁體轉換與修正字典")

        # 時間:直接輸入、±0.1 秒微調,或用目前的播放位置設定
        row = ttk.Frame(fr); row.pack(fill="x", pady=(4, 0))
        self.time_entry = {}
        for key, name in (("start", "開始"), ("end", "結束")):
            ttk.Label(row, text=name).pack(side="left")
            e = ttk.Entry(row, width=13); e.pack(side="left", padx=(3, 2))
            bind_key(e, "<Return>", lambda k=key: self.apply_time_entry(k))
            e.bind("<FocusOut>", lambda ev, k=key: self.apply_time_entry(k))
            self.time_entry[key] = e
            ttk.Button(row, text="−0.1", width=5, command=lambda k=key: self.nudge(k, -0.1)).pack(side="left")
            ttk.Button(row, text="+0.1", width=5, command=lambda k=key: self.nudge(k, 0.1)).pack(side="left", padx=(1, 10))
        b1 = ttk.Button(row, text="設為開始 (F7)", command=lambda: self.set_from_pos("start")); b1.pack(side="left")
        b2 = ttk.Button(row, text="設為結束 (F8)", command=lambda: self.set_from_pos("end")); b2.pack(side="left", padx=4)
        for b_ in (b1, b2):
            Tip(b_, "把目前的播放位置(播放中或暫停時)設成這一段的開始/結束時間。\n"
                    "做法:播放 → 聽到要的位置按 F6 暫停 → 按這個按鈕,再用 ±0.1 微調")
        self.ripple = tk.BooleanVar(value=True)
        cb = ttk.Checkbutton(row, text="自動推開相鄰段", variable=self.ripple); cb.pack(side="left", padx=6)
        Tip(cb, "改動時間後若蓋到前一段或後一段,自動把相鄰段的時間一起調整,避免字幕重疊。\n"
                "取消勾選時只會提示重疊,不會自動修改")

        # 播放:從頭播放、暫停/繼續、停止,以及可點擊跳轉的進度條
        row = ttk.Frame(fr); row.pack(fill="x", pady=(4, 0))
        ttk.Button(row, text="▶ 播放 (F5)", command=self.play).pack(side="left")
        self.btn_pause = ttk.Button(row, text="⏸ 暫停 (F6)", width=12, command=self.pause_toggle)
        self.btn_pause.pack(side="left", padx=4)
        ttk.Button(row, text="■ 停止 (Esc)", command=self.stop_sound).pack(side="left")
        self.pos_lbl = ttk.Label(row, text="", width=22, anchor="e"); self.pos_lbl.pack(side="right")
        self.prog = tk.Canvas(row, height=px(18), background="white", highlightthickness=1,
                              highlightbackground="#999", cursor="hand2")
        self.prog.pack(side="left", fill="x", expand=True, padx=8)
        self.prog.bind("<Button-1>", self.seek_click)
        self.prog.bind("<Configure>", lambda e: self.draw_progress())
        Tip(self.prog, "這一段的播放進度(淺藍 = 字幕的時間範圍,兩側是前後延伸);點擊可從該位置開始播放")

        # 播放設定:音量(可超過 100%)、自動音量、自動播放、前後延伸
        row = ttk.Frame(fr); row.pack(fill="x", pady=(4, 0))
        ttk.Label(row, text="音量").pack(side="left")
        self.vol = tk.IntVar(value=self.app.proof_vol)
        self.vol_scale = ttk.Scale(row, from_=0, to=400, orient="horizontal", length=px(200), variable=self.vol,
                                   command=lambda v: self.vol.set(round(float(v))))
        self.vol_scale.pack(side="left", padx=4)
        self.vol_scale.bind("<ButtonRelease-1>", lambda e: self.vol_changed())
        self.vol_spin = ttk.Spinbox(row, from_=0, to=400, increment=10, width=5, textvariable=self.vol,
                                    command=self.vol_changed)
        self.vol_spin.pack(side="left")
        self.vol_spin.bind("<Return>", lambda e: self.vol_changed())
        self.vol_spin.bind("<FocusOut>", lambda e: self.vol_changed(replay=False))
        ttk.Label(row, text="%").pack(side="left", padx=(2, 8))
        self.norm = tk.BooleanVar(value=self.app.proof_norm)
        cb = ttk.Checkbutton(row, text="自動音量", variable=self.norm, command=self.vol_changed)
        cb.pack(side="left")
        Tip(cb, "把每一段自動拉到差不多的響度,太小聲的段落會自動放大(最多約 20 倍),\n"
                "再乘上左邊的音量 %;超過上限的部分會平滑壓縮,避免爆音")
        self.autoplay = tk.BooleanVar(value=True)
        ttk.Checkbutton(row, text="切換時自動播放", variable=self.autoplay).pack(side="left", padx=12)
        ttk.Label(row, text="前後延伸秒數").pack(side="left")
        self.pad = ttk.Spinbox(row, from_=0, to=3, increment=0.1, width=5); self.pad.set(0.3); self.pad.pack(side="left", padx=4)
        self.help_lbl = ttk.Label(fr, text=self.HELP, foreground="#666", justify="left")
        self.help_lbl.pack(anchor="w", fill="x")
        # 說明文字跟著視窗寬度自動換行
        self.help_lbl.bind("<Configure>", lambda e: self.help_lbl.configure(wraplength=max(e.width - px(4), px(200))))
        enable_drop(self, self.on_drop)

        # Enter / 方向鍵避開輸入法:組字中按 Enter 確認選字時不會跳段、不會吃字
        bind_key(self.edit, "<Return>", lambda: self.move(1))
        bind_key(self.edit, "<Down>", lambda: self.move(1), wait_commit=False)
        bind_key(self.edit, "<Up>", lambda: self.move(-1), wait_commit=False)
        self.edit.bind("<Control-Return>", lambda e: (self.split_here(), "break")[1])
        self.edit.bind("<Control-m>", lambda e: (self.merge_next(), "break")[1])
        # 快捷鍵:綁在視窗與編輯框上,一律回傳 "break" 讓同一個按鍵只觸發一次
        for k in range(10):
            for w in (self, self.edit): w.bind(f"<Alt-Key-{k}>", lambda e, k=k: (self.spk_set(k), "break")[1])
        for seq, fn in (("<Control-z>", self.undo), ("<Control-y>", self.redo), ("<Control-Z>", self.redo),
                        ("<F5>", self.play), ("<F6>", self.pause_toggle), ("<Escape>", self.stop_sound),
                        ("<F7>", lambda: self.set_from_pos("start")), ("<F8>", lambda: self.set_from_pos("end")),
                        ("<Control-d>", self.add_dict_from_edit), ("<Control-s>", self.save),
                        ("<Control-f>", self.find.focus_set), ("<Control-r>", self.reasr)):
            for w in (self, self.edit):
                w.bind(seq, lambda e, f=fn: (f(), "break")[1])

    # ---------- 檔案 ----------
    def load(self, path, media=None):
        try:
            segs = parse_srt(path)
        except Exception as e:
            return messagebox.showerror("錯誤", f"無法讀取字幕: {e}", parent=self)
        self.path, self.segs, self.cur, self.dirty, self.orig = path, segs, None, False, {}
        self.undo_stack, self.redo_stack = [], []  # 換檔後復原紀錄重新開始
        self.has_words = attach_words(segs, sub_base(path) + ".json")  # 有逐字時間時分割更準
        if self.spk_win and self.spk_win.winfo_exists(): self.spk_win.close()
        d = load_spk(path); self.spk_names = d["members"]; self.spk_changed = False
        for s, (n, m) in zip(segs, spk_map(segs, d["segs"])): s["spk"], s["spk_m"] = n, m
        self.spk_ui()
        self.tree.delete(*self.tree.get_children())
        for i, s in enumerate(segs):
            self.tree.insert("", "end", iid=str(i), values=self.row(i))
        # 播放來源:指定的影音檔 → 清單中對應的檔案 → 同名影音檔
        self.set_media(media or self.app.media_of_srt(path) or find_media(path))
        self.update_title()
        self.status.config(text=f"共 {len(segs)} 段" + ("(部分字幕,轉錄未完成)" if path.lower().endswith(".partial.srt") else ""))
        if segs: self.select(0, play=False)
        self.ai_load()
        self.edited = False
        self.bi_refresh()

    # ---------- 斷句 / 分割 / 合併 ----------
    def rebuild_tree(self, select=None):
        # 段數改變後重建表格;修改標記依新的段落位置重新套用
        self.tree.delete(*self.tree.get_children())
        for i in range(len(self.segs)):
            self.tree.insert("", "end", iid=str(i), values=self.row(i), tags=("edited",) if i in self.orig else ())
        self.mark_ai()
        self.cur = None
        if self.segs: self.select(min(select or 0, len(self.segs) - 1), play=False)

    def shift_orig(self, at, d):
        # 在 at 之後插入/刪除段落時,修改標記的索引跟著位移
        self.orig = {(k + d if k > at else k): v for k, v in self.orig.items()}

    # ---------- 復原 / 重做 ----------
    # 每次修改記錄「從第 s 段起,舊的幾段換成新的幾段」,只存變動的部分,長字幕也不佔記憶體
    def record(self, start, end, new_items, label):
        self.undo_stack.append(dict(s=start, old=self.segs[start:end], new=list(new_items),
                                    orig0=dict(self.orig), cur0=self.cur, label=label))
        del self.undo_stack[:-300]  # 最多保留 300 步
        self.redo_stack.clear()
        self.segs[start:end] = new_items
        self.dirty = True

    def undo(self):
        self.commit()  # 編輯框中尚未套用的修改先成為一步,才能被復原
        if not self.undo_stack:
            return self.status.config(text="沒有可以復原的步驟")
        e = self.undo_stack.pop()
        e["orig1"], e["cur1"] = dict(self.orig), self.cur
        self.segs[e["s"]:e["s"] + len(e["new"])] = e["old"]
        self.orig = dict(e["orig0"])
        self.redo_stack.append(e); self.dirty = True
        self.rebuild_tree(e["cur0"] if e["cur0"] is not None else e["s"])
        self.status.config(text=f"已復原:{e['label']}(還可復原 {len(self.undo_stack)} 步)")

    def redo(self):
        self.commit()
        if not self.redo_stack:
            return self.status.config(text="沒有可以重做的步驟")
        e = self.redo_stack.pop()
        self.segs[e["s"]:e["s"] + len(e["old"])] = e["new"]
        self.orig = dict(e["orig1"])
        self.undo_stack.append(e); self.dirty = True
        self.rebuild_tree(e["cur1"] if e["cur1"] is not None else e["s"])
        self.status.config(text=f"已重做:{e['label']}")

    def reseg_all(self):
        self.commit()
        o = self.app.reseg_opts()
        before = len(self.segs)
        self.record(0, len(self.segs), resegment(self.segs, o["reseg_w"], o["reseg_dur"], o["reseg_two"]), "重新斷句")
        self.orig = {i: "" for i in range(len(self.segs))}  # 全部視為已修改
        self.rebuild_tree()
        self.status.config(text=f"重新斷句 {before} → {len(self.segs)} 段"
                                + ("(使用逐字時間)" if self.has_words else "(無逐字時間,依字數估算時間)") + ",記得儲存")

    def split_here(self):
        if self.cur is None: return
        i = self.cur
        text = self.edit.get().replace(NL, "\n")
        p = self.edit.index("insert")
        if not text[:p].strip() or not text[p:].strip():
            return self.status.config(text="請把游標移到要分割的位置(不能在最前或最後)")
        s = self.segs[i]
        orig_text = self.orig.get(i, s["text"])
        le, rs, b = split_time(s, text, p)
        le = min(max(le, s["start"]), s["end"]); rs = min(max(rs, le), s["end"])
        L = dict(start=s["start"], end=le, text=text[:p].strip(), spk=s.get("spk", ""), spk_m=s.get("spk_m", False))
        R = dict(start=rs, end=s["end"], text=text[p:].strip(), spk=s.get("spk", ""), spk_m=s.get("spk_m", False))
        if s.get("words"):
            if b is None: b = sum(1 for w in s["words"] if (w[0] + w[1]) / 2 < le)
            L["words"], R["words"] = s["words"][:b], s["words"][b:]
        self.record(i, i + 1, [L, R], f"分割第 {i + 1} 段")
        self.shift_orig(i, 1); self.orig[i] = orig_text; self.orig[i + 1] = ""
        self.rebuild_tree(i)
        self.status.config(text=f"第 {i + 1} 段已在 {fmt_ts(le)[:-1]} 分割為兩段"
                                + ("" if s.get("words") else "(依字數估算時間,可播放確認)"))

    def merge_next(self):
        self.commit()
        i = self.cur
        if i is None or i + 1 >= len(self.segs): return
        a, b = self.segs[i], self.segs[i + 1]
        m = dict(start=a["start"], end=b["end"], text=join_text(flat(a["text"]), flat(b["text"])))
        m["spk"] = a.get("spk", "") if a.get("spk") == b.get("spk") else ""  # 兩段不同人:合併後不標註
        m["spk_m"] = bool(a.get("spk_m") and b.get("spk_m"))
        if a.get("words") or b.get("words"): m["words"] = (a.get("words") or []) + (b.get("words") or [])
        self.record(i, i + 2, [m], f"合併第 {i + 1}、{i + 2} 段")
        self.orig.setdefault(i, a["text"])
        self.orig.pop(i + 1, None); self.shift_orig(i + 1, -1)
        self.rebuild_tree(i)
        self.status.config(text=f"第 {i + 1}、{i + 2} 段已合併")

    def update_title(self):
        files = [os.path.normcase(f) for f in self.app.lb.get(0, "end")]
        pos = f"  ({files.index(os.path.normcase(self.media)) + 1}/{len(files)})" \
            if self.media and os.path.normcase(self.media) in files else ""
        self.title(f"字幕校對 - {os.path.basename(self.path)}{pos}")

    def nav(self, d):
        r, _, _ = self.app.proof_neighbor(self.media, d)
        if not r:
            return self.status.config(text="清單中沒有" + ("上一個" if d < 0 else "下一個") + "已有字幕的檔案"
                                      if self.media else "這個字幕不在主視窗的檔案清單中,無法切換")
        if not self.confirm_discard(): return
        self.stop_sound()
        self.load(r[1], r[0])

    def row(self, i):
        s = self.segs[i]
        return (i + 1, fmt_ts(s["start"])[:-1], fmt_ts(s["end"])[:-1], self.spk_short(s.get("spk")), s["text"].replace("\n", NL))

    def on_drop(self, paths):
        # 拖入 SRT → 開啟該字幕;拖入影音檔 → 設為播放來源
        srt = [p for p in paths if p.lower().endswith(".srt")]
        media = [p for p in paths if p.lower().endswith(MEDIA_EXT)]
        if srt and self.confirm_discard():
            self.load(srt[0])
        if media:
            self.set_media(media[0])
            self.status.config(text=f"播放來源改為 {os.path.basename(media[0])}")
        if not srt and not media:
            self.status.config(text="只接受 .srt 字幕或影音檔")

    def set_media(self, m):
        self.media = m
        self.media_lbl.config(text=f"媒體: {os.path.basename(m)}" if m else "媒體: 未找到(無法播放)")
        if self.path: self.update_title()
        self.voice_ui()

    def pick_media(self):
        f = filedialog.askopenfilename(parent=self, initialdir=os.path.dirname(self.path or ""),
                                       filetypes=[("音訊/影片", " ".join("*" + e for e in MEDIA_EXT)), ("全部", "*.*")])
        if f: self.set_media(f)

    def open_other(self):
        if not self.confirm_discard(): return
        f = filedialog.askopenfilename(parent=self, filetypes=[("SRT 字幕", "*.srt")],
                                       initialdir=os.path.dirname(self.path or ""))
        if f: self.load(f)

    def save(self):
        self.commit()
        if not self.path: return
        try:
            write_text(self.path, srt_text(self.segs))
            extra = self.spk_save()
            extra += [x for x in (sync_siblings(self.path, self.segs) if self.sync.get() else []) if x not in extra]
            if extra: self.rebuild_tree(self.cur)
        except Exception as e:
            return messagebox.showerror("錯誤", f"儲存失敗: {e}", parent=self)
        self.dirty, self.edited = False, True
        self.ai_persist()
        old = self.bi_refresh()
        self.status.config(text="已儲存" + (f",同步更新 {len(extra)} 個檔案" if extra else "")
                                + (f";雙語字幕是舊的({old[1]}),校對完可按「更新雙語字幕」" if old
                                   else "(存檔後仍可用 Ctrl+Z 復原,復原後再存一次即可)"))

    def bi_refresh(self):
        """雙語字幕是舊的時候顯示「更新雙語字幕」按鈕"""
        old = bi_stale(self.path) if self.path else None
        if old:
            self.btn_bi.config(text="更新雙語字幕" + (f" ({old[0]})" if old[0] else ""))
            self.btn_bi.pack(side="left", padx=6)
        else: self.btn_bi.pack_forget()
        return old

    def bi_update(self):
        self.commit()
        if self.dirty: self.save()
        if self.dirty or not self.path: return False
        if self.app.proc is not None and self.app.proc.poll() is None:
            messagebox.showinfo("提示", "正在轉錄,請等轉錄結束後再更新雙語字幕", parent=self); return False
        self.app.run_ai_job([self.path], dict(fix="off", tr=True, summary=False, tr_keep=True, src=self.media or ""), "更新雙語字幕")
        return True

    def confirm_discard(self):
        self.commit()
        if not self.dirty: return True
        r = messagebox.askyesnocancel("尚未儲存", "字幕已修改,是否先儲存?", parent=self)
        if r is None: return False
        if r: self.save()
        return True

    def on_close(self):
        if not self.confirm_discard(): return
        old = bi_stale(self.path) if self.edited and self.path else None
        busy = (self.app.proc is not None and self.app.proc.poll() is None) or (self.app.ai_thread and self.app.ai_thread.is_alive())
        if old and not busy and messagebox.askyesno("更新雙語字幕", f"雙語字幕還是舊的({old[1]}),現在更新嗎?\n\n"
                                                    + (f"只重翻改過的 {old[0]} 句,其他譯文保留。" if old[0] else "只更新時間與段落,原本的譯文保留。"), parent=self):
            self.bi_update()
        self.stop_sound()
        for p in (self.clip_proc, self.asr_proc):
            kill_tree(p)  # 重新辨識可能啟動了擴充引擎的辨識服務
        self.app.ai_idle()
        if self.ai_win and self.ai_win.winfo_exists(): self.ai_win.close()
        self.destroy()

    # ---------- AI 校正建議 ----------
    def ai_load(self):
        self.ai_items, self.ai_meta = [], {}
        if self.ai_win and self.ai_win.winfo_exists(): self.ai_win.close()
        try:
            d = json.load(open(aifix_path(self.path), encoding="utf-8"))
            self.ai_items, self.ai_meta = list(d.get("items", [])), d
        except Exception:
            pass
        self.mark_ai()
        n = self.ai_count()
        self.btn_ai.config(text=f"AI 校正建議 ({n})..." if n else "AI 校正...")
        if n: self.status.config(text=self.status.cget("text") + f";有 {n} 條 AI 校正建議(紫色),按「AI 校正建議」逐條確認")

    def ai_lookup(self):
        return {(round(s["start"], 2), s["text"]): i for i, s in enumerate(self.segs)}

    def ai_index(self, it, lk=None):
        # 建議對應到哪一段:開始時間與文字都沒變才算(已修改過的段落不再套用舊建議)
        return (lk or self.ai_lookup()).get((round(it["start"], 2), it["old"]))

    def ai_count(self):
        lk = self.ai_lookup()
        return sum(1 for it in self.ai_items if self.ai_index(it, lk) is not None)

    def mark_ai(self):
        lk = self.ai_lookup()
        rows = {self.ai_index(it, lk) for it in self.ai_items} - {None}
        for i in range(len(self.segs)):
            if not self.tree.exists(str(i)): continue
            tags = [t for t in self.tree.item(str(i), "tags") if t != "ai"]
            self.tree.item(str(i), tags=tags + (["ai"] if i in rows else []))
        n = len(rows)
        try: self.btn_ai.config(text=f"AI 校正建議 ({n})..." if n else "AI 校正...")
        except tk.TclError: pass

    def ai_adopt(self, ks):
        self.commit()
        lk = self.ai_lookup()
        ch = {}
        for k in ks:
            it = self.ai_items[k]; i = self.ai_index(it, lk)
            if i is not None and it.get("new"): ch[i] = it["new"]
        if not ch: return self.status.config(text="選取的項目沒有建議寫法(可疑句請播放後手動修改)")
        lo, hi = min(ch), max(ch)
        new = []
        for i in range(lo, hi + 1):
            sg = dict(self.segs[i])
            if i in ch:
                sg["text"] = ch[i]; sg.pop("words", None)  # 文字改了,舊的逐字時間對不上
            new.append(sg)
        old = {i: self.segs[i]["text"] for i in ch}
        self.record(lo, hi + 1, new, f"採用 AI 校正 {len(ch)} 處")
        for i, t in old.items(): self.orig.setdefault(i, t)
        self.rebuild_tree(self.cur if self.cur is not None else lo)
        self.status.config(text=f"已採用 {len(ch)} 處 AI 校正(Ctrl+Z 可復原;記得存檔)")

    def ai_drop(self, ks):
        for k in sorted(ks, reverse=True): self.ai_items.pop(k)
        self.ai_persist(); self.mark_ai()

    def ai_persist(self):
        # 存檔時:已採用 / 已修改 / 略過的建議從檔案移除,全部處理完就刪掉建議檔
        if not self.path: return
        p = aifix_path(self.path)
        lk = self.ai_lookup()
        left = [it for it in self.ai_items if self.ai_index(it, lk) is not None]
        try:
            if left: write_text(p, json.dumps(dict(self.ai_meta, items=left), ensure_ascii=False, indent=1))
            elif os.path.exists(p): os.remove(p)
        except OSError:
            pass

    def ai_open(self):
        if self.ai_count():
            if self.ai_win and self.ai_win.winfo_exists(): return self.ai_win.lift()
            self.ai_win = AiFixWindow(self); return
        self.ai_run()

    def ai_run(self):
        if self.ai_busy or not self.segs: return
        self.commit()
        c = dict(self.app.ai_set)
        self.ai_busy = True; self.btn_ai.config(state="disabled")
        texts, starts, olds = [flat(s["text"]) for s in self.segs], [s["start"] for s in self.segs], [s["text"] for s in self.segs]
        if not self.app.dict_check([self.path], self):
            self.ai_busy = False; self.btn_ai.config(state="normal"); return
        col = collab_info([self.path], c, self.media)
        if not col["on"]:  # 單人直播:主播和提到的人的名字也不能被改掉
            hm = host_member([self.path], self.media)[0]
            if hm: col = dict(col, members=[hm, *mentioned(self.segs, hm)])
        names = list(dict.fromkeys([w for m in col["members"] for w in [m["name"], m["short"]] + m["nick"]] + known_names(self.app.cur_dict_path())))
        self.status.config(text=f"AI 校正中(共 {len(texts)} 段,{AI(c).label()})...")
        log = lambda t: self.after(0, lambda: self.winfo_exists() and self.status.config(text=t))

        def work():
            try:
                ai = AI(c, log)
                fx = ai_fix(ai, texts, names, progress=lambda k, n: log(f"AI 校正中 {k}/{n} 批..."), members=col["members"])
                items = [dict(start=starts[f["i"]], old=olds[f["i"]], new=f["new"], unsure=f["unsure"], why=f.get("why", "")) for f in fx]
                meta = dict(model=ai.label(), created=datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
                err = None
            except Exception as e:
                items, meta, err = [], {}, str(e)
            self.after(0, self.ai_done, items, meta, err)
        threading.Thread(target=work, daemon=True).start()

    def ai_done(self, items, meta, err):
        if not self.winfo_exists(): return
        self.ai_busy = False; self.btn_ai.config(state="normal")
        self.app.ai_idle()
        if err: return self.status.config(text=f"AI 校正失敗:{err}")
        self.ai_items, self.ai_meta = items, meta
        self.ai_persist(); self.mark_ai()
        n = self.ai_count()
        if not n: return self.status.config(text="AI 沒有找到需要修正的地方")
        self.status.config(text=f"AI 提出 {sum(1 for x in items if x['new'])} 條建議、{sum(1 for x in items if not x['new'])} 句可疑")
        self.ai_win = AiFixWindow(self)

    # ---------- 說話者(多人連動) ----------
    def spk_short(self, n):
        return self.spk_lib.get(n) or member_short(n) if n else ""

    def spk_ui(self):
        """有成員名單時才顯示說話者欄與選單"""
        self.spk_lib = {m["name"]: m["short"] for m in load_members()}
        self.tree.config(displaycolumns=("no", "start", "end", "spk", "text") if self.spk_names else ("no", "start", "end", "text"))
        self.spk_cb.config(values=["(不標註)"] + [self.spk_short(n) for n in self.spk_names])
        if self.spk_names: self.spk_fr.pack(side="right", padx=(8, 0))
        else: self.spk_fr.pack_forget()
        self.voice_ui()

    def voice_ui(self):
        """單人直播(不是多人連動)才顯示「加入聲音樣本...」"""
        if self.spk_names or not self.path or collab_info([self.path], self.app.ai_set, self.media)["on"]: self.btn_voice.pack_forget()
        else: self.btn_voice.pack(side="left", before=self.media_lbl)  # 檔名太長時縮短檔名,不擠掉按鈕

    def voice_add(self):
        """單人直播:用這份字幕的時段取樣,預設是標題 / 頻道看得出來的主播"""
        if not self.media: return self.status.config(text="找不到影音檔,請先按「選擇媒體檔」")
        head = gnorm(" ".join(sum((stream_meta([self.path], self.media)[k] for k in ("titles", "channels")), [])))
        name = next((m["name"] for m in load_members() if gnorm(m["name"]) in head), "") or host_from([self.path], self.media)[0]
        VoiceAddWindow(self, self.app, name, [self.media], [dict(s) for s in self.segs],
                       lambda n, k: self.winfo_exists() and self.status.config(text=f"已加入「{n}」的聲音樣本(成員表可以查看)"))

    def spk_show(self):
        n = self.segs[self.cur].get("spk") if self.cur is not None and self.cur < len(self.segs) else ""
        if self.spk_names: self.spk_cb.current(self.spk_names.index(n) + 1 if n in self.spk_names else 0)

    def spk_set(self, k):
        if self.cur is None or not 0 <= k <= len(self.spk_names) or not self.spk_names: return
        self.commit()
        i, n = self.cur, self.spk_names[k - 1] if k else ""
        if self.segs[i].get("spk") == n and self.segs[i].get("spk_m"): return
        self.record(i, i + 1, [dict(self.segs[i], spk=n, spk_m=True)], f"第 {i + 1} 段的說話者"); self.spk_changed = True
        self.tree.item(str(i), values=self.row(i)); self.spk_show()
        self.status.config(text=f"第 {i + 1} 段的說話者:{self.spk_short(n) or '不標註'}")

    def spk_reload(self):
        """成員名單改了:更新欄位與選單"""
        self.spk_names = load_spk(self.path)["members"]
        for s in self.segs:
            if s.get("spk") and s["spk"] not in self.spk_names: s["spk"], s["spk_m"] = "", False
        cur = self.cur; self.commit(); self.spk_ui(); self.rebuild_tree(cur)

    def spk_rename(self, old, new):
        """成員改名:目前字幕的標記、名單與字幕檔上的標註一起換"""
        if old and old != new:
            for st in [self.segs] + [u[k] for u in self.undo_stack + self.redo_stack for k in ("old", "new")]:
                for s in st:
                    if s.get("spk") == old: s["spk"] = new
            d = load_spk(self.path)
            if d["members"]: save_spk(self.path, d)  # 讀的時候已經換成新名字
        if load_spk(self.path)["members"]: self.spk_reload()
        if any(e.get("n") for e in load_spk(self.path)["segs"]) and not self.dirty: write_spk_files(self.path, self.segs, spk_bi_on())

    def spk_apply(self, es):
        """整份標記(可以復原)"""
        self.commit(); cur = self.cur
        self.record(0, len(self.segs), [dict(s, spk=e["n"], spk_m=bool(e.get("m"))) for s, e in zip(self.segs, es)], "標記說話者")
        self.spk_changed = True; self.rebuild_tree(cur)

    def fix_heard_all(self, members):
        self.commit(); cur, new = self.cur, [dict(s) for s in self.segs]
        n = fix_heard(new, members)
        if n:
            for i, (a, b) in enumerate(zip(self.segs, new)):
                if a["text"] != b["text"]: self.orig.setdefault(i, a["text"])
            self.record(0, len(self.segs), new, "修正聽錯的名字"); self.rebuild_tree(cur)
        return n

    def spk_save(self):
        """存檔時寫回標記;分割、合併、重新斷句後沒有標記的段落,依時間從原本的標記補上"""
        if not self.spk_names: return []
        d = load_spk(self.path)
        for s, (n, m) in zip(self.segs, spk_map(self.segs, d["segs"])):
            if "spk" not in s: s["spk"], s["spk_m"] = n, m
        save_spk(self.path, dict(d, members=self.spk_names, segs=[dict(s=s["start"], e=s["end"], n=s.get("spk") or "", **({"m": True} if s.get("spk_m") else {}))
                                                                 for s in self.segs]))
        self.spk_changed = False
        return write_spk_files(self.path, self.segs, spk_bi_on())

    def speakers_open(self, tab=0):
        if not self.path: return
        if self.spk_win and self.spk_win.winfo_exists():
            self.spk_win.nb.select(tab); return self.spk_win.lift()
        self.commit(); self.spk_win = SpeakerWindow(self, tab)

    # ---------- 歌詞補回字幕 ----------
    def lyrics_open(self, songs=None):
        if songs is None:  # 從校對視窗開:讀這個字幕的整理結果裡的歌單
            try: songs = norm_summary(json.load(open(sub_base(self.path) + ".summary.json", encoding="utf-8"))).get("setlist") or []
            except (OSError, ValueError): songs = []
        w = getattr(self, "lyr_win", None)
        if w and w.winfo_exists():
            if songs and not w.songs: w.set_songs(songs)
            return w.lift()
        self.lyr_win = LyricsWindow(self, songs)

    def goto(self, i):
        # 從字幕搜尋跳到指定的段落
        if 0 <= i < len(self.segs):
            self.select(i, play=False)
            self.lift(); self.focus_force()

    # ---------- 用其他模型重新辨識這一段 ----------
    def ensure_asr(self):
        if self.asr_proc and self.asr_proc.poll() is None: return True
        if not os.path.exists(VENV_PY):
            messagebox.showinfo("提示", "重新辨識需要先安裝環境", parent=self); return False
        open(REASR_PATH, "w", encoding="utf-8").write(REASR_CODE)
        self.asr_proc = subprocess.Popen([VENV_PY, "-u", REASR_PATH], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                         stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace",
                                         env=clean_env(), creationflags=NOWIN)
        return True

    def reasr(self):
        if self.cur is None or self.asr_busy: return
        if not self.media:
            return self.status.config(text="找不到對應的媒體檔,請按右上「選擇媒體檔」")
        model = self.reasr_cb.get() or "large-v3"
        lang = LANGS[self.app.lang.current()][1]
        if model in JA_ONLY:
            if lang not in (None, "ja"):
                return self.status.config(text=f"{model} 只能辨識日文,請換一個模型")
            lang = "ja"
        if model in EXT_MODELS and not ext_ready(model):
            return self.status.config(text=f"{model} 尚未安裝,請到主視窗「擴充元件...」安裝")
        if not self.ensure_asr(): return
        self.commit()
        i = self.cur; s = self.segs[i]
        dev, ct = self.app.asr_device()
        path = self.app.cur_dict_path()
        hot_list = load_dict(path)[1] if path else []
        hot = " ".join(hot_list)
        prev = flat(self.segs[i - 1]["text"]) if i > 0 else ""
        req = dict(file=self.media, start=max(s["start"] - 0.2, 0), end=s["end"] + 0.2, model=model, lang=lang,
                   device=dev, compute_type=ct, model_dir=MODEL_DIR, prompt=prev[-120:], hotwords=hot,
                   trad=self.app.trad.get(), dict_path=path, hot_list=hot_list,
                   sep=self.app.sep_mode() if sep_ready() else "off", level=self.app.level.get())
        if model in EXT_MODELS: req["device"] = self.app.ext_device()
        if self.app.haas_mode.get() and (SPEECH.get(model) or {}).get("modes"): req["haas_mode"] = "intended"
        self.asr_busy = True; self.btn_reasr.config(state="disabled")
        self.status.config(text=f"用 {model} 重新辨識第 {i + 1} 段...")

        def work():
            r = {"ok": False, "err": "重新辨識程式已結束"}
            with self.asr_lock:
                try:
                    self.asr_proc.stdin.write(json.dumps(req, ensure_ascii=False) + "\n"); self.asr_proc.stdin.flush()
                    for line in self.asr_proc.stdout:
                        try: d = json.loads(line)
                        except ValueError: continue
                        if d.get("type") == "status":
                            self.after(0, lambda t=d["text"]: self.status.config(text=t))
                        elif d.get("type") == "result":
                            r = d; break
                except Exception as e:
                    r = {"ok": False, "err": str(e)}
            self.after(0, self.reasr_done, i, s, r)
        threading.Thread(target=work, daemon=True).start()

    def reasr_done(self, i, s, r):
        self.asr_busy = False
        try: self.btn_reasr.config(state="normal")
        except tk.TclError: return
        if not r.get("ok"):
            return self.status.config(text=f"重新辨識失敗:{r.get('err')}")
        if i >= len(self.segs) or self.segs[i] is not s and self.segs[i]["start"] != s["start"]:
            return self.status.config(text="字幕在辨識期間被修改過,結果未套用")
        new = r.get("text", "").strip()
        if not new:
            return self.status.config(text=f"{r.get('model')} 在這段沒有辨識出文字")
        self.status.config(text=f"{r.get('model')}({r.get('device')})辨識完成")
        self.reasr_dialog(i, new, r)

    def reasr_dialog(self, i, new, r):
        dlg = tk.Toplevel(self); dlg.title(f"重新辨識結果 - 第 {i + 1} 段"); dlg.transient(self); dlg.grab_set()
        old = flat(self.segs[i]["text"])
        ttk.Label(dlg, text="目前:", foreground="#666").grid(row=0, column=0, sticky="ne", padx=6, pady=4)
        ttk.Label(dlg, text=old, wraplength=px(520), justify="left").grid(row=0, column=1, sticky="w", pady=4)
        ttk.Label(dlg, text=f"{r.get('model')}:", foreground="#0b5394").grid(row=1, column=0, sticky="e", padx=6)
        e = ttk.Entry(dlg, width=64, font=("Microsoft JhengHei UI", 12)); e.insert(0, new)
        e.grid(row=1, column=1, sticky="we", padx=(0, 8), pady=4)
        ttk.Label(dlg, text="可以先修改再採用;採用後可用 Ctrl+Z 復原", foreground="#666").grid(row=2, column=1, sticky="w")
        bar = ttk.Frame(dlg); bar.grid(row=3, column=0, columnspan=2, sticky="e", padx=8, pady=8)

        def use(_=None):
            t = e.get().strip()
            dlg.destroy()
            if not t or t == old: return
            seg = dict(self.segs[i], text=t)
            if r.get("words"): seg["words"] = r["words"]  # 換成新模型的逐字時間,之後分割更準
            else: seg.pop("words", None)  # 擴充引擎沒有逐字時間:舊的逐字時間對不上新文字,不再使用
            self.record(i, i + 1, [seg], f"重新辨識第 {i + 1} 段")
            self.orig.setdefault(i, old)
            self.tree.item(str(i), values=self.row(i), tags=("edited",))
            if self.cur == i:
                self.edit.delete(0, "end"); self.edit.insert(0, t.replace("\n", NL))
            self.status.config(text=f"已採用 {r.get('model')} 的結果(Ctrl+Z 可復原)")
            self.edit.focus_set()
        ttk.Button(bar, text="採用 (Enter)", command=use).pack(side="left")
        ttk.Button(bar, text="取消 (Esc)", command=dlg.destroy).pack(side="left", padx=6)
        install_ime_fix(dlg)
        bind_key(e, "<Return>", use)
        dlg.bind("<Escape>", lambda ev: dlg.destroy())
        e.focus_set(); e.icursor("end")

    # ---------- 編輯 ----------
    def select(self, i, play=None):
        if not (0 <= i < len(self.segs)): return
        iid = str(i)
        self.tree.selection_set(iid); self.tree.focus(iid); self.tree.see(iid)
        self.on_select(play=play)
        self.edit.focus_set(); self.edit.icursor("end")

    def on_select(self, _=None, play=None):
        sel = self.tree.selection()
        if not sel: return
        i = int(sel[0])
        if i == self.cur: return
        self.commit()
        self.cur = i
        self.edit.delete(0, "end"); self.edit.insert(0, self.segs[i]["text"].replace("\n", NL))
        self.show_times(); self.spk_show()
        if self.autoplay.get() if play is None else play:
            self.play()
        else:
            self.stop_sound()

    def commit(self):
        # 把編輯框內容寫回目前這一段
        if self.cur is None: return
        new = self.edit.get().strip().replace(NL, "\n")
        old = self.segs[self.cur]["text"]
        if new != old:
            i = self.cur
            self.record(i, i + 1, [dict(self.segs[i], text=new)], f"修改第 {i + 1} 段")
            self.orig.setdefault(i, old)
            self.tree.item(str(i), values=self.row(i), tags=("edited",))

    def move(self, d):
        if self.cur is None: return "break"
        self.select(self.cur + d)
        return "break"

    def find_next(self):
        q = self.find.get()
        if not q or not self.segs: return
        self.commit()
        start = -1 if self.cur is None else self.cur
        n = len(self.segs)
        for k in range(1, n + 1):
            i = (start + k) % n
            if q in self.segs[i]["text"]:
                return self.select(i)
        self.status.config(text=f"找不到「{q}」")

    def replace_all(self):
        a, b = self.find.get(), self.repl.get()
        if not a: return
        self.commit()
        self.replace_with(lambda t: t.replace(a, b), f"「{a}」→「{b}」")

    def replace_with(self, fn, label):
        new, changed = [], []
        for i, s in enumerate(self.segs):
            t = fn(s["text"])
            if t != s["text"]:
                new.append(dict(s, text=t)); changed.append(i)
            else:
                new.append(s)
        cnt = len(changed)
        if cnt:
            # 只記錄有變動的範圍,一步就能整批復原
            a, b = changed[0], changed[-1] + 1
            self.record(a, b, new[a:b], label)
            for i in changed:
                self.orig.setdefault(i, self.undo_stack[-1]["old"][i - a]["text"])
                self.tree.item(str(i), values=self.row(i), tags=("edited",))
            if self.cur is not None:
                self.edit.delete(0, "end"); self.edit.insert(0, self.segs[self.cur]["text"].replace("\n", NL))
        self.status.config(text=f"{label}:修改了 {cnt} 段")

    def apply_cur_dict(self):
        path = self.app.cur_dict_path()
        if not path: return messagebox.showinfo("提示", "請先在主視窗選擇修正字典", parent=self)
        rules, _, errs = load_dict(path)
        self.commit()
        self.replace_with(lambda t: apply_dict(t, rules), f"套用字典 {os.path.basename(path)}")

    def add_dict_from_edit(self):
        self.commit()
        if self.cur is None: return
        old = self.orig.get(self.cur, "")
        wrong, right = diff_pair(old, self.segs[self.cur]["text"]) if old else ("", "")
        if not wrong:
            # 尚未修改時:在編輯框反白錯字後按 Ctrl+D,反白內容當作錯誤寫法
            try:
                if self.edit.selection_present(): wrong = self.edit.selection_get()
            except tk.TclError:
                pass
        self.add_dict(wrong, right)

    def add_dict(self, wrong, right):
        path = self.app.cur_dict_path() or self.app.new_dict(parent=self)
        if not path: return
        dlg = tk.Toplevel(self); dlg.title("加入修正字典"); dlg.transient(self); dlg.grab_set()
        ttk.Label(dlg, text=f"字典: {os.path.basename(path)}").grid(row=0, column=0, columnspan=2, sticky="w", padx=8, pady=4)
        ttk.Label(dlg, text="錯誤寫法(多種用 | 分隔)").grid(row=1, column=0, sticky="e", padx=6)
        ew = ttk.Entry(dlg, width=40); ew.insert(0, wrong); ew.grid(row=1, column=1, padx=6, pady=2)
        ttk.Label(dlg, text="正確寫法").grid(row=2, column=0, sticky="e", padx=6)
        er = ttk.Entry(dlg, width=40); er.insert(0, right); er.grid(row=2, column=1, padx=6, pady=2)
        hotv = tk.BooleanVar(value=False)
        ttk.Checkbutton(dlg, text="正確寫法同時加為熱詞(人名、專有名詞建議勾選)", variable=hotv).grid(
            row=3, column=0, columnspan=2, sticky="w", padx=8)
        applyv = tk.BooleanVar(value=True)
        ttk.Checkbutton(dlg, text="立即套用到這份字幕的所有段落", variable=applyv).grid(
            row=4, column=0, columnspan=2, sticky="w", padx=8)
        hint = ttk.Label(dlg, text="", wraplength=px(420), justify="left")
        hint.grid(row=5, column=0, columnspan=2, sticky="w", padx=8)
        btn = ttk.Button(dlg, text="確定")
        # 與字典編輯器共用同一套即時檢查
        rows = parse_rows(open(path, encoding="utf-8-sig").read()) if os.path.exists(path) else []

        def form():
            return make_row("替換", ew.get().strip(), er.get().strip(), hotv.get())

        def check(_=None):
            err, warn = check_rule(form(), rows)
            if err: hint.config(text="✗ " + ";".join(err), foreground="#c00000")
            elif warn: hint.config(text="⚠ " + ";".join(warn), foreground="#b36b00")
            else: hint.config(text="✓ 格式正確", foreground="#2e7d32")
            btn.config(state="disabled" if err else "normal")
            return not err

        def ok(_=None):
            if not check(): return dlg.bell()
            r0 = form(); w, r = r0["wrong"], r0["right"]
            append_rule(path, r0)
            dlg.destroy()
            if applyv.get():
                rules = [(x.strip(), r) for x in w.split("|") if x.strip()]
                self.replace_with(lambda t: apply_dict(t, rules), f"已加入字典並套用「{w}」→「{r}」")
            else:
                self.status.config(text=f"已加入字典「{w}」→「{r}」")
            self.edit.focus_set()
        btn.config(command=ok); btn.grid(row=6, column=1, sticky="e", padx=6, pady=6)
        install_ime_fix(dlg)
        for e in (ew, er): e.bind("<KeyRelease>", check)
        for e in (ew, er): bind_key(e, "<Return>", ok)  # 避開輸入法選字的 Enter
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        check()
        (er if wrong else ew).focus_set()

    # ---------- 播放 ----------
    def ensure_clip(self):
        if self.clip_proc and self.clip_proc.poll() is None:
            return True
        if not os.path.exists(VENV_PY):
            messagebox.showinfo("提示", "播放需要先安裝環境", parent=self); return False
        open(CLIP_PATH, "w", encoding="utf-8").write(CLIP_CODE)
        self.clip_proc = subprocess.Popen([VENV_PY, "-u", CLIP_PATH], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                          stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                                          env=clean_env(), creationflags=NOWIN)
        return True

    def clip_range(self):
        # 這一段的播放範圍 = 字幕時間前後各延伸一點
        try: pad = float(self.pad.get())
        except ValueError: pad = 0.3
        s = self.segs[self.cur]
        return max(s["start"] - pad, 0), s["end"] + pad

    def play(self, start_at=None):
        """播放目前這段;start_at = 從哪個時間點開始(暫停後繼續、點進度條時使用),不給就從頭"""
        if self.cur is None: return
        if not self.media:
            return self.status.config(text="找不到對應的媒體檔,請按右上「選擇媒體檔」")
        if not self.ensure_clip(): return
        a, b = self.clip_range()
        t = a if start_at is None else min(max(start_at, a), max(b - 0.05, a))
        self.silence()
        self.pb = dict(a=a, b=b, off=t, t0=None, paused=None, seg=self.cur)
        self.play_id += 1
        pid, out = self.play_id, os.path.join(APP_DIR, f"clip_{self.play_id % 2}.wav")
        req = dict(file=self.media, start=t, end=b, out=out,
                   gain=self.vol_value() / 100, norm=self.norm.get())
        self.status.config(text=f"讀取音訊 {fmt_ts(t)[:-4]} ...")
        self.draw_progress()

        def work():
            with self.clip_lock:
                try:
                    self.clip_proc.stdin.write(json.dumps(req, ensure_ascii=False) + "\n")
                    self.clip_proc.stdin.flush()
                    r = json.loads(self.clip_proc.stdout.readline() or '{"ok":false,"err":"播放程序已結束"}')
                except Exception as e:
                    r = {"ok": False, "err": str(e)}
            self.after(0, lambda: self._played(pid, out, r))
        threading.Thread(target=work, daemon=True).start()

    def _played(self, pid, out, r):
        if pid != self.play_id: return  # 已切換到其他段,忽略舊結果
        if not r.get("ok"):
            self.pb = None; self.draw_progress()
            return self.status.config(text=f"播放失敗: {r.get('err')}")
        try:
            import winsound
            winsound.PlaySound(out, winsound.SND_FILENAME | winsound.SND_ASYNC)
            self.status.config(text=f"播放第 {self.cur + 1} 段")
        except Exception as e:
            self.status.config(text=f"播放失敗: {e}")
        if self.pb:
            self.pb["t0"] = time.monotonic()  # 以開始播放的時刻推算目前位置
            self.tick()

    def position(self):
        """目前的播放位置(影片時間,秒);沒有在播放也沒有暫停時回傳 None"""
        p = self.pb
        if not p: return None
        if p["paused"] is not None: return p["paused"]
        if p["t0"] is None: return p["off"]
        return min(p["off"] + time.monotonic() - p["t0"], p["b"])

    def tick(self):
        # 播放中定時更新進度條;播完自動回到停止狀態
        self.tick_id = None
        p = self.pb
        if p and p["paused"] is None and p["t0"] is not None:
            if self.position() >= p["b"]:
                self.pb = None
            else:
                self.tick_id = self.after(40, self.tick)
        self.draw_progress()

    def draw_progress(self):
        c = self.prog
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        p = self.pb
        self.btn_pause.config(text="▶ 繼續 (F6)" if p and p["paused"] is not None else "⏸ 暫停 (F6)")
        if self.cur is None or self.cur >= len(self.segs) or w <= 2:
            return self.pos_lbl.config(text="")
        a, b = (p["a"], p["b"]) if p else self.clip_range()
        s = self.segs[self.cur]
        x = lambda t: (t - a) / max(b - a, 1e-6) * w
        c.create_rectangle(x(s["start"]), 0, x(s["end"]), h, fill="#dce9f7", outline="")  # 字幕本身的時間範圍
        pos = self.position()
        if pos is not None:
            c.create_rectangle(0, 0, x(pos), h, fill="#4a90d9", outline="", stipple="gray50")
            c.create_line(x(pos), 0, x(pos), h, fill="#c00000", width=max(px(2), 1))
            state = "暫停" if p["paused"] is not None else "播放"
            self.pos_lbl.config(text=f"{state} {fmt_ts(pos)[3:-1]} / {fmt_ts(b)[3:-1]}")
        else:
            self.pos_lbl.config(text=f"長度 {s['end'] - s['start']:.2f} 秒")

    def seek_click(self, e):
        if self.cur is None: return
        a, b = (self.pb["a"], self.pb["b"]) if self.pb else self.clip_range()
        self.play(start_at=a + (b - a) * min(max(e.x / max(self.prog.winfo_width(), 1), 0), 1))

    def pause_toggle(self):
        p = self.pb
        if p and p["paused"] is None and p["t0"] is not None:  # 播放中 → 暫停,記住停在哪裡
            pos = self.position()
            self.silence()
            p["paused"] = pos
            self.draw_progress()
            self.status.config(text=f"已暫停在 {fmt_ts(pos)[:-1]}(F6 繼續、F7/F8 把這個位置設為開始/結束)")
        elif p and p["paused"] is not None:  # 暫停中 → 從停下的位置接著播
            self.play(start_at=p["paused"])
        else:
            self.play()

    def silence(self):
        # 只停止聲音與進度更新,不改變暫停位置等狀態
        if self.tick_id is not None:
            try: self.after_cancel(self.tick_id)
            except Exception: pass
            self.tick_id = None
        try:
            import winsound
            winsound.PlaySound(None, 0)
        except Exception:
            pass

    def stop_sound(self):
        self.silence()
        self.play_id += 1  # 讓還在讀取中的音訊不要接著播出來
        self.pb = None
        try: self.draw_progress()
        except tk.TclError: pass

    def vol_value(self):
        try: return min(max(int(float(self.vol_spin.get())), 0), 400)
        except (ValueError, tk.TclError): return 100

    def vol_changed(self, replay=True):
        # 音量/自動音量改變:記住設定(新開的校對視窗沿用),並重播目前這段讓你立刻聽到效果
        v = self.vol_value()
        self.vol.set(v)
        self.app.proof_vol, self.app.proof_norm = v, self.norm.get()
        if replay and self.cur is not None and self.media:
            self.play(start_at=self.position())  # 播放或暫停中就從目前位置接著播,否則從頭

    # ---------- 時間調整 ----------
    def show_times(self):
        for k, e in self.time_entry.items():
            e.delete(0, "end")
            if self.cur is not None and self.cur < len(self.segs):
                e.insert(0, fmt_ts(self.segs[self.cur][k]))

    def set_times(self, start=None, end=None, label="調整時間"):
        """修改目前這段的開始/結束時間;勾選「自動推開相鄰段」時連同前後段一起調整,整個動作算一步復原"""
        self.commit()
        i = self.cur
        if i is None: return False
        s = self.segs[i]
        ns = s["start"] if start is None else max(round(start, 3), 0.0)
        ne = s["end"] if end is None else round(end, 3)
        def fail(msg):
            self.status.config(text=msg); self.show_times(); return False
        if ne - ns < 0.05:
            return fail("結束時間必須晚於開始時間(至少 0.05 秒)")
        a, b, new, note = i, i + 1, [dict(s, start=ns, end=ne)], ""
        pv = self.segs[i - 1] if i > 0 else None
        nx = self.segs[i + 1] if i + 1 < len(self.segs) else None
        if pv and ns < pv["end"]:
            if self.ripple.get():
                if ns - pv["start"] < 0.05: return fail("開始時間不能早於前一段的開始時間")
                new.insert(0, dict(pv, end=ns)); a = i - 1; note += f",前一段結束改為 {fmt_ts(ns)[:-1]}"
            else:
                note += f"  ⚠ 與前一段重疊 {pv['end'] - ns:.2f} 秒"
        if nx and ne > nx["start"]:
            if self.ripple.get():
                if nx["end"] - ne < 0.05: return fail("結束時間不能晚於下一段的結束時間")
                new.append(dict(nx, start=ne)); b = i + 2; note += f",下一段開始改為 {fmt_ts(ne)[:-1]}"
            else:
                note += f"  ⚠ 與下一段重疊 {ne - nx['start']:.2f} 秒"
        if new == self.segs[a:b]:
            self.show_times(); return True
        texts = [x["text"] for x in self.segs[a:b]]
        self.record(a, b, new, label)
        for k in range(a, b):
            self.orig.setdefault(k, texts[k - a])
            self.tree.item(str(k), values=self.row(k), tags=("edited",))
        self.show_times(); self.draw_progress()
        self.status.config(text=f"第 {i + 1} 段 {label}:{fmt_ts(ns)[:-1]} → {fmt_ts(ne)[:-1]}{note}")
        return True

    def apply_time_entry(self, key):
        # 時間輸入框按 Enter 或離開時套用;可輸入 時:分:秒,毫秒、分:秒 或純秒數
        if self.cur is None or self.cur >= len(self.segs): return
        raw = self.time_entry[key].get().strip()
        try:
            t = 0.0
            for part in raw.replace(",", ".").replace("：", ":").split(":"):
                t = t * 60 + float(part)
        except ValueError:
            self.status.config(text=f"看不懂的時間格式「{raw}」,請用 時:分:秒,毫秒(例 00:01:23,450)或秒數(例 83.45)")
            return self.show_times()
        if abs(t - self.segs[self.cur][key]) < 0.0005: return self.show_times()
        self.set_times(**{key: t}, label="修改" + ("開始" if key == "start" else "結束") + "時間")

    def nudge(self, key, d):
        if self.cur is None: return
        self.set_times(**{key: self.segs[self.cur][key] + d},
                       label=("開始" if key == "start" else "結束") + f"時間 {d:+.1f} 秒")

    def set_from_pos(self, key):
        pos = self.position()
        if pos is None:
            return self.status.config(text="請先播放,聽到要的位置時按 F6 暫停(或直接按 F7/F8),再設定時間")
        self.set_times(**{key: pos}, label="設為" + ("開始" if key == "start" else "結束"))

    def shift_dialog(self):
        self.commit()
        if not self.segs: return
        dlg = tk.Toplevel(self); dlg.title("整份字幕平移"); dlg.transient(self); dlg.grab_set()
        ttk.Label(dlg, text="平移秒數(正數 = 字幕延後出現,負數 = 提前)").grid(row=0, column=0, columnspan=2, sticky="w", padx=8, pady=(8, 2))
        ev = ttk.Entry(dlg, width=12); ev.insert(0, "0.0"); ev.grid(row=1, column=0, sticky="w", padx=8)
        ttk.Label(dlg, text="秒").grid(row=1, column=1, sticky="w")
        scope = tk.StringVar(value="all")
        ttk.Radiobutton(dlg, text="全部字幕", variable=scope, value="all").grid(row=2, column=0, columnspan=2, sticky="w", padx=8, pady=(6, 0))
        n = (self.cur or 0) + 1
        ttk.Radiobutton(dlg, text=f"從目前這段(第 {n} 段)到最後", variable=scope, value="from").grid(
            row=3, column=0, columnspan=2, sticky="w", padx=8)
        hint = ttk.Label(dlg, text="", foreground="#c00000", wraplength=px(360), justify="left")
        hint.grid(row=4, column=0, columnspan=2, sticky="w", padx=8)

        def ok():
            try: d = float(ev.get().strip())
            except ValueError: return hint.config(text="請輸入數字,例如 1.5 或 -0.8")
            err = self.shift_all(d, (self.cur or 0) if scope.get() == "from" else 0)
            if err: return hint.config(text=err)
            dlg.destroy(); self.edit.focus_set()
        ttk.Button(dlg, text="確定", command=ok).grid(row=5, column=1, sticky="e", padx=8, pady=8)
        bind_key(ev, "<Return>", ok)
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        install_ime_fix(dlg)
        ev.focus_set(); ev.selection_range(0, "end")

    def shift_all(self, d, first=0):
        """從第 first 段起全部平移 d 秒(一步復原);不合理時回傳錯誤訊息"""
        if abs(d) < 0.0005: return "平移秒數是 0,沒有變化"
        lo = self.segs[first - 1]["end"] if first > 0 else 0.0
        if self.segs[first]["start"] + d < lo - 0.0005:
            most = self.segs[first]["start"] - lo
            return f"提前太多:會" + ("蓋到前一段" if first > 0 else "早於影片開頭") + f",最多可提前 {most:.2f} 秒"
        new = []
        for s in self.segs[first:]:
            t = dict(s, start=round(max(s["start"] + d, 0), 3), end=round(s["end"] + d, 3))
            if s.get("words"):
                t["words"] = [[round(w[0] + d, 3), round(w[1] + d, 3), w[2]] for w in s["words"]]
            new.append(t)
        texts = [s["text"] for s in self.segs[first:]]
        self.record(first, len(self.segs), new, f"平移 {d:+.2f} 秒")
        for k, t in enumerate(texts): self.orig.setdefault(first + k, t)
        self.rebuild_tree(self.undo_stack[-1]["cur0"] or 0)
        self.status.config(text=f"第 {first + 1} 段起共 {len(new)} 段平移 {d:+.2f} 秒(Ctrl+Z 可復原)")
        return None


# ---------- 輸入網址直接轉錄(yt-dlp) ----------
COOKIE_MODES = [("不使用", None), ("從 Chrome 讀取", "chrome"), ("從 Edge 讀取", "edge"),
                ("從 Firefox 讀取", "firefox"), ("從 Brave 讀取", "brave"), ("使用 cookies.txt 檔案", "file")]


def sub_langs(lang, auto):
    """yt-dlp 的 --sub-langs:依轉錄語言挑字幕;自動偵測時抓全部人工字幕,自動字幕只抓原文"""
    if lang == "zh": return "zh-TW,zh-Hant,zh-HK,zh.*,-live_chat"
    if lang: return f"{lang},{lang}-.*,{lang}_.*,-live_chat"
    return ("all,-live_chat" if not auto else ".*-orig,-live_chat")


TOOLS_DIR = os.path.join(APP_DIR, "tools")  # 「下載」按鈕預設放 yt-dlp / deno 的位置
YTDLP_DL = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/"
DENO_DL = "https://github.com/denoland/deno/releases/latest/download/"


def exe_name(n):
    return n + (".exe" if os.name == "nt" else "")


def ytdlp_path(dl_set):
    p = ((dl_set or {}).get("ytdlp_path") or "").strip().strip('"')
    return p if p and os.path.isfile(p) else ""


def deno_path(dl_set):
    """deno(YouTube 解簽章用的 JS 執行環境):有指定就用指定的;沒指定時找 yt-dlp 同一個資料夾,再找 PATH"""
    p = ((dl_set or {}).get("deno_path") or "").strip().strip('"')
    if p: return p if os.path.isfile(p) else ""
    y = ytdlp_path(dl_set)
    if y and os.path.isfile(os.path.join(os.path.dirname(y), exe_name("deno"))):
        return os.path.join(os.path.dirname(y), exe_name("deno"))
    return shutil.which("deno") or ""


def ytdlp_env(dl_set=None):
    # 把 deno 的資料夾放在 PATH 最前面:yt-dlp 會自動使用 PATH 上的 deno(新舊版 yt-dlp 都適用)
    env = clean_env()
    d = deno_path(dl_set)
    if d: env["PATH"] = os.path.dirname(d) + os.pathsep + env.get("PATH", "")
    return env


def tool_version(cmd):
    try:
        r = subprocess.run(cmd + ["--version"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=30, env=clean_env(), creationflags=NOWIN)
        return (r.stdout or r.stderr).strip().splitlines()[0] if r.returncode == 0 else ""
    except Exception:
        return ""


def http_get(url, dest=None, progress=None, timeout=60):
    """下載(GitHub);dest 有給就存檔並回傳 SHA-256,沒給就回傳文字"""
    req = urllib.request.Request(url, headers={"User-Agent": "FWhisperGUI"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        if not dest: return r.read().decode("utf-8", "replace")
        total, got, h = int(r.headers.get("Content-Length") or 0), 0, hashlib.sha256()
        with open(dest, "wb") as f:
            while True:
                b = r.read(1 << 16)
                if not b: break
                f.write(b); h.update(b); got += len(b)
                if progress: progress(got, total)
    return h.hexdigest()


def sha_from(text, name=None):
    # SHA2-256SUMS / .sha256sum:找對應檔名那一行的雜湊(只有一行時直接用)
    lines = [l.split() for l in (text or "").splitlines() if l.strip()]
    for l in lines:
        if name and len(l) >= 2 and l[-1].lstrip("*") == name: return l[0].lower()
    return lines[0][0].lower() if len(lines) == 1 and re.fullmatch(r"[0-9a-fA-F]{64}", lines[0][0]) else ""


def install_ytdlp(folder, progress=None):
    """下載 yt-dlp 官方執行檔(GitHub Releases,核對 SHA2-256SUMS)到 folder;回傳路徑"""
    os.makedirs(folder, exist_ok=True)
    name = exe_name("yt-dlp")
    want = sha_from(http_get(YTDLP_DL + "SHA2-256SUMS"), name)
    if not want: raise RuntimeError("讀不到 yt-dlp 的 SHA2-256SUMS,已取消")
    tmp = os.path.join(folder, name + ".download")
    got = http_get(YTDLP_DL + name, tmp, progress, timeout=300)
    if got != want:
        os.remove(tmp); raise RuntimeError("yt-dlp 檔案雜湊不符,已取消")
    dest = os.path.join(folder, name)
    os.replace(tmp, dest)
    if os.name != "nt": os.chmod(dest, 0o755)
    return dest


def install_deno(folder, progress=None):
    """下載 deno 官方執行檔(GitHub Releases 的 zip,有 .sha256sum 就核對)到 folder;回傳 (路徑, 有沒有核對)"""
    os.makedirs(folder, exist_ok=True)
    asset = "deno-x86_64-pc-windows-msvc.zip" if os.name == "nt" else "deno-x86_64-unknown-linux-gnu.zip"
    try: want = sha_from(http_get(DENO_DL + asset + ".sha256sum"), asset)
    except Exception: want = ""
    tmp = os.path.join(folder, asset + ".download")
    got = http_get(DENO_DL + asset, tmp, progress, timeout=600)
    if want and got != want:
        os.remove(tmp); raise RuntimeError("deno 檔案雜湊不符,已取消")
    import zipfile
    name = exe_name("deno")
    with zipfile.ZipFile(tmp) as z:
        member = next((m for m in z.namelist() if os.path.basename(m) == name), None)
        if not member: raise RuntimeError("deno 壓縮檔裡沒有 " + name)
        with z.open(member) as src, open(os.path.join(folder, name + ".new"), "wb") as out: shutil.copyfileobj(src, out)
    os.remove(tmp)
    dest = os.path.join(folder, name)
    os.replace(dest + ".new", dest)
    if os.name != "nt": os.chmod(dest, 0o755)
    return dest, bool(want)


def ytdlp_cmd(dl_set=None):
    """yt-dlp 的執行方式:有指定執行檔就用指定的;其次共用執行環境裡的套件,再其次系統 PATH 上的 yt-dlp"""
    p = ytdlp_path(dl_set)
    if p: return [p]
    if os.path.exists(VENV_PY):
        r = subprocess.run([VENV_PY, "-c", "import yt_dlp"], capture_output=True, env=clean_env(), creationflags=NOWIN)
        if r.returncode == 0: return [VENV_PY, "-m", "yt_dlp"]
    exe = shutil.which("yt-dlp")
    return [exe] if exe else None


def cookie_args(dl_set):
    # 沿用「加入網址」視窗的 cookies 設定(會員影片要用)
    mode = dict(COOKIE_MODES).get((dl_set or {}).get("cookie"))
    if mode == "file" and (dl_set.get("cookie_file") or "").strip(): return ["--cookies", dl_set["cookie_file"].strip()]
    return ["--cookies-from-browser", mode] if mode and mode != "file" else []


class UrlDialog(tk.Toplevel):
    """貼上影片 / 直播存檔網址,用 yt-dlp 下載音訊(與字幕)後加入轉錄清單"""

    def __init__(self, app):
        super().__init__(app)
        self.app, self.proc, self.files = app, None, []
        self.withdraw(); self.title("加入網址")
        self.build()
        install_ime_fix(self)
        fit_window(self, 760, 560, parent=app, min_w=520, min_h=380)
        self.deiconify()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def build(self):
        pad = dict(padx=8, pady=3)
        s = self.app.dl_set
        ttk.Label(self, text="網址(一行一個;支援 YouTube、TwitCasting、Twitch 等 yt-dlp 支援的網站,播放清單會整份下載)").pack(anchor="w", **pad)
        self.urls = tk.Text(self, height=4, wrap="none"); self.urls.pack(fill="x", **pad)
        g = ttk.Frame(self); g.pack(fill="x", **pad)
        ttk.Label(g, text="下載到").grid(row=0, column=0, sticky="e")
        self.dir = ttk.Entry(g, width=56); self.dir.grid(row=0, column=1, sticky="we", padx=4)
        self.dir.insert(0, s.get("dir") or self.app.outdir.get().strip())
        ttk.Button(g, text="瀏覽", command=self.pick_dir).grid(row=0, column=2)
        ttk.Label(g, text="Cookies").grid(row=1, column=0, sticky="e", pady=2)
        self.cookie = ttk.Combobox(g, values=[m[0] for m in COOKIE_MODES], state="readonly", width=22)
        self.cookie.set(s.get("cookie", COOKIE_MODES[0][0])); self.cookie.grid(row=1, column=1, sticky="w", padx=4)
        self.cookie.bind("<<ComboboxSelected>>", lambda e: self.on_cookie())
        self.cfile = ttk.Entry(g, width=40); self.cfile.insert(0, s.get("cookie_file", ""))
        self.cfile_btn = ttk.Button(g, text="選擇檔案", command=self.pick_cookie)
        g.columnconfigure(1, weight=1)
        Tip(self.cookie, "會員限定或需要登入的影片才需要。從瀏覽器讀取時,該瀏覽器最好先關閉(Chrome 開著時可能讀不到)")
        t = ttk.LabelFrame(self, text="工具(各自指定位置;留空 = 自動尋找)"); t.pack(fill="x", **pad)
        self.tool = {}
        for r, (k, label, tip) in enumerate((
                ("ytdlp", "yt-dlp", "yt-dlp 執行檔(yt-dlp.exe)。留空 = 用「安裝 / 修復環境」裝的版本,再找 PATH;\n"
                                    "可以指向其他工具(例如 yt-dlp-easydownloader)的 yt-dlp.exe,大家共用同一份"),
                ("deno", "deno", "YouTube 解簽章用的 JS 執行環境(新版 yt-dlp 抓 YouTube 需要)。\n"
                                 "留空 = 跟 yt-dlp 放在同一個資料夾的 deno.exe,再找 PATH"))):
            ttk.Label(t, text=label).grid(row=r * 2, column=0, sticky="e", padx=4)
            e = ttk.Entry(t, width=50); e.grid(row=r * 2, column=1, sticky="we", padx=4, pady=(2, 0))
            e.insert(0, s.get(k + "_path", ""))
            e.bind("<FocusOut>", lambda ev: (self.remember(), self.refresh_tools()))
            ttk.Button(t, text="瀏覽", command=lambda k=k: self.pick_tool(k)).grid(row=r * 2, column=2)
            bd = ttk.Button(t, text="下載", command=lambda k=k: self.get_tool(k, False)); bd.grid(row=r * 2, column=3, padx=2)
            bu = ttk.Button(t, text="更新", command=lambda k=k: self.get_tool(k, True)); bu.grid(row=r * 2, column=4)
            help_icon(t, tip).grid(row=r * 2, column=5, padx=3)
            lb = ttk.Label(t, text="", foreground="#666"); lb.grid(row=r * 2 + 1, column=1, columnspan=5, sticky="w", padx=4)
            self.tool[k] = dict(entry=e, lbl=lb, btns=(bd, bu))
        t.columnconfigure(1, weight=1)
        self.subs = tk.BooleanVar(value=s.get("subs", True)); self.auto_subs = tk.BooleanVar(value=s.get("auto_subs", False))
        self.autostart = tk.BooleanVar(value=s.get("autostart", False))
        o = ttk.Frame(self); o.pack(fill="x", **pad)
        cb = ttk.Checkbutton(o, text="一併下載字幕(有人工字幕時轉錄會直接使用)", variable=self.subs); cb.pack(anchor="w")
        Tip(cb, "下載影片本身的字幕,存在音訊旁邊(標題.ja.vtt 等)。\n要讓轉錄直接使用,主視窗第 3 區的「已有字幕時直接使用」需勾選")
        ttk.Checkbutton(o, text="也下載 YouTube 自動產生的字幕(準確度通常比 Whisper 低)", variable=self.auto_subs).pack(anchor="w")
        ttk.Checkbutton(o, text="下載完自動開始轉錄", variable=self.autostart).pack(anchor="w")
        bar = ttk.Frame(self); bar.pack(side="bottom", fill="x", **pad)
        self.btn_go = ttk.Button(bar, text="下載並加入清單", command=self.start); self.btn_go.pack(side="left")
        self.btn_stop = ttk.Button(bar, text="停止", command=self.stop, state="disabled"); self.btn_stop.pack(side="left", padx=4)
        ttk.Button(bar, text="關閉", command=self.on_close).pack(side="right")
        self.status = ttk.Label(self, text="", foreground="#0b5394"); self.status.pack(side="bottom", anchor="w", **pad)
        self.log = tk.Text(self, height=6, state="disabled", wrap="word"); self.log.pack(fill="both", expand=True, **pad)
        self.on_cookie()
        self.refresh_tools()

    def on_cookie(self):
        if dict(COOKIE_MODES).get(self.cookie.get()) == "file":
            self.cfile.grid(row=1, column=1, sticky="e", padx=4); self.cfile_btn.grid(row=1, column=2)
        else:
            self.cfile.grid_remove(); self.cfile_btn.grid_remove()

    def pick_dir(self):
        d = filedialog.askdirectory(parent=self)
        if d: self.dir.delete(0, "end"); self.dir.insert(0, d)

    def pick_cookie(self):
        f = filedialog.askopenfilename(parent=self, filetypes=[("cookies.txt", "*.txt"), ("全部", "*.*")])
        if f: self.cfile.delete(0, "end"); self.cfile.insert(0, f)

    def logp(self, s):
        self.log.configure(state="normal"); self.log.insert("end", s + "\n"); self.log.see("end"); self.log.configure(state="disabled")

    def ytdlp(self):
        return ytdlp_cmd(self.app.dl_set)

    def remember(self):
        self.app.dl_set.update(dir=self.dir.get().strip(), cookie=self.cookie.get(), cookie_file=self.cfile.get().strip(),
                               subs=self.subs.get(), auto_subs=self.auto_subs.get(), autostart=self.autostart.get(),
                               ytdlp_path=self.tool["ytdlp"]["entry"].get().strip().strip('"'),
                               deno_path=self.tool["deno"]["entry"].get().strip().strip('"'))

    # ---- 工具:yt-dlp / deno 的位置、下載、更新 ----
    def pick_tool(self, k):
        name = exe_name("yt-dlp" if k == "ytdlp" else "deno")
        f = filedialog.askopenfilename(parent=self, title=f"選擇 {name}", filetypes=[(name, name), ("執行檔", "*.exe"), ("全部", "*.*")])
        if f:
            e = self.tool[k]["entry"]; e.delete(0, "end"); e.insert(0, os.path.normpath(f))
            self.remember(); self.refresh_tools()

    def refresh_tools(self):
        """顯示實際會用到的 yt-dlp / deno 與版本(背景查,不卡畫面)"""
        ds = dict(self.app.dl_set)

        def work():
            y = ytdlp_cmd(ds)
            yv = tool_version(y) if y else ""
            ytxt = (f"使用:{y[-1] if len(y) == 1 else '安裝 / 修復環境裡的 yt-dlp'}  版本 {yv or '?'}" if y
                    else "找不到 yt-dlp:按「下載」取得官方執行檔")
            d = deno_path(ds)
            dv = tool_version([d]) if d else ""
            dtxt = (f"使用:{d}  {dv}" if d else "找不到 deno:抓 YouTube 可能失敗,按「下載」放到 yt-dlp 同一個資料夾")
            self.after(0, lambda: self.winfo_exists() and (self.tool["ytdlp"]["lbl"].config(text=ytxt),
                                                            self.tool["deno"]["lbl"].config(text=dtxt)))
        threading.Thread(target=work, daemon=True).start()

    def tool_folder(self, k):
        # 下載到哪裡:已指定的檔案所在資料夾;deno 沒指定時跟 yt-dlp 放一起;都沒有時放程式資料夾的 tools
        p = self.tool[k]["entry"].get().strip().strip('"')
        if p: return os.path.dirname(p) or TOOLS_DIR
        if k == "deno":
            y = ytdlp_path(self.app.dl_set)
            if y: return os.path.dirname(y)
        return TOOLS_DIR

    def get_tool(self, k, update):
        self.remember()
        for t in self.tool.values():
            for b in t["btns"]: b.config(state="disabled")
        lbl = self.tool[k]["lbl"]
        prog = lambda got, total: self.after(0, lambda: lbl.config(
            text=f"下載中 {got / 1024 ** 2:.1f}" + (f" / {total / 1024 ** 2:.1f} MB" if total else " MB")))
        ds, folder = dict(self.app.dl_set), self.tool_folder(k)

        def work():
            try:
                if k == "ytdlp":
                    cur = ytdlp_cmd(ds)
                    if update and cur and len(cur) > 1:  # 安裝 / 修復環境裡的套件:用 pip 更新
                        r = subprocess.run([VENV_PY, "-m", "pip", "install", "-U", "yt-dlp[default]"], capture_output=True,
                                           text=True, encoding="utf-8", errors="replace", env=clean_env(), creationflags=NOWIN)
                        msg, path = ("yt-dlp 已更新" if r.returncode == 0 else "更新失敗:" + (r.stdout + r.stderr).strip()[-200:]), None
                    else:
                        path = install_ytdlp(folder, prog); msg = f"已下載 yt-dlp → {path}"
                else:
                    path, checked = install_deno(folder, prog)
                    msg = f"已下載 deno → {path}" + ("" if checked else "(官方沒有提供校驗檔,未核對雜湊)")
                err = None
            except Exception as e:
                path, msg, err = None, "", str(e)
            self.after(0, self.tool_done, k, path, msg, err)
        threading.Thread(target=work, daemon=True).start()

    def tool_done(self, k, path, msg, err):
        if not self.winfo_exists(): return
        for t in self.tool.values():
            for b in t["btns"]: b.config(state="normal")
        if err:
            self.tool[k]["lbl"].config(text=f"失敗:{err}"); return self.logp(f"{k} 下載失敗:{err}")
        e = self.tool[k]["entry"]
        if path and (k == "ytdlp" or e.get().strip()):  # deno 下載到 yt-dlp 旁邊時維持留空(預設就會找到)
            e.delete(0, "end"); e.insert(0, path)
        self.remember(); self.app.save_settings()
        self.logp(msg); self.refresh_tools()

    def build_cmd(self, base, urls, out_dir):
        lang = LANGS[self.app.lang.current()][1]
        tmpl = os.path.join(out_dir, "%(upload_date>%Y%m%d|)s %(title).90B [%(id)s].%(ext)s")
        cmd = base + ["--newline", "--progress", "--no-simulate", "--encoding", "utf-8", "--no-mtime",
                      "-f", "bestaudio[ext=m4a]/bestaudio/best", "-o", tmpl,
                      "--print", "after_move:FWFILE:%(filepath)s"]
        if self.subs.get():
            cmd += ["--write-subs", "--sub-format", "vtt/srt/best", "--sub-langs", sub_langs(lang, self.auto_subs.get())]
            if self.auto_subs.get(): cmd += ["--write-auto-subs"]
        mode = dict(COOKIE_MODES).get(self.cookie.get())
        if mode == "file" and self.cfile.get().strip(): cmd += ["--cookies", self.cfile.get().strip()]
        elif mode and mode != "file": cmd += ["--cookies-from-browser", mode]
        return cmd + urls

    def start(self):
        urls = [u.strip() for u in self.urls.get("1.0", "end").split() if u.strip()]
        if not urls: return self.status.config(text="請先貼上網址")
        out_dir = self.dir.get().strip()
        if not out_dir:
            self.pick_dir(); out_dir = self.dir.get().strip()
            if not out_dir: return self.status.config(text="請選擇下載位置")
        self.remember()
        base = self.ytdlp()
        if not base:
            return messagebox.showinfo("需要 yt-dlp", "找不到 yt-dlp:請按上方「工具」區 yt-dlp 的「下載」,"
                                                    "或指定 yt-dlp.exe 的位置", parent=self)
        if any("youtu" in u for u in urls) and not deno_path(self.app.dl_set):
            self.logp("提醒:找不到 deno,新版 yt-dlp 抓 YouTube 可能失敗;可以按「工具」區 deno 的「下載」")
        os.makedirs(out_dir, exist_ok=True)
        self.remember(); self.files = []
        cmd = self.build_cmd(base, urls, out_dir)
        self.btn_go.config(state="disabled"); self.btn_stop.config(state="normal")
        self.logp(f"開始下載 {len(urls)} 個網址 → {out_dir}")
        threading.Thread(target=self.run, args=(cmd,), daemon=True).start()

    def run(self, cmd):
        try:
            self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                         encoding="utf-8", errors="replace", env=ytdlp_env(self.app.dl_set), creationflags=NOWIN)
            for line in self.proc.stdout:
                line = line.rstrip()
                if line.startswith("FWFILE:"):
                    p = line[7:].strip()
                    self.files.append(p)
                    self.after(0, self.got_file, p)
                elif line.startswith("[download]") and "%" in line:
                    self.after(0, lambda l=line: self.status.config(text=l.replace("[download]", "下載中").strip()))
                elif line:
                    self.after(0, self.logp, line)
            rc = self.proc.wait()
        except Exception as e:
            rc = -1; self.after(0, self.logp, f"執行失敗: {e}")
        self.after(0, self.finished, rc)

    def got_file(self, p):
        self.logp(f"✓ 下載完成:{os.path.basename(p)}")
        if p.lower().endswith(MEDIA_EXT): self.app.add_paths([p])

    def finished(self, rc):
        self.proc = None
        self.btn_go.config(state="normal"); self.btn_stop.config(state="disabled")
        n = len(self.files)
        self.status.config(text=f"完成:{n} 個檔案已加入清單" + ("" if rc == 0 else f"(有錯誤,結束碼 {rc},請看上方訊息)"))
        if n and self.autostart.get():
            if self.app.proc and self.app.proc.poll() is None:
                self.app.logp("下載完成,但目前已在轉錄中,請稍後手動開始")
            else:
                self.app.start()

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.kill(); self.logp("已停止下載")

    def on_close(self):
        if self.proc and self.proc.poll() is None:
            if not messagebox.askyesno("下載中", "還在下載,要停止並關閉嗎?", parent=self): return
            self.proc.kill()
        self.remember()
        self.destroy()


# ---------- 字幕全文搜尋 ----------
def norm_search(s):
    # 全形 / 半形、平假名 / 片假名、大小寫視為相同,忽略空白
    return re.sub(r"\s+", "", to_kata(s).lower())


class SearchWindow(tk.Toplevel):
    """在資料夾裡所有 SRT 字幕中找關鍵字,雙擊結果直接開啟校對並跳到那一句"""
    LIMIT = 2000

    def __init__(self, app):
        super().__init__(app)
        self.app, self.token, self.hits = app, 0, {}
        self.withdraw(); self.title("搜尋字幕")
        self.build()
        install_ime_fix(self)
        fit_window(self, 900, 580, parent=app, min_w=560, min_h=360)
        self.deiconify()
        self.q.focus_set()

    def auto_dirs(self):
        # 沒有自訂範圍時:輸出資料夾 + 檔案清單裡各檔案所在的資料夾
        ds = [self.app.outdir.get().strip()] + [os.path.dirname(f) for f in self.app.lb.get(0, "end")] + lc_history_dirs()
        return list(dict.fromkeys(d for d in ds if d and os.path.isdir(d)))

    def build(self):
        pad = dict(padx=8, pady=3)
        row = ttk.Frame(self); row.pack(fill="x", **pad)
        ttk.Label(row, text="關鍵字").pack(side="left")
        self.q = ttk.Entry(row, font=("Microsoft JhengHei UI", 12)); self.q.pack(side="left", fill="x", expand=True, padx=4)
        bind_key(self.q, "<Return>", self.search)
        ttk.Button(row, text="搜尋", command=self.search).pack(side="left")
        self.by_name = tk.BooleanVar(value=True)
        ttk.Checkbutton(row, text="也比對檔名", variable=self.by_name).pack(side="left", padx=6)
        f = ttk.LabelFrame(self, text="搜尋範圍(含子資料夾)"); f.pack(fill="x", **pad)
        self.dirs = tk.Listbox(f, height=3); self.dirs.pack(side="left", fill="x", expand=True, padx=4, pady=4)
        b = ttk.Frame(f); b.pack(side="left", padx=4)
        ttk.Button(b, text="加入資料夾", command=self.add_dir).pack(fill="x")
        ttk.Button(b, text="移除", command=self.del_dir).pack(fill="x", pady=2)
        ttk.Button(b, text="還原預設", command=self.reset_dirs).pack(fill="x")
        enable_drop(self.dirs, lambda ps: [self.add_dir(p) for p in ps if os.path.isdir(p)])
        self.status = ttk.Label(self, text="", foreground="#0b5394"); self.status.pack(side="bottom", anchor="w", **pad)
        fr = ttk.Frame(self); fr.pack(fill="both", expand=True, **pad)
        cols = (("file", "檔案", 260), ("time", "時間", 90), ("text", "內容", 500))
        self.tree = ttk.Treeview(fr, columns=[c[0] for c in cols], show="headings", height=4)
        for c, t, w in cols:
            self.tree.heading(c, text=t); self.tree.column(c, width=px(w), anchor="w", stretch=c != "time")
        sb = ttk.Scrollbar(fr, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True); sb.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda e: self.open_hit())
        self.tree.bind("<Return>", lambda e: self.open_hit())
        self.show_dirs()

    def cur_dirs(self):
        return self.app.search_dirs or self.auto_dirs()

    def show_dirs(self):
        self.dirs.delete(0, "end")
        for d in self.cur_dirs(): self.dirs.insert("end", d)
        if not self.app.search_dirs:
            self.dirs.insert("end", "(目前是預設範圍:輸出資料夾 + 檔案清單的資料夾" + (" + live-caption 字幕存檔" if lc_history_dirs() else "") + ")")
            self.dirs.itemconfig("end", foreground="#888")

    def add_dir(self, d=None):
        d = d or filedialog.askdirectory(parent=self)
        if not d: return
        if not self.app.search_dirs: self.app.search_dirs = self.auto_dirs()
        if d not in self.app.search_dirs: self.app.search_dirs.append(d)
        self.show_dirs()

    def del_dir(self):
        sel = self.dirs.curselection()
        if not sel: return
        if not self.app.search_dirs: self.app.search_dirs = self.auto_dirs()
        d = self.dirs.get(sel[0])
        if d in self.app.search_dirs: self.app.search_dirs.remove(d)
        self.show_dirs()

    def reset_dirs(self):
        self.app.search_dirs = []; self.show_dirs()

    def search(self):
        q = norm_search(self.q.get())
        if not q: return self.status.config(text="請輸入關鍵字")
        dirs = self.cur_dirs()
        if not dirs: return self.status.config(text="沒有可搜尋的資料夾,請按「加入資料夾」")
        self.token += 1; tok = self.token
        self.tree.delete(*self.tree.get_children()); self.hits = {}
        self.status.config(text="搜尋中...")
        by_name = self.by_name.get()

        def work():
            hits, nfile, seen = [], 0, set()
            for d in dirs:
                for root, _, files in os.walk(d):
                    for fn in files:
                        if tok != self.token: return  # 已開始新的搜尋
                        if not fn.lower().endswith(".srt"): continue
                        p = os.path.join(root, fn)
                        k = os.path.normcase(os.path.abspath(p))
                        if k in seen: continue
                        seen.add(k); nfile += 1
                        if by_name and q in norm_search(fn): hits.append((p, -1, 0.0, "(檔名符合)"))
                        try: segs = parse_srt(p)
                        except Exception: continue
                        for i, s in enumerate(segs):
                            if q in norm_search(s["text"]):
                                hits.append((p, i, s["start"], flat(s["text"])))
                        if len(hits) >= self.LIMIT: break
                        if nfile % 50 == 0:
                            self.after(0, lambda n=nfile, h=len(hits): tok == self.token and
                                       self.status.config(text=f"搜尋中... 已看 {n} 個字幕,找到 {h} 句"))
            self.after(0, self.show_hits, tok, hits, nfile)
        threading.Thread(target=work, daemon=True).start()

    def show_hits(self, tok, hits, nfile):
        if tok != self.token: return
        for n, (p, i, t, text) in enumerate(hits[:self.LIMIT]):
            iid = str(n)
            self.hits[iid] = (p, i)
            self.tree.insert("", "end", iid=iid, values=(os.path.basename(p), fmt_ts(t)[:8] if i >= 0 else "", text))
        files = len({h[0] for h in hits})
        self.status.config(text=f"在 {nfile} 個字幕中找到 {len(hits)} 句(分布在 {files} 個檔案)"
                                + (f",只列出前 {self.LIMIT} 句" if len(hits) >= self.LIMIT else "")
                                + ";雙擊開啟校對並跳到那一句" if hits else f"在 {nfile} 個字幕中沒有找到")

    def open_hit(self):
        sel = self.tree.selection()
        if not sel: return
        p, i = self.hits[sel[0]]
        win = next((w for w in self.app.winfo_children() if isinstance(w, ProofWindow) and w.winfo_exists()
                    and w.path and os.path.normcase(w.path) == os.path.normcase(p)), None)
        if win is None:
            media = self.app.media_of_srt(p) or find_media(p)
            win = ProofWindow(self.app, p, media=media)
        win.goto(max(i, 0))


# ---------- 擴充元件(人聲分離、Cohere Transcribe 2、Haas-JA) ----------
def kill_tree(p):
    """結束程序與它的子程序(擴充引擎的辨識服務是子程序,只結束父程序會留在背景佔用顯示卡)"""
    if not p or p.poll() is not None: return
    if os.name == "nt":
        try:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True, timeout=15, creationflags=NOWIN)
            if p.poll() is not None: return
        except Exception:
            pass
    try: p.kill()
    except Exception: pass


def venv_has(pkg):
    # 不啟動 venv python,直接看套件資料夾在不在(開視窗時要快)
    for sp in (os.path.join(VENV_DIR, "Lib", "site-packages"),
               *glob.glob(os.path.join(VENV_DIR, "lib", "python3*", "site-packages"))):
        if os.path.isdir(os.path.join(sp, pkg)): return True
    return False


def sep_ready():
    return venv_has("onnxruntime") and sep_model_ok()


def model_downloaded(name):
    if name in EXT_MODELS:
        return ext_ready(name) and (name in SPEECH or gguf_downloaded(name))
    return os.path.exists(os.path.join(MODEL_DIR, name, ".complete"))


class ComponentWindow(tk.Toplevel):
    """安裝 / 移除擴充元件;安裝位置與 live-caption 共用"""

    def __init__(self, app):
        super().__init__(app)
        self.app, self.proc = app, None
        self.withdraw(); self.title("擴充元件")
        self.build()
        fit_window(self, 820, 760, parent=app, min_w=600, min_h=420)
        self.deiconify()
        self.refresh()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def build(self):
        pad = dict(padx=8, pady=4)
        ttk.Label(self, text="這些元件與 live-caption 共用安裝位置(%LOCALAPPDATA%\\FWhisperGUI),在任一邊安裝過就能直接使用。",
                  foreground="#666", wraplength=px(780), justify="left").pack(anchor="w", **pad)
        self.lbl, self.btns = {}, []
        items = [
            ("sep", "人聲分離(Kim_Vocal_2,約 66MB + onnxruntime)",
             "辨識前把背景音樂、伴奏去掉,歌回、BGM 很大聲的直播比較不會漏字或亂聽。\n"
             "有 NVIDIA 顯示卡時用 GPU(很快),否則用 CPU(長檔案會花不少時間)。",
             [("安裝 / 修復", lambda: self.run("sep", "--force")), ("移除模型", self.remove_sep)]),
            ("cohere", "Cohere Transcribe 2(CrispASR,GGUF)",
             "多語辨識引擎,中、日、英的準確度可以跟 large-v3 比較看看。Nano 版 504MB、輕快;2B 版 2.3GB、較準。\n"
             "沒有逐字時間,字幕時間以語音偵測的段落為準(斷句時依字數估算)。",
             [("安裝 / 更新", lambda: self.run("cohere")), ("下載 Nano 模型", lambda: self.run("cohere-model", "cohere2-nano-gguf")),
              ("下載 2B 模型", lambda: self.run("cohere-model", "cohere2-gguf")), ("移除", self.remove_cohere)]),
            ("llama", "llama-server(本機 AI:校正、翻譯、整理用,約 200MB~600MB)",
             "官方 llama.cpp 的 Windows 版;NVIDIA 顯示卡下載 CUDA 版,其他顯示卡下載 Vulkan 版。\n"
             "另外需要自己準備 GGUF 模型(例如 Qwen3、Gemma 3),在「AI 設定」選「內建啟動」並指定模型檔。",
             [("下載 / 更新", lambda: self.run("llama")), ("移除", self.remove_llama)]),
            ("haas", "Haas-JA 日文辨識引擎(speech.cpp,約 700MB)",
             "日文專用,用 Vulkan 在顯示卡上執行(NVIDIA / AMD / Intel 都可以),需要較新的顯示卡驅動。\n"
             "沒有逐字時間,字幕時間以語音偵測的段落為準。",
             [("安裝 / 更新", lambda: self.run("haas")), ("移除", self.remove_haas)]),
        ]
        for key, title, desc, btns in items:
            f = ttk.LabelFrame(self, text=title); f.pack(fill="x", **pad)
            ttk.Label(f, text=desc, foreground="#555", wraplength=px(760), justify="left").pack(anchor="w", padx=6)
            self.lbl[key] = ttk.Label(f, text="", foreground="#0b5394"); self.lbl[key].pack(anchor="w", padx=6, pady=(3, 0))
            row = ttk.Frame(f); row.pack(fill="x", padx=6, pady=3)
            for t, c in reversed(btns):
                b = ttk.Button(row, text=t, command=c); b.pack(side="right", padx=2); self.btns.append(b)
        bar = ttk.Frame(self); bar.pack(fill="x", **pad)
        ttk.Button(bar, text="開啟安裝資料夾", command=lambda: os.startfile(FW_DIR) if os.path.isdir(FW_DIR) else None).pack(side="left")
        self.btn_stop = ttk.Button(bar, text="停止", command=self.stop, state="disabled"); self.btn_stop.pack(side="right")
        self.log = tk.Text(self, height=8, state="disabled"); self.log.pack(fill="both", expand=True, **pad)

    def refresh(self):
        ok = lambda b: "✓" if b else "✗"
        ort = venv_has("onnxruntime")
        self.lbl["sep"].config(text=f"onnxruntime {ok(ort)}  模型 {ok(sep_model_ok())}"
                                    + ("  → 可以使用" if ort and sep_model_ok() else ""))
        exe = crisp_exe()
        try: ver = json.load(open(os.path.join(CRISP_DIR, "live-caption-version.json"), encoding="utf-8")).get("tag", "")
        except Exception: ver = ""
        self.lbl["cohere"].config(text=f"CrispASR {ok(exe)} {ver}  Nano 模型 {ok(gguf_downloaded('cohere2-nano-gguf'))}"
                                       f"  2B 模型 {ok(gguf_downloaded('cohere2-gguf'))}"
                                       + ("(未下載的模型第一次使用時自動下載)" if exe else ""))
        try: lv = json.load(open(os.path.join(LLAMA_DIR, "live-caption-version.json"), encoding="utf-8"))
        except Exception: lv = {}
        self.lbl["llama"].config(text=f"llama-server {ok(os.path.isfile(LLAMA_EXE))} {lv.get('tag', '')} {lv.get('kind', '')}"
                                      + ("  (執行中)" if LLAMA.ours() else ""))
        h = haas_binary()
        v = speech_version() if h else None
        self.lbl["haas"].config(text=f"speech.cpp {ok(h)}" + (f" {v}" if v and v != "0" else "") + (f"  {h}" if h else "")
                                     + ("  ⚠ Haas-JA v1.5 需要 0.20.0 以上,請按「安裝 / 更新」" if h and not ver_ge(v, SPEECH["haas-ja"]["min"]) else "")
                                     + ("" if os.name != "nt" or os.path.exists(os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "vulkan-1.dll"))
                                        else "  ⚠ 找不到 Vulkan(請更新顯示卡驅動)"))

    def logp(self, s):
        try:
            self.log.configure(state="normal"); self.log.insert("end", s + "\n")
            self.log.see("end"); self.log.configure(state="disabled")
        except tk.TclError:
            pass

    def set_running(self, on):
        for b in self.btns: b.config(state="disabled" if on else "normal")
        self.btn_stop.config(state="normal" if on else "disabled")

    def run(self, *args):
        if self.proc and self.proc.poll() is None: return
        if not os.path.exists(VENV_PY):
            return messagebox.showinfo("提示", "請先在主視窗按「安裝 / 修復環境」", parent=self)
        if self.app.proc and self.app.proc.poll() is None and args[0] != "cohere-model":
            return messagebox.showinfo("提示", "轉錄進行中,請等轉錄結束再安裝(執行中的引擎無法更新)", parent=self)
        open(SETUP_PATH, "w", encoding="utf-8").write(SETUP_CODE)
        self.set_running(True)
        self.logp(f"=== 開始:{' '.join(args)} ===")
        self.proc = subprocess.Popen([VENV_PY, "-u", SETUP_PATH, *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     text=True, encoding="utf-8", errors="replace", env=clean_env(), creationflags=NOWIN)

        def work():
            for line in self.proc.stdout:
                line = line.rstrip()
                if line: self.after(0, self.logp, line)
            rc = self.proc.wait()
            self.after(0, self.finished, rc)
        threading.Thread(target=work, daemon=True).start()

    def finished(self, rc):
        self.logp("=== 完成 ===" if rc == 0 else f"=== 失敗(結束碼 {rc})===")
        try:
            self.set_running(False); self.refresh()
        except tk.TclError:
            pass
        self.app.refresh_ext()

    def stop(self):
        kill_tree(self.proc); self.logp("已停止")

    def confirm_remove(self, what):
        return messagebox.askyesno("移除", f"確定移除{what}?\n\nlive-caption 也使用同一份,移除後兩邊都無法使用,需要時再重新安裝。",
                                   parent=self)

    def remove_sep(self):
        if not os.path.exists(SEP_MODEL) or not self.confirm_remove("人聲分離模型"): return
        try: os.remove(SEP_MODEL); self.logp("已移除人聲分離模型(onnxruntime 保留,其他功能不受影響)")
        except OSError as e: self.logp(f"移除失敗(可能正在使用中): {e}")
        self.refresh(); self.app.refresh_ext()

    def remove_cohere(self):
        if not (os.path.exists(CRISP_DIR) or os.path.exists(GGUF_DIR)) or not self.confirm_remove("CrispASR 與 Cohere 模型"): return
        for d in (CRISP_DIR, GGUF_DIR):
            try: shutil.rmtree(d) if os.path.exists(d) else None
            except OSError as e: self.logp(f"移除 {d} 失敗(可能正在使用中): {e}")
        self.logp("已移除 Cohere Transcribe 2"); self.refresh(); self.app.refresh_ext()

    def remove_llama(self):
        if not os.path.exists(LLAMA_DIR) or not self.confirm_remove("llama-server"): return
        LLAMA.stop()
        try: shutil.rmtree(LLAMA_DIR); self.logp("已移除 llama-server(GGUF 模型檔不會被刪除)")
        except OSError as e: self.logp(f"移除失敗(可能正在執行): {e}")
        self.refresh()

    def remove_haas(self):
        if not os.path.exists(SPEECH_DIR) or not self.confirm_remove("speech.cpp(Haas-JA)"): return
        try: shutil.rmtree(SPEECH_DIR); self.logp("已移除 speech.cpp(Haas-JA 模型由 speech.cpp 管理,存在使用者資料夾的快取中)")
        except OSError as e: self.logp(f"移除失敗(可能正在使用中): {e}")
        self.refresh(); self.app.refresh_ext()

    def on_close(self):
        if self.proc and self.proc.poll() is None:
            if not messagebox.askyesno("安裝中", "還在安裝,要停止並關閉嗎?", parent=self): return
            kill_tree(self.proc)
        self.destroy()


class BenchWindow(tk.Toplevel):
    """模型比較測試:從影音檔挑出幾段人聲 / 無人聲片段,交給多個模型辨識,產生可以邊聽邊比對的 HTML 報告"""

    def __init__(self, app, file=""):
        super().__init__(app)
        self.app, self.proc = app, None
        self.withdraw(); self.title("模型比較測試")
        self.build(file)
        install_ime_fix(self)
        fit_window(self, 860, 680, parent=app, min_w=640, min_h=460)
        self.deiconify()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def build(self, file):
        pad = dict(padx=8, pady=3)
        f = ttk.LabelFrame(self, text="測試的影音檔"); f.pack(fill="x", **pad)
        row = ttk.Frame(f); row.pack(fill="x", padx=4, pady=3)
        self.file = ttk.Entry(row); self.file.insert(0, file); self.file.pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="瀏覽", command=self.pick).pack(side="left", padx=4)
        enable_drop(self.file, lambda ps: (self.file.delete(0, "end"), self.file.insert(0, ps[0])) if ps else None)
        row = ttk.Frame(f); row.pack(fill="x", padx=4, pady=3)
        ttk.Label(row, text="範圍(分鐘)").pack(side="left")
        self.st = ttk.Entry(row, width=6); self.st.pack(side="left", padx=2)
        ttk.Label(row, text="到").pack(side="left")
        self.en = ttk.Entry(row, width=6); self.en.pack(side="left", padx=2)
        ttk.Label(row, text="(留空 = 整個檔案;長檔建議填例如 10 到 30,解碼比較快)", foreground="#666").pack(side="left", padx=4)
        row = ttk.Frame(f); row.pack(fill="x", padx=4, pady=3)
        ttk.Label(row, text="語言").pack(side="left")
        self.lang = ttk.Combobox(row, values=[l[0] for l in LANGS], state="readonly", width=12)
        self.lang.current(self.app.lang.current()); self.lang.pack(side="left", padx=4)
        ttk.Label(row, text="人聲片段").pack(side="left", padx=(10, 2))
        self.n = ttk.Spinbox(row, from_=5, to=60, width=4); self.n.set(20); self.n.pack(side="left")
        ttk.Label(row, text="段  無人聲片段").pack(side="left", padx=2)
        self.qn = ttk.Spinbox(row, from_=0, to=20, width=4); self.qn.set(5); self.qn.pack(side="left")
        ttk.Label(row, text="段").pack(side="left", padx=2)
        self.pre = tk.BooleanVar(value=True)
        cb = ttk.Checkbutton(row, text="套用主視窗的人聲分離 / 自動增益設定", variable=self.pre); cb.pack(side="left", padx=10)
        Tip(cb, "跟實際轉錄時一樣先做人聲分離與自動增益,再交給模型辨識;\n取消勾選則用原本的聲音比較")
        f = ttk.LabelFrame(self, text="要比較的模型(灰色 = 尚未安裝的擴充引擎;未下載的 Whisper 模型會先下載)")
        f.pack(fill="x", **pad)
        cur = self.app.model_names[self.app.model_cb.current()]
        self.mv = {}
        for i, (name, _, _) in enumerate(MODELS + EXTRA_MODELS):
            have = model_downloaded(name)
            ok = name not in EXT_MODELS or ext_ready(name)
            v = tk.BooleanVar(value=ok and (name == cur or (have and name in ("large-v3-turbo", "large-v3")) or
                                            (have and name in EXT_MODELS)))
            self.mv[name] = v
            t = name + ("" if not ok else "(已下載)" if have else "(需下載)" if name not in EXT_MODELS else "(首次使用時下載)")
            cb = ttk.Checkbutton(f, text=t, variable=v, state="normal" if ok else "disabled")
            cb.grid(row=i // 3, column=i % 3, sticky="w", padx=6, pady=1)
        bar = ttk.Frame(self); bar.pack(fill="x", **pad)
        self.btn_start = ttk.Button(bar, text="開始比較", command=self.start); self.btn_start.pack(side="left")
        self.btn_stop = ttk.Button(bar, text="停止", command=self.stop, state="disabled"); self.btn_stop.pack(side="left", padx=4)
        ttk.Button(bar, text="開啟報告資料夾", command=self.open_dir).pack(side="right")
        self.btn_report = ttk.Button(bar, text="開啟報告", command=self.open_report, state="disabled")
        self.btn_report.pack(side="right", padx=4)
        self.pb = ttk.Progressbar(bar, maximum=1.0); self.pb.pack(side="left", fill="x", expand=True, padx=8)
        self.status = ttk.Label(self, text="報告會列出每個模型的辨識結果、速度、顯示卡記憶體,以及在沒有人聲的片段有沒有無中生有",
                                foreground="#0b5394", wraplength=px(820), justify="left")
        self.status.pack(anchor="w", **pad)
        self.log = tk.Text(self, height=8, state="disabled"); self.log.pack(fill="both", expand=True, **pad)
        self.report = None

    def pick(self):
        f = filedialog.askopenfilename(parent=self, filetypes=[("音訊/影片", " ".join("*" + e for e in MEDIA_EXT)), ("全部", "*.*")])
        if f: self.file.delete(0, "end"); self.file.insert(0, f)

    def logp(self, s):
        try:
            self.log.configure(state="normal"); self.log.insert("end", s + "\n")
            self.log.see("end"); self.log.configure(state="disabled")
        except tk.TclError:
            pass

    def minutes(self, w):
        t = w.get().strip()
        if not t: return None
        return float(t) * 60

    def start(self):
        if self.proc and self.proc.poll() is None: return
        f = self.file.get().strip().strip('"')
        if not os.path.isfile(f): return messagebox.showinfo("提示", "請選擇要測試的影音檔", parent=self)
        if not self.app.refresh_env(): return messagebox.showinfo("提示", "請先在主視窗安裝環境", parent=self)
        models = [n for n, v in self.mv.items() if v.get()]
        if not models: return messagebox.showinfo("提示", "請至少勾選一個模型", parent=self)
        try:
            st, en = self.minutes(self.st), self.minutes(self.en)
            if st is not None and en is not None and en <= st: raise ValueError
        except ValueError:
            return messagebox.showinfo("提示", "範圍請填分鐘數,而且結束要大於開始", parent=self)
        lang = LANGS[self.lang.current()][1]
        ja = [m for m in models if m in JA_ONLY]
        if ja and lang not in (None, "ja"):
            return messagebox.showinfo("提示", f"{'、'.join(ja)} 只能辨識日文,請取消勾選或把語言改成日文", parent=self)
        if ja and lang is None and len(ja) == len(models): lang = "ja"
        dev, ct = self.app.asr_device()
        cfg = dict(file=f, start=st or 0.0, end=en, language=lang, models=models, n=int(self.n.get()),
                   quiet_n=int(self.qn.get()), device=dev, compute_type=ct, ext_device=self.app.ext_device(),
                   model_dir=MODEL_DIR, out_dir=BENCH_DIR, trad=self.app.trad.get(), low_priority=self.app.low_prio.get(),
                   sep=self.app.sep_mode() if self.pre.get() else "off", level=self.app.level.get() and self.pre.get())
        os.makedirs(APP_DIR, exist_ok=True)
        open(BENCH_PATH, "w", encoding="utf-8").write(BENCH_CODE)
        cp = os.path.join(APP_DIR, "bench.json")
        json.dump(cfg, open(cp, "w", encoding="utf-8"), ensure_ascii=False)
        self.logp(f"開始比較:{os.path.basename(f)},模型 {', '.join(models)}")
        self.btn_start.config(state="disabled"); self.btn_stop.config(state="normal"); self.pb["value"] = 0
        self.proc = subprocess.Popen([VENV_PY, "-u", BENCH_PATH, cp], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     text=True, encoding="utf-8", errors="replace", env=clean_env(), creationflags=NOWIN)

        def work():
            for line in self.proc.stdout:
                line = line.rstrip()
                try:
                    d = json.loads(line)
                except ValueError:
                    if line and "unauthenticated" not in line: self.after(0, self.logp, line)
                    continue
                self.after(0, self.on_msg, d)
            rc = self.proc.wait()
            self.after(0, self.finished, rc)
        threading.Thread(target=work, daemon=True).start()

    def on_msg(self, d):
        t = d.get("type")
        try:
            if t == "log": self.logp(d["msg"])
            elif t == "status": self.status.config(text=d["text"])
            elif t == "progress": self.pb["value"] = d["value"]
            elif t == "report":
                self.report = d["path"]; self.btn_report.config(state="normal")
                self.logp(f"報告:{self.report}")
                self.open_report()
        except tk.TclError:
            pass

    def finished(self, rc):
        try:
            self.btn_start.config(state="normal"); self.btn_stop.config(state="disabled")
            self.status.config(text="比較完成,報告已在瀏覽器開啟" if rc == 0 and self.report else f"比較結束(結束碼 {rc})")
        except tk.TclError:
            pass

    def open_report(self):
        if self.report and os.path.exists(self.report):
            if os.name == "nt": os.startfile(self.report)
            else: webbrowser.open("file://" + self.report)

    def open_dir(self):
        os.makedirs(BENCH_DIR, exist_ok=True)
        if os.name == "nt": os.startfile(BENCH_DIR)

    def stop(self):
        kill_tree(self.proc); self.logp("已停止")

    def on_close(self):
        if self.proc and self.proc.poll() is None:
            if not messagebox.askyesno("測試中", "比較測試還在進行,要停止並關閉嗎?", parent=self): return
            kill_tree(self.proc)
        self.destroy()


# ---------- AI 後製:校正、翻譯、整理(校正與翻譯移植自 live-caption 的 background.js) ----------
# 只用標準函式庫(urllib),打包成 exe 不需要額外套件;在 GUI 的背景執行緒執行
import array, base64, math, operator
import urllib.request, urllib.parse, urllib.error, http.client, shlex, datetime, hashlib, unicodedata

AI_TL = [("繁體中文(台灣)", "zh-TW"), ("簡體中文", "zh-CN"), ("日文", "ja"), ("英文", "en"), ("韓文", "ko")]
TL_NAME = {"zh-TW": "台灣繁體中文", "zh-CN": "簡體中文", "ja": "日文", "en": "英文", "ko": "韓文"}
AI_PROVIDERS = [("本機 llama-server(OpenAI 相容)", "llama"), ("雲端:OpenAI 相容 API", "openai"),
                ("雲端:Claude API", "claude"), ("雲端:Gemini API", "gemini")]
TR_ENGINES = [("AI(上面選的 AI 來源)", "ai"), ("Google 翻譯(免費)", "google"), ("DeepL API", "deepl")]
FIX_MODES = [("關閉", "off"), ("產生建議(校對時確認)", "suggest"), ("自動套用", "auto")]
LLAMA_DIR = os.path.join(FW_DIR, "llama.cpp")  # 與 live-caption「內建啟動」下載的 llama-server 共用
LLAMA_EXE = os.path.join(LLAMA_DIR, "llama-server.exe")
LLAMA_LOG = os.path.join(APP_DIR, "llama.log")
GLOSSARY_PATH = os.path.join(APP_DIR, "glossary.txt")  # 翻譯術語表:原文 => 譯文
GLOSSARY_TEMPLATE = ("# FWhisperGUI 翻譯術語表:固定人名、梗、遊戲用語的譯法\n"
                     "# 原文 => 譯文\n# 例:赤スパ => 紅色 SC\n\n")
AI_DEFAULTS = dict(
    provider="llama", llama_url="http://127.0.0.1:8080", llama_model="", llama_start="off", llama_cmd="",
    llama_exe="", llama_gguf="", llama_ctx=8192, llama_ngl="", llama_extra="", llama_wait=300,
    api_base="https://api.openai.com/v1", openai_key="", openai_model="", claude_key="", claude_model="claude-haiku-5-5",
    gemini_key="", gemini_model="", tr_engine="ai", deepl_key="", tl="zh-TW", tr_style="", chunk=1500, timeout=300,
    fix="off", tr=False, summary=False, sum_tl="zh-TW",
    # 整理:提示詞預設 / 詳細程度 / 版面 / 補充要求 / 自訂提示詞;整理可另外指定模型
    sum_preset="auto", sum_detail="standard", sum_layout="full", sum_visual=True, sum_extra="",
    sum_p_map="", sum_p_overview="", sum_p_themes="", sum_gguf="", sum_model="",
    sum_type="auto", type_kw="", lyrics_dir="",
    # 多人連動:自動 / 開啟 / 關閉;雙語字幕要不要標註說話者
    collab="auto", spk_bi=True)


class AIError(Exception):
    conn = False   # 連線中斷(可以重新連線再試)
    fmt = False    # AI 有回覆,但格式不正確
    trunc = False  # 回覆太長被截斷


def ai_err(msg, **kw):
    e = AIError(msg)
    for k, v in kw.items(): setattr(e, k, v)
    return e


def http_json(url, body=None, headers=None, timeout=60):
    """POST(有 body)或 GET;回傳 JSON。失敗時丟出 AIError,帶 HTTP 狀態與伺服器的錯誤訊息"""
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    h = {"Content-Type": "application/json", "User-Agent": "FWhisperGUI"}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            txt = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        txt = e.read().decode("utf-8", "replace")
        try:
            j = json.loads(txt); msg = (j.get("error") or {}).get("message") if isinstance(j.get("error"), dict) else j.get("error") or j.get("message")
        except Exception:
            msg = None
        err = AIError(f"HTTP {e.code}:{(msg or txt)[:200]}"); err.status = e.code; err.body = str(msg or txt)
        raise err
    except urllib.error.URLError as e:
        raise ai_err(f"無法連線 {urllib.parse.urlsplit(url).netloc}({e.reason})", conn=not isinstance(e.reason, TimeoutError))
    except TimeoutError:
        raise AIError(f"逾時({timeout} 秒沒有回應)")
    except (OSError, http.client.HTTPException) as e:  # 等回覆時連線被切斷(WinError 10054 等)
        raise ai_err(f"與 {urllib.parse.urlsplit(url).netloc} 的連線中斷({e or type(e).__name__})", conn=True)
    try:
        return json.loads(txt)
    except ValueError:
        raise AIError("回傳的不是 JSON:" + txt[:120])


AIWORK_DIR = os.path.join(APP_DIR, "aiwork")  # AI 後製的中斷續行紀錄(每個字幕一個檔)
AI_PENDING = os.path.join(AIWORK_DIR, "pending.json")  # 還沒完成的 AI 後製(「繼續未完成」用)
AI_DEBUG_LOG = os.path.join(APP_DIR, "ai_debug.log")  # AI 回覆格式不對時的原始內容,方便查原因


def wait_pause(pause, cancel, log=None):
    """按了「暫停」:在兩個請求之間停住,直到按「繼續」;按「停止」則結束"""
    if not pause or not pause.is_set(): return
    if log: log("  已暫停(按「繼續」接著做)")
    while pause.is_set():
        if cancel and cancel.is_set(): raise AIError("已停止")
        time.sleep(0.3)
    if cancel and cancel.is_set(): raise AIError("已停止")
    if log: log("  繼續")


def ai_debug(label, finish, system, user, raw):
    try:
        if os.path.getsize(AI_DEBUG_LOG) > 5 * 1024 * 1024: os.replace(AI_DEBUG_LOG, AI_DEBUG_LOG + ".old")
    except OSError:
        pass
    try:
        with open(AI_DEBUG_LOG, "a", encoding="utf-8") as f:
            f.write(f"===== {datetime.datetime.now():%Y-%m-%d %H:%M:%S} {label} finish={finish or '?'} "
                    f"輸入 {len(system) + len(user)} 字 / 回覆 {len(raw or '')} 字\n"
                    f"[system] {system[:300]}\n[user] {user[:300]}…\n[回覆(最後 3000 字)]\n{(raw or '')[-3000:]}\n\n")
    except OSError:
        pass


class AICache:
    """中斷續行:記住每個成功的 AI 請求(提示詞的雜湊 → 回覆)。出錯或按停止後再執行同一個字幕,
    做過的批次直接沿用、不再呼叫 AI;這個字幕的 AI 後製全部完成才刪除"""

    def __init__(self, srt):
        os.makedirs(AIWORK_DIR, exist_ok=True)
        h = hashlib.sha1(os.path.normcase(os.path.abspath(srt)).encode("utf-8")).hexdigest()[:16]
        self.path = os.path.join(AIWORK_DIR, h + ".json")
        self.lock = threading.Lock()
        try:
            d = json.load(open(self.path, encoding="utf-8"))
        except (OSError, ValueError):
            d = {}
        self.calls, self.meta, self.hits = d.get("calls") or {}, d.get("meta") or {}, 0
        self.meta["srt"] = srt

    @staticmethod
    def key(*parts):
        return hashlib.sha1(json.dumps(parts, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()

    def get(self, k):
        v = self.calls.get(k)
        if v is not None: self.hits += 1
        return v

    def put(self, k, v):
        with self.lock:
            self.calls[k] = v; self.save()

    def set_meta(self, **kw):
        with self.lock:
            self.meta.update(kw); self.save()

    def save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(dict(meta=self.meta, calls=self.calls), f, ensure_ascii=False)
        os.replace(tmp, self.path)

    def clear(self):
        for p in (self.path, self.path + ".tmp"):
            try: os.remove(p)
            except OSError: pass


def load_pending():
    """還沒完成的 AI 後製:[{"srt", "tasks"}](字幕檔已不存在的略過)"""
    try:
        items = json.load(open(AI_PENDING, encoding="utf-8")).get("items") or []
    except (OSError, ValueError):
        return []
    return [x for x in items if isinstance(x, dict) and x.get("srt") and os.path.exists(x["srt"])]


def save_pending(items):
    if not items:
        try: os.remove(AI_PENDING)
        except OSError: pass
        return
    os.makedirs(AIWORK_DIR, exist_ok=True)
    write_text(AI_PENDING, json.dumps(dict(items=items, saved=datetime.datetime.now().strftime("%Y-%m-%d %H:%M")),
                                      ensure_ascii=False, indent=1))


def parse_json_loose(t):
    t = re.sub(r"<think>[\s\S]*?</think>", "", str(t or "")).strip()
    try: return json.loads(t)
    except ValueError: pass
    m = re.search(r"\{[\s\S]*\}", t)
    if m:
        try: return json.loads(m.group(0))
        except ValueError: pass
    return None


class LlamaRunner:
    """本機 llama-server:沒在執行時依設定自動啟動(啟動指令 / 內建啟動),由本程式啟動的才會自動關閉"""

    def __init__(self):
        self.proc, self.key = None, None
        self.lock = threading.Lock()

    @staticmethod
    def base(c):
        return (c.get("llama_url") or "http://127.0.0.1:8080").rstrip("/")

    def health(self, c):
        for path in ("/health", "/v1/models"):
            try:
                with urllib.request.urlopen(self.base(c) + path, timeout=3) as r:
                    if r.status == 200: return "ok"
            except urllib.error.HTTPError as e:
                if e.code == 503: return "loading"
            except Exception:
                return "down"
        return "ok"

    def ours(self):
        return self.proc is not None and self.proc.poll() is None

    def ensure(self, c, log=print, cancel=None):
        with self.lock:
            mode = c.get("llama_start", "off")
            key = (mode, c.get("llama_gguf"), c.get("llama_cmd"), c.get("llama_ctx"), c.get("llama_ngl"), c.get("llama_extra"))
            h = self.health(c)
            if h != "down" and self.ours() and key != self.key:
                log("AI 設定的模型或參數改了,重新啟動 llama-server")
                self.stop(); time.sleep(1.5); h = self.health(c)
            if h == "ok": return
            if h == "down":
                if mode == "off":
                    raise AIError(f"本機 AI 沒有在執行({self.base(c)}):請先啟動 llama-server,或在「AI 設定」開啟自動啟動")
                self.start(c, mode, log); self.key = key
            t0, wait = time.time(), max(10, int(c.get("llama_wait") or 300))
            log("等待本機 AI 載入模型...")
            while time.time() - t0 < wait:
                if cancel and cancel.is_set(): raise AIError("已停止")
                time.sleep(1.5)
                if self.proc is not None and self.proc.poll() is not None and mode == "builtin":
                    raise AIError("llama-server 已結束:" + self.tail())
                if self.health(c) == "ok":
                    log(f"本機 AI 已就緒({time.time() - t0:.0f} 秒)"); return
            raise AIError(f"等了 {wait} 秒本機 AI 仍未就緒" + (f":{self.tail()}" if mode == "builtin" else ",請查看最小化的視窗"))

    def recover(self, c, log=print, cancel=None):
        """連線中斷後:伺服器還在就直接用,已經結束就重新啟動(由設定的方式啟動)"""
        time.sleep(1.5)
        if self.proc is not None and self.health(c) == "down":
            if c.get("llama_start") == "builtin":
                log("llama-server 已停止回應:" + self.tail())
                try: shutil.copy2(LLAMA_LOG, LLAMA_LOG + ".crash.txt")  # 重新啟動會覆蓋 llama.log,先留一份查原因
                except OSError: pass
            self.stop()
        self.ensure(c, log, cancel)

    def start(self, c, mode, log):
        if mode == "cmd":
            cmd = (c.get("llama_cmd") or "").strip()
            if not cmd: raise AIError("尚未設定本機 AI 的啟動指令(AI 設定)")
            log(f"執行啟動指令:{cmd}")
            si = None
            if os.name == "nt":
                si = subprocess.STARTUPINFO(); si.dwFlags |= 1; si.wShowWindow = 7  # 最小化、不搶焦點
            self.proc = subprocess.Popen(cmd, shell=True, cwd=os.path.dirname(cmd.strip('"').split('" ')[0]) or None,
                                         startupinfo=si, creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
            return
        exe = (c.get("llama_exe") or "").strip() or LLAMA_EXE
        gguf = (c.get("llama_gguf") or "").strip()
        if not os.path.isfile(exe): raise AIError("找不到 llama-server.exe:請到「擴充元件」下載,或在 AI 設定指定位置")
        if not os.path.isfile(gguf): raise AIError("尚未選擇本機 AI 的模型檔(.gguf)")
        port = urllib.parse.urlsplit(self.base(c)).port or 8080
        cmd = [exe, "-m", gguf, "--host", "127.0.0.1", "--port", str(port), "-c", str(int(c.get("llama_ctx") or 8192))]
        if str(c.get("llama_ngl") or "").strip(): cmd += ["-ngl", str(c["llama_ngl"]).strip()]
        if (c.get("llama_extra") or "").strip(): cmd += shlex.split(c["llama_extra"], posix=False)
        log("啟動 llama-server:" + " ".join(cmd[1:]))
        self.logf = open(LLAMA_LOG, "w", encoding="utf-8", errors="replace")
        self.proc = subprocess.Popen(cmd, stdout=self.logf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                     creationflags=NOWIN | (0x00004000 if os.name == "nt" else 0))

    def tail(self):
        try:
            lines = [l.strip() for l in open(LLAMA_LOG, encoding="utf-8", errors="replace") if l.strip()]
            return " / ".join(lines[-3:])[-300:] or "(沒有輸出)"
        except OSError:
            return "請查看 llama.log"

    def stop(self):
        if self.ours():
            kill_tree(self.proc)
        self.proc = None


LLAMA = LlamaRunner()  # 全程式共用一個;閒置一段時間後由主視窗關閉


RETRY_NOTE = "\n注意:上一次的回覆格式不正確。請直接輸出指定格式的 JSON,不要照抄參考資料,也不要輸出其他內容。"


class AI:
    """依設定呼叫本機 llama-server 或雲端 API(OpenAI 相容 / Claude / Gemini)"""

    def __init__(self, c, log=print, cancel=None, pause=None, cache=None):
        self.c, self.log, self.cancel, self.pause, self.cache = c, log, cancel, pause, cache
        self.p = c.get("provider", "llama")
        self.ready, self.last_finish, self._ctx = False, "", None

    def label(self):
        c = self.c
        return {"llama": "本機 AI" + (f" {os.path.basename(c.get('llama_gguf') or '')}" if c.get("llama_start") == "builtin" else ""),
                "openai": f"OpenAI 相容 {c.get('openai_model')}", "claude": f"Claude {c.get('claude_model')}",
                "gemini": f"Gemini {c.get('gemini_model')}"}.get(self.p, self.p)

    def n_ctx(self):
        """本機 llama-server 每個請求能用的 context 長度;雲端 API 回傳 None(夠大,不用限制)"""
        if self.p != "llama": return None
        if self._ctx: return self._ctx
        if not self.ready:  # 先確定伺服器是這次設定的模型 / context(設定改了會重新啟動),/props 才準
            LLAMA.ensure(self.c, self.log, self.cancel); self.ready = True
        try:
            j = http_json(LLAMA.base(self.c) + "/props", timeout=5)
            n = int((j.get("default_generation_settings") or {}).get("n_ctx") or j.get("n_ctx") or 0)
            if n > 0: self._ctx = n; return n
        except Exception:
            pass
        return int(self.c.get("llama_ctx") or 8192)  # 伺服器還沒啟動:先用設定值

    def prompt_budget(self, max_tokens, default):
        # 一次能送多少字:context 扣掉留給回答的 token 與系統提示;日文 / 中文約 1 字 1 token,保守估計
        n = self.n_ctx()
        if not n: return default
        return max(800, min(default, int((n - max_tokens - 700) * 0.85)))

    def chat(self, system, user, **kw):
        """送出一次請求;連線中斷時重新連線(本機 AI 已結束就重新啟動)再試,最多 2 次"""
        for k in range(3):
            try:
                return self._chat(system, user, **kw)
            except AIError as e:
                if self.cancel and self.cancel.is_set(): raise AIError("已停止")
                if not e.conn or k == 2: raise
                self.log(f"  {e},重新連線後再試({k + 1}/2)...")
                if self.p == "llama":
                    self.ready, self._ctx = False, None
                    LLAMA.recover(self.c, self.log, self.cancel)
                else: time.sleep(3)

    def _chat(self, system, user, temperature=0.2, max_tokens=2000, schema=None):
        wait_pause(self.pause, self.cancel, self.log)
        if self.cancel and self.cancel.is_set(): raise AIError("已停止")
        self.last_finish = ""
        c = self.c
        to = int(c.get("timeout") or 300)
        msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        if self.p == "llama":
            if not self.ready:
                LLAMA.ensure(c, self.log, self.cancel); self.ready = True
            body = dict(messages=msgs, max_tokens=max_tokens, temperature=temperature, stream=False,
                        chat_template_kwargs={"enable_thinking": False})
            if schema: body["response_format"] = {"type": "json_object", "schema": schema}
            if c.get("llama_model"): body["model"] = c["llama_model"]
            j = http_json(LLAMA.base(c) + "/v1/chat/completions", body, timeout=to)
            ch = (j.get("choices") or [{}])[0]
            self.last_finish = ch.get("finish_reason") or ""
            return (ch.get("message") or {}).get("content") or ""
        if self.p == "openai":
            key, model = (c.get("openai_key") or "").strip(), (c.get("openai_model") or "").strip()
            base = (c.get("api_base") or "").rstrip("/")
            if not key and not re.search(r"127\.0\.0\.1|localhost", base): raise AIError("尚未填寫 API Key")
            if not model: raise AIError("尚未填寫模型名稱")
            body = dict(model=model, messages=msgs, temperature=temperature, max_tokens=max_tokens)
            if schema: body["response_format"] = {"type": "json_object"}
            hd = {"Authorization": "Bearer " + key} if key else {}
            for _ in range(3):
                try:
                    j = http_json(base + "/chat/completions", body, hd, to)
                    ch = (j.get("choices") or [{}])[0]
                    self.last_finish = ch.get("finish_reason") or ""
                    return (ch.get("message") or {}).get("content") or ""
                except AIError as e:
                    # 不同服務 / 新舊模型支援的參數不同:遇到 400 拿掉不支援的參數重試
                    b = getattr(e, "body", "").lower()
                    if getattr(e, "status", 0) != 400: raise
                    if "max_tokens" in b and "max_tokens" in body:
                        body["max_completion_tokens"] = body.pop("max_tokens"); continue
                    if "temperature" in b and "temperature" in body: body.pop("temperature"); continue
                    if "response_format" in b and "response_format" in body: body.pop("response_format"); continue
                    raise
            raise AIError("API 參數不相容")
        if self.p == "claude":
            key = (c.get("claude_key") or "").strip()
            if not key: raise AIError("尚未填寫 Claude API Key")
            body = dict(model=(c.get("claude_model") or "").strip() or "claude-haiku-5-5", max_tokens=max_tokens,
                        temperature=temperature, system=system, messages=[{"role": "user", "content": user}])
            j = http_json("https://api.anthropic.com/v1/messages", body,
                          {"x-api-key": key, "anthropic-version": "2023-06-01"}, to)
            self.last_finish = j.get("stop_reason") or ""
            return "".join(x.get("text", "") for x in j.get("content", []) if x.get("type") == "text")
        if self.p == "gemini":
            key, model = (c.get("gemini_key") or "").strip(), (c.get("gemini_model") or "").strip()
            if not key: raise AIError("尚未填寫 Gemini API Key")
            if not model: raise AIError("尚未填寫模型名稱")
            body = dict(contents=[{"role": "user", "parts": [{"text": user}]}], systemInstruction={"parts": [{"text": system}]},
                        generationConfig=dict(temperature=temperature, maxOutputTokens=max_tokens, thinkingConfig={"thinkingBudget": 0}))
            if schema: body["generationConfig"]["responseMimeType"] = "application/json"
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{urllib.parse.quote(model.replace('models/', ''))}:generateContent"
            try:
                j = http_json(url, body, {"x-goog-api-key": key}, to)
            except AIError as e:
                # 部分模型不接受關閉思考,拿掉後重試
                if getattr(e, "status", 0) != 400 or "thinking" not in getattr(e, "body", "").lower(): raise
                body["generationConfig"].pop("thinkingConfig"); j = http_json(url, body, {"x-goog-api-key": key}, to)
            self.last_finish = (j.get("candidates") or [{}])[0].get("finishReason") or ""
            return "".join(p.get("text", "") for p in (((j.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []))
        raise AIError(f"未知的 AI 來源:{self.p}")

    def chat_json(self, system, user, check, tries=2, **kw):
        # 中斷續行:同樣的請求上次已經成功過就直接沿用
        ck = self.cache and AICache.key(self.label(), self.p, self.c.get("llama_model") or self.c.get(self.p + "_model") or "", system, user)
        if ck:
            o = self.cache.get(ck)
            if isinstance(o, dict) and check(o): return o
        last = None
        for k in range(tries):  # 格式不對重試:提醒格式、提高隨機性,不要送一模一樣的內容(會得到一樣的錯誤)
            if k: kw = dict(kw, temperature=min(kw.get("temperature", 0.2) + 0.4, 1.0))
            raw = self.chat(system + (RETRY_NOTE if k else ""), user, **kw)
            o = parse_json_loose(raw)
            if isinstance(o, dict) and check(o):
                if ck: self.cache.put(ck, o)
                return o
            last = o
            ai_debug(self.label(), self.last_finish, system, user, raw)
            if self.last_finish in ("length", "max_tokens", "MAX_TOKENS"):
                # 被截斷:同樣的內容重試也一樣會被截斷
                raise ai_err("AI 的回覆太長被截斷(context 或輸出長度不夠),原始回覆記錄在 ai_debug.log", fmt=True, trunc=True)
        raise ai_err("AI 回傳的格式不正確(重試仍失敗,原始回覆記錄在 ai_debug.log)" + (f":{str(last)[:80]}" if last else ""), fmt=True)


def chunk_lines(lines, limit, max_n=60):
    """依字數把行分組(每次送給 AI 的量);回傳 [(起始索引, [行...])]"""
    out, cur, n, st = [], [], 0, 0
    for i, t in enumerate(lines):
        if cur and (n + len(t) > limit or len(cur) >= max_n):
            out.append((st, cur)); cur, n, st = [], 0, i
        cur.append(t); n += len(t) + 4
    if cur: out.append((st, cur))
    return out


def fix_ok(orig, fix):
    """校正結果改太多(超過一半)就不採用,避免 AI 自己改寫內容"""
    if not fix: return False
    # 平假名 / 片假名、全形 / 半形視為相同:まりおかーと → マリオカート 這類修正不算大改
    a, b = re.sub(r"\s", "", to_kata(orig)), re.sub(r"\s", "", to_kata(fix))
    if not a or abs(len(a) - len(b)) > max(4, len(a) * 0.5): return False
    sa = set(a)
    return sum(1 for ch in b if ch in sa) >= len(b) * 0.5


def same_text(a, b):
    """只差在全形 / 半形、空格、標點 → 視為相同(這類不算校正)"""
    norm = lambda s: "".join(ch for ch in unicodedata.normalize("NFKC", s)
                             if not ch.isspace() and not unicodedata.category(ch).startswith("P"))
    return norm(a) == norm(b)


def known_names(dict_path):
    # 修正字典的熱詞與替換後的正確寫法 = 已知專有名詞
    rules, hot, _ = load_dict(dict_path)
    return list(dict.fromkeys(hot + [b for a, b in rules if not hasattr(a, "sub") and b]))[:80]


def load_glossary(path=GLOSSARY_PATH):
    # 全域術語表(舊版的 glossary.txt,所有字典共用);字典專屬的寫在 名稱.terms
    try:
        return [(t["src"], t["dst"]) for t in parse_terms(open(path, encoding="utf-8-sig").read())]
    except OSError:
        return []


FIX_SYS = ("你是直播字幕的校對員。輸入是語音辨識(Whisper)的結果,每行開頭是編號,可能有同音字、錯誤漢字、人名寫錯等錯誤。\n"
           "只修正明顯的辨識錯誤(依上下文與已知專有名詞判斷),保持原語言與原意,不要潤飾、不要增刪內容、不要翻譯、不要改標點風格;沒把握就保持原樣。\n"
           "不要改全形 / 半形(例如 ? 改成 ？、數字改全形)、不要在數字或英文前後加空格、不要加減標點;只有這類差異的行不要列出。\n"
           "人名、暱稱、作品名、歌名、品牌等專有名詞不要改,除非已知專有名詞裡有讀音相同的寫法;看不懂的片假名多半是專有名詞,照抄。\n"
           "修正後的讀音要跟原本很接近(聽錯的字讀音會像),不要換成意思通順但讀音不同的詞。\n"
           "句子讀起來不合理、很可能聽錯但不知道怎麼改時,unsure 設為 true、fix 照抄原文。\n"
           "只列出需要修正或 unsure 的行,不用修正的行不要列。\n"
           '只輸出 JSON:{"fixes":[{"n":編號,"fix":"修正後的整行","unsure":false}]}')
FIX_SCHEMA = {"type": "object", "required": ["fixes"], "properties": {"fixes": {"type": "array", "items": {
    "type": "object", "required": ["n", "fix", "unsure"],
    "properties": {"n": {"type": "integer"}, "fix": {"type": "string"}, "unsure": {"type": "boolean"}}}}}}


def name_swap(old, new, names, members=()):
    """校正有沒有把人名換掉:回傳 "drop"(甲成員改成乙成員)/ "swap"(冒出讀音不像的專有名詞)/ "" """
    a, b = gnorm(old), gnorm(new)
    if members:
        who = lambda t: {m["name"] for m in members if any(gnorm(w) in t for w in member_words(m))}
        x, y = who(a), who(b)
        if x - y and y - x: return "drop"
    for n in names:
        g = gnorm(n)
        if len(g) < 2 or g not in b or g in a: continue
        p, src = b.index(g), ""
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if j2 > p and j1 < p + len(g) or op == "delete" and p <= j1 <= p + len(g): src += a[i1:i2]
        if difflib.SequenceMatcher(None, to_kata(src), to_kata(g), autojunk=False).ratio() < 0.5: return "swap"
    return ""


# 在 venv 執行:日文斷詞與讀音(janome,純 Python,內含字典);回傳每句的 [詞, 讀音, 詞性, 詞性細類]
READ_CODE = r'''
import sys, json
try: from janome.tokenizer import Tokenizer
except ImportError: sys.stdout.write("null"); sys.exit(0)
t = Tokenizer()
out = [[[x.surface, "" if x.reading == "*" else x.reading] + x.part_of_speech.split(",")[:2] for x in t.tokenize(s)] for s in json.load(sys.stdin)]
sys.stdout.write(json.dumps(out, ensure_ascii=False))
'''
READ_STATE = {"bad": False}  # 這次執行裝不起來就不再試


def readings(texts, log=print):
    """日文讀音(在 venv 執行 janome,第一次使用時自動安裝,約 20MB);不能用時回傳 None"""
    if not texts: return []
    if READ_STATE["bad"] or not os.path.exists(VENV_PY): return None
    p = os.path.join(APP_DIR, "reading.py")

    def run():
        r = subprocess.run([VENV_PY, p], input=json.dumps(list(texts)), capture_output=True, text=True, encoding="utf-8",
                           timeout=300, env=clean_env(), creationflags=NOWIN)
        return json.loads(r.stdout)
    try:
        write_text(p, READ_CODE)
        out = run()
        if out is None:
            log("安裝日文讀音字典 janome(約 20MB,只要一次)...")
            subprocess.run([VENV_PY, "-m", "pip", "install", "--disable-pip-version-check", "janome"], capture_output=True,
                           timeout=300, env=clean_env(), creationflags=NOWIN)
            out = run()
    except (OSError, ValueError, subprocess.SubprocessError):
        out = None
    if isinstance(out, list) and len(out) == len(texts): return out
    READ_STATE["bad"] = True
    log("日文讀音字典沒有裝好:有漢字的校正一律只列為建議")
    return None


FIX_SIM = 0.8  # 修改前後的讀音至少要這麼像才自動套用
HONOR = r"(?:ちゃん|さん|くん|さま|様|君|先輩|たん|氏)"


def _toks(t, tk):
    """[(開始, 結束, 讀音, 是不是專有名詞)];沒有讀音字典時片假名連在一起、其他一個字一個"""
    out, p = [], 0
    if tk and "".join(x[0] for x in tk) == t:
        for w, r, a, b in tk:
            kana = re.fullmatch(r"[\u3041-\u3096\u30a1-\u30fc]+", w)
            out.append((p, p + len(w), r or (to_kata(w) if kana or not re.search(r"[\u3400-\u9fff]", w) else None), b == "固有名詞")); p += len(w)
        return out
    for m in re.finditer(r"[\u30a1-\u30fc]+|.", t, re.S):
        w = m.group(0)
        out.append((m.start(), m.end(), None if re.search(r"[\u3400-\u9fff\u3005]", w) else to_kata(w), False))
    return out


def fix_judge(old, new, words=(), tk_old=None, tk_new=None):
    """這個校正能不能自動套用:可以回傳空字串,不行回傳原因(讀音相近、沒有動到人名與專有名詞才可以)"""
    nums = lambda t: re.findall(r"\d+", unicodedata.normalize("NFKC", t))
    if nums(old) != nums(new): return "數字不同"
    A, B = _toks(old, tk_old), _toks(new, tk_new)
    ea, eb = {a for a, *_ in A} | {len(old)}, {a for a, *_ in B} | {len(new)}
    ed = [list(x[1:]) for x in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes() if x[0] != "equal"]
    # 每一處修改擴大到完整的詞(兩邊的前後文一樣,所以同時往外擴)
    k = 0
    while k < len(ed):
        e = ed[k]
        lo = (ed[k - 1][1], ed[k - 1][3]) if k else (0, 0)
        n = 0
        while e[0] > lo[0] and e[2] > lo[1] and (e[0] not in ea or e[2] not in eb or n == 0 and (e[0] == e[1] or e[2] == e[3])): e[0] -= 1; e[2] -= 1; n += 1
        hi = (ed[k + 1][0], ed[k + 1][2]) if k + 1 < len(ed) else (len(old), len(new))
        while e[1] < hi[0] and e[3] < hi[1] and (e[1] not in ea or e[3] not in eb): e[1] += 1; e[3] += 1
        if k and e[0] <= ed[k - 1][1] and e[0]: ed[k - 1][1], ed[k - 1][3] = e[1], e[3]; ed.pop(k); k -= 1; continue
        k += 1
    span = lambda T, a, b: [x for x in T if x[0] < b and x[1] > a]
    why, exact = "", True
    for a1, a2, b1, b2 in ed:
        ta, tb = span(A, a1, a2), span(B, b1, b2)
        sa, sb = old[a1:a2], new[b1:b2]
        ra = None if any(x[2] is None for x in ta) else "".join(x[2] for x in ta)
        rb = None if any(x[2] is None for x in tb) else "".join(x[2] for x in tb)
        same = ra is not None and ra == rb and ra != ""
        exact &= same
        if same and not re.search(r"[\u3400-\u9fff\u3005]", sa + sb): continue  # 只是平假名 / 片假名的寫法不同
        if re.match(HONOR, old[a2:]) or re.match(HONOR, new[b2:]): why = why or ("" if same and any(gnorm(w) == gnorm(sb) for w in words) else "可能是人名")
        elif any(x[3] for x in ta + tb) or re.search(r"[\u30a1-\u30fa\u30fc]{3,}", sa) or re.search(r"[\u30a1-\u30fa\u30fc]{3,}", sb):
            if not (same and any(gnorm(w) in gnorm(sb) for w in words)): why = why or "動到專有名詞"
        if why: continue
        if ra is None or rb is None: why = "沒辦法確認讀音"
        elif difflib.SequenceMatcher(None, ra, rb, autojunk=False).ratio() < FIX_SIM: why = f"讀音不像({ra or '—'}→{rb or '—'})"
    a, b = gnorm(old), gnorm(new)
    if {w for w in words if len(w) >= 2 and gnorm(w) in a} != {w for w in words if len(w) >= 2 and gnorm(w) in b} and not exact: return "動到人名或已知的專有名詞"
    return why


def fix_gate(fx, words, log=print):
    """幫每一條校正判斷能不能自動套用,結果放在 why(空白 = 有把握)"""
    todo = [f for f in fx if f["new"]]
    rd = readings([f["old"] for f in todo] + [f["new"] for f in todo], log) if todo else None
    for k, f in enumerate(todo):
        f["why"] = "AI 自己也不確定" if f["unsure"] and not f.get("swap") else "讀音不像已知的專有名詞" if f.get("swap") else \
            fix_judge(f["old"], f["new"], words, rd[k] if rd else None, rd[len(todo) + k] if rd else None)
    for f in fx:
        if not f["new"]: f["why"] = "可能聽錯,沒有建議寫法"
    return fx


def ai_fix(ai, texts, names, progress=None, members=()):
    """AI 校正:回傳 [{"i": 段落索引, "old", "new", "unsure", "swap", "why"}];new 為空表示只是可疑、沒有建議寫法;
    swap = 出現讀音不像的專有名詞(可能用錯字典);why = 不能自動套用的原因(空白 = 讀音相近,也沒有動到人名與專有名詞)"""
    out = []
    chunks = chunk_lines(texts, int(ai.c.get("chunk") or 1500))
    for k, (st, lines) in enumerate(chunks):
        if progress: progress(k, len(chunks))
        u = ""
        if names: u += "【已知專有名詞】" + "、".join(names) + "\n"
        if st: u += "【前文(不用校正)】\n" + "\n".join(texts[max(0, st - 3):st]) + "\n"
        u += "【辨識結果】\n" + "\n".join(f"{j + 1}. {t}" for j, t in enumerate(lines))
        o = ai.chat_json(FIX_SYS, u, lambda o: isinstance(o.get("fixes"), list), temperature=0.1,
                         max_tokens=max(800, sum(len(t) for t in lines) * 2), schema=FIX_SCHEMA)
        for x in o["fixes"]:
            try: n = int(x.get("n")) - 1
            except (TypeError, ValueError): continue
            if not 0 <= n < len(lines): continue
            old, new = lines[n], str(x.get("fix") or "").strip()
            new = re.sub(r"^\d+\.\s*", "", new)  # 有的模型會把編號一起抄回來
            unsure = x.get("unsure") is True
            if new == old or (new and same_text(old, new)): new = ""
            if new and not fix_ok(old, new): new, unsure = "", True  # 想大改:當成可疑,不給建議
            sw = name_swap(old, new, names, members) if new else ""
            if sw == "drop": new, unsure = "", True
            if new or unsure: out.append(dict(i=st + n, old=old, new=new, unsure=unsure or bool(sw), swap=sw == "swap"))
    if progress: progress(len(chunks), len(chunks))
    return fix_gate(out, list(dict.fromkeys(list(names) + [w for m in members for w in member_words(m)])), getattr(ai, "log", None) or print)


KANA_RE = re.compile(r"[\u3040-\u30ff]")


def clean_tr(t, src):
    """清掉模型自己加的編號、【第 N 行】【片語】這類標記,以及「原文 → 譯文」的原文"""
    t = re.sub(r"^\s*\d+\s*[.、:：]\s*", "", str(t or "")).strip()
    m = re.fullmatch(r"【([^】\n]{1,40})】", t)
    if m: return m.group(1).strip()  # 整行被【】包起來:取裡面
    for _ in range(3):
        t2 = re.sub(r"^\s*(?:【[^】\n]{0,24}】|第\s*\d+\s*行\s*[:：]?)\s*", "", t)
        if t2 == t or not t2.strip(): break
        t = t2
    if "→" in t:
        a, b = t.rsplit("→", 1)
        if b.strip() and difflib.SequenceMatcher(None, a.strip(), src).ratio() > 0.6: t = b
    return t.strip()


def untranslated(t, src, tl):
    """沒翻到:空白、或譯成中文 / 英文 / 韓文卻還有大量假名(照抄原文)"""
    if not t: return bool(src.strip())
    if tl == "ja": return False
    k = len(KANA_RE.findall(t))
    if k and same_text(t, src): return True  # 照抄原文
    return k >= 2 and k >= len(re.sub(r"[\W_]", "", t)) * 0.45


def tr_schema(n):
    # 每一行一個鍵、全部必填:本機模型只能剛好輸出 n 行,也不會把兩行併成一行而整批錯位
    ks = [str(i + 1) for i in range(n)]
    return {"type": "object", "required": ks, "additionalProperties": False, "properties": {k: {"type": "string"} for k in ks}}


def tr_list(o, n):
    """AI 的翻譯回覆 → n 行譯文;行數不對時回傳 None({"tr":[...]} 的寫法也接受)"""
    v = o.get("tr", o)
    if isinstance(v, dict): v = [v[str(i + 1)] for i in range(n)] if all(str(i + 1) in v for i in range(n)) else None
    return v if isinstance(v, list) and len(v) == n and all(isinstance(x, str) for x in v) else None



def drop_prev_echo(t, prevs):
    """譯文開頭或結尾整句重複了前一兩句的譯文 → 拿掉(模型把前文也翻進來;與 live-caption v1.25.0 相同)"""
    out = t or ""
    for q in [str(p or "").strip() for p in prevs][::-1]:
        if len(q) < 4 or len(out) <= len(q) + 1: continue
        if out.startswith(q): out = re.sub(r"^[\s,，、。.!！?？]+", "", out[len(q):])
        elif out.endswith(q): out = re.sub(r"[\s,，、]+$", "", out[:-len(q)])
    return out.strip() or t


def ctx_lines(text, n=3):
    # 短句少帶前文(避免小模型把前文也翻進來):6 字以內不帶、15 字以內只帶 1 句
    k = len(re.sub(r"[\s\W_]", "", text or ""))
    return 0 if k <= 6 else min(n, 1) if k <= 15 else n


def member_terms(members, glossary):
    """成員的名字與暱稱照原文寫(ポタチ → ポタチ),不要音譯;術語表已經指定譯名的照術語表"""
    have = {gnorm(g["src"]) for g in glossary}
    ws = dict.fromkeys(w for m in members for w in [m["name"], m["short"]] + host_aliases(m["name"]) + m["nick"] if len(w) >= 2)
    out = [dict(src=w, dst=w) for w in ws if gnorm(w) not in have]
    return out + [dict(src=a, dst=b or m["short"]) for m in members for a, b in m["wrong"].items() if len(a) >= 2 and gnorm(a) not in have]


def ai_translate(ai, texts, tl, glossary, names, style="", progress=None, keep=None):
    """AI 翻譯:一次送一批編號過的句子,回傳同樣行數的譯文;格式不對時換問法重試,再拆成一半,
    只剩一句還是不行就留空、繼續翻後面的
    glossary:術語 [{"src","dst"}](舊的 (原文, 譯名) 也可以)
    keep:已有的譯文(跟 texts 一樣長),有值的不重翻,只當作前後文"""
    tln = TL_NAME.get(tl, tl)
    glossary = [g if isinstance(g, dict) else dict(src=g[0], dst=g[1]) for g in glossary]
    sys_ = (f"你是直播字幕的翻譯員。把每一行翻譯成自然、口語的{tln},行數與順序必須跟輸入完全相同,"
            "不要合併或拆開行、不要解釋、不要加引號。人名與專有名詞前後一致。\n"
            + (f"翻譯風格補充:{style}\n" if style else "")
            + '只輸出 JSON,鍵是行號、值是那一行的譯文:{"1":"第1行譯文","2":"第2行譯文"}')
    strict_note = (f"\n注意:上一次的輸出有很多行沒有翻譯(照抄原文)或加了【】等標記。每一行都必須翻譯成{tln},"
                   "只輸出譯文本身,不要加任何標記、編號或原文。")
    plain_note = "\n注意:上一次的回覆格式不正確。只要輸出下面這幾行的譯文,不要輸出其他內容。"
    res = [t or "" for t in keep] if keep else [""] * len(texts)
    todo = [i for i, t in enumerate(res) if not t]
    names = [dict(src=n) for n in names]
    stat = dict(fail=0, row=0)  # 翻不出來的句數、連續翻不出來的句數

    def ask(st, lines, mode=""):
        """mode:"" 一般 / strict 提醒不要照抄原文 / plain 不附專有名詞與前文(避免模型把參考資料當成要翻的內容)"""
        u, text = "", "\n".join(lines)
        hit = hit_terms(text, glossary)[:30]
        if hit: u += "【譯名對照,請照用】\n" + "\n".join(f"{t['src']} → {t['dst']}" for t in hit) + "\n"
        nm = [] if mode == "plain" else [t["src"] for t in hit_terms(text, names)[:30]]  # 只附這幾行有出現的
        if nm: u += "【這幾行裡的專有名詞(僅供參考,不要輸出這份清單)】" + "、".join(nm) + "\n"
        n = ctx_lines(lines[0]) if st and mode != "plain" else 0
        if n: u += "【前文(僅供參考,不要翻譯)】\n" + "\n".join(texts[max(0, st - n):st]) + "\n"
        u += f"【請翻譯這 {len(lines)} 行】\n" + "\n".join(f"{j + 1}. {t}" for j, t in enumerate(lines))
        o = ai.chat_json(sys_ + dict(strict=strict_note, plain=plain_note).get(mode, ""), u,
                         lambda o: tr_list(o, len(lines)) is not None, tries=1, temperature=0.7 if mode == "plain" else 0.3,
                         max_tokens=max(800, sum(len(t) * 4 + 8 for t in lines)), schema=tr_schema(len(lines)))
        out = [clean_tr(t, s) for t, s in zip(tr_list(o, len(lines)), lines)]
        # 譯文只是一個原文沒有的專有名詞、或列出好幾個:把參考資料抄過來了
        echo = lambda t, s: any(t == x and x not in s for x in nm) or sum(1 for x in nm if x in t and x not in s) >= 2
        return out, [j for j, (t, s) in enumerate(zip(out, lines)) if untranslated(t, s, tl) or echo(t, s)]

    def ask2(st, lines):
        try:
            return ask(st, lines)
        except AIError as e:
            if not e.fmt or (e.trunc and len(lines) > 1) or (ai.cancel and ai.cancel.is_set()): raise
        return ask(st, lines, "plain")

    def run(st, lines, depth=0):
        many = lambda bad: len(bad) > max(1, len(lines) // 5)
        try:
            out, bad = ask2(st, lines)
            if many(bad):  # 很多行沒翻到:加強提醒重試一次
                try:
                    out2, bad2 = ask(st, lines, "strict")
                    if len(bad2) < len(bad): out, bad = out2, bad2
                except AIError as e:
                    if not e.fmt: raise
        except AIError as e:
            if e.conn or (ai.cancel and ai.cancel.is_set()): raise
            if len(lines) > 1 and (e.fmt or depth < 4):
                h = len(lines) // 2
                run(st, lines[:h], depth + 1); run(st + h, lines[h:], depth + 1); return
            if not e.fmt: raise
            stat["fail"] += 1; stat["row"] += 1  # 只剩一句還是不行:留空,繼續翻後面的
            if stat["row"] >= 10: raise AIError("連續 10 句都沒有得到正確格式的回覆,先停下來(可能是模型不適合或 llama-server 狀態異常):" + str(e))
            return
        stat["row"] = 0
        if many(bad) and len(lines) > 1 and depth < 2:  # 還是很多沒翻到:拆小一點再試
            h = len(lines) // 2
            run(st, lines[:h], depth + 1); run(st + h, lines[h:], depth + 1); return
        for j, t in enumerate(out):
            if j in bad: res[st + j] = ""; continue  # 仍沒翻到的留空,雙語字幕只顯示原文
            prev = [res[st + j - 2] if st + j >= 2 else "", res[st + j - 1] if st + j >= 1 else ""]
            res[st + j] = drop_prev_echo(t, prev)

    chunks, i = [], 0
    while i < len(todo):  # 連續要翻的句子為一組,再依字數分批
        j = i
        while j + 1 < len(todo) and todo[j + 1] == todo[j] + 1: j += 1
        a = todo[i]
        chunks += [(a + st, lines) for st, lines in chunk_lines(texts[a:todo[j] + 1], int(ai.c.get("chunk") or 1500), 40)]
        i = j + 1
    for k, (st, lines) in enumerate(chunks):
        if progress: progress(k, len(chunks))
        run(st, lines)
    if tl.startswith("zh"):  # 譯文混進韓文、英文等其他語言:單獨重翻那幾句
        for i in [i for i in todo if res[i] and leaks(res[i], texts[i])][:40]:
            try: out, bad = ask(i, [texts[i]], "plain")
            except AIError as e:
                if not e.fmt: raise
                continue
            if not bad and not leaks(out[0], texts[i]): res[i] = out[0]
    if todo and stat["fail"] == len(todo): raise ai_err("AI 沒有翻出任何一句(原始回覆記錄在 ai_debug.log)", fmt=True)
    if progress: progress(len(chunks), len(chunks))
    return res


GT_STATE = {"last": 0.0}


def google_translate(texts, tl, cancel=None, progress=None, pause=None):
    """Google 免費端點:每次把多行用換行合併送出(約 1500 字),請求之間至少間隔 0.7 秒;
    被暫時封鎖(HTTP 429 / 回傳驗證網頁)時等 60 秒再試一次"""
    res = [""] * len(texts)

    def wait_block():
        for _ in range(60):  # 被暫時限制:等 60 秒再試一次
            if cancel and cancel.is_set(): raise AIError("已停止")
            time.sleep(1)

    def req(q):
        for attempt in range(2):
            wait = GT_STATE["last"] + 0.7 - time.time()
            if wait > 0: time.sleep(wait)
            GT_STATE["last"] = time.time()
            url = ("https://translate.googleapis.com/translate_a/single?client=gtx&dt=t&sl=auto&tl="
                   + urllib.parse.quote(tl) + "&q=" + urllib.parse.quote(q))
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as r:
                    body = r.read().decode("utf-8", "replace")
            except urllib.error.HTTPError as e:
                if e.code in (429, 503) and not attempt: wait_block(); continue
                raise AIError(f"Google 翻譯 HTTP {e.code}")
            except urllib.error.URLError as e:
                raise AIError(f"無法連線 Google 翻譯({e.reason})")
            try:
                j = json.loads(body)
            except ValueError:  # 被封鎖時有時回 200 + 驗證網頁
                if not attempt: wait_block(); continue
                raise AIError("Google 翻譯暫時限制請求,請稍後再試")
            return "".join(x[0] for x in (j[0] or []) if x and x[0])
        raise AIError("Google 翻譯暫時限制請求,請稍後再試")

    chunks = chunk_lines(texts, 1500, 50)
    for k, (st, lines) in enumerate(chunks):
        wait_pause(pause, cancel)
        if cancel and cancel.is_set(): raise AIError("已停止")
        if progress: progress(k, len(chunks))
        out = req("\n".join(lines)).split("\n")
        if len(out) != len(lines):  # 行數對不上:逐行翻譯
            out = [req(t) if t.strip() else "" for t in lines]
        for j, t in enumerate(out): res[st + j] = t.strip()
    if progress: progress(len(chunks), len(chunks))
    return res


DEEPL_TL = {"zh-TW": "ZH-HANT", "zh-CN": "ZH-HANS", "ja": "JA", "en": "EN-US", "ko": "KO"}


def deepl_translate(texts, tl, key, cancel=None, progress=None, pause=None):
    key = (key or "").strip()
    if not key: raise AIError("尚未填寫 DeepL API Key")
    host = "api-free.deepl.com" if key.endswith(":fx") else "api.deepl.com"  # 免費版金鑰結尾為 :fx
    res = [""] * len(texts)
    n = (len(texts) + 49) // 50
    for k in range(n):
        wait_pause(pause, cancel)
        if cancel and cancel.is_set(): raise AIError("已停止")
        if progress: progress(k, n)
        part = texts[k * 50:(k + 1) * 50]
        body = {"text": [t or " " for t in part], "target_lang": DEEPL_TL.get(tl, tl.upper())}
        if k: body["context"] = "\n".join(texts[max(0, k * 50 - 3):k * 50])  # 前文只當參考,不翻譯也不計費
        j = http_json(f"https://{host}/v2/translate", body, {"Authorization": "DeepL-Auth-Key " + key}, 60)
        for i, x in enumerate(j.get("translations", [])): res[k * 50 + i] = (x.get("text") or "").strip()
    if progress: progress(n, n)
    return res


def bilingual_srt(segs, trs, labels=None):
    # 雙語字幕:上行原文(多行接成一行,多人連動時前面標註說話者)、下行譯文
    return "".join(f"{i}\n{fmt_ts(s['start'])} --> {fmt_ts(s['end'])}\n{label_text(flat(s['text']), n)}" + (f"\n{t}" if t else "") + "\n\n"
                   for i, (s, t, n) in enumerate(zip(segs, trs, labels or [""] * len(segs)), 1))


def bi_match(segs, bi, names=()):
    """雙語字幕裡還能沿用的譯文(原文沒改的句子),跟 segs 一樣長;原文改過或新增的是 None。names:說話者標註用的名字(比對時去掉)"""
    a = [flat(strip_label(x["text"].split("\n")[0], names)) for x in bi]
    b = [flat(s["text"]) for s in segs]
    tr = ["\n".join(x["text"].split("\n")[1:]) for x in bi]
    if a == b: return tr
    out = [None] * len(b)
    for m in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        out[m.b:m.b + m.size] = tr[m.a:m.a + m.size]
    return out


SPK_BI = {"on": True}  # 雙語字幕要不要標註說話者(跟著主視窗的設定)


def spk_bi_on():
    return SPK_BI["on"]


def bi_stale(srt):
    """校對後雙語字幕是不是舊的:沒有雙語字幕或內容一致 → None;否則回傳 (要重翻的句數, 說明)"""
    p = sub_base(srt) + ".bi.srt"
    if srt.lower().endswith((".bi.srt", ".orig.srt", ".partial.srt", ".spk.srt")) or not os.path.exists(p): return None
    try: segs, bi = parse_srt(srt), parse_srt(p)
    except (OSError, ValueError): return None
    n = sum(1 for t in bi_match(segs, bi, label_names(srt)) if t is None)
    if n: return n, f"{n} 句的原文改過"
    key = lambda x: [(fmt_ts(s["start"]), fmt_ts(s["end"])) for s in x]
    return (0, "時間或段落改過") if key(segs) != key(bi) else None


# ---- 多人連動:成員表、說話者標記(聲紋) ----
SPK_CODE = r'''
# 在 venv 執行:把每段字幕的聲音算成聲紋向量,再依相似程度分群;算過的存在快取,字幕小改時只補算新的段落
import sys, json, os, base64
import numpy as np
SR = 16000


def mel_bank(n=80, nfft=512, lo=20.0):
    mel = lambda f: 1127.0 * np.log(1.0 + f / 700.0)
    a, b = mel(lo), mel(SR / 2)
    d, fm = (b - a) / (n + 1), mel(np.arange(nfft // 2) * SR / nfft)
    out = np.zeros((n, nfft // 2 + 1), np.float32)
    for i in range(n):
        l, c, r = a + i * d, a + (i + 1) * d, a + (i + 2) * d
        out[i, :nfft // 2] = np.maximum(0, np.minimum((fm - l) / (c - l), (r - fm) / (r - c)))
    return out


BANK, WIN = mel_bank(), np.hamming(400).astype(np.float32)


def fbank(x):
    """80 維 log-mel(與 Kaldi 相同的算法,聲紋模型就是用這種特徵訓練的),再減掉整段平均"""
    n = 1 + (len(x) - 400) // 160
    if n < 25: return None  # 太短(不到 0.3 秒)的聲音不算
    fr = np.lib.stride_tricks.as_strided(x, (n, 400), (x.strides[0] * 160, x.strides[0])).astype(np.float32)
    fr = fr - fr.mean(1, keepdims=True)
    fr = np.concatenate([fr[:, :1] * 0.03, fr[:, 1:] - 0.97 * fr[:, :-1]], 1) * WIN
    p = np.abs(np.fft.rfft(fr, 512)) ** 2
    f = np.log(np.maximum(p @ BANK.T, 1.1920929e-07)).astype(np.float32)
    return f - f.mean(0)


def load_audio(path):
    import av
    buf = bytearray()
    with av.open(path) as c:
        rs = av.AudioResampler(format="s16", layout="mono", rate=SR)
        for fr in c.decode(c.streams.audio[0]):
            fr.pts = None
            for o in rs.resample(fr): buf += o.to_ndarray().tobytes()
        for o in rs.resample(None): buf += o.to_ndarray().tobytes()
    return np.frombuffer(bytes(buf), np.int16)


def enc(v):
    v = v / max(float(np.linalg.norm(v)), 1e-9)
    return base64.b64encode(np.round(v * 127 / max(float(np.abs(v).max()), 1e-9)).astype(np.int8).tobytes()).decode()


def dec(s):
    v = np.frombuffer(base64.b64decode(s), np.int8).astype(np.float32)
    return v / max(float(np.linalg.norm(v)), 1e-9)


def kmeans(E, k):
    best = None
    for seed in range(20):
        r = np.random.default_rng(seed); C = [E[r.integers(len(E))]]
        for _ in range(k - 1):
            p = np.clip(1 - (E @ np.array(C).T).max(1), 1e-6, None) ** 2
            C.append(E[r.choice(len(E), p=p / p.sum())])
        C = np.array(C)
        for _ in range(40):
            l = (E @ C.T).argmax(1)
            N = np.array([E[l == j].sum(0) if (l == j).any() else C[j] for j in range(k)])
            N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
            if np.allclose(C, N): break
            C = N
        s = float((E @ C.T).max(1).sum())
        if best is None or s > best[0]: best = (s, C, l)
    return best[1], best[2]


def spans(path, ps):
    """只解碼需要的時段(長直播不用整場讀完);回傳 [(開始, float32 聲音)]"""
    import av
    out = []
    with av.open(path) as c:
        st = c.streams.audio[0]
        for a, b in ps:
            c.seek(int(max(a - 1, 0) / st.time_base), stream=st)
            rs, buf, first = av.AudioResampler(format="s16", layout="mono", rate=SR), bytearray(), None
            for fr in c.decode(st):
                if fr.time is None or fr.time + fr.samples / fr.sample_rate < a: continue
                if fr.time > b: break
                if first is None: first = fr.time
                fr.pts = None
                for o in rs.resample(fr): buf += o.to_ndarray().tobytes()
            for o in rs.resample(None): buf += o.to_ndarray().tobytes()
            k = int(max(a - (first if first is not None else a), 0) * SR)
            out.append((max(a, first if first is not None else a), np.frombuffer(bytes(buf), np.int16)[k:k + int((b - a) * SR)]))
    return out


def speech(x):
    """有人說話的時段 [(開始, 結束)](秒)"""
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    return [(t["start"] / SR, t["end"] / SR) for t in get_speech_timestamps(x.astype(np.float32) / 32768, vad_options=VadOptions(min_silence_duration_ms=300, speech_pad_ms=50))]


def even(xs, n):
    return xs if len(xs) <= n else [xs[int(i * len(xs) / n)] for i in range(n)]


def cut(ts):  # 說話的時段切成 2~4 秒的片段
    out = []
    for a, b in ts:
        k = max(1, int(np.ceil((b - a) / 4)))
        if (b - a) / k >= 1.8: out += [(a + (b - a) * i / k, a + (b - a) * (i + 1) / k) for i in range(k)]
    return out


def voice_file(path, segs, emb):
    """單人音檔:平均取樣約 90 個片段,依聲音分組(最大的一組就是主要說話的人)"""
    import av
    got = []
    if segs:  # 有字幕:直接用字幕的時段
        ps = [((a + b) / 2 - min(b - a, 4) / 2, (a + b) / 2 + min(b - a, 4) / 2) for a, b in even([s for s in segs if 2 <= s[1] - s[0] <= 15], 90)]
        got = [(a, a + len(x) / SR, x) for a, x in spans(path, ps)]
    if len(got) < 12:
        with av.open(path) as c: dur = float(c.duration or 0) / 1e6
        if dur > 900:
            got = []
            for a, x in spans(path, [(dur * (0.03 + 0.94 * i / 45), dur * (0.03 + 0.94 * i / 45) + 14) for i in range(45)]):
                got += [(a + p, a + q, x[int(p * SR):int(q * SR)]) for p, q in even(cut(speech(x)), 2)]
        else:
            x = load_audio(path)
            got = [(p, q, x[int(p * SR):int(q * SR)]) for p, q in even(cut(speech(x)), 90)]
    cl = [(a, b, v) for a, b, v in ((a, b, emb(x)) for a, b, x in got) if v is not None]
    if len(cl) < 4: raise ValueError("說話的片段太少(至少要有 10 秒左右清楚的說話聲)")
    E = np.array([dec(v) for _, _, v in cl])
    S, G = E @ E.T, [[i] for i in range(len(E))]
    M = S.copy(); np.fill_diagonal(M, -1)
    while len(G) > 1:  # 平均相似度夠高的合成同一組(同一人約 0.6,不同人約 0.4)
        i, j = divmod(int(M.argmax()), len(M))
        if M[i, j] < 0.5: break
        i, j = min(i, j), max(i, j)
        w = (M[i] * len(G[i]) + M[j] * len(G[j])) / (len(G[i]) + len(G[j]))
        G[i] += G[j]; del G[j]
        M[i], M[:, i] = w, w; M[i, i] = -1
        M = np.delete(np.delete(M, j, 0), j, 1)
    big = sorted((g for g in G if len(g) >= 3), key=len, reverse=True)[:3]
    if not big: raise ValueError("每個片段的聲音都不一樣,找不到主要說話的人")
    cen = lambda g: (lambda c: c / np.linalg.norm(c))(E[g].mean(0))
    C = np.array([cen(g) for g in big]); sim = E @ C.T
    lab = np.where(sim.max(1) >= 0.55, sim.argmax(1), -1)
    out = []
    for j in range(len(big)):
        g = np.flatnonzero(lab == j)
        if len(g) < 3: continue
        c = cen(g); s = E[g] @ c
        best = [int(g[k]) for k in np.argsort(-s)[:max(8, len(g) // 2)]]  # 代表片段:最像的一半裡,平均散布在整場
        out.append(dict(c=enc(c), n=len(g), r=round(len(g) / len(E), 3), clips=[[round(cl[k][0], 2), round(cl[k][1], 2)] for k in sorted(even(best, 8))]))
    if not out: raise ValueError("找不到主要說話的人")
    return dict(n=len(E), groups=sorted(out, key=lambda x: -x["n"]))


def voice(job):
    import onnxruntime as ort
    say = lambda **k: print(json.dumps(k, ensure_ascii=False), flush=True)
    o = ort.SessionOptions(); o.intra_op_num_threads = max(1, min(6, (os.cpu_count() or 4) // 2))
    ss = ort.InferenceSession(job["model"], o, providers=["CPUExecutionProvider"])
    def emb(x):
        if len(x) < SR or float(np.abs(x.astype(np.float32)).mean()) < 20: return None
        f = fbank(x)
        return None if f is None else enc(ss.run(None, {"feats": f[None]})[0][0])
    res = []
    for i, f in enumerate(job["files"], 1):
        say(log=f"分析聲音 {i} / {len(job['files'])}:{os.path.basename(f['media'])}")
        try: res.append(voice_file(f["media"], f.get("segs"), emb))
        except Exception as e:
            t = str(e) if type(e) is ValueError else "這個檔案沒有聲音" if isinstance(e, IndexError) else "讀不到這個檔案的聲音"
            res.append(dict(err=t))
    json.dump(res, open(job["out"], "w", encoding="utf-8"))
    say(ok=True)


def main(job):
    say = lambda **k: print(json.dumps(k, ensure_ascii=False), flush=True)
    key = lambda a, b: f"{a:.2f}-{b:.2f}"
    try: old = json.load(open(job["out"], encoding="utf-8"))
    except (OSError, ValueError): old = {}
    vec = old.get("vec", {}) if old.get("sig") == job["sig"] else {}
    todo = [s for s in job["segs"] if key(*s) not in vec]
    if todo:
        import onnxruntime as ort
        say(log="讀取聲音...")
        x = load_audio(job["media"])
        o = ort.SessionOptions(); o.intra_op_num_threads = max(1, min(6, (os.cpu_count() or 4) // 2))
        ss = ort.InferenceSession(job["model"], o, providers=["CPUExecutionProvider"])
        def emb(a, b):
            c = x[int(a * SR):int(b * SR)]
            if len(c) < 800 or float(np.abs(c.astype(np.float32)).mean()) < 20: return None  # 幾乎沒聲音
            f = fbank(c)
            return None if f is None else enc(ss.run(None, {"feats": f[None]})[0][0])
        last = -1
        for i, (a, b) in enumerate(todo):
            v, w = emb(a, b), []
            if v and b - a >= 3:  # 長的段落再切成約 2 秒一塊:看是不是不只一個人在說話
                n = max(2, round((b - a) / 2)); h = (b - a) / n
                w = [z for z in (emb(a + j * h, a + (j + 1) * h) for j in range(n)) if z]
            vec[key(a, b)] = [v, w]
            pc = (i + 1) * 100 // len(todo)
            if pc // 10 != last: last = pc // 10; say(log=f"計算聲紋 {pc}%")
    use = [s for s in job["segs"] if s[1] - s[0] >= 2.5 and vec[key(*s)][0]]
    cl = {}
    if len(use) >= job["k"] * 3:
        E = np.array([dec(vec[key(*s)][0]) for s in use])
        C, l = kmeans(E, job["k"]); sim = (E @ C.T).max(1)
        cl = {"c": [enc(c) for c in C], "l": [[a, b, int(j), round(float(z), 3)] for (a, b), j, z in zip(use, l, sim)]}
    keep = {key(*s): vec[key(*s)] for s in job["segs"]}
    tmp = job["out"] + ".tmp"
    json.dump(dict(sig=job["sig"], k=job["k"], vec=keep, cl=cl), open(tmp, "w", encoding="utf-8"))
    os.replace(tmp, job["out"])
    say(ok=True)


if __name__ == "__main__":
    try:
        job_ = json.load(open(sys.argv[1], encoding="utf-8"))
        (voice if job_.get("voice") else main)(job_)
    except Exception as e:
        print(json.dumps({"err": f"{type(e).__name__}: {e}"}, ensure_ascii=False), flush=True); sys.exit(1)
'''

# 在 venv 執行:把混進繁體中文裡的簡體句子轉成繁體(OpenCC);成員名字、含假名的引號內容不動
TRAD_CODE = r'''
import sys, json, re
from opencc import OpenCC
d = json.load(sys.stdin)
full, st, ts = OpenCC("s2twp"), OpenCC("s2t"), OpenCC("t2s")
# 繁體文章也會用到的字(后、里、台、干...)不能當成簡體的證據
BOTH = set("后里台干了吃只面系制向周致表准克斗范征托于云出谷郁松回胡卷扎冲并佣仆几丑借冬千叶吁咸困复征御恤愿才折采旋曲朱漓舍蒙霉余游岳占志秋家杰杠栗梁升")
memo = {}
def simp(c):
    if c not in memo: memo[c] = "\u4e00" <= c <= "\u9fff" and c not in BOTH and st.convert(c) != c and ts.convert(c) == c
    return memo[c]
KEEP = sorted((k for k in d.get("keep", []) if k), key=len, reverse=True)
QUOTE = r"[\u300c\u300e\uff08(][^\u300c\u300d\u300e\u300f\uff08\uff09()]*[\u3040-\u30ff][^\u300c\u300d\u300e\u300f\uff08\uff09()]*[\u300d\u300f\uff09)]"
PAT = re.compile("(" + "|".join([re.escape(k) for k in KEEP] + [QUOTE]) + ")")
def usual(a, b):  # OpenCC 會把 岩、台、污、秘 換成不常用的字(巖、臺、汙、祕);原文沒有這些字就換回來
    for x, y in ("巖岩", "臺台", "汙污", "祕秘"):
        if x not in a: b = b.replace(x, y)
    return b
def conv(t):
    out = []
    for s in re.split(r"(?<=[\u3002\uff01\uff1f!?\n])", t):
        rest = PAT.sub("", s)
        ja = len(re.findall(r"[\u3041-\u3096]", rest))
        if ja >= 4 and ja >= len(rest) * 0.2: out.append(s); continue  # 日文句子不轉(企画、学校 是日文漢字)
        if any(simp(c) for c in rest):
            s = "".join(p if i % 2 else usual(p, full.convert(p)) for i, p in enumerate(PAT.split(s)))
        out.append(s)
    return "".join(out)
sys.stdout.write(json.dumps([conv(t) for t in d["texts"]], ensure_ascii=False))
'''

SPK_MODEL_URL = ("https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/"
                 "wespeaker_en_voxceleb_resnet34_LM.onnx")  # WeSpeaker ResNet34-LM(CC BY 4.0),約 26MB
SPK_MODEL_SHA = "ce2c5db3fb2c438f1d58de35577c951bc27ea0d41ef74968de4a480a1a59e39b"
SPK_MODEL = os.path.join(FW_DIR, "models", "wespeaker_resnet34_LM.onnx")
SPK_CACHE_DIR = os.path.join(APP_DIR, "spkcache")   # 聲紋計算結果(每個影音檔一份,可以刪)
MEMBERS_PATH = os.path.join(APP_DIR, "members.json")  # 成員表:本名、簡稱、暱稱、聽錯的寫法
VOICES_PATH = os.path.join(APP_DIR, "voices.json")   # 成員的聲音樣本(聲紋向量,不是錄音;只存在這台電腦)
COLLAB_ITEMS = [("自動", "auto"), ("開啟", "on"), ("關閉", "off")]
SPK_MARGIN = 0.08   # 第一名比第二名至少要像這麼多才標註
SPK_MIN = 0.30      # 跟最像的人也不到這個程度 → 不標註(BGM、來賓、多人一起喊)
SPK_SEP = "\uff1a"


def load_json(path, default):
    try: v = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError): return default
    return v if isinstance(v, type(default)) else default


def member_short(name):
    """標註用的簡稱:「紅愛しゅり」→ しゅり;「モニカ・メロディア」→ モニカ"""
    m = re.match(r"^[\u4e00-\u9fff\u3005]+([\u3040-\u30ff\u30fc]{2,})$", name or "")
    if m: return m.group(1)
    p = [x for x in re.split(r"[\s\u30fb\uff65]+", name or "") if x]
    if len(p) > 1 and len(p[0]) >= 2: return p[0]
    t = re.sub(r"[^\w\s]+$", "", name or "")  # 最後的裝飾符號不算:よしか⁂ → よしか
    return t if len(t) >= 2 else (name or "")


# 在 venv 執行:讀影音檔裡的標籤(yt-dlp --embed-metadata 會寫入標題、頻道名稱、網址與概要欄)
TAG_CODE = r'''
import sys, json, av
with av.open(sys.argv[1]) as c:
    m = {}
    for s in list(c.streams) + [c]: m.update({k.lower(): str(v) for k, v in (s.metadata or {}).items() if v})
sys.stdout.write(json.dumps(m, ensure_ascii=False))
'''
TAG_MEM, TAG_SKIP = {}, {"on": False}


def media_tags(path):
    """影音檔的標籤:dict(title, channel, desc, id);沒有或讀不到時是空的 dict(同一個檔案只讀一次)"""
    try: st = os.stat(path or "")
    except (OSError, ValueError): return {}
    if not path.lower().endswith(MEDIA_EXT): return {}
    key, cp = f"{os.path.normcase(os.path.abspath(path))}|{st.st_size}|{int(st.st_mtime)}", os.path.join(APP_DIR, "tags.json")
    if key not in TAG_MEM: TAG_MEM.update(load_json(cp, {}))
    if key in TAG_MEM: return TAG_MEM[key]
    if TAG_SKIP["on"] or not os.path.exists(VENV_PY): return {}
    p = os.path.join(APP_DIR, "tags.py")
    try:
        write_text(p, TAG_CODE)
        r = subprocess.run([VENV_PY, p, path], capture_output=True, text=True, encoding="utf-8", timeout=20, env=clean_env(), creationflags=NOWIN)
        m = json.loads(r.stdout) if r.returncode == 0 else {}
    except (OSError, ValueError, subprocess.SubprocessError):
        return {}
    txt = "\n".join(m.get(k, "") for k in ("comment", "purl", "description", "synopsis"))
    v = re.search(r"(?:watch\?v=|youtu\.be/|/live/|/shorts/)([A-Za-z0-9_-]{11})", txt)
    desc = max((m.get(k, "") for k in ("description", "synopsis", "comment")), key=len)
    # 有 YouTube 網址時,artist 才是頻道名稱(一般音樂檔的 artist 是歌手)
    d = dict(title=m.get("title", ""), channel=(m.get("channel") or m.get("uploader") or m.get("artist", "")).strip() if v else "",
             desc=re.sub(r"^https?://\S+\s*", "", desc)[:3000], id=v.group(1) if v else "")
    TAG_MEM[key] = d
    try: write_text(cp, json.dumps(dict(list(TAG_MEM.items())[-300:]), ensure_ascii=False))
    except OSError: pass
    return d


def tags_of(srts, src=None):
    """這場的影音檔標籤(沒有指定影音檔時找字幕旁邊同名的)"""
    f = src if src and src.lower().endswith(MEDIA_EXT) else next((x for x in (find_media(p) for p in srts) if x), "")
    return media_tags(f) if f else {}


def load_members():
    out = []
    for m in load_json(MEMBERS_PATH, {}).get("members") or []:
        if isinstance(m, dict) and str(m.get("name") or "").strip():
            out.append(dict(name=m["name"].strip(), short=(m.get("short") or "").strip() or member_short(m["name"].strip()),
                            nick=[str(x) for x in m.get("nick") or []],
                            wrong={str(a): str(b or "") for a, b in (m.get("wrong") or {}).items()}))
    return out


def save_members(ms, **extra):
    """extra:renames(改過的本名 → 現在的本名)、shorts(以前用過的標註名字)、hosts(頻道 → 主播本名),沒給就沿用"""
    old = load_json(MEMBERS_PATH, {})
    os.makedirs(APP_DIR, exist_ok=True)
    write_text(MEMBERS_PATH, json.dumps(dict(members=ms, **{k: extra.get(k, old.get(k)) for k in ("renames", "shorts", "hosts") if extra.get(k, old.get(k))}),
                                        ensure_ascii=False, indent=1))


def member_renames():
    """{以前的本名: 現在的本名}:別的字幕、摘要裡存的還是舊名字,讀的時候換掉"""
    d = {a: b for a, b in (load_json(MEMBERS_PATH, {}).get("renames") or {}).items() if a and b}
    def end(n, k=0): return end(d[n], k + 1) if n in d and k < 9 else n
    return {a: end(a) for a in d if end(a) != a}


def update_member(old, m):
    """存一位成員;改了本名時,聲音樣本、暱稱併到新名字(新名字已經有了就合併),並記住舊名字對應到誰"""
    ms, d = load_members(), load_json(MEMBERS_PATH, {})
    ren, shorts = dict(d.get("renames") or {}), list(d.get("shorts") or [])
    prev = next((x for x in ms if x["name"] == old), None)
    if prev and prev["short"] != m["short"] and prev["short"] not in shorts: shorts.append(prev["short"])
    ren.pop(m["name"], None)
    if old and old != m["name"]:
        t = next((x for x in ms if x["name"] == m["name"]), None)
        if t:  # 併到成員表裡已經有的那一位
            m = dict(m, short=t["short"], nick=list(dict.fromkeys(t["nick"] + m["nick"])), wrong=dict(m["wrong"], **t["wrong"]))
        ms = [x for x in ms if x["name"] != old]; ren[old] = m["name"]
        v = load_voices(); src = voice_src(v)
        if old in v:
            for d_ in (v, src): d_[m["name"]] = d_.get(m["name"], []) + d_.pop(old)
            save_voices(v, src)
    if any(x["name"] == m["name"] for x in ms): ms = [m if x["name"] == m["name"] else x for x in ms]
    else: ms.append(m)
    save_members(ms, renames=ren, shorts=shorts)
    return m


def rename_text(t, ren):
    """文字裡的舊名字換成新名字(已經是新名字的不動)"""
    if not ren or not t: return t
    pat = "|".join(re.escape(x) for x in sorted(set(ren) | set(ren.values()), key=len, reverse=True))
    return re.sub(pat, lambda m: ren.get(m.group(0), m.group(0)), t)


def rename_summary(r):
    """整理好之後才改的本名:直接換掉結果裡的舊名字,不用重跑 AI;回傳有沒有改"""
    ren = member_renames()
    st = r.get("stats") or {}
    old = [n for n in dict.fromkeys((r.get("members") or []) + (st.get("who") or [])) if n in ren]
    if not old: return False
    ren = {n: ren[n] for n in old}
    fix = lambda t: rename_text(t, ren)
    for k in list(r):
        if k in CLEAN_KEYS + ("members", "checked"): r[k] = map_str(r[k], fix)
    r["members"] = list(dict.fromkeys(r.get("members") or []))
    if st:
        st["who"] = list(dict.fromkeys(fix(n) for n in st.get("who") or []))
        for b in st.get("bins") or []:
            t = {}
            for n, x in b["talk"].items(): t[fix(n)] = t.get(fix(n), 0) + x
            b["talk"] = t
    return True


def new_member(name):
    return dict(name=name, short=member_short(name), nick=[], wrong={})


def put_member(m):
    """新增或更新成員表裡的一位(依本名)"""
    ms = load_members()
    for i, x in enumerate(ms):
        if x["name"] == m["name"]: ms[i] = m; break
    else: ms.append(m)
    save_members(ms)


def member_words(m):
    """這位成員所有的稱呼(本名、簡稱、暱稱、聽錯的寫法)"""
    return [x for x in dict.fromkeys([m["name"], m["short"]] + host_aliases(m["name"]) + m["nick"] + list(m["wrong"])) if len(x) >= 2]


GENERIC_PART = re.compile(r"雑談|歌枠|朝活|昼活|初見|歓迎|asmr|ゲーム|配信|実況|コラボ|同時視聴|晩酌|切り抜き|切抜|新人|v-?tuber|記念|耐久|参加型|概要|"
                          r"お絵|作業|睡眠|歌ってみた|karaoke|live|shorts?|vol\.?|part|#|\d{2,}|睡|雜談|聯動|遊戲", re.I)


VID_LAST = set("AEIMQUYcgkosw048")  # YouTube 影片 ID 的最後一個字只會是這 16 個


def id_like(s):
    """像不像 YouTube 影片 ID:11 個英數字(含 - _),而且不是普通英文單字"""
    return bool(re.fullmatch(r"[A-Za-z0-9_-]{11}", s)) and s[-1] in VID_LAST \
        and bool(re.search(r"\d|[a-z][A-Z]|[A-Z]{2}.*[a-z]", s))


def split_id(stem):
    """檔名 → (標題, 影片 ID)。ID 後面可能還有別的字尾(_converted、.bi、_part1、 (1)…),所以不能直接把最後 11 個字當成 ID"""
    stem = stem or ""
    for pre, tail in ((r"[-\[(]", r"[\])]?(?:[_. \-(\[][\x20-\x7e]{0,30})?$"), (r"[_ ]", r"[\])]?$")):
        for m in re.finditer(rf"(?={pre}([A-Za-z0-9_-]{{11}})({tail}))", stem):
            if m.start() and id_like(m.group(1)): return stem[:m.start()].rstrip(" -_[("), m.group(1)
    return stem, ""


def odd_name(n):
    """不像人名、比較像影片 ID 碎片的名字(例:cHYMzk、モニカ・メロデ-7R)"""
    n = n or ""
    return bool(re.search(r"[\u3040-\u9fff][-_][A-Za-z0-9_-]{1,11}$", n) or re.fullmatch(r"[a-z]+[A-Z]{2,}[A-Za-z0-9_-]*", n)
                or re.fullmatch(r"(?=.*\d)(?=.*[a-z])(?=.*[A-Z])[A-Za-z0-9_-]{4,11}", n))


def title_names(title):
    """標題裡並列的名字:【A/B/C】(檔名裡的 / 會變成 _ 或 ⧸);回傳 [(名字, 是不是被截斷)]"""
    t = split_id(title)[0]
    best = []
    for m in re.finditer(r"[\u3010\[]([^\u3010\u3011\[\]]*)(\u3011|\]|$)", t):
        ps = [p.strip(" \u3000・") for p in re.split(r"[/\uff0f\u29f8_×✕&\uff06、,]|\s[xX]\s", m.group(1))]
        ps = [p for p in ps if p]
        ok = [(p, not m.group(2) and i == len(ps) - 1) for i, p in enumerate(ps)
              if 2 <= len(p) <= 20 and not GENERIC_PART.search(p) and re.search(r"[\u3040-\u9fffA-Za-z]", p) and not odd_name(p)]
        if len(ps) >= 2 and len(ok) == len(ps) and len(ok) > len(best): best = ok
    return best


def stream_desc(srts, src=None):
    for p in [x for x in list(srts) + [src] if x]:
        b = sub_base(p) if p.lower().endswith((".srt", ".txt", ".json")) else os.path.splitext(p)[0]
        for ij in (b + ".info.json", os.path.splitext(b)[0] + ".info.json"):
            try: return str(json.load(open(ij, encoding="utf-8")).get("description") or "")[:3000]
            except (OSError, ValueError, AttributeError): pass
    return tags_of(srts, src).get("desc", "")


def detect_members(srts, src=None):
    """從標題、頻道名稱、說明欄找成員:回傳 (成員表裡有的, 標題裡並列但成員表沒有的名字)"""
    meta, ms = stream_meta(srts, src), load_members()
    head = gnorm(" ".join(meta["titles"] + meta["channels"]))
    parts = max((title_names(t) for t in meta["titles"]), key=len, default=[])
    known = [m for m in ms if gnorm(m["name"]) in head and not odd_name(m["name"])]
    if len(known) + len(parts) >= 1:  # 標題已經看得出是連動時,說明欄裡的成員也算(標題可能被截斷)
        d = gnorm(stream_desc(srts, src))
        known += [m for m in ms if m not in known and len(m["name"]) >= 3 and gnorm(m["name"]) in d and len(parts) >= 2]
    cands = []
    for p, cut in parts:
        g = gnorm(p)
        if any(g in gnorm(m["name"]) or gnorm(m["name"]) in g for m in known): continue
        hit = next((m for m in ms if m not in known and (g in map(gnorm, member_words(m))
                    or cut and len(g) >= 3 and gnorm(m["name"]).startswith(g))), None)
        if hit: known.append(hit)
        else: cands.append(p)
    return known, cands


def spk_path(srt):
    return sub_base(srt) + ".spk.json"


def load_spk(srt):
    d = load_json(spk_path(srt), {})
    d.setdefault("members", []); d.setdefault("segs", [])
    ren = member_renames()
    if any(n in ren for n in d["members"]) or any(e.get("n") in ren for e in d["segs"]):  # 本名改過:換成現在的名字
        d["members"] = list(dict.fromkeys(ren.get(n, n) for n in d["members"]))
        d["segs"] = [dict(e, n=ren.get(e.get("n"), e.get("n") or "")) for e in d["segs"]]
    return d


def save_spk(srt, d):
    write_text(spk_path(srt), json.dumps(d, ensure_ascii=False))


def collab_info(srts, c, src=None, mode=None):
    """這場是不是多人連動、有哪些成員:dict(on, members, ok=名單確認過, how)"""
    mode = mode or c.get("collab") or "auto"
    off = dict(on=False, members=[], ok=True, how="")
    if mode == "off": return off
    lib = {m["name"]: m for m in load_members()}
    saved = [lib.get(n) or new_member(n) for n in load_spk(srts[0])["members"]]
    odd = [m["name"] for m in saved if odd_name(m["name"])]  # 舊版把影片 ID 的碎片當成名字存起來了 → 要重新確認
    if len(saved) >= 2: return dict(on=True, members=saved, ok=not odd, sure=[m for m in saved if m["name"] not in odd], how="已確認的名單")
    known, cands = detect_members(srts, src)
    if len(known) >= 2 and not cands: return dict(on=True, members=known, ok=True, sure=known, how="標題 / 說明欄")
    ms = known + [new_member(n) for n in cands]
    if mode == "on": return dict(on=True, members=ms, ok=False, sure=known, how="標題" if ms else "沒有找到名單")
    title = " ".join(stream_meta(srts, src)["titles"])
    if len(known) >= 1 and len(ms) >= 2 or len(ms) >= 3 or len(ms) == 2 and re.search(r"コラボ|collab|聯動|連動|対決|オフ", title, re.I):
        return dict(on=True, members=ms, ok=False, sure=known, how="標題")
    return off


def cut_names(srts, src=None):
    """標題被截斷、可能不完整的名字(例:モニカ・メロデ)"""
    return [p for t in stream_meta(srts, src)["titles"] for p, cut in title_names(t) if cut]


def spk_map(segs, entries):
    """把存好的標記依時間重疊對應到目前的段落:[(名字, 是不是手動)];大部分重疊的是同一個人才算"""
    es, out, i = sorted(entries, key=lambda e: e["s"]), [], 0
    for s in segs:
        a, b = s["start"], s["end"]
        while i < len(es) and es[i]["e"] <= a and es[i]["e"] < b - 60: i += 1
        got, j = {}, i
        while j < len(es) and es[j]["s"] < b:
            o = min(b, es[j]["e"]) - max(a, es[j]["s"])
            if o > 0:
                g = got.setdefault(es[j].get("n") or "", [0, False]); g[0] += o; g[1] |= bool(es[j].get("m"))
            j += 1
        tot = sum(g[0] for g in got.values())
        n, g = max(got.items(), key=lambda x: x[1][0], default=("", [0, False]))
        out.append((n, g[1]) if tot >= (b - a) * 0.5 and g[0] >= tot * 0.7 else ("", False))
    return out


def spk_labels(srt, segs):
    """每段的說話者簡稱(不確定的是空字串)"""
    d = load_spk(srt)
    if not d["segs"]: return [""] * len(segs)
    lib = {m["name"]: m["short"] for m in load_members()}
    return [lib.get(n) or member_short(n) if n else "" for n, _ in spk_map(segs, d["segs"])]


def label_text(t, name):
    return f"{name}{SPK_SEP}{t}" if name and t.strip() else t


def strip_label(t, names):
    a, sep, b = t.partition(SPK_SEP)
    return b if sep and a in names else t


def label_names(srt):
    lib = {m["name"]: m["short"] for m in load_members()}
    d = load_json(MEMBERS_PATH, {})  # 改名以前標註的名字也要認得,才拿得掉
    return {lib.get(n) or member_short(n) for n in load_spk(srt)["members"]} | set(lib.values()) \
        | set(d.get("shorts") or []) | set(map(member_short, d.get("renames") or {}))


def write_spk_files(srt, segs, bi=True):
    """標記改變後:重寫 .spk.srt(有標註的字幕),以及雙語字幕上的標註;回傳寫入的檔案"""
    lab, made = spk_labels(srt, segs), []
    p = sub_base(srt) + ".spk.srt"
    if any(lab):
        write_text(p, srt_text([dict(s, text=label_text(s["text"], n)) for s, n in zip(segs, lab)])); made.append(p)
    elif os.path.exists(p):
        write_text(p, srt_text(segs)); made.append(p)
    p = sub_base(srt) + ".bi.srt"
    if os.path.exists(p):
        try:
            old, names = parse_srt(p), label_names(srt)
            bl = spk_labels(srt, old) if bi else [""] * len(old)
            new = [dict(s, text=label_text(strip_label(s["text"], names), n)) for s, n in zip(old, bl)]
            if new != old: write_text(p, srt_text(new)); made.append(p)
        except (OSError, ValueError):
            pass
    return made


def spk_model(log=print):
    """聲紋模型:第一次用時下載(約 26MB,核對雜湊)"""
    if os.path.isfile(SPK_MODEL): return SPK_MODEL
    log("下載聲紋模型(約 26MB,只有第一次)...")
    os.makedirs(os.path.dirname(SPK_MODEL), exist_ok=True)
    h, tmp = hashlib.sha256(), SPK_MODEL + ".part"
    try:
        with urllib.request.urlopen(urllib.request.Request(SPK_MODEL_URL, headers={"User-Agent": "FWhisperGUI"}), timeout=60) as r, open(tmp, "wb") as f:
            while True:
                b = r.read(1 << 18)
                if not b: break
                h.update(b); f.write(b)
    except (OSError, http.client.HTTPException) as e:
        raise AIError(f"聲紋模型下載失敗({e}),請確認網路後再試")
    if h.hexdigest() != SPK_MODEL_SHA:
        os.remove(tmp); raise AIError("聲紋模型下載不完整(雜湊不符),請再試一次")
    os.replace(tmp, SPK_MODEL)
    return SPK_MODEL


def spk_job(d, log=print, cancel=None):
    """在 venv 執行聲紋計算(SPK_CODE);結果寫到 d["out"],失敗時丟 AIError"""
    if not os.path.exists(VENV_PY): raise AIError("分辨說話者需要先安裝環境(主視窗「安裝 / 修復環境」)")
    d["model"] = spk_model(log)
    code, job = os.path.join(APP_DIR, "spk.py"), d["out"] + ".job"
    write_text(code, SPK_CODE)
    write_text(job, json.dumps(d, ensure_ascii=False))
    p = subprocess.Popen([VENV_PY, "-u", code, job], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                         text=True, encoding="utf-8", errors="replace", env=clean_env(), creationflags=NOWIN)
    if cancel is not None:  # 按停止時結束子程序
        def watch():
            while p.poll() is None:
                if cancel.is_set(): kill_tree(p); return
                time.sleep(0.3)
        threading.Thread(target=watch, daemon=True).start()
    err, ok, tail = "", False, ""
    for line in p.stdout:
        try: d = json.loads(line)
        except ValueError: tail = line.strip()[-200:] or tail; continue
        if not isinstance(d, dict): continue
        if d.get("log"): log(d["log"])
        err, ok = d.get("err") or err, ok or bool(d.get("ok"))
    p.wait()
    try: os.remove(job)
    except OSError: pass
    if cancel is not None and cancel.is_set(): raise AIError("已停止")
    if not ok: raise AIError("計算聲紋失敗:" + (err or tail or f"結束碼 {p.returncode}"))


def spk_embed(media, segs, k, log=print, cancel=None):
    """計算每段的聲紋並分成 k 群(結果放快取);回傳 dict(vec, cl)"""
    os.makedirs(SPK_CACHE_DIR, exist_ok=True)
    st = os.stat(media)
    out = os.path.join(SPK_CACHE_DIR, hashlib.sha1(os.path.normcase(os.path.abspath(media)).encode("utf-8")).hexdigest()[:16] + ".json")
    spk_job(dict(media=media, out=out, k=k, sig=f"{st.st_size}-{int(st.st_mtime)}",
                 segs=[[round(s["start"], 3), round(s["end"], 3)] for s in segs]), log, cancel)
    return json.load(open(out, encoding="utf-8"))


def vdec(s):
    a = array.array("b", base64.b64decode(s))
    n = math.sqrt(sum(x * x for x in a)) or 1.0
    return [x / n for x in a]


def vmean(vs):
    m = [sum(c) for c in zip(*vs)]
    n = math.sqrt(sum(x * x for x in m)) or 1.0
    return [x / n for x in m]


def vdot(a, b):
    return sum(map(operator.mul, a, b))


def spk_key(s):
    return f"{round(s['start'], 3):.2f}-{round(s['end'], 3):.2f}"


def spk_assign(segs, emb, samples, manual=None):
    """依每位成員的樣本向量 {名字: [向量...]} 標記每一段;不確定的留空。回傳 (標記 [{s,e,n,m}], {名字: 這場的平均聲紋})
    先用樣本標出很確定的段落,再拿那些段落更新每個人的聲紋(適應這場的麥克風與 BGM),重複幾次"""
    names = list(samples)
    vec = [((emb["vec"].get(spk_key(s)) or [None, []])) for s in segs]
    V = [vdec(v[0]) if v[0] else None for v in vec]
    base = [vmean(samples[n]) for n in names]
    C = list(base)
    manual = manual or {}

    def rank(v):
        r = sorted(((vdot(v, c), j) for j, c in enumerate(C)), reverse=True)
        return r[0][1], r[0][0], r[0][0] - (r[1][0] if len(r) > 1 else 0)
    for _ in range(3):
        got = [[] for _ in names]
        for i, v in enumerate(V):
            if v is None or segs[i]["end"] - segs[i]["start"] < 2: continue
            if manual.get(i) in names: got[names.index(manual[i])].append(v); continue
            j, sim, m = rank(v)
            if m > 0.12 and sim > SPK_MIN: got[j].append(v)
        C = [vmean([[x * 0.3 for x in base[j]], [x * 0.7 for x in vmean(g)]]) if len(g) > 5 else base[j] for j, g in enumerate(got)]
    out = []
    for i, (s, v) in enumerate(zip(segs, V)):
        n, dur = "", s["end"] - s["start"]
        if i in manual: out.append(dict(s=s["start"], e=s["end"], n=manual[i], m=True)); continue
        if v is not None:
            j, sim, m = rank(v)
            if sim >= SPK_MIN and m >= (SPK_MARGIN if dur >= 0.8 else SPK_MARGIN * 1.5): n = names[j]
            if n and vec[i][1]:  # 長的段落:有明顯一部分是別人在說 → 不只一個人,不標
                ws = [rank(vdec(w)) for w in vec[i][1]]
                other = sum(1 for wj, wsim, wm in ws if wj != j and wm > 0.10 and wsim > SPK_MIN)
                if other >= max(1, len(ws) * 0.4): n = ""
        out.append(dict(s=s["start"], e=s["end"], n=n))
    return out, {n: C[j] for j, n in enumerate(names)}


VOICE_MAX = 5  # 每位成員最多留幾個聲音樣本(單人音檔、多人連動分開算)


def load_voices():
    return {n: v for n, v in load_json(VOICES_PATH, {}).items() if isinstance(v, list) and v}


def voice_src(d=None):
    """每個樣本的來源 {名字: [{k: solo/collab, f: 檔名, d: 日期}]},跟樣本一一對應(舊版存的沒有來源)"""
    d = load_voices() if d is None else d
    s = load_json(VOICES_PATH, {}).get("_src") or {}
    out = {}
    for n, v in d.items():
        x = [y if isinstance(y, dict) else {} for y in s.get(n) or []] if isinstance(s, dict) else []
        out[n] = x if len(x) == len(v) else [{} for _ in v]
    return out


def save_voices(d, src):
    """超過上限時先刪最舊的;_src 是 dict,舊版程式讀的時候會略過"""
    D, S = {}, {}
    for n, v in d.items():
        ps, cnt, keep = list(zip(v, src.get(n) or [{} for _ in v])), {}, []
        for x in reversed(ps):
            k = x[1].get("k") or "collab"
            cnt[k] = cnt.get(k, 0) + 1
            if cnt[k] <= VOICE_MAX: keep.append(x)
        if keep: D[n], S[n] = [x[0] for x in keep[::-1]], [x[1] for x in keep[::-1]]
    write_text(VOICES_PATH, json.dumps(dict(D, _src=S), ensure_ascii=False))


def put_voices(items, kind):
    """items:[(名字, 編碼好的聲紋, 檔名)];同一位成員、同一個檔案重複加入時換掉舊的"""
    d = load_voices(); src = voice_src(d)
    for n, v, f in items:
        a, b = d.setdefault(n, []), src.setdefault(n, [])
        for i in range(len(a) - 1, -1, -1):
            if f and b[i].get("f") == f and b[i].get("k") == kind: del a[i], b[i]
        a.append(v); b.append(dict(k=kind, f=f, d=datetime.date.today().isoformat()))
    save_voices(d, src)


def add_voices(cent, f=""):
    """這場確認過的聲紋存進聲音樣本,下次連動直接用"""
    def enc(v):
        k = 127 / max(max(abs(x) for x in v), 1e-9)
        return base64.b64encode(array.array("b", [int(round(x * k)) for x in v]).tobytes()).decode()
    put_voices([(n, enc(v), f) for n, v in cent.items()], "collab")


def drop_voice(name, idx=None):
    """刪除一位成員的樣本;idx = 第幾個(可以多個),不給就全部"""
    d = load_voices(); src = voice_src(d)
    if name not in d: return
    if idx is None: d.pop(name)
    else:
        d[name] = [x for i, x in enumerate(d[name]) if i not in idx]; src[name] = [x for i, x in enumerate(src[name]) if i not in idx]
    save_voices(d, src)


def voice_scan(files, log=print, cancel=None):
    """單人音檔 [(影音檔, 字幕段落或 None)] → 每個檔案 dict(n, groups=[{c 聲紋, n 片段數, r 比例, clips}]) 或 dict(err)"""
    out = os.path.join(APP_DIR, f"voice_scan_{time.time_ns()}.json")
    spk_job(dict(voice=True, out=out, files=[dict(media=m, segs=[[s["start"], s["end"]] for s in sg] if sg else None) for m, sg in files]), log, cancel)
    r = json.load(open(out, encoding="utf-8"))
    os.remove(out)
    return r


def voice_check(name, vec, ratio, more=()):
    """聲音樣本存進去之前的檢查:回傳 (跟這位成員其他樣本的相似度或 None, 提醒)。more:這次一起加入的其他檔案的聲紋"""
    d, v = load_voices(), vdec(vec)
    own = [vdec(x) for x in list(d.get(name) or []) + list(more) if x != vec]
    sim = vdot(vmean(own), v) if own else None
    oth = max(((vdot(vmean([vdec(x) for x in y]), v), n) for n, y in d.items() if n != name), default=(0, ""))
    note = []
    if ratio < 0.6: note.append("說話的可能不只一個人")
    if sim is not None and sim < 0.6: note.append("跟他的其他樣本差很多")
    if oth[0] >= 0.8 or sim is not None and oth[0] > max(sim, 0.6): note.append(f"跟「{oth[1]}」很像")
    return sim, note


def spk_auto(srt, segs, members, media, log=print, cancel=None, bi=True):
    """自動標記:每位成員都有聲音樣本才做(少一個人的話,他說的話會被算到別人頭上)。回傳標了幾段;沒辦法標時回傳 None"""
    names, voices = [m["name"] for m in members], load_voices()
    old = load_spk(srt)
    if any(e.get("n") for e in old["segs"]) and set(old["members"]) == set(names): return sum(1 for n in spk_labels(srt, segs) if n)
    miss = [n for n in names if n not in voices]
    if len(names) < 2 or miss or not media:
        if miss: log(f"  還沒有聲音樣本:{'、'.join(miss)}(到「成員與說話者」指定一次,或從他的單人音檔新增,以後就會自動標註)")
        elif not media: log("  找不到影音檔,沒辦法分辨說話者")
        return None
    emb = spk_embed(media, segs, len(names) + 2, lambda t: log("  " + t), cancel)
    man = {i: n for i, (n, m) in enumerate(spk_map(segs, old["segs"])) if m and n}
    es, _ = spk_assign(segs, emb, {n: [vdec(v) for v in voices[n]] for n in names}, man)
    save_spk(srt, dict(old, members=names, segs=es))
    write_spk_files(srt, segs, bi)
    return sum(1 for e in es if e["n"])


def fix_heard(segs, members):
    """把成員表裡指定要修正的「聽錯的寫法」改掉(例:スリスリ → シュリシュリ);回傳改了幾段"""
    rules = sorted(((a, b) for m in members for a, b in m["wrong"].items() if a and b and a != b), key=lambda x: -len(x[0]))
    n = 0
    for s in segs:
        t = s["text"]
        for a, b in rules: t = t.replace(a, b)
        if t != s["text"]: s["text"] = t; n += 1
    return n


def collab_todos(srt, c, src=None):
    """多人連動還缺的資料:名單沒確認、有人沒有聲音樣本"""
    col = collab_info([srt], c, src)
    if not col["on"]: return []
    names = [m["name"] for m in col["members"]]
    if not col["ok"]:
        odd = [n for n in names if odd_name(n)]
        return [dict(kind="member", text="多人連動的成員名單還沒確認:" + ("、".join(names) or "標題裡找不到名字,請自己填")
                     + (f"({'、'.join(odd)} 看起來不是人名,請改成本名)" if odd else ""))]
    miss = [n for n in names if n not in load_voices()]
    if miss and not any(e.get("n") for e in load_spk(srt)["segs"]):
        return [dict(kind="voice", text=f"還沒有聲音樣本:{'、'.join(miss)}(字幕沒有標註說話者)")]
    return []


SIDE_SRT = (".bi.srt", ".spk.srt")


def main_srt(p):
    """選到雙語字幕(.bi.srt)或標註說話者的字幕(.spk.srt)時,回傳同名的原字幕;沒有原字幕就回傳原本的路徑"""
    low = (p or "").lower()
    for e in SIDE_SRT:
        if low.endswith(e) and os.path.exists(p[:-len(e)] + ".srt"):
            m = p[:-len(e)] + ".srt"
            adopt_spk(p, m)
            return m
    return p


def adopt_spk(p, m):
    """之前直接對 .bi.srt 確認過成員、標過說話者時,把那份標記帶到原字幕(原字幕自己有標記時不動)"""
    d, a = load_spk(p), load_spk(m)
    if not d["members"] or any(e.get("n") for e in a["segs"]) and not any(odd_name(n) for n in a["members"]): return False
    if any(e.get("n") for e in a["segs"]) and not any(e.get("n") for e in d["segs"]): return False
    save_spk(m, d)
    return True


def srt_from_bi(p):
    """只有雙語 / 標註字幕、沒有原字幕時:取出原文另存成「標題.srt」,名字標註變成說話者標記"""
    e = next(e for e in SIDE_SRT if p.lower().endswith(e))
    m, names, segs = p[:-len(e)] + ".srt", label_names(p), []
    full = {x["short"]: x["name"] for x in load_members()}
    es = []
    for s in parse_srt(p):
        t = s["text"].split("\n")[0] if e == ".bi.srt" else s["text"]
        a, sep, _ = t.partition(SPK_SEP)
        segs.append(dict(s, text=strip_label(t, names)))
        es.append(dict(s=s["start"], e=s["end"], n=full.get(a, "") if sep else ""))
    write_text(m, srt_text(segs))
    if not adopt_spk(p, m) and any(x["n"] for x in es):
        save_spk(m, dict(members=list(dict.fromkeys(x["n"] for x in es if x["n"])), segs=es))
    return m


def nick_hints(segs, members, limit=12):
    """不用 AI:字幕裡常出現、跟某位成員的名字有兩個假名以上相同的稱呼(ポタチ、モニモニ、シュリシュリ…),還沒歸戶的"""
    kata = lambda t: "".join(chr(ord(c) + 0x60) if "\u3041" <= c <= "\u3096" else c for c in t)
    have = {kata(w) for m in members for w in member_words(m)}
    names = [(m["name"], kata(re.sub(r"[^\u3041-\u30fc]", "", m["name"]))) for m in members]
    cnt = {}
    for s in segs:
        t = flat(s["text"])
        for w in set(KATA_RE.findall(t)) | {m.group(1) for m in re.finditer(r"([\u3041-\u3096\u30fc]{2,6}?)(?:ちゃん|さん|たん)", t)} \
                | {m.group(0) for m in re.finditer(r"([\u3041-\u3096\u30a1-\u30fa]{2,4})\1", t)}:
            if 3 <= len(w) <= 8 or w * 2 in t: cnt.setdefault(w, []).append(t)
    rows = []
    for w, ex in cnt.items():
        k = kata(w)
        if len(ex) < 3 or k in have: continue
        who = [n for n, f in names if any(k[i:i + 2] in f for i in range(min(2, len(k) - 1)))]
        # 整個詞跟名字的關係要夠近:重複兩次的暱稱,或名字的兩個字加上最多兩個字
        if len(who) == 1 and (len(k) % 2 == 0 and k[:len(k) // 2] == k[len(k) // 2:] or len(k) <= 4):
            rows.append(dict(w=w, n=len(ex), ex=max(ex, key=len)[:60], who=who[0], kind="nick", fix=""))
    return sorted(rows, key=lambda x: -x["n"])[:limit]


def collab_use(col):
    """整理、翻譯實際採用的名單:還沒確認時,只用成員表裡本來就有的名字,標題猜的不拿來當本名"""
    return col if not col["on"] or col["ok"] else dict(col, members=col.get("sure") or [], more=True)


# 名字候選:字幕裡常出現、像人名的詞,讓 AI 猜是哪位成員,再由使用者確認
NAME_CAND_RE = re.compile(r"([\u3041-\u3096\u30a1-\u30fa\u30fc\u4e00-\u9fff々]{2,8}?)(?:ちゃん|さん|くん|さま|様|先輩|たん)")
KATA_RE = re.compile(r"[\u30a1-\u30fa\u30fc]{2,9}")
WHO_SCHEMA = {"type": "object", "required": ["items"], "properties": {"items": {"type": "array", "items": {
    "type": "object", "required": ["w", "who", "kind", "fix"], "properties": {
        "w": {"type": "string"}, "who": {"type": "integer"}, "kind": {"type": "string", "enum": ["nick", "wrong", "none"]}, "fix": {"type": "string"}}}}}}


def name_words(segs, members):
    """[(詞, 次數, 例句)]:成員表已經有的寫法不列"""
    have = {gnorm(w) for m in members for w in member_words(m)}
    lines, cnt = [flat(s["text"]) for s in segs], {}
    for t in lines:
        for w in {m.group(1) for m in NAME_CAND_RE.finditer(t)} | set(KATA_RE.findall(t)) | {m.group(1) * 2 for m in re.finditer(r"([\u3041-\u3096]{2,3})\1", t)}:
            if len(w) >= 2 and gnorm(w) not in have: cnt.setdefault(w, []).append(t)
    rows = [(w, len(v), max(v, key=len)[:60]) for w, v in cnt.items() if len(v) >= 2 or any(re.search(re.escape(w) + r"(?:ちゃん|さん)", t) for t in v)]
    return sorted(rows, key=lambda x: -x[1])[:80]


def name_guess(ai, segs, members, log=print):
    """回傳 [dict(w, n, ex, who=本名或空白, kind=nick/wrong, fix)]:AI 覺得是成員的稱呼才列"""
    rows, out = name_words(segs, members), []
    who = "\n".join(f"{i}. {m['name']}(已知的稱呼:{'、'.join(member_words(m)[1:]) or '無'})" for i, m in enumerate(members, 1))
    sys_ = ("你是直播字幕的人名整理助手。字幕是語音辨識的結果,同一個人的暱稱常被寫成很多種寫法。\n"
            f"這場直播的成員:\n{who}\n0. 不是成員(其他人、普通名詞、遊戲或商品名稱)\n"
            "依讀音與例句,判斷下面每個詞是在叫哪位成員:who 填編號,不是成員或不確定填 0。\n"
            "kind:nick = 真的會這樣叫的暱稱;wrong = 語音辨識聽錯的寫法;none = 不是成員。\n"
            "fix:kind 是 wrong 時,填正確的寫法(那位成員的暱稱或名字);其他情況留空白。\n"
            '只輸出 JSON:{"items":[{"w":"詞","who":1,"kind":"wrong","fix":"正確寫法"}]}')
    for k in range(0, len(rows), 25):
        log(f"找名字 {k // 25 + 1} / {(len(rows) + 24) // 25}...")
        part = {w: (n, ex) for w, n, ex in rows[k:k + 25]}
        o = ai.chat_json(sys_, "\n".join(f"- {w}({n} 次)例句:{ex}" for w, (n, ex) in part.items()),
                         lambda o: isinstance(o.get("items"), list), temperature=0.1, max_tokens=2000, schema=WHO_SCHEMA)
        for x in o["items"]:
            if not isinstance(x, dict) or x.get("w") not in part: continue
            try: i = int(x.get("who") or 0)
            except (TypeError, ValueError): continue
            if not 1 <= i <= len(members) or x.get("kind") == "none": continue
            n, ex = part.pop(x["w"])
            out.append(dict(w=x["w"], n=n, ex=ex, who=members[i - 1]["name"], kind="wrong" if x.get("kind") == "wrong" else "nick",
                            fix=str(x.get("fix") or "").strip()))
    return sorted(out, key=lambda x: (x["who"], -x["n"]))


def map_str(o, fn):
    """對巢狀資料裡的每個字串套用 fn(字典的鍵不動)"""
    if isinstance(o, str): return fn(o)
    if isinstance(o, list): return [map_str(x, fn) for x in o]
    if isinstance(o, dict): return {k: v if k == "src" else map_str(v, fn) for k, v in o.items()}  # src = 字幕原文,不改
    return o


def to_official(text, members):
    """別名一律換成本名;「主播」在多人連動裡不知道是誰,改成「有人」"""
    al = {w: m["name"] for m in members for w in member_words(m) if w != m["name"]}
    # 同一個寫法屬於兩個人時不換
    for m in members:
        for w in member_words(m):
            if w in al and al[w] != m["name"]: al.pop(w)
    full = sorted((m["name"] for m in members), key=len, reverse=True)
    pat = "|".join([re.escape(n) for n in full] + [re.escape(w) for w in sorted(al, key=len, reverse=True)])
    if pat:
        # 後面還接著片假名 / 平假名名字的一部分時不換(例:モニカモカ);前後是假名也不換,避免換到別的詞
        text = re.sub(f"(?<![\u30a1-\u30fa\u30fc])({pat})(?![\u30a1-\u30fa\u30fc])(?:ちゃん|さん|桑|醬|酱|小姐)?", lambda m: al.get(m.group(1), m.group(1)), text)
        for n in full: text = re.sub(re.escape(n) + r"\s*[\uff08(]" + re.escape(n) + r"[\uff09)]", n, text)
    text = text.replace("主播們", "成員們")
    return re.sub(r"(?<![各位女新其他名])主播(?![名稱身])", "有人", text)


# 名字的讀音:假名、英文字母與常見的音譯用字都換成羅馬拼音,用來找出同一個名字的其他寫法
ROMA = dict(zip("アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲンガギグゲゴザジズゼゾダヂヅデドバビブベボパピプペポヴ",
                ("a i u e o ka ki ku ke ko sa shi su se so ta chi tsu te to na ni nu ne no ha hi fu he ho ma mi mu me mo ya yu yo ra ri ru re ro wa o n "
                 "ga gi gu ge go za ji zu ze zo da ji zu de do ba bi bu be bo pa pi pu pe po vu").split()))
ROMA.update(zip("ァィゥェォャュョ", "a i u e o ya yu yo".split()))
for _r, _cs in dict(ka="卡咖喀", na="納娜拿那", ri="莉里麗利璃梨", ra="拉菈蘿", a="亞阿婭雅亚娅", ru="爾魯露璐", re="蕾蕾雷", ni="妮尼", mo="莫摩", me="美梅", ro="洛羅",
                    di="迪蒂帝", po="波", ta="塔", chi="奇琪", ki="基綺", be="貝蓓", mi="米蜜密", gu="格古", shu="舒修秀朱", bi="比碧", o="歐奧", ma="瑪馬", sa="莎薩", ti="緹").items():
    for _c in _cs: ROMA.setdefault(_c, _r)


def romaji(t):
    """「しゅり」「しゅuri」→ shuri;有不認得的字時回傳空字串"""
    out, t = "", "".join(chr(ord(c) + 0x60) if "\u3041" <= c <= "\u3096" else c for c in unicodedata.normalize("NFKC", t or ""))
    for c in t:
        if c in "ャュョァィゥェォ" and out:
            r = ROMA[c]
            if c in "ャュョ" and out[-1] == "i": out = out[:-1] + (r[1:] if out[-3:] in ("shi", "chi") or out[-2:] == "ji" else r)
            elif c in "ァィゥェォ" and out[-1] in "aeiou": out = out[:-1] + r
            else: out += r
        elif c in ROMA: out += ROMA[c]
        elif c.isascii() and c.isalpha(): out += c.lower()
        elif c == "ー": continue
        elif c == "ッ" or c in "・ -": continue
        else: return ""
    return out


FOREIGN = r"\u0400-\u04ff\u0900-\u097f\u0e00-\u0e7f\u0600-\u06ff\uac00-\ud7a3"  # 俄文、印地文、泰文、阿拉伯文、韓文


def unify_names(text, members, full=True, skip=""):
    """把成員名字的音譯、混合文字、寫壞的本名改回來(莫妮卡、Monica、モニ卡、しゅuri、グリミィベ亞…)。
    full:一律改成本名;否則改成原本對應的稱呼(翻譯用)。skip:原文就有的英文寫法不改"""
    if not text or not members: return text
    words = [(w, m["name"]) for m in members for w in dict.fromkeys([m["short"], m["name"]] + host_aliases(m["name"]) + m["nick"]) if len(w) >= 2]
    low = skip.lower()
    # 1. 本名後半寫壞:アルカナ・グリミィベ亞 → アルカナ・グリミィベア
    for m in members:
        a, sep, b = m["name"].partition("・")
        if not sep or len(b) < 3: continue
        def tail(x):
            t, n = x.group(1), 0
            while n < min(len(t), len(b)) and t[n] == b[n]: n += 1
            if n < 2: return x.group(0)
            if n < len(b):  # 後面接著的片假名與音譯字也是名字的一部分
                k = n
                while k < len(t) and k < len(b) + 1 and ("\u30a1" <= t[k] <= "\u30fc" or ROMA.get(t[k]) and romaji(t[k])[:1] == romaji(b[min(k, len(b) - 1)])[:1]): k += 1
                n = k
            return m["name"] + t[n:]
        text = re.sub(re.escape(a) + r"・([\u30a1-\u30fa\u30fc\u4e00-\u9fff]{2,%d})" % (len(b) + 6), tail, text)
        text = re.sub("(" + re.escape(m["name"]) + ")(?:・" + re.escape(b[:3]) + "[\u30a1-\u30fa\u30fc]*[亞亚婭雅阿]?)+", r"\1", text)
    rom = [(romaji(w), w, n) for w, n in words]
    rom = [x for x in rom if len(x[0]) >= 4]

    def best(r, lo):  # 回傳 (相似度, 換成什麼)
        c = sorted(((difflib.SequenceMatcher(None, r, x, autojunk=False).ratio(), w, n) for x, w, n in rom), key=lambda z: -z[0])
        if not c or c[0][0] < lo or any(n != c[0][2] and s > c[0][0] - 0.08 for s, _, n in c[1:]): return 0, None  # 兩個人都像 → 不猜
        return c[0][0], c[0][2] if full else c[0][1]

    # 2. 假名後面接著別種文字:しゅuri、アルkana、しゅरी、モニ卡、アル卡納
    def mixed(x):
        k, o = x.group(1), x.group(2)
        if re.match("[" + FOREIGN + "]", o):
            hit = {n: w for w, n in words if len(w) > len(k) and w.startswith(k)}
            return x.group(0) if len(hit) != 1 else next(iter(hit)) if full else next(iter(hit.values()))
        if any(k == w for w, _ in words): return x.group(0)  # 前面已經是完整的稱呼,後面是別的字
        top = max(((*best(romaji(k + o[:n]), 0.8), n) for n in ([len(o)] if o[0].isascii() else range(1, len(o) + 1))), key=lambda z: z[0])
        return top[1] + o[top[2]:] if top[1] else x.group(0)  # 音譯字後面可能接著一般中文,取最像的長度
    text = re.sub(r"(?<![\u3041-\u3096\u30a1-\u30fa\u30fc])([\u3041-\u3096\u30a1-\u30fa\u30fc]{2,8})([A-Za-z]{1,8}|[" + FOREIGN + r"]{1,8}|[\u4e00-\u9fff]{1,3})", mixed, text)
    # 3. 整個音譯成漢字:莫妮卡、波塔奇、阿爾卡納(3 個字以上才算,免得誤改一般詞)
    def hanzi(x):
        t, i, out = x.group(0), 0, ""
        while i < len(t):
            top = max(((*best(romaji(t[i:i + n]), 0.86), n) for n in range(3, min(8, len(t) - i) + 1)), key=lambda z: z[0], default=(0, None, 0))
            if top[1]: out += top[1]; i += top[2]
            else: out += t[i]; i += 1
        return out
    tr = "".join(c for c in ROMA if "\u4e00" <= c <= "\u9fff")
    text = re.sub(f"[{tr}]{{3,}}", hanzi, text)
    # 4. 整個寫成英文:Monica、Potachi、Suri Suri
    def latin(x):
        t = x.group(0)
        if t.lower() in low: return t
        r = re.sub(r"[ -]", "", t).lower().replace("c", "k").replace("kh", "ch")
        return best(r, 0.84)[1] or t if len(r) >= 5 else t
    return re.sub(r"(?<![A-Za-z0-9_@./\-])(?:([A-Za-z]{3,6})[ -]\1|[A-Za-z]{5,12})(?![A-Za-z0-9_@/\-])", latin, text, flags=re.I)


LEAK_RE = re.compile(r"[\uac00-\ud7a3]+|[\u0400-\u04ff]{2,}|[\u0900-\u097f]+|[\u0e00-\u0e7f]{2,}|[\u0600-\u06ff]{2,}"
                     r"|(?<![A-Za-z0-9_.@/-])[a-z\u00e0-\u00ff]{4,}(?![A-Za-z0-9_.@/-])"
                     r"|(?<![A-Za-z0-9_.@/-])[a-z]{2,}-[a-z]{3,}(?![A-Za-z0-9_.@/-])"
                     r"|(?<![A-Za-z0-9_.@/ -])[A-Z][a-z]{3,}(?:ing|tion|ness|ment|ly)(?![A-Za-z0-9_.@/ -])")


def leaks(text, src=""):
    """混進中文裡的其他語言:韓文、沒來由的英文(或其他拉丁字母)單字;原文就有的不算"""
    low = src.lower()
    return [w for w in LEAK_RE.findall(text or "") if w.lower() not in low]


def to_trad(texts, keep=()):
    """混進來的簡體句子轉成繁體(OpenCC,在 venv 執行);環境還沒安裝就原樣傳回"""
    if not texts or not os.path.exists(VENV_PY): return list(texts)
    p = os.path.join(APP_DIR, "trad.py")
    try:
        write_text(p, TRAD_CODE)
        r = subprocess.run([VENV_PY, p], input=json.dumps(dict(texts=list(texts), keep=list(keep))), capture_output=True,
                           text=True, encoding="utf-8", timeout=120, env=clean_env(), creationflags=NOWIN)
        out = json.loads(r.stdout)
        return out if isinstance(out, list) and len(out) == len(texts) else list(texts)
    except (OSError, ValueError, subprocess.SubprocessError):
        return list(texts)


def ja_heavy(text, keep=()):
    """中文整理裡有整句日文(引號裡的原文、人名不算)"""
    t = re.sub(r"[\u300c\u300e\u300a\u3010][^\u300d\u300f\u300b\u3011]*[\u300d\u300f\u300b\u3011]", "", text or "")
    for k in sorted((k for k in keep if k), key=len, reverse=True): t = t.replace(k, "")
    for s in re.split(r"[\u3002\uff01\uff1f!?\n]", t):
        h, n = len(re.findall(r"[\u3041-\u3096]", s)), len(re.sub(r"[\W_\d]", "", s))
        if h >= 5 and h >= n * 0.22: return True
    return False


EN_FN = re.compile(r"\b(?:the|and|is|are|was|were|to|of|an?|in|on|that|this|they|she|he|her|his|with|for|by|from|about|as|it|has|have)\b", re.I)


def en_heavy(text, keep=()):
    """中文整理裡有整句英文(引號裡的原文、作品名稱不算)"""
    t = re.sub(r"[\u300c\u300e\u300a\u3010][^\u300d\u300f\u300b\u3011]*[\u300d\u300f\u300b\u3011]", "", text or "")
    for k in sorted((k for k in keep if k), key=len, reverse=True): t = t.replace(k, "")
    fn = len(EN_FN.findall(t))
    if fn >= 2 and re.search(r"(?:[A-Za-z][A-Za-z'\u2019-]*[ ,.;:]+){6,}[A-Za-z]", t): return True
    ws, la = re.findall(r"[A-Za-z][A-Za-z'\u2019-]+", t), len(re.findall(r"[A-Za-z]", t))
    return len(ws) >= 5 and fn >= 1 and la > len(re.sub(r"[\W_\dA-Za-z]", "", t)) * 4


def foreign(text, keep=()):
    return ja_heavy(text, keep) or en_heavy(text, keep)


def all_str(o):
    """巢狀資料裡的所有字串(src = 字幕原文,不算)"""
    out = []
    map_str(o, lambda t: out.append(t) or t)
    return out


CLEAN_KEYS = ("overview", "keypoints", "timeline", "themes", "observations", "events", "daily", "maps", "visuals", "facts", "unsure")


def clean_summary(r, ai, src_text, keep, tl="zh-TW", members=(), log=print, host=None, others=()):
    """整理結果的收尾:簡體轉繁體、整句日文 / 英文與混入其他語言的句子請 AI 改寫、別名換成本名
    host、others:單人直播的主播與提到的其他人(多人連動用 members)"""
    seen = []
    def grab(t):
        if t and t not in seen: seen.append(t)
        return t
    part = {k: r[k] for k in CLEAN_KEYS if k in r}
    map_str(part, grab)
    fix = {t: unify_names(t, members, skip=src_text) for t in seen} if members and tl.startswith("zh") else {t: t for t in seen}
    if tl == "zh-TW": fix = dict(zip(seen, to_trad([fix[t] for t in seen], keep)))
    keep2 = list(keep) + [w for m in [*members, *([host] if host else []), *others] for w in member_words(m)]

    def rewrite(bad, sys_, line, good, size):
        for k in range(0, len(bad), size):
            g = bad[k:k + size]
            try:
                o = ai.chat_json(sys_, "\n".join(f"{i}. {line(t)}" for i, t in enumerate(g, 1)),
                                 lambda o: tr_list(o, len(g)) is not None, temperature=0.1,
                                 max_tokens=max(800, sum(len(t) for t in g) * 3), schema=tr_schema(len(g)))
            except AIError as e:
                if ai.cancel and ai.cancel.is_set(): raise
                log(f"改寫失敗({e}),保留原樣")
                if e.conn: break
                continue
            for t, new in zip(g, tr_list(o, len(g))):
                new = re.sub(r"^\s*(?:\d+\.\s*)?(?:\(要改的字:[^)]*\))?", "", new).strip()
                if new and good(t, new): fix[t] = re.sub(r"(?<=[\u3040-\u9fff]) (?=[\u3040-\u9fff])", "", new)  # 換掉外語單字後留下的空格

    if tl.startswith("zh"):
        tln, who = TL_NAME.get(tl, tl), "、".join(m["name"] for m in members)
        bad = [t for t in seen if ja_heavy(fix[t], keep2)][:200]
        if bad:
            log(f"有 {len(bad)} 段寫成日文,翻成中文...")
            rewrite(bad, f"下面每段是直播整理,應該用{tln}寫,卻寫成了日文(或中日文夾雜)。把每一段完整改寫成通順的{tln},意思、細節與數字不變,不要增加或刪減內容。"
                    + (f"人名維持原樣,不要翻譯或音譯({who})。" if who else "人名維持原樣。") + "\n只輸出 JSON,鍵是編號:{\"1\":\"第1段\",\"2\":\"第2段\"}",
                    lambda t: fix[t].replace("\n", " / ") if "\n" in fix[t] else fix[t],
                    lambda t, new: not ja_heavy(new, keep2) and 0.35 < len(new) / max(len(t), 1) < 1.8, 4)
        bad = [t for t in seen if en_heavy(fix[t], keep2)][:200]
        for size in (3, 1):  # 一次改幾段;沒改好的再一段一段改
            bad = [t for t in bad if en_heavy(fix[t], keep2)]
            if not bad: break
            log(f"有 {len(bad)} 段寫成英文,翻成中文...")
            rewrite(bad, f"下面每段是直播整理,應該用{tln}寫,卻寫成了英文(或中英文夾雜)。把每一段完整翻譯成通順的{tln},意思、細節與數字不變,不要增加或刪減內容。"
                    + "人名、作品名稱維持原樣。\n只輸出 JSON,鍵是編號:{\"1\":\"第1段\",\"2\":\"第2段\"}",
                    lambda t: fix[t].replace("\n", " / "),
                    lambda t, new: not foreign(new, keep2) and 0.12 < len(new) / max(len(fix[t]), 1) < 1.3, size)
        bad = [t for t in seen if leaks(fix[t], src_text) and not en_heavy(fix[t], keep2)][:60]
        if bad:
            log(f"有 {len(bad)} 段混入其他語言,改寫...")
            rewrite(bad, "下面每段是中文的直播整理,裡面混進了其他語言的單字。把那些單字改成意思相同的" + tln + ",其他文字一個字都不要改;"
                    "人名、作品、商品、網站名稱維持原樣。\n只輸出 JSON,鍵是編號:{\"1\":\"第1段\",\"2\":\"第2段\"}",
                    lambda t: f"(要改的字:{'、'.join(dict.fromkeys(leaks(fix[t], src_text)))}){fix[t]}",
                    # 改寫後長度差太多代表被改掉內容,不採用
                    lambda t, new: len(leaks(new, src_text)) < len(leaks(fix[t], src_text)) and 0.7 * len(LEAK_RE.sub("", fix[t])) < len(new) < 1.4 * max(len(fix[t]), 1), 5)
    if members: fix = {t: to_official(unify_names(v, members, skip=src_text) if tl.startswith("zh") else v, members) for t, v in fix.items()}
    if host and tl.startswith("zh"):
        ms = [host, *others]
        kn = [w for m in ms for w in member_words(m)]
        fix = {t: host_official(unify_names(strip_guess(v, src_text, kn), ms, skip=src_text), host, others, src_text) for t, v in fix.items()}
    r.update(map_str(part, lambda t: fix.get(t, t)))
    return r


CHECK_SCHEMA = {"type": "object", "required": ["fixes"], "properties": {"fixes": {"type": "array", "items": {
    "type": "object", "required": ["n", "time", "why", "text"], "properties": {
        "n": {"type": "integer"}, "time": {"type": "string"}, "why": {"type": "string"}, "text": {"type": "string"}}}}}}


def check_facts(r, ai, src_text, members, log=print):
    """多人連動:拿摘要、重點、主題逐條對照時間軸,主詞或方向寫反的改掉(誰做的、誰對誰)。改了哪些記在 r["checked"]"""
    slots = []  # (讀, 寫) 每一條文字
    paras = [p for p in re.split(r"\n+", r.get("overview") or "") if p.strip()]
    themes = r.get("themes") or []
    tp = [[p for p in re.split(r"\n+", t["text"]) if p.strip()] for t in themes]
    for lst in [paras, r["keypoints"]] + tp: slots += [(lst, i) for i in range(len(lst))]
    for k in ("events", "daily"): slots += [(x, "text") for x in r.get(k) or [] if x.get("text")]
    names, done = [m["name"] for m in members], []
    mask = lambda t: re.sub("|".join(map(re.escape, names)), "\u25cb", t)  # 只是人名對調的不算改寫太多
    slots = [s for s in slots if any(n in s[0][s[1]] for n in names)]
    if not slots: return r
    log(f"對照時間軸,檢查 {len(slots)} 條內容的人物與方向...")
    sys_ = ("你是校對。上面是一場多人直播的內容時間軸,下面是依它寫成的摘要(每條有編號)。逐條檢查摘要跟時間軸有沒有矛盾,只看這幾種:\n"
            "- 主詞錯:A 做的、說的事寫成 B\n- 方向反了:A 對 B 做的(送禮、稱讚、點火、邀請)寫成 B 對 A\n- 結果、數字、日期跟時間軸相反或不同\n"
            f"成員:{'、'.join(names)}\n"
            "只列出真的矛盾、而且時間軸裡找得到根據的:n 是編號,time 是時間軸裡根據的時間(照抄),why 用一句話說明哪裡矛盾,"
            "text 是改好的整條內容(只改錯的地方,其他一字不動)。時間軸沒寫到、寫得比較簡略、用詞不同都不算錯。沒有矛盾就輸出 {\"fixes\":[]}。\n"
            '只輸出 JSON:{"fixes":[{"n":3,"time":"1:08:06","why":"…","text":"…"}]}')
    last = max([parse_hms(t) for t in re.findall(r"^\d+:\d\d:\d\d-(\d+:\d\d:\d\d)", src_text, re.M)] or [1e9])  # 時間軸的結尾
    mt = min(1800, int((ai.n_ctx() or 99999) * 0.3))
    groups, g, n = [], [], 0
    for s in slots:
        l = len(s[0][s[1]])
        if g and n + l > min(1500, mt): groups.append(g); g, n = [], 0
        g.append(s); n += l
    if g: groups.append(g)
    for g in groups:
        body = "\n".join(f"{i}. {s[0][s[1]]}" for i, s in enumerate(g, 1))
        room = max(400, ai.prompt_budget(mt, 30000) - len(body) - max(0, len(sys_) - 500))
        try:
            o = ai.chat_json(sys_, "【內容時間軸】\n" + fit_rows(src_text.split("\n"), room) + "\n\n【摘要】\n" + body,
                             lambda o: isinstance(o.get("fixes"), list), temperature=0.1, max_tokens=mt, schema=CHECK_SCHEMA)
        except AIError as e:
            if ai.cancel and ai.cancel.is_set(): raise
            log(f"對照檢查失敗({e}),略過這部分"); continue
        for x in o["fixes"]:
            if not isinstance(x, dict): continue
            try: i = int(x.get("n") or 0)
            except (TypeError, ValueError): continue
            if not 1 <= i <= len(g): continue
            box, key = g[i - 1]
            old, new = box[key], to_official(unify_names(re.sub(r"^\s*\d+\.\s*", "", str(x.get("text") or "")).strip(), members), members)
            t = re.search(r"\d+:\d\d:\d\d", str(x.get("time") or ""))
            # 沒有根據的時間、改寫太多(不只是改錯的地方)、混進其他語言 → 不採用
            if not new or new == old or not t or parse_hms(t.group(0)) > last \
                    or difflib.SequenceMatcher(None, mask(old), mask(new), autojunk=False).ratio() < 0.6 or ja_heavy(new, names) and not ja_heavy(old, names): continue
            box[key] = new; done.append(dict(time=t.group(0), old=old, new=new, why=str(x.get("why") or "")))
    r["overview"] = "\n".join(paras)
    for t, p in zip(themes, tp): t["text"] = "\n".join(p)
    r["checked"] = done
    if done:
        log(f"改了 {len(done)} 條寫反或寫錯人的內容")
        for x in done[:6]: log(f"  {x['time']} {x['why'][:60]}")
    return r


def dict_owner_warn(dict_path, files, c=None):
    """修正字典看起來是別人的(字典名稱是人名,但這些檔案的標題、資料夾、成員都沒有這個人)→ 回傳說明,沒問題回傳空字串"""
    if not dict_path: return ""
    stem = os.path.splitext(os.path.basename(dict_path))[0]
    names = [gnorm(x) for x in known_names(dict_path)] + [gnorm(ch.get("name") or "") for ch in term_channels(load_terms(dict_path))]
    own = [w for w in host_aliases(stem) if len(w) >= 2]
    if not any(gnorm(w) in n for w in own for n in names if n): return ""  # 字典名稱不是裡面的人名(通用字典)→ 不檢查
    bad = []
    TAG_SKIP["on"] = len(files) > 3  # 檔案很多時不逐一打開讀標籤(讀過的照用)
    for f in files:
        m = stream_meta([f] if f.lower().endswith(".srt") else [], None if f.lower().endswith(".srt") else f)
        head = gnorm(" ".join(m["titles"] + m["channels"] + [os.path.dirname(os.path.abspath(f)), stream_desc([f])]))
        if any(gnorm(w) in head for w in own): continue
        known, cands = detect_members([f] if f.lower().endswith(".srt") else [], f)
        who = [x["name"] for x in known] + cands or ([host_from([], f)[0]] if host_from([], f)[0] else [])
        if who: bad.append((os.path.basename(f), who))  # 看得出是別人的直播才提醒
    TAG_SKIP["on"] = False
    if not bad: return ""
    return (f"目前的修正字典是「{stem}」,但{'這個檔案' if len(bad) == 1 else f'其中 {len(bad)} 個檔案'}看起來是別人的直播:\n\n"
            + "\n".join(f"• {n[:50]}\n  ({'、'.join(w[:5])})" for n, w in bad[:4]) + ("\n…" if len(bad) > 4 else "")
            + "\n\n用錯字典時,AI 校正會把人名改成另一個人。")


# ---- 整理:摘要、重點、YouTube 章節、字典建議(長字幕分段整理再合併) ----
def hms(sec):
    sec = int(max(sec, 0)); return f"{sec // 3600}:{sec // 60 % 60:02d}:{sec % 60:02d}"


def parse_hms(t):
    p = [int(x) for x in re.findall(r"\d+", str(t))][-3:]
    s = 0
    for x in p: s = s * 60 + x
    return s


LAUGH = re.compile(r"^[はハあアぁァwｗ草ーっッ～〜!！ふフへヘ哈]+$")


def suspects(segs, names):
    """可疑句:字數跟聲音長度不成比例、同一段重複很多次、熱詞單獨出現(很可能被誤插入)"""
    texts = [flat(s["text"]) for s in segs]
    cnt = {n: sum(1 for t in texts if n in t) for n in names if len(n) >= 2}
    out = []
    for s, t in zip(segs, texts):
        why = []
        core = re.sub(r"[\s\W_]", "", t)
        sec = max(0.0, s["end"] - s["start"])
        cjk = bool(re.search(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]", t))
        if sec >= 3 and len(core) / sec < (1.2 if cjk else 3): why.append("字數比聲音長度少很多")
        if sec >= 1 and len(core) / sec > (14 if cjk else 25): why.append("字數比聲音長度多很多")
        m = re.search(r"(.{2,8}?)\1{3,}", core)
        if m and not LAUGH.match(m.group(1)): why.append("同一段重複很多次")
        for nm, c in cnt.items():
            if c <= 2 and nm in t and len(core) <= len(nm) + 8: why.append("熱詞單獨出現:" + nm); break
        out.append(why)
    return out


def _common(names):
    return ("注意:\n- 字幕是語音辨識結果,可能聽錯:同音字、人名寫錯、同一個名詞前後寫法不一致。\n"
            "- 行首有「?」的句子很可能是辨識錯誤或雜訊,除非前後文能證實,否則不要採用。\n"
            "- 修正字典的熱詞有時會被誤插入:前後文接不上、突然冒出來的專有名詞不要當成事實。\n"
            "- 不確定的內容不要寫成事實,不要加入字幕裡沒有的內容。\n"
            + ("- 已知專有名詞(正確寫法):" + "、".join(names) + "\n" if names else ""))


# ---- 整理:提示詞預設與各詳細程度的參數 ----
# 分段整理(map):每段字幕 → 內容時間軸的幾個段落(時段 + 主題 + 內容摘要),整場的時間軸直接由這些段落接起來
# 整體摘要(overview):依內容時間軸寫結論 + 重點條列;主題分析與整體觀察(themes,只有完整版)
# 段落太多放不下時,先把幾段濃縮(condense)再寫整體摘要 / 主題分析(時間軸不受影響)
SUM_PRESETS = {'small': {'label': '小型本機模型(10B 以下:Qwen3.5-9B、Gemma 4 E4B / 12B 等)', 'chunk': {'brief': 0, 'standard': 6000, 'detailed': 3000}},
 'medium': {'label': '中大型本機模型(20B 以上:Gemma 4 26B、Qwen3.5-27B 等)', 'chunk': {'brief': 0, 'standard': 10000, 'detailed': 5000}},
 'cloud': {'label': '雲端模型(GPT、Claude、Gemini)', 'chunk': {'brief': 0, 'standard': 30000, 'detailed': 12000}}}
SUM_DETAIL = {'brief': {'label': '簡短',
           'sections': '2~4',
           'secLen': '1~2 句',
           'overview': '3~5 句',
           'keypoints': '3~5',
           'themes': '2~3 個主題,每個 1 段',
           'obs': '3',
           'mapTok': 1200,
           'ovTok': 1500,
           'thTok': 2500},
 'standard': {'label': '標準',
              'sections': '3~6',
              'secLen': '2~4 句',
              'overview': '6~10 句',
              'keypoints': '4~7',
              'themes': '3~6 個主題,每個 1~2 段',
              'obs': '3~5',
              'mapTok': 2000,
              'ovTok': 2500,
              'thTok': 4000},
 'detailed': {'label': '詳細',
              'sections': '4~8',
              'secLen': '3~6 句',
              'overview': '10~15 句,可分 2~3 段',
              'keypoints': '5~10',
              'themes': '4~8 個主題,每個 2~3 段',
              'obs': '4~6',
              'mapTok': 3000,
              'ovTok': 3500,
              'thTok': 6000}}
SUM_LAYOUTS = {'full': '完整版(重點表、近期安排、主題、語錄、時間軸)', 'compact': '精簡版(整體摘要、內容時間軸)'}
SUM_NOTES = ('注意:\n'
 '- 字幕是語音辨識結果,可能有同音字、人名寫錯、同一個名詞前後寫法不一致;依前後文理解意思,寫出正確的內容。\n'
 '- 行首有「?」的句子很可能是辨識錯誤或雜訊,不要採用,也不要把裡面的名詞寫進主題或摘要。\n'
 '- 前後文接不上、突然冒出來的人名或專有名詞可能是辨識錯誤,不要當成事實,也不要拿來當主題。\n'
 '- 不要加入字幕裡沒有的內容。')
SUM_TEMPLATES = {'small': {'map': '你是直播內容整理助手。下面是一場直播字幕的第 {part}/{total} 段,每行開頭的 [時:分:秒] 是時間。\n'
                  '\n'
                  '請把這一段依話題分成 {sections} 個段落(sections),依時間順序列出:\n'
                  '- start:這個段落開始的時間(照抄行首的時間)\n'
                  '- title:主題,15 字以內,要讓人一看就知道在做什麼或聊什麼\n'
                  '- content:{secLen},寫出具體內容:主播做了什麼、聊了什麼、結果如何、主播或觀眾的反應。不要寫「主播聊了很多話題」這種空泛的句子。\n'
                  '段落要涵蓋這一段字幕從頭到尾的內容,不要只寫前面。\n'
                  '\n'
                  '注意:\n'
                  '- 字幕是語音辨識結果,可能有同音字、人名寫錯、同一個名詞前後寫法不一致;依前後文理解意思,寫出正確的內容。\n'
                  '- 行首有「?」的句子很可能是辨識錯誤或雜訊,不要採用,也不要把裡面的名詞寫進主題或摘要。\n'
                  '- 前後文接不上、突然冒出來的人名或專有名詞可能是辨識錯誤,不要當成事實,也不要拿來當主題。\n'
                  '- 不要加入字幕裡沒有的內容。\n'
                  '{names}\n'
                  '全部用{lang}寫。',
           'overview': '下面是一場直播的內容時間軸(依時間順序,每行是一個段落:時段、主題、內容)。請寫整場直播的整體摘要。\n'
                       '\n'
                       '- overview:{overview},先用一兩句說明這場直播整體在做什麼,再依時間順序帶到主要的內容與轉折。要涵蓋整場,從開頭到最後都要寫到,不要只寫前半段。\n'
                       '- keypoints:{keypoints} 條重點,每條一句話,寫這場直播最值得知道的事(主要內容、重大消息、最有趣的事)。\n'
                       '\n'
                       '注意:\n'
                       '- 同一個人名或名詞前後寫法不一致時,統一用已知專有名詞的寫法,沒有的話用最常出現的寫法。\n'
                       '- 不要加入時間軸裡沒有的內容。\n'
                       '{names}\n'
                       '全部用{lang}寫。',
           'themes': '下面是一場直播的內容時間軸(依時間順序,每行是一個段落:時段、主題、內容)。請做主題分析與整體觀察。\n'
                     '\n'
                     '- themes:{themes}。把整場直播反覆出現或最重要的內容歸納成主題(可以跨越不同時段),依重要程度排列:\n'
                     '  title 是主題名稱;time 是這個主題最早出現的時間(照抄時間軸的時間);text 寫這個主題的具體內容與主播的想法,段落之間用 \\n 分隔。\n'
                     '- observations:{obs} 條整體觀察,label 是觀察的面向(例如:互動方式、說話風格、直播氣氛、內容定位),text 一兩句說明。\n'
                     '\n'
                     '注意:\n'
                     '- 只根據時間軸的內容歸納,不要加入時間軸裡沒有的內容。\n'
                     '{names}\n'
                     '全部用{lang}寫。'},
 'medium': {'map': '你是直播內容整理助手。下面是一場直播字幕的第 {part}/{total} 段,每行開頭的 [時:分:秒] 是時間。\n'
                   '\n'
                   '請依話題轉折把這一段分成 {sections} 個段落(sections),依時間順序列出:\n'
                   '- start:這個段落開始的時間(照抄行首的時間)\n'
                   '- title:主題,15 字以內,讓人一看就知道在做什麼或聊什麼\n'
                   '- content:{secLen},讓沒看直播的人也能知道發生了什麼:具體的事情、前因後果、主播的想法與反應、和觀眾的互動;遊戲、作品、人名等專有名詞要寫出來。避免空泛的概括。\n'
                   '段落要涵蓋這一段字幕從頭到尾的內容。\n'
                   '\n'
                   '注意:\n'
                   '- 字幕是語音辨識結果,可能有同音字、人名寫錯、同一個名詞前後寫法不一致;依前後文理解意思,寫出正確的內容。\n'
                   '- 行首有「?」的句子很可能是辨識錯誤或雜訊,不要採用,也不要把裡面的名詞寫進主題或摘要。\n'
                   '- 前後文接不上、突然冒出來的人名或專有名詞可能是辨識錯誤,不要當成事實,也不要拿來當主題。\n'
                   '- 不要加入字幕裡沒有的內容。\n'
                   '{names}\n'
                   '全部用{lang}寫。',
            'overview': '下面是一場直播的內容時間軸(依時間順序,每行是一個段落:時段、主題、內容)。請寫整場直播的整體摘要。\n'
                        '\n'
                        '- overview:{overview}。先說明這場直播整體的性質與主軸,再依時間順序帶到主要內容、轉折與氣氛;要涵蓋整場,不要只寫前半段。\n'
                        '- keypoints:{keypoints} 條重點,每條一句話,寫這場直播最值得知道的事(主要內容、重大消息、最有趣或印象深刻的事)。\n'
                        '\n'
                        '注意:\n'
                        '- 同一個人名或名詞前後寫法不一致時,統一用已知專有名詞的寫法,沒有的話用最常出現的寫法。\n'
                        '- 不要加入時間軸裡沒有的內容。\n'
                        '{names}\n'
                        '全部用{lang}寫。',
            'themes': '下面是一場直播的內容時間軸(依時間順序,每行是一個段落:時段、主題、內容)。請做主題分析與整體觀察。\n'
                      '\n'
                      '- themes:{themes}。把整場直播反覆出現或最重要的內容歸納成主題(可以跨越不同時段),依重要程度排列:\n'
                      '  title 是主題名稱;time 是這個主題最早出現的時間(照抄時間軸的時間);text 寫這個主題的具體內容、主播的看法與態度、和觀眾的互動,段落之間用 \\n 分隔。\n'
                      '- observations:{obs} 條整體觀察,label 是觀察的面向(例如:互動方式、說話風格、價值傾向、直播氣氛、內容定位),text 一兩句說明。\n'
                      '\n'
                      '注意:\n'
                      '- 只根據時間軸的內容歸納,不要加入時間軸裡沒有的內容。\n'
                      '{names}\n'
                      '全部用{lang}寫。'},
 'cloud': {'map': '你是直播內容整理助手。下面是一場直播字幕的第 {part}/{total} 段,每行開頭的 [時:分:秒] 是時間。\n'
                  '\n'
                  '請依話題轉折把這一段分成 {sections} 個段落(sections),寫給沒看直播、想知道內容的觀眾,依時間順序列出:\n'
                  '- start:這個段落開始的時間(照抄行首的時間)\n'
                  '- title:主題,15 字以內,讓人一看就知道在做什麼或聊什麼\n'
                  '- content:{secLen},寫出具體的事情與脈絡(做了什麼、為什麼、結果如何)、主播的想法、情緒與反應、和觀眾的互動、提到的遊戲 / 作品 / '
                  '人物等專有名詞;有代表性的發言可以簡短轉述。避免「聊了各種話題」這類空泛的句子。\n'
                  '段落要涵蓋這一段字幕從頭到尾的內容。\n'
                  '\n'
                  '注意:\n'
                  '- 字幕是語音辨識結果,可能有同音字、人名寫錯、同一個名詞前後寫法不一致;依前後文理解意思,寫出正確的內容。\n'
                  '- 行首有「?」的句子很可能是辨識錯誤或雜訊,不要採用,也不要把裡面的名詞寫進主題或摘要。\n'
                  '- 前後文接不上、突然冒出來的人名或專有名詞可能是辨識錯誤,不要當成事實,也不要拿來當主題。\n'
                  '- 不要加入字幕裡沒有的內容。\n'
                  '- 字幕沒有說清楚的地方,可以依前後文合理理解,但不要編造情節。\n'
                  '{names}\n'
                  '全部用{lang}寫。',
           'overview': '下面是一場直播的內容時間軸(依時間順序,每行是一個段落:時段、主題、內容)。請寫整場直播的整體摘要,寫給沒看直播、想知道內容的觀眾。\n'
                       '\n'
                       '- overview:{overview}。先說明這場直播整體的性質、主軸與真正的看點,再依時間順序帶到主要內容、轉折與氣氛;要涵蓋整場。\n'
                       '- keypoints:{keypoints} 條重點,每條一句話,寫這場直播最值得知道的事(主要內容、重大消息、最有趣或印象深刻的事),不要只是時間軸主題的重複。\n'
                       '\n'
                       '注意:\n'
                       '- 同一個人名或名詞前後寫法不一致時,統一用已知專有名詞的寫法,沒有的話用最常出現的寫法。\n'
                       '- 不要加入時間軸裡沒有的內容。\n'
                       '{names}\n'
                       '全部用{lang}寫。',
           'themes': '下面是一場直播的內容時間軸(依時間順序,每行是一個段落:時段、主題、內容)。請做主題分析與整體觀察,寫給沒看直播、想深入了解內容的觀眾。\n'
                     '\n'
                     '- themes:{themes}。把整場直播反覆出現或最重要的內容歸納成主題(可以跨越不同時段),依重要程度排列:\n'
                     '  title 是主題名稱;time 是這個主題最早出現的時間(照抄時間軸的時間);text 寫這個主題的具體內容、主播的看法、態度與背後的脈絡、和觀眾的互動,段落之間用 \\n 分隔。\n'
                     '- observations:{obs} 條整體觀察,label 是觀察的面向(例如:互動結構、語言風格、價值傾向、敘事特色、內容定位),text 一兩句說明。\n'
                     '\n'
                     '注意:\n'
                     '- 只根據時間軸的內容歸納,不要加入時間軸裡沒有的內容;涉及事實的部分以主播的說法呈現,不用判斷真偽。\n'
                     '{names}\n'
                     '全部用{lang}寫。'}}
SUM_CONDENSE = ('下面是一場直播其中一部分的內容時間軸(依時間順序)。請把這部分濃縮成一段 8~15 句的摘要(summary),\n'
 '依時間順序寫出主要內容、轉折與主播的反應,保留具體的事情與專有名詞;再列出這部分的 3~6 條重點(keypoints),每條一句話。\n'
 '不要加入時間軸裡沒有的內容。全部用{lang}寫。')
SUM_FORMAT = {'map': '只輸出 JSON,格式:\n{"sections":[{"start":"0:12:34","title":"…","content":"…"}]}',
 'overview': '只輸出 JSON,格式:\n{"overview":"第一段\\n第二段…","keypoints":["…","…"]}',
 'themes': '只輸出 JSON,格式:\n'
           '{"themes":[{"title":"…","time":"0:12:34","text":"第一段\\n第二段…"}],"observations":[{"label":"…","text":"…"}]}',
 'condense': '只輸出 JSON,格式:\n{"summary":"…","keypoints":["…"]}'}
SUM_FIELDS = {'{lang}': '輸出語言(例如 繁體中文(台灣用語))',
 '{part}': '第幾段(分段整理)',
 '{total}': '共幾段(分段整理)',
 '{sections}': '每段要分幾個段落(例如 3~6)',
 '{secLen}': '每個段落的內容長度(例如 2~4 句)',
 '{overview}': '整體摘要長度(例如 6~10 句)',
 '{keypoints}': '重點條數',
 '{themes}': '主題數與長度',
 '{obs}': '整體觀察條數',
 '{names}': '這段真的有出現的已知專有名詞(字典熱詞;沒有時是空白)'}

SUM_SCHEMA = {
    "map": {"type": "object", "required": ["sections"], "properties": {"sections": {"type": "array", "items": {
        "type": "object", "required": ["start", "title", "content"],
        "properties": {"start": {"type": "string"}, "title": {"type": "string"}, "content": {"type": "string"}}}}}},
    "overview": {"type": "object", "required": ["overview", "keypoints"], "properties": {
        "overview": {"type": "string"}, "keypoints": {"type": "array", "items": {"type": "string"}}}},
    "themes": {"type": "object", "required": ["themes", "observations"], "properties": {
        "themes": {"type": "array", "items": {"type": "object", "required": ["title", "time", "text"], "properties": {
            "title": {"type": "string"}, "time": {"type": "string"}, "text": {"type": "string"}}}},
        "observations": {"type": "array", "items": {"type": "object", "required": ["label", "text"], "properties": {
            "label": {"type": "string"}, "text": {"type": "string"}}}}}},
    "condense": {"type": "object", "required": ["summary", "keypoints"], "properties": {
        "summary": {"type": "string"}, "keypoints": {"type": "array", "items": {"type": "string"}}}}}
SUM_CHECK = {
    "map": lambda o: isinstance(o.get("sections"), list) and len(o["sections"]) > 0,
    "overview": lambda o: isinstance(o.get("overview"), str) and o["overview"].strip(),
    "themes": lambda o: isinstance(o.get("themes"), list),
    "condense": lambda o: isinstance(o.get("summary"), str)}
SUM_PRESET_ITEMS = [("自動(依模型大小)", "auto")] + [(v["label"], k) for k, v in SUM_PRESETS.items()]
SUM_DETAIL_ITEMS = [(v["label"], k) for k, v in SUM_DETAIL.items()]
SUM_LAYOUT_ITEMS = [(v, k) for k, v in SUM_LAYOUTS.items()]


def sum_model_size(name):
    """模型名稱 → 參數量(B):Qwen3.5-9B → 9、gemma-4-E4B → 4、gemma-4-26B-A4B → 26;看不出來回傳 0"""
    m = re.search(r"(?:^|[^a-z0-9.])e?(\d+(?:\.\d+)?)b(?![a-z])", str(name or ""), re.I)
    return float(m.group(1)) if m else 0


def sum_preset_for(ai):
    # 自動選預設:雲端 API → cloud;本機 20B 以上 → medium;其他(含看不出大小)→ small
    if ai.p != "llama": return "cloud"
    c = ai.c
    name = os.path.basename(c.get("llama_gguf") or "") if c.get("llama_start") == "builtin" else c.get("llama_model") or ""
    return "medium" if sum_model_size(name) >= 20 else "small"


def sum_build_prompt(kind, o):
    """組出送出的提示詞:自訂(有填)> 預設;再接寫作要求、直播類型、補充要求與 JSON 格式說明"""
    custom = str((o.get("custom") or {}).get(kind) or "").strip()
    tpl = SUM_CONDENSE if kind == "condense" else custom or SUM_TEMPLATES[o.get("preset") or "small"][kind]
    d = SUM_DETAIL.get(o.get("detail")) or SUM_DETAIL["standard"]
    names = o.get("names") or []
    vals = {"lang": o.get("lang", ""), "part": str(o.get("part", "")), "total": str(o.get("total", "")),
            "sections": d["sections"], "secLen": d["secLen"], "overview": d["overview"], "keypoints": d["keypoints"],
            "themes": d["themes"], "obs": d["obs"],
            "names": "- 已知專有名詞(正確寫法):" + "、".join(names) if names else ""}
    s = re.sub(r"\{(lang|part|total|sections|secLen|overview|keypoints|themes|obs|names)\}", lambda m: vals[m.group(1)], tpl)
    s = re.sub(r"\n{3,}", "\n\n", s).strip()
    multi = o.get("members")
    if multi is not None: s += "\n\n" + sum_style_multi(kind, multi, o.get("more"))
    else: s += "\n\n" + sum_style(kind, o.get("host") or "", o.get("aliases"), o.get("others") or ())
    if kind == "map" and o.get("known_songs"):  # 匯入的歌單:這段裡的歌以此為準
        s += "\n\n這段的歌單(已確認,曲名與原唱一律以此為準,不要改寫、不要另外猜):\n" + "\n".join(
            f"- {x['start']} {x['title']}" + (f" / {x['artist']}" if x.get("artist") else "") for x in o["known_songs"])
    if kind != "condense" and o.get("type"): s += "\n\n直播類型:" + sum_type_note(o["type"], o.get("game"))
    if multi is not None:  # 預設提示詞裡的「主播」換成「成員」(寫作要求裡說明規則的那幾句除外)
        s = re.sub(r"(?<!單一的)(?<!用「)主播", "成員", s)
    if o.get("gloss"):  # 這段裡出現的專有名詞(遊戲名詞、術語表)
        s += "\n\n專有名詞的譯名(字幕裡出現這些原文時,用右邊的譯名):\n" + "\n".join(f"- {a} => {b}" for a, b in o["gloss"])
    if kind != "condense" and str(o.get("extra") or "").strip(): s += "\n\n補充要求:\n" + str(o["extra"]).strip()
    if kind == "map" and o.get("type") == "song": return s + "\n\n" + SONG_FORMAT_NOTE + "\n" + SUM_FORMAT_SONG_MAP
    if kind == "themes": return s + "\n\n" + SUM_FORMAT_THEMES_EX
    return s + "\n\n" + SUM_FORMAT[kind]


def summary_cfg(c):
    """整理用的 AI 設定:可另外指定整理用的模型(本機內建啟動換 .gguf;其他填模型名稱),留空 = 跟校正 / 翻譯相同"""
    c2, p = dict(c), c.get("provider", "llama")
    gg, mn = (c.get("sum_gguf") or "").strip(), (c.get("sum_model") or "").strip()
    if p == "llama":
        if c.get("llama_start") == "builtin" and gg: c2["llama_gguf"] = gg
        elif mn: c2["llama_model"] = mn
    elif mn:
        c2[p + "_model"] = mn
    return c2


def sum_plan(ai, c):
    preset = c.get("sum_preset") if c.get("sum_preset") in SUM_PRESETS else sum_preset_for(ai)
    detail = c.get("sum_detail") if c.get("sum_detail") in SUM_DETAIL else "standard"
    layout = "compact" if c.get("sum_layout") == "compact" else "full"
    d = SUM_DETAIL[detail]
    chunk = SUM_PRESETS[preset]["chunk"][detail] or 30000  # 0 = 依 context 能放多少就放多少
    map_t, ov_t, th_t, red = d["mapTok"], d["ovTok"], d["thTok"], 30000
    n = ai.n_ctx()
    if n:
        map_t, ov_t, th_t = min(map_t, int(n * 0.35)), min(ov_t, int(n * 0.35)), min(th_t, int(n * 0.4))
        chunk = max(800, min(chunk, int((n - 1200 - map_t) * 0.8)))
        red = max(1500, int((n - 1200 - th_t) * 0.8))
    custom = {"map": c.get("sum_p_map") or "", "overview": c.get("sum_p_overview") or "", "themes": c.get("sum_p_themes") or ""}
    return dict(preset=preset, detail=detail, layout=layout, chunk=chunk, fact_t=min(2600, int(n * 0.3)) if n else 2600, map_t=map_t, ov_t=ov_t, th_t=th_t, red=red,
                custom=custom, extra=c.get("sum_extra") or "")


def names_in(names, text):
    # 這段文字裡真的出現的已知專有名詞(只出現在可疑句裡的不算,免得把誤插入的熱詞當成重點)
    return [n for n in names if n and n in text]


def _normt(t):
    return "".join(ch for ch in unicodedata.normalize("NFKC", str(t or "")).lower()
                   if not ch.isspace() and not unicodedata.category(ch)[0] in "PS")


def title_similar(a, b):
    """相鄰段落的主題是否相同(分段的交界常把同一個話題切成兩半)"""
    a, b = _normt(a), _normt(b)
    if not a or not b: return 0
    if a in b or b in a: return 1 if min(len(a), len(b)) / max(len(a), len(b)) >= 0.5 else 0.5
    bg = lambda s: {s[i:i + 2] for i in range(len(s) - 1)}
    x, y = bg(a), bg(b)
    return 2 * len(x & y) / (len(x) + len(y)) if x or y else 0


def build_timeline(maps, ranges, end_sec):
    """各段的 sections 接成整場的內容時間軸:時間夾在該段字幕的範圍內、每段第一個段落從該段開頭算、
    結束時間 = 下一個段落開始;相鄰主題相同時合併"""
    out = []
    for m, (a, b) in zip(maps, ranges):
        secs = []
        for x in m.get("sections") or []:
            if not isinstance(x, dict) or not (x.get("title") or x.get("content")): continue
            t = parse_hms(x.get("start", "")) if re.search(r"\d", str(x.get("start", ""))) else a
            secs.append(dict(t=min(b, max(a, t)), title=str(x.get("title") or "").strip(), content=str(x.get("content") or "").strip()))
        secs.sort(key=lambda x: x["t"])
        if secs: secs[0]["t"] = a
        out += secs
    tl = []
    for x in out:
        if tl and (x["t"] <= tl[-1]["t"] or title_similar(tl[-1]["title"], x["title"]) >= 0.8):
            tl[-1]["content"] = (tl[-1]["content"] + " " + x["content"]).strip(); continue
        tl.append(dict(x))
    for i, x in enumerate(tl): x["end"] = tl[i + 1]["t"] if i + 1 < len(tl) else end_sec
    return [dict(start=hms(x["t"]), end=hms(x["end"]), title=x["title"], content=x["content"]) for x in tl]


# ---------------- 直播類型(雜談 / 歌回 / 遊戲 / ASMR):依類型調整整理的重點 ----------------
SUM_TYPES = {"chat": "雜談", "song": "歌回", "game": "遊戲", "asmr": "ASMR / 哄睡"}
SUM_TYPE_ITEMS = [("自動判斷", "auto")] + [(v, k) for k, v in SUM_TYPES.items()]
TYPE_ORDER = ("asmr", "song", "game", "chat")  # 標題同時有好幾種關鍵字時的優先順序(例:「歌枠&雑談」= 歌回)
TYPE_KW_DEFAULT = ("# 直播類型的關鍵字:標題、檔名或資料夾含有這些字,就判斷成那個類型(大小寫、全形 / 半形不拘)\n"
                   "# 依 ASMR → 歌回 → 遊戲 → 雜談 的順序判斷;遊戲名詞檔裡的遊戲名稱 / 關鍵字也算遊戲;都沒有時讓 AI 看幾段字幕決定\n"
                   "ASMR: asmr, 囁き, ささやき, 耳かき, 添い寝, 寝かしつけ, 睡眠導入, 哄睡, 助眠, バイノーラル, binaural\n"
                   "歌回: 歌枠, 歌回, うたわく, 歌配信, 歌謡, カラオケ, karaoke, singing, 弾き語り, 歌唱, 唱歌\n"
                   "遊戲: ゲーム, 実況, プレイ, 初見, 攻略, 耐久, game, gaming, 遊戲, 遊玩\n"
                   "雜談: 雑談, 雜談, 朝活, マシュマロ, 棉花糖, 質問, 凸待ち, freetalk\n")
TYPE_LABEL = {"asmr": "asmr", "哄睡": "asmr", "歌回": "song", "歌枠": "song", "song": "song", "遊戲": "game", "游戏": "game",
              "game": "game", "ゲーム": "game", "雜談": "chat", "雑談": "chat", "杂谈": "chat", "chat": "chat"}
TYPE_NOTES = {
    "chat": "這是雜談直播:著重在聊了哪些話題、棉花糖 / 留言問答的問題與回答、有趣的發言與名言、近況與告知事項。",
    "game": "這是遊戲實況{game}:著重在遊戲進度(到了哪裡、打倒了什麼、拿到什麼)、卡關與重試、劇情與角色帶來的反應、和聊天室的互動;"
            "驚呼聲(うわ、やばい之類)只在對應到具體事件時提到。遊戲裡的角色、地名、道具等專有名詞,有提供譯名的一律用譯名。",
    "song": "這是歌回:唱歌的部分絕對不要描述、摘要、意譯或翻譯歌詞內容(不要寫「歌詞描繪…」「歌中表達…」);"
            "每一首歌各自一個段落,標題寫成「♪ 曲名 / 原唱」,內容只寫「演唱」以及唱之前或之後主播聊到的事(選曲理由、感想)。"
            "曲名只能來自:(1)提供的歌單 (2)主播或聊天室明確說出的曲名 (3)你百分之百確定是哪首歌;"
            "語音辨識常把歌詞聽錯,絕對不可以拿歌詞片段自己組出或猜出曲名,不確定一律寫「♪ 曲名不明」;原唱不確定就不寫。"
            "MC(聊天)的部分照一般方式整理。",
    "asmr": "這是 ASMR / 哄睡直播:雜談常常斷斷續續、穿插在 ASMR 之間,請把散落在各處的雜談都收進來,不要只看開頭和結尾;"
            "同一個話題分散在好幾處時合併成一段,並註明大約的時間。ASMR 本身(耳かき、囁き、環境音等)簡短帶過,寫出做了哪些內容即可。"
            "零碎的短句、一直重複的句子多半是辨識錯誤,不要當成重點。"}
TYPE_SCHEMA = {"type": "object", "required": ["type", "game"], "properties": {
    "type": {"type": "string", "enum": list(SUM_TYPES)}, "game": {"type": "string"}}}
SONG_SCHEMA = {"type": "array", "items": {"type": "object", "required": ["start", "title"], "properties": {
    "start": {"type": "string"}, "end": {"type": "string"}, "title": {"type": "string"}, "artist": {"type": "string"}}}}
SUM_SCHEMA_SONG_MAP = {"type": "object", "required": ["sections", "songs"], "properties": dict(
    SUM_SCHEMA["map"]["properties"], songs=SONG_SCHEMA)}
SUM_FORMAT_SONG_MAP = (SUM_FORMAT["map"].replace('{"sections":[', '{"songs":[{"start":"0:12:34","end":"0:16:20","title":"曲名","artist":"原唱"}],'
                                                                    '"sections":['))
SONG_FORMAT_NOTE = ("songs:這段字幕裡唱的每一首歌(開始、結束時間,曲名,原唱)。曲名只用歌單、主播 / 聊天室說出的曲名或百分之百確定的;"
                    "不可從歌詞片段猜曲名,不確定就寫「曲名不明」;原唱不確定就空白;沒有唱歌就空陣列。")


def parse_type_kw(text):
    """直播類型關鍵字:每行「類型: 關鍵字, 關鍵字」"""
    kw = {k: [] for k in TYPE_ORDER}
    for ln in (text if (text or "").strip() else TYPE_KW_DEFAULT).splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#") or not re.search(r"[:\uff1a]", ln): continue
        a, b = re.split(r"[:\uff1a]", ln, 1)
        k = TYPE_LABEL.get(gnorm(a.strip()))
        if k: kw[k] += [gnorm(x.strip()) for x in re.split(r"[,\uff0c\u3001]", b) if x.strip()]
    return kw


# ---- 遊戲名詞(字典名稱.games):[遊戲 名稱|關鍵字|關鍵字] 之後是這個遊戲的專有名詞「原文 => 譯名 #備註」 ----
# 另存一個檔案、不放進 .terms:live-caption 的術語表編輯器不認得遊戲區段,存檔時會把區段標題拿掉
GAME_HEAD = re.compile(r"^\[\s*(?:遊戲|游戏|game)\s*[:\uff1a]?\s*(.*?)\s*\]$", re.I)
GAMES_TEMPLATE = ("# 遊戲名詞:整理與 AI 翻譯遊戲實況時使用(角色、地名、道具、技能…的正確原文與常用譯名)\n"
                  "# [遊戲 名稱|關鍵字|關鍵字] 之後的名詞屬於那個遊戲;標題、檔名或資料夾含有名稱或關鍵字時自動套用\n"
                  "# 每行「原文 => 譯名 #備註」;例:\n# [遊戲 ELDEN RING|エルデンリング|エルデン]\n# 褪せ人 => 褪色者 #主角\n\n")


def games_path(dict_path):
    return os.path.splitext(dict_path)[0] + ".games"


def parse_games(text):
    out, cur = [], None
    for ln in (text or "").splitlines():
        s = ln.strip()
        if not s or s.startswith("#"): continue
        m = GAME_HEAD.match(s)
        if m:
            parts = [x.strip() for x in re.split(r"[|\uff5c]", m.group(1)) if x.strip()]
            cur = dict(name=parts[0], kws=parts[1:], terms=[]) if parts else None
            if cur: out.append(cur)
            continue
        if s in ("[全部]", "[all]"): cur = None; continue
        if cur:
            t = parse_terms(s)
            if t: cur["terms"].append(dict(t[0], game=cur["name"]))
    return out


def load_games(dict_path):
    if not dict_path: return []
    try: return parse_games(open(games_path(dict_path), encoding="utf-8-sig").read())
    except OSError: return []


def game_find(games, text):
    """標題 / 檔名裡出現名稱或關鍵字的遊戲(比對到最長的優先)"""
    t, best = gnorm(text), (0, None)
    for g in games:
        for w in [g["name"]] + g["kws"]:
            w = gnorm(w)
            if len(w) >= 2 and w in t and len(w) > best[0]: best = (len(w), g)
    return best[1]


def game_by_name(games, name):
    n = gnorm(name).strip()
    if not n: return None
    return next((g for g in games if n == gnorm(g["name"]) or n in map(gnorm, g["kws"])), None) or game_find(games, name)


def save_game_terms(dict_path, name, kws, lines):
    """把名詞加到遊戲名詞檔裡那個遊戲的區段最後(沒有區段就新增);關鍵字有新的就補進區段標題"""
    p = games_path(dict_path)
    old = open(p, encoding="utf-8-sig").read() if os.path.exists(p) else GAMES_TEMPLATE
    ls = old.splitlines()
    idx = next((i for i, ln in enumerate(ls) if GAME_HEAD.match(ln.strip()) and game_by_name(parse_games(ln.strip()), name)), None)
    if idx is None:
        ls += ["", f"[遊戲 {'|'.join([name] + [k for k in kws if k and k != name])}]"] + list(lines)
    else:
        g = parse_games(ls[idx].strip())[0]
        add = [k for k in kws if k and gnorm(k) not in map(gnorm, [g["name"]] + g["kws"])]
        if add: ls[idx] = f"[遊戲 {'|'.join([g['name']] + g['kws'] + add)}]"
        end = idx + 1
        while end < len(ls) and not (GAME_HEAD.match(ls[end].strip()) or ls[end].strip() in ("[全部]", "[all]")): end += 1
        while end > idx + 1 and not ls[end - 1].strip(): end -= 1
        ls[end:end] = list(lines)
    write_text(p, "\n".join(ls).rstrip("\n") + "\n")


def stream_title(srts, src=None):
    """判斷類型用的標題線索:yt-dlp 的 .info.json 標題、檔名、所在資料夾名稱"""
    out = []
    for p in [x for x in list(srts) + [src] if x]:
        b = sub_base(p) if p.lower().endswith((".srt", ".txt", ".json")) else os.path.splitext(p)[0]
        for ij in (b + ".info.json", os.path.splitext(b)[0] + ".info.json"):
            try:
                j = json.load(open(ij, encoding="utf-8"))
                out += [str(j.get("title") or ""), str(j.get("channel") or j.get("uploader") or "")]; break
            except (OSError, ValueError):
                pass
        out += [os.path.basename(b), os.path.basename(os.path.dirname(os.path.abspath(p)))]
    t = tags_of(srts, src)
    out += [t.get("title", ""), t.get("channel", "")]
    seen = []
    for x in out:
        if x and x not in seen: seen.append(x)
    return " / ".join(seen)


def stream_meta(srts, src=None):
    """影片標題與頻道名稱:yt-dlp 的 .info.json,沒有就讀影音檔的標籤(找不到就空)"""
    titles, chans = [], []
    for p in [x for x in list(srts) + [src] if x]:
        b = sub_base(p) if p.lower().endswith((".srt", ".txt", ".json")) else os.path.splitext(p)[0]
        for ij in (b + ".info.json", os.path.splitext(b)[0] + ".info.json"):
            try:
                j = json.load(open(ij, encoding="utf-8"))
                titles.append(str(j.get("title") or "")); chans.append(str(j.get("channel") or j.get("uploader") or "")); break
            except (OSError, ValueError):
                pass
        titles.append(os.path.basename(b))
    if not any(chans):  # 沒有 .info.json:讀影音檔裡的標籤
        t = tags_of(srts, src)
        if t.get("title") and gnorm(t["title"]) not in map(gnorm, titles): titles.insert(0, t["title"])
        if t.get("channel"): chans.append(t["channel"])
    return dict(titles=[x for x in titles if x], channels=[x for x in chans if x])


HOST_RE = re.compile(r"[\uff5c|]\s*([^\uff5c|_\u3010\u3011\[\]#/\uff0f]{2,40}?)\s*(?:$|[_\u3010\[#/\uff0f]|\s[-\u2010-\u2015~\uff5e])")


def host_from(srts, src=None):
    """主播名稱的線索:標題最後「｜名前」(VTuber 標題常見的寫法);沒有就用 .info.json 的頻道名稱"""
    m_ = stream_meta(srts, src)
    for t in m_["titles"]:
        for m in HOST_RE.finditer(t):
            n = split_id(m.group(1))[0].strip(" ・-")  # 檔名最後的 YouTube 影片 ID
            if re.search(r"[\u3040-\u9fff]", n.split(" ")[0]): n = re.split(r"\s+(?=[A-Za-z])", n)[0]  # 「名前 Karaoke」只取名字
            if 2 <= len(n) <= 20 and not re.search(r"vol\.?\s*\d|#|\d{3,}", n, re.I): return n, "標題"
    return (clean_chan(m_["channels"][0]), "頻道名稱") if m_["channels"] else ("", "")


def clean_chan(n):
    """頻道名稱 → 名字:「YOSHIKA⁂Ch. 」→ YOSHIKA⁂、「○○ Channel」→ ○○"""
    n = (n or "").strip()
    m = re.match(r".+?(?<![A-Za-z])Ch\.\s*([\u3040-\u9fff][^\s/|]+)$", n)  # 「Berry Ch. 苺咲べりぃ」→ 後面的日文名字
    if m: return m.group(1)
    t = re.sub(r"\s*(?:(?<![A-Za-z])Ch\.(?:\s.*)?|(?<![A-Za-z])ch|(?<![A-Za-z])Channel|チャンネル|ちゃんねる)\s*$", "", n, flags=re.I)
    t = re.split(r"\s*[/\uff0f|\uff5c\u3010]\s*", t)[0].strip()
    return t if len(t) >= 2 else n


def name_core(n):
    """名字去掉裝飾符號:よしか⁂ → よしか"""
    return re.sub(r"[^\w\u30fb]", "", n or "")


def find_member(name, ms=None):
    """成員表裡是不是有這個人:本名、暱稱,或讀音一樣(YOSHIKA⁂ = よしか⁂)"""
    g, r = gnorm(name_core(name)), romaji(name_core(name))
    ms = load_members() if ms is None else ms
    for m in ms:
        ws = [w for w in member_words(m) if w not in m["wrong"]]
        if g and any(g == gnorm(name_core(w)) for w in ws): return m
    for m in ms:
        if len(name_core(m["name"])) >= 3 and gnorm(name_core(m["name"])) in g: return m
        if len(r) >= 4 and any(r == romaji(name_core(w)) for w in [m["name"], m["short"]] + m["nick"]): return m
    return None


def host_key(srts, src=None):
    """記住主播用的鍵:頻道名稱;沒有頻道名稱時用檔名"""
    ch = stream_meta(srts, src)["channels"]
    return gnorm(ch[0]) if ch else "file:" + gnorm(split_id(os.path.basename(sub_base(srts[0])))[0]) if srts else ""


def load_hosts():
    return {k: v for k, v in (load_json(MEMBERS_PATH, {}).get("hosts") or {}).items() if k and v}


def save_host(srts, src, name):
    save_members(load_members(), hosts=dict(load_hosts(), **{host_key(srts, src): name}))


def kana_alias(name, text):
    """頻道名稱是羅馬字時,從標題、概要欄找讀音一樣的假名寫法:YOSHIKA → よしか"""
    r, out = romaji(name_core(name)), []
    if len(r) < 4 or not name_core(name).isascii(): return out
    for run in set(re.findall(r"[\u3041-\u3096\u30a1-\u30fa\u30fc]{2,}", text or "")):
        for i in range(len(run)):
            for j in range(i + 2, min(len(run), i + 12) + 1):
                if romaji(run[i:j]) == r and run[i:j] not in out: out.append(run[i:j])
    return out


def host_member(srts, src=None, manual=""):
    """單人直播的主播:(成員資料或 None, 怎麼知道的, 要不要先請使用者確認)"""
    ms, by = load_members(), None
    if manual: return find_member(manual, ms) or new_member(manual), "手動指定", False
    by = load_hosts().get(host_key(srts, src))
    if by:
        by = member_renames().get(by, by)
        return next((m for m in ms if m["name"] == by), None) or new_member(by), "確認過的主播", False
    name, how = host_from(srts, src)
    if not name: return None, "", True
    m = find_member(name, ms)
    if m: return m, how, False
    m = new_member(name)
    m["nick"] = kana_alias(name, " ".join(stream_meta(srts, src)["titles"]) + " " + stream_desc(srts, src))
    return m, how, how == "頻道名稱"


def mentioned(segs, host, ms=None):
    """成員表裡、這場字幕有提到的其他人(出現本名,或暱稱後面接著さん / ちゃん)"""
    t, out = "\n".join(flat(s["text"]) for s in segs), []
    for m in load_members() if ms is None else ms:
        if host and m["name"] == host["name"]: continue
        if m["name"] in t or any(re.search(re.escape(w) + HONOR, t) for w in member_words(m)): out.append(m)
    return out


def _ja_quotes(t):
    """日文原文的引號範圍(裡面的名字不換)"""
    return [m.span() for m in re.finditer(r"[\u300c\u300e\u300a\u3010][^\u300c-\u3011]*[\u300d\u300f\u300b\u3011]", t)
            if len(re.findall(r"[\u3041-\u3096]", m.group(0))) >= 5]


def host_official(text, host, others=(), src=""):
    """單人直播:主播和提到的人,各種寫法都換成本名;跟別的字連成一個詞的(芋洗い坂よしか、よしかの食料庫)不動"""
    if not text or not host: return text
    al, full = {}, [m["name"] for m in [host] + list(others)]
    hira = lambda w: "".join(chr(ord(c) - 0x60) if "\u30a1" <= c <= "\u30f6" else c for c in w)
    for m in [host] + list(others):  # 平假名 / 片假名兩種寫法都算(よしか = ヨシカ)
        for w in {x for w in member_words(m) for x in ([w, to_kata(w), hira(w)] if re.fullmatch(r"[\u3041-\u3096\u30a1-\u30fc]{3,}", w) else [w])}: al[w] = "" if al.get(w, m["name"]) != m["name"] else m["name"]  # 兩個人共用的寫法不換
    for n in full: al[n] = n
    al = {w: n for w, n in al.items() if n}
    pat = "|".join(re.escape(w) for w in sorted(al, key=len, reverse=True))
    qs = _ja_quotes(text)

    def sub(m):
        w, a, b = m.group(1), m.start(), m.end(1)
        n = al[w]
        if n == w or any(x <= a < y for x, y in qs): return m.group(0)
        p, q = text[a - 1:a], text[b:b + 1]
        if re.match(r"[\u3041-\u3096\u30a1-\u30fc]", p) or re.match(r"[\u4e00-\u9fff]", p) and p + w in src: return m.group(0)
        if not m.group(2) and (re.match(r"[\u3041-\u3096\u30a1-\u30fc]", q) or re.match(r"[\u4e00-\u9fff]", q) and w + q in src and re.search(r"[\u4e00-\u9fff]$", w)): return m.group(0)
        if w.isascii() and (re.match(r"[A-Za-z0-9]", p) or re.match(r"[A-Za-z0-9]", q)): return m.group(0)
        return n
    text = re.sub(f"({pat})({HONOR}|桑|醬|酱|小姐)?", sub, text)
    for n in full:
        e = re.escape(n)
        text = re.sub(e + r"\s*[\uff08(]\s*" + e + r"\s*[\uff09)]", n, text)
    return text


def strip_guess(text, src="", known=()):
    """拿掉 AI 自己在名字後面加的括號猜測:天理ちゃん(天野)→ 天理ちゃん。(?) 與成員表有的名字保留"""
    ok = {gnorm(k) for k in known if k}

    def sub(m):
        x = m.group(2).strip()
        if gnorm(x) in ok or re.fullmatch(r"[?\uff1f]+", x) or m.group(0) in src: return m.group(0)
        return m.group(1)
    names = "|".join(re.escape(k) for k in sorted((k for k in known if k), key=len, reverse=True))
    return re.sub(r"([\u3041-\u3096\u30a1-\u30fc\u4e00-\u9fff]" + HONOR + (f"|(?:{names})" if names else "")
                  + r")\s*[\uff08(]([\u3041-\u3096\u30a1-\u30fc\u4e00-\u9fff?\uff1f・ ]{1,10})[\uff09)]", sub, text or "")


TWO_PARTY = r"(?:見面|會面|碰面|見到|遇見|遇到|邀請|受邀|合作|聯動|連動|共演|通話|拜訪|送給|贈送|稱讚|介紹給|和|與|跟)"


def self_pair(text, name):
    """有沒有把主播寫成兩個人(自己和自己見面、被自己邀請)"""
    if not name: return False
    n = re.escape(name)
    for s in re.split(r"[\u3002\uff01\uff1f!?\n;\uff1b]", text or ""):
        if re.search(rf"{n}[^,\uff0c、]{{0,10}}{TWO_PARTY}[^,\uff0c、]{{0,6}}{n}", s) or re.search(rf"被{n}[^,\uff0c]{{0,8}}(?:邀請|稱讚|找)", s) and len(re.findall(n, s)) >= 2: return True
    return False


def fix_self(r, ai, host, refs, tln, keep=(), log=print):
    """把主播寫成兩個人的句子請 AI 對照根據改寫;改不好就把第二個名字換成「對方」。refs(slot 的時間)→ 根據"""
    n, slots = host["name"], []
    for x in r.get("timeline") or []: slots.append((x, "content", x.get("start", "")))
    for t in (r.get("themes") or []) + (r.get("events") or []) + (r.get("daily") or []): slots.append((t, "text", t.get("time", "")))
    for v in (r.get("facts") or {}).values(): slots += [(x, "text", x.get("time", "")) for x in v]
    if r.get("overview"): slots.append((r, "overview", ""))
    slots += [(r["keypoints"], i, "") for i in range(len(r.get("keypoints") or []))]
    slots = [s for s in slots if self_pair(s[0][s[1]], n)]
    if not slots: return r
    log(f"有 {len(slots)} 處把主播寫成兩個人,對照字幕改寫...")
    sys_ = (f"下面是一段直播整理。主播是「{n}」({'、'.join(w for w in member_words(host) if w != n) or '沒有其他稱呼'} 都是同一個人),"
            "這段卻把主播寫成兩個人(自己和自己見面、被自己邀請之類)。原因通常是主播用名字自稱,或名字被語音辨識聽錯。\n"
            f"依附上的根據改寫成正確的內容:真正的對象有寫出來就用那個名字,看不出是誰就寫「對方」;其他內容不要改。全部用{tln}寫。\n"
            '只輸出 JSON:{"1":"改寫後的整段"}')
    for box, key, t in slots:
        old, new = box[key], ""
        try:
            o = ai.chat_json(sys_, f"【根據】\n{refs(t)}\n\n【要改的段落】\n1. {old}", lambda o: tr_list(o, 1) is not None, temperature=0.1,
                             max_tokens=max(800, len(old) * 3), schema=tr_schema(1))
            new = host_official(re.sub(r"^\s*1\.\s*", "", tr_list(o, 1)[0]).strip(), host)
        except AIError as e:
            if ai.cancel and ai.cancel.is_set(): raise
        if not new or self_pair(new, n) or foreign(new, keep) or not 0.4 < len(new) / max(len(old), 1) < 1.6:
            out = []
            for s in re.split(r"(?<=[\u3002\uff01\uff1f!?\n;\uff1b])", old):
                if self_pair(s, n): a, b = s.split(n, 1); s = a + n + b.replace(n, "對方")
                out.append(s)
            new = "".join(out)
        box[key] = new
    return r


def host_aliases(name):
    """主播的其他稱呼:「苺咲べりぃ」→ べりぃ(姓 + 假名名字);「Mori Calliope」→ Calliope"""
    out = [name] if name else []
    m = re.match(r"^([\u4e00-\u9fff\u3005]+)([\u3040-\u30ff\u30fc]{2,})$", name or "")
    if m: out.append(m.group(2))
    parts = re.split(r"[\s\u30fb\uff65]+", name or "")
    if len(parts) > 1 and len(parts[-1]) >= 2: out.append(parts[-1])
    t = re.sub(r"[^\w\s]+$", "", name or "")  # よしか⁂ → よしか
    if len(t) >= 2: out.append(t)
    return list(dict.fromkeys(out))


def detect_type_kw(title, kw_text, games):
    """依標題 / 檔名的關鍵字判斷類型;回傳 (類型, 遊戲名稱),判斷不出來回傳 ("", "")"""
    t, kw, g = gnorm(title), parse_type_kw(kw_text), game_find(games, title)
    for k in TYPE_ORDER:
        if k == "game" and g: return "game", g["name"]
        if any(w and w in t for w in kw[k]): return k, ""
    return "", ""


def detect_type_ai(ai, title, segs):
    lines = [flat(s["text"]) for s in segs if flat(s["text"]).strip()]
    n = len(lines)
    pick = lines if n <= 100 else lines[:40] + lines[n // 2 - 20:n // 2 + 20] + lines[-20:]
    text = "\n".join(pick)[:3000]
    sys_ = ("你是直播類型判斷助手。依標題與字幕節錄判斷這場直播的類型:\n"
            "- chat:雜談、聊天、棉花糖問答\n- song:歌回(主要在唱歌)\n- game:遊戲實況\n- asmr:ASMR、哄睡、助眠\n"
            "game 是遊戲名稱(用官方名稱;不是遊戲實況或看不出來就空白)。\n"
            '只輸出 JSON:{"type":"chat","game":""}')
    o = ai.chat_json(sys_, f"標題 / 檔名:{title}\n\n字幕節錄:\n{text}", lambda o: o.get("type") in SUM_TYPES,
                     temperature=0.1, max_tokens=200, schema=TYPE_SCHEMA)
    return o["type"], str(o.get("game") or "").strip()


def merge_terms(first, rest):
    seen = {gnorm(t["src"]) for t in first}
    return list(first) + [t for t in rest if gnorm(t["src"]) not in seen]


def sum_context(ai, srts, segs, c, dict_path, src=None, chan=None, log=print, col=None):
    """整理前先決定直播類型與要用的專有名詞:手動指定 > 標題 / 檔名關鍵字 > AI 看字幕判斷;
    遊戲實況再找遊戲名詞檔裡那個遊戲的名詞。回傳 dict(type, game, how, title, terms, game_known)"""
    title = stream_title(srts, src)
    games = load_games(dict_path)
    typ = c.get("sum_type") if c.get("sum_type") in SUM_TYPES else ""
    game, how = (c.get("sum_game") or "").strip(), "手動指定" if c.get("sum_type") in SUM_TYPES else ""
    if not typ:
        typ, g2 = detect_type_kw(title, c.get("type_kw"), games)
        game, how = game or g2, "標題 / 檔名" if typ else ""
    if not typ or (typ == "game" and not game):
        try:
            t2, g2 = detect_type_ai(ai, title, segs)
        except AIError as e:
            if ai.cancel and ai.cancel.is_set(): raise
            log(f"AI 判斷直播類型失敗({e})"); t2, g2 = "", ""
        if not typ: typ, how = (t2, "AI 判斷") if t2 else ("chat", "預設")
        if typ == "game" and not game: game = g2
    gsec = game_by_name(games, game) if typ == "game" and game else None
    tm = load_terms(dict_path)
    host, host_how = (c.get("sum_host") or "").strip(), "手動指定"
    if not host:
        host, host_how = next((ch["name"] for ch in term_channels(tm) if ch.get("name") and chan_hit(ch, chan)), ""), "頻道區段"
    hm = None
    if not (col or collab_info(srts, c, src))["on"]:
        if host: hm = find_member(host) or new_member(host)
        else: hm, host_how, _ = host_member(srts, src)
        host = hm["name"] if hm else ""
    allt = active_terms(tm + [dict(src=a, dst=b, note="") for a, b in load_glossary()], chan)
    terms = merge_terms(gsec["terms"], allt) if gsec else allt
    if gsec: game = gsec["name"]
    log(f"直播類型:{SUM_TYPES[typ]}" + (f"「{game}」" if game else "") + f"({how})"
        + (f",遊戲名詞 {len(gsec['terms'])} 條" if gsec else ",還沒有這個遊戲的遊戲名詞" if typ == "game" and game else ""))
    col = col or collab_info(srts, c, src)
    if col["on"]:  # 多人連動:沒有單一主播,改用成員名單
        log("成員:" + ("、".join(m["name"] for m in col["members"]) or "(不知道名字)"))
        host = ""
    oth = mentioned(segs, hm) if hm else []
    if host: log(f"主播:{host}({host_how})" + (";提到的人:" + "、".join(m["name"] for m in oth) if oth else ""))
    elif not col["on"]: log("還不知道主播是誰(標題與音檔標籤都看不出來),可以在整理視窗按「主播與人名...」確認")
    return dict(collab=col if col["on"] else None, type=typ, game=game, how=how, title=title, terms=terms, game_known=bool(gsec), host=host,
                aliases=member_words(hm) if hm else host_aliases(host), host_m=hm, others=oth, setlist=load_setlist(srts[0]))


# 寫作要求(所有提示詞都會加上,自訂提示詞也一樣):人稱統一、細節寫實際名稱、提煉想法與價值觀
SUM_STYLE_BASE = ("- 人稱統一:主播全篇用同一個稱呼({host}),不要混用「我、她、他、本人、主播」,也不要用第一人稱寫;"
                  "觀眾一律稱「聊天室」或「觀眾」;提到其他人時用名字。\n"
                  "- 主播身分:{anchor}聊天室或主播提到的 AI 工具、軟體、服務、商品、作品角色與其他人,要和主播本人分開,"
                  "不可把主播寫成工具或別人,也不可把別人的事寫成主播的事。\n"
                  "- 細節寫實際名稱:遊戲、歌曲、食物、商品、地點、人名等,寫出字幕裡的實際名稱,不要寫成「某款遊戲」「一些食物」「某樣東西」之類的泛稱;"
                  "不要把一個東西寫成別的品項(例如把拉麵寫成麵包),字幕聽不清楚的名稱照字幕原文寫並加上(?),"
                  "沒把握是什麼就寫「名稱聽不清楚」,不要自己猜。")
SUM_STYLE = {
    "map": "- 除了發生了什麼事,也寫出主播在這段表達的想法、感受、價值觀與背後的考量(為什麼這樣想、為什麼這樣做、在意的是什麼),"
           "有說出理由的要寫出理由。",
    "overview": "- 摘要裡要包含主播在這場直播透露的想法、價值觀與背後的考量,不只是客觀事件。\n"
                "- 摘要與重點一定要涵蓋這場情緒起伏最大的事件(突發狀況、驚嚇、崩潰、大笑、帳號或設備問題等)和花最多時間的話題,"
                "不要只挑小事;具體的金額、數量、日期、作品 / 活動 / 商品名稱要保留,不要抽象成「討論了周邊與活動」。",
    "themes": "- observations 裡一定要有一項 label 為「想法與價值觀」:提煉主播在這場直播反覆出現的想法、價值觀、做決定的考量與心態"
              "(要有內容依據,不要憑空推測個性)。\n"
              "- 具體的金額、數量、日期、作品 / 活動 / 商品名稱要保留,不要抽象化。\n"
              "- events:突發事件與情緒高點(帳號安全、詐騙、設備或直播軟體故障、驚嚇、崩潰、大笑等情緒起伏大的事),寫時間、經過與主播的反應。\n"
              "- daily:生活趣事(飲食、身體狀況、家裡、購物、出門等展現個性與生活感的瑣事),保留具體的數字與名稱。\n"
              "- events、daily 只寫內容時間軸裡真的有的事,沒有就空陣列,不要編造。",
    "condense": "- 主播的想法、價值觀與背後的考量要保留下來;突發事件、具體金額、數量與作品 / 活動名稱也要保留。"}


SUM_STYLE_MULTI = ("- 這是{n}一起的多人直播,沒有單一的主播。內容、標題都寫出是哪一位做的、說的,一律用本名;不要用「主播」稱呼任何人,也不要用第一人稱寫;"
                   "觀眾一律稱「聊天室」或「觀眾」。\n{table}"
                   "- 字幕行首有「名字:」的,就是那個人說的話,句子裡的「私」「自分」指他自己。行首沒有名字表示不確定是誰說的:"
                   "內容重要時寫「有人」或「成員們」,不要猜是誰。\n"
                   "- 話裡叫到或談到某個人的名字時,說話的多半是別人(用自己名字自稱的除外);不要把被談到的人寫成說話的人。\n"
                   "- 送禮、邀請、稱讚、提問等有對象的事,要分清楚是誰對誰做的;字幕看不出方向時就不要寫是誰。\n"
                   "- 對照表裡沒有的名字是其他人,照字幕的寫法寫,不要歸給成員。\n")


def sum_style_multi(kind, members, more=False):
    rows = "".join(f"  - {m['name']}:字幕裡的{'、'.join('「' + w + '」' for w in member_words(m) if w != m['name'])}都是他\n" for m in members)
    s = SUM_STYLE_MULTI.replace("{n}", ("、".join(m["name"] for m in members) + ("和其他成員(名單還沒確認)" if more else "")) if members else "好幾位成員").replace(
        "{table}", "- 成員與稱呼對照(同一個人,不要寫成好幾個人):\n" + rows if rows else "")
    return "寫作要求:\n" + s + SUM_STYLE_BASE.split("\n")[-1] + "\n" + SUM_STYLE.get(kind, "")


NAME_NOTE = ("- 人名照字幕的寫法寫,不要在名字後面加括號猜本名或別名,也不要翻譯人名。\n"
             "- 主播念出來的留言、超級留言、棉花糖是觀眾的事(例如觀眾的家人、工作、生病、會員月數),要寫明是觀眾說的,不要寫成主播的經歷。\n")


def sum_style(kind, host="", aliases=None, others=()):
    al = [a for a in (aliases or [host]) if a]
    anchor = (f"主播是「{host}」;字幕裡出現{'、'.join('「' + a + '」' for a in al)}都是主播本人"
              "(VTuber 常用自己的名字自稱,例如「" + al[-1] + "は~」= 主播自己),不要寫成另一個人;"
              f"不可以寫出「{host}和{host}見面」「被{host}邀請」這種自己對自己的句子,對方是誰看不出來就寫「對方」。") if host else \
        "VTuber 常用自己的名字自稱,字幕裡主播的名字通常就是主播本人,不要寫成另一個人。"
    ot = "".join(f"- 字幕裡的{'、'.join('「' + w + '」' for w in member_words(m) if w != m['name'])}是「{m['name']}」。\n" for m in others)
    return "寫作要求:\n" + ot + NAME_NOTE + SUM_STYLE_BASE.replace("{host}", f"用「{host}」" if host else "知道名字就用名字,不知道就用「主播」") \
        .replace("{anchor}", anchor) + "\n" + SUM_STYLE.get(kind, "")


def sum_type_note(typ, game=""):
    n = TYPE_NOTES.get(typ or "", "")
    return n.replace("{game}", f"「{game}」" if game else "")


_HL = {"type": "array", "items": {"type": "object", "required": ["time", "title", "text"], "properties": {
    "time": {"type": "string"}, "title": {"type": "string"}, "text": {"type": "string"}}}}
SUM_SCHEMA_THEMES_EX = {"type": "object", "required": ["themes", "observations", "events", "daily"], "properties": dict(
    SUM_SCHEMA["themes"]["properties"], events=_HL, daily=_HL)}
SUM_FORMAT_THEMES_EX = SUM_FORMAT["themes"].rstrip("}") + ',"events":[{"time":"1:42:17","title":"…","text":"…"}],"daily":[{"time":"2:05:32","title":"…","text":"…"}]}'


# ---- 匯入歌單(字幕旁的「名稱.setlist.txt」):使用者確認過的曲名與時間,整理直接採用,不讓 AI 猜 ----
SETL_TS = r"(?:\d{1,2}:)?\d{1,2}:\d{2}"


def strip_reading(t):
    """「元彼女のみなさまへ(Moto kanojo no minasama e)」「嵐 (Arashi)」→ 拿掉後面的英文 / 羅馬拼音讀音(前面有日文 / 中文時)"""
    pat = r"\s*[(\uff08][\x00-\x7f\u2010-\u2015\uff5e\u301c]+[)\uff09]"
    bare = re.sub(pat, "", t).strip()
    return bare if bare and re.search(r"[^\x00-\x7f]", bare) else t.strip()  # 「神田沙也加(Kanda Sayaka) & 松たか子(…)」也都拿掉


SETL_RANGE = re.compile(rf"\[?({SETL_TS})\]?(?:\s*[-~\u301c\uff5e\u2013\u2014]\s*\[?({SETL_TS})\]?)?")


def parse_setlist(text):
    """歌單:每行一首,時間在行中任何位置都可以。支援
    「0:06:28 曲名 / 歌手」「06:28 - 10:14 曲名 - 歌手」「1. 0:06:28 曲名(歌手)」、
    YouTube 留言常見的「[00:06:28](網址) ~ [00:10:14](網址) 01| 曲名(讀音) | 歌手(讀音)」、
    Markdown 表格「| 01 | 00:06:28 - 00:10:14 | 曲名 | 歌手 | 備註 |」;回傳 [dict(start, end, title, artist)]"""
    out = []
    for ln in (text or "").splitlines():
        ln = re.sub(r"\[([^\]]*)\]\((?:https?://)?[^)\s]*\)", r"[\1]", ln)  # Markdown 連結 [文字](網址) → [文字]
        ln = re.sub(r"https?://\S+", " ", ln).replace("**", "").replace("`", "").strip()
        if not ln or ln.startswith("#") or not re.search(SETL_TS, ln): continue
        if ln.startswith("|") and ln.count("|") >= 3:  # Markdown 表格
            cells = [c.strip() for c in ln.strip("|").split("|")]
            ti = next((i for i, c in enumerate(cells) if re.match(rf"^\[?{SETL_TS}", c)), None)
            if ti is None: continue
            tm = re.findall(SETL_TS, cells[ti])
            rest = [c for c in cells[ti + 1:] if c]
            if not rest: continue
            out.append(dict(start=hms(parse_hms(tm[0])), end=hms(parse_hms(tm[1])) if len(tm) > 1 else "",
                            title=strip_reading(rest[0]), artist=strip_reading(rest[1]) if len(rest) > 1 else ""))
            continue
        m = SETL_RANGE.search(ln)
        start, end = m.group(1), m.group(2)
        num = lambda t: re.sub(r"^(?:[\s\-:\uff1a.|\u266a\u266b\u2605\u2606\u25cf\u25cb\u30fb#]|No\.?\s*)*"
                               r"(?:\d{1,3}(?:\s*[.)\]\uff0e|:\uff1a\u3001]|\s+|$))?", "", t.strip(), flags=re.I).strip(" -:\uff1a|")
        pre, suf = num(ln[:m.start()]), num(ln[m.end():])  # 時間前面 / 後面的文字(去掉編號與符號)
        body = f"{pre} / {suf}" if pre and suf else pre or suf
        if not body: continue
        mm = (re.match(r"^(.+?)\s*(?:\s*[|\uff5c]\s*|\s/\s|\s-\s|\s\u2013\s|\uff0f|\s\u3000*by\s)\s*(.+)$", body)
              or re.match(r"^([^/]+?)/([^/]+)$", body))
        if mm:
            title, artist = strip_reading(mm.group(1)), strip_reading(mm.group(2).strip(" |"))
        else:  # 「曲名(歌手)」:沒有其他分隔時,括號裡是歌手
            m2 = re.match(r"^(.+?)\s*[(\uff08]([^()\uff08\uff09]+)[)\uff09]\s*$", body)
            title, artist = (m2.group(1), m2.group(2)) if m2 else (body, "")
        title = re.sub(r"^[\u300a\u300c\u300e\u3010]|[\u300b\u300d\u300f\u3011]$", "", title.strip())
        out.append(dict(start=hms(parse_hms(start)), end=hms(parse_hms(end)) if end else "", title=title, artist=artist.strip()))
    return sorted(out, key=lambda x: parse_hms(x["start"]))


def video_id_of(srt, src=None):
    """這個字幕對應的 YouTube 影片 ID:.info.json 的 id,或檔名裡的 11 字元 ID"""
    for p in [x for x in (srt, src) if x]:
        b = sub_base(p) if p.lower().endswith((".srt", ".txt", ".json")) else os.path.splitext(p)[0]
        for ij in (b + ".info.json", os.path.splitext(b)[0] + ".info.json"):
            try:
                j = json.load(open(ij, encoding="utf-8"))
                if re.fullmatch(r"[\w-]{11}", str(j.get("id") or "")): return j["id"]
            except (OSError, ValueError):
                pass
        m = re.search(r"(?:^|[-_ \[(])([\w-]{11})(?:[\])]|$)", os.path.basename(b))
        if m and re.search(r"[A-Za-z]", m.group(1)) and re.search(r"\d|[-_]", m.group(1)): return m.group(1)
    return tags_of([srt] if srt else [], src).get("id", "")


def setlist_candidates(info, min_songs=3):
    """yt-dlp 的影片資訊(含留言)→ 看起來像歌單的概要欄 / 留言(依首數、讚數排序)"""
    out = []
    if info.get("description"):
        st = parse_setlist(info["description"])
        if len(st) >= min_songs: out.append(dict(src="概要欄", text=info["description"], songs=st, likes=10 ** 9))
    for c in info.get("comments") or []:
        st = parse_setlist(c.get("text") or "")
        if len(st) >= min_songs:
            out.append(dict(src=f"留言:{c.get('author') or ''}(讚 {c.get('like_count') or 0})", text=c["text"], songs=st,
                            likes=int(c.get("like_count") or 0)))
    return sorted(out, key=lambda x: (-len(x["songs"]), -x["likes"]))[:10]


def fetch_setlist_candidates(vid, dl_set=None, timeout=240):
    """用 yt-dlp 抓影片的概要欄與留言(不下載影片),找出歌單候選"""
    base = ytdlp_cmd(dl_set)
    if not base: raise RuntimeError("找不到 yt-dlp(請按主視窗的「安裝 / 修復環境」)")
    cmd = base + ["-J", "--skip-download", "--no-warnings", "--encoding", "utf-8", "--write-comments",
                  "--extractor-args", "youtube:max_comments=400,400,0,0;comment_sort=top"] + cookie_args(dl_set) \
        + [f"https://www.youtube.com/watch?v={vid}"]
    r = subprocess.run(cmd, capture_output=True, timeout=timeout, env=ytdlp_env(dl_set), creationflags=NOWIN)
    if r.returncode != 0:
        err = (r.stderr or b"").decode("utf-8", "replace").strip().splitlines()
        raise RuntimeError("yt-dlp 失敗:" + (err[-1] if err else f"結束碼 {r.returncode}"))
    return setlist_candidates(json.loads(r.stdout.decode("utf-8", "replace")))


def fetch_profile(vid, dl_set=None, log=print, n=100, timeout=120):
    """用 yt-dlp 查這部影片的概要欄,以及頻道簡介與近期影片標題(只送出影片 / 頻道網址);回傳 dict(channel, url, desc, titles)"""
    base = ytdlp_cmd(dl_set)
    if not base: raise RuntimeError("找不到 yt-dlp(請按主視窗的「安裝 / 修復環境」)")

    def ask(*a):
        r = subprocess.run(base + ["-J", "--skip-download", "--no-warnings", "--encoding", "utf-8", *a[:-1]] + cookie_args(dl_set) + [a[-1]],
                           capture_output=True, timeout=timeout, env=ytdlp_env(dl_set), creationflags=NOWIN)
        if r.returncode != 0:
            e = (r.stderr or b"").decode("utf-8", "replace").strip().splitlines()
            raise RuntimeError(e[-1] if e else f"結束碼 {r.returncode}")
        return json.loads(r.stdout.decode("utf-8", "replace"))
    out, err = dict(channel="", url="", desc="", titles=[]), ""
    log("查影片資料...")
    w = f"https://www.youtube.com/watch?v={vid}"
    try:
        j = ask(w)
        out.update(channel=j.get("channel") or j.get("uploader") or "", url=j.get("channel_url") or j.get("uploader_url") or "", desc=j.get("description") or "")
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as e:  # 會員限定、已刪除:至少問出是哪個頻道
        err = str(e)
        try:
            j = http_json("https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(w, safe=""), timeout=15)
            out.update(channel=j.get("author_name") or "", url=j.get("author_url") or "")
        except Exception: pass
    if not re.match(r"https://(?:www\.)?youtube\.com/", out["url"]): raise RuntimeError(err or "查不到這部影片的頻道")
    for tab in ("streams", "videos"):
        log(f"查頻道的近期影片標題({'直播' if tab == 'streams' else '影片'})...")
        try:
            j = ask("--flat-playlist", "--playlist-end", str(n), out["url"].rstrip("/") + "/" + tab)
        except (RuntimeError, OSError, ValueError, subprocess.SubprocessError): continue
        out["titles"] += [x["title"] for x in j.get("entries") or [] if isinstance(x, dict) and x.get("title")]
        if j.get("description") and j["description"] not in out["desc"]: out["desc"] += "\n" + j["description"]
    return out


def profile_match(word, kana, prof):
    """字幕裡的稱呼(天理,讀音テンリ)→ 頻道資料裡的完整名字(巫てんり)與出處;找不到回傳 ("", "")"""
    cnt = {}
    for t in (prof.get("titles") or []) + [prof.get("desc") or ""]:
        for p in re.split(r"[^\w\u30fb]|_", t):
            for x in {p, *re.split(r"(?:コラボ|さん|ちゃん|くん|様|先輩|ちゃんねる|チャンネル)", p)}:
                if not 2 <= len(x) <= 14 or GENERIC_PART.search(x): continue
                if word in x or len(kana) >= 3 and to_kata(x).endswith(kana):
                    c = cnt.setdefault(x, [0, t]); c[0] += 1
    if not cnt: return "", ""
    x = max(cnt, key=lambda k: (cnt[k][0], len(k)))
    return x, cnt[x][1][:80]


def host_cands(segs, host, prof=None, log=print):
    """確認主播與人名用:[dict(w, n, ex, at, who, why)]。who = "主播" / 其他人的本名 / 空白(不知道)"""
    prof, ms = prof or {}, load_members()
    texts = [flat(s["text"]) for s in segs]
    rd = readings(texts, log) or [[] for _ in texts]
    cnt, common = {}, set()  # 詞 → [次數, 例句, 段落, 讀音, 後面有沒有さん / ちゃん]
    for i, (t, tk) in enumerate(zip(texts, rd)):
        ws = {}
        common |= {x[0] for x in tk if x[1] and x[3] != "固有名詞"}  # 店長、先輩 這類一般名詞
        for x in tk:
            if x[3] == "固有名詞" and len(x[0]) >= 2: ws[x[0]] = x[1] or (to_kata(x[0]) if not re.search(r"[\u3400-\u9fff]", x[0]) else "")
        for w in KATA_RE.findall(t): ws.setdefault(w, w)
        hon = {m.group(1) for m in NAME_CAND_RE.finditer(t)}
        for w in hon:
            j = "".join(x[1] or to_kata(x[0]) for x in tk if x[0] in w) if tk else ""
            ws.setdefault(w, j if j and not re.search(r"[\u3400-\u9fff]", j) else to_kata(w) if not re.search(r"[\u3400-\u9fff]", w) else "")
        for m in re.finditer(r"[\u3041-\u3096]{2,6}", t):  # 平假名的主播名字常黏在句子裡
            for k in {to_kata(name_core(x)) for x in member_words(host)} if host else ():
                g = to_kata(m.group(0))
                for a in range(len(g) - len(k) + 1):
                    y = g[a:a + len(k)]
                    if len(k) >= 3 and y != k and sum(p == q for p, q in zip(y, k)) == len(k) - 1 and y[-1] == k[-1]: ws.setdefault(m.group(0)[a:a + len(k)], y)
        for w, k in ws.items():
            c = cnt.setdefault(w, [0, t, i, k, 0]); c[0] += 1; c[4] += w in hon
            if len(t) > len(c[1]) and len(t) <= 40: c[1], c[2] = t, i
    hk = {to_kata(name_core(x)) for x in member_words(host) if not re.search(r"[\u3400-\u9fffA-Za-z]", name_core(x))} if host else set()
    have = {gnorm(w) for w in member_words(host)} if host else set()
    out = []
    for w, (n, ex, i, k, hon) in cnt.items():
        if gnorm(w) in have or to_kata(w) in hk: continue
        sim = max((difflib.SequenceMatcher(None, k, h, autojunk=False).ratio() for h in hk if h), default=0) if k else 0
        if any(len(k) == len(h) >= 3 and sum(p != q for p, q in zip(k, h)) == 1 for h in hk): sim = max(sim, 0.8)  # ユシカ / ヨシカ:只差一個音
        row = dict(w=w, n=n, ex=ex[:60], at=i, who="", why="")
        m = next((m for m in ms if (not host or m["name"] != host["name"]) and gnorm(w) in map(gnorm, member_words(m))), None)
        if m: row.update(who=m["name"], why="成員表")
        elif sim >= 0.8: row.update(who="主播", why=f"讀音很像({k})")
        elif sim >= 0.57 and (n >= 2 or hon): row.update(why=f"讀音有點像主播({k}),請聽聽看")
        elif hon >= 2 or hon and n >= 3:
            p, at = profile_match(w, k, prof)
            if p: row.update(who=p, why="頻道標題:" + at)
            elif w in common: continue
        else: continue
        out.append(row)
    rank = lambda x: (0 if x["who"] == "主播" else 1 if x["why"].startswith("讀音有點") else 2 if x["who"] else 3, -x["n"])
    return sorted(out, key=rank)[:60]


def setlist_lines(st):
    return "\n".join(f"{x['start']}" + (f" - {x['end']}" if x.get("end") else "") + f" {x['title'] or '曲名不明'}"
                     + (f" / {x['artist']}" if x.get("artist") else "") for x in st)


def setlist_path(srt):
    return sub_base(srt) + ".setlist.txt"


def load_setlist(srt):
    try: return parse_setlist(open(setlist_path(srt), encoding="utf-8-sig").read())
    except OSError: return []


def known_setlist(known, timeline, end_sec):
    """匯入的歌單 → 整理結果的歌單:沒有結束時間的,到下一首開始為止(最多 5 分 30 秒)"""
    out = []
    for i, x in enumerate(known):
        a = parse_hms(x["start"])
        nxt = parse_hms(known[i + 1]["start"]) if i + 1 < len(known) else end_sec
        e = parse_hms(x["end"]) if x.get("end") else min(nxt, a + 330)
        out.append(dict(start=hms(a), end=hms(min(max(e, a + 1), end_sec)), title=x["title"], artist=x.get("artist", "")))
    return out


def build_setlist(maps, ranges, timeline, end_sec):
    """各段回報的歌接成歌單:時間夾在該段範圍內、跨段的同一首合併、沒有結束時間就到下一首(或下一個段落)"""
    out = []
    for m, (a, b) in zip(maps, ranges):
        for x in m.get("songs") or []:
            if not isinstance(x, dict) or not str(x.get("title") or "").strip(): continue
            st = parse_hms(x.get("start", "")) if re.search(r"\d", str(x.get("start", ""))) else a
            st = min(b, max(a, st))
            en = parse_hms(x.get("end", "")) if re.search(r"\d", str(x.get("end", ""))) else 0
            out.append(dict(t=st, e=en if en > st else 0, title=str(x["title"]).strip(), artist=str(x.get("artist") or "").strip()))
    out.sort(key=lambda x: x["t"])
    songs = []
    for x in out:
        if songs and title_similar(songs[-1]["title"], x["title"]) >= 0.8 and x["t"] - (songs[-1]["e"] or songs[-1]["t"]) < 120:
            songs[-1]["e"] = max(songs[-1]["e"], x["e"]); songs[-1]["artist"] = songs[-1]["artist"] or x["artist"]; continue
        songs.append(dict(x))
    starts = sorted(parse_hms(t["start"]) for t in timeline)
    for i, x in enumerate(songs):
        nxt = songs[i + 1]["t"] if i + 1 < len(songs) else end_sec
        if not x["e"]: x["e"] = min([s for s in starts if s > x["t"] + 30] + [nxt, x["t"] + 420])
        x["e"] = min(x["e"], nxt, end_sec)
    return [dict(start=hms(x["t"]), end=hms(x["e"]), title=x["title"], artist=x["artist"]) for x in songs]


UNCLEAR_RE = re.compile(r"([^\s\"\u3001,\uff0c\u3002:\uff1a;\uff1b!\uff01?\uff1f()\uff08\uff09\u300c\u300d\u300e\u300f\u3010\u3011\[\]/|]{1,24})[(\uff08][?\uff1f][)\uff09]")
TODO_KIND = {"host": "主播", "fix": "AI 校正建議", "member": "成員名單", "voice": "聲音樣本", "setlist": "歌單", "song": "歌曲", "game": "遊戲名詞", "unclear": "聽不清楚的名稱"}


def song_unknown(title):
    t = re.sub(r"[\s()\uff08\uff09?\uff1f♪]", "", str(title or ""))
    return not t or t in ("曲名不明", "不明", "未知", "unknown") or bool(re.search(r"[(\uff08][?\uff1f][)\uff09]", str(title or "")))


def summary_unclear(r):
    """整理結果裡標了 (?) 的名稱(依寫作要求,聽不清楚的名稱照字幕原文寫並加上 (?))"""
    txt = json.dumps({k: r.get(k) for k in ("overview", "keypoints", "timeline", "themes", "observations")}, ensure_ascii=False)
    out = []
    for m in UNCLEAR_RE.finditer(txt):
        w = m.group(1).strip()
        if w and w not in out: out.append(w)
    return out


def summary_todos(r, c, dict_path, srt=None, src=None):
    """待補清單:多人連動的成員與聲音樣本、還沒確認的歌單、歌詞資料夾沒有的歌、還沒有遊戲名詞的遊戲、聽不清楚的名稱"""
    items = collab_todos(srt, c, src or find_media(srt)) if srt else []
    if srt and r and not collab_info([srt], c, src or find_media(srt))["on"]:
        m, _, ask = host_member([srt], src or find_media(srt), r.get("host_set") or "")
        if ask: items.append(dict(kind="host", text=(f"主播目前寫成「{m['name']}」(依頻道名稱),還沒確認" if m else "還不知道主播是誰") + ":確認後按「重新整理」"))
    n = len(load_json(aifix_path(srt), {}).get("items") or []) if srt else 0
    if n: items.append(dict(kind="fix", text=f"AI 校正有 {n} 條建議還沒確認:可以邊聽邊決定要不要採用"))
    if srt and r.get("setlist") and not r.get("setlist_import") and not os.path.exists(setlist_path(srt)):
        items.append(dict(kind="setlist", text=f"歌單是 AI 判斷的({len(r['setlist'])} 首),還沒確認:曲名、原唱、開始 / 結束時間"
                                               "可以一次修改,或從留言 / 概要欄找"))
    for i, x in enumerate(r.get("setlist") or []):
        unk = song_unknown(x["title"])
        miss = (["曲名"] if unk else []) + ([] if x.get("artist") else ["原唱"]) \
            + (["歌詞"] if unk or not lyrics_file(lyrics_dir(c), x["title"], x.get("artist", "")) else [])
        if miss:
            items.append(dict(kind="song", idx=i, text=f"{x['start']}~{x['end']} {x['title'] or '(曲名不明)'}"
                              + (f" / {x['artist']}" if x.get("artist") else "") + f":缺{'、'.join(miss)}"))
    if r.get("type") == "game" and r.get("game") and not game_by_name(load_games(dict_path), r["game"]):
        items.append(dict(kind="game", text=f"「{r['game']}」還沒有遊戲名詞(角色、地名等的正確寫法與譯名)"))
    for w in summary_unclear(r):
        items.append(dict(kind="unclear", word=w, text=f"{w}(?)"))
    return items


def setlist_text(setlist):
    return "\n".join(f"{yt_time(parse_hms(x['start']))} {x['title']}" + (f" / {x['artist']}" if x.get("artist") else "")
                     for x in setlist)


# ---- 遊戲名詞候選(選用步驟:AI 掃字幕,列出這款遊戲的專有名詞與常用譯名,確認後存進遊戲名詞檔) ----
GAME_SCAN_SCHEMA = {"type": "object", "required": ["items"], "properties": {"items": {"type": "array", "items": {
    "type": "object", "required": ["src", "tr"], "properties": {
        "src": {"type": "string"}, "tr": {"type": "string"}, "type": {"type": "string"},
        "heard": {"type": "array", "items": {"type": "string"}}}}}}}


def game_scan(ai, segs, game, have, tl="zh-TW", log=print):
    """回傳 [dict(src, tr, type, heard=[字幕裡聽錯的寫法], n)]:字幕裡真的出現(正確或聽錯的寫法)的才列"""
    tln = TL_NAME.get(tl, tl)
    lines = [flat(s["text"]) for s in segs if flat(s["text"]).strip()]
    limit = ai.prompt_budget(1500, max(1500, int(ai.c.get("chunk") or 1500) * 3))
    chunks = [ls for _, ls in chunk_lines(lines, limit, 100000)]
    sys_ = (f"你是遊戲名詞助手。下面是「{game}」遊戲實況的語音辨識字幕(可能有同音字、名詞聽錯)。\n"
            "列出字幕裡出現的這款遊戲的專有名詞:角色、敵人、地名、道具、技能、系統用語等。\n"
            "- src:正確的原文寫法(遊戲裡的官方寫法)\n"
            f"- tr:常用的{tln}譯名(官方譯名優先;沒有就用玩家常用的譯法)\n"
            "- type:角色 / 地名 / 道具 / 技能 / 用語 / 其他\n"
            "- heard:字幕裡出現、跟 src 不同的聽錯寫法(沒有就空陣列)\n"
            "只列字幕裡真的有出現的、確定屬於這款遊戲的名詞;一般日常用語、主播或聊天室的名字不要列;不確定的不要列。\n"
            '只輸出 JSON:{"items":[{"src":"…","tr":"…","type":"角色","heard":[]}]}')
    found = {}
    for i, ch in enumerate(chunks, 1):
        log(f"找遊戲名詞 {i} / {len(chunks)}...")
        o = ai.chat_json(sys_, "\n".join(ch), lambda o: isinstance(o.get("items"), list), temperature=0.2,
                         max_tokens=1500, schema=GAME_SCAN_SCHEMA)
        for x in o.get("items") or []:
            if not isinstance(x, dict): continue
            a, b = str(x.get("src") or "").strip(), str(x.get("tr") or "").strip()
            if not a or not b: continue
            e = found.setdefault(a, dict(src=a, tr=b, type=str(x.get("type") or ""), heard=[]))
            for h in x.get("heard") or []:
                h = str(h).strip()
                if h and h != a and h not in e["heard"]: e["heard"].append(h)
    text = gnorm("\n".join(lines))
    have = {gnorm(t["src"]) for t in have}
    out = []
    for e in found.values():
        e["heard"] = [h for h in e["heard"] if len(h) >= 2 and gnorm(h) in text]
        e["n"] = text.count(gnorm(e["src"])) + sum(text.count(gnorm(h)) for h in e["heard"])
        if e["n"] and gnorm(e["src"]) not in have: out.append(e)
    return sorted(out, key=lambda e: -e["n"])


# ---- 歌詞補回字幕:歌詞資料夾(歌手 - 歌名.txt / .lrc / .srt / .vtt / .ass)找歌詞,逐句對齊到唱的時間 ----
def lyrics_dir(c):
    return (c.get("lyrics_dir") or "").strip() or os.path.join(APP_DIR, "lyrics")


def lyrics_norm(s):
    # 比對用:NFKC、小寫、片假名轉平假名、去掉空白與標點
    s = unicodedata.normalize("NFKC", str(s or "")).lower()
    s = "".join(chr(ord(ch) - 0x60) if "\u30a1" <= ch <= "\u30f6" else ch for ch in s)
    return "".join(ch for ch in s if not ch.isspace() and unicodedata.category(ch)[0] not in "PS")


LYRICS_EXT = (".txt", ".lrc", ".srt", ".vtt", ".ass", ".ssa")
_JA = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
_KANA = re.compile(r"[\u3040-\u30ff]")


def _pick_original(group, first=False):
    """同一時間有好幾行(原文 + 羅馬拼音 / 中文翻譯)時只留原文:有假名的行優先(中文翻譯沒有假名);
    都沒有假名時(英文、中文歌),first=True(.lrc 同一時間標記的多行,慣例是原文在前)只留第一行,否則全部留"""
    if len(group) <= 1: return group
    keep = [t for t in group if _KANA.search(t)]
    if keep: return keep
    return group[:1] if first else group


def lyrics_lines(text):
    """歌詞檔 → 每行一句(只取文字,時間不用:原曲的時間跟直播裡唱的不一樣,對齊靠比對文字)。
    支援 .txt、.lrc(時間標記、[ar:] 標頭)、.srt / .vtt(時間軸、編號)、.ass / .ssa(只取 Dialogue,
    去掉 {\\...} 特效標記);雙語或附羅馬拼音的檔案,同一時間只留原文那一行"""
    text = (text or "").replace("\r\n", "\n").lstrip("\ufeff")
    out = []
    if re.search(r"^\[Events\]", text, re.M | re.I) or re.search(r"^Dialogue:", text, re.M):  # .ass / .ssa
        fmt, rows = None, []
        for ln in text.splitlines():
            if ln.lower().startswith("format:") and fmt is None and rows == [] and "text" in ln.lower():
                fmt = [x.strip().lower() for x in ln.split(":", 1)[1].split(",")]
            if not ln.startswith("Dialogue:"): continue
            parts = ln.split(":", 1)[1].split(",", (len(fmt) - 1) if fmt else 9)
            f = dict(zip(fmt or ["layer", "start", "end", "style", "name", "marginl", "marginr", "marginv", "effect", "text"], parts))
            t = re.sub(r"\{[^}]*\}", "", f.get("text", "")).replace("\\N", "\n").replace("\\n", "\n").replace("\\h", " ")
            rows.append((f.get("start", "").strip(), f.get("style", "").strip(), [x.strip() for x in t.split("\n") if x.strip()]))
        styles = {}
        for _, st, ls in rows: styles.setdefault(st, []).extend(ls)
        if len(styles) > 1:  # 原文、羅馬拼音、翻譯分成不同樣式時:用假名最多的樣式
            keep = max(styles, key=lambda k: (sum(len(_KANA.findall(x)) for x in styles[k]),
                                              sum(len(_JA.findall(x)) for x in styles[k]), len(styles[k])))
            rows = [r for r in rows if r[1] == keep]
        by_time, order = {}, []
        for st, _, ls in rows:  # 同一時間有好幾則(原文 + 翻譯)時只留原文那則;一則裡的換行(\N)都保留
            if st not in by_time: by_time[st] = []; order.append(st)
            by_time[st].append(ls)
        for st in order:
            g = by_time[st]
            if len(g) > 1:
                joined = _pick_original(["\n".join(x) for x in g], first=True)
                g = [x.split("\n") for x in joined]
            for ls in g: out += ls
        return out
    if re.search(r"-->", text):  # .srt / .vtt
        for blk in re.split(r"\n\s*\n", text):
            ls = [l.strip() for l in blk.split("\n")]
            i = next((k for k, l in enumerate(ls) if "-->" in l), None)
            if i is None: continue
            body = [re.sub(r"<[^>]+>|\{[^}]*\}", "", l).strip() for l in ls[i + 1:]]
            out += _pick_original([l for l in body if l])
        return out
    by_time, order = {}, []  # .lrc / .txt
    for ln in text.splitlines():
        tags = re.findall(r"\[(\d+:\d+(?:[.:]\d+)?)\]", ln)
        body = re.sub(r"\[\d+:\d+(?:[.:]\d+)?\]|<\d+:\d+(?:[.:]\d+)?>", "", ln).strip()
        if not body or re.fullmatch(r"\[[a-z]+:.*\]", body, re.I): continue
        key = tags[0] if tags else f"#{len(order)}"
        if key not in by_time: by_time[key] = []; order.append(key)
        by_time[key].append(body)
    for k in order: out += _pick_original(by_time[k], first=not k.startswith("#"))
    return out


def read_lyrics_file(path):
    raw = open(path, "rb").read()
    for enc in (("utf-16",) if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else ()) + ("utf-8-sig", "cp932", "cp950"):
        try: return lyrics_lines(raw.decode(enc))
        except UnicodeDecodeError: continue
    return lyrics_lines(raw.decode("utf-8", "replace"))


def lyrics_file(folder, title, artist=""):
    """在歌詞資料夾找這首歌。檔名是「歌手 - 歌名.txt」(也接受舊的「歌名 - 歌手.txt」與只有「歌名.txt」,.lrc 也可以):
    - 有原唱時:歌手與歌名都符合的優先,其次只有歌名的檔案;別的歌手唱的同名歌不用
    - 沒有原唱時:只找到一個同名的才用(同名不同歌手有好幾個時不猜)"""
    t, a = lyrics_norm(title), lyrics_norm(artist)
    if not t or not os.path.isdir(folder): return None
    same = lambda x, y: bool(x and y) and (x == y or (min(len(x), len(y)) >= 2 and (x in y or y in x)))
    exact, title_only, other, near = [], [], [], []
    for f in sorted(os.listdir(folder)):
        if not f.lower().endswith(LYRICS_EXT): continue
        stem = os.path.splitext(f)[0]
        parts = [lyrics_norm(x) for x in re.split(r"\s+[-\u2013\uff0d]\s+", stem, 1)]
        path = os.path.join(folder, f)
        if len(parts) == 2:
            p1, p2 = parts
            if t in (p1, p2):
                who = p1 if p2 == t else p2  # 另一邊是歌手
                (exact if a and same(a, who) else other).append(path)
        elif parts[0] == t:
            title_only.append(path)
        elif len(t) >= 3 and len(parts[0]) >= 3 and (t in parts[0] or parts[0] in t):
            near.append(path)
    if exact: return exact[0]
    if title_only: return title_only[0]
    if a: return None
    if len(other) == 1: return other[0]
    return near[0] if not other and near else None


def lyrics_save_name(title, artist=""):
    # 「歌手 - 歌名」:同名不同歌手的歌分得開;檔名不能用的字元(/ : * ? 等)換成 _
    n = (f"{artist} - " if artist else "") + title
    return re.sub(r'[\\/:*?"<>|]', "_", n).strip(" .") or "lyrics"


def lyric_sim(a, b):
    a, b = lyrics_norm(a), lyrics_norm(b)
    if not a or not b: return 0.0
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def align_lyrics(texts, lines, max_k=3):
    """字幕(唱歌時段的每一段)與歌詞逐句對齊(依順序,動態規劃):每段字幕對到連續 1~3 行歌詞,
    也可以不對(聊天、雜音)或跳過歌詞(沒唱 / 沒辨識到)。回傳 [(段落 index, [歌詞行 index], 相似度)]"""
    n, m = len(texts), len(lines)
    NEG = -1e9
    dp = [[NEG] * (m + 1) for _ in range(n + 1)]
    bk = [[None] * (m + 1) for _ in range(n + 1)]
    dp[0][0] = 0.0
    sims = {}
    for i in range(n + 1):
        for j in range(m + 1):
            v = dp[i][j]
            if v <= NEG / 2: continue
            if i < n and v - 0.1 > dp[i + 1][j]: dp[i + 1][j], bk[i + 1][j] = v - 0.1, ("seg", 0)
            if j < m and v - 0.12 > dp[i][j + 1]: dp[i][j + 1], bk[i][j + 1] = v - 0.12, ("line", 0)
            if i < n:
                for k in range(1, max_k + 1):
                    if j + k > m: break
                    key = (i, j, k)
                    if key not in sims: sims[key] = lyric_sim(texts[i], "".join(lines[j:j + k]))
                    sc = v + sims[key] * k ** 0.5 - 0.05 * (k - 1)
                    if sims[key] >= 0.15 and sc > dp[i + 1][j + k]: dp[i + 1][j + k], bk[i + 1][j + k] = sc, ("match", k)
    i, j, path = n, m, []
    while i or j:
        op, k = bk[i][j]
        if op == "seg": i -= 1
        elif op == "line": j -= 1
        else:
            path.append((i - 1, list(range(j - k, j)), sims[(i - 1, j - k, k)])); i -= 1; j -= k
    path.reverse()
    # 夾在兩個連續對到的段落之間、沒對到的 1~2 行歌詞(多半是辨識時漏掉):併到前一段
    out = []
    for x in path:
        if out:
            pi, pl, ps = out[-1]
            gap = list(range(pl[-1] + 1, x[1][0]))
            if gap and len(gap) <= 2 and x[0] == pi + 1: out[-1] = (pi, pl + gap, ps)
        out.append(x)
    return out


# ---- 重點資訊:從字幕直接列出(數字、安排、目標、喜好、語錄),每一條都要附字幕原句,程式再對照字幕核對 ----
FACT_KINDS = {"info": "重要資訊", "plan": "近期安排", "goal": "目標與願望", "like": "喜歡", "dislike": "不喜歡", "quote": "語錄"}
FACT_CAP = {"info": 12, "plan": 10, "goal": 10, "like": 12, "dislike": 8, "quote": 6}
FACT_SCHEMA = {"type": "object", "required": ["facts"], "properties": {"facts": {"type": "array", "items": {
    "type": "object", "required": ["kind", "who", "item", "text", "when", "src"], "properties": {
        "kind": {"type": "string", "enum": list(FACT_KINDS)}, "who": {"type": "string", "enum": ["host", "viewer", "other"]},
        "item": {"type": "string"}, "text": {"type": "string"}, "when": {"type": "string"}, "src": {"type": "string"}}}}}}
FACT_PROMPT = ("下面是一場直播的一段字幕(語音辨識結果,可能有錯字),每行開頭是時間。列出沒看直播的人最想查的具體資訊,最多 12 條,沒有就空陣列。\n"
               "- kind:info = 重要資訊(公告、人數、金額、排名、近況);plan = 接下來的安排(直播、活動、聯動、發售);goal = 目標、願望、想做的企劃;"
               "like / dislike = 明確說出喜歡 / 不喜歡的東西;quote = 有代表性或好笑的一句話。\n"
               "- who:這件事是誰的。host = {host}自己;viewer = 觀眾的留言、超級留言、棉花糖裡說的事;other = 其他人。"
               "念出來的留言是觀眾的事,不要當成主播的事。\n"
               "- item:名稱,15 字以內。text:{lang}寫的說明,40 字以內;quote 的 text 是那句話的{lang}翻譯。when:說出口的日期或時間(例如 1 月 3 日、明年春天),沒說就空白。\n"
               "- src:根據的字幕原句,一字不改照抄一句(不要翻譯、不要加時間)。找不到原句的不要列。\n"
               "- 還在考慮、開玩笑、說說而已的事,text 要寫明(例如「只是玩笑」「還沒決定」),不要寫成已經確定。\n"
               "- 「○歳おめでとう」「○ヶ月おめでとう」之類的祝賀多半是觀眾的會員月數,不是年齡或生日。{song}\n"
               '只輸出 JSON:{"facts":[{"kind":"goal","who":"host","item":"…","text":"…","when":"","src":"…"}]}')
KNUM = dict(zip("〇零一二三四五六七八九", (0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9)))


def num_set(t):
    """文字裡的數字(18万8888、十八萬、1,500 都換成數值);10 以下的不管"""
    t, out = unicodedata.normalize("NFKC", t or ""), set()
    t = re.sub(r"(?<=[万萬億千百])\s+(?=\d)|(?<=\d)\s+(?=[万萬億千百])", "", t)  # 18 萬 1000 → 18萬1000
    for m in re.finditer(r"[\d,.〇零一二三四五六七八九十百千万萬億亿]+", t):
        s, tot, sec, cur = m.group(0).replace(",", ""), 0.0, 0.0, None
        for x in re.findall(r"\d+(?:\.\d+)?|[^\d.]", s):
            if x[0].isdigit(): cur = float(x) if cur is None else cur * 10 ** len(x) + float(x)
            elif x in KNUM: cur = (cur or 0) * 10 + KNUM[x] if cur is not None else KNUM[x]
            elif x in "十百千": sec += (1 if cur is None else cur) * {"十": 10, "百": 100, "千": 1000}[x]; cur = None
            elif x in "万萬億亿": tot += (sec + (cur or 0) or 1) * (1e4 if x in "万萬" else 1e8); sec, cur = 0.0, None
        v = tot + sec + (cur or 0)
        if v >= 10: out.add(v)
    return out


def _bg(t):
    t = to_kata(re.sub(r"[\W_]", "", unicodedata.normalize("NFKC", t or "")))
    return {t[i:i + 2] for i in range(len(t) - 1)}


def ground(facts, lines, year=0):
    """對照字幕核對:(核對過的, 對不上的)。lines = [(開始秒數, 文字, 是不是可疑句)];時間一律用找到的那一句,不用 AI 寫的"""
    ok, bad = [], []
    bgs = [_bg(t) for _, t, _ in lines]
    inv = {}
    for i, b in enumerate(bgs):
        for g in b: inv.setdefault(g, []).append(i)
    for f in facts:
        if not isinstance(f, dict) or f.get("kind") not in FACT_KINDS: continue
        f = {k: re.sub(r"\s+", " ", str(f.get(k) or "")).strip() for k in ("kind", "who", "item", "text", "when", "src")}
        if not f["item"] and not f["text"] or f["who"] == "viewer": continue
        q, best, top = _bg(re.sub(r"^\[?[\d:]+\]?\??\s*", "", f["src"])), (0, 0, 1), 0
        for i in {i for g in q for i in inv.get(g, ())}:
            for a, b in ((i, i + 1), (i, i + 2), (i - 1, i + 1), (i - 1, i + 2)):
                if a < 0 or b > len(lines): continue
                c = len(q & set().union(*bgs[a:b])) / max(len(q), 1)
                if c - 0.05 * (b - a - 1) > top: best, top = (c, a, b), c - 0.05 * (b - a - 1)  # 一樣像時取比較短的範圍
        c, a, b = best
        if len(q) < 3 or c < 0.6:
            if f["kind"] != "quote": bad.append(dict(f, time="", why="字幕裡找不到對應的句子"))
            continue
        f.update(time=hms(lines[a][0]), src=" ".join(t for _, t, _ in lines[a:b]))
        near = num_set(" / ".join(t for _, t, _ in lines[max(0, a - 6):b + 6]))
        odd = [x for x in num_set(f["item"] + " / " + f["text"] + " / " + f["when"]) if x not in near and not (year and abs(x - year) <= 3)]
        if f["kind"] == "quote":
            if c >= 0.75 and not any(s for _, _, s in lines[a:b]): ok.append(f)
        elif odd: bad.append(dict(f, why="數字和字幕對不上"))
        elif any(s for _, _, s in lines[a:b]): bad.append(dict(f, why="那一句字幕可能聽錯"))
        else: ok.append(f)
    return ok, bad


def merge_facts(fs):
    """依種類分好,同一件事只留一條(說明比較完整的)"""
    out = {k: [] for k in FACT_KINDS}
    for f in fs:
        g = out[f["kind"]]
        hit = next((x for x in g if title_similar(x["item"], f["item"]) >= 0.8 or title_similar(x["text"], f["text"]) >= 0.85), None) if f["kind"] != "quote" \
            else next((x for x in g if title_similar(x["src"], f["src"]) >= 0.7), None)
        if hit is None: g.append(dict(f))
        elif len(f["text"]) > len(hit["text"]): hit.update(f, time=hit["time"] or f["time"])
    return out


def merge_unsure(bad, ok=()):
    """對不上字幕的資訊:去掉重複的、別段已經核對過的,最多列 12 條"""
    out = []
    bad = [f for f in bad if f["item"] and not any(title_similar(f["item"], x["item"]) >= 0.8 for x in ok)]
    for f in bad:
        if not any(title_similar(f["item"], x["item"]) >= 0.8 for x in out): out.append(f)
    return out[:12]


def pick_facts(ai, fd, log=print):
    """太多條時請 AI 挑最重要的;失敗就平均取"""
    over = {k: v for k, v in fd.items() if len(v) > FACT_CAP[k]}
    if not over: return fd
    rows = [(k, x) for k, v in over.items() for x in v][:150]
    try:
        o = ai.chat_json("下面是從一場直播列出的資訊。每一類挑出沒看直播的人最該知道的:" + "、".join(f"{FACT_KINDS[k]}最多 {FACT_CAP[k]} 條" for k in over)
                         + "。內容重複的只留一條,瑣碎、看不懂的不要。只輸出 JSON,keep 是要留下的編號:{\"keep\":[1,3]}",
                         "\n".join(f"{i}. [{FACT_KINDS[k]}] {x['item']}|{x['text']}" for i, (k, x) in enumerate(rows, 1)),
                         lambda o: isinstance(o.get("keep"), list), temperature=0.1, max_tokens=900,
                         schema={"type": "object", "required": ["keep"], "properties": {"keep": {"type": "array", "items": {"type": "integer"}}}})
        keep = {i for i in o["keep"] if isinstance(i, int)}
    except AIError:
        if ai.cancel and ai.cancel.is_set(): raise
        keep = set()
    for k, v in over.items():
        got = [x for i, (kk, x) in enumerate(rows, 1) if kk == k and i in keep][:FACT_CAP[k]]
        fd[k] = got if len(got) >= 2 else [v[int(i * len(v) / FACT_CAP[k])] for i in range(FACT_CAP[k])]
    return fd


def fact_rows(r):
    """摘要輸出用:[(區塊代號, 標題, 欄位, 列)];列的最後一欄是時間"""
    f, out = r.get("facts") or {}, []
    g = lambda k: f.get(k) or []
    tail = lambda x: x["text"] + (f"({x['when']})" if x.get("when") and x["when"] not in x["text"] else "")
    if g("info"): out.append(("info", "重點資訊", ["項目", "內容", "影片時間"], [[x["item"], tail(x), x["time"]] for x in g("info")]))
    if g("plan"): out.append(("plan", "近期安排", ["什麼時候", "項目", "內容", "影片時間"], [[x.get("when") or "沒說", x["item"], x["text"], x["time"]] for x in g("plan")]))
    lk = [["喜歡", x["item"], x["text"], x["time"]] for x in g("like")] + [["不喜歡", x["item"], x["text"], x["time"]] for x in g("dislike")]
    if lk: out.append(("like", "喜歡與不喜歡", ["", "項目", "說明", "影片時間"], lk))
    if g("goal"): out.append(("goal", "目標與願望", ["項目", "內容", "影片時間"], [[x["item"], tail(x), x["time"]] for x in g("goal")]))
    return out


def summarize(ai, segs, names, c, log=print, parts=None, ctx=None, reuse=None, labels=None):
    """整理一場直播:內容時間軸、整體摘要與重點、(完整版)主題分析與整體觀察;回傳可存成 .summary.json 的 dict
    parts:合併整理時各檔案的名稱與開始時間;labels:多人連動時每段的說話者(不確定的是空字串)"""
    tl = TL_NAME.get(c.get("sum_tl", "zh-TW"), c.get("sum_tl", "zh-TW"))
    pl = sum_plan(ai, c)
    fixes = dict((reuse or {}).get("fixes") or {})  # 待補清單補上的正確名稱:字幕裡的寫法 → 正確名稱
    orig_text = {s["start"]: flat(s["text"]) for s in segs}
    if fixes:
        def fx(t):
            for a, b in fixes.items(): t = t.replace(a, b)
            return t
        segs = [dict(s, text=fx(s["text"])) for s in segs]
    hm, oth = (ctx or {}).get("host_m"), (ctx or {}).get("others") or []
    if hm:  # 主播名字聽錯的寫法先換成正確的稱呼再交給 AI(只影響整理,不改字幕檔)
        short = name_core(hm["short"]) or hm["name"]
        segs = [dict(s) for s in segs]
        fix_heard(segs, [dict(hm, wrong={a: b or short for a, b in hm["wrong"].items()})])
    sus = suspects(segs, names)
    stopped = lambda: ai.cancel and ai.cancel.is_set()
    multi = ((ctx or {}).get("collab") or {}).get("members") if (ctx or {}).get("collab") else None
    items = [(s["start"], f"[{hms(s['start'])}]{'?' if w else ''} {n + ':' if n else ''}{flat(s['text'])}", "" if w else flat(s["text"]))
             for s, w, n in zip(segs, sus, labels or [""] * len(segs))]
    end_sec = segs[-1]["end"] if segs else 0
    # 分段(記下每段字幕的時間範圍,時間軸要用)
    groups, cur, n = [], [], 0
    for it in items:
        if cur and n + len(it[1]) > pl["chunk"]: groups.append(cur); cur, n = [], 0
        cur.append(it); n += len(it[1]) + 1
    if cur: groups.append(cur)
    rng = lambda gi: (groups[gi][0][0], groups[gi + 1][0][0] if gi + 1 < len(groups) else end_sec)
    partial = []

    ctx = ctx or {}
    typ, game = ctx.get("type") or "", ctx.get("game") or ""
    known = ctx.get("setlist") or []  # 匯入的歌單(使用者確認過的)
    song = typ == "song"

    def step(kind, text, nm, max_t, **extra):
        gl = [(t["src"], t["dst"]) for t in hit_terms(text, ctx.get("terms") or [])[:40]] if kind == "map" else []
        if kind == "map" and fixes: gl += [(a, b) for a, b in fixes.items() if b in text or a in text]
        sys_ = sum_build_prompt(kind, dict(preset=pl["preset"], detail=pl["detail"], lang=tl, names=nm, extra=pl["extra"],
                                           custom=pl["custom"], type=typ, game=game, gloss=gl, host=ctx.get("host", ""),
                                           aliases=ctx.get("aliases"), members=multi,
                                           more=(ctx.get("collab") or {}).get("more"), others=oth, **extra))
        sc = SUM_SCHEMA_SONG_MAP if kind == "map" and song else SUM_SCHEMA_THEMES_EX if kind == "themes" else SUM_SCHEMA[kind]
        return in_lang(sys_, ai.chat_json(sys_, text, SUM_CHECK[kind], temperature=0.3, max_tokens=max_t, schema=sc),
                       lambda s2: ai.chat_json(s2, text, SUM_CHECK[kind], tries=1, temperature=0.5, max_tokens=max_t, schema=sc))

    zh = c.get("sum_tl", "zh-TW").startswith("zh")
    keepn = names + [t["src"] for t in ctx.get("terms") or []] + [w for m in [*(multi or []), *([hm] if hm else []), *oth] for w in member_words(m)]

    def in_lang(sys_, o, again):
        """每一步做完就檢查語言:有整段外文就馬上重做一次,取外文比較少的那份(還有剩的最後再翻譯)"""
        n = sum(foreign(t, keepn) for t in all_str(o)) if zh else 0
        if not n: return o
        log(f"  有 {n} 段沒有用{tl}寫,重做一次...")
        try:
            o2 = again(sys_ + f"\n\n注意:上一次的輸出有整段英文或日文。所有內容一律用{tl}寫,不可以用英文或日文寫句子。")
            return o2 if sum(foreign(t, keepn) for t in all_str(o2)) < n else o
        except AIError as e:
            if stopped() or e.conn: raise
            return o

    def map_group(g, a, b, part, total, depth=0):
        """回傳 [(map 結果, (開始, 結束))];失敗時拆成兩半重試,仍失敗就在時間軸留一行說明"""
        try:
            o = step("map", "\n".join(x[1] for x in g), names_in(names, "\n".join(x[2] for x in g)), pl["map_t"],
                     part=part, total=total, known_songs=[x for x in known if a - 30 <= parse_hms(x["start"]) < b and not song_unknown(x["title"])])
            return [(o, (a, b))]
        except AIError as e:
            if stopped(): raise
            if depth < 2 and len(g) >= 20:
                log(f"第 {part} 段整理失敗,拆成兩半重試...")
                h = len(g) // 2
                return map_group(g[:h], a, g[h][0], part, total, depth + 1) + map_group(g[h:], g[h][0], b, part, total, depth + 1)
            log(f"第 {part} 段整理失敗({e}),時間軸先留空這段"); partial.append(f"第 {part} 段")
            return [({"sections": [{"start": hms(a), "title": "(這段沒有整理成功)", "content": ""}]}, (a, b))]

    maps, ranges = [], []
    if reuse:
        # 補完待補項目後的重新修正:沿用上次各段的結果,只重新整理受影響的段落
        old_maps = reuse["old"]["maps"]
        old_terms = reuse["old"].get("terms_used") or {}
        changed = [t for t in ctx.get("terms") or [] if old_terms.get(gnorm(t["src"])) != t["dst"]]
        old_fix = reuse["old"].get("fixes") or {}
        new_fix = {a: b for a, b in fixes.items() if old_fix.get(a) != b}  # 這次才補上的名稱
        old_known = reuse["old"].get("setlist_import") or []
        songs_changed = [x for x in known if x not in old_known] + [x for x in old_known if x not in known]  # 歌單改了的歌

        def affected(g, o):
            out = json.dumps(o, ensure_ascii=False)
            raw = "\n".join(orig_text.get(x[0], "") for x in g)
            if "(這段沒有整理成功)" in out: return True
            if any(a in out for a in fixes) or any(a in raw for a in new_fix): return True
            if songs_changed and any(g[0][0] - 30 <= parse_hms(x["start"]) < g[-1][0] + 30 for x in songs_changed): return True
            return bool(hit_terms("\n".join(x[2] or x[1] for x in g), changed))
        n_re = 0
        for k, m in enumerate(old_maps):
            a, b = m["a"], m["b"]
            g = [it for it in items if a <= it[0] < b]
            if g and affected(g, m["o"]):
                n_re += 1
                log(f"重新整理第 {k + 1} / {len(old_maps)} 段...")
                for o, r in map_group(g, a, b, k + 1, len(old_maps)):
                    maps.append(o); ranges.append(r)
            else:
                maps.append(m["o"]); ranges.append((a, b))
        log(f"只重新整理受影響的 {n_re} / {len(old_maps)} 段,其他段沿用上次的結果")
        groups = old_maps
    else:
        for i, g in enumerate(groups):
            log(f"整理第 {i + 1} / {len(groups)} 段...")
            for o, r in map_group(g, *rng(i), i + 1, len(groups)):
                maps.append(o); ranges.append(r)
    # 重點資訊:每一段再看一次字幕,列出具體的事並對照原句核對(只有完整版)
    facts_raw = []
    if pl["layout"] == "full" and typ != "asmr":
        old_f = {(x["a"], x["b"]): x["f"] for x in ((reuse or {}).get("old") or {}).get("facts_raw") or []}
        same = {(m["a"], m["b"]): m["o"] for m in ((reuse or {}).get("old") or {}).get("maps") or []}
        fs_ = FACT_PROMPT.replace("{host}", f"主播「{ctx['host']}」" if ctx.get("host") else "這場直播的成員" if multi is not None else "主播").replace("{lang}", tl) \
            .replace("{song}", "唱歌的歌詞不要列。" if song else "")
        if multi: fs_ += "\n字幕行首的「名字:」是說話的人;item 或 text 要寫出是哪一位(用本名)。成員:" + "、".join(m["name"] for m in multi)
        for k, (o, (a, b)) in enumerate(zip(maps, ranges), 1):
            if (a, b) in old_f and same.get((a, b)) == o: facts_raw.append(dict(a=a, b=b, f=old_f[(a, b)])); continue
            g = [it for it in items if a <= it[0] < b or it is items[-1] and b >= end_sec]
            if not g: continue
            log(f"列出重點資訊 {k} / {len(maps)}...")
            txt = "\n".join(x[1] for x in g)
            ask = lambda s_: ai.chat_json(s_, txt, lambda o: isinstance(o.get("facts"), list), tries=1, temperature=0.2, max_tokens=pl["fact_t"], schema=FACT_SCHEMA)
            try: facts_raw.append(dict(a=a, b=b, f=in_lang(fs_, ask(fs_), ask)["facts"]))
            except AIError as e:
                if stopped() or e.conn: raise
                log(f"  這一段的重點資訊沒有列成功({e}),略過")
    lines_ = [(s["start"], flat(s["text"]), bool(w)) for s, w in zip(segs, sus)]
    yr = re.search(r"(20\d\d)[-./\u5e74]", str(ctx.get("title") or ""))
    f_ok, f_bad = [], []
    for x in facts_raw:
        ok_, bad_ = ground(x["f"], [l for l in lines_ if x["a"] - 1 <= l[0] <= x["b"] + 1], int(yr.group(1)) if yr else datetime.date.today().year)
        f_ok += ok_; f_bad += bad_
    if song: f_ok = [f for f in f_ok if f["kind"] != "quote"]  # 歌回的「語錄」多半是歌詞
    facts = pick_facts(ai, merge_facts(f_ok), log) if f_ok else {k: [] for k in FACT_KINDS}
    if facts_raw: log(f"重點資訊:核對過 {len(f_ok)} 條,留下 {sum(map(len, facts.values()))} 條;{len(f_bad)} 條對不上字幕,列在「尚未確認」")
    timeline = build_timeline(maps, ranges, end_sec)
    if song:  # 唱歌的段落不描述歌詞:拿掉提到「歌詞」的句子(小模型常不守規則)
        for t in timeline:
            if "♪" in t["title"] and "歌詞" in t["content"]:
                t["content"] = "".join(x for x in re.split(r"(?<=\u3002)", t["content"]) if "歌詞" not in x).strip() or "演唱"
    setlist = known_setlist(known, timeline, end_sec) if known else build_setlist(maps, ranges, timeline, end_sec) if song else []
    if setlist: log(f"歌單:{len(setlist)} 首" + ("(匯入的歌單)" if known else ""))
    # 時間軸先清理(日文段落、外語、別名),後面的摘要、主題、圖表都是看它寫的
    raw_text = "\n".join(flat(s["text"]) for s in segs) + "\n" + str(ctx.get("title") or "")
    keep = [m["name"] for m in multi or []] + [t["src"] for t in ctx.get("terms") or []] + [ctx.get("host") or ""] + names
    tidy = lambda d: clean_summary(d, ai, raw_text, keep, c.get("sum_tl", "zh-TW"), multi or (), log, hm, oth)
    first = tidy(dict(timeline=timeline, facts=facts, unsure=merge_unsure(f_bad, f_ok)))
    if hm and zh:  # 自己和自己見面、被自己邀請:對照那一段的字幕改寫
        def lines_at(t):
            t = parse_hms(t)
            x = next((x for x in first["timeline"] if parse_hms(x["start"]) == t), None)
            a, b = (t, parse_hms(x["end"])) if x else (t - 60, t + 60)
            ls = [l for l in lines_ if a <= l[0] <= b]
            ws = [w for m in [hm] + oth for w in member_words(m)] + ["ちゃん", "さん"]
            hit = [l for l in ls if any(w in l[1] for w in ws)]
            return "\n".join(f"[{hms(l[0])}] {l[1]}" for l in (hit if len(hit) >= 5 else ls)[:60])[:2400]
        fix_self(first, ai, hm, lines_at, tl, keepn, log)
    timeline, facts, unsure = first["timeline"], first["facts"], first["unsure"]
    nm = names_in(names, "\n".join(x[2] for x in items))
    # 整體摘要 / 主題分析的輸入:內容時間軸;太長放不下時先把幾段濃縮(可以多層)
    src, rnd = [f"{x['start']}-{x['end']}|{x['title']}|{x['content']}" for x in timeline], 0
    while len("\n".join(src)) > pl["red"] and len(src) > 1 and rnd < 8:
        rnd += 1
        grs, g, gl = [], [], 0
        for l in src:
            if g and gl + len(l) > pl["red"] / 2: grs.append(g); g, gl = [], 0
            g.append(l); gl += len(l) + 1
        if g: grs.append(g)
        if len(grs) == len(src): grs = [src[i:i + 2] for i in range(0, len(src), 2)]
        nxt = []
        for i, g in enumerate(grs, 1):
            if len(g) == 1: nxt.append(g[0]); continue
            log(f"時間軸太長,先濃縮(第 {rnd} 層){i} / {len(grs)}...")
            span = g[0].split("|")[0].split("-")[0] + "-" + g[-1].split("|")[0].split("-")[-1]
            try:
                o = step("condense", "\n".join(g), [], pl["map_t"])
                nxt.append(f"{span}|(這部分的摘要)|{o['summary']} 重點:" + ";".join(map(str, o.get("keypoints") or [])))
            except AIError as e:
                if stopped(): raise
                log(f"濃縮失敗({e}),改用各段主題接起來")
                nxt.append(f"{span}|(這部分的主題)|" + ";".join(l.split("|")[1] for l in g))
        src = nxt
    src_text = "\n".join(src)
    if any(facts.values()) and (not ai.n_ctx() or ai.n_ctx() >= 16000):  # 核對過的資訊一起給,摘要的數字與名稱才不會寫錯
        src_text += "\n\n【已對照字幕核對的資訊,數字、名稱與「還沒決定 / 玩笑」以這裡為準】\n" + "\n".join(
            f"- {x['item']}:{x['text']}" for k in ("info", "plan", "goal") for x in facts[k])[:1500]
    log("寫整體摘要...")
    try:
        ov = step("overview", src_text, nm, pl["ov_t"])
    except AIError as e:
        if stopped(): raise
        log(f"整體摘要失敗({e}),只保留內容時間軸"); partial.append("整體摘要")
        ov = dict(overview="", keypoints=[])
    th = dict(themes=[], observations=[], events=[], daily=[])
    if pl["layout"] == "full":
        log("寫主題分析與整體觀察...")
        try:
            th = step("themes", src_text, nm, pl["th_t"])
        except AIError as e:
            if stopped(): raise
            log(f"主題分析失敗({e}),略過"); partial.append("主題分析")
    sus_list = [dict(time=hms(s["start"]), start=s["start"], text=flat(s["text"]), why="、".join(w)) for s, w in zip(segs, sus) if w]
    res = dict(version=2, layout=pl["layout"], overview=str(ov.get("overview") or ""),
                keypoints=[str(k) for k in ov.get("keypoints") or [] if str(k).strip()], timeline=timeline,
                themes=[dict(title=str(x.get("title", "")), time=str(x.get("time", "")), text=str(x.get("text", "")))
                        for x in th.get("themes") or [] if isinstance(x, dict) and x.get("title")],
                observations=[dict(label=str(x.get("label", "")), text=str(x.get("text", "")))
                              for x in th.get("observations") or [] if isinstance(x, dict) and x.get("text")],
                events=[dict(time=str(x.get("time", "")), title=str(x.get("title", "")), text=str(x.get("text", "")))
                        for x in th.get("events") or [] if isinstance(x, dict) and (x.get("title") or x.get("text"))],
                daily=[dict(time=str(x.get("time", "")), title=str(x.get("title", "")), text=str(x.get("text", "")))
                       for x in th.get("daily") or [] if isinstance(x, dict) and (x.get("title") or x.get("text"))],
                setlist_import=known,
                suspects=sus_list, model=ai.label(), preset=pl["preset"], detail=pl["detail"],
                created=datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), chunks=len(groups), duration=end_sec,
                partial=partial, parts=parts or None, type=typ, game=game, type_how=ctx.get("how", ""), setlist=setlist,
                host=ctx.get("host", ""), fixes=fixes, facts=facts, unsure=unsure, facts_raw=facts_raw, app=APP_VERSION,
                maps=[dict(a=a, b=b, o=o) for o, (a, b) in zip(maps, ranges)],  # 各段的中間結果(補完後只重跑受影響的段落用)
                terms_used={gnorm(t["src"]): t["dst"] for t in ctx.get("terms") or []})
    if multi is not None: res["members"] = [m["name"] for m in multi]
    # 收尾:簡體轉繁體、改寫日文與混入的其他語言、別名換成本名;多人連動再對照時間軸檢查誰對誰
    tidy(res)
    if hm and zh:
        tl_ref = "\n".join(f"{x['start']}|{x['title']}|{x['content']}" for x in timeline)
        fix_self(res, ai, hm, lambda t: lines_at(t) if t else fit_rows(tl_ref.split("\n"), 6000), tl, keepn, log)
    if multi: check_facts(res, ai, "\n".join(f"{x['start']}-{x['end']}|{x['title']}|{x['content']}" for x in timeline) if rnd else src_text, multi, log)
    if c.get("sum_visual", True) and len(timeline) >= 3:
        try:
            v = make_visuals(ai, timeline, tl, multi or (), log, host=ctx.get("host") or "")
            v = tidy(dict(visuals=v))["visuals"]
            res["visuals"] = norm_visuals(v, timeline, multi or ())
            n = [len(res["visuals"][k]) for k in ("tables", "flows", "relations")]
            log(f"表格 {n[0]} 個、流程圖 {n[1]} 個、關係圖 {n[2]} 個" if any(n) else "沒有適合用表格或圖呈現的內容")
        except AIError as e:
            if stopped(): raise
            log(f"表格與圖失敗({e}),略過"); partial.append("表格與圖")
    res["stats"] = sum_stats(segs, labels, multi or ())
    n = sum(foreign(t, keepn) for t in all_str({k: res.get(k) for k in CLEAN_KEYS if k != "maps"})) if zh else 0
    if n: partial.append(f"{n} 段仍然是外文")
    return res


# ---- 表格、流程圖、關係圖(AI 從時間軸挑)與統計圖(直接從字幕計算) ----
VIS_SCHEMA = {"type": "object", "required": ["tables", "flows", "relations"], "properties": {
    "tables": {"type": "array", "items": {"type": "object", "required": ["title", "columns", "rows"], "properties": {
        "title": {"type": "string"}, "columns": {"type": "array", "items": {"type": "string"}},
        "rows": {"type": "array", "items": {"type": "array", "items": {"type": "string"}}}}}},
    "flows": {"type": "array", "items": {"type": "object", "required": ["title", "steps"], "properties": {
        "title": {"type": "string"}, "steps": {"type": "array", "items": {"type": "object", "required": ["time", "text"], "properties": {
            "time": {"type": "string"}, "text": {"type": "string"}}}}}}},
    "relations": {"type": "array", "items": {"type": "object", "required": ["title", "links"], "properties": {
        "title": {"type": "string"}, "links": {"type": "array", "items": {"type": "object", "required": ["from", "to", "label", "time"], "properties": {
            "from": {"type": "string"}, "to": {"type": "string"}, "label": {"type": "string"}, "time": {"type": "string"}}}}}}}}}
VIS_PROMPT = ("下面是一場直播的內容時間軸(每行是:時段|主題|內容)。挑出用表格或圖比文字更清楚的內容,沒有適合的就給空陣列,不要硬湊。\n"
              "- tables(0~3 個):三項以上、可以並排比較的同類內容,例如交換禮物(送的人、收的人、禮物、反應)、各成員的近況、遊戲各關結果、介紹的商品。"
              "columns 是 2~5 個欄位名稱,rows 每列的格數跟 columns 一樣;有時間的話第一欄用「時間」並照抄時間軸的時間。時間軸沒寫到的格子填「—」。\n"
              "- flows(0~2 個):有先後或因果關係的一件事怎麼發展,例如企劃怎麼進行、突發狀況從發生到解決。3~8 個 steps,time 照抄時間軸,text 一句話(30 字以內)。"
              "不要只是把整場的時間軸重抄一次。\n"
              "- relations(0~1 個):兩個人以上互相做了什麼、方向很重要的內容,例如誰送禮物給誰、誰點名誰。from 是做的人,to 是對象,label 是內容(15 字以內),time 照抄時間軸。"
              "{who}\n"
              "同一件事只用一種方式呈現(表格已經寫了誰送誰,就不用再畫關係圖,除非方向是重點)。\n"
              "只根據時間軸寫,不要加入沒有的內容;方向看不出來的不要列。每格文字簡短(25 字以內)。全部用{lang}寫。\n"
              '只輸出 JSON:{"tables":[{"title":"…","columns":["時間","…"],"rows":[["0:12:34","…"]]}],'
              '"flows":[{"title":"…","steps":[{"time":"0:12:34","text":"…"}]}],'
              '"relations":[{"title":"…","links":[{"from":"…","to":"…","label":"…","time":"0:12:34"}]}]}')


def norm_visuals(v, timeline, members=()):
    """檢查 AI 給的表格與圖:格數不對、太少、在時間軸裡找不到根據的不要"""
    v = v if isinstance(v, dict) else {}
    s_ = lambda x: re.sub(r"\s+", " ", str(x if x is not None else "")).strip()
    lst = lambda o, k: [x for x in (o.get(k) or [] if isinstance(o.get(k), list) else []) if isinstance(x, dict)]
    rows_t = [(parse_hms(x["start"]), parse_hms(x["end"]) if x.get("end") else 1e9, x["title"] + x["content"]) for x in timeline]
    end = max([b for _, b, _ in rows_t if b < 1e9] or [0])
    def tm(x):
        m = re.search(r"\d+:\d\d(?::\d\d)?", s_(x))
        return hms(parse_hms(m.group(0))) if m and parse_hms(m.group(0)) <= end + 1 else ""
    out = dict(tables=[], flows=[], relations=[])
    for t in lst(v, "tables")[:3]:
        cols = [s_(c) for c in t.get("columns") or []] if isinstance(t.get("columns"), list) else []
        rows = [[s_(c) or "—" for c in r] for r in t.get("rows") or [] if isinstance(r, list) and len(r) == len(cols)] if isinstance(t.get("rows"), list) else []
        rows = [r for i, r in enumerate(rows) if r not in rows[:i] and sum(c != "—" for c in r) >= 2]
        use = [i for i in range(len(cols)) if any(r[i] != "—" for r in rows)]  # 整欄都沒內容的拿掉
        if len(rows) >= 2 and 2 <= len(use) <= 6: out["tables"].append(dict(title=s_(t.get("title")), columns=[cols[i] for i in use], rows=[[r[i] for i in use] for r in rows[:30]]))
    for f in lst(v, "flows")[:2]:
        st = [dict(time=tm(x.get("time")), text=s_(x.get("text"))) for x in lst(f, "steps") if s_(x.get("text"))][:10]
        if len(st) >= 3: out["flows"].append(dict(title=s_(f.get("title")), steps=st))
    ok = {m["name"] for m in members}
    for f in lst(v, "relations")[:1]:
        ls = []
        for x in lst(f, "links"):
            a, b, l, t = s_(x.get("from")), s_(x.get("to")), s_(x.get("label")), tm(x.get("time"))
            if not a or not b or a == b or not l or ok and not (a in ok or b in ok): continue
            # 兩個人要出現在同一個段落(那個時間的段落優先),否則是 AI 自己湊的
            at = [c for s, e, c in rows_t if t and s <= parse_hms(t) < e] or [c for _, _, c in rows_t]
            if not any(a in c and b in c for c in at): continue
            if not any((y["from"], y["to"], y["label"]) == (a, b, l) for y in ls): ls.append({"from": a, "to": b, "label": l, "time": t})
        if len(ls) >= 2 and len({n for x in ls for n in (x["from"], x["to"])}) <= 8: out["relations"].append(dict(title=s_(f.get("title")), links=ls[:14]))
    return out


def fit_rows(rows, room):
    """時間軸放不下時,每一列的內容縮短到放得下(時間與主題留著)"""
    if sum(len(x) + 1 for x in rows) <= room: return "\n".join(rows)
    cut = room // max(len(rows), 1) - 2
    if cut < 30: rows = rows[::max(2, 32 * len(rows) // room + 1)]; cut = room // max(len(rows), 1) - 2  # 列數太多:隔幾列取一列
    return "\n".join(x if len(x) <= cut else x[:cut] + "…" for x in rows)


def make_visuals(ai, timeline, tln, members=(), log=print, src_text=None, host=""):
    log("找適合用表格與圖呈現的內容...")
    src = src_text or "\n".join(f"{x['start']}-{x['end']}|{x['title']}|{x['content']}" for x in timeline)
    who = "from、to 只能是人名(成員一律用本名:" + "、".join(m["name"] for m in members) + ")或「聊天室」。" if members else "from、to 是人名或「聊天室」。" + (f"主播一律寫「{host}」。" if host else "")
    sys_ = VIS_PROMPT.replace("{who}", who).replace("{lang}", tln)
    mt = min(3000, int((ai.n_ctx() or 99999) * 0.35))  # context 小的模型:回答與時間軸都縮短
    room = max(400, ai.prompt_budget(mt, 30000) - max(0, len(sys_) - 500))
    src = fit_rows(src.split("\n"), room)
    o = ai.chat_json(sys_, src, lambda o: all(isinstance(o.get(k, []), list) for k in ("tables", "flows", "relations")),
                     temperature=0.2, max_tokens=mt, schema=VIS_SCHEMA)
    return {k: o.get(k) or [] for k in ("tables", "flows", "relations")}


LAUGH_RE = re.compile(r"[wｗ]{2,}|草|笑|爆笑|(?:あは|わは|うは|ふふ|はは|へへ|ひひ|くく|ハハ|フフ|ヘヘ|アハ|ワハ|哈哈)+|haha|lol", re.I)


def sum_stats(segs, labels=None, members=()):
    """從字幕直接計算(不用 AI):每個時段的說話字數、有笑聲的句數、每位成員說話的秒數"""
    if not segs: return None
    end = max(s["end"] for s in segs)
    size = next((m * 60 for m in (1, 2, 3, 5, 10, 15, 20, 30) if end / (m * 60) <= 40), 3600)
    n = int(end // size) + 1
    short = {m["short"]: m["name"] for m in members}
    lab = [short.get(x, "") for x in labels] if labels and len(labels) == len(segs) and any(labels) else None
    bins = [dict(t=i * size, chars=0, laugh=0, talk={}) for i in range(n)]
    for i, s in enumerate(segs):
        t = flat(s["text"])
        b = bins[min(n - 1, int(s["start"] // size))]
        b["chars"] += len(re.sub(r"[\s\W_]", "", t)); b["laugh"] += bool(LAUGH_RE.search(t))
        a = s["start"]
        while lab is not None and a < s["end"]:  # 跨時段的句子依時間分開算
            k = min(n - 1, int(a // size)); e = min(s["end"], (k + 1) * size)
            if e <= a: break
            bins[k]["talk"][lab[i]] = round(bins[k]["talk"].get(lab[i], 0) + e - a, 2); a = e
    if len(bins) > 1 and end - bins[-1]["t"] < 1: bins.pop()
    return dict(size=size, end=end, bins=bins, who=[m["name"] for m in members] if lab is not None else [])


def talk_total(st):
    """[(名字, 秒數)],依成員順序;最後的 "" 是不確定是誰說的"""
    if not st or not st.get("who"): return []
    return [(n, sum(b["talk"].get(n, 0) for b in st["bins"])) for n in st["who"] + [""]]


def vid_of(srts, src=None):
    """這場的 YouTube 影片 ID(.info.json 或檔名);合併整理時沒有單一影片 → 空白"""
    if len(srts) != 1: return ""
    for p in [x for x in list(srts) + [src] if x]:
        b = sub_base(p) if p.lower().endswith((".srt", ".txt", ".json")) else os.path.splitext(p)[0]
        for ij in (b + ".info.json", os.path.splitext(b)[0] + ".info.json"):
            i = str(load_json(ij, {}).get("id") or "")
            if re.fullmatch(r"[A-Za-z0-9_-]{11}", i): return i
        i = split_id(os.path.basename(b))[1]
        if i: return i
    return tags_of(srts, src).get("id", "")


def visuals_md(r):
    """.summary.md 用:表格、Mermaid 流程圖 / 關係圖、說話比例"""
    v, md = r.get("visuals") or {}, []
    cell = lambda t: re.sub(r"\n+", " ", str(t or "").replace("|", "/"))
    q = lambda t: re.sub(r"[\"<>\[\]{}`]", " ", str(t or "")).strip()
    for t in v.get("tables") or []:
        md += [f"## {t['title']}", "", "| " + " | ".join(map(cell, t["columns"])) + " |", "|" + " --- |" * len(t["columns"])] \
            + ["| " + " | ".join(map(cell, x)) + " |" for x in t["rows"]] + [""]
    for f in v.get("flows") or []:
        md += [f"## 流程:{f['title']}", "", "```mermaid", "flowchart TD"] \
            + [f"  s{i}[\"{(x['time'] + '<br/>') if x['time'] else ''}{q(x['text'])}\"]" for i, x in enumerate(f["steps"])] \
            + ["  " + " --> ".join(f"s{i}" for i in range(len(f["steps"]))), "```", ""]
    for f in v.get("relations") or []:
        ns = list(dict.fromkeys(n for x in f["links"] for n in (x["from"], x["to"])))
        md += [f"## 關係圖:{f['title']}", "", "```mermaid", "flowchart LR"] + [f"  n{i}([\"{q(n)}\"])" for i, n in enumerate(ns)] \
            + [f"  n{ns.index(x['from'])} -->|\"{q(x['label'])}\"| n{ns.index(x['to'])}" for x in f["links"]] + ["```", ""]
    tt = talk_total(r.get("stats"))
    s = sum(x for _, x in tt)
    if s:
        md += ["## 說話比例", "", "| 成員 | 說話時間 | 比例 |", "| --- | --- | --- |"] \
            + [f"| {n or '不確定是誰'} | {fmt_dur(x)} | {x / s * 100:.0f}% |" for n, x in tt if x] + [""]
    return md


# ---- 字典 / 術語建議(選用步驟:整理視窗按「找字典 / 術語建議」才用 AI 掃一次) ----
NAMES_SCHEMA = {"type": "object", "required": ["entities"], "properties": {
    "entities": {"type": "array", "items": {"type": "object", "properties": {
        "name": {"type": "string"}, "variants": {"type": "array", "items": {"type": "string"}}, "type": {"type": "string"}}}},
    "terms": {"type": "array", "items": {"type": "object", "properties": {"src": {"type": "string"}, "tr": {"type": "string"}}}}}}


def filter_dsug(rows, text, known=(), log=print):
    """字典建議去掉不可靠的:兩個方向互相矛盾、讀音不像、正確寫法反而比較少見又不是已知名詞"""
    pair = {(x["wrong"], x["right"]) for x in rows}
    rows = [x for x in rows if (x["right"], x["wrong"]) not in pair and (x["right"] in known or text.count(x["right"]) >= max(2, x["n"]))]
    rd = readings([x["wrong"] for x in rows] + [x["right"] for x in rows], log) if rows else None

    def kana(i, t):
        if not re.search(r"[\u3400-\u9fff]", t): return to_kata(t)
        return "".join(x[1] for x in rd[i]) if rd and all(x[1] for x in rd[i]) else ""
    out = []
    for i, x in enumerate(rows):
        a, b = kana(i, x["wrong"]), kana(len(rows) + i, x["right"])
        if a and b and difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() >= 0.6: out.append(x)
    if len(rows) > len(out): log(f"去掉 {len(rows) - len(out)} 個讀音不像的建議")
    return out


def name_scan(ai, segs, names, terms, tl="zh-TW", log=print):
    """找出人名 / 專有名詞的其他寫法(建議加入修正字典)與建議譯名(建議加入翻譯術語表)"""
    tln = TL_NAME.get(tl, tl)
    sus = suspects(segs, names)
    lines = [flat(s["text"]) for s, w in zip(segs, sus) if not w]
    limit = ai.prompt_budget(1500, max(1500, int(ai.c.get("chunk") or 1500) * 3))
    chunks = [ls for _, ls in chunk_lines(lines, limit, 100000)]
    sys_ = ("你是直播字幕的名詞整理助手。下面是一場直播的語音辨識字幕(可能有同音字、人名寫錯、同一個名詞前後寫法不一致)。\n"
            "列出字幕裡出現的人名、作品、遊戲、用語等專有名詞:\n"
            "- entities:name 是正確寫法;variants 是字幕裡真的出現過、跟 name 不同的寫法或聽錯的寫法(沒有就空陣列);type 是 人名 / 作品 / 遊戲 / 用語 / 其他\n"
            f"- terms:專有名詞的原文(src)與建議的{tln}譯名(tr)\n"
            "只列字幕裡真的出現的;不確定的不要列。\n"
            + ("- 已知專有名詞(正確寫法):" + "、".join(names) + "\n" if names else "")
            + '只輸出 JSON:{"entities":[{"name":"…","variants":["…"],"type":"…"}],"terms":[{"src":"…","tr":"…"}]}')
    maps = []
    for i, ch in enumerate(chunks, 1):
        log(f"找名詞 {i} / {len(chunks)}...")
        maps.append(ai.chat_json(sys_, "\n".join(ch), lambda o: isinstance(o.get("entities"), list), temperature=0.2,
                                 max_tokens=1500, schema=NAMES_SCHEMA))
    all_text = "\n".join(flat(s["text"]) for s in segs)
    ents = {}
    for m in maps:
        for x in m.get("entities") or []:
            if not isinstance(x, dict) or not str(x.get("name") or "").strip(): continue
            e = ents.setdefault(str(x["name"]).strip(), {"type": x.get("type") or "", "variants": set()})
            for v in x.get("variants") or []:
                v = str(v).strip()
                if v: e["variants"].add(v)
    known, dsug = set(names), []
    for nm, e in ents.items():
        for v in e["variants"]:
            if len(v) < 2 or nm in v or v in nm or v not in all_text or v in known: continue
            dsug.append(dict(wrong=v, right=nm, n=all_text.count(v), type=e["type"]))
    dsug = filter_dsug(dsug, all_text, known, log)
    dsug.sort(key=lambda x: -x["n"])
    have, tsug = {gnorm(t["src"]) for t in terms}, {}
    for m in maps:
        for x in m.get("terms") or []:
            if not isinstance(x, dict): continue
            a, b = str(x.get("src") or "").strip(), str(x.get("tr") or "").strip()
            if not a or not b or a == b or gnorm(a) in have or a in tsug or a not in all_text: continue
            if tl.startswith("zh") and (re.search(r"[A-Za-z]{2,}", b) and not re.search(r"[A-Za-z]{2,}", a) or KANA_RE.search(b)): continue  # 譯成英文 / 沒翻:不是中文譯名
            tsug[a] = dict(src=a, tr=b, n=all_text.count(a))
    return dict(dict=dsug, terms=sorted(tsug.values(), key=lambda x: -x["n"]), model=ai.label(),
                created=datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))


def norm_summary(r):
    """舊格式的整理結果(summary / highlights / timeline、毫秒時間戳)換成目前的格式顯示"""
    r = dict(r or {})
    if "suspects" not in r and "sus" in r:
        r["suspects"] = [dict(x, start=parse_hms(x.get("time", "0"))) for x in r.get("sus") or []]
    if "overview" not in r:
        r.update(layout="compact", overview=r.get("summary", ""),
                 keypoints=[f"{h.get('time', '')} {h.get('text', '')}".strip() for h in r.get("highlights") or [] if isinstance(h, dict)],
                 timeline=[dict(start=t.get("time", ""), end="", title=t.get("title", ""), content="")
                           for t in sorted((t for t in r.get("timeline") or [] if isinstance(t, dict)), key=lambda t: parse_hms(t.get("time", "")))],
                 themes=[], observations=[])
    for k in ("keypoints", "timeline", "themes", "observations", "suspects", "dict", "terms", "setlist", "events", "daily"): r.setdefault(k, [])
    if isinstance(r.get("partial"), bool): r["partial"] = ["最後合併"] if r["partial"] else []
    if r.get("createdAt") and not r.get("created"):  # 舊格式存的是毫秒時間戳
        r["created"] = datetime.datetime.fromtimestamp(r["createdAt"] / 1000).strftime("%Y-%m-%d %H:%M")
    return r


def summary_md(r, title, names=None):
    """names:保留參數(字典 / 術語建議不寫進摘要,只在整理視窗的分頁看)"""
    r = norm_summary(r)
    cell = lambda t: re.sub(r"\n+", " ", str(t or "").replace("|", "/"))
    paras = lambda t: [p.strip() + "\n" for p in re.split(r"\n+", str(t or "")) if p.strip()]
    table = lambda cols, rows: ["| " + " | ".join(map(cell, cols)) + " |", "|" + " --- |" * len(cols)] + ["| " + " | ".join(map(cell, x)) + " |" for x in rows] + [""]
    md = [f"# {split_id(title)[0]}", "", (f"主播:{r['host']} · " if r.get("host") else "") + f"整理:{r.get('created', '')} · {r.get('model', '')}"
          + (f" · FWhisperGUI {r['app']}" if r.get("app") else "")
          + (f" · 合併 {len(r['parts'])} 個檔案" if r.get("parts") else "")
          + (f" · {SUM_TYPES[r['type']]}" + (f"「{r['game']}」" if r.get("game") else "") if r.get("type") in SUM_TYPES else ""), ""]
    if r.get("partial"): md += [f"> 有部分沒有整理成功({'、'.join(r['partial'])}),請參考內容時間軸", ""]
    md += ["## 整體摘要", ""] + paras(r.get("overview"))
    if r["keypoints"]: md += [f"- {k}" for k in r["keypoints"]] + [""]
    if r["setlist"]: md += ["## 歌單", "", "```", setlist_text(r["setlist"]), "```", ""]
    fr = fact_rows(r)
    for k, h, cols, rows in fr:
        if k in ("info", "plan"): md += [f"## {h}", ""] + table(cols, rows)
    if r["themes"]:
        md += ["## 主題分析", ""]
        for i, t in enumerate(r["themes"], 1):
            md += [f"### {i}. {t['title']}" + (f"(約 {t['time']} 起)" if re.search(r"\d", t.get("time", "")) else ""), ""] + paras(t.get("text"))
    for k, h, cols, rows in fr:
        if k == "like": md += [f"## {h}", ""] + table(cols, rows)
    qs = (r.get("facts") or {}).get("quote") or []
    if qs: md += ["## 語錄", ""] + [f"- 「{x['text'].strip('「」')}」({x['time']})  \n  {x['src']}" for x in qs] + [""]
    for k, h, cols, rows in fr:
        if k == "goal": md += [f"## {h}", ""] + table(cols, rows)
    for k, h in (("events", "突發事件與情緒高點"), ("daily", "生活趣事")):
        if r[k]: md += [f"## {h}", ""] + [f"- **{x['time']} {x['title']}**:{x['text']}" if x.get("time") else f"- **{x['title']}**:{x['text']}"
                                           for x in r[k]] + [""]
    md += visuals_md(r)
    if r["observations"]: md += ["## 整體觀察", ""] + [f"- **{o['label']}**:{o['text']}" for o in r["observations"]] + [""]
    if r.get("unsure"):
        md += ["## 尚未確認", "", "AI 列出、但跟字幕對不上的內容,請聽過再採用。", ""] + table(["項目", "內容", "影片時間", "原因"], [[x["item"], x["text"], x.get("time") or "—", x["why"]] for x in r["unsure"]])
    md += ["## 內容時間軸", "", "| 時段 | 主題 | 內容摘要 |", "| --- | --- | --- |"] + \
          [f"| {x.get('start', '')}{'-' + x['end'] if x.get('end') else ''} | {cell(x.get('title'))} | {cell(x.get('content'))} |"
           for x in r["timeline"]] + [""]
    ch, ok = youtube_chapters(r["timeline"])
    md += ["## YouTube 章節" + ("" if ok else "(少於 3 個章節,YouTube 不會顯示)"), "", "```", ch, "```"]
    md += ["", "> 由語音辨識字幕整理,內容可能有誤。"]
    return "\n".join(md) + "\n"


# ---- 網頁版報告(.summary.html):單一檔案、離線可看;統計圖、表格、流程圖、關係圖、時間軸 ----
REPORT_CSS = """
:root{color-scheme:light;--page:#f9f9f9;--card:#fff;--ink:#191919;--ink2:#666;--grid:#e7e7e7;--axis:#c2c2c2;--band:#e3e8ee;--link:#1b64be;
--s1:#257de0;--s2:#f47230;--s3:#00b894;--s4:#f2a600;--s5:#ee7fac;--s6:#008a17;--s7:#6a4ce2;--s8:#ec4647;--s0:#c2c2c2}
@media (prefers-color-scheme:dark){:root{color-scheme:dark;--page:#0b0b0b;--card:#191919;--ink:#efefef;--ink2:#9c9c9c;--grid:#303030;--axis:#474747;--band:#34393f;--link:#84b9f3;
--s1:#338ced;--s2:#e76624;--s3:#00a888;--s4:#d28e05;--s5:#e24d8b;--s6:#0aac23;--s7:#9887ef;--s8:#eb6263;--s0:#5a5a5a}}
*{box-sizing:border-box}body{margin:0;background:var(--page);color:var(--ink);font:16px/1.75 system-ui,"Microsoft JhengHei UI","Microsoft JhengHei","Noto Sans TC","Noto Sans CJK TC","PingFang TC",sans-serif}
main{max-width:1000px;margin:0 auto;padding:28px 20px 60px}h1{font-size:24px;line-height:1.45;margin:0 0 4px;overflow-wrap:anywhere}
h2{font-size:19px;margin:0 0 10px}h3{font-size:16px;margin:18px 0 6px}p{margin:0 0 10px}.muted{color:var(--ink2);font-size:14px}
section{background:var(--card);border-radius:10px;padding:20px 22px;margin:16px 0}a{color:var(--link);text-decoration:none}a:hover{text-decoration:underline}
nav{display:flex;flex-wrap:wrap;gap:4px 16px;margin:12px 0 0;font-size:14px}ul{margin:0;padding-left:22px}li{margin:4px 0}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:15px}th,td{text-align:left;vertical-align:top;padding:8px 10px;border-bottom:1px solid var(--grid)}
th{font-weight:600;color:var(--ink2);font-size:14px;white-space:nowrap}td.t,.t{white-space:nowrap;font-variant-numeric:tabular-nums}td.n{color:var(--ink2);font-variant-numeric:tabular-nums}
tr:target{background:var(--band)}.tl td:nth-child(3){font-weight:600;min-width:9em}.tl td:nth-child(4){min-width:20em}
svg{display:block;width:100%;height:auto;min-width:680px}svg text{fill:var(--ink2);font-size:12px;font-family:inherit}svg text.v{fill:var(--ink)}
svg text.nm{fill:var(--ink);font-size:14px;font-weight:600}svg [data-t]{cursor:default}svg a [data-t]{cursor:pointer}.hit{fill:transparent}.hit:hover,.hit:focus{fill:var(--ink);fill-opacity:.07;outline:none}
.legend{display:flex;flex-wrap:wrap;gap:4px 18px;font-size:14px;margin:8px 0 4px}.legend i{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px;vertical-align:-1px}
.seg{display:flex;gap:2px;height:28px;margin:6px 0}.seg div{border-radius:4px;font-size:13px;line-height:28px;padding-left:8px;color:#fff;overflow:hidden;white-space:nowrap;min-width:3px}
.flow{display:flex;flex-wrap:wrap;gap:12px 0;margin:8px 0 4px;padding:0;list-style:none}.flow li{display:flex;align-items:center;margin:0}
.flow div{width:196px;min-height:86px;height:100%;border:1px solid var(--axis);border-radius:8px;padding:8px 12px;font-size:15px;line-height:1.55}.flow span{display:block;font-size:13px}
.flow li:not(:last-child)::after{content:"";width:18px;height:2px;margin-left:6px;background:var(--ink2)}.flow b{width:0;height:0;border:6px solid transparent;border-left-color:var(--ink2);border-right:0;margin-right:6px;order:3}
.flow li:last-child b{display:none}.rel{display:grid;grid-template-columns:minmax(0,1fr);gap:4px}ol.links{margin:4px 0 0;padding-left:26px}
.f td:last-child,.f th:last-child{width:6em}blockquote{margin:0 0 14px;padding:2px 0 2px 14px;border-left:3px solid var(--axis)}blockquote p{margin:0}
details{margin-top:12px;font-size:14px}summary{cursor:pointer;color:var(--ink2)}pre{white-space:pre-wrap;font:14px/1.7 inherit;margin:0;font-family:inherit}
#tip{position:fixed;display:none;pointer-events:none;background:var(--ink);color:var(--card);font-size:13px;line-height:1.55;padding:6px 10px;border-radius:6px;max-width:320px;white-space:pre-line;z-index:9}
@media (max-width:600px){main{padding:16px 10px 40px}section{padding:16px 14px}.flow,.flow li{flex-direction:column;align-items:stretch}.flow{gap:0}.flow div{width:100%;min-height:0;height:auto}
.flow li:not(:last-child)::after{width:2px;height:12px;margin:4px 0 0 24px}.flow b{border:6px solid transparent;border-top-color:var(--ink2);border-bottom:0;margin:0 0 4px 19px;align-self:flex-start}.scroll table{min-width:560px}.scroll.f table{min-width:0}}
@media print{body{background:#fff}section{break-inside:avoid;padding:8px 0}nav{display:none}}
"""
REPORT_JS = """
(function(){var t=document.getElementById('tip');function put(x,y){var w=t.offsetWidth,h=t.offsetHeight;
t.style.left=Math.max(4,Math.min(x+14,innerWidth-w-8))+'px';t.style.top=(y+18+h>innerHeight?y-h-10:y+18)+'px'}
function on(e){var g=e.target.closest&&e.target.closest('[data-t]');if(!g){t.style.display='none';return}
t.textContent=g.getAttribute('data-t');t.style.display='block';if(e.clientX!==undefined&&e.type!=='focusin')put(e.clientX,e.clientY);else{var r=g.getBoundingClientRect();put(r.left,r.bottom-10)}}
addEventListener('mousemove',on);addEventListener('focusin',on);addEventListener('focusout',function(){t.style.display='none'})})();
"""


def summary_html(r, title, vid=""):
    r = norm_summary(r)
    E = lambda t: html.escape(str(t if t is not None else ""), quote=True)
    paras = lambda t: "".join(f"<p>{E(p.strip())}</p>" for p in re.split(r"\n+", str(t or "")) if p.strip())
    tl, st, v = r["timeline"], r.get("stats") or {}, r.get("visuals") or {}
    t0 = [parse_hms(x["start"]) for x in tl]

    def href(sec):
        if vid: return f"https://www.youtube.com/watch?v={vid}&t={int(sec)}s"
        k = max((i for i, a in enumerate(t0) if a <= sec), default=0)
        return f"#s{k + 1}"

    def tlink(t):
        m = re.fullmatch(r"\s*(\d+:\d\d:\d\d)(\s*[-~\u301c\uff5e]\s*\d+:\d\d:\d\d)?\s*", str(t or ""))
        if not m: return E(t)
        return f'<a class="t" href="{E(href(parse_hms(m.group(1))))}"{" target=_blank rel=noopener" if vid else ""}>{E(str(t).strip())}</a>'

    who = list(r.get("members") or st.get("who") or [])
    color = {n: f"var(--s{i + 1})" if i < 8 else "var(--s0)" for i, n in enumerate(who)}
    ink_on = lambda n: "#0b0b0b" if color.get(n) == "var(--s4)" else "#fff"
    dot = lambda n: f'<i style="background:{color.get(n, "var(--s0)")}"></i>'
    secs = []  # (id, 標題, 內容)
    add = lambda i, h, b: secs.append((i, h, b))

    add("sum", "整體摘要", paras(r.get("overview")) + ("<ul>" + "".join(f"<li>{E(k)}</li>" for k in r["keypoints"]) + "</ul>" if r["keypoints"] else ""))

    # ---- 統計圖 ----
    bins, size = st.get("bins") or [], st.get("size") or 60
    end = max(st.get("end") or 0, 1)
    L, W = 74, 916
    X = lambda s: L + (W - L) * min(s, end) / end
    step = next((s for s in (60, 120, 300, 600, 900, 1200, 1800, 3600, 7200, 14400) if end / s <= 9), 28800)
    rng = lambda b: f"{hms(b['t'])}~{hms(min(b['t'] + size, end))}"

    def axis(y0, y1):
        o = f'<line x1="{L}" x2="{W}" y1="{y1}" y2="{y1}" stroke="var(--axis)"/>'
        for k in range(int(end // step) + 1):
            x = X(k * step)
            o += f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{y0}" y2="{y1}" stroke="var(--grid)"/>' if k else ""
            o += f'<text x="{x:.1f}" y="{y1 + 17}" text-anchor="{"start" if not k else "end" if x > W - 16 else "middle"}">{hms(k * step)[:-3]}</text>'
        return o

    def bar(x, y, w, h, fill, rx=4):  # 上端圓角、底部平
        rx = min(rx, w / 2, h)
        return f'<path d="M{x:.1f} {y + h:.1f}V{y + rx:.1f}q0 {-rx:.1f} {rx:.1f} {-rx:.1f}H{x + w - rx:.1f}q{rx:.1f} 0 {rx:.1f} {rx:.1f}V{y + h:.1f}Z" fill="{fill}"/>'

    def colx(b):
        a, z = X(b["t"]), X(min(b["t"] + size, end))
        w = max(1.5, min(24, z - a - 2))
        return (a + z - w) / 2, w, a, z

    if len(bins) >= 3 and tl:
        laughs = sum(b["laugh"] for b in bins)
        rows = [("chars", "說話字數", "var(--s1)", "字")] + ([("laugh", "笑聲句數", "var(--s2)", "句")] if laughs >= 5 else [])
        H = 48 + len(rows) * 104 + 14
        o = '<text x="0" y="24">內容段落</text>'
        for i, x in enumerate(tl):
            a, z = X(parse_hms(x["start"])), X(parse_hms(x["end"]) if x.get("end") else end)
            w = max(z - a - 2, 1.5)
            tip = f"{i + 1}. {x['title']}\n{x['start']}~{x.get('end', '')}"
            o += (f'<a href="#s{i + 1}"><rect x="{a:.1f}" y="8" width="{w:.1f}" height="24" rx="{min(4, w / 2):.1f}" fill="var(--band)" data-t="{E(tip)}"/>'
                  + (f'<text class="v" x="{a + w / 2:.1f}" y="24" text-anchor="middle" pointer-events="none">{i + 1}</text>' if w >= 18 else "") + "</a>")
        y1 = 0
        for k, (key, name, col_, unit) in enumerate(rows):
            base_ = 58 + k * 104 + 74
            mx = max(b[key] for b in bins) or 1
            o += f'<text x="0" y="{base_ - 34}">{name}</text>'
            pk = max(bins, key=lambda b: b[key])
            for b in bins:
                h = 70 * b[key] / mx
                x, w, _, _ = colx(b)
                if h: o += bar(x, base_ - h, w, h, col_)
                if b is pk: o += f'<text class="v" x="{min(max(x + w / 2, L + 14), W - 14):.1f}" y="{base_ - h - 5:.1f}" text-anchor="middle">{b[key]:,}</text>'
            o += axis(base_, base_) if k == len(rows) - 1 else f'<line x1="{L}" x2="{W}" y1="{base_}" y2="{base_}" stroke="var(--axis)"/>'
            y1 = base_
        for b in bins:  # 滑鼠停在哪個時段都看得到數字
            _, _, a, z = colx(b)
            ts = [x["title"] for x in tl if parse_hms(x["start"]) < b["t"] + size and (parse_hms(x["end"]) if x.get("end") else end) > b["t"]]
            tip = rng(b) + f"\n說話 {b['chars']:,} 字" + (f"、笑聲 {b['laugh']} 句" if len(rows) > 1 else "") + "\n" + "\n".join(ts[:3])
            o += (f'<a href="{E(href(b["t"]))}"{" target=_blank rel=noopener" if vid else ""}><rect class="hit" x="{a:.1f}" y="40" width="{z - a:.1f}" height="{y1 - 40}" data-t="{E(tip)}"/></a>')
        d1, d2 = max(bins, key=lambda b: b["chars"]), max(bins, key=lambda b: b["laugh"])
        note = f"每格 {size // 60} 分鐘。說話最密集\uff1a{tlink(hms(d1['t']))} 起" + (f"\uff1b笑聲最多\uff1a{tlink(hms(d2['t']))} 起" if len(rows) > 1 else "") + "。"
        tb = "".join(f"<tr><td class=t>{rng(b)}</td><td>{b['chars']:,}</td>" + (f"<td>{b['laugh']}</td>" if len(rows) > 1 else "") + "</tr>" for b in bins)
        add("pace", "整場節奏", f'<p class="muted">{note}</p><div class="scroll"><svg viewBox="0 0 920 {H}" role="img" aria-label="整場節奏圖">{o}</svg></div>'
            + ('<p class="muted">笑聲依字幕文字計算\uff0c語音辨識常會省略笑聲\uff0c只供參考。</p>' if len(rows) > 1 else "")
            + f'<details><summary>數字</summary><div class="scroll"><table><tr><th>時段</th><th>說話字數</th>{"<th>笑聲句數</th>" if len(rows) > 1 else ""}</tr>{tb}</table></div></details>')

    tt = talk_total(st)
    tot = sum(x for _, x in tt)
    if tot:
        nm = lambda n: n or "不確定是誰"
        seg = "".join(f'<div style="flex:{x:.1f} 1 0;background:{color.get(n, "var(--s0)")};color:{ink_on(n) if n else "var(--ink)"}" tabindex="0" data-t="{E(nm(n))}\n{fmt_dur(x)}({x / tot * 100:.0f}%)">'
                      + (f"{x / tot * 100:.0f}%" if x / tot >= 0.07 else "") + "</div>" for n, x in tt if x)
        leg = '<div class="legend">' + "".join(f"<span>{dot(n)}{E(nm(n))}</span>" for n, x in tt if x) + "</div>"
        o, base_ = "", 150
        for b in bins:
            s_, y = sum(b["talk"].values()), base_
            if not s_: continue
            x, w, a, z = colx(b)
            ps = [(n, b["talk"].get(n, 0)) for n in list(st["who"]) + [""] if b["talk"].get(n, 0) * 140 / size > 0.5]
            sc = 140 / max(size, max(sum(q["talk"].values()) for q in bins))
            for i, (n, q) in enumerate(ps):
                h = q * sc; y -= h
                hh = max(h - (2 if i else 0), 0.6)  # 色塊之間留 2px
                c_ = color.get(n, "var(--s0)")
                o += bar(x, y, w, hh, c_) if i == len(ps) - 1 else f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{hh:.1f}" fill="{c_}"/>'
            tip = rng(b) + "\n" + "\n".join(f"{nm(n)} {q / s_ * 100:.0f}%" for n, q in sorted(b["talk"].items(), key=lambda z_: -z_[1]) if q)
            o += f'<a href="{E(href(b["t"]))}"{" target=_blank rel=noopener" if vid else ""}><rect class="hit" x="{a:.1f}" y="4" width="{z - a:.1f}" height="{base_ - 4}" data-t="{E(tip)}"/></a>'
        tb = "".join(f"<tr><td>{E(nm(n))}</td><td>{fmt_dur(x)}</td><td>{x / tot * 100:.0f}%</td></tr>" for n, x in tt if x)
        unk = next((x for n, x in tt if not n), 0) / tot
        add("talk", "誰說得多", f'<div class="seg" role="img" aria-label="說話比例">{seg}</div>{leg}<h3>各時段的說話時間</h3><div class="scroll"><svg viewBox="0 0 920 176" role="img" aria-label="各時段的說話時間">'
            + axis(8, base_) + f'<text x="0" y="{base_ - 66}">說話時間</text>' + o + "</svg></div>"
            + f'<p class="muted">依聲音判斷的說話者標註計算' + (f"\uff1b{unk * 100:.0f}% 的說話時間不確定是誰\uff08多人同時說話、太短或有背景音樂\uff09" if unk >= 0.005 else "") + "。</p>"
            + f'<details><summary>數字</summary><table><tr><th>成員</th><th>說話時間</th><th>比例</th></tr>{tb}</table></details>')

    # ---- 表格、流程圖、關係圖 ----
    for i, t in enumerate(v.get("tables") or [], 1):
        cell = lambda c: (dot(c) + E(c)) if c in color else tlink(c)
        add(f"tb{i}", t["title"] or "對照表", '<div class="scroll legend" style="display:block"><table><tr>' + "".join(f"<th>{E(c)}</th>" for c in t["columns"]) + "</tr>"
            + "".join("<tr>" + "".join(f"<td>{cell(c)}</td>" for c in row) + "</tr>" for row in t["rows"]) + "</table></div>")
    for i, f in enumerate(v.get("flows") or [], 1):
        add(f"fl{i}", f["title"] or "流程", '<ol class="flow">' + "".join(
            f'<li><div>{"<span>" + tlink(x["time"]) + "</span>" if x["time"] else ""}{E(x["text"])}</div><b></b></li>' for x in f["steps"]) + "</ol>")
    for i, f in enumerate(v.get("relations") or [], 1):
        add(f"re{i}", f["title"] or "關係圖", '<div class="rel"><div class="scroll">' + relation_svg(f["links"], color, E) + '</div><ol class="links">' + "".join(
            f'<li>{E(x["from"])} → {E(x["to"])}\uff1a{E(x["label"])}' + (f' <span class="muted">({tlink(x["time"])})</span>' if x["time"] else "") + "</li>" for x in f["links"]) + "</ol></div>")

    add("tl", "內容時間軸", '<div class="scroll"><table class="tl"><tr><th>#</th><th>時段</th><th>主題</th><th>內容摘要</th></tr>' + "".join(
        f'<tr id="s{i}"><td class=n>{i}</td><td class=t>{tlink(x["start"])}</td><td>{E(x["title"])}</td><td>{E(x.get("content"))}</td></tr>' for i, x in enumerate(tl, 1)) + "</table></div>")
    if r["setlist"]:
        add("set", f"歌單({len(r['setlist'])} 首)", '<div class="scroll"><table><tr><th>時間</th><th>曲名</th><th>原唱</th></tr>' + "".join(
            f'<tr><td>{tlink(x["start"])}</td><td>{E(x["title"])}</td><td>{E(x.get("artist"))}</td></tr>' for x in r["setlist"]) + "</table></div>")
    if r["themes"]:
        add("th", "主題分析", "".join(f"<h3>{i}. {E(t['title'])}" + (f' <span class="muted">({tlink(t["time"])} 起)</span>' if re.search(r"\d", t.get("time", "")) else "")
                                  + f"</h3>{paras(t.get('text'))}" for i, t in enumerate(r["themes"], 1)))
    for k, h in (("events", "突發事件與情緒高點"), ("daily", "生活趣事")):
        if r[k]: add(k, h, "<ul>" + "".join(f"<li>{tlink(x['time']) + ' ' if x.get('time') else ''}<b>{E(x['title'])}</b>\uff1a{E(x['text'])}</li>" for x in r[k]) + "</ul>")
    if r["observations"]: add("ob", "整體觀察", "<ul>" + "".join(f"<li><b>{E(o['label'])}</b>\uff1a{E(o['text'])}</li>" for o in r["observations"]) + "</ul>")
    ftab = lambda cols, rows: '<div class="scroll f"><table><tr>' + "".join(f"<th>{E(c)}</th>" for c in cols) + "</tr>" + "".join(
        "<tr>" + "".join(f"<td>{tlink(c) if i == len(row) - 1 else f'<b>{E(c)}</b>' if cols[i] == '項目' else E(c)}</td>" for i, c in enumerate(row)) + "</tr>" for row in rows) + "</table></div>"
    for k, h, cols, rows in fact_rows(r): add(k, h, ftab(cols, rows))
    qs = (r.get("facts") or {}).get("quote") or []
    if qs: add("quote", "語錄", "".join(f'<blockquote><p>{E("「" + x["text"].strip("「」") + "」")}</p><p class="muted" lang="ja">{E(x["src"])} · {tlink(x["time"])}</p></blockquote>' for x in qs))
    if r.get("unsure"):
        add("unsure", "尚未確認", '<p class="muted">AI 列出、但跟字幕對不上的內容\uff0c請聽過再採用。</p>' + ftab(["項目", "內容", "原因", "影片時間"], [[x["item"], x["text"], x["why"], x.get("time") or "—"] for x in r["unsure"]]))
    if r.get("checked"):
        add("ck", f"對照時間軸後修正的內容({len(r['checked'])} 條)", "<details><summary>看改了什麼</summary><ul>" + "".join(
            f"<li>{tlink(x['time'])} {E(x['why'])}<br><span class=muted>原本\uff1a{E(x['old'])}</span></li>" for x in r["checked"]) + "</ul></details>")
    order = ["sum", "set", "info", "plan", "th", "like", "quote", "goal", "events", "daily", "tb", "fl", "re", "ob", "unsure", "pace", "talk", "ck", "tl"]
    secs.sort(key=lambda x: order.index(re.sub(r"(?<=^tb|^fl|^re)\d+$", "", x[0])))
    head = split_id(title)[0]
    meta = (f"主播\uff1a{E(r['host'])} · " if r.get("host") else "") + f"整理\uff1a{E(r.get('created', ''))} · {E(r.get('model', ''))}" + (f" · FWhisperGUI {E(r['app'])}" if r.get("app") else "") + (f" · {SUM_TYPES[r['type']]}" + (f"「{E(r['game'])}」" if r.get("game") else "") if r.get("type") in SUM_TYPES else "") \
        + (f' · <a href="https://www.youtube.com/watch?v={vid}" target=_blank rel=noopener>YouTube</a>' if vid else "")
    mem = '<div class="legend">' + "".join(f"<span>{dot(n)}{E(n)}</span>" for n in who) + "</div>" if who else ""
    part = f'<p class="muted">有部分沒有整理成功({E("、".join(r["partial"]))}),請參考內容時間軸</p>' if r.get("partial") else ""
    return ('<!DOCTYPE html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{E(head)}</title><style>{REPORT_CSS}</style></head><body><main><h1>{E(head)}</h1><p class=\"muted\" style=\"margin:0\">{meta}</p>{mem}{part}"
            "<nav>" + "".join(f'<a href="#{i}">{E(h)}</a>' for i, h, _ in secs) + "</nav>"
            + "".join(f'<section id="{i}"><h2>{E(h)}</h2>{b}</section>' for i, h, b in secs)
            + f'<p class="muted">由語音辨識字幕整理\uff0c內容可能有誤。</p></main><div id="tip" role="status"></div><script>{REPORT_JS}</script></body></html>\n')


def relation_svg(links, color, E):
    """關係圖:人名排成一圈,箭頭 = 誰對誰;線上的編號對應下面的清單(同一方向的合成一條線)"""
    ns = list(dict.fromkeys(n for x in links for n in (x["from"], x["to"])))
    k = len(ns)
    H = 120 if k == 2 else 250 if k <= 4 else 400
    cx, cy, rx, ry = 460, H / 2, 300, H / 2 - 34
    ang = [math.pi, 0] if k == 2 else [-math.pi / 2 + 2 * math.pi * i / k + (-math.pi / 4 if k == 4 else 0) for i in range(k)]
    if k == 4: rx, ry = rx * 1.05, ry * 1.38
    pos = {n: (cx + rx * math.cos(a), cy + ry * math.sin(a)) for n, a in zip(ns, ang)}
    wid = {n: 44 + sum(14 if ord(c) > 0x2e7f else 8 for c in n) for n in ns}
    es, o, top = {}, "", ""
    for i, x in enumerate(links, 1): es.setdefault((x["from"], x["to"]), []).append(i)
    inside = lambda p, n, m: abs(p[0] - pos[n][0]) < wid[n] / 2 + m and abs(p[1] - pos[n][1]) < 18 + m
    for (a, b), nos in es.items():
        (x1, y1), (x2, y2) = pos[a], pos[b]
        d = math.hypot(x2 - x1, y2 - y1) or 1
        qx, qy = (x1 + x2) / 2 - (y2 - y1) / d * 52, (y1 + y2) / 2 + (x2 - x1) / d * 52
        f = lambda t: ((1 - t) ** 2 * x1 + 2 * t * (1 - t) * qx + t * t * x2, (1 - t) ** 2 * y1 + 2 * t * (1 - t) * qy + t * t * y2)
        ts = [t / 200 for t in range(201)]
        t0 = next((t for t in ts if not inside(f(t), a, 3)), 0)
        t1 = next((t for t in reversed(ts) if not inside(f(t), b, 5)), 1)
        if t1 <= t0: continue
        pts = [f(t0 + (t1 - t0) * j / 24) for j in range(25)]
        (ex, ey), (px_, py_) = pts[-1], pts[-3]
        u = math.hypot(ex - px_, ey - py_) or 1
        ux, uy = (ex - px_) / u, (ey - py_) / u
        c = color.get(a, "var(--s0)")
        o += f'<path d="M' + "L".join(f"{x:.1f} {y:.1f}" for x, y in pts[:-1]) + f'" fill="none" stroke="{c}" stroke-width="2"/>' \
             f'<path d="M{ex:.1f} {ey:.1f}L{ex - ux * 11 - uy * 5.5:.1f} {ey - uy * 11 + ux * 5.5:.1f}L{ex - ux * 11 + uy * 5.5:.1f} {ey - uy * 11 - ux * 5.5:.1f}Z" fill="{c}"/>'
        mx, my = f(t0 + (t1 - t0) * 0.36)
        t = "、".join(map(str, nos)); w = max(22, 12 + sum(12 if ch == "、" else 7.5 for ch in t))
        tip = f"{a} → {b}\n" + "\n".join(f"{i}. {links[i - 1]['label']}" for i in nos)
        top += f'<g tabindex="0" data-t="{E(tip)}"><rect x="{mx - w / 2:.1f}" y="{my - 11:.1f}" width="{w:.1f}" height="22" rx="11" fill="var(--card)" stroke="{c}" stroke-width="1.5"/>' \
               f'<text class="v" x="{mx:.1f}" y="{my + 4.5:.1f}" text-anchor="middle">{t}</text></g>'
    for n in ns:
        x, y = pos[n]
        top += f'<rect x="{x - wid[n] / 2:.1f}" y="{y - 18:.1f}" width="{wid[n]:.1f}" height="36" rx="18" fill="var(--band)"/>' \
               f'<circle cx="{x - wid[n] / 2 + 17:.1f}" cy="{y:.1f}" r="5" fill="{color.get(n, "var(--s0)")}"/><text class="nm" x="{x + 8:.1f}" y="{y + 5:.1f}" text-anchor="middle">{E(n)}</text>'
    return f'<svg viewBox="0 0 920 {H}" role="img" aria-label="關係圖">{o}{top}</svg>'


def save_summary(srt, r, names=None, srts=None, src=None):
    """寫入整理結果:.summary.json / .summary.md / .summary.html;沒有統計數字的舊結果先補算"""
    base = sub_base(srt)
    if not r.get("stats"):
        try:
            ss = srts or [srt]
            segs = load_multi_srt(ss)[0] if len(ss) > 1 else parse_srt(srt)
            lab = spk_labels(srt, segs) if len(ss) == 1 else None
            ms = {m["name"]: m for m in load_members()}
            r["stats"] = sum_stats(segs, lab, [ms.get(n) or new_member(n) for n in r.get("members") or []])
        except (OSError, ValueError): pass
    title = os.path.basename(base)
    write_text(base + ".summary.json", json.dumps(r, ensure_ascii=False, indent=1))
    write_text(base + ".summary.md", summary_md(r, title, names))
    write_text(base + ".summary.html", summary_html(r, title, vid_of(srts or [srt], src)))


def load_multi_srt(srts):
    """合併整理:同一場直播分成好幾個檔案時,依序接起來(後一個檔案的時間接在前一個的最後)"""
    segs, parts, off = [], [], 0.0
    for p in srts:
        ss = parse_srt(p)
        parts.append(dict(name=os.path.basename(p), start=hms(off)))
        for s in ss: segs.append(dict(s, start=s["start"] + off, end=s["end"] + off))
        if ss: off += ss[-1]["end"] + 1
    return segs, parts


def run_summary(srts, c, dict_path, log=print, cancel=None, pause=None, src=None, refix=None):
    """refix:補完待補項目後重新修正(dict:字幕裡的寫法 → 正確名稱,可以是空的);沿用上次各段的結果,只重跑受影響的段落"""
    """整理一個或多個字幕(合併整理);結果存在第一個字幕旁(.summary.json / .summary.md)"""
    srts = list(dict.fromkeys(main_srt(p) for p in srts))  # 選到雙語 / 標註字幕時改用原字幕
    segs, parts = load_multi_srt(srts) if len(srts) > 1 else (parse_srt(srts[0]), None)
    if not segs: raise AIError("字幕是空的")
    cache = AICache(srts[0] if len(srts) == 1 else srts[0] + "|" + "|".join(srts[1:]))
    ai = AI(summary_cfg(c), log, cancel, pause, cache)
    log(f"整理({ai.label()})...")
    reuse = None
    if refix is not None:
        try: old = json.load(open(sub_base(srts[0]) + ".summary.json", encoding="utf-8"))
        except (OSError, ValueError): old = None
        if old and old.get("maps") and old.get("type") in SUM_TYPES:
            c = dict(c, sum_type=old["type"], sum_game=old.get("game") or "", sum_host=c.get("sum_host") or old.get("host") or "")
            reuse = dict(old=old, fixes=dict(old.get("fixes") or {}, **{a: b for a, b in refix.items() if a and b}))
        else:
            log("上次的整理結果沒有記錄各段的中間結果(較舊的版本),改成全部重新整理")
    media = src or find_media(srts[0])
    col = collab_info(srts, c, media)
    labels = None
    if col["on"]:
        if len(srts) == 1 and col["ok"]:
            try: spk_auto(srts[0], segs, col["members"], media, log, cancel, c.get("spk_bi", True))
            except (AIError, OSError, ValueError) as e:
                if cancel and cancel.is_set(): raise
                log(f"標記說話者失敗({e})")
        labels = spk_labels(srts[0], segs) if len(srts) == 1 else [n for p in srts for n in spk_labels(p, parse_srt(p))]
        if len(labels) != len(segs): labels = None
        if not col["ok"]: log("成員名單還沒確認,整理時不使用標題猜的名字:" + "、".join(m["name"] for m in col["members"] if m not in (col.get("sure") or [])))
        col = collab_use(col)
    ctx = sum_context(ai, srts, segs, c, dict_path, src=src, chan=file_chan(srts[0], {}), log=log, col=col)
    names = [w for m in col["members"] for w in [m["name"], m["short"]] + m["nick"]] + known_names(dict_path)
    r = summarize(ai, segs, list(dict.fromkeys(names)), c, log=log, parts=parts, ctx=ctx, reuse=reuse, labels=labels)
    save_summary(srts[0], r, load_names(srts[0]), srts, media)
    if not (cancel and cancel.is_set()): cache.clear()
    return r


def names_path(srt):
    return sub_base(srt) + ".names.json"


def load_names(srt):
    try: return json.load(open(names_path(srt), encoding="utf-8"))
    except (OSError, ValueError): return None


def fmt_dur(sec):
    """經過時間:1:02:03 / 12:34"""
    sec = int(max(0, sec))
    return f"{sec // 3600}:{sec // 60 % 60:02d}:{sec % 60:02d}" if sec >= 3600 else f"{sec // 60}:{sec % 60:02d}"


def yt_time(sec):

    sec = int(sec)
    return f"{sec // 3600}:{sec // 60 % 60:02d}:{sec % 60:02d}" if sec >= 3600 else f"{sec // 60}:{sec % 60:02d}"


def youtube_chapters(timeline):
    """YouTube 章節格式:第一個一定是 0:00、至少 3 個、每個至少間隔 10 秒(不符合 YouTube 就不會顯示章節)"""
    items = sorted(((parse_hms(x.get("time") or x.get("start") or ""), x["title"].strip()) for x in timeline if x.get("title")),
                   key=lambda x: x[0])
    out = []
    for t, title in items:
        if out and t - out[-1][0] < 10: continue
        out.append([t, title])
    if not out or out[0][0] != 0:
        if out and out[0][0] < 10: out[0][0] = 0
        else: out.insert(0, [0, "開場"])
    return "\n".join(f"{yt_time(t)} {title}" for t, title in out), len(out) >= 3


def aifix_path(srt):
    return sub_base(srt) + ".aifix.json"


TASK_NAME = {"fix": "AI 校正", "tr": "翻譯", "summary": "整理"}


def file_chan(srt, tasks):
    """這個字幕的頻道(頻道專用術語用):tasks["chan"] = "auto"(依路徑與檔名判斷)/ "none"(不用頻道術語)/ 頻道鍵;
    tasks["src"] = 原始影音檔(轉錄後的 AI 後製會帶,路徑上常有頻道資料夾)"""
    ch = (tasks or {}).get("chan") or "auto"
    if ch == "none": return None
    if ch != "auto": return dict(key=ch)
    a, b = path_chan(srt), path_chan((tasks or {}).get("src") or "")
    return dict(site=a["site"] or b["site"], text=a["text"] + " " + b["text"])


def file_terms(dict_path, srt, tasks, log=None):
    """這個字幕要用的翻譯術語:修正字典的 .terms(依頻道挑選)+ 全域 glossary.txt"""
    allt = load_terms(dict_path) + [dict(src=a, dst=b, note="") for a, b in load_glossary()]
    info = file_chan(srt, tasks)
    use = active_terms(allt, info)
    g = game_find(load_games(dict_path), stream_title([srt], (tasks or {}).get("src")))
    if g and g["terms"]:  # 遊戲實況:標題 / 檔名有遊戲名稱或關鍵字時,遊戲名詞優先
        use = merge_terms(g["terms"], use)
        if log: log(f"  遊戲名詞:「{g['name']}」({len(g['terms'])} 條)")
    chs = term_channels([t for t in use if t.get("ch")])
    if log and chs:
        log(f"  頻道專用術語:{'、'.join(chan_label(c) for c in chs)}({sum(1 for t in use if t.get('ch'))} 條)")
    return use


def text_sig(segs):
    return hashlib.sha1(srt_text(segs).encode("utf-8")).hexdigest()


def run_ai_tasks(srt, c, tasks, dict_path, log=print, cancel=None, pause=None):
    """對一個字幕檔執行 AI 後製;tasks = {"fix": off/suggest/auto, "tr": bool, "summary": bool}
    每一項分開執行,一項失敗不影響其他項;做過的 AI 請求記在 aiwork,出錯或停止後重跑會沿用。
    回傳 dict(made=[產生 / 修改的檔案], errors={項目: 錯誤訊息}, partial=整理是否用拼接的結果)"""
    if main_srt(srt) != srt: srt = main_srt(srt); log(f"  改用原字幕:{os.path.basename(srt)}")
    segs = parse_srt(srt)
    if not segs: raise AIError("字幕是空的")
    base, made, errors, info = sub_base(srt), [], {}, {}
    names = known_names(dict_path)
    cache = AICache(srt)
    if cache.calls:
        log(f"  找到上次未完成的 AI 後製紀錄({len(cache.calls)} 個已完成的請求),做過的部分直接沿用")
    ai = AI(c, log, cancel, pause, cache)
    name = os.path.basename(srt)
    media = (tasks or {}).get("src") or find_media(srt)
    if tasks.get("collab"): c = dict(c, collab=tasks["collab"])
    col = collab_info([srt], c, media)
    if col["on"]:  # 多人連動:修正指定的聽錯寫法、標記說話者(要在翻譯與整理之前)
        log(f"  多人連動({col['how']}):" + ("、".join(m["name"] for m in col["members"]) or "還不知道有誰") + ("" if col["ok"] else "(名單還沒確認,標題猜的名字先不採用)"))
        col = collab_use(col)
        names = list(dict.fromkeys([w for m in col["members"] for w in [m["name"], m["short"]] + m["nick"]] + names))
        orig, before = base + ".orig.srt", srt_text(segs)
        n = fix_heard(segs, col["members"])
        if n:
            if not os.path.exists(orig): write_text(orig, before); made.append(orig)
            write_text(srt, srt_text(segs)); made.append(srt); made.extend(sync_siblings(srt, segs))
            log(f"  修正聽錯的名字:{n} 段")
        if col["ok"]:
            try:
                n = spk_auto(srt, segs, col["members"], media, log, cancel, c.get("spk_bi", True))
                if n is not None: log(f"  說話者:標註 {n} / {len(segs)} 段,其他不確定的沒有標註")
            except (AIError, OSError, ValueError) as e:
                if cancel and cancel.is_set(): return dict(made=made, errors={k: "已停止" for k in TASK_NAME if tasks.get(k) not in (None, False, "off")}, partial=False)
                log(f"  標記說話者失敗({e}),其他項目繼續")

    hm = None if col["on"] else host_member([srt], media, (c.get("sum_host") or "").strip())[0]
    ppl = [hm, *mentioned(segs, hm)] if hm else []
    if hm and any(hm["wrong"].values()):
        orig, before = base + ".orig.srt", srt_text(segs)
        n = fix_heard(segs, [hm])
        if n:
            if not os.path.exists(orig): write_text(orig, before); made.append(orig)
            write_text(srt, srt_text(segs)); made.append(srt); made.extend(sync_siblings(srt, segs))
            log(f"  修正主播名字聽錯的寫法:{n} 段(原始字幕保留為 .orig.srt)")

    def do_fix():
        if tasks["fix"] == "auto" and cache.meta.get("fix_done") == text_sig(segs):
            return log("  AI 校正上次已經完成並套用,略過")
        log(f"  AI 校正 {name}({ai.label()})...")
        fx = ai_fix(ai, [flat(s["text"]) for s in segs], names,
                    progress=lambda k, n: log(f"  校正 {k}/{n} 批") if n > 1 and k < n else None, members=col["members"] or ppl)
        if tasks["fix"] == "auto":
            sw = [f for f in fx if f.get("swap")]
            if sw: log(f"  有 {len(sw)} 句想改成讀音不像的專有名詞,沒有採用(可能是修正字典用錯了):" + "、".join(f"{f['old'][:12]}→{f['new'][:12]}" for f in sw[:3]))
        # 自動套用的只有有把握的(讀音相近、沒有動到人名與專有名詞),其他列為建議,在校對視窗邊聽邊確認
        real = [f for f in fx if f["new"] and (tasks["fix"] != "auto" or not f.get("why"))]
        p = aifix_path(srt)

        def save_sug(rows):
            items = [dict(start=segs[f["i"]]["start"], old=segs[f["i"]]["text"], new=f["new"], unsure=f["unsure"], why=f.get("why", "")) for f in rows]
            write_text(p, json.dumps(dict(model=ai.label(), created=datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
                                          items=items), ensure_ascii=False, indent=1))
            made.append(p)
        if tasks["fix"] == "auto":
            if real:
                orig = base + ".orig.srt"
                if not os.path.exists(orig): shutil.copy2(srt, orig); made.append(orig)  # 第一次自動校正前的原始字幕
                for f in real: segs[f["i"]]["text"] = f["new"]
                write_text(srt, srt_text(segs)); made.append(srt)
                made.extend(sync_siblings(srt, segs))
            rest = [f for f in fx if not any(f is x for x in real)]
            if rest: save_sug(rest)
            elif os.path.exists(p): os.remove(p)  # 上次留下的舊建議
            cache.set_meta(fix_done=text_sig(segs))  # 已套用:之後續行不要再對改過的字幕校正一次
            log(f"  AI 校正:自動套用 {len(real)} 處" + (f",另有 {len(rest)} 條沒把握的列為建議(校對視窗「AI 校正建議」可以邊聽邊確認)" if rest else "")
                + (f";原始字幕保留為 {os.path.basename(base)}.orig.srt" if real else ""))
        else:
            save_sug(fx)
            log(f"  AI 校正:{len(real)} 處建議、{len(fx) - len(real)} 句可疑,開啟校對視窗即可逐條確認")

    def do_tr():
        tl, eng = c.get("tl", "zh-TW"), c.get("tr_engine", "ai")
        texts = [flat(s["text"]) for s in segs]
        log(f"  翻譯成{TL_NAME.get(tl, tl)}({ {'google': 'Google 翻譯', 'deepl': 'DeepL'}.get(eng) or ai.label()})...")
        prog = lambda k, n: log(f"  翻譯 {k}/{n} 批") if n > 2 and k < n and k % 5 == 0 and k else None
        p, keep = base + ".bi.srt", None
        if tasks.get("tr_keep") and os.path.exists(p):  # 校對後更新:原文沒改的句子沿用原本的譯文
            keep = [t if t or s.strip() else " " for t, s in zip(bi_match(segs, parse_srt(p), label_names(srt)), texts)]
            log(f"  沿用 {sum(1 for t in keep if t)} 句原本的譯文,翻譯 {sum(1 for t in keep if not t)} 句")
        todo = [i for i in range(len(texts)) if not (keep and keep[i])]
        if keep and not todo: trs = keep
        elif eng in ("google", "deepl"):
            part = [texts[i] for i in todo]
            part = (google_translate(part, tl, cancel, prog, pause) if eng == "google"
                    else deepl_translate(part, tl, c.get("deepl_key"), cancel, prog, pause))
            trs = [t or "" for t in keep] if keep else [""] * len(texts)
            for i, t in zip(todo, part): trs[i] = t
        else:
            gl = file_terms(dict_path, srt, tasks, log)
            trs = ai_translate(ai, texts, tl, member_terms(col["members"], gl) + gl, names, c.get("tr_style", ""), prog, keep)
            if col["members"] and tl.startswith("zh"):  # 音譯的名字改回原文(モニ卡 → モニカ);術語表有指定譯名的成員不動
                ms = [m for m in col["members"] if not any(gnorm(w) == gnorm(g["src"]) for w in member_words(m) for g in gl)]
                for i in todo: trs[i] = unify_names(trs[i], ms, full=False, skip=texts[i])
        trs = [t.strip() for t in trs]
        if tl == "zh-TW":
            new = to_trad([trs[i] for i in todo], [m["name"] for m in col["members"]])
            for i, t in zip(todo, new): trs[i] = t
        write_text(p, bilingual_srt(segs, trs, spk_labels(srt, segs) if c.get("spk_bi", True) else None)); made.append(p)
        bad = [i for i, (t, s) in enumerate(zip(trs, texts)) if not t and s.strip()]
        miss = len(bad)
        log(f"  雙語字幕:{os.path.basename(p)}({len(trs) - miss}/{len(trs)} 段有譯文"
            + (f",{miss} 段 AI 沒翻好,只顯示原文" if miss else "") + ")")
        for i in bad[:20]: log(f"    沒翻好:第 {i + 1} 段 [{hms(segs[i]['start'])}] {texts[i][:40]}")
        if miss > 20: log(f"    ...還有 {miss - 20} 段")

    def do_sum():
        sai = AI(summary_cfg(c), log, cancel, pause, cache)  # 可另外指定整理用的模型
        log(f"  整理 {name}({sai.label()})...")
        ctx = sum_context(sai, [srt], segs, c, dict_path, src=(tasks or {}).get("src"), chan=file_chan(srt, tasks), log=lambda t: log("  " + t), col=col)
        if ctx["type"] == "game" and ctx["game"] and not ctx["game_known"]:
            log(f"  (可以在整理視窗按「遊戲名詞...」確認「{ctx['game']}」的專有名詞,之後整理與翻譯會更準)")
        r = summarize(sai, segs, names, c, log=lambda t: log("  " + t), ctx=ctx, labels=spk_labels(srt, segs) if col["on"] else None)
        save_summary(srt, r, load_names(srt), src=media)
        made.append(base + ".summary.md")
        info["partial"] = bool(r.get("partial"))
        td = summary_todos(r, c, dict_path, srt, media)
        if td: log(f"  待補 {len(td)} 項(" + "、".join(sorted({TODO_KIND[x['kind']] for x in td})) + "),做完後會列出待補清單")
        log(f"  整理完成:{os.path.basename(base)}.summary.md、.summary.html(內容時間軸 {len(r['timeline'])} 段、重點 {len(r['keypoints'])} 條"
            + (f"、主題 {len(r['themes'])} 個" if r["layout"] == "full" else "") + (f"、歌單 {len(r['setlist'])} 首" if r.get("setlist") else "") + ")"
            + (f";{'、'.join(r['partial'])}沒有整理成功" if r.get("partial") else ""))

    for key, fn, on in (("fix", do_fix, tasks.get("fix", "off") != "off"), ("tr", do_tr, tasks.get("tr")),
                        ("summary", do_sum, tasks.get("summary"))):
        if not on: continue
        if cancel and cancel.is_set(): errors[key] = "已停止"; continue
        t_task = time.time()
        try:
            fn()
            log(f"  {TASK_NAME[key]}用了 {fmt_dur(time.time() - t_task)}")
        except Exception as e:
            stop = cancel is not None and cancel.is_set()
            errors[key] = "已停止" if stop else (str(e) if isinstance(e, AIError) else f"{type(e).__name__}: {e}")
            if not stop: log(f"  {TASK_NAME[key]}失敗:{errors[key]}")
    if cache.hits: log(f"  (沿用上次的結果 {cache.hits} 批,沒有重新呼叫 AI)")
    if errors:
        if any(v != "已停止" for v in errors.values()) or cancel and cancel.is_set():
            log("  沒完成的部分已記錄,之後按「繼續未完成」會從中斷處接著做")
    else:
        cache.clear()  # 全部完成:刪除續行紀錄
    return dict(made=made, errors=errors, partial=info.get("partial", False))


# ---------- 版本、更新內容、檢查更新 ----------
APP_VERSION = "20261231"
UPDATE_REPO = "kaminomono/FWhisperGUI"  # GitHub Release 的位置,可在「檢查更新」視窗修改
# 更新內容(新的在前);level:important 重要(修正會出錯、影響使用的問題)/ normal 一般 / minor 小調整
CHANGELOG = [
    dict(version="20261231", level="important", items=[
        "摘要不再把主播寫成兩個人(自己和自己見面、被自己邀請):從音檔標籤讀頻道名稱與概要欄認出主播,認不出來時開始前先問",
        "新增「主播與人名...」:列出字幕裡的稱呼,可以聽例句、從 YouTube 頻道的影片標題查正確寫法,確認一次後同一個頻道自動沿用;摘要不再在名字後面加括號猜本名",
        "AI 校正只自動套用讀音相近、沒有動到人名與專有名詞的修改,其他列為建議並寫出原因",
        "校正建議可以邊聽邊比對(標出改了哪些字、連前後句播放、直接改寫後採用);字典、術語建議與可疑句也可以播放",
        "整理的版面重新安排:重點資訊與近期安排的表格、主題、喜好、語錄、目標排在前面,時間軸移到最後;每一條都對照字幕原句,對不上的列在「尚未確認」",
        "整理每一步都檢查語言,整段英文或日文會重做或翻譯;岩、台不再被換成巖、臺",
        "字典 / 術語建議與可疑句不再寫進摘要檔,只留在視窗;互相矛盾、讀音不像的建議不列出",
        "摘要會寫明是用哪個版本、哪個模型整理的"]),
    dict(version="20261230", level="normal", items=[
        "聲音樣本可以從單人說話的音檔或影片新增(成員表「從單人音檔新增聲音樣本...」):自動找出主要說話的人,試聽確認後儲存;一次可以加好幾個檔案,不需要先有字幕",
        "單人直播的校對視窗新增「加入聲音樣本...」;多人連動的名單會列出還缺誰的樣本,大家都有了就能直接「自動標註整份字幕」",
        "成員表「聲音樣本...」可以看每個樣本的來源,刪掉不對的;同一個檔案重複加入時會換掉舊的"]),
    dict(version="20261226v2", level="important", items=[
        "整理多了網頁版報告(.summary.html,整理視窗「開啟圖表版」):整場節奏、說話比例、對照表格、流程圖 / 關係圖,時間點可以連到 YouTube;.md 也有表格與 Mermaid 圖",
        "修正多人連動把影片 ID 的一部分當成名字(モニカ・メロデ-7R、cHYMzk):檔名後面有 _converted 等字尾也認得出 ID;名單沒確認時開始前先問,猜的名字不寫進摘要",
        "成員改名後,說話者標註和已經整理好的摘要一起改,不用重跑;確認名單時先列出還沒歸戶的暱稱",
        "選到 .bi.srt / .spk.srt 時自動改用原字幕和它的說話者標註,譯文不再混進摘要",
        "名字的音譯、混合文字(莫妮卡、モニ卡、しゅuri、グリミィベ亞)自動改回本名;翻譯時成員的名字保留日文",
        "整理寫成日文的段落自動翻成中文,也會抓出俄文、泰文等混進來的文字;日文句子不再被簡轉繁改到",
        "多人連動整理完會對照時間軸檢查「誰做的、誰對誰」,寫反的自動修正並列出改了什麼"]),
    dict(version="20261226", level="important", items=[
        "多人連動:依聲音標出誰在說話(校對視窗「說話者...」),輸出 .spk.srt,雙語字幕也可以標註;不確定的不標註,可以逐句修改(Alt+數字)",
        "多人連動的整理:寫出是哪一位說的、做的,不再全部寫成「主播」;暱稱與聽錯的寫法歸到同一個人(成員表),摘要一律用本名",
        "多人連動可以選自動 / 開啟 / 關閉;還沒確認的成員名單與聲音樣本會列在「待補清單」",
        "修正字典看起來是別人的時候,開始前先提醒;AI 校正不會再把人名換成讀音不像的另一個名字",
        "整理與翻譯混進簡體字、韓文、英文單字時自動轉換或改寫",
        "補回 20261222v7 重寫的辨識幻覺過濾(20261223、20261225 漏掉了,又用回舊的規則)",
        "輸出資料夾旁邊新增「開啟」;各視窗的取消 / 關閉統一放在最右邊"]),
    dict(version="20261225", level="important", items=[
        "修正 AI 翻譯卡在同一句、按「繼續未完成」也一直失敗:只附上這幾句有出現的專有名詞、限制 AI 回覆的行數、重試時換問法;"
        "真的翻不出來的句子先留空並繼續翻完,最後列出是哪幾段",
        "AI 連線中斷(WinError 10054 等)時自動重新連線,llama-server 已結束就重新啟動後接著做;當時的紀錄留在 llama.log.crash.txt",
        "校對視窗:字幕存檔後雙語字幕變成舊的時會提醒,按「更新雙語字幕」只重翻改過的句子,其他譯文保留",
        "「AI 設定」按鈕不再被過長的模型名稱擠掉;「辨識模型清單」與「AI 設定」的關閉 / 取消按鈕移到最右邊"]),
    dict(version="20261223", level="normal", items=[
        "歌詞資料夾也讀得到 .srt、.vtt、.ass / .ssa(以及原本的 .txt、.lrc):只取歌詞文字;雙語或附羅馬拼音的檔案只留原文那一行"]),
    dict(version="20261222v7", level="normal", items=[
        "辨識幻覺過濾重寫:改用語速判斷(這段時間內說不說得出這麼多字),片尾問候的各種說法也認得出來",
        "「えー……」「すごい！！！」這類連續標點不再被當成符號過多"]),
    dict(version="20261222v6", level="normal", items=[
        "「加入網址」新增工具設定:yt-dlp 與 deno 各自指定位置(deno 預設跟 yt-dlp 放一起),旁邊有「下載」「更新」按鈕(GitHub 官方檔案,核對雜湊)",
        "抓 YouTube 時自動使用 deno(新版 yt-dlp 解簽章需要);安裝環境改裝 yt-dlp[default]"]),
    dict(version="20261222v5", level="normal", items=[
        "補歌詞視窗新增「搜尋歌詞」:用瀏覽器搜尋「歌手 歌名 歌詞」,找到後貼上再存進歌詞資料夾"]),
    dict(version="20261222v4", level="normal", items=[
        "歌詞檔名改成「歌手 - 歌名.txt」:同名不同歌手的歌分得開,會依歌單的原唱找對的那份;舊的「歌名 - 歌手.txt」「歌名.txt」也還讀得到"]),
    dict(version="20261222v3", level="normal", items=[
        "歌單解析放寬:YouTube 留言常見的「[00:06:28](網址) ~ [00:10:14](網址) 01| 曲名(讀音) | 歌手」直接貼就能讀;"
        "時間在行中任何位置都可以,曲名 / 歌手後面的英文、羅馬拼音讀音自動拿掉",
        "「歌單...」可以從影片的留言 / 概要欄找觀眾整理的歌單(yt-dlp,不下載影片),選一個確認後匯入",
        "AI 判斷的歌單會列進待補,一次確認 / 修改曲名、原唱、時間後存成歌單",
        "整理的說明文字不再提 live-caption(live-caption 已移除摘要功能)"]),
    dict(version="20261222v2", level="important", items=[
        "主播身分錨定:從標題「｜名前」或 .info.json 的頻道名稱找出主播,整理時告訴 AI 字幕裡的主播名字(VTuber 常用名字自稱)就是主播本人,"
        "AI 工具、軟體、其他人要和主播分開",
        "歌名防幻覺:曲名只用歌單、主播 / 聊天室說出的或百分之百確定的,不准從歌詞片段猜;唱歌的段落不描述歌詞",
        "匯入歌單:貼上確認過的時間戳歌單(YouTube 留言、概要欄或表格),整理直接採用;已整理過的按「重新修正」只重跑有歌的段落",
        "整理新增「突發事件與情緒高點」「生活趣事」兩個區塊(完整版);整體摘要一定涵蓋情緒起伏最大的事件,保留金額、數量與作品 / 活動名稱"]),
    dict(version="20261222", level="important", items=[
        "顯示運行時間:轉錄、AI 後製、整理進行中即時顯示已執行多久,完成時寫出總時間(轉錄另外顯示幾倍速,AI 後製列出各項用了多久)",
        "待補清單:整理完列出需要補的資料(歌曲的曲名 / 原唱 / 歌詞、還沒有遊戲名詞的遊戲、摘要裡聽不清楚的名稱);"
        "AI 後製做完會跳出清單,整理視窗有「待補」分頁",
        "曲名、原唱直接改進歌單與時間軸;遊戲名詞與正確名稱補完後按「重新修正」,只重跑受影響的段落,不用整場重新整理"]),
    dict(version="20261221v4", level="normal", items=[
        "修正「AI 設定」視窗的捲軸捲不到底(下面的整理設定、遊戲名詞、歌詞資料夾、其他要拉長視窗才看得到)"]),
    dict(version="20261221v3", level="normal", items=[
        "「頻道區段...」:用表單選平台、填頻道名稱 / @handle,把術語加到那個頻道的區段(與 live-caption 共用);在 AI 設定、字典編輯器、翻譯術語表視窗都找得到",
        "「遊戲名詞...」按鈕移到「編輯翻譯術語表」旁邊,字典編輯器也可以直接開啟"]),
    dict(version="20261221v2", level="important", items=[
        "整理加入「直播類型」(雜談 / 歌回 / 遊戲 / ASMR):依標題、檔名、資料夾的關鍵字判斷,判斷不出來讓 AI 看字幕決定;整理視窗可以手動改",
        "遊戲實況:新增「遊戲名詞」(字典名稱.games),標題 / 檔名有遊戲名稱或關鍵字時,整理與 AI 翻譯都用裡面的譯名;"
        "可以讓 AI 先找出角色名、地名等候選,確認後加入(聽錯的寫法也能順便加入修正字典)",
        "歌回:整理產生歌單(時間 + 曲名 + 原唱),可以複製;「補歌詞」把歌詞資料夾裡(或貼上)的歌詞逐句對齊到字幕,逐首確認後採用",
        "ASMR:收集散落在 ASMR 之間的雜談,不再只整理開頭和結尾",
        "整理的寫作要求:主播稱呼統一(可指定,或用術語表的頻道名稱)、細節寫實際名稱不用泛稱、提煉主播的想法與價值觀(整體觀察新增「想法與價值觀」)"]),
    dict(version="20261221", level="important", items=[
        "整理全面改版(與 live-caption 相同):整體摘要、重點、內容時間軸(起訖時間 + 段落內容)、主題分析、整體觀察;可選完整版 / 精簡版與詳細程度",
        "整理的提示詞預設依模型大小自動選擇(小 / 中大型 / 雲端),可以加補充要求或自訂提示詞;本機 AI context 不夠時自動先濃縮",
        "整理可以另選模型:本機內建啟動可換用另一個 .gguf,雲端可換另一個模型名稱",
        "合併整理:同一場直播分成好幾個檔案時,可以一起整理(時間接續)",
        "字典 / 術語建議改成另外的選用步驟(整理視窗的「找字典 / 術語建議」),整理本身更快",
        "翻譯術語表支援頻道專用區段 [頻道 平台|名稱|@handle 或 ID](與 live-caption 共用):依資料夾 / 檔名自動判斷,或在 AI 後製時手動選",
        "術語比對忽略大小寫、全形 / 半形、半形片假名與網址",
        "AI 翻譯:短句多帶前文、避免重複上一句的內容",
        "Haas-JA 改用 v1.5(需要 speech.cpp 0.20.0 以上,太舊時暫用 v1.0 並提示更新),新增「去除贅詞」;保留 haas-ja-v1.0",
        "辨識模型清單與 live-caption 相同:每天檢查線上清單(模型出新版時不必更新程式),可以自訂模型(「模型清單...」)"]),
    dict(version="20261219", level="important", items=[
        "修正長直播「整理」在最後合併時失敗(本機 AI 的 context 不夠,回覆被截斷):依 context 長度控制每次送出的量,名詞對照表只放常出現的",
        "整理的最後合併失敗時,改用分段整理拼接,不再整個失敗",
        "AI 後製可以中斷續行:出錯或按停止後再執行,做過的批次直接沿用;新增「繼續未完成」按鈕",
        "新增「暫停」:轉錄在目前這一段完成後停住,AI 後製在目前這一批回應後停住",
        "AI 後製分別顯示校正 / 翻譯 / 整理的結果,其中一項失敗不影響其他項",
        "翻譯會檢查沒翻到、照抄原文、多了【】標記的行,自動重試;仍沒翻好的留空",
        "AI 校正不再列出只改全形 / 半形、空格、標點的建議",
        "AI 回覆格式不對時,原始回覆記錄在 ai_debug.log"]),
    dict(version="20261218v5", level="normal", items=[
        "翻譯術語表改用修正字典旁的「名稱.terms」(與 live-caption 共用),字典編輯器新增「翻譯術語表」編輯頁",
        "整理會列出「術語建議」,勾選後加入翻譯術語表;可以直接開啟 live-caption 字幕存檔的整理結果",
        "字幕搜尋自動找到 live-caption 的字幕存檔資料夾,可一併搜尋",
        "字典規則與 live-caption 一致:會匹配空字串的正規式不會生效(之前轉錄時會在每個字之間插入)",
        "新增檢查更新(GitHub Release)、一鍵更新與更新內容"]),
    dict(version="20261218v4", level="normal", items=[
        "新增 AI 後製:AI 校正(產生建議或自動套用)、雙語字幕翻譯(AI / Google / DeepL)、整理摘要 / 重點 / YouTube 章節",
        "AI 來源支援本機 llama-server(可自動啟動、閒置自動關閉)與 OpenAI 相容 / Claude / Gemini API",
        "校對視窗以紫色標示 AI 校正建議,可逐條或全部採用、略過,Ctrl+Z 可復原",
        "擴充元件可下載 llama-server(與 live-caption 共用)"]),
    dict(version="20261218v3", level="normal", items=[
        "新增人聲分離(Kim_Vocal_2)與辨識用自動增益",
        "新增擴充辨識引擎 Cohere Transcribe 2(Nano / 2B)與 Haas-JA",
        "新增模型比較測試,產生可邊聽邊比對的 HTML 報告",
        "停止轉錄時一併結束擴充引擎的辨識服務"]),
    dict(version="20261218v2", level="normal", items=[
        "校對視窗可用其他模型重新辨識單一段落(Ctrl+R)",
        "新增字幕全文搜尋、加入網址(yt-dlp)、直接使用影片既有字幕"]),
    dict(version="20261218", level="normal", items=[
        "過濾 Whisper 辨識幻覺、把沒講完的句子接起來、新增 kotoba-whisper-v2.0",
        "低優先序執行、誤聽建議、字典編輯器純文字模式"]),
    dict(version="20261114v5", level="important", items=[
        "修正中文 / 日文輸入法打「...」會消失的問題",
        "校對視窗可暫停 / 繼續、拖曳進度、直接修改開始與結束時間",
        "依螢幕大小與縮放調整視窗,放不下時可以捲動"]),
    dict(version="20261114v4", level="normal", items=["存檔不再產生 .bak,改用復原 / 重做;校對音量可調到 400% 並可自動音量"]),
    dict(version="20261114v3", level="normal", items=["自動斷句(切長句、合併短句)、逐字時間 JSON、校對時分割 / 合併"]),
    dict(version="20261114v2", level="normal", items=["校對視窗可從清單、拖曳開啟,上一個 / 下一個檔案"]),
    dict(version="20261114", level="normal", items=["修正字典表格編輯器、拖曳加入檔案"]),
    dict(version="20261110v2", level="normal", items=["熱詞、修正字典、字幕校對視窗"]),
    dict(version="20261110", level="important", items=["轉錄穩定性:中途保留部分字幕、GPU 失敗改用 CPU、顯示卡記憶體不足自動降批次"]),
]
LEVEL_NAME = {"important": "重要", "normal": "一般", "minor": "小調整"}


def ver_key(v):
    """版本號 YYYYMMDD、YYYYMMDDv2…(也接受 v 開頭的 tag、_v2 寫法)→ 可比較的 (日期, 第幾版);認不出來回傳 None"""
    m = re.search(r"(\d{8})(?:[_-]?v(\d+))?", str(v or ""))
    return (int(m.group(1)), int(m.group(2) or 1)) if m else None


def newer(a, b):
    ka, kb = ver_key(a), ver_key(b)
    return bool(ka and kb and ka > kb)


def changelog_text(since=None):
    """更新內容的文字;since = 只列出比這個版本新的"""
    out = []
    for e in CHANGELOG:
        if since and not newer(e["version"], since): continue
        out.append(f"■ {e['version']}({LEVEL_NAME.get(e['level'], '')})")
        out += [f"  • {x}" for x in e["items"]]
        out.append("")
    return "\n".join(out).strip()


def latest_release(repo, timeout=15):
    """GitHub 最新 Release:回傳 dict(tag, notes, url, asset, size, sha256);API 被擋時改看 releases/latest 轉址"""
    try:
        j = http_json(f"https://api.github.com/repos/{repo}/releases/latest", None,
                      {"Accept": "application/vnd.github+json"}, timeout)
    except AIError as e:
        if getattr(e, "status", 0) == 404: raise AIError(f"找不到 {repo} 的 Release(repo 名稱錯誤,或還沒發布過)")
        raise
    assets = j.get("assets") or []
    # 優先 FWhisperGUI*.exe,其次含 exe 的 zip
    a = next((x for x in assets if re.match(r"(?i)fwhispergui.*\.exe$", x.get("name", ""))), None) \
        or next((x for x in assets if x.get("name", "").lower().endswith(".exe")), None) \
        or next((x for x in assets if x.get("name", "").lower().endswith(".zip")), None)
    d = (a or {}).get("digest") or ""
    return dict(tag=j.get("tag_name", ""), notes=j.get("body") or "", url=j.get("html_url") or f"https://github.com/{repo}/releases",
                asset=(a or {}).get("browser_download_url"), name=(a or {}).get("name"), size=(a or {}).get("size") or 0,
                sha256=d[7:].lower() if d.startswith("sha256:") else None)


def download_update(rel, progress=None, cancel=None):
    """下載新版到 APP_DIR\\update,核對大小與 SHA256;zip 會解出裡面的 exe;回傳新 exe 的路徑"""
    import hashlib, zipfile
    d = os.path.join(APP_DIR, "update")
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    dst = os.path.join(d, rel["name"])
    h = hashlib.sha256()
    req = urllib.request.Request(rel["asset"], headers={"User-Agent": "FWhisperGUI"})
    with urllib.request.urlopen(req, timeout=60) as r, open(dst, "wb") as f:
        total, done = int(r.headers.get("Content-Length") or rel.get("size") or 0), 0
        while True:
            if cancel and cancel.is_set(): raise AIError("已取消")
            b = r.read(1 << 20)
            if not b: break
            f.write(b); h.update(b); done += len(b)
            if progress: progress(done, total)
    if rel.get("size") and os.path.getsize(dst) != rel["size"]: raise AIError("下載的檔案大小不符,請重試")
    if rel.get("sha256") and h.hexdigest() != rel["sha256"]: raise AIError("下載的檔案雜湊不符,已取消更新")
    if dst.lower().endswith(".zip"):
        with zipfile.ZipFile(dst) as z:
            names = [n for n in z.namelist() if n.lower().endswith(".exe")]
            if not names: raise AIError("壓縮檔裡沒有 exe")
            pick = next((n for n in names if "fwhispergui" in n.lower()), names[0])
            out = os.path.join(d, "FWhisperGUI.new.exe")
            with z.open(pick) as src, open(out, "wb") as f: shutil.copyfileobj(src, f)
        return out
    return dst


def ps_quote(s):
    return "'" + str(s).replace("'", "''") + "'"


def write_updater(new_exe, target, pid):
    """產生更新用的 PowerShell 腳本:等本程式結束 → 舊 exe 改名 .old → 換上新版 → 重新開啟;失敗時換回舊版"""
    p = os.path.join(APP_DIR, "update", "update.ps1")
    s = f"""$ErrorActionPreference = 'Stop'
$exe = {ps_quote(target)}
$new = {ps_quote(new_exe)}
$old = $exe + '.old'
try {{ Wait-Process -Id {int(pid)} -Timeout 60 -ErrorAction SilentlyContinue }} catch {{}}
Start-Sleep -Milliseconds 800
$moved = $false
for ($i = 0; $i -lt 30 -and -not $moved; $i++) {{
  try {{
    if (Test-Path -LiteralPath $old) {{ Remove-Item -LiteralPath $old -Force }}
    Move-Item -LiteralPath $exe -Destination $old -Force
    $moved = $true
  }} catch {{ Start-Sleep -Seconds 1 }}
}}
if (-not $moved) {{
  Add-Type -AssemblyName PresentationFramework
  [System.Windows.MessageBox]::Show('更新失敗:FWhisperGUI.exe 仍在使用中,請關閉後再試一次。', 'FWhisperGUI 更新') | Out-Null
  exit 1
}}
try {{
  Move-Item -LiteralPath $new -Destination $exe -Force
}} catch {{
  Move-Item -LiteralPath $old -Destination $exe -Force
  Add-Type -AssemblyName PresentationFramework
  [System.Windows.MessageBox]::Show('更新失敗,已還原舊版:' + $_.Exception.Message, 'FWhisperGUI 更新') | Out-Null
}}
Start-Process -FilePath $exe
"""
    with open(p, "w", encoding="utf-8-sig") as f:  # 有 BOM,Windows PowerShell 5 才會用 UTF-8 讀中文路徑
        f.write(s)
    return p


class UpdateWindow(tk.Toplevel):
    """更新內容與檢查更新:目前版本的 changelog、GitHub 上的新版、一鍵更新"""

    def __init__(self, app, rel=None, since=None):
        super().__init__(app)
        self.app, self.rel, self.cancel = app, rel, threading.Event()
        self.withdraw(); self.title("更新內容 / 檢查更新")
        pad = dict(padx=8, pady=3)
        top = ttk.Frame(self); top.pack(fill="x", **pad)
        ttk.Label(top, text=f"目前版本:{APP_VERSION}" + ("" if getattr(sys, "frozen", False) else "(以 .py 執行)")).pack(side="left")
        ttk.Button(top, text="檢查更新", command=self.check).pack(side="right")
        self.repo = ttk.Entry(top, width=28); self.repo.insert(0, app.update_set.get("repo") or UPDATE_REPO)
        self.repo.pack(side="right", padx=4)
        ttk.Label(top, text="GitHub").pack(side="right")
        row = ttk.Frame(self); row.pack(fill="x", **pad)
        self.auto = tk.BooleanVar(value=app.update_set.get("auto", True))
        ttk.Checkbutton(row, text="啟動時檢查更新(每天最多一次)", variable=self.auto,
                        command=lambda: app.update_set.update(auto=self.auto.get())).pack(side="left")
        self.status = ttk.Label(self, text="", foreground="#0b5394", wraplength=px(640), justify="left")
        self.status.pack(anchor="w", **pad)
        bar = ttk.Frame(self); bar.pack(side="bottom", fill="x", **pad)
        self.btn_up = ttk.Button(bar, text="立即更新", command=self.update_now, state="disabled"); self.btn_up.pack(side="left")
        self.btn_skip = ttk.Button(bar, text="略過這個版本", command=self.skip, state="disabled"); self.btn_skip.pack(side="left", padx=4)
        self.btn_page = ttk.Button(bar, text="開啟下載頁", command=self.open_page, state="disabled"); self.btn_page.pack(side="left")
        ttk.Button(bar, text="關閉", command=self.close).pack(side="right")
        self.pb = ttk.Progressbar(bar, maximum=1.0); self.pb.pack(side="left", fill="x", expand=True, padx=8)
        self.text = tk.Text(self, wrap="word", height=14, font=("Microsoft JhengHei UI", 10)); self.text.pack(fill="both", expand=True, **pad)
        self.text.tag_configure("h", font=("Microsoft JhengHei UI", 11, "bold"))
        fit_window(self, 700, 520, parent=app, min_w=520, min_h=360)
        self.deiconify()
        self.protocol("WM_DELETE_WINDOW", self.close)
        if rel: self.show_rel(rel)
        else: self.show_log(since)

    def show_log(self, since=None):
        self.text.configure(state="normal"); self.text.delete("1.0", "end")
        if since: self.text.insert("end", f"已從 {since} 更新到 {APP_VERSION},這次的更新內容:\n\n", "h")
        self.text.insert("end", changelog_text(since) or changelog_text())
        self.text.configure(state="disabled")

    def show_rel(self, rel):
        self.rel = rel
        new = newer(rel["tag"], APP_VERSION)
        self.text.configure(state="normal"); self.text.delete("1.0", "end")
        self.text.insert("end", (f"有新版本 {rel['tag']}" if new else f"GitHub 最新版本 {rel['tag']}") + "\n\n", "h")
        self.text.insert("end", rel["notes"].strip() or "(這個版本沒有寫更新說明)")
        if not new:
            self.text.insert("end", "\n\n", ""); self.text.insert("end", f"目前版本 {APP_VERSION} 的更新內容\n", "h")
            self.text.insert("end", changelog_text())
        self.text.configure(state="disabled")
        frozen = getattr(sys, "frozen", False)
        can = new and frozen and rel.get("asset")
        self.btn_up.config(state="normal" if can else "disabled")
        self.btn_skip.config(state="normal" if new else "disabled")
        self.btn_page.config(state="normal")
        self.status.config(text=f"有新版本 {rel['tag']}" + ("" if can else ("(以 .py 執行時請到下載頁取得新版)" if not frozen
                                                                       else "(這個 Release 沒有 exe 或 zip,請到下載頁下載)"))
                           if new else f"已經是最新版本({APP_VERSION})")

    def check(self):
        repo = self.repo.get().strip().strip("/")
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
            return self.status.config(text="GitHub 請填「帳號/專案」,例如 kaminomono/FWhisperGUI")
        self.app.update_set["repo"] = repo
        self.status.config(text="查詢 GitHub 中...")

        def work():
            try: r, err = latest_release(repo), None
            except Exception as e: r, err = None, str(e)
            self.after(0, lambda: self.winfo_exists() and (self.show_rel(r) if r else self.status.config(text=f"檢查更新失敗:{err}")))
        threading.Thread(target=work, daemon=True).start()

    def skip(self):
        if self.rel: self.app.update_set["skip"] = self.rel["tag"]; self.app.save_settings()
        self.status.config(text=f"已略過 {self.rel['tag']},有更新的版本時才會再提示")

    def open_page(self):
        if self.rel: webbrowser.open(self.rel["url"])

    def update_now(self):
        busy = (self.app.proc and self.app.proc.poll() is None) or (self.app.ai_thread and self.app.ai_thread.is_alive())
        if busy: return messagebox.showinfo("提示", "轉錄或 AI 後製進行中,請等結束後再更新", parent=self)
        if not messagebox.askyesno("更新", f"下載 {self.rel['tag']} 並更新?\n下載完成後程式會自動關閉、換成新版再重新開啟\n"
                                           "(舊版保留為 FWhisperGUI.exe.old)", parent=self):
            return
        self.btn_up.config(state="disabled")
        rel = self.rel

        def prog(done, total):
            self.after(0, lambda: self.winfo_exists() and (self.pb.configure(value=done / total if total else 0),
                                                           self.status.config(text=f"下載中 {done >> 20} / {total >> 20} MB")))

        def work():
            try: p, err = download_update(rel, prog, self.cancel), None
            except Exception as e: p, err = None, str(e)
            self.after(0, self.downloaded, p, err)
        threading.Thread(target=work, daemon=True).start()

    def downloaded(self, path, err):
        if not self.winfo_exists(): return
        if err:
            self.btn_up.config(state="normal"); return self.status.config(text=f"下載失敗:{err}")
        ps = write_updater(path, sys.executable, os.getpid())
        self.status.config(text="下載完成,關閉程式並更新...")
        subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", ps],
                         creationflags=NOWIN | getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
                         close_fds=True)
        self.app.after(300, self.app.on_close)

    def close(self):
        self.cancel.set(); self.app.save_settings(); self.destroy()


# ---------- 與 live-caption 共用 ----------
def lc_history_dirs():
    """live-caption 的字幕存檔資料夾(預設是 server\\history):從瀏覽器的 Native Messaging 註冊找到 server 資料夾"""
    out = []
    if os.name != "nt": return out
    try:
        import winreg
    except ImportError:
        return out
    for key in (r"Software\Google\Chrome\NativeMessagingHosts\com.livecaption.server",
                r"Software\Microsoft\Edge\NativeMessagingHosts\com.livecaption.server",
                r"Software\BraveSoftware\Brave-Browser\NativeMessagingHosts\com.livecaption.server"):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
                manifest = winreg.QueryValue(k, None)
        except OSError:
            continue
        d = os.path.join(os.path.dirname(manifest), "history")
        if os.path.isdir(d) and d not in out: out.append(d)
    return out


def append_terms(tp, lines):
    """把術語加到術語表最後;最後一段是頻道區段時先加 [全部],免得變成那個頻道的專用術語"""
    old = open(tp, encoding="utf-8-sig").read() if os.path.exists(tp) else TermsWindow.TEMPLATE
    heads = [ln.strip() for ln in old.splitlines() if is_terms_head(ln)]
    pre = "\n[全部]\n" if heads and heads[-1] not in ("[全部]", "[all]") else ""
    write_text(tp, old + ("" if old.endswith("\n") else "\n") + pre + "".join(l + "\n" for l in lines))


def chan_head(ch):
    # 與 live-caption 術語表編輯器相同的區段標題格式
    return f"[頻道 {CH_SITE_NAME.get(ch.get('site', ''), '全部')}|{ch.get('name', '')}|{ch.get('id', '')}]"


def add_channel_terms(tp, ch, lines):
    """把術語加到術語表裡這個頻道的區段最後(沒有區段就在最後新增,後面接 [全部])"""
    old = open(tp, encoding="utf-8-sig").read() if os.path.exists(tp) else TermsWindow.TEMPLATE
    ls = old.splitlines()
    key = chan_key(ch)
    idx = next((i for i, ln in enumerate(ls) if CH_HEAD.match(ln.strip()) and chan_key(parse_channel(CH_HEAD.match(ln.strip()).group(1)) or {}) == key), None)
    if idx is None:
        while ls and not ls[-1].strip(): ls.pop()
        ls += ["", chan_head(ch)] + list(lines) + ["", "[全部]"]
    else:
        end = idx + 1
        while end < len(ls) and not is_terms_head(ls[end].strip()): end += 1
        while end > idx + 1 and not ls[end - 1].strip(): end -= 1
        ls[end:end] = list(lines)
    write_text(tp, "\n".join(ls).rstrip("\n") + "\n")


class ChannelDialog(tk.Toplevel):
    """頻道區段:列出術語表裡的頻道區段,用表單新增(平台、頻道名稱、@handle 或頻道 ID),並把術語加到那一段"""
    SITES = [("全部平台", ""), ("YouTube", "youtube"), ("Twitch", "twitch"), ("TwitCasting", "twitcasting"), ("其他", "other")]

    def __init__(self, master, dict_path, terms_win=None):
        super().__init__(master)
        self.dp, self.tp, self.tw = dict_path, terms_path(dict_path), terms_win
        self.title(f"頻道區段 - {os.path.splitext(os.path.basename(dict_path))[0]}"); self.transient(master)
        pad = dict(padx=8, pady=3)
        ttk.Label(self, text="頻道區段的術語只用在那個頻道(優先於一般術語),與 live-caption 共用。本機檔案依資料夾 / 檔名裡的"
                             "頻道名稱或 @handle 判斷;AI 後製時也可以手動選頻道。整理時,符合的頻道名稱會當成主播稱呼。",
                  foreground="#666", wraplength=px(620), justify="left").pack(anchor="w", **pad)
        fr = ttk.Frame(self); fr.pack(fill="x", **pad)
        self.tree = ttk.Treeview(fr, columns=("site", "name", "id", "n"), show="headings", height=6, selectmode="browse")
        for c, t, w in (("site", "平台", 100), ("name", "頻道名稱", 200), ("id", "@handle / 頻道 ID", 200), ("n", "術語", 60)):
            self.tree.heading(c, text=t); self.tree.column(c, width=px(w), anchor="w")
        self.tree.pack(fill="x")
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.pick())
        f = ttk.LabelFrame(self, text="頻道"); f.pack(fill="x", **pad)
        ttk.Label(f, text="平台").grid(row=0, column=0, sticky="e", padx=4, pady=2)
        self.site = ttk.Combobox(f, values=[a for a, _ in self.SITES], state="readonly", width=14); self.site.current(1)
        self.site.grid(row=0, column=1, sticky="w")
        ttk.Label(f, text="頻道名稱").grid(row=1, column=0, sticky="e", padx=4, pady=2)
        self.name = ttk.Entry(f, width=30); self.name.grid(row=1, column=1, sticky="w")
        ttk.Label(f, text="@handle 或頻道 ID").grid(row=2, column=0, sticky="e", padx=4, pady=2)
        self.cid = ttk.Entry(f, width=30); self.cid.grid(row=2, column=1, sticky="w")
        ttk.Label(f, text="名稱與 @handle 填一個就可以;下載的檔案或資料夾名稱裡有其中一個,就會套用", foreground="#888").grid(row=3, column=1, sticky="w")
        f = ttk.LabelFrame(self, text="要加到這個頻道的術語(每行「原文 => 譯名 #備註」,可以留空只建立區段)"); f.pack(fill="both", expand=True, **pad)
        self.text = tk.Text(f, height=6, wrap="none", font=("Microsoft JhengHei UI", 10), undo=True); self.text.pack(fill="both", expand=True)
        bar = ttk.Frame(self); bar.pack(fill="x", **pad)
        self.lbl = ttk.Label(bar, text="", foreground="#0b5394"); self.lbl.pack(side="left")
        ttk.Button(bar, text="關閉", command=self.destroy).pack(side="right")
        ttk.Button(bar, text="在術語表中開啟", command=self.open_terms).pack(side="right", padx=4)
        ttk.Button(bar, text="加入", command=self.add).pack(side="right")
        install_ime_fix(self)
        fit_window(self, 680, 560, parent=master, min_w=520, min_h=420)
        self.fill()

    def fill(self):
        self.tree.delete(*self.tree.get_children())
        ts = load_terms(self.dp)
        self.chs = term_channels(ts)
        for i, ch in enumerate(self.chs):
            n = sum(1 for t in ts if t.get("ch") and chan_key(t["ch"]) == chan_key(ch))
            self.tree.insert("", "end", iid=str(i), values=(CH_SITE_NAME.get(ch.get("site", ""), "全部"), ch.get("name", ""), ch.get("id", ""), n))
        if not self.chs: self.lbl.config(text="還沒有頻道區段:填好下面的欄位後按「加入」")

    def pick(self):
        sel = self.tree.selection()
        if not sel: return
        ch = self.chs[int(sel[0])]
        self.site.current([b for _, b in self.SITES].index(ch.get("site", "")) if ch.get("site", "") in [b for _, b in self.SITES] else 0)
        for e, v in ((self.name, ch.get("name", "")), (self.cid, ch.get("id", ""))):
            e.delete(0, "end"); e.insert(0, v)

    def cur(self):
        name, cid = self.name.get().strip().replace("|", " "), self.cid.get().strip().replace("|", " ")
        if not name and not cid: return None
        if cid and not cid.startswith("@") and not re.fullmatch(r"UC[\w-]{20,}", cid) and self.SITES[self.site.current()][1] in ("", "youtube"):
            cid = "@" + cid  # YouTube 的 handle 補上 @
        return dict(site=self.SITES[self.site.current()][1], name=name, id=cid)

    def add(self):
        ch = self.cur()
        if not ch: return self.lbl.config(text="請填頻道名稱或 @handle")
        lines = [ln.strip() for ln in self.text.get("1.0", "end").splitlines() if ln.strip()]
        bad = [ln for ln in lines if not ln.startswith("#") and not parse_terms(ln)]
        if bad: return self.lbl.config(text=f"格式不對(缺少 =>):{bad[0]}")
        add_channel_terms(self.tp, ch, lines)
        self.text.delete("1.0", "end"); self.fill()
        self.lbl.config(text=f"已加到「{chan_label(ch)}」" + (f"({len(lines)} 條)" if lines else "(區段已建立)"))
        if self.tw and self.tw.winfo_exists(): self.tw.reload(chan_head(ch))

    def open_terms(self):
        ch = self.cur()
        if self.tw and self.tw.winfo_exists():
            self.tw.reload(chan_head(ch) if ch else None)
        else:
            self.tw = TermsWindow(self.master, self.dp)
            if ch: self.tw.reload(chan_head(ch))


class TermsWindow(tk.Toplevel):
    """翻譯術語表(字典名稱.terms,與 live-caption 共用):每行「原文 => 譯名 #備註」"""
    TEMPLATE = ("# 翻譯術語表(與 live-caption 共用):固定人名、梗、遊戲用語的譯法\n"
                "# 原文 => 譯名 #備註(備註可省略;也可以寫成 原文 -> 譯名)\n# 例:赤スパ => 紅色 SC #超級留言\n"
                "# [頻道 平台|頻道名稱|@handle 或頻道 ID] 之後的術語只用在那個頻道(優先於一般術語);[全部] 回到一般術語\n"
                "# 平台:YouTube / Twitch / TwitCasting / 其他 / 全部;本機檔案依資料夾與檔名裡的頻道名稱判斷\n\n")

    NAME, HINT = "翻譯術語表", "AI 翻譯時,字幕裡出現的原文會照這裡的譯名翻;live-caption 的 Google 用語鎖定與 AI 翻譯也會用同一份"

    def file_of(self, dict_path):
        return terms_path(dict_path)

    def is_head(self, s):
        return is_terms_head(s)

    def parse(self, t):
        return parse_terms(t)

    def __init__(self, master, dict_path):
        super().__init__(master)
        self.path = self.file_of(dict_path)
        self.withdraw(); self.title(f"{self.NAME} - {os.path.splitext(os.path.basename(dict_path))[0]}")
        pad = dict(padx=8, pady=3)
        ttk.Label(self, text=self.HINT, foreground="#666", wraplength=px(640), justify="left").pack(anchor="w", **pad)
        bar = ttk.Frame(self); bar.pack(side="bottom", fill="x", **pad)
        ttk.Button(bar, text="關閉", command=self.close).pack(side="right")
        ttk.Button(bar, text="儲存", command=self.save).pack(side="right", padx=4)
        self.extra_buttons(bar, dict_path)
        self.err = ttk.Label(bar, text="", foreground="#c62828", wraplength=px(480)); self.err.pack(side="left")
        self.text = tk.Text(self, wrap="none", font=("Microsoft JhengHei UI", 11), undo=True)
        self.text.pack(fill="both", expand=True, **pad)
        self.text.tag_configure("bad", background="#ffd6d6")
        self.text.tag_configure("head", foreground="#0b5394", font=("Microsoft JhengHei UI", 11, "bold"))
        try: t = open(self.path, encoding="utf-8-sig").read()
        except OSError: t = self.TEMPLATE
        self.text.insert("1.0", t); self.text.edit_modified(False)
        self.mtime = os.path.getmtime(self.path) if os.path.exists(self.path) else None
        self.text.bind("<KeyRelease>", lambda e: self.check())
        self.bind("<Control-s>", lambda e: self.save())
        install_ime_fix(self)
        fit_window(self, 680, 520, parent=master, min_w=480, min_h=320)
        self.deiconify(); self.check()
        self.protocol("WM_DELETE_WINDOW", self.close)

    def extra_buttons(self, bar, dict_path):
        b = ttk.Button(bar, text="頻道區段...", command=lambda: self.save_then(lambda: ChannelDialog(self, dict_path, terms_win=self)))
        b.pack(side="right", padx=4)
        Tip(b, "新增或選擇頻道區段(用表單填平台、頻道名稱、@handle),再把術語加到那一段")

    def save_then(self, fn):
        # 先存目前的修改,對話框才讀得到最新內容
        if self.text.edit_modified() and not self.save(): return
        fn()

    def reload(self, goto=None):
        """重新讀檔(其他視窗改過之後);goto = 要捲到的那一行文字"""
        try: t = open(self.path, encoding="utf-8-sig").read()
        except OSError: t = self.TEMPLATE
        self.text.delete("1.0", "end"); self.text.insert("1.0", t); self.text.edit_modified(False)
        self.mtime = os.path.getmtime(self.path) if os.path.exists(self.path) else None
        self.check()
        if goto:
            ls = t.splitlines()
            gm = CH_HEAD.match(goto.strip())
            key = chan_key(parse_channel(gm.group(1)) or {}) if gm else None
            same = lambda ln: ln.strip() == goto.strip() or (key is not None and bool(CH_HEAD.match(ln.strip()))
                                                             and chan_key(parse_channel(CH_HEAD.match(ln.strip()).group(1)) or {}) == key)
            no = next((i + 1 for i, ln in enumerate(ls) if same(ln)), None)
            if no:
                end = no
                while end < len(ls) and ls[end].strip() and not self.is_head(ls[end].strip()): end += 1
                self.text.mark_set("insert", f"{end}.end"); self.text.see(f"{no}.0")
                self.text.tag_remove("sel", "1.0", "end"); self.text.tag_add("sel", f"{no}.0", f"{no}.end")
        self.lift(); self.text.focus_set()

    def check(self):
        self.text.tag_remove("bad", "1.0", "end"); self.text.tag_remove("head", "1.0", "end")
        bad = []
        for no, ln in enumerate(self.text.get("1.0", "end-1c").splitlines(), 1):
            s = ln.strip()
            if self.is_head(s):  # 頻道 / 遊戲區段標題
                self.text.tag_add("head", f"{no}.0", f"{no}.end"); continue
            if s and not s.startswith("#") and not parse_terms(s):
                bad.append(no); self.text.tag_add("bad", f"{no}.0", f"{no}.end")
        self.err.config(text=f"✗ 第 {'、'.join(map(str, bad[:8]))} 行格式錯誤(紅底,缺少 => 或兩邊有空白),不會生效" if bad else "")
        return not bad

    def save(self):
        t = self.text.get("1.0", "end-1c")
        cur = os.path.getmtime(self.path) if os.path.exists(self.path) else None
        if cur != self.mtime and not messagebox.askyesno("已被修改", f"{self.NAME}在其他地方(例如 live-caption)被修改過,要覆蓋嗎?", parent=self):
            return False
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        if self.parse(t) or t.strip() and t.strip() != self.TEMPLATE.strip():
            write_text(self.path, t if t.endswith("\n") else t + "\n")
        elif os.path.exists(self.path):
            os.remove(self.path)  # 沒有任何術語:刪掉檔案(與 live-caption 相同)
        self.mtime = os.path.getmtime(self.path) if os.path.exists(self.path) else None
        self.text.edit_modified(False)
        self.err.config(text=f"已儲存({len(self.parse(t))} 條)", foreground="#2e7d32")
        self.after(2500, self.recheck)
        return True

    def recheck(self):
        if self.winfo_exists(): self.err.config(foreground="#c62828"); self.check()

    def close(self):
        if self.text.edit_modified():
            r = messagebox.askyesnocancel("尚未儲存", f"{self.NAME}已修改,是否先儲存?", parent=self)
            if r is None or (r and not self.save()): return
        self.destroy()


class GamesWindow(TermsWindow):
    """遊戲名詞(字典名稱.games):[遊戲 名稱|關鍵字] 區段 + 「原文 => 譯名 #備註」"""
    TEMPLATE = GAMES_TEMPLATE
    NAME, HINT = "遊戲名詞", ("遊戲實況整理與 AI 翻譯時使用;標題、檔名或資料夾含有遊戲名稱或關鍵字時自動套用(優先於翻譯術語表)。"
                            "整理視窗的「遊戲名詞...」可以讓 AI 先找候選再確認加入")

    def file_of(self, dict_path):
        return games_path(dict_path)

    def extra_buttons(self, bar, dict_path):
        pass

    def is_head(self, s):
        return bool(GAME_HEAD.match(s)) or s in ("[全部]", "[all]")

    def parse(self, t):
        return [x for g in parse_games(t) for x in g["terms"]] or parse_terms(t)


class AiSettingsWindow(tk.Toplevel):
    """AI 設定:AI 來源(本機 llama-server / 雲端 API)、翻譯引擎、整理語言"""

    def __init__(self, app):
        super().__init__(app)
        self.app, self.c = app, dict(app.ai_set)
        self.withdraw(); self.title("AI 設定")
        self.v = {}
        self.build()
        install_ime_fix(self)
        fit_window(self, 780, 700, parent=app, min_w=600, min_h=480)
        self.deiconify()
        self.protocol("WM_DELETE_WINDOW", self.close)

    def var(self, key, kind="str"):
        v = tk.BooleanVar(value=bool(self.c.get(key))) if kind == "bool" else tk.StringVar(value=str(self.c.get(key, "")))
        self.v[key] = v
        return v

    def entry(self, parent, r, label, key, width=48, show=None, browse=None, tip=None):
        ttk.Label(parent, text=label).grid(row=r, column=0, sticky="e", padx=4, pady=2)
        fr = ttk.Frame(parent); fr.grid(row=r, column=1, sticky="w", pady=2)
        e = ttk.Entry(fr, textvariable=self.var(key), width=width, show=show or ""); e.pack(side="left")
        if browse: ttk.Button(fr, text="瀏覽", command=lambda: self.browse(key, browse)).pack(side="left", padx=4)
        if tip: help_icon(fr, tip).pack(side="left", padx=3)
        return e

    def combo(self, parent, r, label, key, items, width=34):
        ttk.Label(parent, text=label).grid(row=r, column=0, sticky="e", padx=4, pady=2)
        cb = ttk.Combobox(parent, values=[a for a, _ in items], state="readonly", width=width)
        vals = [b for _, b in items]
        cb.current(vals.index(self.c.get(key)) if self.c.get(key) in vals else 0)
        cb.grid(row=r, column=1, sticky="w", pady=2)
        self.v[key] = (cb, vals)
        return cb

    def browse(self, key, kind):
        if kind == "dir":
            f = filedialog.askdirectory(parent=self)
            if f: self.v[key].set(f)
            return
        if kind == "gguf":
            f = filedialog.askopenfilename(parent=self, filetypes=[("GGUF 模型", "*.gguf"), ("全部", "*.*")])
        elif kind == "exe":
            f = filedialog.askopenfilename(parent=self, filetypes=[("llama-server", "llama-server.exe"), ("全部", "*.*")])
        else:
            f = filedialog.askopenfilename(parent=self, filetypes=[("啟動指令", "*.bat *.cmd *.ps1 *.exe"), ("全部", "*.*")])
            if f and " " in f: f = f'"{f}"'
        if f: self.v[key].set(f)

    def build(self):
        pad = dict(padx=8, pady=4)
        body = ScrollBody(self)  # ScrollBody 自己會放進視窗;再 pack 會讓內容被裁掉、捲軸捲不到底
        f = ttk.LabelFrame(body, text="AI 來源(校正、AI 翻譯、整理共用)"); f.pack(fill="x", **pad)
        cb = self.combo(f, 0, "使用", "provider", AI_PROVIDERS)
        cb.bind("<<ComboboxSelected>>", lambda e: self.show_provider())
        self.pf = {}
        # 本機 llama-server
        g = self.pf["llama"] = ttk.Frame(f)
        self.entry(g, 0, "網址", "llama_url", 32, tip="llama-server、Ollama、LM Studio 等 OpenAI 相容服務的位址")
        self.entry(g, 1, "模型名稱(選填)", "llama_model", 32, tip="Ollama / LM Studio 要填模型名稱;llama-server 留空")
        ttk.Label(g, text="沒在執行時").grid(row=2, column=0, sticky="e", padx=4)
        fr = ttk.Frame(g); fr.grid(row=2, column=1, sticky="w")
        self.start_mode = self.var("llama_start")
        for t, m in (("不自動啟動", "off"), ("執行啟動指令", "cmd"), ("內建啟動(指定模型檔)", "builtin")):
            ttk.Radiobutton(fr, text=t, variable=self.start_mode, value=m, command=self.show_start).pack(side="left", padx=(0, 8))
        self.sf = {"cmd": ttk.Frame(g), "builtin": ttk.Frame(g)}
        self.entry(self.sf["cmd"], 0, "啟動指令", "llama_cmd", 46, browse="cmd",
                   tip="例:E:\\llama.cpp\\啟動.bat\n用最小化的視窗執行;AI 工作結束後 5 分鐘沒再使用會自動關閉")
        b = self.sf["builtin"]
        self.entry(b, 0, "模型檔(.gguf)", "llama_gguf", 46, browse="gguf")
        self.entry(b, 1, "llama-server.exe", "llama_exe", 46, browse="exe",
                   tip="留空 = 用「擴充元件」下載的版本(與 live-caption 共用)")
        fr = ttk.Frame(b); fr.grid(row=2, column=1, sticky="w", pady=2)
        ttk.Label(b, text="context").grid(row=2, column=0, sticky="e", padx=4)
        ttk.Entry(fr, textvariable=self.var("llama_ctx"), width=7).pack(side="left")
        ttk.Label(fr, text="  GPU 層數").pack(side="left")
        ttk.Entry(fr, textvariable=self.var("llama_ngl"), width=5).pack(side="left", padx=2)
        help_icon(fr, "context:模型一次能看的長度,8192 以上比較不會因為整理 / 校正的內容太長而失敗\n"
                      "GPU 層數:留空 = 由 llama-server 自動決定;顯示卡記憶體不夠時調小").pack(side="left", padx=3)
        self.entry(b, 3, "其他參數", "llama_extra", 46, tip="直接加在 llama-server 後面,例如 -fa on --jinja")
        self.entry(g, 4, "等待載入(秒)", "llama_wait", 8)
        # 雲端 API
        g = self.pf["openai"] = ttk.Frame(f)
        self.entry(g, 0, "API 網址", "api_base", 46, tip="OpenAI:https://api.openai.com/v1\n其他相容服務(OpenRouter、Groq…)填它們的網址")
        self.entry(g, 1, "API Key", "openai_key", 46, show="•")
        self.entry(g, 2, "模型", "openai_model", 30)
        g = self.pf["claude"] = ttk.Frame(f)
        self.entry(g, 0, "API Key", "claude_key", 46, show="•")
        self.entry(g, 1, "模型", "claude_model", 30)
        g = self.pf["gemini"] = ttk.Frame(f)
        self.entry(g, 0, "API Key", "gemini_key", 46, show="•")
        self.entry(g, 1, "模型", "gemini_model", 30, tip="例:gemini-2.5-flash")
        ttk.Label(f, text="雲端 API 會把字幕文字送到該服務、依用量計費;API Key 存在本機設定檔(settings.json)",
                  foreground="#888").grid(row=2, column=0, columnspan=2, sticky="w", padx=4)
        bar = ttk.Frame(f); bar.grid(row=3, column=0, columnspan=2, sticky="w", padx=4, pady=4)
        ttk.Button(bar, text="測試連線", command=self.test).pack(side="left")
        self.test_lbl = ttk.Label(bar, text="", foreground="#0b5394", wraplength=px(560)); self.test_lbl.pack(side="left", padx=8)

        f = ttk.LabelFrame(body, text="翻譯(雙語字幕)"); f.pack(fill="x", **pad)
        self.combo(f, 0, "翻譯引擎", "tr_engine", TR_ENGINES)
        self.combo(f, 1, "翻譯成", "tl", AI_TL, 20)
        self.entry(f, 2, "DeepL API Key", "deepl_key", 46, show="•", tip="免費版金鑰結尾是 :fx")
        self.entry(f, 3, "AI 翻譯風格補充", "tr_style", 46, tip="例:語氣輕鬆、保留日文的語尾感覺、遊戲用語照台灣玩家習慣")
        fr = ttk.Frame(f); fr.grid(row=4, column=1, sticky="w", pady=2)
        ttk.Button(fr, text="編輯翻譯術語表", command=self.edit_glossary).pack(side="left")
        ttk.Button(fr, text="頻道區段...", command=self.edit_channels).pack(side="left", padx=4)
        ttk.Button(fr, text="遊戲名詞...", command=self.edit_games).pack(side="left")
        help_icon(fr, "都跟著主視窗選的修正字典存:\n"
                      "• 翻譯術語表(名稱.terms,與 live-caption 共用):一般術語\n"
                      "• 頻道區段:只用在某個頻道的術語,寫在術語表的 [頻道 平台|名稱|@handle] 之後;\n"
                      "  本機檔案依資料夾 / 檔名裡的頻道名稱或 @handle 判斷,整理時也用頻道名稱當主播稱呼\n"
                      "• 遊戲名詞(名稱.games):遊戲實況用,標題 / 檔名有遊戲名稱或關鍵字時自動套用").pack(side="left", padx=3)

        f = ttk.LabelFrame(body, text="整理"); f.pack(fill="x", **pad)
        self.combo(f, 0, "輸出語言", "sum_tl", AI_TL, 20)
        self.combo(f, 1, "版面", "sum_layout", SUM_LAYOUT_ITEMS, 46)
        self.combo(f, 2, "詳細程度", "sum_detail", SUM_DETAIL_ITEMS, 10)
        self.combo(f, 3, "提示詞預設", "sum_preset", SUM_PRESET_ITEMS, 46)
        self.entry(f, 4, "補充要求", "sum_extra", 46, tip="接在提示詞後面,例如:遊戲的關卡名稱要寫出來、聊天內容寫詳細一點")
        fr = ttk.Frame(f); fr.grid(row=5, column=1, sticky="w", pady=2)
        ttk.Button(fr, text="自訂提示詞...", command=lambda: SumPromptWindow(self)).pack(side="left")
        self.sp_lbl = ttk.Label(fr, text="", foreground="#888"); self.sp_lbl.pack(side="left", padx=6)
        self.sp_refresh()
        self.entry(f, 6, "整理用模型檔(.gguf)", "sum_gguf", 40, browse="gguf",
                   tip="本機 AI「內建啟動」時,整理可以換用另一個(通常是較大的)模型:\n"
                       "整理時暫時換掉 llama-server 載入的模型,下次校正 / 翻譯時自動換回。留空 = 跟上面相同")
        self.entry(f, 7, "整理用模型名稱", "sum_model", 30,
                   tip="雲端 API(或 Ollama / LM Studio)整理時改用這個模型名稱,例如較便宜或較強的模型。留空 = 跟上面相同")
        self.combo(f, 8, "直播類型", "sum_type", SUM_TYPE_ITEMS, 16)
        fr = ttk.Frame(f); fr.grid(row=9, column=1, sticky="w", pady=2)
        ttk.Button(fr, text="類型關鍵字...", command=lambda: TypeKwWindow(self)).pack(side="left")
        ttk.Button(fr, text="遊戲名詞...", command=self.edit_games).pack(side="left", padx=4)
        help_icon(fr, "直播類型決定整理的重點:\n"
                      "• 雜談:話題、棉花糖問答、名言\n• 歌回:歌單(時間 + 曲名 + 原唱),歌詞不摘要;之後可以把歌詞補回字幕\n"
                      "• 遊戲:遊戲進度、卡關、劇情反應;使用遊戲名詞的譯名\n• ASMR:收集散落各處的雜談,ASMR 本身簡短帶過\n"
                      "自動判斷:先看標題 / 檔名 / 資料夾的關鍵字,判斷不出來再讓 AI 看幾段字幕決定").pack(side="left", padx=3)
        self.entry(f, 10, "歌詞資料夾", "lyrics_dir", 40, browse="dir",
                   tip="歌回補歌詞用:放「歌手 - 歌名.txt」(.lrc / .srt / .vtt / .ass 也可以,只取文字;沒有歌手時「歌名.txt」);\n"
                       "資料夾裡沒有的歌,在補歌詞視窗貼上後會存進來,下次直接用。留空 = 程式資料夾裡的 lyrics")

        f = ttk.LabelFrame(body, text="其他"); f.pack(fill="x", **pad)
        self.entry(f, 0, "每次送出的字數", "chunk", 8, tip="校正與翻譯每次送給 AI 的字數;\n"
                                                    "本機小模型或 context 較短時調小(例如 800),雲端大模型可以調大\n"
                                                    "(整理每段的大小依詳細程度、提示詞預設與 context 自動決定)")
        self.entry(f, 1, "單次逾時(秒)", "timeout", 8)

        bar = ttk.Frame(self); bar.pack(fill="x", side="bottom", **pad)
        ttk.Button(bar, text="取消", command=self.destroy).pack(side="right")
        ttk.Button(bar, text="儲存", command=self.save).pack(side="right", padx=4)
        self.show_provider(); self.show_start()

    def show_provider(self):
        cb, vals = self.v["provider"]
        p = vals[cb.current()]
        for k, fr in self.pf.items():
            if k == p: fr.grid(row=1, column=0, columnspan=2, sticky="w", padx=4)
            else: fr.grid_forget()

    def show_start(self):
        m = self.start_mode.get()
        for k, fr in self.sf.items():
            if k == m: fr.grid(row=3, column=0, columnspan=2, sticky="w")
            else: fr.grid_forget()

    def collect(self):
        c = dict(self.c)
        for k, v in self.v.items():
            if isinstance(v, tuple): c[k] = v[1][v[0].current()]
            else: c[k] = v.get().strip() if isinstance(v.get(), str) else v.get()
        for k, d in (("llama_ctx", 8192), ("llama_wait", 300), ("chunk", 1500), ("timeout", 300)):
            try: c[k] = max(1, int(float(c[k])))
            except (ValueError, TypeError): c[k] = d
        return c

    def test(self):
        c = self.collect()
        self.test_lbl.config(text="測試中(本機 AI 沒在執行時會先啟動,可能要幾十秒)...")

        def work():
            try:
                t0 = time.time()
                a = AI(c, log=lambda t: self.after(0, lambda: self.test_lbl.winfo_exists() and self.test_lbl.config(text=t)))
                out = a.chat("你是測試助手。", '只輸出 JSON:{"ok":true,"say":"用繁體中文打招呼(10 字內)"}', max_tokens=100, schema=None)
                msg = f"✓ {a.label()} 有回應({time.time() - t0:.1f} 秒):{re.sub(r'<think>[\s\S]*?</think>', '', out).strip()[:60]}"
            except Exception as e:
                msg = f"✗ {e}"
            self.after(0, lambda: self.test_lbl.winfo_exists() and self.test_lbl.config(text=msg))
        threading.Thread(target=work, daemon=True).start()

    def sp_refresh(self):
        n = sum(1 for k in ("sum_p_map", "sum_p_overview", "sum_p_themes") if (self.c.get(k) or "").strip())
        self.sp_lbl.config(text=f"已自訂 {n} 個" if n else "使用預設提示詞")

    def edit_channels(self):
        p = self.app.cur_dict_path()
        if not p: return messagebox.showinfo("頻道區段", "頻道區段寫在修正字典的翻譯術語表裡,請先在主視窗選擇修正字典", parent=self)
        ChannelDialog(self, p)

    def edit_games(self):
        p = self.app.cur_dict_path()
        if not p: return messagebox.showinfo("遊戲名詞", "遊戲名詞跟著修正字典存(名稱.games),請先在主視窗選擇修正字典", parent=self)
        GamesWindow(self, p)

    def edit_glossary(self):
        p = self.app.cur_dict_path()
        if p: return TermsWindow(self, p)
        if not messagebox.askyesno("翻譯術語表", "主視窗沒有選修正字典。\n要編輯所有字典共用的術語表(glossary.txt)嗎?", parent=self):
            return
        if not os.path.exists(GLOSSARY_PATH):
            os.makedirs(APP_DIR, exist_ok=True)
            open(GLOSSARY_PATH, "w", encoding="utf-8").write(GLOSSARY_TEMPLATE)
        if os.name == "nt": subprocess.Popen(["notepad.exe", GLOSSARY_PATH])

    def save(self):
        self.app.ai_set.update(self.collect())
        self.app.save_settings(); self.app.refresh_ai()
        self.destroy()

    def close(self):
        self.destroy()


class TypeKwWindow(tk.Toplevel):
    """直播類型的關鍵字(每行「類型: 關鍵字, 關鍵字」)"""

    def __init__(self, sw):
        super().__init__(sw)
        self.sw = sw; self.title("直播類型關鍵字"); self.transient(sw)
        self.t = tk.Text(self, wrap="word", font=("Microsoft JhengHei UI", 10), undo=True, height=12)
        self.t.pack(fill="both", expand=True, padx=8, pady=6)
        self.t.insert("1.0", sw.c.get("type_kw") or TYPE_KW_DEFAULT)
        bar = ttk.Frame(self); bar.pack(fill="x", padx=8, pady=6)
        ttk.Button(bar, text="還原預設", command=lambda: (self.t.delete("1.0", "end"), self.t.insert("1.0", TYPE_KW_DEFAULT))).pack(side="left")
        ttk.Button(bar, text="取消", command=self.destroy).pack(side="right")
        ttk.Button(bar, text="確定", command=self.ok).pack(side="right", padx=4)
        install_ime_fix(self)
        fit_window(self, 720, 360, parent=sw, min_w=480, min_h=240)

    def ok(self):
        t = self.t.get("1.0", "end-1c").strip()
        self.sw.c["type_kw"] = "" if t == TYPE_KW_DEFAULT.strip() else t
        self.destroy()


class SumPromptWindow(tk.Toplevel):
    """整理的自訂提示詞(分段整理 / 整體摘要 / 主題分析與整體觀察);留空 = 用預設。JSON 格式說明會自動接在後面"""
    KINDS = (("sum_p_map", "map", "分段整理"), ("sum_p_overview", "overview", "整體摘要"), ("sum_p_themes", "themes", "主題分析與整體觀察"))

    def __init__(self, sw):
        super().__init__(sw)
        self.sw = sw; self.title("整理的自訂提示詞"); self.transient(sw)
        ttk.Label(self, text="留空 = 用預設提示詞(依「提示詞預設」)。JSON 格式說明會自動接在後面,不用寫。可用的替換欄位:\n"
                  + "  ".join(f"{k} {v}" for k, v in SUM_FIELDS.items()), wraplength=px(720), justify="left",
                  foreground="#555").pack(anchor="w", padx=8, pady=4)
        nb = ttk.Notebook(self); nb.pack(fill="both", expand=True, padx=8)
        self.t = {}
        for key, kind, label in self.KINDS:
            fr = ttk.Frame(nb); nb.add(fr, text=label)
            tx = tk.Text(fr, wrap="word", font=("Microsoft JhengHei UI", 10), undo=True); tx.pack(fill="both", expand=True)
            tx.insert("1.0", sw.c.get(key) or "")
            b = ttk.Frame(fr); b.pack(fill="x", pady=3)
            ttk.Button(b, text="填入預設提示詞(再修改)", command=lambda tx=tx, kind=kind: self.fill(tx, kind)).pack(side="left")
            ttk.Button(b, text="清空(用預設)", command=lambda tx=tx: tx.delete("1.0", "end")).pack(side="left", padx=4)
            self.t[key] = tx
        bar = ttk.Frame(self); bar.pack(fill="x", padx=8, pady=6)
        ttk.Button(bar, text="取消", command=self.destroy).pack(side="right")
        ttk.Button(bar, text="確定", command=self.ok).pack(side="right", padx=4)
        install_ime_fix(self)
        fit_window(self, 780, 560, parent=sw, min_w=520, min_h=360)

    def fill(self, tx, kind):
        cb, vals = self.sw.v["sum_preset"]
        p = vals[cb.current()]
        if p not in SUM_PRESETS: p = "cloud" if self.sw.collect().get("provider") != "llama" else "small"
        tx.delete("1.0", "end"); tx.insert("1.0", SUM_TEMPLATES[p][kind])

    def ok(self):
        for key, tx in self.t.items(): self.sw.c[key] = tx.get("1.0", "end-1c").strip()
        self.sw.sp_refresh(); self.destroy()


class MemberDialog(tk.Toplevel):
    """一位成員:本名、標註用的簡稱、暱稱、聽錯的寫法"""

    def __init__(self, win, m=None, done=None):
        super().__init__(win)
        self.m, self.done_cb = m, done
        self.title("成員資料"); self.transient(win)
        self.e = {}
        tips = dict(name="摘要裡一律用本名", short="標註在字幕上的名字,例:しゅり", nick="真的會這樣叫的稱呼,用逗號分隔;字幕保留原樣,摘要換成本名")
        for r, (k, t) in enumerate((("name", "本名"), ("short", "標註用簡稱"), ("nick", "暱稱"))):
            ttk.Label(self, text=t).grid(row=r, column=0, sticky="e", padx=6, pady=4)
            self.e[k] = ttk.Entry(self, width=44); self.e[k].grid(row=r, column=1, sticky="w", padx=4)
            help_icon(self, tips[k]).grid(row=r, column=2, padx=(0, 8))
        ttk.Label(self, text="聽錯的寫法").grid(row=3, column=0, sticky="ne", padx=6, pady=4)
        self.t = tk.Text(self, width=44, height=6, font=("Microsoft JhengHei UI", 10)); self.t.grid(row=3, column=1, sticky="w", padx=4)
        help_icon(self, "一行一個。只寫「スリスリ」= 摘要裡當成這個人,字幕不改;\n"
                        "寫「スリスリ=シュリシュリ」= 連字幕也改成右邊的寫法").grid(row=3, column=2, sticky="n", padx=(0, 8), pady=4)
        if m:
            self.e["name"].insert(0, m["name"]); self.e["short"].insert(0, m["short"]); self.e["nick"].insert(0, ", ".join(m["nick"]))
            self.t.insert("1.0", "\n".join(a + (f"={b}" if b else "") for a, b in m["wrong"].items()))
        bar = ttk.Frame(self); bar.grid(row=4, column=0, columnspan=3, sticky="ew", padx=8, pady=8)
        ttk.Button(bar, text="取消", command=self.destroy).pack(side="right")
        ttk.Button(bar, text="儲存", command=self.save).pack(side="right", padx=4)
        install_ime_fix(self)
        self.e["name"].focus_set()

    def save(self):
        name = self.e["name"].get().strip()
        if not name: return messagebox.showinfo("提示", "請填本名", parent=self)
        wrong = {}
        for l in self.t.get("1.0", "end").splitlines():
            a, _, b = l.replace("\uff1d", "=").partition("=")
            if a.strip(): wrong[a.strip()] = b.strip()
        m = dict(name=name, short=self.e["short"].get().strip() or member_short(name),
                 nick=[x.strip() for x in re.split(r"[,\uff0c、]", self.e["nick"].get()) if x.strip()], wrong=wrong)
        m = update_member(self.m["name"] if self.m else None, m)  # 改本名:聲音樣本、字幕標記、摘要跟著改
        self.destroy()
        if self.done_cb: self.done_cb(m, self.m["name"] if self.m else None)


class MembersWindow(tk.Toplevel):
    """成員表:所有確認過的成員(下次連動自動套用)"""

    def __init__(self, app):
        super().__init__(app)
        self.app = app; self.title("成員表"); self.transient(app)
        ttk.Label(self, text="確認過的成員會存在這裡,標題或說明欄出現名字時自動套用。聲音樣本是聲紋數值,不是錄音,只存在這台電腦。",
                  foreground="#666", wraplength=px(680), justify="left").pack(anchor="w", padx=10, pady=6)
        self.tree = ttk.Treeview(self, columns=("name", "short", "nick", "wrong", "voice"), show="headings", height=10)
        for c, t, w in (("name", "本名", 160), ("short", "簡稱", 80), ("nick", "暱稱", 150), ("wrong", "聽錯的寫法", 220), ("voice", "聲音樣本", 80)):
            self.tree.heading(c, text=t); self.tree.column(c, width=px(w), anchor="w")
        self.tree.pack(fill="both", expand=True, padx=10)
        self.tree.bind("<Double-1>", lambda e: self.edit())
        bar = ttk.Frame(self); bar.pack(fill="x", padx=10, pady=8)
        ttk.Button(bar, text="新增...", command=lambda: MemberDialog(self, None, self.fill)).pack(side="left")
        ttk.Button(bar, text="編輯...", command=self.edit).pack(side="left", padx=4)
        ttk.Button(bar, text="刪除", command=self.remove).pack(side="left")
        b = ttk.Button(bar, text="從單人音檔新增聲音樣本...", command=self.add_voice); b.pack(side="left", padx=(12, 4))
        Tip(b, "選這位成員單人說話的音檔或影片(例如單人直播),試聽確認後存成聲音樣本;\n之後多人連動就能自動標出他說的話")
        b = ttk.Button(bar, text="聲音樣本...", command=self.voices); b.pack(side="left")
        Tip(b, "看選取的成員有哪些聲音樣本、從哪個檔案來的,刪掉不對的")
        ttk.Button(bar, text="關閉", command=self.destroy).pack(side="right")
        fit_window(self, 820, 420, parent=app, min_w=680, min_h=280)
        self.fill()

    def fill(self, *_):
        self.ms, v = load_members(), load_voices()
        self.tree.delete(*self.tree.get_children())
        for i, m in enumerate(self.ms):
            self.tree.insert("", "end", iid=str(i), values=member_row(m, v))

    def cur(self):
        sel = self.tree.selection()
        return self.ms[int(sel[0])] if sel else None

    def edit(self):
        if self.cur(): MemberDialog(self, self.cur(), self.fill)

    def remove(self):
        m = self.cur()
        if not m or not messagebox.askyesno("刪除成員", f"從成員表刪除「{m['name']}」和他的聲音樣本?", parent=self): return
        save_members([x for x in self.ms if x["name"] != m["name"]]); drop_voice(m["name"]); self.fill()

    def voices(self):
        if self.cur(): VoiceListWindow(self, self.cur()["name"])

    def add_voice(self):
        VoiceAddWindow(self, self.app, (self.cur() or {}).get("name", ""), done=self.fill)


class ClipPlayer:
    """播放影音檔的一小段(跟校對視窗用同一支解碼程式);say:顯示訊息的函式"""

    def __init__(self, win, say):
        self.win, self.say, self.proc, self.lock, self.id = win, say, None, threading.Lock(), 0

    def play(self, media, a, b, gain=1.0):
        if not self.proc or self.proc.poll() is not None:
            if not os.path.exists(VENV_PY): return self.say("播放需要先安裝環境")
            write_text(CLIP_PATH, CLIP_CODE)
            self.proc = subprocess.Popen([VENV_PY, "-u", CLIP_PATH], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                         text=True, encoding="utf-8", env=clean_env(), creationflags=NOWIN)
        self.stop(); pid = self.id
        out = os.path.join(APP_DIR, f"vclip_{pid % 2}.wav")
        self.say(f"讀取音訊 {hms(a)} ...")

        def work():
            with self.lock:
                try:
                    self.proc.stdin.write(json.dumps(dict(file=media, start=a, end=b, out=out, gain=gain, norm=True), ensure_ascii=False) + "\n")
                    self.proc.stdin.flush()
                    r = json.loads(self.proc.stdout.readline() or '{"ok":false,"err":"播放程序已結束"}')
                except Exception as e:
                    r = {"ok": False, "err": str(e)}
            try: self.win.after(0, done, r)
            except (tk.TclError, RuntimeError): pass

        def done(r):
            if pid != self.id or not self.win.winfo_exists(): return
            if not r.get("ok"): return self.say(f"播放失敗: {r.get('err')}")
            try:
                import winsound
                winsound.PlaySound(out, winsound.SND_FILENAME | winsound.SND_ASYNC); self.say(f"播放 {hms(a)}~{hms(b)}")
            except Exception as e:
                self.say(f"播放失敗: {e}")
        threading.Thread(target=work, daemon=True).start()

    def stop(self):
        self.id += 1
        try:
            import winsound
            winsound.PlaySound(None, 0)
        except Exception: pass

    def close(self):
        self.stop()
        if self.proc and self.proc.poll() is None: kill_tree(self.proc)


class VoiceAddWindow(tk.Toplevel):
    """從單人說話的音檔 / 影片新增聲音樣本:找出主要的聲音 → 試聽 → 儲存"""

    def __init__(self, parent, app, name="", files=None, segs=None, done=None):
        super().__init__(parent)
        self.app, self.done_cb, self.busy, self.cancel = app, done, False, threading.Event()
        self.rows, self.files = [], []  # rows:[dict(media, g=群或 None, k=第幾個聲音, on, err)]
        self.title("從單人音檔新增聲音樣本"); self.transient(parent)
        ttk.Label(self, text="選這位成員單人說話的音檔或影片(例如單人直播),可以一次加好幾個,不需要先有字幕;長檔案會平均取樣,不用整場算完。\n"
                             "同一個檔案聽到好幾種聲音時會分開列出(遊戲角色、來賓、BGM 等)。請雙擊右邊的片段聽聽看,確認勾選的是本人再儲存。",
                  foreground="#666", wraplength=px(860), justify="left").pack(anchor="w", padx=10, pady=(8, 4))
        b = ttk.Frame(self); b.pack(fill="x", padx=10, pady=2)
        ttk.Label(b, text="成員").pack(side="left")
        self.who = ttk.Combobox(b, width=26); self.who.pack(side="left", padx=(4, 12))
        self.who.config(postcommand=lambda: self.who.config(values=[m["name"] for m in load_members()]))
        self.who.set(name); self.who.bind("<<ComboboxSelected>>", lambda e: self.fill()); self.who.bind("<FocusOut>", lambda e: self.fill())
        Tip(self.who, "選成員表裡的人,或直接輸入新的本名(儲存時會加進成員表)")
        self.btn_add = ttk.Button(b, text="加入檔案...", command=self.browse); self.btn_add.pack(side="left")
        self.btn_stop = ttk.Button(b, text="停止分析", command=lambda: self.cancel.set(), state="disabled"); self.btn_stop.pack(side="left", padx=4)
        self.status = ttk.Label(self, text="", foreground="#0b5394", wraplength=px(860), justify="left")
        self.status.pack(side="bottom", anchor="w", padx=10, pady=(0, 6))
        b = ttk.Frame(self); b.pack(side="bottom", fill="x", padx=10, pady=6)
        ttk.Button(b, text="加入 / 不加入", command=self.toggle).pack(side="left")
        ttk.Button(b, text="停止播放", command=lambda: self.player.stop()).pack(side="left", padx=4)
        ttk.Button(b, text="取消", command=self.close).pack(side="right")
        self.btn_save = ttk.Button(b, text="儲存", command=self.save, state="disabled"); self.btn_save.pack(side="right", padx=4)
        pan = ttk.Frame(self); pan.pack(fill="both", expand=True, padx=10, pady=4)
        self.lt = ttk.Treeview(pan, columns=("t",), show="headings", height=8, selectmode="browse")
        self.lt.heading("t", text="代表片段(雙擊播放)"); self.lt.column("t", width=px(170), anchor="w")
        self.lt.pack(side="right", fill="y", padx=(6, 0)); self.lt.bind("<Double-1>", lambda e: self.play())
        self.gt = ttk.Treeview(pan, columns=("on", "file", "v", "sim", "note"), show="headings", height=8, selectmode="browse")
        for c, t, w in (("on", "加入", 45), ("file", "檔案", 250), ("v", "聲音", 110), ("sim", "跟其他樣本", 85), ("note", "提醒", 200)):
            self.gt.heading(c, text=t); self.gt.column(c, width=px(w), anchor="center" if c == "on" else "w", stretch=c in ("file", "note"))
        self.gt.tag_configure("warn", foreground="#b36b00"); self.gt.tag_configure("off", foreground="#888")
        self.gt.pack(side="left", fill="both", expand=True)
        self.gt.bind("<<TreeviewSelect>>", lambda e: self.show()); self.gt.bind("<Double-1>", lambda e: self.toggle())
        Tip(self.gt, "聲音:這個人的說話片段占全部的比例。跟其他樣本:跟這位成員已有的樣本(和這次加入的其他檔案)有多像。\n雙擊切換要不要加入")
        self.player = ClipPlayer(self, lambda t: self.status.config(text=t))
        install_ime_fix(self); fit_window(self, 920, 520, parent=parent, min_w=720, min_h=380)
        self.protocol("WM_DELETE_WINDOW", self.close)
        if enable_drop(self, self.add): self.status.config(text="也可以把檔案拖曳到這個視窗")
        if files: self.add(files, segs)

    def name(self):
        return self.who.get().strip()

    def browse(self):
        fs = filedialog.askopenfilenames(parent=self, title="選擇單人說話的音檔或影片", filetypes=[("音訊/影片", " ".join("*" + e for e in MEDIA_EXT)), ("全部", "*.*")])
        if fs: self.add(list(fs))

    def add(self, paths, segs=None):
        if self.busy: return self.status.config(text="正在分析,完成後再加入其他檔案")
        fs = [p for p in dict.fromkeys(paths) if p.lower().endswith(MEDIA_EXT) and p not in self.files]
        if not fs: return self.status.config(text="沒有新的音檔或影片")
        jobs = []
        for p in fs:
            s, srt = segs, os.path.splitext(p)[0] + ".srt"
            if s is None and os.path.exists(srt):  # 旁邊有字幕:取樣用字幕的時段,比較準
                try: s = parse_srt(srt)
                except (OSError, ValueError): s = None
            jobs.append((p, s))
        self.busy, self.cancel = True, threading.Event()
        self.btn_add.config(state="disabled"); self.btn_stop.config(state="normal"); self.btn_save.config(state="disabled")
        self.status.config(text="準備分析聲音...")
        say = lambda t: self.after(0, lambda: self.winfo_exists() and self.status.config(text=t))

        def work():
            try: r, err = voice_scan(jobs, say, self.cancel), None
            except Exception as e: r, err = None, str(e) if isinstance(e, AIError) else f"{type(e).__name__}: {e}"
            try: self.after(0, self.added, fs, r, err)
            except (tk.TclError, RuntimeError): pass
        threading.Thread(target=work, daemon=True).start()

    def added(self, fs, r, err):
        if not self.winfo_exists(): return
        self.busy = False; self.btn_add.config(state="normal"); self.btn_stop.config(state="disabled")
        if err: self.fill(); return self.status.config(text=err)
        for p, x in zip(fs, r):
            self.files.append(p)
            if x.get("err"): self.rows.append(dict(media=p, g=None, k=0, on=False, err=x["err"]))
            # 最多的那個聲音先勾起來;沒有明顯占多數時不勾,讓使用者聽過再選
            for k, g in enumerate(x.get("groups") or []): self.rows.append(dict(media=p, g=g, k=k, on=k == 0 and g["r"] >= 0.5, err=""))
        self.fill()
        ok = [x for x in self.rows if x["g"]]
        self.status.config(text="分析完成。請雙擊右邊的片段聽聽看是不是本人,再按「儲存」" if ok else "沒有找到可以用的聲音")
        if ok and not self.gt.selection(): self.gt.selection_set(str(self.rows.index(ok[0])))

    def checks(self):
        on = [x["g"]["c"] for x in self.rows if x["on"]]
        return [voice_check(self.name(), x["g"]["c"], x["g"]["r"], [c for c in on if c != x["g"]["c"]]) if x["g"] else (None, [x["err"]]) for x in self.rows]

    def fill(self):
        sel = self.gt.selection()
        self.chk = self.checks()
        self.gt.delete(*self.gt.get_children())
        for i, (x, (sim, note)) in enumerate(zip(self.rows, self.chk)):
            v = f"{'主要' if x['k'] == 0 else '其他'} {x['g']['r'] * 100:.0f}%" if x["g"] else "—"
            self.gt.insert("", "end", iid=str(i), values=("✓" if x["on"] else "", os.path.basename(x["media"]), v, f"{sim * 100:.0f}%" if sim is not None else "—", "、".join(note)),
                           tags=("warn",) if note and (x["on"] or not x["g"]) else () if x["on"] else ("off",))
        if sel and self.gt.exists(sel[0]): self.gt.selection_set(sel[0])
        self.btn_save.config(state="normal" if any(x["on"] for x in self.rows) and not self.busy else "disabled")

    def cur(self):
        sel = self.gt.selection()
        return self.rows[int(sel[0])] if sel else None

    def show(self):
        x = self.cur()
        self.lt.delete(*self.lt.get_children())
        for i, (a, b) in enumerate(x["g"]["clips"] if x and x["g"] else []): self.lt.insert("", "end", iid=str(i), values=(f"{hms(a)}({b - a:.1f} 秒)",))
        if x and self.chk[self.rows.index(x)][1]: self.status.config(text=f"{os.path.basename(x['media'])}:{'、'.join(self.chk[self.rows.index(x)][1])}")

    def play(self):
        x, sel = self.cur(), self.lt.selection()
        if x and x["g"] and sel: self.player.play(x["media"], *x["g"]["clips"][int(sel[0])])

    def toggle(self):
        x = self.cur()
        if not x or not x["g"]: return
        x["on"] = not x["on"]
        for y in self.rows:  # 同一個檔案只能選一個聲音
            if x["on"] and y is not x and y["media"] == x["media"]: y["on"] = False
        self.fill()

    def save(self):
        n = self.name()
        if not n: return self.status.config(text="請先選成員,或輸入本名")
        if odd_name(n): return self.status.config(text=f"「{n}」看起來不是人名,請填完整的本名")
        self.fill()  # 名字可能剛改過,重新檢查
        on = [(x, note) for x, (_, note) in zip(self.rows, self.chk) if x["on"]]
        if not on: return
        bad = [f"• {os.path.basename(x['media'])[:50]}:{'、'.join(note)}" for x, note in on if note]
        if bad and not messagebox.askyesno("請再確認", "這些檔案有疑問:\n\n" + "\n".join(bad[:8]) + f"\n\n確定都是「{n}」本人的聲音嗎?", parent=self): return
        if not any(m["name"] == n for m in load_members()): put_member(new_member(n))
        put_voices([(n, x["g"]["c"], os.path.basename(x["media"])) for x, _ in on], "solo")
        self.close()
        if self.done_cb: self.done_cb(n, len(on))

    def close(self):
        self.cancel.set(); self.player.close(); self.destroy()


class VoiceListWindow(tk.Toplevel):
    """一位成員的聲音樣本:看來源、刪掉不對的、從音檔新增"""

    def __init__(self, win, name):
        super().__init__(win)
        self.win, self.who = win, name
        self.title(f"聲音樣本 - {name}"); self.transient(win)
        ttk.Label(self, text=f"單人音檔、多人連動各留最近 {VOICE_MAX} 個。「跟其他樣本」明顯偏低的可能是別人的聲音,可以刪掉。",
                  foreground="#666", wraplength=px(620), justify="left").pack(anchor="w", padx=10, pady=6)
        self.tree = ttk.Treeview(self, columns=("k", "f", "d", "sim"), show="headings", height=8, selectmode="extended")
        for c, t, w in (("k", "來源", 80), ("f", "檔案", 340), ("d", "日期", 90), ("sim", "跟其他樣本", 90)):
            self.tree.heading(c, text=t); self.tree.column(c, width=px(w), anchor="w", stretch=c == "f")
        self.tree.pack(fill="both", expand=True, padx=10)
        b = ttk.Frame(self); b.pack(fill="x", padx=10, pady=8)
        ttk.Button(b, text="從單人音檔新增...", command=lambda: VoiceAddWindow(self, win.app, name, done=lambda *a: self.fill())).pack(side="left")
        ttk.Button(b, text="刪除選取的", command=self.remove).pack(side="left", padx=4)
        ttk.Button(b, text="關閉", command=self.destroy).pack(side="right")
        fit_window(self, 680, 360, parent=win, min_w=520, min_h=260)
        self.fill()

    def fill(self):
        d = load_voices(); vs, src = d.get(self.who) or [], voice_src(d).get(self.who) or []
        V = [vdec(x) for x in vs]
        self.tree.delete(*self.tree.get_children())
        for i, (v, s) in enumerate(zip(V, src)):
            o = V[:i] + V[i + 1:]
            self.tree.insert("", "end", iid=str(i), values=("單人音檔" if s.get("k") == "solo" else "多人連動", s.get("f") or "(舊版存的,沒有紀錄)", s.get("d") or "",
                                                            f"{vdot(vmean(o), v) * 100:.0f}%" if o else "—"))
        if self.win.winfo_exists(): self.win.fill()

    def remove(self):
        idx = {int(x) for x in self.tree.selection()}
        if idx and messagebox.askyesno("刪除聲音樣本", f"刪除選取的 {len(idx)} 個聲音樣本?", parent=self): drop_voice(self.who, idx); self.fill()


def member_row(m, voices):
    return (m["name"], m["short"], "、".join(m["nick"]), "、".join(a + (f"→{b}" if b else "") for a, b in m["wrong"].items()),
            f"{len(voices[m['name']])} 個" if m["name"] in voices else "還沒有")


class SpeakerWindow(tk.Toplevel):
    """成員與說話者(從校對視窗開啟):1. 確認成員 2. 聽聲音分群、指定是誰 3. 名字歸戶"""
    NOT_ONE = "(混在一起 / 不是成員)"

    def __init__(self, pw, tab=0):
        super().__init__(pw)
        self.pw, self.app, self.busy, self.cancel = pw, pw.app, False, threading.Event()
        self.srt, self.emb, self.gwho, self.rows = pw.path, None, {}, []
        self.title("成員與說話者"); self.transient(pw)
        self.status = ttk.Label(self, text="", foreground="#0b5394", wraplength=px(860), justify="left")
        self.status.pack(side="bottom", anchor="w", padx=10, pady=6)
        nb = self.nb = ttk.Notebook(self); nb.pack(fill="both", expand=True, padx=8, pady=6)
        self.tab_members(nb); self.tab_voice(nb); self.tab_names(nb)
        install_ime_fix(self)
        fit_window(self, 920, 620, parent=pw, min_w=700, min_h=420)
        self.protocol("WM_DELETE_WINDOW", self.close)
        d = load_spk(self.srt)
        lib = {m["name"]: m for m in load_members()}
        if d["members"]: self.members = [lib.get(n) or new_member(n) for n in d["members"]]
        else:
            k, c = detect_members([self.srt], pw.media)
            self.members = k + [new_member(n) for n in c]
        self.fill_members(); self.fill_names()
        self.warn_names()
        nb.select(tab)

    # ---- 1. 成員 ----
    def tab_members(self, nb):
        fr = ttk.Frame(nb); nb.add(fr, text="1. 成員")
        ttk.Label(fr, text="這場有哪些人。名單從標題、說明欄判斷,可能不完整(檔名太長會被截斷),請確認後按「確認名單」。",
                  foreground="#666").pack(anchor="w", padx=6, pady=4)
        self.mt = ttk.Treeview(fr, columns=("name", "short", "nick", "wrong", "voice"), show="headings", height=7)
        for c, t, w in (("name", "本名", 180), ("short", "簡稱", 90), ("nick", "暱稱", 170), ("wrong", "聽錯的寫法", 250), ("voice", "聲音樣本", 80)):
            self.mt.heading(c, text=t); self.mt.column(c, width=px(w), anchor="w")
        self.mt.pack(fill="both", expand=True, padx=6)
        self.mt.bind("<Double-1>", lambda e: self.edit_member())
        b = ttk.Frame(fr); b.pack(fill="x", padx=6, pady=6)
        self.add_cb = ttk.Combobox(b, width=24); self.add_cb.pack(side="left")
        self.add_cb.config(postcommand=lambda: self.add_cb.config(values=[m["name"] for m in load_members() if m["name"] not in self.names()]))
        ttk.Button(b, text="加入", command=self.add_member).pack(side="left", padx=4)
        ttk.Button(b, text="編輯...", command=self.edit_member).pack(side="left")
        ttk.Button(b, text="移除", command=self.del_member).pack(side="left", padx=4)
        ttk.Button(b, text="確認名單", command=self.confirm).pack(side="right")
        self.vo_fr = ttk.Frame(fr); self.vo_fr.pack(fill="x", padx=6, pady=(0, 6))  # 聲音樣本齊不齊
        self.vo_lbl = ttk.Label(self.vo_fr, text=""); self.vo_lbl.pack(side="left")
        self.vo_btn = ttk.Button(self.vo_fr, text=""); self.vo_btn.pack(side="left", padx=6)

    def fill_voice(self):
        """還沒有聲音樣本的人:可以從他的單人音檔新增;大家都有了:可以直接自動標註,不用分群指定"""
        miss = [n for n in self.names() if n not in load_voices()]
        if len(self.members) < 2 or any(odd_name(n) for n in self.names()): return self.vo_fr.pack_forget()
        self.vo_fr.pack(fill="x", padx=6, pady=(0, 6))
        if miss:
            self.vo_lbl.config(text="還沒有聲音樣本:" + "、".join(miss), foreground="#b36b00")
            self.vo_btn.config(text="從單人音檔新增...", command=lambda: VoiceAddWindow(self, self.app, miss[0], done=self.voice_added))
        else:
            self.vo_lbl.config(text="大家都有聲音樣本了", foreground="#2e7d32")
            self.vo_btn.config(text="自動標註整份字幕", command=self.auto_mark)

    def voice_added(self, n, k):
        if not self.winfo_exists(): return
        self.fill_members()
        miss = [x for x in self.names() if x not in load_voices()]
        self.status.config(text=f"「{n}」加了 {k} 個聲音樣本。" + (f"還缺:{'、'.join(miss)}(也可以到「2. 聲音」用這場的聲音指定)" if miss else "大家都有樣本了,可以按「自動標註整份字幕」"))

    def auto_mark(self):
        """用聲音樣本直接標註(手動標過的句子不動,可以復原)"""
        if self.busy or not self.confirm(): return
        if not self.pw.media: return self.status.config(text="找不到影音檔,請先在校對視窗按「選擇媒體檔」")
        segs, media, names = [dict(s) for s in self.pw.segs], self.pw.media, self.names()
        man = {i: s["spk"] for i, s in enumerate(segs) if s.get("spk_m") and s.get("spk") in names}
        self.vo_btn.config(state="disabled"); self.status.config(text="準備分析聲音...")

        def job():
            emb = spk_embed(media, segs, len(names) + 2, self.say, self.cancel)
            d = load_voices()
            return emb, spk_assign(segs, emb, {n: [vdec(v) for v in d[n]] for n in names}, man)[0]

        def done(r, err):
            self.vo_btn.config(state="normal")
            if err: return self.status.config(text=err)
            if len(self.pw.segs) != len(segs): return self.status.config(text="分析時字幕的段落改過了,請再按一次")
            self.emb, es = r
            self.pw.spk_apply(es)
            if (self.emb.get("cl") or {}).get("c"): self.guess_groups(); self.fill_groups(); self.btn_mark.config(state="normal")
            n = sum(1 for e in es if e["n"])
            cnt = {m["short"]: sum(1 for e in es if e["n"] == m["name"]) for m in self.members}
            few = [k for k, v in cnt.items() if v < len(es) * 0.01]
            self.status.config(text=f"已標註 {n} / {len(es)} 段({'、'.join(f'{k} {v}' for k, v in cnt.items())}),{len(es) - n} 段不確定、沒有標註。"
                               + (f"{'、'.join(few)} 幾乎沒有標到,樣本可能跟這場的聲音差很多,可以到「2. 聲音」用這場的聲音指定。" if few else "請抽幾句聽聽看,")
                               + "確認後在校對視窗按「儲存」")
        self.work(job, done)

    def names(self):
        return [m["name"] for m in self.members]

    def fill_members(self):
        v = load_voices()
        self.mt.delete(*self.mt.get_children())
        for i, m in enumerate(self.members): self.mt.insert("", "end", iid=str(i), values=member_row(m, v))
        self.who_cb.config(values=self.names() + [self.NOT_ONE]); self.nwho.config(values=self.names())
        self.fill_voice()

    def warn_names(self):
        """名單裡有不像人名、或標題被截斷的名字 → 提醒先改成完整的本名"""
        odd = [m["name"] for m in self.members if odd_name(m["name"])]
        cut = [n for n in cut_names([self.srt], self.pw.media) if n in self.names()]
        t = (f"「{'」「'.join(odd)}」看起來不是人名(可能是影片 ID 的一部分)。" if odd else "") + (f"「{'」「'.join(cut)}」可能不完整(標題被截斷)。" if cut else "")
        if t: self.status.config(text=t + "請雙擊改成完整的本名,或移除;標題裡沒列到的人也請加入")
        return odd

    def add_member(self):
        n = self.add_cb.get().strip()
        if not n or n in self.names(): return
        self.members.append(next((m for m in load_members() if m["name"] == n), None) or new_member(n))
        self.add_cb.set(""); self.fill_members()

    def edit_member(self):
        sel = self.mt.selection()
        if not sel: return
        i = int(sel[0])
        def done(m, old):
            self.members[i] = m
            self.members = [x for k, x in enumerate(self.members) if k == i or x["name"] != m["name"]]  # 改成名單裡已經有的人 → 合併
            self.fill_members()
            for x in self.rows:
                if x["who"] == old: x["who"] = m["name"]
            self.fill_names(); self.pw.spk_rename(old, m["name"])
            if old and old != m["name"]:
                n = self.app.rename_in_summary(self.srt)
                self.status.config(text=f"「{old}」已改成「{m['name']}」,說話者標註" + ("和已經整理好的摘要" if n else "") + "也一起改了")
        MemberDialog(self, self.members[i], done)

    def del_member(self):
        for x in sorted((int(s) for s in self.mt.selection()), reverse=True): self.members.pop(x)
        self.fill_members()

    def confirm(self):
        if len(self.members) < 2: return self.status.config(text="多人連動至少要有兩位成員")
        if self.warn_names(): return
        lib = {m["name"] for m in load_members()}
        for m in self.members:
            if m["name"] not in lib: put_member(m)
        d = load_spk(self.srt)
        d["members"] = self.names()
        d["segs"] = [e for e in d["segs"] if not e.get("n") or e["n"] in d["members"]]
        save_spk(self.srt, d)
        self.pw.spk_reload(); self.fill_members()
        new = [x for x in nick_hints(self.pw.segs, self.members) if not any(x["w"] == y["w"] for y in self.rows)]
        if new: self.rows += new; self.fill_names()
        self.status.config(text="名單已確認。" + (f"還沒歸戶的稱呼:{'、'.join(x['w'] for x in new[:6])},已經先填在「3. 名字」,確認後按「儲存並套用」" if new else
                                                "接著分辨誰在說話(下面的聲音樣本,或「2. 聲音」),或到「3. 名字」整理暱稱與聽錯的寫法"))
        return True

    # ---- 2. 聲音 ----
    def tab_voice(self, nb):
        fr = ttk.Frame(nb); nb.add(fr, text="2. 聲音")
        ttk.Label(fr, text="程式依聲音把字幕分成幾群。選一群,雙擊右邊的句子聽聽看是誰,再指定成員;同一個人可能分成兩群,都指定給他就好。"
                           "全部指定完按「標記整份字幕」。不確定的句子不會標註,之後可以在校對視窗逐句修改。",
                  foreground="#666", wraplength=px(860), justify="left").pack(anchor="w", padx=6, pady=4)
        b = ttk.Frame(fr); b.pack(fill="x", padx=6)
        self.btn_an = ttk.Button(b, text="分析聲音", command=self.analyze); self.btn_an.pack(side="left")
        ttk.Label(b, text="選取的這群是").pack(side="left", padx=(16, 4))
        self.who_cb = ttk.Combobox(b, state="readonly", width=26); self.who_cb.pack(side="left")
        self.who_cb.bind("<<ComboboxSelected>>", lambda e: self.set_who())
        self.btn_mark = ttk.Button(b, text="標記整份字幕", command=self.mark, state="disabled"); self.btn_mark.pack(side="right")
        pan = ttk.Frame(fr); pan.pack(fill="both", expand=True, padx=6, pady=6)
        self.gt = ttk.Treeview(pan, columns=("g", "n", "who"), show="headings", height=8, selectmode="browse")
        for c, t, w in (("g", "群", 50), ("n", "句數", 60), ("who", "是誰", 190)):
            self.gt.heading(c, text=t); self.gt.column(c, width=px(w), anchor="w", stretch=c == "who")
        self.gt.pack(side="left", fill="y")
        self.gt.bind("<<TreeviewSelect>>", lambda e: self.show_group())
        self.lt = ttk.Treeview(pan, columns=("time", "text"), show="headings", height=8, selectmode="browse")
        for c, t, w in (("time", "時間", 90), ("text", "代表句(雙擊播放)", 460)):
            self.lt.heading(c, text=t); self.lt.column(c, width=px(w), anchor="w", stretch=c == "text")
        self.lt.pack(side="left", fill="both", expand=True, padx=(6, 0))
        self.lt.bind("<Double-1>", lambda e: self.play_line())

    def say(self, t):
        self.after(0, lambda: self.winfo_exists() and self.status.config(text=t))

    def work(self, fn, done):
        """背景執行 fn,完成後在主執行緒呼叫 done(結果, 錯誤訊息)"""
        self.busy = True; self.cancel = threading.Event()
        def run():
            try: r, err = fn(), None
            except Exception as e: r, err = None, str(e) if isinstance(e, AIError) else f"{type(e).__name__}: {e}"
            def fin():
                if not self.winfo_exists(): return
                self.busy = False; done(r, err)
            try: self.after(0, fin)
            except (tk.TclError, RuntimeError): pass
        threading.Thread(target=run, daemon=True).start()

    def analyze(self):
        if self.busy: return
        if not self.pw.media: return self.status.config(text="找不到影音檔,請先在校對視窗按「選擇媒體檔」")
        if len(self.members) < 2 or not self.confirm(): return self.status.config(text="請先在「1. 成員」確認名單(至少兩位)")
        self.btn_an.config(state="disabled"); self.status.config(text="準備分析聲音...")
        segs, media, k = [dict(s) for s in self.pw.segs], self.pw.media, len(self.members) + 2
        def done(r, err):
            self.btn_an.config(state="normal")
            if err: return self.status.config(text=err)
            self.emb = r
            if not (r.get("cl") or {}).get("c"): return self.status.config(text="夠長的句子太少,沒辦法分群;請在校對視窗替每位成員標幾句,再按「標記整份字幕」")
            self.guess_groups(); self.fill_groups()
            self.btn_mark.config(state="normal")
            self.status.config(text="分好了。每一群聽一兩句,指定是誰" + ("(有聲音樣本的成員已經先填好,請確認)" if any(self.gwho.values()) else ""))
        self.work(lambda: spk_embed(media, segs, k, self.say, self.cancel), done)

    def guess_groups(self):
        v = {n: vmean([vdec(x) for x in load_voices()[n]]) for n in self.names() if n in load_voices()}
        self.gwho = {}
        for j, c in enumerate(self.emb["cl"]["c"]):
            r = sorted(((vdot(vdec(c), x), n) for n, x in v.items()), reverse=True)
            self.gwho[j] = r[0][1] if len(v) == len(self.members) and r and r[0][0] > 0.55 else ""

    def fill_groups(self):
        cnt = {}
        for _, _, j, _ in self.emb["cl"]["l"]: cnt[j] = cnt.get(j, 0) + 1
        self.gt.delete(*self.gt.get_children())
        for j in sorted(cnt, key=lambda j: -cnt[j]): self.gt.insert("", "end", iid=str(j), values=(chr(65 + j), cnt[j], self.gwho.get(j, "")))
        first = self.gt.get_children()
        if first: self.gt.selection_set(first[0])

    def show_group(self):
        sel = self.gt.selection()
        if not sel: return
        j = int(sel[0])
        self.who_cb.set(self.gwho.get(j, ""))
        idx = {spk_key(s): i for i, s in enumerate(self.pw.segs)}
        # 代表句:最接近這群中心的,字多的優先
        ls = sorted((x for x in self.emb["cl"]["l"] if x[2] == j), key=lambda x: -x[3])[:30]
        self.lt.delete(*self.lt.get_children())
        for a, b, _, _ in sorted(ls, key=lambda x: -(x[3] + min(x[1] - x[0], 6) * 0.02))[:12]:
            i = idx.get(f"{a:.2f}-{b:.2f}")
            if i is not None: self.lt.insert("", "end", iid=str(i), values=(hms(a), flat(self.pw.segs[i]["text"])))

    def play_line(self):
        sel = self.lt.selection()
        if sel: self.pw.select(int(sel[0]), play=True)

    def set_who(self):
        sel = self.gt.selection()
        if not sel: return
        j = int(sel[0]); self.gwho[j] = self.who_cb.get()
        self.gt.set(sel[0], "who", self.gwho[j])

    def mark(self):
        if self.busy or not self.emb: return
        segs = self.pw.segs
        man = {i: s["spk"] for i, s in enumerate(segs) if s.get("spk_m") and s.get("spk") in self.names()}
        samples = {n: [vdec(self.emb["cl"]["c"][j]) for j, w in self.gwho.items() if w == n] for n in self.names()}
        for i, n in man.items():  # 手動標過的句子也是樣本
            v = (self.emb["vec"].get(spk_key(segs[i])) or [None])[0]
            if v and segs[i]["end"] - segs[i]["start"] >= 1.5: samples[n].append(vdec(v))
        miss = [n for n, v in samples.items() if not v]
        if miss:
            return self.status.config(text=f"還沒有指定:{'、'.join(miss)}。如果每一群都不是他,請在校對視窗替他標幾句(說話者欄),再按一次")
        es, cent = spk_assign(segs, self.emb, samples, man)
        add_voices(cent, os.path.basename(self.pw.media or self.srt))
        self.pw.spk_apply(es)
        self.fill_members()
        n = sum(1 for e in es if e["n"])
        cnt = {m["short"]: sum(1 for e in es if e["n"] == m["name"]) for m in self.members}
        self.status.config(text=f"已標註 {n} / {len(es)} 段({'、'.join(f'{k} {v}' for k, v in cnt.items())}),{len(es) - n} 段不確定、沒有標註。"
                                "聲音樣本已記住,下次同樣的成員會自動標註。確認後在校對視窗按「儲存」")

    # ---- 3. 名字歸戶 ----
    def tab_names(self, nb):
        fr = ttk.Frame(nb); nb.add(fr, text="3. 名字")
        ttk.Label(fr, text="同一個人在字幕裡的不同寫法。AI 先猜,請確認「是誰」:暱稱 = 字幕保留、摘要換成本名;"
                           "聽錯 = 摘要換成本名,有填「修正成」的才會改字幕。", foreground="#666", wraplength=px(860), justify="left").pack(anchor="w", padx=6, pady=4)
        b = ttk.Frame(fr); b.pack(fill="x", padx=6)
        self.btn_nm = ttk.Button(b, text="用 AI 找出名字", command=self.find_names); self.btn_nm.pack(side="left")
        ttk.Button(b, text="儲存並套用", command=self.save_names).pack(side="right")
        self.nt = ttk.Treeview(fr, columns=("w", "n", "who", "kind", "fix", "ex"), show="headings", height=8, selectmode="extended")
        for c, t, w in (("w", "字幕裡的寫法", 120), ("n", "次數", 50), ("who", "是誰", 170), ("kind", "類型", 60), ("fix", "修正成", 120), ("ex", "例句", 320)):
            self.nt.heading(c, text=t); self.nt.column(c, width=px(w), anchor="w", stretch=c == "ex")
        self.nt.pack(fill="both", expand=True, padx=6, pady=6)
        self.nt.bind("<<TreeviewSelect>>", lambda e: self.name_sel())
        b = ttk.Frame(fr); b.pack(fill="x", padx=6, pady=(0, 6))
        ttk.Label(b, text="是誰").pack(side="left")
        self.nwho = ttk.Combobox(b, state="readonly", width=24); self.nwho.pack(side="left", padx=4)
        self.nkind = ttk.Combobox(b, state="readonly", width=6, values=["暱稱", "聽錯"]); self.nkind.pack(side="left"); self.nkind.current(0)
        ttk.Label(b, text="修正成").pack(side="left", padx=(8, 0))
        self.nfix = ttk.Entry(b, width=16); self.nfix.pack(side="left", padx=4)
        ttk.Button(b, text="套用到選取的", command=self.name_set).pack(side="left")
        ttk.Button(b, text="不是成員(移除)", command=self.name_del).pack(side="left", padx=4)
        self.nadd = ttk.Entry(b, width=14); self.nadd.pack(side="left", padx=(16, 2))
        ttk.Button(b, text="自己加一個", command=self.name_add).pack(side="left")

    def fill_names(self):
        self.nt.delete(*self.nt.get_children())
        for i, x in enumerate(self.rows):
            self.nt.insert("", "end", iid=str(i), values=(x["w"], x["n"], x["who"], "聽錯" if x["kind"] == "wrong" else "暱稱", x["fix"] if x["kind"] == "wrong" else "", x["ex"]))

    def find_names(self):
        if self.busy: return
        if len(self.members) < 2: return self.status.config(text="請先在「1. 成員」確認名單")
        c, segs, ms = dict(self.app.ai_set), [dict(s) for s in self.pw.segs], list(self.members)
        self.btn_nm.config(state="disabled"); self.status.config(text="AI 找名字中...")
        def done(r, err):
            self.btn_nm.config(state="normal"); self.app.ai_idle()
            if err: return self.status.config(text=f"找名字失敗:{err}")
            self.rows = r + [x for x in self.rows if not any(x["w"] == y["w"] for y in r)]
            for x in self.rows: x["fix"] = ""  # 預設只歸戶、不改字幕;要改字幕的由使用者填「修正成」
            self.fill_names()
            self.status.config(text=f"找到 {len(r)} 個可能的稱呼,請確認後按「儲存並套用」" if r else "沒有找到新的稱呼")
        self.work(lambda: name_guess(AI(c, self.say, self.cancel), segs, ms, self.say), done)

    def name_sel(self):
        sel = self.nt.selection()
        if len(sel) != 1: return
        x = self.rows[int(sel[0])]
        self.nwho.set(x["who"]); self.nkind.current(1 if x["kind"] == "wrong" else 0)
        self.nfix.delete(0, "end"); self.nfix.insert(0, x["fix"])

    def name_set(self):
        for s in self.nt.selection():
            x = self.rows[int(s)]
            if self.nwho.get(): x["who"] = self.nwho.get()
            x["kind"] = "wrong" if self.nkind.current() == 1 else "nick"
            x["fix"] = self.nfix.get().strip() if x["kind"] == "wrong" else ""
        self.fill_names()

    def name_del(self):
        for i in sorted((int(s) for s in self.nt.selection()), reverse=True): self.rows.pop(i)
        self.fill_names()

    def name_add(self):
        w = self.nadd.get().strip()
        if not w or any(x["w"] == w for x in self.rows): return
        txt = [flat(s["text"]) for s in self.pw.segs]
        self.rows.append(dict(w=w, n=sum(t.count(w) for t in txt), ex=next((t for t in txt if w in t), ""), who=self.nwho.get(), kind="nick", fix=""))
        self.nadd.delete(0, "end"); self.fill_names(); self.nt.selection_set(str(len(self.rows) - 1))

    def save_names(self):
        rows = [x for x in self.rows if x["who"] in self.names()]
        if not rows: return self.status.config(text="沒有要儲存的(「是誰」要選成員)")
        for m in self.members:
            for x in rows:
                if x["who"] != m["name"]: continue
                if x["kind"] == "wrong": m["wrong"][x["w"]] = x["fix"]
                elif x["w"] not in m["nick"]: m["nick"].append(x["w"])
            put_member(m)
        self.rows = [x for x in self.rows if x not in rows]
        self.confirm()
        n = self.pw.fix_heard_all(self.members)
        self.fill_names()
        self.status.config(text=f"已存進成員表 {len(rows)} 個" + (f";字幕改了 {n} 段,確認後按「儲存」" if n else "") + "。摘要要重新整理才會套用")

    def close(self):
        self.cancel.set()
        self.destroy()


class AiRunDialog(tk.Toplevel):
    """對既有字幕執行 AI 後製:選檔案與要做的事"""

    def __init__(self, app, files):
        super().__init__(app)
        self.app, self.files = app, files
        self.title("AI 後製既有字幕"); self.transient(app)
        pad = dict(padx=10, pady=3)
        ttk.Label(self, text=f"{len(files)} 個字幕:" + "、".join(os.path.basename(f) for f in files[:3])
                  + ("…" if len(files) > 3 else ""), wraplength=px(480)).pack(anchor="w", **pad)
        a = app.ai_set
        fr = ttk.Frame(self); fr.pack(anchor="w", **pad)
        ttk.Label(fr, text="AI 校正").pack(side="left")
        self.fix = ttk.Combobox(fr, values=[x for x, _ in FIX_MODES], state="readonly", width=20)
        self.fix.current([y for _, y in FIX_MODES].index(a.get("fix")) if a.get("fix") in [y for _, y in FIX_MODES] else 0)
        self.fix.pack(side="left", padx=4)
        self.tr = tk.BooleanVar(value=a.get("tr")); self.sm = tk.BooleanVar(value=a.get("summary"))
        ttk.Checkbutton(self, text=f"翻譯成雙語字幕({dict((y, x) for x, y in AI_TL).get(a.get('tl'), a.get('tl'))})",
                        variable=self.tr).pack(anchor="w", **pad)
        ttk.Checkbutton(self, text="整理摘要、重點、YouTube 章節", variable=self.sm).pack(anchor="w", **pad)
        # 頻道專用術語:自動依資料夾 / 檔名判斷,或手動指定(術語表裡的 [頻道 …] 區段)
        dp = app.cur_dict_path()
        self.chans = term_channels(load_terms(dp)) if dp else []
        fr = ttk.Frame(self); fr.pack(anchor="w", **pad)
        ttk.Label(fr, text="翻譯的頻道專用術語").pack(side="left")
        self.chan = ttk.Combobox(fr, state="readonly", width=40,
                                 values=["自動判斷(依資料夾 / 檔名裡的頻道名稱)", "不用頻道專用術語"] + [chan_label(c) for c in self.chans])
        self.chan.current(0); self.chan.pack(side="left", padx=4)
        if not self.chans: self.chan.config(state="disabled")
        fr = ttk.Frame(self); fr.pack(anchor="w", **pad)
        ttk.Label(fr, text="多人連動").pack(side="left")
        self.collab = ttk.Combobox(fr, values=[x for x, _ in COLLAB_ITEMS], state="readonly", width=6)
        self.collab.current([y for _, y in COLLAB_ITEMS].index(a.get("collab")) if a.get("collab") in [y for _, y in COLLAB_ITEMS] else 0)
        self.collab.pack(side="left", padx=4)
        col = collab_info([files[0]], a, app.media_of_srt(files[0]) or find_media(files[0]))
        ttk.Label(fr, text=("第一個檔案看起來是連動:" + "、".join(m["short"] for m in col["members"])) if col["on"] and col["members"] else "",
                  foreground="#0b5394").pack(side="left", padx=4)
        bar = ttk.Frame(self); bar.pack(fill="x", padx=10, pady=8)
        ttk.Button(bar, text="取消", command=self.destroy).pack(side="right")
        ttk.Button(bar, text="開始", command=self.go).pack(side="right", padx=4)
        install_ime_fix(self)

    def go(self, skip_host=False):
        k = self.chan.current()
        tasks = dict(fix=FIX_MODES[self.fix.current()][1], tr=self.tr.get(), summary=self.sm.get(),
                     chan="auto" if k <= 0 else "none" if k == 1 else chan_key(self.chans[k - 2]))
        if tasks["fix"] == "off" and not tasks["tr"] and not tasks["summary"]:
            return messagebox.showinfo("提示", "請至少選一項", parent=self)
        tasks["collab"] = COLLAB_ITEMS[self.collab.current()][1]
        if not self.app.dict_check(self.files, self): return
        if len(self.files) == 1 and (tasks["summary"] or tasks["tr"]):  # 好幾個檔案時不打斷,沒確認的列在待補
            f = self.files[0]
            if not self.app.member_check([f], self, lambda: ProofWindow(self.app, f, media=self.app.media_of_srt(f) or find_media(f)).speakers_open(0), tasks["collab"]): return
            if tasks["summary"] and not skip_host and tasks["collab"] != "on" and not self.app.host_check([f], self, lambda: self.winfo_exists() and self.go(True)): return
        self.destroy()
        self.app.run_ai_job(self.files, tasks, "AI 後製既有字幕")


def merge_core(stem):
    # 去掉檔名最後的編號(part1 / _2 / (2) / 第2部…),剩下的部分相同就當成同一場
    return re.sub(r"[\s_\-.(\[]*(?:part|pt|p|第)?\s*\d{1,3}(?:部|段)?[)\]]?$", "", stem, flags=re.I)


def merge_candidates(srt):
    """同一場直播的其他字幕:同資料夾裡 YouTube 影片 ID 相同,或檔名只差在最後的編號"""
    d, stem = os.path.dirname(srt), os.path.basename(sub_base(srt))
    vid = split_id(stem)[1]
    core = merge_core(stem)
    out = []
    try: names = sorted(os.listdir(d or "."))
    except OSError: return out
    for f in names:
        p = os.path.join(d, f)
        if not f.lower().endswith(".srt") or f.lower().endswith((".bi.srt", ".orig.srt", ".partial.srt", ".spk.srt")): continue
        st = os.path.basename(sub_base(p))
        if st == stem: continue
        if (vid and vid in st) or (core != stem and len(core) >= 2 and merge_core(st) == core):
            out.append(p)
    return out


class MergeDialog(tk.Toplevel):
    """合併整理:勾選同一場直播的其他字幕(依勾選的順序 = 檔名順序接起來)"""

    def __init__(self, win):
        super().__init__(win)
        self.win = win; self.title("合併整理"); self.transient(win)
        ttk.Label(self, text="同一場直播分成好幾個檔案時,勾選要一起整理的字幕(依檔名順序接起來,後一個檔案的時間接在前一個後面)",
                  wraplength=px(520), justify="left").pack(anchor="w", padx=10, pady=6)
        self.box = ttk.Frame(self); self.box.pack(fill="both", expand=True, padx=10)
        self.vars = []
        for p in merge_candidates(win.srts[0]) + [p for p in win.srts[1:] if p not in merge_candidates(win.srts[0])]:
            self.add(p, p in win.srts[1:] or True)
        if not self.vars:
            ttk.Label(self.box, text="(同資料夾裡沒找到看起來是同一場的字幕,可以按「選其他檔案」)", foreground="#888").pack(anchor="w")
        bar = ttk.Frame(self); bar.pack(fill="x", padx=10, pady=8)
        ttk.Button(bar, text="選其他檔案...", command=self.browse).pack(side="left")
        ttk.Button(bar, text="取消", command=self.destroy).pack(side="right")
        ttk.Button(bar, text="確定", command=self.ok).pack(side="right", padx=4)
        fit_window(self, 600, 360, parent=win, min_w=420, min_h=200)

    def add(self, p, on):
        v = tk.BooleanVar(value=on)
        ttk.Checkbutton(self.box, text=os.path.basename(p), variable=v).pack(anchor="w")
        self.vars.append((p, v))

    def browse(self):
        fs = filedialog.askopenfilenames(parent=self, title="選擇同一場直播的其他字幕", filetypes=[("SRT 字幕", "*.srt")],
                                         initialdir=os.path.dirname(self.win.srts[0]))
        for f in map(main_srt, fs):
            if f not in [p for p, _ in self.vars] and os.path.normcase(f) != os.path.normcase(self.win.srts[0]): self.add(f, True)

    def ok(self):
        sel = [p for p, v in self.vars if v.get()]
        self.win.set_srts(sorted([self.win.srts[0]] + sel, key=lambda p: os.path.basename(p)))
        self.destroy()


class SetlistDialog(tk.Toplevel):
    """歌單:貼上確認過的歌單,或從影片的留言 / 概要欄找;沒匯入過時先列出 AI 判斷的歌單讓使用者一次確認 / 修改。
    存成字幕旁的 .setlist.txt;已整理過的,歌單立刻換成這份,再按「重新修正」修正有歌的段落"""

    def __init__(self, sw):
        super().__init__(sw)
        self.sw, self.cands, self.busy = sw, [], False
        self.title("歌單"); self.transient(sw)
        top = ttk.Frame(self); top.pack(fill="x", padx=8, pady=(6, 0))
        self.btn_find = ttk.Button(top, text="從留言 / 概要欄找", command=self.find); self.btn_find.pack(side="left")
        Tip(self.btn_find, "用 yt-dlp 抓這支影片的概要欄與留言(不下載影片),找出觀眾整理的時間戳歌單;\n"
                           "會員影片沿用「加入網址」視窗的 cookies 設定")
        self.find_lbl = ttk.Label(top, text="", foreground="#0b5394"); self.find_lbl.pack(side="left", padx=8)
        self.ctree = ttk.Treeview(self, columns=("src", "n", "first"), show="headings", height=4, selectmode="browse")
        for c, t, w in (("src", "來源", 260), ("n", "首數", 50), ("first", "內容", 360)):
            self.ctree.heading(c, text=t); self.ctree.column(c, width=px(w), anchor="w")
        self.ctree.bind("<<TreeviewSelect>>", lambda e: self.pick())
        self.hint = ttk.Label(self, text="每行一首,時間在行中任何位置都可以:「0:06:28 曲名 / 歌手」「06:28 - 10:14 曲名 - 歌手」、"
                                         "YouTube 留言的「[00:06:28](網址) ~ [00:10:14](網址) 01| 曲名(讀音) | 歌手」或 Markdown 表格都能直接貼。"
                                         "曲名後面的英文 / 羅馬拼音讀音會自動拿掉。時間是這個字幕的時間",
                              foreground="#666", wraplength=px(680), justify="left")
        self.hint.pack(anchor="w", padx=8, pady=4)
        self.t = tk.Text(self, wrap="none", font=("Microsoft JhengHei UI", 10), undo=True, height=14)
        self.t.pack(fill="both", expand=True, padx=8)
        try: cur = open(setlist_path(sw.srts[0]), encoding="utf-8-sig").read()
        except OSError: cur = ""
        if not cur and sw.r and sw.r.get("setlist"):  # 還沒匯入:先列出 AI 判斷的歌單,確認 / 修改後儲存
            cur = setlist_lines(sw.r["setlist"])
            self.hint.config(text="下面是 AI 判斷的歌單(可能有錯):請修改曲名、原唱、時間,刪掉不是歌的行,再按「儲存」;"
                                  "或按「從留言 / 概要欄找」用觀眾整理的歌單", foreground="#b45309")
        self.t.insert("1.0", cur)
        self.t.bind("<KeyRelease>", lambda e: self.preview())
        bar = ttk.Frame(self); bar.pack(fill="x", padx=8, pady=6)
        self.lbl = ttk.Label(bar, text="", foreground="#0b5394"); self.lbl.pack(side="left")
        ttk.Button(bar, text="取消", command=self.close).pack(side="right")
        ttk.Button(bar, text="儲存", command=self.save).pack(side="right", padx=4)
        ttk.Button(bar, text="清除匯入的歌單", command=self.clear).pack(side="right")
        install_ime_fix(self)
        fit_window(self, 760, 560, parent=sw, min_w=520, min_h=340)
        self.preview()
        self.protocol("WM_DELETE_WINDOW", self.close)

    def preview(self):
        st = parse_setlist(self.t.get("1.0", "end"))
        unk = sum(1 for x in st if song_unknown(x["title"]))
        self.lbl.config(text=f"讀到 {len(st)} 首" + (f":{st[0]['start']} {st[0]['title']} … {st[-1]['start']} {st[-1]['title']}" if st else "")
                             + (f";{unk} 首曲名不明" if unk else ""))
        return st

    def find(self):
        if self.busy: return
        vid = video_id_of(self.sw.srts[0])
        if not vid: return self.find_lbl.config(text="從檔名 / .info.json 找不到 YouTube 影片 ID", foreground="#c0392b")
        self.busy = True; self.btn_find.config(state="disabled")
        self.find_lbl.config(text=f"抓 {vid} 的概要欄與留言中(留言多時要等一下)...", foreground="#0b5394")
        dl = dict(self.sw.app.dl_set)

        def work():
            try: c, err = fetch_setlist_candidates(vid, dl), None
            except Exception as e: c, err = [], str(e)
            self.after(0, self.found, c, err)
        threading.Thread(target=work, daemon=True).start()

    def found(self, cands, err):
        if not self.winfo_exists(): return
        self.busy = False; self.btn_find.config(state="normal")
        if err: return self.find_lbl.config(text=err[:200], foreground="#c0392b")
        self.cands = cands
        self.ctree.delete(*self.ctree.get_children())
        if not cands: return self.find_lbl.config(text="概要欄與留言裡沒找到歌單(要有 3 行以上帶時間的才算)", foreground="#b45309")
        self.ctree.pack(fill="x", padx=8, pady=4, before=self.hint)
        for i, c in enumerate(cands):
            self.ctree.insert("", "end", iid=str(i), values=(c["src"], len(c["songs"]), " / ".join(x["title"] for x in c["songs"][:4]) + " …"))
        self.find_lbl.config(text=f"找到 {len(cands)} 個候選,選一個會放進下面,確認後按「儲存」", foreground="#0b5394")
        self.ctree.selection_set("0")

    def pick(self):
        sel = self.ctree.selection()
        if not sel: return
        # 放整理過的格式(去掉網址、讀音),方便確認 / 修改
        self.t.delete("1.0", "end"); self.t.insert("1.0", setlist_lines(self.cands[int(sel[0])]["songs"]))
        self.hint.config(text=f"來自{self.cands[int(sel[0])]['src']}:請確認曲名、歌手、時間,刪掉不是歌的行,再按「儲存」", foreground="#666")
        self.preview()

    def save(self):
        st = self.preview()
        if not st: return self.lbl.config(text="沒有讀到任何一首(每行要有時間)")
        write_text(setlist_path(self.sw.srts[0]), setlist_lines(st) + "\n")
        self.apply(st)

    def clear(self):
        try: os.remove(setlist_path(self.sw.srts[0]))
        except OSError: pass
        self.apply([])

    def apply(self, st):
        sw = self.sw
        if sw.r:
            if st: sw.r["setlist"] = known_setlist(st, sw.r.get("timeline") or [], sw.r.get("duration") or 1e9)
            sw.save_result(); sw.show(); sw.update_type_lbl()
            sw.todo_lbl.config(text="歌單已更新;按「重新修正」讓有歌的段落改用這份歌單" if sw.r.get("maps") else "歌單已更新")
            sw.nb.select(4)
        else:
            sw.status.config(text=f"已匯入歌單 {len(st)} 首,整理時會直接採用")
        self.close()

    def close(self):
        self.destroy()


class HostDialog(tk.Toplevel):
    """單人直播:確認主播是誰、字幕裡的稱呼各是誰(存進成員表,同一個頻道只要確認一次)"""
    HOST, NONE = "主播", "(不處理)"

    def __init__(self, parent, app, srts, media=None, then=None):
        super().__init__(parent)
        self.app, self.srts, self.media, self.then_cb, self.rows, self.prof = app, list(srts), media, then, [], {}
        self.withdraw(); self.title("確認主播與人名"); self.transient(parent)
        self.player = ClipPlayer(self, lambda t: self.winfo_exists() and self.status.config(text=t))
        ttk.Label(self, text="整理前先確認這場的主播是誰,摘要才不會把主播寫成兩個人。同一個頻道只要確認一次。",
                  foreground="#666", wraplength=px(860), justify="left").pack(anchor="w", padx=10, pady=(8, 2))
        m, how, _ = host_member(srts, media)
        fr = ttk.Frame(self); fr.pack(fill="x", padx=10, pady=4)
        ttk.Label(fr, text="主播本名").pack(side="left")
        self.name = ttk.Combobox(fr, width=20); self.name.pack(side="left", padx=4)
        self.name.config(postcommand=lambda: self.name.config(values=[x["name"] for x in load_members()]))
        self.name.set(m["name"] if m else "")
        Tip(self.name, "摘要裡一律用這個寫法")
        ttk.Label(fr, text="其他稱呼").pack(side="left", padx=(12, 0))
        self.nick = ttk.Entry(fr, width=34); self.nick.pack(side="left", padx=4)
        if m: self.nick.insert(0, ", ".join(x for x in dict.fromkeys(m["nick"])))
        help_icon(fr, "真的會這樣叫的稱呼,用逗號分隔(例:よしか、YOSHIKA);字幕保留原樣,摘要換成本名").pack(side="left")
        self.from_lbl = ttk.Label(fr, text=f"依{how}" if how else "標題與音檔標籤都看不出主播", foreground="#0b5394" if how else "#b36b00"); self.from_lbl.pack(side="left", padx=8)
        ttk.Label(self, text="字幕裡的稱呼是誰:選一列聽聽看,再從下面指定。已經填好的是程式猜的,請看過;不確定的留空白就好。",
                  foreground="#666").pack(anchor="w", padx=10, pady=(6, 0))
        bar = ttk.Frame(self); bar.pack(side="bottom", fill="x", padx=10, pady=8)
        ttk.Button(bar, text="取消", command=self.close).pack(side="right")
        self.btn_ok = ttk.Button(bar, text="確認" + ("並開始" if then else ""), command=self.ok); self.btn_ok.pack(side="right", padx=4)
        if then: ttk.Button(bar, text="這次先跳過", command=self.skip).pack(side="right")
        self.btn_net = ttk.Button(bar, text="重新從頻道查資料", command=self.scan); self.btn_net.pack(side="left")
        Tip(self.btn_net, "用 yt-dlp 抓這部影片的概要欄、頻道簡介與近期影片標題,找出人名的正確寫法;\n只送出影片與頻道的網址,不會送出字幕")
        self.status = ttk.Label(self, text="", foreground="#0b5394", wraplength=px(860), justify="left"); self.status.pack(side="bottom", anchor="w", padx=10)
        b = ttk.Frame(self); b.pack(side="bottom", fill="x", padx=10, pady=4)
        ttk.Button(b, text="▶ 播放例句", command=self.play).pack(side="left")
        ttk.Label(b, text="選取的是").pack(side="left", padx=(14, 4))
        self.who = ttk.Combobox(b, width=22); self.who.pack(side="left")
        self.who.config(postcommand=lambda: self.who.config(values=[self.HOST, self.NONE] + list(dict.fromkeys(
            [r["who"] for r in self.rows if r["who"] not in ("", self.HOST)] + [x["name"] for x in load_members()]))))
        Tip(self.who, "「主播」、成員表裡的人,或直接打上本名(例:巫てんり)")
        self.wrong = tk.BooleanVar(value=False)
        c = ttk.Checkbutton(b, text="是聽錯的寫法", variable=self.wrong); c.pack(side="left", padx=8)
        Tip(c, "勾選 = 語音辨識聽錯(例:ユシカ、吉川)\n不勾 = 真的會這樣叫的稱呼(例:天理)")
        ttk.Button(b, text="指定", command=self.assign).pack(side="left")
        self.fix = tk.BooleanVar(value=True)
        c = ttk.Checkbutton(b, text="聽錯的寫法連字幕一起改", variable=self.fix); c.pack(side="right")
        Tip(c, "下次 AI 後製時,把主播名字聽錯的寫法改回正確寫法(原字幕會保留成 .orig.srt)。\n吉川、石川這種也可能是真的人名或地名的,請先聽過再指定")
        fr = ttk.Frame(self); fr.pack(fill="both", expand=True, padx=10, pady=4)
        self.tree = ttk.Treeview(fr, columns=("w", "n", "who", "ex", "why"), show="headings", selectmode="extended", height=9)
        for c, t, w in (("w", "字幕裡的寫法", 120), ("n", "次數", 50), ("who", "是誰", 150), ("ex", "例句", 300), ("why", "依據", 230)):
            self.tree.heading(c, text=t); self.tree.column(c, width=px(w), anchor="w", stretch=c in ("ex", "why"))
        self.tree.tag_configure("set", foreground="#1e7e34")
        sb = ttk.Scrollbar(fr, orient="vertical", command=self.tree.yview); self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y"); self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<Double-1>", lambda e: self.play()); self.tree.bind("<<TreeviewSelect>>", self.on_sel)
        self.protocol("WM_DELETE_WINDOW", self.close)
        install_ime_fix(self)
        fit_window(self, 960, 560, parent=parent, min_w=760, min_h=420)
        self.deiconify()
        self.scan()

    def close(self):
        self.player.close(); self.destroy()

    def scan(self):
        """找字幕裡的稱呼,同時從頻道查資料(查不到不影響其他功能)"""
        self.btn_net.config(state="disabled"); self.status.config(text="找字幕裡的稱呼...")
        srts, media, dl = self.srts, self.media, getattr(self.app, "dl_set", None)
        name = self.name.get().strip()
        say = lambda t: self.after(0, lambda: self.winfo_exists() and self.status.config(text=t))

        def work():
            segs, prof, note = [], {}, ""
            try: segs = load_multi_srt(srts)[0] if len(srts) > 1 else parse_srt(srts[0])
            except (OSError, ValueError): pass
            vid = video_id_of(srts[0], media)
            if vid:
                try:
                    prof = fetch_profile(vid, dl, say)
                    note = f"已查頻道「{prof['channel']}」的 {len(prof['titles'])} 個影片標題。"
                except Exception as e: note = f"頻道資料查不到({str(e)[:120]}),只用字幕與檔案資料。"
            else: note = "不知道是哪部 YouTube 影片,只用字幕與檔案資料。"
            say("比對稱呼的讀音...")
            h = host_member(srts, media, name)[0]
            if not h and prof.get("channel"): h = find_member(clean_chan(prof["channel"])) or new_member(clean_chan(prof["channel"]))
            if h: h = dict(h, nick=list(dict.fromkeys(h["nick"] + kana_alias(h["name"], " ".join(prof.get("titles") or []) + prof.get("desc", "")))))
            try: rows = host_cands(segs, h, prof, say)
            except Exception as e: rows, note = [], note + f"找稱呼失敗:{e}"
            try: self.after(0, done, h, prof, rows, note)
            except (tk.TclError, RuntimeError): pass

        def done(h, prof, rows, note):
            if not self.winfo_exists(): return
            keep = {r["w"]: r for r in self.rows if r.get("set")}  # 已經指定過的不蓋掉
            self.prof, self.rows = prof, [keep.get(r["w"], r) for r in rows]
            if h and not self.name.get().strip(): self.name.set(h["name"]); self.from_lbl.config(text="依頻道名稱", foreground="#0b5394")
            if h and not self.nick.get().strip(): self.nick.insert(0, ", ".join(h["nick"]))
            self.fill(); self.btn_net.config(state="normal")
            self.status.config(text=note + (f"找到 {len(rows)} 個可能是人名的稱呼" if rows else "字幕裡沒有找到其他稱呼"))
        threading.Thread(target=work, daemon=True).start()

    def label(self, r):
        return r["who"] + ("(聽錯)" if r["who"] and self.is_wrong(r) else "")

    def is_wrong(self, r):
        return r["wrong"] if "wrong" in r else r["who"] == self.HOST  # 猜是主播的:讀音像但寫法不同 = 聽錯

    def fill(self):
        self.tree.delete(*self.tree.get_children())
        for i, r in enumerate(self.rows):
            self.tree.insert("", "end", iid=str(i), values=(r["w"], r["n"], self.label(r), r["ex"], r["why"]), tags=("set",) if r["who"] else ())

    def on_sel(self, _=None):
        sel = self.tree.selection()
        if len(sel) == 1:
            r = self.rows[int(sel[0])]
            self.who.set(r["who"]); self.wrong.set(self.is_wrong(r) if r["who"] else r["why"].startswith("讀音"))

    def play(self):
        sel = self.tree.selection()
        if not sel: return self.status.config(text="請先選一列")
        if not self.media: return self.status.config(text="找不到影音檔,不能播放")
        r = self.rows[int(sel[0])]
        try: segs = load_multi_srt(self.srts)[0] if len(self.srts) > 1 else parse_srt(self.srts[0])
        except (OSError, ValueError): return
        hit = [s for s in segs if r["w"] in flat(s["text"])]  # 每按一次播下一個例句
        if not hit: return
        s = hit[r.get("k", 0) % len(hit)]; r["k"] = r.get("k", 0) + 1
        r["ex"] = flat(s["text"])[:60]; self.tree.set(sel[0], "ex", r["ex"])
        self.player.play(self.media, max(s["start"] - 0.4, 0), s["end"] + 0.4)

    def assign(self):
        w = self.who.get().strip()
        for i in self.tree.selection():
            r = self.rows[int(i)]
            r.update(who="" if w == self.NONE else w, wrong=bool(self.wrong.get()) and w not in ("", self.NONE), set=True)
            self.tree.item(i, values=(r["w"], r["n"], self.label(r), r["ex"], r["why"]), tags=("set",) if r["who"] else ())

    def skip(self):
        cb = self.then_cb; self.close()
        if cb: cb()

    def ok(self):
        name = self.name.get().strip()
        if not name: return self.status.config(text="請填主播本名;不知道的話按「這次先跳過」")
        ms = {m["name"]: m for m in load_members()}
        h = ms.get(name) or new_member(name)
        nick = [x.strip() for x in re.split(r"[,\uff0c、]", self.nick.get()) if x.strip() and x.strip() != name]
        h = dict(h, nick=list(dict.fromkeys(nick)), wrong=dict(h["wrong"]))
        edit = {name: h}
        for r in self.rows:
            if not r["who"]: continue
            n = name if r["who"] in (self.HOST, name) else r["who"]
            m = edit.setdefault(n, dict(ms.get(n) or new_member(n)))
            if r["w"] in member_words(m): continue
            if self.is_wrong(r): m["wrong"] = dict(m["wrong"], **{r["w"]: name_core(m["short"]) if self.fix.get() else ""})
            else: m["nick"] = list(dict.fromkeys(m["nick"] + [r["w"]]))
        for m in edit.values(): put_member(m)
        save_host(self.srts, self.media, name)
        cb = self.then_cb; self.close()
        if cb: cb()


class TodoListWindow(tk.Toplevel):
    """AI 後製做完後:列出有待補項目的字幕,雙擊開啟那個字幕的整理視窗(待補分頁)"""

    def __init__(self, app, rows):
        super().__init__(app)
        self.app, self.rows = app, rows
        self.title("待補清單")
        ttk.Label(self, text="這些字幕整理時有沒辦法確定的資料(主播、成員名單、聲音樣本、AI 校正建議、曲名、原唱、歌詞、遊戲名詞、聽不清楚的名稱)。"
                             "雙擊開啟整理視窗的「待補」分頁補上,補完按「重新修正」只會重跑受影響的段落。",
                  foreground="#666", wraplength=px(700), justify="left").pack(anchor="w", padx=8, pady=6)
        self.tree = ttk.Treeview(self, columns=("file", "todo"), show="headings", height=10)
        for c, t, w in (("file", "字幕", 360), ("todo", "待補", 360)):
            self.tree.heading(c, text=t); self.tree.column(c, width=px(w), anchor="w")
        self.tree.pack(fill="both", expand=True, padx=8)
        for i, (srt, td) in enumerate(rows):
            cnt = {}
            for x in td: cnt[TODO_KIND[x["kind"]]] = cnt.get(TODO_KIND[x["kind"]], 0) + 1
            self.tree.insert("", "end", iid=str(i), values=(os.path.basename(srt), "、".join(f"{k} {n}" for k, n in cnt.items())))
        self.tree.bind("<Double-1>", lambda e: self.open())
        bar = ttk.Frame(self); bar.pack(fill="x", padx=8, pady=6)
        ttk.Button(bar, text="開啟", command=self.open).pack(side="left")
        ttk.Button(bar, text="關閉", command=self.destroy).pack(side="right")
        fit_window(self, 760, 380, parent=app, min_w=500, min_h=240)

    def open(self):
        sel = self.tree.selection()
        if not sel: return
        sw = SummaryWindow(self.app, self.rows[int(sel[0])][0])
        sw.nb.select(4)


class SongEditDialog(tk.Toplevel):
    """待補的歌:曲名、原唱直接改進歌單(不用重跑整理),歌詞用「補歌詞」"""

    def __init__(self, sw, idx):
        super().__init__(sw)
        self.sw, self.idx = sw, idx
        x = sw.r["setlist"][idx]
        self.title("補上歌曲資料"); self.transient(sw)
        ttk.Label(self, text=f"{x['start']}~{x['end']}(雙擊校對視窗的字幕可以播放確認)", foreground="#666").grid(row=0, column=0, columnspan=3, sticky="w", padx=8, pady=6)
        self.e = {}
        for r, (k, lbl) in enumerate((("title", "曲名"), ("artist", "原唱")), 1):
            ttk.Label(self, text=lbl).grid(row=r, column=0, sticky="e", padx=6, pady=3)
            self.e[k] = ttk.Entry(self, width=40); self.e[k].grid(row=r, column=1, columnspan=2, sticky="w", padx=4)
            v = x.get(k, "")
            if not (k == "title" and song_unknown(v)): self.e[k].insert(0, v)
        bar = ttk.Frame(self); bar.grid(row=3, column=0, columnspan=3, sticky="ew", padx=8, pady=8)
        ttk.Button(bar, text="播放這首", command=self.play).pack(side="left")
        ttk.Button(bar, text="補歌詞...", command=self.lyrics).pack(side="left", padx=4)
        ttk.Button(bar, text="取消", command=self.destroy).pack(side="right")
        ttk.Button(bar, text="儲存", command=self.save).pack(side="right", padx=4)
        install_ime_fix(self)
        self.e["title"].focus_set()

    def save(self):
        r, x = self.sw.r, self.sw.r["setlist"][self.idx]
        old, title, artist = x["title"], self.e["title"].get().strip(), self.e["artist"].get().strip()
        if title: x["title"] = title
        x["artist"] = artist
        # 時間軸裡這首歌的段落標題一起改
        a, b = parse_hms(x["start"]), parse_hms(x["end"])
        for t in r.get("timeline") or []:
            if a - 5 <= parse_hms(t["start"]) < b and ("♪" in t["title"] or (old and not song_unknown(old) and old in t["title"])):
                t["title"] = f"♪ {x['title']}" + (f" / {artist}" if artist else "")
        self.sw.save_result(); self.sw.show()
        self.sw.todo_lbl.config(text=f"已更新「{x['title']}」")
        self.destroy()

    def play(self):
        self.lyrics(play=True)

    def lyrics(self, play=False):
        x = self.sw.r["setlist"][self.idx]
        if self.e["title"].get().strip(): x = dict(x, title=self.e["title"].get().strip(), artist=self.e["artist"].get().strip())
        self.sw.open_lyrics(only=x, play=play)


class GameTermsDialog(tk.Toplevel):
    """遊戲名詞:AI 從字幕找出這款遊戲的專有名詞與常用譯名(候選),確認後存進遊戲名詞檔(字典名稱.games);
    聽錯的寫法可以順便加入修正字典"""

    def __init__(self, sw, game="", then_run=False):
        super().__init__(sw)
        self.sw, self.app, self.then_run, self.busy, self.items = sw, sw.app, then_run, False, []
        self.dp = self.app.cur_dict_path()
        self.title("遊戲名詞"); self.transient(sw)
        pad = dict(padx=8, pady=3)
        fr = ttk.Frame(self); fr.pack(fill="x", **pad)
        ttk.Label(fr, text="遊戲名稱").pack(side="left")
        self.name = ttk.Entry(fr, width=26); self.name.pack(side="left", padx=4); self.name.insert(0, game)
        ttk.Label(fr, text="關鍵字(逗號分隔)").pack(side="left", padx=(8, 0))
        self.kws = ttk.Entry(fr, width=30); self.kws.pack(side="left", padx=4)
        help_icon(fr, "標題、檔名或資料夾含有遊戲名稱或關鍵字時,自動套用這個遊戲的名詞\n"
                      "(例:エルデンリング, ELDEN RING, エルデン)").pack(side="left")
        g = game_by_name(load_games(self.dp), game) if game else None
        if g:
            self.name.delete(0, "end"); self.name.insert(0, g["name"]); self.kws.insert(0, ", ".join(g["kws"]))
        fr = ttk.Frame(self); fr.pack(fill="x", **pad)
        self.btn_scan = ttk.Button(fr, text="用 AI 找候選", command=self.scan); self.btn_scan.pack(side="left")
        self.btn_stop = ttk.Button(fr, text="停止", command=self.stop, state="disabled"); self.btn_stop.pack(side="left", padx=4)
        ttk.Button(fr, text="開啟遊戲名詞檔", command=lambda: GamesWindow(self, self.dp)).pack(side="left")
        self.lbl = ttk.Label(fr, text="", foreground="#0b5394"); self.lbl.pack(side="left", padx=8)
        ttk.Label(self, text="候選名詞(雙擊修改譯名;AI 的譯名不一定是官方譯名,請確認後再加入)", foreground="#666").pack(anchor="w", **pad)
        fr = ttk.Frame(self); fr.pack(fill="both", expand=True, **pad)
        self.tree = ttk.Treeview(fr, columns=("src", "tr", "type", "heard", "n"), show="headings", selectmode="extended", height=12)
        for c, t, w in (("src", "原文", 200), ("tr", "譯名", 200), ("type", "類型", 70), ("heard", "字幕裡聽錯的寫法", 220), ("n", "次數", 50)):
            self.tree.heading(c, text=t); self.tree.column(c, width=px(w), anchor="w")
        sb = ttk.Scrollbar(fr, orient="vertical", command=self.tree.yview); self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True); sb.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", self.edit_tr)
        fr = ttk.Frame(self); fr.pack(fill="x", **pad)
        self.fixdict = tk.BooleanVar(value=True)
        ttk.Checkbutton(fr, text="聽錯的寫法也加入修正字典(之後轉錄自動改成正確寫法)", variable=self.fixdict).pack(side="left")
        bar = ttk.Frame(self); bar.pack(fill="x", **pad)
        ttk.Button(bar, text="加入選取的", command=self.add).pack(side="left")
        ttk.Button(bar, text="全部加入", command=lambda: self.add(all_=True)).pack(side="left", padx=4)
        ttk.Button(bar, text="關閉", command=self.close).pack(side="right")
        if then_run: ttk.Button(bar, text="完成,開始整理", command=self.finish).pack(side="right", padx=4)
        install_ime_fix(self)
        fit_window(self, 860, 560, parent=sw, min_w=600, min_h=360)
        self.lbl.config(text=f"已有 {len(g['terms'])} 條" if g else "這個遊戲還沒有名詞")
        self.protocol("WM_DELETE_WINDOW", self.close)

    def scan(self):
        if self.busy: return
        game = self.name.get().strip()
        if not game: return self.lbl.config(text="請先填遊戲名稱")
        c, srts = dict(self.app.ai_set), list(self.sw.srts)
        have = (game_by_name(load_games(self.dp), game) or {}).get("terms", [])
        self.busy, self.cancel = True, threading.Event()
        self.btn_scan.config(state="disabled"); self.btn_stop.config(state="normal")
        log = lambda t: self.after(0, lambda: self.winfo_exists() and self.lbl.config(text=t))

        def work():
            try:
                segs = load_multi_srt(srts)[0] if len(srts) > 1 else parse_srt(srts[0])
                items = game_scan(AI(summary_cfg(c), log, self.cancel), segs, game, have, c.get("sum_tl", "zh-TW"), log); err = None
            except Exception as e:
                items, err = [], str(e)
            self.after(0, self.scanned, items, err)
        threading.Thread(target=work, daemon=True).start()

    def stop(self):
        if self.busy: self.cancel.set()

    def scanned(self, items, err):
        if not self.winfo_exists(): return
        self.busy = False; self.btn_scan.config(state="normal"); self.btn_stop.config(state="disabled")
        self.app.ai_idle()
        if err: return self.lbl.config(text=f"失敗:{err}")
        self.items = items; self.fill()
        self.lbl.config(text=f"找到 {len(items)} 個候選(已在遊戲名詞裡的不列出)")

    def fill(self):
        self.tree.delete(*self.tree.get_children())
        for i, x in enumerate(self.items):
            self.tree.insert("", "end", iid=str(i), values=(x["src"], x["tr"], x.get("type", ""), "、".join(x.get("heard") or []), x.get("n", "")))

    def edit_tr(self, e):
        k = self.tree.identify_row(e.y)
        if not k: return
        x = self.items[int(k)]
        v = simpledialog.askstring("修改譯名", f"「{x['src']}」的譯名:", initialvalue=x["tr"], parent=self)
        if v and v.strip(): x["tr"] = v.strip(); self.tree.item(k, values=(x["src"], x["tr"], x.get("type", ""), "、".join(x.get("heard") or []), x.get("n", "")))

    def add(self, all_=False):
        ks = self.tree.get_children() if all_ else self.tree.selection()
        game = self.name.get().strip()
        if not ks: return self.lbl.config(text="請先選取要加入的名詞")
        if not game: return self.lbl.config(text="請先填遊戲名稱")
        kws = [k.strip() for k in re.split(r"[,\uff0c\u3001]", self.kws.get()) if k.strip()]
        xs = [self.items[int(k)] for k in ks]
        save_game_terms(self.dp, game, kws, [f"{x['src']} => {x['tr']}" + (f" #{x['type']}" if x.get("type") else "") for x in xs])
        nd = 0
        if self.fixdict.get():
            for x in xs:
                for h in x.get("heard") or []:
                    append_rule(self.dp, make_row("替換", h, x["src"], note=f"遊戲名詞:{game}")); nd += 1
            ed = self.app.dict_editor
            if nd and ed and ed.winfo_exists() and getattr(ed, "path", None) == self.dp: ed.check_external()
        for k in ks: self.tree.delete(k)
        g = game_by_name(load_games(self.dp), game)
        self.lbl.config(text=f"已加入 {len(xs)} 條到「{game}」(共 {len(g['terms']) if g else len(xs)} 條)" + (f",修正字典 {nd} 條" if nd else ""))
        self.sw.update_type_lbl()

    def close(self):
        if self.busy: self.cancel.set()
        self.destroy()

    def finish(self):
        if self.name.get().strip() and not self.sw.game.get().strip():
            self.sw.game.insert(0, self.name.get().strip())
        self.close()
        self.sw.run(skip_game_check=True)


class SummaryWindow(tk.Toplevel):
    """整理結果:整體摘要、重點、內容時間軸、主題分析、整體觀察、YouTube 章節;字典 / 術語建議(選用)、可疑句"""

    def __init__(self, app, srt):
        super().__init__(app)
        self.app, self.srt, self.r, self.nm, self.busy = app, srt, None, None, False
        self.srts = [srt]
        self.base = sub_base(srt)
        self.withdraw(); self.title(f"整理 - {os.path.basename(self.base)}")
        self.build()
        fit_window(self, 1000, 780, parent=app, min_w=660, min_h=480)
        self.deiconify()
        try:
            self.r = norm_summary(json.load(open(self.base + ".summary.json", encoding="utf-8")))
            if rename_summary(self.r): self.save_result()  # 整理之後才改的成員本名
            self.status.config(text=f"已載入之前的整理({self.r.get('created', '')},{self.r.get('model', '')});要重做請按「重新整理」")
        except Exception:
            self.status.config(text="還沒有整理過,按「開始整理」(長直播要幾分鐘)")
        self.nm = load_names(srt)
        self.show(); self.update_type_lbl()
        if merge_candidates(srt): self.merge_lbl.config(text="同資料夾有看起來是同一場的其他字幕,可以按「合併整理」一起整理")
        self.bind("<FocusIn>", lambda e: e.widget is self and not self.busy and self.fill_todo())  # 補完歌詞 / 遊戲名詞回來時更新待補
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def build(self):
        pad = dict(padx=8, pady=3)
        a = self.app.ai_set
        bar = ttk.Frame(self); bar.pack(fill="x", **pad)
        self.btn_run = ttk.Button(bar, text="開始整理", command=self.run); self.btn_run.pack(side="left")
        self.btn_stop = ttk.Button(bar, text="停止", command=self.stop, state="disabled"); self.btn_stop.pack(side="left", padx=4)
        self.time_lbl = ttk.Label(bar, text="", foreground="#666", width=12); self.time_lbl.pack(side="left")
        self.layout = ttk.Combobox(bar, values=[x for x, _ in SUM_LAYOUT_ITEMS], state="readonly", width=34)
        self.layout.current([y for _, y in SUM_LAYOUT_ITEMS].index(a.get("sum_layout")) if a.get("sum_layout") in dict(map(reversed, SUM_LAYOUT_ITEMS)) else 0)
        self.layout.pack(side="left", padx=(8, 0))
        self.detail = ttk.Combobox(bar, values=[x for x, _ in SUM_DETAIL_ITEMS], state="readonly", width=6)
        dv = [y for _, y in SUM_DETAIL_ITEMS]
        self.detail.current(dv.index(a.get("sum_detail")) if a.get("sum_detail") in dv else 1)
        self.detail.pack(side="left", padx=4)
        help_icon(bar, "完整版:整體摘要、重點資訊、近期安排、主題分析、喜好、語錄、目標、整體觀察、內容時間軸;精簡版:整體摘要、內容時間軸\n"
                       "詳細程度:簡短 / 標準 / 詳細(每段分幾個段落、摘要寫多長)\n"
                       "提示詞預設、補充要求、自訂提示詞、整理用的模型在「AI 設定」").pack(side="left")
        self.vis = tk.BooleanVar(value=a.get("sum_visual", True))
        cb = ttk.Checkbutton(bar, text="表格與流程圖", variable=self.vis); cb.pack(side="left", padx=(8, 0))
        Tip(cb, "整理時多用 AI 挑一次適合做成表格、流程圖、關係圖的內容(沒有適合的就不產生);\n統計圖直接從字幕計算,不受這個選項影響")
        ttk.Button(bar, text="AI 設定...", command=lambda: AiSettingsWindow(self.app)).pack(side="right")
        bar = ttk.Frame(self); bar.pack(fill="x", **pad)
        ttk.Button(bar, text="複製 YouTube 章節", command=self.copy_chapters).pack(side="left")
        ttk.Button(bar, text="複製全部(Markdown)", command=lambda: self.copy(self.md(), "已複製整理內容")).pack(side="left", padx=4)
        ttk.Button(bar, text="開啟 .md 檔", command=self.open_md).pack(side="left")
        self.btn_html = ttk.Button(bar, text="開啟圖表版", command=self.open_html); self.btn_html.pack(side="left", padx=(4, 0))
        Tip(self.btn_html, "用瀏覽器開啟網頁版報告(.summary.html):整場節奏、說話比例、對照表格、流程圖 / 關係圖、時間軸;\n離線也能看,時間點可以連到 YouTube")
        ttk.Button(bar, text="合併整理...", command=lambda: MergeDialog(self)).pack(side="left", padx=(12, 0))
        b = ttk.Button(bar, text="主播與人名...", command=self.open_host); b.pack(side="left", padx=(6, 0))
        Tip(b, "單人直播:確認主播是誰、字幕裡的稱呼各是誰(可以聽例句、從 YouTube 頻道查正確寫法);改完按「重新整理」")
        b = ttk.Button(bar, text="成員與說話者...", command=self.open_speakers); b.pack(side="left", padx=(6, 0))
        Tip(b, "多人連動:確認有哪些成員、分辨誰在說話、整理暱稱與聽錯的寫法;改完按「重新整理」")
        self.merge_lbl = ttk.Label(bar, text="", foreground="#888"); self.merge_lbl.pack(side="left", padx=6)
        bar = ttk.Frame(self); bar.pack(fill="x", **pad)
        ttk.Label(bar, text="直播類型").pack(side="left")
        self.typ = ttk.Combobox(bar, values=[x for x, _ in SUM_TYPE_ITEMS], state="readonly", width=12)
        self.typ.current(0); self.typ.pack(side="left", padx=4)
        self.typ.bind("<<ComboboxSelected>>", lambda e: self.update_type_lbl())
        ttk.Label(bar, text="遊戲").pack(side="left", padx=(6, 0))
        self.game = ttk.Entry(bar, width=22); self.game.pack(side="left", padx=4)
        self.game.bind("<KeyRelease>", lambda e: self.update_type_lbl())
        Tip(self.game, "遊戲實況的遊戲名稱;留空 = 依標題 / 檔名判斷(判斷不出來時讓 AI 看字幕決定)")
        self.btn_game = ttk.Button(bar, text="遊戲名詞...", command=self.open_game); self.btn_game.pack(side="left")
        ttk.Label(bar, text="主播稱呼").pack(side="left", padx=(8, 0))
        self.host = ttk.Entry(bar, width=12); self.host.pack(side="left", padx=4)
        Tip(self.host, "整理時主播一律用這個稱呼(人稱統一);\n留空 = 術語表裡符合的頻道名稱、「主播與人名...」確認過的主播,或依標題、頻道名稱、音檔標籤判斷")
        self.btn_lyr = ttk.Button(bar, text="補歌詞...", command=self.open_lyrics); self.btn_lyr.pack(side="left", padx=4)
        Tip(self.btn_lyr, "歌回:依歌單的時段,把歌詞資料夾裡(或貼上)的歌詞逐句對齊到字幕,在校對視窗逐首確認後採用")
        self.btn_setl = ttk.Button(bar, text="複製歌單", command=self.copy_setlist); self.btn_setl.pack(side="left")
        b = ttk.Button(bar, text="歌單...", command=lambda: SetlistDialog(self)); b.pack(side="left", padx=4)
        Tip(b, "確認 / 匯入歌單:貼上確認過的歌單、從影片的留言 / 概要欄找,或修改 AI 判斷的歌單;\n"
               "整理直接採用裡面的曲名與原唱,不讓 AI 猜;\n"
               "存成字幕旁的「名稱.setlist.txt」。已經整理過的話,匯入後按「待補」分頁的「重新修正」只重跑有歌的段落")
        self.type_lbl = ttk.Label(self, text="", foreground="#666"); self.type_lbl.pack(anchor="w", padx=8)
        self.status = ttk.Label(self, text="", foreground="#0b5394", wraplength=px(960), justify="left")
        self.status.pack(side="bottom", anchor="w", **pad)
        nb = ttk.Notebook(self); nb.pack(fill="both", expand=True, **pad)
        self.text = tk.Text(nb, wrap="word", font=("Microsoft JhengHei UI", 11), padx=10, pady=6, spacing1=2, spacing3=2)
        self.text.tag_configure("h", font=("Microsoft JhengHei UI", 13, "bold"), spacing1=10, spacing3=4)
        self.text.tag_configure("h3", font=("Microsoft JhengHei UI", 11, "bold"), spacing1=6)
        self.text.tag_configure("t", foreground="#0b5394")
        self.text.tag_configure("ttl", font=("Microsoft JhengHei UI", 11, "bold"))
        self.text.tag_configure("note", foreground="#b45309")
        self.text.tag_configure("muted", foreground="#888")
        nb.add(self.text, text="整理結果")
        # 字典 / 術語建議:選用步驟,按下才用 AI 掃一次
        def sugbar(fr, lbl_attr):
            b = ttk.Frame(fr); b.pack(fill="x", padx=4, pady=3)
            ttk.Button(b, text="找字典 / 術語建議(用 AI 掃一次)", command=self.scan_names).pack(side="left")
            l = ttk.Label(b, text="", foreground="#666"); l.pack(side="left", padx=8)
            setattr(self, lbl_attr, l)
        fr = ttk.Frame(nb); nb.add(fr, text="字典建議")
        sugbar(fr, "scan_lbl1")
        ttk.Label(fr, text="名詞在字幕裡的其他寫法(很可能是聽錯),選取後加入目前選的修正字典,之後轉錄就會自動修正",
                  foreground="#666").pack(anchor="w", padx=4)
        self.dtree = ttk.Treeview(fr, columns=("wrong", "right", "n", "type"), show="headings", selectmode="extended", height=6)
        for c, t, w in (("wrong", "字幕裡的寫法", 220), ("right", "正確寫法", 220), ("n", "次數", 60), ("type", "類型", 120)):
            self.dtree.heading(c, text=t); self.dtree.column(c, width=px(w), anchor="w")
        self.dtree.pack(fill="both", expand=True, padx=4); self.dtree.bind("<Double-1>", lambda e: self.play_sug("dict"))
        b = ttk.Frame(fr); b.pack(fill="x", padx=4, pady=4)
        ttk.Button(b, text="▶ 播放例句", command=lambda: self.play_sug("dict")).pack(side="left", padx=(0, 8))
        ttk.Button(b, text="加入字典(選取的)", command=self.add_dict).pack(side="left")
        self.dict_lbl = ttk.Label(b, text=""); self.dict_lbl.pack(side="left", padx=8)
        fr = ttk.Frame(nb); nb.add(fr, text="術語建議")
        sugbar(fr, "scan_lbl2")
        ttk.Label(fr, text="字幕裡的專有名詞與建議譯名,選取後加入目前字典的翻譯術語表(AI 翻譯與 live-caption 都會用)",
                  foreground="#666").pack(anchor="w", padx=4)
        self.ttree = ttk.Treeview(fr, columns=("src", "tr", "n"), show="headings", selectmode="extended", height=6)
        for c, t, w in (("src", "原文", 260), ("tr", "建議譯名", 260), ("n", "次數", 60)):
            self.ttree.heading(c, text=t); self.ttree.column(c, width=px(w), anchor="w")
        self.ttree.pack(fill="both", expand=True, padx=4); self.ttree.bind("<Double-1>", lambda e: self.play_sug("terms"))
        b = ttk.Frame(fr); b.pack(fill="x", padx=4, pady=4)
        ttk.Button(b, text="▶ 播放例句", command=lambda: self.play_sug("terms")).pack(side="left", padx=(0, 8))
        ttk.Button(b, text="加入術語表(選取的)", command=self.add_terms).pack(side="left")
        self.terms_lbl = ttk.Label(b, text=""); self.terms_lbl.pack(side="left", padx=8)
        # 可疑句:本機計算(不用 AI);雙擊開啟校對並跳到那一句
        fr = ttk.Frame(nb); nb.add(fr, text="可疑句")
        b = ttk.Frame(fr); b.pack(fill="x", padx=4, pady=3)
        ttk.Button(b, text="▶ 播放", command=lambda: self.play_sug("sus")).pack(side="left", padx=(0, 8))
        ttk.Label(b, text="字數跟聲音長度不成比例、重複很多次、熱詞單獨出現的句子(雙擊開啟校對)", foreground="#666").pack(side="left")
        self.stree = ttk.Treeview(fr, columns=("time", "text", "why"), show="headings", height=6)
        for c, t, w in (("time", "時間", 90), ("text", "內容", 520), ("why", "原因", 240)):
            self.stree.heading(c, text=t); self.stree.column(c, width=px(w), anchor="w", stretch=c == "text")
        self.stree.pack(fill="both", expand=True, padx=4, pady=(0, 4))
        self.stree.bind("<Double-1>", lambda e: self.open_suspect())
        # 待補:整理完列出需要使用者補的資料;補完後按「重新修正」只重跑受影響的段落
        fr = ttk.Frame(nb); nb.add(fr, text="待補")
        ttk.Label(fr, text="整理時沒辦法確定的資料。雙擊(或選取後按「處理」)補上:歌曲 → 曲名 / 原唱 / 歌詞;遊戲 → 遊戲名詞;"
                           "聽不清楚的名稱 → 正確名稱;成員、聲音樣本 → 確認後按「重新整理」。曲名、原唱、歌詞改了就生效;遊戲名詞與名稱補完後按「重新修正」",
                  foreground="#666", wraplength=px(900), justify="left").pack(anchor="w", padx=4, pady=3)
        self.ttodo = ttk.Treeview(fr, columns=("kind", "text", "st"), show="headings", height=6)
        for c, t, w in (("kind", "類型", 110), ("text", "內容", 560), ("st", "補上的", 220)):
            self.ttodo.heading(c, text=t); self.ttodo.column(c, width=px(w), anchor="w", stretch=c == "text")
        self.ttodo.tag_configure("done", foreground="#2e7d32")
        self.ttodo.pack(fill="both", expand=True, padx=4)
        self.ttodo.bind("<Double-1>", lambda e: self.todo_act())
        b = ttk.Frame(fr); b.pack(fill="x", padx=4, pady=4)
        ttk.Button(b, text="處理選取", command=self.todo_act).pack(side="left")
        self.btn_refix = ttk.Button(b, text="重新修正(只重跑受影響的段落)", command=self.refix); self.btn_refix.pack(side="left", padx=6)
        self.fix_dict = tk.BooleanVar(value=True)
        ttk.Checkbutton(b, text="補上的正確名稱也加入修正字典", variable=self.fix_dict).pack(side="left")
        self.todo_lbl = ttk.Label(b, text="", foreground="#0b5394"); self.todo_lbl.pack(side="left", padx=8)
        self.pending_fix, self.todos = {}, []
        self.player, self.play_n = None, {}
        self.nb = nb

    def kw_guess(self):
        # 不用 AI 的判斷(標題 / 檔名關鍵字),視窗上即時顯示
        return detect_type_kw(stream_title(self.srts), self.app.ai_set.get("type_kw"), load_games(self.app.cur_dict_path()))

    def cur_type(self):
        """(類型, 遊戲名稱, 說明):視窗上指定的 > 關鍵字判斷 > 上次整理的結果"""
        v = SUM_TYPE_ITEMS[self.typ.current()][1]
        game = self.game.get().strip()
        if v in SUM_TYPES: return v, game, "手動指定"
        t, g = self.kw_guess()
        if t: return t, game or g, "依標題 / 檔名"
        if self.r and self.r.get("type") in SUM_TYPES: return self.r["type"], game or self.r.get("game", ""), "上次整理的判斷"
        return "", game, ""

    def update_type_lbl(self):
        t, g, how = self.cur_type()
        if not t: msg = "類型:開始整理時讓 AI 看字幕判斷"
        else:
            msg = f"類型:{SUM_TYPES[t]}" + (f"「{g}」" if g else "") + f"({how})"
            if t == "game" and g:
                gs = game_by_name(load_games(self.app.cur_dict_path()), g)
                msg += f";遊戲名詞 {len(gs['terms'])} 條" if gs else ";還沒有這個遊戲的遊戲名詞"
        self.type_lbl.config(text=msg)
        has = bool(self.r and self.r.get("setlist"))
        self.btn_lyr.config(state="normal" if has or t == "song" else "disabled")
        self.btn_setl.config(state="normal" if has else "disabled")

    def open_game(self):
        p = self.app.cur_dict_path()
        if not p: return self.status.config(text="遊戲名詞跟著修正字典存,請先在主視窗選擇修正字典")
        t, g, _ = self.cur_type()
        GameTermsDialog(self, g or (self.r or {}).get("game", ""))

    def proof(self):
        """這個字幕的校對視窗(已經開著就用那一個)"""
        srt = self.srts[0]
        return next((w for w in self.app.winfo_children() if isinstance(w, ProofWindow) and w.winfo_exists()
                     and w.path and os.path.normcase(w.path) == os.path.normcase(srt)), None) \
            or ProofWindow(self.app, srt, media=self.app.media_of_srt(srt) or find_media(srt))

    def open_speakers(self, tab=0):
        self.proof().speakers_open(tab)

    def open_host(self, then=None):
        HostDialog(self, self.app, self.srts, self.app.media_of_srt(self.srts[0]) or find_media(self.srts[0]), then)

    # ---- 播放建議的例句(字典、術語、可疑句) ----
    def play_sug(self, kind):
        """播放選取的那一項;字典 / 術語每按一次播下一個出現的地方"""
        tree = dict(dict=self.dtree, terms=self.ttree, sus=self.stree)[kind]
        sel = tree.selection()
        if not sel: return self.status.config(text="請先選一列")
        k = int(sel[0])
        try: segs, parts = load_multi_srt(self.srts) if len(self.srts) > 1 else (parse_srt(self.srts[0]), None)
        except (OSError, ValueError) as e: return self.status.config(text=f"讀不到字幕:{e}")
        if kind == "sus": hit = [s for s in segs if abs(s["start"] - self.sus[k]["start"]) < 0.5]
        else:
            w = self.cur_nm["dict"][k]["wrong"] if kind == "dict" else self.cur_nm["terms"][k]["src"]
            hit = [s for s in segs if w in flat(s["text"])]
        if not hit: return self.status.config(text="字幕裡已經沒有這個寫法")
        n = self.play_n.get((kind, k), 0) % len(hit); self.play_n[(kind, k)] = n + 1
        s, srt, off = hit[n], self.srts[0], 0
        if parts:  # 合併整理:換算回是哪個檔案、檔案裡的時間
            i = max(j for j, p in enumerate(parts) if parse_hms(p["start"]) <= s["start"] + 1)
            srt = self.srts[i]
            off = sum((parse_srt(p)[-1]["end"] + 1) for p in self.srts[:i])
        media = self.app.media_of_srt(srt) or find_media(srt)
        if not media: return self.status.config(text="找不到影音檔,不能播放")
        t = f"{n + 1}/{len(hit)} [{hms(s['start'])}] {flat(s['text'])}"
        if not self.player: self.player = ClipPlayer(self, lambda x: self.winfo_exists() and x.startswith("播放失敗") and self.status.config(text=x))
        self.status.config(text=t)
        self.player.play(media, max(s["start"] - off - 0.4, 0), s["end"] - off + 0.4)

    def open_lyrics(self, only=None, play=False):
        st = (self.r or {}).get("setlist") or []
        parts = (self.r or {}).get("parts") or []
        srt, songs = self.srt, st
        if parts and len(self.srts) > 1:  # 合併整理:只拿第一個檔案的歌(其他檔案在各自的校對視窗按「補歌詞」)
            srt = self.srts[0]
            nxt = parse_hms(parts[1]["start"]) if len(parts) > 1 else 1e9
            songs = [x for x in st if parse_hms(x["start"]) < nxt]
        pw = next((w for w in self.app.winfo_children() if isinstance(w, ProofWindow) and w.winfo_exists()
                   and w.path and os.path.normcase(w.path) == os.path.normcase(srt)), None) \
            or ProofWindow(self.app, srt, media=self.app.media_of_srt(srt) or find_media(srt))
        pw.lyrics_open(songs)
        if only is not None:  # 從待補打開:選到那一首
            lw = pw.lyr_win
            k = next((i for i, x in enumerate(lw.songs) if abs(x["s"] - parse_hms(only["start"])) < 1), None)
            if k is not None:
                if not song_unknown(only["title"]): lw.songs[k].update(title=only["title"], artist=only.get("artist", ""))
                lw.fill_songs(); lw.stree.selection_set(str(k)); lw.stree.see(str(k))
                if play:
                    idx = [i for i, sg in enumerate(pw.segs) if sg["start"] >= lw.songs[k]["s"] - 1]
                    if idx: pw.select(idx[0], play=True)

    def copy_setlist(self):
        if self.r and self.r.get("setlist"):
            self.copy(setlist_text(self.r["setlist"]), "已複製歌單(時間 曲名 / 原唱),可以貼到留言或說明欄")

    def set_srts(self, srts):
        self.srts = srts
        self.merge_lbl.config(text=f"合併整理 {len(srts)} 個檔案:" + "、".join(os.path.basename(p) for p in srts) if len(srts) > 1 else "")

    def suspects(self):
        if self.r and self.r.get("suspects"): return self.r["suspects"]
        try:  # 還沒整理也先列出可疑句(本機計算)
            segs = parse_srt(self.srt)
            return [dict(time=hms(s["start"]), start=s["start"], text=flat(s["text"]), why="、".join(w))
                    for s, w in zip(segs, suspects(segs, known_names(self.app.cur_dict_path()))) if w]
        except Exception:
            return []

    def show(self):
        r, t = self.r, self.text
        t.configure(state="normal"); t.delete("1.0", "end")
        if r:
            if r.get("parts"): t.insert("end", f"合併 {len(r['parts'])} 個檔案:" + "、".join(f"{p['name']}({p['start']} 起)" for p in r["parts"]) + "\n", "muted")
            if r.get("partial"): t.insert("end", f"有部分沒有整理成功({'、'.join(r['partial'])}),請參考內容時間軸\n", "note")
            if r.get("type") in SUM_TYPES:
                t.insert("end", f"直播類型:{SUM_TYPES[r['type']]}" + (f"「{r['game']}」" if r.get("game") else "")
                         + (f"({r['type_how']})" if r.get("type_how") else "") + (f" · 主播:{r['host']}" if r.get("host") else "") + (f" · 用 {r['app']} 整理" if r.get("app") else "") + "\n", "muted")
            t.insert("end", "整體摘要\n", "h")
            for p in re.split(r"\n+", r.get("overview") or ""):
                if p.strip(): t.insert("end", p.strip() + "\n")
            for k in r.get("keypoints", []): t.insert("end", "• " + k + "\n")
            def tab(ks):  # 重點資訊、安排、喜好、目標:一條一行
                for k, h, cols, rows in fact_rows(r):
                    if k not in ks: continue
                    t.insert("end", h + "\n", "h")
                    for x in rows:
                        t.insert("end", x[-1] + "  ", "t")
                        if k in ("plan", "like"): t.insert("end", x[0] + "  ", "muted"); x = x[1:]
                        t.insert("end", x[0], "ttl"); t.insert("end", ":" + x[1] + "\n")
            if r.get("setlist"):
                t.insert("end", f"歌單({len(r['setlist'])} 首)\n", "h")
                for x in r["setlist"]:
                    t.insert("end", f"{x['start']}~{x['end']}  ", "t")
                    t.insert("end", x["title"], "ttl"); t.insert("end", (f" / {x['artist']}" if x.get("artist") else "") + "\n")
            tab(("info", "plan"))
            if r.get("themes"):
                t.insert("end", "主題分析\n", "h")
                for i, x in enumerate(r["themes"], 1):
                    t.insert("end", f"{i}. {x['title']}", "h3")
                    if re.search(r"\d", x.get("time", "")): t.insert("end", f"(約 {x['time']} 起)", "muted")
                    t.insert("end", "\n")
                    for p in re.split(r"\n+", x.get("text") or ""):
                        if p.strip(): t.insert("end", p.strip() + "\n")
            tab(("like",))
            qs = (r.get("facts") or {}).get("quote") or []
            if qs: t.insert("end", "語錄\n", "h")
            for x in qs:
                t.insert("end", x["time"] + "  ", "t"); t.insert("end", "「" + x["text"].strip("「」") + "」\n"); t.insert("end", x["src"] + "\n", "muted")
            tab(("goal",))
            for k, h in (("events", "突發事件與情緒高點"), ("daily", "生活趣事")):
                if r.get(k):
                    t.insert("end", h + "\n", "h")
                    for x in r[k]:
                        if x.get("time"): t.insert("end", x["time"] + "  ", "t")
                        t.insert("end", x["title"], "ttl"); t.insert("end", ":" + x["text"] + "\n")
            v = r.get("visuals") or {}
            for x in v.get("tables") or []:
                t.insert("end", x["title"] + "\n", "h"); t.insert("end", " | ".join(x["columns"]) + "\n", "muted")
                for row in x["rows"]: t.insert("end", "• " + " | ".join(row) + "\n")
            for x in v.get("flows") or []:
                t.insert("end", "流程:" + x["title"] + "\n", "h")
                for k, y in enumerate(x["steps"], 1): t.insert("end", f"{k}. "); t.insert("end", (y["time"] + "  ") if y["time"] else "", "t"); t.insert("end", y["text"] + "\n")
            for x in v.get("relations") or []:
                t.insert("end", "關係圖:" + x["title"] + "\n", "h")
                for y in x["links"]: t.insert("end", f"• {y['from']} → {y['to']}:{y['label']}\n")
            if any(v.values()) or r.get("stats"): t.insert("end", "圖表請按上面的「開啟圖表版」\n", "muted")
            if r.get("observations"):
                t.insert("end", "整體觀察\n", "h")
                for o in r["observations"]: t.insert("end", f"• {o['label']}:", "ttl"); t.insert("end", o["text"] + "\n")
            if r.get("unsure"):
                t.insert("end", "尚未確認(跟字幕對不上,請聽過再採用)\n", "h")
                for x in r["unsure"]:
                    if x.get("time"): t.insert("end", x["time"] + "  ", "t")
                    t.insert("end", x["item"], "ttl"); t.insert("end", ":" + x["text"]); t.insert("end", f"({x['why']})\n", "muted")
            if r.get("checked"):
                t.insert("end", f"對照時間軸後修正的內容({len(r['checked'])} 條)\n", "h")
                for x in r["checked"]: t.insert("end", x["time"] + "  ", "t"); t.insert("end", x["why"] + "\n"); t.insert("end", "原本:" + x["old"] + "\n", "muted")
            t.insert("end", "內容時間軸\n", "h")
            for x in r.get("timeline", []):
                t.insert("end", x.get("start", "") + (f"~{x['end']}" if x.get("end") else "") + "  ", "t")
                t.insert("end", x.get("title", "") + "\n", "ttl")
                if x.get("content"): t.insert("end", x["content"] + "\n")
            ch, ok = youtube_chapters(r.get("timeline", []))
            t.insert("end", "YouTube 章節" + ("" if ok else "(少於 3 個,YouTube 不會顯示章節)") + "\n", "h"); t.insert("end", ch + "\n")
            self.btn_run.config(text="重新整理")
        else:
            t.insert("end", "還沒有整理結果\n", "muted")
        t.configure(state="disabled")
        nm = self.nm or {"dict": (r or {}).get("dict", []), "terms": (r or {}).get("terms", [])}  # 舊版整理結果裡的建議也列出
        self.dtree.delete(*self.dtree.get_children())
        for i, x in enumerate(nm.get("dict", [])):
            self.dtree.insert("", "end", iid=str(i), values=(x["wrong"], x["right"], x["n"], x.get("type", "")))
        self.ttree.delete(*self.ttree.get_children())
        for i, x in enumerate(nm.get("terms", [])):
            self.ttree.insert("", "end", iid=str(i), values=(x["src"], x["tr"], x.get("n", "")))
        self.sus = self.suspects()
        self.stree.delete(*self.stree.get_children())
        for i, x in enumerate(self.sus):
            self.stree.insert("", "end", iid=str(i), values=(x["time"], x["text"], x["why"]))
        self.nb.tab(1, text=f"字典建議 ({len(nm.get('dict', []))})"); self.nb.tab(2, text=f"術語建議 ({len(nm.get('terms', []))})")
        self.nb.tab(3, text=f"可疑句 ({len(self.sus)})")
        self.fill_todo()
        msg = (f"上次找的建議:{self.nm.get('created', '')},{self.nm.get('model', '')}" if self.nm else "還沒找過(按左邊的按鈕,用 AI 掃一次字幕)")
        self.scan_lbl1.config(text=msg); self.scan_lbl2.config(text=msg)
        self.cur_nm = nm

    def md(self):
        return summary_md(self.r, os.path.basename(self.base), self.nm) if self.r else ""

    # ---- 待補 ----
    def fill_todo(self):
        self.todos = summary_todos(self.r or {}, self.app.ai_set, self.app.cur_dict_path(), self.srts[0], self.app.media_of_srt(self.srts[0]))
        self.ttodo.delete(*self.ttodo.get_children())
        for i, x in enumerate(self.todos):
            st = f"→ {self.pending_fix[x['word']]}" if x["kind"] == "unclear" and x["word"] in self.pending_fix else ""
            self.ttodo.insert("", "end", iid=str(i), values=(TODO_KIND[x["kind"]], x["text"], st), tags=("done",) if st else ())
        n = len(self.todos)
        try: self.nb.tab(4, text=f"待補 ({n})" if n else "待補")
        except (tk.TclError, AttributeError): pass
        need = bool(self.pending_fix) or any(x["kind"] == "game" for x in self.todos) or self.terms_changed() \
            or bool(self.r and load_setlist(self.srts[0]) != (self.r.get("setlist_import") or []))
        self.btn_refix.config(state="normal" if self.r and self.r.get("maps") and need and not self.busy else "disabled")

    def terms_changed(self):
        # 上次整理之後,遊戲名詞 / 術語表有沒有新增或修改
        if not self.r or not self.r.get("terms_used") and self.r.get("type") != "game": return False
        dp = self.app.cur_dict_path()
        ts = load_terms(dp) + [dict(src=a, dst=b) for a, b in load_glossary()]
        g = game_by_name(load_games(dp), self.r.get("game") or "") if self.r.get("type") == "game" else None
        if g: ts = g["terms"] + ts
        old = self.r.get("terms_used") or {}
        return any(old.get(gnorm(t["src"])) != t["dst"] for t in ts if not t.get("ch"))

    def todo_act(self):
        sel = self.ttodo.selection()
        if not sel: return self.todo_lbl.config(text="請先選取一項")
        x = self.todos[int(sel[0])]
        if x["kind"] in ("member", "voice"): self.open_speakers(1 if x["kind"] == "voice" else 0)
        elif x["kind"] == "host": self.open_host()
        elif x["kind"] == "fix": self.proof().ai_open()
        elif x["kind"] == "setlist": SetlistDialog(self)
        elif x["kind"] == "song": SongEditDialog(self, x["idx"])
        elif x["kind"] == "game": self.open_game()
        else:
            v = simpledialog.askstring("正確名稱", f"摘要裡「{x['word']}(?)」的正確名稱(字幕裡的寫法會一起改):",
                                       initialvalue=self.pending_fix.get(x["word"], x["word"]), parent=self)
            if v is None: return
            v = v.strip()
            if v and v != x["word"]: self.pending_fix[x["word"]] = v
            else: self.pending_fix.pop(x["word"], None)
            self.fill_todo()
            self.todo_lbl.config(text="補完後按「重新修正」")

    def save_result(self):
        save_summary(self.srts[0], self.r, self.nm, self.srts, self.app.media_of_srt(self.srts[0]) or find_media(self.srts[0]))

    def open_html(self):
        """圖表版:舊的整理結果沒有表格與圖時,問要不要現在補做(只多一個 AI 步驟)"""
        if not self.r: return self.status.config(text="還沒有整理結果")
        if "visuals" not in self.r and self.r.get("timeline") and not self.busy and messagebox.askyesno(
                "圖表版", "這份整理還沒有表格與流程圖。\n要現在讓 AI 補做嗎?(只看內容時間軸,不用重新整理)\n\n選「否」直接開啟,只有統計圖。", parent=self):
            return self.add_visuals()
        p = self.base + ".summary.html"
        try: self.save_result()
        except OSError as e: return self.status.config(text=f"寫入失敗:{e}")
        webbrowser.open(pathlib.Path(p).resolve().as_uri())
        self.status.config(text=f"已用瀏覽器開啟 {os.path.basename(p)}")

    def add_visuals(self):
        c, r, dp = self.options(), self.r, self.app.cur_dict_path()
        log = self.start("找適合用表格與圖呈現的內容...")
        lib = {m["name"]: m for m in load_members()}
        ms = [lib.get(n) or new_member(n) for n in r.get("members") or []]

        def work():
            try:
                tl = c.get("sum_tl", "zh-TW")
                ai = AI(summary_cfg(c), log, self.cancel)
                v = make_visuals(ai, r["timeline"], TL_NAME.get(tl, tl), ms, log, host=r.get("host") or "")
                v = clean_summary(dict(visuals=v), ai, json.dumps(r["timeline"], ensure_ascii=False), list(lib) + known_names(dp), tl, ms, log,
                                  None if ms or not r.get("host") else find_member(r["host"]) or new_member(r["host"]))["visuals"]
                v, err = norm_visuals(v, r["timeline"], ms), None
            except Exception as e:
                v, err = None, str(e)
            self.after(0, done, v, err)

        def done(v, err):
            if not self.winfo_exists(): return
            self.finish()
            if err: return self.status.config(text=f"補做表格與圖失敗:{err}")
            self.r["visuals"] = v; self.show(); self.open_html()
        threading.Thread(target=work, daemon=True).start()

    def refix(self):
        if self.busy or not self.r: return
        fixes = dict(self.pending_fix)
        dp = self.app.cur_dict_path()
        if fixes and self.fix_dict.get() and dp:
            for a, b in fixes.items(): append_rule(dp, make_row("替換", a, b, note="整理待補"))
            ed = self.app.dict_editor
            if ed and ed.winfo_exists() and getattr(ed, "path", None) == dp: ed.check_external()
        c, srts = self.options(), list(self.srts)
        log = self.start("重新修正中...")

        def work():
            try:
                r = norm_summary(run_summary(srts, c, dp, log=log, cancel=self.cancel, refix=fixes)); err = None
            except Exception as e:
                r, err = None, str(e)
            self.after(0, self.refixed, r, err)
        threading.Thread(target=work, daemon=True).start()

    def refixed(self, r, err):
        if not self.winfo_exists(): return
        self.finish()
        if err: return self.status.config(text=f"重新修正失敗:{err}")
        self.pending_fix = {}
        self.r = r; self.show(); self.update_type_lbl()
        self.status.config(text=f"重新修正完成,用了 {fmt_dur(self.elapsed)};還有 {len(self.todos)} 項待補" if self.todos
                           else f"重新修正完成,用了 {fmt_dur(self.elapsed)};待補都處理完了")

    def copy(self, s, msg):
        if not s: return
        self.clipboard_clear(); self.clipboard_append(s); self.status.config(text=msg)

    def copy_chapters(self):
        if not self.r: return
        ch, ok = youtube_chapters(self.r.get("timeline", []))
        self.copy(ch, "已複製 YouTube 章節,貼到影片說明欄即可" + ("" if ok else "(少於 3 個章節,YouTube 不會顯示)"))

    def open_md(self):
        p = self.base + ".summary.md"
        if os.path.exists(p) and os.name == "nt": os.startfile(p)

    def options(self):
        # 視窗上的版面 / 詳細程度也存回 AI 設定
        a = self.app.ai_set
        a["sum_layout"] = SUM_LAYOUT_ITEMS[self.layout.current()][1]
        a["sum_detail"] = SUM_DETAIL_ITEMS[self.detail.current()][1]
        a["sum_visual"] = bool(self.vis.get())
        self.app.save_settings()
        # 直播類型 / 遊戲只用在這次(不存回設定)
        v = SUM_TYPE_ITEMS[self.typ.current()][1]
        return dict(a, sum_type=v if v in SUM_TYPES else "auto", sum_game=self.game.get().strip(), sum_host=self.host.get().strip())

    def tick_t(self):
        if not self.winfo_exists() or not self.busy: return
        self.time_lbl.config(text=f"已執行 {fmt_dur(time.time() - self.t0)}")
        self.after(1000, self.tick_t)

    def start(self, label):
        self.t0 = time.time(); self.after(1000, self.tick_t)
        self.busy = True; self.btn_run.config(state="disabled"); self.btn_stop.config(state="normal")
        self.cancel = threading.Event()
        self.status.config(text=label)
        return lambda t: self.after(0, lambda: self.winfo_exists() and self.status.config(text=t))

    def run(self, skip_game_check=False, skip_host=False):
        if self.busy: return
        t, g, _ = self.cur_type()
        dp0 = self.app.cur_dict_path()
        if not skip_game_check and t == "game" and g and dp0 and not game_by_name(load_games(dp0), g):
            if messagebox.askyesno("遊戲名詞", f"這場是「{g}」的遊戲實況,還沒有這個遊戲的遊戲名詞。\n"
                                   "要先讓 AI 找出角色名、地名等專有名詞與常用譯名,確認後再整理嗎?\n(選「否」直接整理)", parent=self):
                return GameTermsDialog(self, g, then_run=True)
        if not self.app.dict_check(self.srts, self) or not self.app.member_check(self.srts, self, self.open_speakers): return
        if not skip_host and not self.host.get().strip() and not self.app.host_check(self.srts, self, lambda: self.winfo_exists() and self.run(True, True)): return
        c, dp, srts = self.options(), self.app.cur_dict_path(), list(self.srts)
        log = self.start("準備 AI 中...")

        def work():
            try:
                r = norm_summary(run_summary(srts, c, dp, log=log, cancel=self.cancel)); err = None
            except Exception as e:
                r, err = None, str(e)
            self.after(0, self.done, r, err)
        threading.Thread(target=work, daemon=True).start()

    def scan_names(self):
        if self.busy: return
        c, dp, srts = dict(self.app.ai_set), self.app.cur_dict_path(), list(self.srts)
        log = self.start("找字典 / 術語建議...")

        def work():
            try:
                segs = load_multi_srt(srts)[0] if len(srts) > 1 else parse_srt(srts[0])
                ai = AI(summary_cfg(c), log, self.cancel)
                r = name_scan(ai, segs, known_names(dp), load_terms(dp), c.get("tl", "zh-TW"), log)
                write_text(names_path(srts[0]), json.dumps(r, ensure_ascii=False, indent=1)); err = None
            except Exception as e:
                r, err = None, str(e)
            self.after(0, self.scanned, r, err)
        threading.Thread(target=work, daemon=True).start()

    def stop(self):
        if self.busy: self.cancel.set(); self.status.config(text=self.status.cget("text") + "  停止中(等目前這一步做完)...")

    def finish(self):
        self.elapsed = time.time() - self.t0
        self.time_lbl.config(text=f"用了 {fmt_dur(self.elapsed)}")
        self.busy = False; self.btn_run.config(state="normal"); self.btn_stop.config(state="disabled")
        self.app.ai_idle()

    def done(self, r, err):
        if not self.winfo_exists(): return
        self.finish()
        if err: return self.status.config(text=f"整理失敗:{err}")
        self.r = r; self.show(); self.update_type_lbl()
        dp = self.app.cur_dict_path()
        hint = (f";這場是「{r['game']}」,可以按「遊戲名詞...」確認專有名詞後重新整理"
                if r.get("type") == "game" and r.get("game") and dp and not game_by_name(load_games(dp), r["game"]) else "")
        if r.get("setlist"): hint += f";歌單 {len(r['setlist'])} 首,可以按「補歌詞...」"
        if self.todos: hint += f";待補 {len(self.todos)} 項(「待補」分頁)"; self.nb.select(4)
        self.status.config(text=f"整理完成({r.get('chunks')} 段,{r.get('model')},用了 {fmt_dur(self.elapsed)}),已存成 {os.path.basename(self.base)}.summary.md"
                                + (f";{'、'.join(r['partial'])}沒有整理成功" if r.get("partial") else "") + hint)

    def scanned(self, r, err):
        if not self.winfo_exists(): return
        self.finish()
        if err: return self.status.config(text=f"找建議失敗:{err}")
        self.nm = r; self.show()
        if self.r: self.save_result()  # .md 也補上建議
        self.status.config(text=f"找到字典建議 {len(r['dict'])} 個、術語建議 {len(r['terms'])} 個")

    def add_dict(self):
        sel = self.dtree.selection()
        if not sel: return self.dict_lbl.config(text="請先選取要加入的項目")
        p = self.app.cur_dict_path()
        if not p: return self.dict_lbl.config(text="主視窗沒有選修正字典,請先選擇或新增")
        rows = [make_row("替換", self.cur_nm["dict"][int(i)]["wrong"], self.cur_nm["dict"][int(i)]["right"], note="整理建議") for i in sel]
        for r in rows: append_rule(p, r)
        for i in sel: self.dtree.delete(i)
        self.dict_lbl.config(text=f"已加入 {len(rows)} 條到「{os.path.splitext(os.path.basename(p))[0]}」")
        ed = self.app.dict_editor
        if ed and ed.winfo_exists() and getattr(ed, "path", None) == p: ed.check_external()

    def add_terms(self):
        sel = self.ttree.selection()
        if not sel: return self.terms_lbl.config(text="請先選取要加入的項目")
        p = self.app.cur_dict_path()
        if not p: return self.terms_lbl.config(text="主視窗沒有選修正字典,請先選擇或新增")
        add = [self.cur_nm["terms"][int(i)] for i in sel]
        append_terms(terms_path(p), [f"{x['src']} => {x['tr']} #整理建議" for x in add])
        for i in sel: self.ttree.delete(i)
        self.terms_lbl.config(text=f"已加入 {len(add)} 條到「{os.path.splitext(os.path.basename(p))[0]}」的翻譯術語表")

    def open_suspect(self):
        sel = self.stree.selection()
        if not sel: return
        st, srt = self.sus[int(sel[0])]["start"], self.srt
        parts = (self.r or {}).get("parts") or []
        if parts:  # 合併整理:換算回是哪個檔案、檔案裡的時間
            k = max((i for i, p in enumerate(parts) if parse_hms(p["start"]) <= st), default=0)
            cand = [p for p in [self.srt] + merge_candidates(self.srt) + self.srts if os.path.basename(p) == parts[k]["name"]]
            if cand: srt, st = cand[0], st - parse_hms(parts[k]["start"])
        win = next((w for w in self.app.winfo_children() if isinstance(w, ProofWindow) and w.winfo_exists()
                    and w.path and os.path.normcase(w.path) == os.path.normcase(srt)), None) \
            or ProofWindow(self.app, srt, media=self.app.media_of_srt(srt) or find_media(srt))
        i = min(range(len(win.segs)), key=lambda k: abs(win.segs[k]["start"] - st)) if win.segs else 0
        win.goto(i)

    def on_close(self):
        if self.busy:
            if not messagebox.askyesno("整理中", "還在整理,要停止並關閉嗎?", parent=self): return
            self.cancel.set()
        if self.player: self.player.close()
        self.destroy()


class LyricsWindow(tk.Toplevel):
    """歌回補歌詞:選一首歌 → 歌詞(歌詞資料夾或貼上)→ 與該時段的字幕逐句對齊 → 確認後採用(寫進校對視窗,可復原)"""

    def __init__(self, pw, songs):
        super().__init__(pw)
        self.pw, self.app = pw, pw.app
        self.withdraw(); self.title(f"補歌詞 - {os.path.basename(pw.path or '')}"); self.transient(pw)
        self.songs, self.cur, self.rows = [], None, []
        pad = dict(padx=6, pady=3)
        top = ttk.Frame(self); top.pack(fill="x", **pad)
        self.stree = ttk.Treeview(top, columns=("time", "title", "artist", "st"), show="headings", height=5, selectmode="browse")
        for c, t, w in (("time", "時段", 150), ("title", "曲名", 240), ("artist", "原唱", 160), ("st", "歌詞", 200)):
            self.stree.heading(c, text=t); self.stree.column(c, width=px(w), anchor="w")
        sb = ttk.Scrollbar(top, orient="vertical", command=self.stree.yview); self.stree.configure(yscrollcommand=sb.set)
        self.stree.pack(side="left", fill="x", expand=True); sb.pack(side="left", fill="y")
        self.stree.bind("<<TreeviewSelect>>", lambda e: self.pick())
        fr = ttk.Frame(self); fr.pack(fill="x", **pad)
        self.e = {}
        for k, lbl, w in (("title", "曲名", 22), ("artist", "原唱", 14), ("start", "開始", 9), ("end", "結束", 9)):
            ttk.Label(fr, text=lbl).pack(side="left", padx=(6, 2))
            self.e[k] = ttk.Entry(fr, width=w); self.e[k].pack(side="left")
        ttk.Button(fr, text="套用", command=self.apply_song).pack(side="left", padx=4)
        ttk.Button(fr, text="新增一首(從目前段落)", command=self.add_song).pack(side="left")
        ttk.Button(fr, text="刪除", command=self.del_song).pack(side="left", padx=4)
        mid = ttk.Frame(self); mid.pack(fill="both", expand=True, **pad)
        left = ttk.Frame(mid); left.pack(side="left", fill="both")
        bar = ttk.Frame(left); bar.pack(fill="x")
        ttk.Button(bar, text="從歌詞資料夾讀取", command=self.load_lyrics).pack(side="left")
        ttk.Button(bar, text="存進歌詞資料夾", command=self.save_lyrics).pack(side="left", padx=4)
        ttk.Button(bar, text="開啟資料夾", command=self.open_dir).pack(side="left")
        b = ttk.Button(bar, text="搜尋歌詞", command=self.search_web); b.pack(side="left", padx=4)
        Tip(b, "用預設瀏覽器搜尋「歌手 歌名 歌詞」;找到後把歌詞貼在下面,再按「存進歌詞資料夾」,下次同一首歌就不用再找")
        self.ltext = tk.Text(left, width=36, wrap="none", font=("Microsoft JhengHei UI", 10), undo=True)
        self.ltext.pack(fill="both", expand=True, pady=(3, 0))
        self.llbl = ttk.Label(left, text="", foreground="#666", wraplength=px(300), justify="left"); self.llbl.pack(anchor="w")
        right = ttk.Frame(mid); right.pack(side="left", fill="both", expand=True, padx=(6, 0))
        bar = ttk.Frame(right); bar.pack(fill="x")
        ttk.Button(bar, text="對齊 →", command=self.align).pack(side="left")
        ttk.Button(bar, text="採用選取", command=self.adopt).pack(side="left", padx=4)
        ttk.Button(bar, text="採用這首全部", command=lambda: self.adopt(all_=True)).pack(side="left")
        self.rtree = ttk.Treeview(right, columns=("no", "time", "old", "new", "sim"), show="headings", selectmode="extended")
        for c, t, w in (("no", "#", 45), ("time", "時間", 70), ("old", "目前字幕", 260), ("new", "歌詞", 260), ("sim", "相似", 50)):
            self.rtree.heading(c, text=t); self.rtree.column(c, width=px(w), anchor="w", stretch=c in ("old", "new"))
        self.rtree.tag_configure("low", foreground="#b36b00")
        sb = ttk.Scrollbar(right, orient="vertical", command=self.rtree.yview); self.rtree.configure(yscrollcommand=sb.set)
        self.rtree.pack(side="left", fill="both", expand=True); sb.pack(side="right", fill="y")
        self.rtree.bind("<Double-1>", self.play_row)
        self.rtree.bind("<<TreeviewSelect>>", lambda e: self.sel_row())
        self.status = ttk.Label(self, text="選一首歌 → 確認左邊的歌詞 → 按「對齊」→ 確認右邊的結果後採用(橘色 = 不太像,沒有預先選取;雙擊播放)",
                                foreground="#0b5394", wraplength=px(900), justify="left")
        self.status.pack(anchor="w", **pad)
        install_ime_fix(self)
        fit_window(self, 1040, 680, parent=pw, min_w=760, min_h=460)
        self.deiconify()
        self.set_songs(songs)

    # ---- 歌單 ----
    def set_songs(self, songs):
        self.songs = [dict(s=parse_hms(x["start"]), e=parse_hms(x.get("end") or x["start"]), title=x.get("title", ""),
                           artist=x.get("artist", ""), lyr=None, st="") for x in songs or []]
        for x in self.songs:
            if x["e"] <= x["s"]: x["e"] = x["s"] + 300
        self.fill_songs()
        if self.songs: self.stree.selection_set("0")
        else: self.status.config(text="沒有歌單:先在整理視窗用「歌回」整理,或選到唱歌的段落後按「新增一首」")

    def fill_songs(self):
        self.stree.delete(*self.stree.get_children())
        for i, x in enumerate(self.songs):
            st = x["st"] or ("找得到" if lyrics_file(self.ldir(), x["title"], x["artist"]) else "")
            self.stree.insert("", "end", iid=str(i), values=(f"{hms(x['s'])}~{hms(x['e'])}", x["title"], x["artist"], st))

    def ldir(self):
        return lyrics_dir(self.app.ai_set)

    def pick(self):
        sel = self.stree.selection()
        if not sel: return
        self.stash()
        self.cur = int(sel[0]); x = self.songs[self.cur]
        for k, v in (("title", x["title"]), ("artist", x["artist"]), ("start", hms(x["s"])), ("end", hms(x["e"]))):
            self.e[k].delete(0, "end"); self.e[k].insert(0, v)
        self.ltext.delete("1.0", "end")
        if x["lyr"] is not None:
            self.ltext.insert("1.0", x["lyr"])
        else:
            self.load_lyrics(quiet=True)
        self.rtree.delete(*self.rtree.get_children()); self.rows = []
        idx = self.seg_range()
        if idx: self.pw.select(idx[0], play=False)

    def stash(self):
        # 換歌前記住目前貼上 / 修改的歌詞
        if self.cur is not None and self.cur < len(self.songs):
            self.songs[self.cur]["lyr"] = self.ltext.get("1.0", "end-1c")

    def apply_song(self):
        if self.cur is None: return
        x = self.songs[self.cur]
        x["title"], x["artist"] = self.e["title"].get().strip(), self.e["artist"].get().strip()
        try: x["s"], x["e"] = parse_hms(self.e["start"].get()), parse_hms(self.e["end"].get())
        except Exception: return self.status.config(text="時間格式是 0:12:34")
        if x["e"] <= x["s"]: x["e"] = x["s"] + 300
        self.stash(); self.fill_songs(); self.stree.selection_set(str(self.cur))

    def add_song(self):
        i = self.pw.cur if self.pw.cur is not None else 0
        t = self.pw.segs[i]["start"] if self.pw.segs else 0
        self.stash()
        new = dict(s=t, e=t + 300, title="(曲名)", artist="", lyr="", st="")
        self.songs.append(new)
        self.songs.sort(key=lambda x: x["s"])
        self.cur = None; self.fill_songs()
        k = next(k for k, x in enumerate(self.songs) if x is new)
        self.stree.selection_set(str(k)); self.e["title"].focus_set(); self.e["title"].select_range(0, "end")

    def del_song(self):
        if self.cur is None: return
        self.songs.pop(self.cur); self.cur = None; self.fill_songs()
        self.ltext.delete("1.0", "end"); self.rtree.delete(*self.rtree.get_children())

    # ---- 歌詞 ----
    def load_lyrics(self, quiet=False):
        if self.cur is None: return
        x = self.songs[self.cur]
        f = lyrics_file(self.ldir(), self.e["title"].get().strip() or x["title"], x["artist"])
        if not f:
            self.llbl.config(text=f"歌詞資料夾沒有「{x['title']}」:請把歌詞貼在上面(每行一句),對齊後可以按「存進歌詞資料夾」")
            return
        self.ltext.delete("1.0", "end"); self.ltext.insert("1.0", "\n".join(read_lyrics_file(f)))
        self.llbl.config(text=f"歌詞:{os.path.basename(f)}")

    def save_lyrics(self):
        if self.cur is None: return
        t = self.ltext.get("1.0", "end-1c").strip()
        if not t: return self.llbl.config(text="沒有歌詞可以存")
        x = self.songs[self.cur]
        d = self.ldir(); os.makedirs(d, exist_ok=True)
        f = os.path.join(d, lyrics_save_name(self.e["title"].get().strip() or x["title"], self.e["artist"].get().strip()) + ".txt")
        if os.path.exists(f) and not messagebox.askyesno("已經有了", f"{os.path.basename(f)} 已存在,要覆蓋嗎?", parent=self): return
        write_text(f, t + "\n")
        self.llbl.config(text=f"已存成 {os.path.basename(f)}"); self.fill_songs(); self.stree.selection_set(str(self.cur))

    def search_web(self):
        if self.cur is None: return self.llbl.config(text="請先選一首歌")
        title = self.e["title"].get().strip() or self.songs[self.cur]["title"]
        if song_unknown(title): return self.llbl.config(text="曲名不明:請先在上面填曲名再搜尋")
        q = " ".join(x for x in (self.e["artist"].get().strip(), title, "歌詞") if x)
        webbrowser.open("https://www.google.com/search?q=" + urllib.parse.quote(q))
        self.llbl.config(text=f"已在瀏覽器搜尋「{q}」;找到後把歌詞貼在上面")

    def open_dir(self):
        d = self.ldir(); os.makedirs(d, exist_ok=True)
        if os.name == "nt": os.startfile(d)
        else: self.llbl.config(text=d)

    # ---- 對齊與採用 ----
    def seg_range(self):
        x = self.songs[self.cur]
        return [i for i, sg in enumerate(self.pw.segs) if x["s"] - 1 <= sg["start"] < x["e"] + 1]

    def align(self):
        if self.cur is None: return
        self.pw.commit()
        lines = lyrics_lines(self.ltext.get("1.0", "end-1c"))
        if not lines: return self.status.config(text="左邊沒有歌詞")
        idx = self.seg_range()
        if not idx: return self.status.config(text="這個時段沒有字幕,請確認開始 / 結束時間")
        texts = [flat(self.pw.segs[i]["text"]) for i in idx]
        res = align_lyrics(texts, lines)
        self.rows = [dict(i=idx[k], old=self.pw.segs[idx[k]]["text"], new="\n".join(lines[j] for j in js), sim=sim) for k, js, sim in res]
        self.rtree.delete(*self.rtree.get_children())
        good = []
        for n, r in enumerate(self.rows):
            low = r["sim"] < 0.4
            self.rtree.insert("", "end", iid=str(n), values=(r["i"] + 1, hms(self.pw.segs[r["i"]]["start"]), flat(r["old"]),
                                                            flat(r["new"]), f"{r['sim']:.0%}"), tags=("low",) if low else ())
            if not low and flat(r["old"]) != flat(r["new"]): good.append(str(n))
        if good: self.rtree.selection_set(good)
        used = {j for _, js, _ in res for j in js}
        self.status.config(text=f"{len(idx)} 段字幕對到 {len(self.rows)} 段;歌詞 {len(used)} / {len(lines)} 行有對到"
                                + (f"(沒對到的 {len(lines) - len(used)} 行可能沒唱、或辨識時被濾掉)" if len(used) < len(lines) else "")
                                + f";預先選了 {len(good)} 段,確認後按「採用選取」")

    def sel_row(self):
        sel = self.rtree.selection()
        if len(sel) == 1: self.pw.select(self.rows[int(sel[0])]["i"], play=False)

    def play_row(self, e):
        k = self.rtree.identify_row(e.y)
        if k: self.pw.select(self.rows[int(k)]["i"], play=True)

    def adopt(self, all_=False):
        ks = self.rtree.get_children() if all_ else self.rtree.selection()
        self.pw.commit()
        ch = {}
        for k in ks:
            r = self.rows[int(k)]
            if r["i"] < len(self.pw.segs) and self.pw.segs[r["i"]]["text"] == r["old"] and r["new"]: ch[r["i"]] = r["new"]
        if not ch: return self.status.config(text="沒有可以採用的段落(字幕已經改過的段落請重新對齊)")
        lo, hi = min(ch), max(ch)
        new = []
        for i in range(lo, hi + 1):
            sg = dict(self.pw.segs[i])
            if i in ch: sg["text"] = ch[i]; sg.pop("words", None)
            new.append(sg)
        old = {i: self.pw.segs[i]["text"] for i in ch}
        x = self.songs[self.cur]
        self.pw.record(lo, hi + 1, new, f"補歌詞「{x['title']}」{len(ch)} 段")
        for i, t in old.items(): self.pw.orig.setdefault(i, t)
        self.pw.rebuild_tree(lo)
        for k in ks: self.rtree.delete(k)
        x["st"] = "已採用"; self.fill_songs(); self.stree.selection_set(str(self.cur))
        self.status.config(text=f"已採用 {len(ch)} 段(校對視窗 Ctrl+Z 可復原;記得在校對視窗存檔)")
        self.pw.status.config(text=f"已補上「{x['title']}」的歌詞 {len(ch)} 段,記得存檔")


class AiFixWindow(tk.Toplevel):
    """校對視窗的 AI 校正建議:邊聽邊比對,可以改寫後採用、略過;採用可以 Ctrl+Z 復原"""

    def __init__(self, pw):
        super().__init__(pw)
        self.pw = pw
        self.withdraw(); self.title("AI 校正建議"); self.transient(pw)
        self.player = ClipPlayer(self, lambda t: self.winfo_exists() and self.say.config(text=t))
        pad = dict(padx=6, pady=3)
        self.info = ttk.Label(self, text="", foreground="#666"); self.info.pack(anchor="w", **pad)
        bar = ttk.Frame(self); bar.pack(side="bottom", fill="x", **pad)
        ttk.Button(bar, text="採用選取 (Enter)", command=self.adopt).pack(side="left")
        ttk.Button(bar, text="略過選取 (Del)", command=self.skip).pack(side="left", padx=4)
        self.btn_all = ttk.Button(bar, text="全部採用", command=lambda: self.adopt(all_=True)); self.btn_all.pack(side="left")
        ttk.Button(bar, text="關閉", command=self.close).pack(side="right")
        ttk.Label(bar, text="橘色 = 可能聽錯,但沒有建議寫法", foreground="#b36b00").pack(side="left", padx=8)
        # 播放與比對:標出改了哪些字,可以直接改成聽到的內容再採用
        bx = ttk.Frame(self); bx.pack(side="bottom", fill="x", **pad)
        b = ttk.Frame(bx); b.pack(fill="x")
        ttk.Button(b, text="▶ 播放這句 (空白鍵)", command=self.play).pack(side="left")
        ttk.Button(b, text="▶ 連前後句", command=lambda: self.play(around=True)).pack(side="left", padx=4)
        ttk.Button(b, text="■ 停止", command=self.player.stop).pack(side="left")
        self.auto = tk.BooleanVar(value=getattr(pw.app, "fix_auto", True))
        ttk.Checkbutton(b, text="選取時自動播放", variable=self.auto, command=lambda: setattr(pw.app, "fix_auto", self.auto.get())).pack(side="left", padx=8)
        self.say = ttk.Label(b, text="", foreground="#0b5394"); self.say.pack(side="left", padx=4)
        self.cmp = tk.Text(bx, height=2, wrap="word", font=("Microsoft JhengHei UI", 12), padx=6, pady=4, relief="flat", background="#f7f7f7")
        self.cmp.tag_configure("k", foreground="#888"); self.cmp.tag_configure("a", foreground="#c0392b", overstrike=True); self.cmp.tag_configure("b", foreground="#1e7e34", font=("Microsoft JhengHei UI", 12, "bold"))
        self.cmp.pack(fill="x", pady=3); self.cmp.config(state="disabled")
        b = ttk.Frame(bx); b.pack(fill="x")
        ttk.Label(b, text="改成").pack(side="left")
        self.ent = ttk.Entry(b, font=("Microsoft JhengHei UI", 12)); self.ent.pack(side="left", fill="x", expand=True, padx=4)
        help_icon(b, "先填 AI 的建議;聽了之後可以改成正確的內容,再按 Enter 採用。\n沒有建議寫法的句子也可以在這裡直接改").pack(side="left")
        fr = ttk.Frame(self); fr.pack(fill="both", expand=True, **pad)
        self.tree = ttk.Treeview(fr, columns=("no", "time", "old", "new", "why"), show="headings", selectmode="extended", height=8)
        for c, t, w in (("no", "#", 50), ("time", "時間", 70), ("old", "目前", 300), ("new", "AI 建議", 300), ("why", "沒有自動套用的原因", 190)):
            self.tree.heading(c, text=t); self.tree.column(c, width=px(w), anchor="w", stretch=c in ("old", "new"))
        self.tree.tag_configure("unsure", foreground="#b36b00")
        sb = ttk.Scrollbar(fr, orient="vertical", command=self.tree.yview); self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y"); self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.on_sel)
        self.tree.bind("<Double-1>", lambda e: self.play())
        self.tree.bind("<space>", lambda e: (self.play(), "break")[1])
        self.tree.bind("<Return>", lambda e: self.adopt())
        self.ent.bind("<Return>", lambda e: self.adopt())
        self.tree.bind("<Delete>", lambda e: self.skip())
        self.protocol("WM_DELETE_WINDOW", self.close)
        install_ime_fix(self)
        fit_window(self, 1000, 560, parent=pw, min_w=720, min_h=400)
        self.deiconify()
        self.first = True
        self.refresh()

    def close(self):
        self.player.close(); self.destroy()

    def refresh(self, at=0):
        self.tree.delete(*self.tree.get_children())
        for k, it in enumerate(self.pw.ai_items):
            i = self.pw.ai_index(it)
            if i is None: continue
            self.tree.insert("", "end", iid=str(k), values=(i + 1, hms(it["start"]), flat(it["old"]), it["new"] or "(可能聽錯,沒有建議寫法)", it.get("why") or ""),
                             tags=("unsure",) if not it["new"] else ())
        ks = self.tree.get_children()
        self.info.config(text=f"{len(ks)} 條建議({self.pw.ai_meta.get('model', '')} {self.pw.ai_meta.get('created', '')})"
                              + ";字幕已修改過的段落不再列出" + ("" if self.pw.media else ";找不到影音檔,請在校對視窗按「選擇媒體檔」才能播放"))
        if ks:
            k = ks[min(at, len(ks) - 1)]
            self.tree.selection_set(k); self.tree.focus(k); self.tree.see(k); self.tree.focus_set()
        else: self.compare("", ""); self.ent.delete(0, "end")
        self.pw.mark_ai()

    def item(self):
        sel = self.tree.selection()
        return self.pw.ai_items[int(sel[0])] if len(sel) == 1 else None

    def on_sel(self, _=None):
        it = self.item()
        if not it: return
        i = self.pw.ai_index(it)
        if i is None: return
        self.pw.select(i, play=False); self.tree.focus_set()
        self.compare(flat(it["old"]), it["new"])
        self.ent.delete(0, "end"); self.ent.insert(0, it["new"] or flat(it["old"]))
        if self.auto.get() and not self.first: self.play()  # 剛開視窗時不要突然出聲
        self.first = False

    def compare(self, a, b):
        """上面是目前的字幕、下面是建議;改掉的字紅色刪除線,新的字綠色"""
        t = self.cmp
        t.config(state="normal"); t.delete("1.0", "end")
        ops = difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if b else [("equal", 0, len(a), 0, 0)]
        t.insert("end", "目前  ", "k")
        for op, i1, i2, _, _ in ops: t.insert("end", a[i1:i2], () if op == "equal" else "a")
        t.insert("end", "\n建議  ", "k")
        if b:
            for op, _, _, j1, j2 in ops: t.insert("end", b[j1:j2], () if op == "equal" else "b")
        elif a: t.insert("end", "(沒有,請聽聽看)", "k")
        t.config(state="disabled")

    def play(self, around=False):
        it = self.item()
        i = self.pw.ai_index(it) if it else None
        if i is None: return
        if not self.pw.media: return self.say.config(text="找不到影音檔,請在校對視窗按「選擇媒體檔」")
        self.pw.stop_sound()
        S = self.pw.segs
        a, b = (S[max(i - 1, 0)]["start"], S[min(i + 1, len(S) - 1)]["end"]) if around else (S[i]["start"], S[i]["end"])
        self.player.play(self.pw.media, max(min(a, S[i]["start"] - 0.4), 0), b + 0.4, self.pw.vol_value() / 100)

    def adopt(self, all_=False):
        ks = [int(k) for k in (self.tree.get_children() if all_ else self.tree.selection())]
        if not ks: return
        bad = [k for k in ks if self.pw.ai_items[k].get("why") and self.pw.ai_items[k]["new"]]
        if all_ and bad and not messagebox.askyesno("全部採用", f"有 {len(bad)} 條是程式沒把握的建議(原因列在最右邊),很可能改錯。\n確定不逐條聽過就全部採用?", parent=self): return
        at = self.tree.index(str(ks[0]))
        it = self.item() if not all_ else None
        if it:  # 改成使用者填的內容
            v = self.ent.get().strip()
            if v and v != flat(it["old"]): it["new"] = v
        self.player.stop()
        self.pw.ai_adopt(ks)
        self.refresh(at)

    def skip(self):
        ks = self.tree.selection()
        if not ks: return
        at = self.tree.index(ks[0])
        self.player.stop()
        self.pw.ai_drop([int(k) for k in ks])
        self.refresh(at)


class ModelListWindow(tk.Toplevel):
    """辨識模型清單:目前的清單(內建 / 線上)、立即檢查線上清單、自訂模型"""

    def __init__(self, app):
        super().__init__(app)
        self.app = app; self.title("辨識模型清單"); self.transient(app)
        self.info = ttk.Label(self, text="", justify="left", wraplength=px(700)); self.info.pack(anchor="w", padx=10, pady=(8, 2))
        bar = ttk.Frame(self); bar.pack(fill="x", padx=10)
        self.btn_chk = ttk.Button(bar, text="立即檢查線上清單", command=self.check); self.btn_chk.pack(side="left")
        self.chk_lbl = ttk.Label(bar, text="", foreground="#0b5394"); self.chk_lbl.pack(side="left", padx=8)
        self.tree = ttk.Treeview(self, columns=("name", "kind", "src", "note"), show="headings", height=8)
        for c, t, w in (("name", "名稱", 160), ("kind", "類型", 70), ("src", "來源", 260), ("note", "說明", 300)):
            self.tree.heading(c, text=t); self.tree.column(c, width=px(w), anchor="w")
        self.tree.pack(fill="both", expand=True, padx=10, pady=6)
        ttk.Label(self, text="自訂模型:", font=("", 10, "bold")).pack(anchor="w", padx=10)
        self.text = tk.Text(self, height=8, wrap="none", font=("Consolas", 10), undo=True)
        self.text.pack(fill="both", padx=10)
        self.text.insert("1.0", app.custom_models or CUSTOM_TEMPLATE)
        self.err = ttk.Label(self, text="", foreground="#c0392b", wraplength=px(700), justify="left"); self.err.pack(anchor="w", padx=10)
        bar = ttk.Frame(self); bar.pack(fill="x", padx=10, pady=8)
        ttk.Button(bar, text="關閉", command=self.destroy).pack(side="right")
        ttk.Button(bar, text="儲存自訂模型", command=self.save).pack(side="right", padx=4)
        install_ime_fix(self)
        self.show(app.model_cat)
        fit_window(self, 860, 640, parent=app, min_w=560, min_h=420)

    def show(self, cat):
        src = "線上清單" if cat["source"] == "remote" else "內建清單"
        chk = time.strftime("%Y-%m-%d %H:%M", time.localtime(cat["checked"])) if cat.get("checked") else "還沒檢查過"
        self.info.config(text=f"目前使用:{src}({cat['updated']});內建清單 {cat['bundled']};上次檢查線上清單:{chk}\n"
                              "線上清單比內建的新時自動改用線上的(每天檢查一次)。Whisper 模型第一次使用時自動下載;"
                              "speech.cpp 的模型要先在「擴充元件...」安裝 Haas-JA(speech.cpp)")
        self.tree.delete(*self.tree.get_children())
        for e in cat["asr"]:
            flags = "、".join(x for x, k in (("只限日文", "ja"), ("去除贅詞", "modes"), ("自訂詞彙", "keywords")) if e.get(k))
            src_ = e.get("id") or e.get("repo") or "(內建)"
            if e.get("min"): src_ += f"(speech.cpp {e['min']}+" + (f",太舊時用 {e['fallback']}" if e.get("fallback") else "") + ")"
            self.tree.insert("", "end", values=(e["name"] + (" ✎" if e.get("custom") else ""), e["kind"], src_,
                                                " / ".join(x for x in (e.get("note", ""), flags) if x)))
        self.err.config(text="\n".join(cat.get("errors") or []))

    def check(self):
        self.btn_chk.config(state="disabled"); self.chk_lbl.config(text="檢查中...")
        def done(r):
            if not self.winfo_exists(): return
            self.btn_chk.config(state="normal")
            self.chk_lbl.config(text=(r[1] if r else ""), foreground="#0b5394" if r and r[0] else "#c0392b")
            self.show(self.app.model_cat)
        self.app.check_models_bg(force=True, done=done)

    def save(self):
        t = self.text.get("1.0", "end-1c").strip()
        self.app.custom_models = "" if t == CUSTOM_TEMPLATE.strip() else t
        cat = self.app.reload_models(); self.app.save_settings()
        self.show(cat)
        n = sum(1 for e in cat["asr"] if e.get("custom"))
        self.chk_lbl.config(text=f"已儲存,自訂模型 {n} 個" + (f"(有 {len(cat['errors'])} 個錯誤)" if cat["errors"] else ""),
                            foreground="#0b5394")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        global DND_OK, SC
        SC = max(self.winfo_fpixels("1i") / 96.0, 0.5)  # 螢幕縮放倍率(100% = 1.0、150% = 1.5)
        # 表格列高跟著字體大小,高縮放時文字才不會被上下切掉
        ttk.Style().configure("Treeview", rowheight=tkfont.nametofont("TkDefaultFont").metrics("linespace") + px(6))
        if TkinterDnD:
            try:
                TkinterDnD._require(self); DND_OK = True  # 載入 tkdnd,之後所有視窗都能設為拖放目標
            except Exception:
                DND_OK = False
        self.dict_editor = None
        self.batch_stack = []  # 批次操作的復原紀錄(僅限本次執行)
        shutil.rmtree(UNDO_DIR, ignore_errors=True)  # 清掉上次異常結束留下的暫存
        self.proof_vol, self.proof_norm = 100, True  # 校對播放音量(%)、自動音量
        self.dl_set = {}  # 加入網址視窗的設定(下載位置、cookies…)
        self.search_dirs = []  # 字幕全文搜尋的資料夾
        self.reasr_model = ""  # 校對時重新辨識用的模型
        self.ai_set = dict(AI_DEFAULTS)  # AI 校正 / 翻譯 / 整理的設定
        self.update_set = dict(repo=UPDATE_REPO, auto=True, last_check=0, skip="", last_version="")  # 檢查更新
        self.ai_thread, self.ai_cancel, self.ai_idle_id = None, threading.Event(), None
        self.ai_pause, self.paused = threading.Event(), False
        self.job_files, self.job_t0, self.user_stopped = [], 0, False
        self.title(f"faster-whisper 語音轉文字 FWhisperGUI {APP_VERSION}")
        self.q = queue.Queue()
        self.proc = None
        self.busy = False
        self.hf_warned = False
        self.hw = detect_hw()
        self.rec = recommend(self.hw)
        try: self.custom_models = str(json.load(open(SETTINGS_PATH, encoding="utf-8")).get("custom_models") or "")
        except Exception: self.custom_models = ""
        self.model_cat = apply_catalog(self.custom_models)  # 辨識模型清單(內建 / 線上 / 自訂)
        self.build()
        install_ime_fix(self)
        self.body.fit()
        fit_window(self, 900, 990, min_w=640, min_h=360)  # 依螢幕縮放與可用範圍決定視窗大小,放不下時內容可捲動
        self.load_settings()
        self.after(1500, self.startup_update)
        self.after(800, self.refresh_resume)  # 上次有沒做完的 AI 後製:啟用「繼續未完成」
        self.after(4000, self.check_models_bg)  # 每天檢查一次線上的辨識模型清單
        self.ai_t0 = 0
        self.after(1000, self.tick)
        self.toggle()
        self.refresh_env()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(100, self.poll)

    def build(self):
        pad = dict(padx=8, pady=3)
        hw = self.hw
        body = self.body = ScrollBody(self)  # 螢幕太小時整頁可捲動
        f = ttk.LabelFrame(body, text="1. 硬體與環境"); f.pack(fill="x", **pad)
        txt = (f"GPU: {hw['gpu']} ({hw['vram']:.1f} GB) | 驅動 {hw['driver']} | CUDA {hw['cuda_ver'] or '?'}"
               if hw["gpu"] else "未偵測到 NVIDIA 顯卡,將使用 CPU")
        txt += f"\nRAM: {hw['ram']:.1f} GB | CPU 執行緒: {hw['cores']}"
        ttk.Label(f, text=txt, justify="left").pack(anchor="w", padx=6, pady=2)
        row = ttk.Frame(f); row.pack(fill="x", padx=6, pady=2)
        self.env_lbl = ttk.Label(row, text=""); self.env_lbl.pack(side="left")
        self.btn_install = ttk.Button(row, text="安裝 / 修復環境", command=self.install)
        self.btn_install.pack(side="right")
        b = ttk.Button(row, text="擴充元件...", command=self.open_components); b.pack(side="right", padx=4)
        self.btn_upd = ttk.Button(row, text="更新內容 / 檢查更新", command=lambda: UpdateWindow(self)); self.btn_upd.pack(side="right")
        Tip(b, "人聲分離、Cohere Transcribe 2、Haas-JA 的安裝與狀態(與 live-caption 共用)")

        f = ttk.LabelFrame(body, text="2. 模型"); f.pack(fill="x", **pad)
        self.model_cb = ttk.Combobox(f, state="readonly", width=100)
        self.fill_models(self.rec[0])
        self.model_cb.pack(padx=6, pady=4)
        self.model_cb.bind("<<ComboboxSelected>>", lambda e: self.refresh_ext(), add="+")
        row = ttk.Frame(f); row.pack(fill="x", padx=6, pady=(0, 4))
        self.haas_mode = tk.BooleanVar(value=False)
        self.haas_cb = ttk.Checkbutton(row, text="去除贅詞", variable=self.haas_mode)
        self.haas_cb.pack(side="left")
        Tip(self.haas_cb, "Haas-JA v1.5 的辨識模式(與 live-caption 相同):\n"
                          "勾選 = 去除「えーと、あの」等贅詞與講錯重說的部分,字幕較好讀\n"
                          "不勾 = 逐字(講了什麼就寫什麼)\n只有支援的模型可以勾")
        self.ext_lbl = ttk.Label(row, text="", foreground="#b36b00"); self.ext_lbl.pack(side="left", padx=(6, 0))
        b = ttk.Button(row, text="模型比較測試...", command=self.open_bench); b.pack(side="right")
        b2 = ttk.Button(row, text="模型清單...", command=lambda: ModelListWindow(self)); b2.pack(side="right", padx=4)
        Tip(b2, "辨識模型清單:與 live-caption 相同,每天自動檢查 GitHub 上的線上清單(模型出新版時不用更新程式);\n"
                "也可以自訂模型(Hugging Face 上的 Whisper 模型、speech.cpp 的模型)")
        Tip(b, "同一段聲音交給多個模型辨識,產生可以邊聽邊比對的報告,\n幫你決定這類內容用哪個模型最好")

        f = ttk.LabelFrame(body, text="3. 語言與輸出"); f.pack(fill="x", **pad)
        ttk.Label(f, text="語言").grid(row=0, column=0, sticky="e")
        self.lang = ttk.Combobox(f, values=[l[0] for l in LANGS], state="readonly", width=14)
        self.lang.current(0); self.lang.grid(row=0, column=1, sticky="w", padx=4)
        ttk.Label(f, text="任務").grid(row=0, column=2, sticky="e")
        self.task = ttk.Combobox(f, values=["轉錄(原語言)", "翻譯成英文"], state="readonly", width=14)
        self.task.current(0); self.task.grid(row=0, column=3, sticky="w", padx=4)
        self.trad = tk.BooleanVar(value=True)
        ttk.Checkbutton(f, text="偵測為中文時輸出繁體(OpenCC)", variable=self.trad).grid(row=0, column=4, sticky="w", padx=6)
        ttk.Label(f, text="提示詞(選填)").grid(row=1, column=0, sticky="e")
        self.prompt = ttk.Entry(f, width=70); self.prompt.grid(row=1, column=1, columnspan=4, sticky="w", padx=4)
        ttk.Label(f, text="輸出格式").grid(row=2, column=0, sticky="e")
        self.fmt = {k: tk.BooleanVar(value=(k in ("srt", "txt"))) for k, _ in FORMATS}
        fr = ttk.Frame(f); fr.grid(row=2, column=1, columnspan=4, sticky="w")
        for k, label in FORMATS:
            ttk.Checkbutton(fr, text=label, variable=self.fmt[k]).pack(side="left", padx=4)
        ttk.Label(f, text="輸出資料夾").grid(row=3, column=0, sticky="e")
        self.outdir = ttk.Entry(f, width=55); self.outdir.grid(row=3, column=1, columnspan=3, sticky="w", padx=4)
        fr = ttk.Frame(f); fr.grid(row=3, column=4, sticky="w")
        ttk.Button(fr, text="瀏覽", command=self.pick_out).pack(side="left")
        b = ttk.Button(fr, text="開啟", command=self.open_outdir); b.pack(side="left", padx=4)
        Tip(b, "開啟輸出資料夾;留空時開啟清單中選取檔案的所在資料夾(沒有選取就用第一個檔案)")
        ttk.Label(f, text="(留空 = 與原檔同資料夾)").grid(row=4, column=1, sticky="w")
        self.dedupe = tk.BooleanVar(value=True)
        self.blacklist = tk.BooleanVar(value=True)  # 過濾辨識幻覺(設定存成 garbage,舊版的 blacklist 不沿用)
        self.skip = tk.BooleanVar(value=True)
        fr = ttk.Frame(f); fr.grid(row=5, column=0, columnspan=5, sticky="w", padx=6)
        ttk.Checkbutton(fr, text="移除重複字幕", variable=self.dedupe).pack(side="left", padx=4)
        cb = ttk.Checkbutton(fr, text="過濾辨識幻覺", variable=self.blacklist); cb.pack(side="left", padx=4)
        Tip(cb, TIP_GARBAGE)
        ttk.Checkbutton(fr, text="略過已有輸出的檔案", variable=self.skip).pack(side="left", padx=4)
        ttk.Label(f, text="修正字典").grid(row=6, column=0, sticky="e")
        fr = ttk.Frame(f); fr.grid(row=6, column=1, columnspan=4, sticky="w", padx=4, pady=2)
        self.dict_cb = ttk.Combobox(fr, state="readonly", width=22); self.dict_cb.pack(side="left")
        help_icon(fr, TIP_DICT).pack(side="left", padx=3)
        for t, c in [("編輯", self.edit_dict), ("新增", self.new_dict), ("開啟資料夾", self.open_dict_dir),
                     ("套用到既有字幕...", self.reapply_dict)]:
            ttk.Button(fr, text=t, command=c).pack(side="left", padx=2)
        self.dict_cb.bind("<Button-1>", lambda e: self.refresh_dicts(), add="+")
        self.refresh_dicts()
        ttk.Label(f, text="斷句").grid(row=7, column=0, sticky="e")
        fr = ttk.Frame(f); fr.grid(row=7, column=1, columnspan=4, sticky="w", padx=4, pady=2)
        self.reseg = tk.BooleanVar(value=True)
        ttk.Checkbutton(fr, text="自動斷句", variable=self.reseg).pack(side="left")
        help_icon(fr, TIP_RESEG).pack(side="left", padx=3)
        ttk.Label(fr, text="每行最多").pack(side="left", padx=(8, 2))
        self.reseg_w = ttk.Spinbox(fr, from_=8, to=60, width=4); self.reseg_w.set(20); self.reseg_w.pack(side="left")
        ttk.Label(fr, text="字  最長").pack(side="left", padx=2)
        self.reseg_dur = ttk.Spinbox(fr, from_=2, to=15, increment=0.5, width=4); self.reseg_dur.set(7.0)
        self.reseg_dur.pack(side="left")
        ttk.Label(fr, text="秒").pack(side="left", padx=2)
        self.reseg_two = tk.BooleanVar(value=False)
        ttk.Checkbutton(fr, text="允許兩行", variable=self.reseg_two).pack(side="left", padx=8)
        self.btn_reseg = ttk.Button(fr, text="重新斷句既有字幕...", command=self.reseg_existing)
        self.btn_reseg.pack(side="left", padx=4)
        self.btn_batch_undo = ttk.Button(fr, text="復原上次批次操作", command=self.batch_undo, state="disabled")
        self.btn_batch_undo.pack(side="left", padx=2)
        Tip(self.btn_batch_undo, "還原「套用到既有字幕」或「重新斷句既有字幕」改動的檔案\n"
                                 "(可連續復原最近 10 次,程式關閉後就無法復原)")
        enable_drop(self.btn_reseg, lambda ps: self.reseg_existing([p for p in ps if p.lower().endswith(".srt")]))
        ttk.Label(f, text="既有字幕").grid(row=8, column=0, sticky="e")
        fr = ttk.Frame(f); fr.grid(row=8, column=1, columnspan=4, sticky="w", padx=4, pady=2)
        self.use_subs = tk.BooleanVar(value=True); self.use_auto_subs = tk.BooleanVar(value=False)
        cb = ttk.Checkbutton(fr, text="影片已有字幕時直接使用,不跑語音辨識", variable=self.use_subs); cb.pack(side="left")
        Tip(cb, "轉錄前先找這個檔案自己的字幕,有的話直接拿來用(一樣會套用繁體轉換、修正字典與斷句):\n"
                "• 影片旁邊帶語言標記的字幕檔:標題.ja.vtt、標題.zh-TW.srt…(yt-dlp 下載的命名方式)\n"
                "• MKV / MP4 內嵌的文字字幕\n"
                "沒有語言標記的「標題.srt」不算,因為那通常是本程式之前的輸出")
        ttk.Checkbutton(fr, text="也使用自動產生的字幕", variable=self.use_auto_subs).pack(side="left", padx=8)

        f = ttk.LabelFrame(body, text="4. 進階參數"); f.pack(fill="x", **pad)
        self.auto = tk.BooleanVar(value=True)
        ttk.Radiobutton(f, text="自動(依硬體選擇,推薦)", variable=self.auto, value=True,
                        command=self.toggle).grid(row=0, column=0, columnspan=2, sticky="w", padx=6)
        ttk.Radiobutton(f, text="手動", variable=self.auto, value=False,
                        command=self.toggle).grid(row=0, column=2, sticky="w")
        self.adv = []
        def A(w): self.adv.append(w); return w
        ttk.Label(f, text="情境預設").grid(row=1, column=0, sticky="e")
        self.preset = A(cell(f, 1, 1, lambda p: ttk.Combobox(p, values=list(PRESETS), state="readonly", width=24),
                             TIP_PRESET, 2))
        self.preset.set(DEFAULT_PRESET)
        self.preset.bind("<<ComboboxSelected>>", lambda e: self.apply_preset())
        ttk.Label(f, text="裝置").grid(row=2, column=0, sticky="e")
        self.dev = A(cell(f, 2, 1, lambda p: ttk.Combobox(p, values=["cuda", "cpu"], state="readonly", width=14)))
        self.dev.set(self.rec[1])
        ttk.Label(f, text="精度").grid(row=2, column=2, sticky="e")
        self.ctype = A(cell(f, 2, 3, lambda p: ttk.Combobox(p, values=["float16", "int8_float16", "int8", "float32"],
                                                            state="readonly", width=14), TIP_CT))
        self.ctype.set(self.rec[2])
        ttk.Label(f, text="Beam size").grid(row=3, column=0, sticky="e")
        self.beam = A(cell(f, 3, 1, lambda p: ttk.Spinbox(p, from_=1, to=10, width=6), TIP_BEAM))
        self.beam.set(5)
        ttk.Label(f, text="批次大小").grid(row=3, column=2, sticky="e")
        self.batch = A(cell(f, 3, 3, lambda p: ttk.Spinbox(p, from_=1, to=32, width=6), TIP_BATCH))
        self.batch.set(self.rec[3])
        self.vad = tk.BooleanVar(value=True); self.cond = tk.BooleanVar(value=False)
        self.tfall = tk.BooleanVar(value=True); self.word = tk.BooleanVar(value=False)
        items = [("VAD 過濾靜音/雜音", self.vad, TIP_VAD),
                 ("參考前文(關閉可減少重複幻覺)", self.cond, TIP_COND),
                 ("溫度回退(失敗時自動重試)", self.tfall, TIP_TFALL),
                 ("逐字時間戳", self.word, TIP_WORD)]
        for i, (t, v, tip) in enumerate(items):
            cb = A(ttk.Checkbutton(f, text=t, variable=v))
            cb.grid(row=4 + i // 2, column=(i % 2) * 2, columnspan=2, sticky="w", padx=6)
            Tip(cb, tip)
        # 不受「自動 / 手動」影響的選項
        self.low_prio = tk.BooleanVar(value=True)
        cb = ttk.Checkbutton(f, text="低優先序執行(轉錄時不搶錄影、遊戲的 CPU)", variable=self.low_prio)
        cb.grid(row=6, column=0, columnspan=4, sticky="w", padx=6)
        Tip(cb, "把轉錄程式的 CPU 優先序調成「低於標準」:其他程式需要 CPU 時會先讓給它們,\n"
                "沒有其他程式在忙時速度不變;顯示卡運算不受影響")
        fr = ttk.Frame(f); fr.grid(row=7, column=0, columnspan=4, sticky="w", padx=6, pady=2)
        ttk.Label(fr, text="人聲分離").pack(side="left")
        self.sep = ttk.Combobox(fr, values=[m[0] for m in SEP_MODES], state="readonly", width=26)
        self.sep.current(0); self.sep.pack(side="left", padx=4)
        self.sep.bind("<<ComboboxSelected>>", lambda e: self.refresh_ext(), add="+")
        help_icon(fr, TIP_SEP).pack(side="left", padx=3)
        self.level = tk.BooleanVar(value=False)
        cb = ttk.Checkbutton(fr, text="辨識用自動增益(小聲 / ASMR)", variable=self.level); cb.pack(side="left", padx=(12, 0))
        Tip(cb, TIP_LEVEL)

        f = ttk.LabelFrame(body, text="5. AI 後製(校正、翻譯、整理)"); f.pack(fill="x", **pad)
        row = ttk.Frame(f); row.pack(fill="x", padx=6, pady=2)
        ttk.Label(row, text="轉錄後:AI 校正").pack(side="left")
        self.ai_fix_cb = ttk.Combobox(row, values=[x for x, _ in FIX_MODES], state="readonly", width=20)
        self.ai_fix_cb.current(0); self.ai_fix_cb.pack(side="left", padx=4)
        help_icon(row, "AI 找出聽錯的字(同音字、人名、專有名詞):\n"
                       "• 產生建議:存成 .aifix.json,開啟校對視窗時以紫色標示,逐條確認後採用\n"
                       "• 自動套用:直接改寫字幕,第一次會把原本的字幕保留為 .orig.srt\n"
                       "修正字典的熱詞與正確寫法會當成已知專有名詞交給 AI").pack(side="left")
        self.ai_tr = tk.BooleanVar(value=False); self.ai_sum = tk.BooleanVar(value=False)
        self.ai_tr_cb = ttk.Checkbutton(row, text="翻譯成雙語字幕", variable=self.ai_tr); self.ai_tr_cb.pack(side="left", padx=(12, 0))
        Tip(self.ai_tr_cb, "輸出 標題.bi.srt:上行原文、下行譯文(翻譯引擎與語言在「AI 設定」)")
        cb = ttk.Checkbutton(row, text="整理摘要 / 章節", variable=self.ai_sum); cb.pack(side="left", padx=(12, 0))
        Tip(cb, "輸出 標題.summary.md:摘要、重點、時間軸、YouTube 章節、建議加入字典的寫法、可疑句")
        row = ttk.Frame(f); row.pack(fill="x", padx=6, pady=2)
        ttk.Label(row, text="多人連動").pack(side="left")
        self.collab_cb = ttk.Combobox(row, values=[x for x, _ in COLLAB_ITEMS], state="readonly", width=6)
        self.collab_cb.current(0); self.collab_cb.pack(side="left", padx=4)
        help_icon(row, "好幾個人一起的直播:標出誰在說話,摘要寫出是哪一位說的、做的\n"
                       "• 自動:標題或說明欄看得出有兩位以上的成員時啟用\n"
                       "• 開啟:一律啟用;找不到名單時會列在「待補清單」請你填\n"
                       "• 關閉:照單人直播處理\n"
                       "第一次要在校對視窗的「說話者...」指定每個人的聲音,之後同樣的成員會自動標註;\n"
                       "不確定是誰說的就不標註。標註存在 .spk.srt,原本的 .srt 不會改").pack(side="left")
        self.spk_bi = tk.BooleanVar(value=True)
        cb = ttk.Checkbutton(row, text="雙語字幕標註說話者", variable=self.spk_bi, command=lambda: SPK_BI.update(on=self.spk_bi.get())); cb.pack(side="left", padx=(12, 0))
        Tip(cb, "在 .bi.srt 的原文前面加上名字,例:しゅり\uff1a白ワイン買ってきました")
        ttk.Button(row, text="成員表...", command=lambda: MembersWindow(self)).pack(side="left", padx=(12, 0))
        row = ttk.Frame(f); row.pack(fill="x", padx=6, pady=2)
        ttk.Button(row, text="整理...", command=self.open_summary).pack(side="right")
        ttk.Button(row, text="對既有字幕執行...", command=self.ai_existing).pack(side="right", padx=4)
        self.btn_resume = ttk.Button(row, text="繼續未完成", command=self.ai_resume, state="disabled")
        self.btn_resume.pack(side="right")
        Tip(self.btn_resume, "上次出錯或按停止而沒做完的 AI 後製,從中斷處接著做(已完成的批次不會重跑)")
        ttk.Button(row, text="AI 設定", command=lambda: AiSettingsWindow(self)).pack(side="right", padx=(0, 4))
        # 按鈕先排、說明最後排:模型名稱太長時縮短的是說明文字,不會擠掉按鈕
        self.ai_lbl = ttk.Label(row, text="", width=1, foreground="#0b5394"); self.ai_lbl.pack(side="left", fill="x", expand=True)
        self.ai_lbl_tip, self.ai_lbl_text = Tip(self.ai_lbl, ""), ""
        self.ai_lbl.bind("<Configure>", lambda e: self.fit_ai_lbl())

        f = ttk.LabelFrame(body, text="6. 檔案"); f.pack(fill="both", expand=True, **pad)
        bar = ttk.Frame(f); bar.pack(fill="x")
        for t, c in [("加入檔案", self.add_files), ("加入資料夾", self.add_folder), ("加入網址...", self.open_url),
                     ("移除選取", self.remove_sel), ("清空", lambda: self.lb.delete(0, "end"))]:
            ttk.Button(bar, text=t, command=c).pack(side="left", padx=4)
        lg = ttk.Frame(bar); lg.pack(side="right", padx=4)
        tk.Label(lg, text="■ 已有字幕(雙擊校對)", fg=MARK_DONE).pack(side="left")
        tk.Label(lg, text="■ 只有部分字幕", fg=MARK_PART).pack(side="left", padx=6)
        self.lb = tk.Listbox(f, height=4, selectmode="extended"); self.lb.pack(fill="both", expand=True, padx=4, pady=4)
        self.lb.bind("<Double-1>", lambda e: self.open_proof())
        if enable_drop(self.lb, self.add_paths):
            enable_drop(f, self.add_paths)
            f.configure(text="6. 檔案(可拖曳影音檔/資料夾加入,拖入 SRT 直接校對)")

        self.status = ttk.Label(body, text="", foreground="#0b5394"); self.status.pack(anchor="w", padx=10)
        bar = ttk.Frame(body); bar.pack(fill="x", **pad)
        self.btn_start = ttk.Button(bar, text="開始轉錄", command=self.start); self.btn_start.pack(side="left")
        self.btn_stop = ttk.Button(bar, text="停止", command=self.stop, state="disabled"); self.btn_stop.pack(side="left", padx=6)
        self.btn_pause = ttk.Button(bar, text="暫停", command=self.toggle_pause, state="disabled"); self.btn_pause.pack(side="left")
        Tip(self.btn_pause, "• 轉錄:目前這一段辨識完就停住\n• AI 後製:目前這一批回應後停住\n再按一次「繼續」接著做")
        self.time_lbl = ttk.Label(bar, text="", foreground="#666"); self.time_lbl.pack(side="left", padx=8)
        self.btn_proof = ttk.Button(bar, text="校對字幕...", command=self.open_proof)
        self.btn_proof.pack(side="right")
        ttk.Button(bar, text="搜尋字幕...", command=self.open_search).pack(side="right", padx=4)
        if enable_drop(self.btn_proof, self.proof_drop):
            Tip(self.btn_proof, "• 先在清單選取檔案再按,直接開啟它的字幕\n"
                                "• 沒選取時開啟對話框選擇 SRT\n"
                                "• 也可以把 SRT 或影音檔拖到這個按鈕上")
        self.pb = ttk.Progressbar(bar, maximum=1.0); self.pb.pack(side="left", fill="x", expand=True, padx=8)
        self.log = tk.Text(body, height=6, state="disabled"); self.log.pack(fill="both", expand=True, **pad)

    def set_busy(self, on):
        if on and not self.busy:
            self.pb.configure(mode="indeterminate"); self.pb.start(15); self.busy = True
        elif not on and self.busy:
            self.pb.stop(); self.pb.configure(mode="determinate"); self.pb["value"] = 0; self.busy = False

    def apply_preset(self):
        p = PRESETS.get(self.preset.get())
        if not p: return
        self.beam.set(p["beam"]); self.vad.set(p["vad"]); self.cond.set(p["cond"])
        self.tfall.set(p["tfall"]); self.word.set(p["word"])

    def toggle(self):
        dis = self.auto.get()
        for w in self.adv:
            if isinstance(w, ttk.Combobox):
                w.configure(state="disabled" if dis else "readonly")
            else:
                w.configure(state="disabled" if dis else "normal")

    def pick_out(self):
        d = filedialog.askdirectory()
        if d: self.outdir.delete(0, "end"); self.outdir.insert(0, d)
        self.refresh_marks()

    def add_files(self):
        fs = filedialog.askopenfilenames(filetypes=[("音訊/影片", " ".join("*" + e for e in MEDIA_EXT)), ("全部", "*.*")])
        for x in fs: self.lb.insert("end", x)
        self.refresh_marks()

    def add_folder(self):
        d = filedialog.askdirectory()
        if not d: return
        for root, _, files in os.walk(d):
            for fn in sorted(files):
                if fn.lower().endswith(MEDIA_EXT):
                    self.lb.insert("end", os.path.join(root, fn))
        self.refresh_marks()

    def add_paths(self, paths):
        # 拖曳加入:資料夾遞迴找影音檔,已在清單中的略過;SRT 直接開啟校對
        have = set(os.path.normcase(x) for x in self.lb.get(0, "end"))
        found, srts, skipped = [], [], 0
        for p in paths:
            if os.path.isdir(p):
                for root, _, files in os.walk(p):
                    found += [os.path.join(root, fn) for fn in sorted(files) if fn.lower().endswith(MEDIA_EXT)]
            elif p.lower().endswith(MEDIA_EXT):
                found.append(p)
            elif p.lower().endswith(".srt"):
                srts.append(p)
            else:
                skipped += 1
        added = 0
        for x in found:
            if os.path.normcase(x) not in have:
                self.lb.insert("end", x); have.add(os.path.normcase(x)); added += 1
        if found or skipped:
            self.logp(f"拖曳加入 {added} 個檔案" + (f",略過 {skipped} 個非影音檔" if skipped else "")
                      + (f",{len(found) - added} 個已在清單中" if len(found) > added else ""))
        self.refresh_marks()
        for s in srts[:5]:  # 一次最多開 5 個校對視窗
            ProofWindow(self, s)
        if len(srts) > 5:
            self.logp(f"一次最多開啟 5 個字幕,其餘 {len(srts) - 5} 個未開啟")

    # ---------- 字幕對應 ----------
    def _bases(self):
        files = list(dict.fromkeys(self.lb.get(0, "end")))
        bases, _ = assign_bases(files, self.outdir.get().strip())
        return {os.path.normcase(f): b for f, b in zip(files, bases)}

    def srt_for(self, media, bases=None):
        """影音檔 → 對應的字幕檔;先找正式 SRT,沒有再找 .partial.srt,都沒有回傳 None"""
        if bases is None: bases = self._bases()
        out, name = self.outdir.get().strip(), os.path.basename(media)
        cands = [bases[os.path.normcase(media)]] if os.path.normcase(media) in bases else []
        for d in ([out] if out else []) + [os.path.dirname(media)]:
            cands += [os.path.join(d, os.path.splitext(name)[0]), os.path.join(d, name)]
        for ext in (".srt", ".partial.srt"):
            for b in cands:
                if os.path.exists(b + ext): return b + ext
        return None

    def refresh_marks(self):
        # 依字幕是否存在幫清單上色
        bases = self._bases()
        for i, p in enumerate(self.lb.get(0, "end")):
            s = self.srt_for(p, bases)
            self.lb.itemconfig(i, foreground=MARK_PART if s and s.endswith(".partial.srt") else MARK_DONE if s else "")

    def proof_neighbor(self, media, d):
        """校對視窗換檔:從清單中 media 的位置往 d 方向找下一個有字幕的檔案"""
        files = list(self.lb.get(0, "end"))
        keys = [os.path.normcase(f) for f in files]
        if not media or os.path.normcase(media) not in keys: return None, 0, len(files)
        i = keys.index(os.path.normcase(media)) + d
        bases = self._bases()
        while 0 <= i < len(files):
            s = self.srt_for(files[i], bases)
            if s: return (files[i], s), i + 1, len(files)
            i += d
        return None, 0, len(files)

    def media_of_srt(self, srt):
        # 反查:這個字幕屬於清單中的哪個影音檔(用於校對視窗的上一個/下一個)
        bases = self._bases()
        for f in self.lb.get(0, "end"):
            s = self.srt_for(f, bases)
            if s and os.path.normcase(s) == os.path.normcase(srt): return f
        return None

    def proof_drop(self, paths):
        for p in paths[:5]:
            if p.lower().endswith(".srt"):
                ProofWindow(self, p)
            elif p.lower().endswith(MEDIA_EXT):
                s = self.srt_for(p)
                if s: ProofWindow(self, s, media=p)
                else: messagebox.showinfo("提示", f"找不到 {os.path.basename(p)} 的字幕,請先轉錄")
            else:
                self.logp(f"校對只接受 SRT 或影音檔: {os.path.basename(p)}")

    def remove_sel(self):
        for i in reversed(self.lb.curselection()): self.lb.delete(i)
        self.refresh_marks()  # 刪除後檔名衝突規則可能改變

    def logp(self, s):
        self.log.configure(state="normal"); self.log.insert("end", s + "\n")
        self.log.see("end"); self.log.configure(state="disabled")

    def save_settings(self):
        try:
            # 模型 / 語言 / 任務改存名稱,清單順序調整也不會對應錯誤
            s = dict(auto=self.auto.get(), lang_code=LANGS[self.lang.current()][1] or "auto",
                     task_name="translate" if self.task.current() == 1 else "transcribe",
                     preset=self.preset.get(), dev=self.dev.get(), ctype=self.ctype.get(),
                     beam=self.beam.get(), batch=self.batch.get(), vad=self.vad.get(),
                     cond=self.cond.get(), tfall=self.tfall.get(), word=self.word.get(),
                     trad=self.trad.get(), dedupe=self.dedupe.get(), garbage=self.blacklist.get(),
                     low_prio=self.low_prio.get(),
                     skip=self.skip.get(), prompt=self.prompt.get(), outdir=self.outdir.get(),
                     fmt={k: v.get() for k, v in self.fmt.items()},
                     model_name=self.model_names[self.model_cb.current()],
                     dict_name=self.dict_cb.get(), reseg=self.reseg.get(), reseg_w=self.reseg_w.get(),
                     reseg_dur=self.reseg_dur.get(), reseg_two=self.reseg_two.get(),
                     proof_vol=self.proof_vol, proof_norm=self.proof_norm,
                     use_subs=self.use_subs.get(), use_auto_subs=self.use_auto_subs.get(),
                     dl=self.dl_set, search_dirs=self.search_dirs, reasr_model=self.reasr_model,
                     sep=self.sep_mode(), level=self.level.get(), ai=self.ai_store(),
                     custom_models=self.custom_models, haas_mode=self.haas_mode.get(),
                     update=dict(self.update_set, last_version=APP_VERSION))
            os.makedirs(APP_DIR, exist_ok=True)
            json.dump(s, open(SETTINGS_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except Exception:
            pass

    def load_settings(self):
        try:
            s = json.load(open(SETTINGS_PATH, encoding="utf-8"))
        except Exception:
            return
        # 每個項目個別套用,缺少或錯誤的項目略過,不影響其他設定
        def put(key, fn):
            if key in s:
                try: fn(s[key])
                except Exception: pass
        codes = [l[1] or "auto" for l in LANGS]
        put("auto", self.auto.set)
        put("lang_code", lambda v: self.lang.current(codes.index(v)))
        put("task_name", lambda v: self.task.current(1 if v == "translate" else 0))
        if "lang_code" not in s: put("lang", self.lang.current)   # 舊版設定(索引)
        if "task_name" not in s: put("task", self.task.current)
        put("preset", lambda v: self.preset.set(v) if v in PRESETS else None)
        put("dev", self.dev.set); put("ctype", self.ctype.set)
        put("beam", self.beam.set); put("batch", self.batch.set)
        for k in ("vad", "cond", "tfall", "word", "trad", "dedupe", "skip"):
            put(k, getattr(self, k).set)
        put("garbage", self.blacklist.set); put("low_prio", self.low_prio.set)
        put("prompt", lambda v: self.prompt.insert(0, v))
        put("outdir", lambda v: self.outdir.insert(0, v))
        put("fmt", lambda d: [self.fmt[k].set(v) for k, v in d.items() if k in self.fmt])
        put("model_name", lambda v: self.model_cb.current(self.model_names.index(v)))
        put("haas_mode", lambda v: self.haas_mode.set(bool(v)))
        put("dict_name", lambda v: self.dict_cb.set(v) if v in self.dict_cb["values"] else None)
        put("reseg", self.reseg.set); put("reseg_two", self.reseg_two.set)
        put("reseg_w", self.reseg_w.set); put("reseg_dur", self.reseg_dur.set)
        put("proof_vol", lambda v: setattr(self, "proof_vol", min(max(int(v), 0), 400)))
        put("proof_norm", lambda v: setattr(self, "proof_norm", bool(v)))
        put("use_subs", self.use_subs.set); put("use_auto_subs", self.use_auto_subs.set)
        put("dl", lambda v: self.dl_set.update(v) if isinstance(v, dict) else None)
        put("search_dirs", lambda v: setattr(self, "search_dirs", [x for x in v if isinstance(x, str)]))
        put("reasr_model", lambda v: setattr(self, "reasr_model", v if v in self.model_names else ""))
        put("sep", lambda v: self.sep.current([m[1] for m in SEP_MODES].index(v)))
        put("level", self.level.set)
        put("update", lambda v: self.update_set.update({k: x for k, x in v.items() if k in self.update_set}) if isinstance(v, dict) else None)
        put("ai", lambda v: self.ai_set.update({k: x for k, x in v.items() if k in AI_DEFAULTS}) if isinstance(v, dict) else None)
        self.ai_fix_cb.current([y for _, y in FIX_MODES].index(self.ai_set["fix"]) if self.ai_set["fix"] in [y for _, y in FIX_MODES] else 0)
        self.ai_tr.set(bool(self.ai_set["tr"])); self.ai_sum.set(bool(self.ai_set["summary"]))
        cv = [y for _, y in COLLAB_ITEMS]
        self.collab_cb.current(cv.index(self.ai_set.get("collab")) if self.ai_set.get("collab") in cv else 0)
        self.spk_bi.set(bool(self.ai_set.get("spk_bi", True))); SPK_BI["on"] = self.spk_bi.get()
        self.refresh_ai()
        if "model_name" not in s: put("model", self.model_cb.current)
        self.refresh_ext()

    # ---------- 修正字典 ----------
    NO_DICT = "(不使用)"

    def refresh_dicts(self):
        os.makedirs(DICT_DIR, exist_ok=True)
        names = sorted(os.path.splitext(f)[0] for f in os.listdir(DICT_DIR) if f.lower().endswith(".txt"))
        cur = self.dict_cb.get()
        self.dict_cb["values"] = [self.NO_DICT] + names
        self.dict_cb.set(cur if cur in names else self.NO_DICT)

    def cur_dict_path(self):
        n = self.dict_cb.get()
        if not n or n == self.NO_DICT: return None
        p = os.path.join(DICT_DIR, n + ".txt")
        return p if os.path.exists(p) else None

    def new_dict(self, parent=None):
        name = simpledialog.askstring("新增字典", "字典名稱(例如頻道或主播名稱):", parent=parent or self)
        if not name: return None
        name = re.sub(r'[\\/:*?"<>|]', "_", name.strip())
        p = os.path.join(DICT_DIR, name + ".txt")
        os.makedirs(DICT_DIR, exist_ok=True)
        if not os.path.exists(p):
            open(p, "w", encoding="utf-8").write(DICT_TEMPLATE)
        self.refresh_dicts(); self.dict_cb.set(name)
        if parent is None: self.edit_dict()
        return p

    def edit_dict(self):
        p = self.cur_dict_path()
        if not p: return messagebox.showinfo("提示", "請先選擇或新增字典")
        if self.dict_editor and self.dict_editor.winfo_exists():
            self.dict_editor.switch(os.path.splitext(os.path.basename(p))[0])
            self.dict_editor.lift(); self.dict_editor.focus_force()
        else:
            self.dict_editor = DictEditor(self, p)

    def open_outdir(self):
        d = self.outdir.get().strip()
        if not d:
            sel = self.lb.curselection()
            if not self.lb.size(): return messagebox.showinfo("提示", "輸出資料夾留空時會跟原檔放在一起,請先加入檔案")
            d = os.path.dirname(self.lb.get(sel[0] if sel else 0))
        elif not os.path.isdir(d):
            if not messagebox.askyesno("開啟輸出資料夾", f"資料夾還不存在,要建立嗎?\n{d}"): return
            try: os.makedirs(d, exist_ok=True)
            except OSError as e: return messagebox.showerror("錯誤", f"無法建立資料夾:{e}")
        if os.path.isdir(d) and os.name == "nt": os.startfile(d)

    def open_dict_dir(self):
        os.makedirs(DICT_DIR, exist_ok=True)
        os.startfile(DICT_DIR)

    def reapply_dict(self):
        p = self.cur_dict_path()
        if not p: return messagebox.showinfo("提示", "請先選擇字典")
        fs = filedialog.askopenfilenames(title="選擇要套用字典的字幕檔",
                                         filetypes=[("字幕/文字", "*.srt *.vtt *.txt *.json"), ("全部", "*.*")])
        if not fs: return
        rules, _, errs = load_dict(p)
        for x in errs: self.logp(f"字典規則略過: {x}")
        self.batch_backup(f"套用字典 {len(fs)} 個檔案", fs)
        total = 0
        for f in fs:
            try:
                n = fix_file(f, rules); total += n
                self.logp(f"套用字典 {os.path.basename(f)}:修改 {n} 段")
            except Exception as e:
                self.logp(f"套用字典 {os.path.basename(f)} 失敗: {e}")
        messagebox.showinfo("完成", f"共修改 {total} 段\n需要還原時可按「復原上次批次操作」")

    # ---------- 批次操作的復原 ----------
    def batch_backup(self, label, paths):
        """批次修改前把會被改到的檔案複製到暫存區,最多保留最近 10 次"""
        self.batch_seq = getattr(self, "batch_seq", 0) + 1
        d = os.path.join(UNDO_DIR, str(self.batch_seq))
        os.makedirs(d, exist_ok=True)
        items = []
        for i, p in enumerate(dict.fromkeys(paths)):
            b = os.path.join(d, str(i))
            if os.path.exists(p): shutil.copy2(p, b); items.append((p, b))
            else: items.append((p, None))  # 原本不存在,復原時刪除
        self.batch_stack.append((label, d, items))
        while len(self.batch_stack) > 10:
            shutil.rmtree(self.batch_stack.pop(0)[1], ignore_errors=True)
        self.btn_batch_undo.config(state="normal")

    def batch_undo(self):
        if not self.batch_stack: return
        label, d, items = self.batch_stack[-1]
        if not messagebox.askyesno("復原批次操作", f"復原「{label}」?\n共 {len(items)} 個檔案會還原成操作前的內容。"):
            return
        self.batch_stack.pop()
        for p, b in items:
            try:
                if b: shutil.copy2(b, p)
                elif os.path.exists(p): os.remove(p)
            except Exception as e:
                self.logp(f"還原 {os.path.basename(p)} 失敗: {e}")
        shutil.rmtree(d, ignore_errors=True)
        self.logp(f"已復原「{label}」({len(items)} 個檔案)")
        self.btn_batch_undo.config(state="normal" if self.batch_stack else "disabled")
        self.refresh_marks()

    # ---------- 斷句 ----------
    def reseg_opts(self):
        def num(w, d, lo, hi):
            try: return min(max(float(w.get()), lo), hi)
            except ValueError: return d
        return dict(reseg_w=int(num(self.reseg_w, 20, 4, 200)), reseg_dur=num(self.reseg_dur, 7.0, 1, 60),
                    reseg_two=self.reseg_two.get())

    def reseg_existing(self, files=None):
        if files is None:
            first = self.lb.get(0) if self.lb.size() else ""
            files = filedialog.askopenfilenames(title="選擇要重新斷句的字幕", filetypes=[("SRT 字幕", "*.srt")],
                                                initialdir=self.outdir.get().strip() or (os.path.dirname(first) if first else None))
        if not files: return
        o = self.reseg_opts()
        self.batch_backup(f"重新斷句 {len(files)} 個字幕", [x for f in files for x in sub_family(f)])
        for f in files:
            try:
                a, b, exact = reseg_file(f, o["reseg_w"], o["reseg_dur"], o["reseg_two"])
                self.logp(f"重新斷句 {os.path.basename(f)}:{a} → {b} 段"
                          + ("(使用逐字時間)" if exact else "(無逐字時間,依字數估算時間)"))
            except Exception as e:
                self.logp(f"重新斷句 {os.path.basename(f)} 失敗: {e}")
        self.logp("同名的 TXT/VTT/JSON 已一併更新;需要還原時可按「復原上次批次操作」")

    def open_proof(self):
        # 清單有選取 → 直接開啟該檔的字幕;沒選取 → 對話框(預設位置為輸出資料夾或清單第一個檔案的資料夾)
        sel = self.lb.curselection()
        if sel:
            media = self.lb.get(sel[0])
            s = self.srt_for(media)
            if s: return ProofWindow(self, s, media=media)
            if not messagebox.askyesno("找不到字幕", f"{os.path.basename(media)} 還沒有字幕,要手動選擇 SRT 嗎?"):
                return
        first = self.lb.get(0) if self.lb.size() else ""
        init = self.outdir.get().strip() or (os.path.dirname(first) if first else None)
        f = filedialog.askopenfilename(title="選擇要校對的字幕", filetypes=[("SRT 字幕", "*.srt")], initialdir=init)
        if f and f.lower().endswith(SIDE_SRT) and main_srt(f) != f and messagebox.askyesno(
                "校對字幕", "這是雙語或標註說話者的字幕。\n要改開原字幕嗎?(建議:在這裡改文字與說話者,雙語字幕可以用「更新雙語字幕」跟著更新)\n\n選「否」照樣開這個檔案,例如只想改譯文。"):
            f = main_srt(f)
        if f: ProofWindow(self, f)

    def on_close(self):
        self.save_settings()
        if self.proc and self.proc.poll() is None:
            kill_tree(self.proc)
        self.ai_cancel.set(); LLAMA.stop()  # 本程式啟動的 llama-server 一起關閉
        shutil.rmtree(UNDO_DIR, ignore_errors=True)
        self.destroy()

    def env_ok(self):
        if not os.path.exists(VENV_PY): return False
        try:
            r = subprocess.run([VENV_PY, "-c", "import faster_whisper"], capture_output=True,
                               timeout=60, env=clean_env(), creationflags=NOWIN)
            return r.returncode == 0
        except Exception:
            return False

    def refresh_env(self):
        ok = self.env_ok()
        self.env_lbl.config(text="環境:已安裝 OK" if ok else "環境:尚未安裝,請按右側按鈕")
        return ok

    def run_stream(self, cmd):
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             encoding="utf-8", errors="replace", env=clean_env(), creationflags=NOWIN)
        for line in p.stdout: self.q.put(("log", line.rstrip()))
        return p.wait()

    def install(self):
        py = find_python()
        if py:
            self.btn_install.config(state="disabled")
            threading.Thread(target=self._install, args=(py,), daemon=True).start()
            return
        if messagebox.askyesno("需要 Python",
                               "找不到 Python 3.9 以上版本(建立執行環境需要)。\n\n"
                               "是否使用 winget 自動安裝 Python 3.12?\n"
                               "(可能會跳出系統授權視窗)\n\n"
                               "選「否」會開啟 python.org 下載頁,安裝時請勾選 Add python.exe to PATH。"):
            self.btn_install.config(state="disabled")
            threading.Thread(target=self._winget_install, daemon=True).start()
        else:
            webbrowser.open("https://www.python.org/downloads/")

    def _winget_install(self):
        self.q.put(("log", "使用 winget 安裝 Python 3.12,請稍候..."))
        try:
            self.run_stream(["winget", "install", "-e", "--id", "Python.Python.3.12",
                             "--scope", "user",
                             "--accept-package-agreements", "--accept-source-agreements"])
        except FileNotFoundError:
            self.q.put(("log", "找不到 winget,請手動安裝 Python: https://www.python.org/downloads/"))
            self.q.put(("envdone", None)); return
        py = find_python()
        if not py:
            self.q.put(("log", "安裝後仍找不到 Python,請手動安裝或重新開啟本程式"))
            self.q.put(("envdone", None)); return
        self._install(py)

    def _install(self, py):
        try:
            os.makedirs(APP_DIR, exist_ok=True)
            if not os.path.exists(VENV_PY):
                self.q.put(("log", f"使用 {py} 建立虛擬環境..."))
                if self.run_stream([py, "-m", "venv", VENV_DIR]) != 0:
                    raise RuntimeError("建立 venv 失敗(請確認 Python 安裝時有包含 pip / venv)")
            pip = [VENV_PY, "-m", "pip", "install", "--upgrade"]
            self.run_stream(pip + ["pip"])
            self.q.put(("log", "安裝 faster-whisper(固定 PyAV 版本以避免相容問題)..."))
            if self.run_stream(pip + ["faster-whisper", "av>=14,<16"]) != 0:
                raise RuntimeError("faster-whisper 安裝失敗")
            self.q.put(("log", "安裝 OpenCC(簡轉繁)..."))
            if self.run_stream(pip + ["opencc-python-reimplemented"]) != 0:
                self.q.put(("log", "警告:OpenCC 安裝失敗,繁體轉換將停用"))
            self.q.put(("log", "安裝 yt-dlp(輸入網址直接轉錄用)..."))
            if self.run_stream(pip + ["yt-dlp[default]"]) != 0:  # [default]:含 YouTube 解簽章用的 yt-dlp-ejs
                self.q.put(("log", "警告:yt-dlp 安裝失敗,「加入網址」會改用系統 PATH 上的 yt-dlp"))
            if self.hw["gpu"]:
                self.q.put(("log", "偵測到 NVIDIA,安裝 CUDA 12 的 cuBLAS / cuDNN DLL(約 1GB,請耐心等候)..."))
                if self.run_stream(pip + ["nvidia-cublas-cu12", "nvidia-cudnn-cu12"]) != 0:
                    raise RuntimeError("NVIDIA DLL 安裝失敗")
                try:
                    if float(self.hw["cuda_ver"] or 12) < 12:
                        self.q.put(("log", "警告:驅動支援的 CUDA 版本低於 12,請更新 NVIDIA 驅動"))
                except ValueError:
                    pass
            open(WORKER_PATH, "w", encoding="utf-8").write(WORKER_CODE)
            self.run_stream([VENV_PY, "-c",
                             "import ctranslate2;print('CUDA devices:', ctranslate2.get_cuda_device_count())"])
            self.q.put(("log", "安裝完成"))
        except Exception as e:
            self.q.put(("log", f"安裝失敗: {e}"))
        self.q.put(("envdone", None))

    # ---------- 更新 ----------
    def startup_update(self):
        u = self.update_set
        last = u.get("last_version")
        if last and newer(APP_VERSION, last):  # 剛更新:顯示這次的更新內容
            u["last_version"] = APP_VERSION; self.save_settings()
            UpdateWindow(self, since=last)
        elif not last:
            u["last_version"] = APP_VERSION
        if not u.get("auto", True) or time.time() - (u.get("last_check") or 0) < 86400: return
        u["last_check"] = time.time()

        def work():
            try: rel = latest_release(u.get("repo") or UPDATE_REPO, 10)
            except Exception: return  # 啟動時的檢查失敗不打擾使用者
            if newer(rel["tag"], APP_VERSION) and rel["tag"] != u.get("skip"):
                self.after(0, self.notify_update, rel)
        threading.Thread(target=work, daemon=True).start()

    def notify_update(self, rel):
        self.btn_upd.config(text=f"有新版本 {rel['tag']}!")
        self.logp(f"有新版本 {rel['tag']},按上方「有新版本」查看更新內容與更新")
        self.btn_upd.config(command=lambda: UpdateWindow(self, rel=rel))

    # ---------- AI 後製 ----------
    def ai_store(self):
        # 主視窗的勾選狀態寫回 AI 設定(一起存進 settings.json)
        self.ai_set.update(fix=FIX_MODES[max(self.ai_fix_cb.current(), 0)][1], tr=self.ai_tr.get(), summary=self.ai_sum.get(),
                           collab=COLLAB_ITEMS[max(self.collab_cb.current(), 0)][1], spk_bi=self.spk_bi.get())
        SPK_BI["on"] = self.spk_bi.get()
        return self.ai_set

    def dict_check(self, files, parent=None):
        """修正字典看起來是別人的 → 開始前先問;回傳要不要繼續(選「改成不使用」時會切換字典)"""
        w = dict_owner_warn(self.cur_dict_path(), list(files))
        if not w: return True
        r = messagebox.askyesnocancel("修正字典可能選錯了", w + "\n\n「是」這次改成不使用字典\n「否」照樣使用\n「取消」先不要開始,回去選字典", parent=parent or self)
        if r is None: return False
        if r: self.dict_cb.set(self.dict_cb["values"][0]); self.save_settings()
        return True

    def host_check(self, srts, parent, then, media=None):
        """單人直播還不確定主播是誰:先開確認視窗,確認或跳過後才接著做 then;回傳 True = 不用問,直接開始"""
        media = media or self.media_of_srt(srts[0]) or find_media(srts[0])
        if collab_info(srts, self.ai_set, media)["on"]: return True
        if any(chan_hit(ch, file_chan(srts[0], {})) for ch in term_channels(load_terms(self.cur_dict_path())) if ch.get("name")): return True
        if not host_member(srts, media)[2]: return True
        HostDialog(parent, self, srts, media, then)
        return False

    def member_check(self, srts, parent, open_, mode=None):
        """多人連動的名單還沒確認:先問要不要確認(未確認的名字不會寫進摘要);回傳 False = 先不要開始"""
        col = collab_info(srts, self.ai_set, self.media_of_srt(srts[0]) or find_media(srts[0]), mode)
        if not col["on"] or col["ok"]: return True
        names, cut = [m["name"] for m in col["members"]], cut_names(srts)
        w = "這場看起來是多人連動,成員名單還沒確認:\n\n" + ("\n".join(
            f"• {n}" + ("(看起來不是人名)" if odd_name(n) else "(標題被截斷,可能不完整)" if n in cut else "") for n in names) or "(標題裡找不到名字)")
        r = messagebox.askyesnocancel("先確認成員", w + "\n\n「是」先確認名單(建議,只要做一次)\n「否」直接開始,只使用成員表裡已經有的名字\n「取消」先不要開始", parent=parent)
        if r: open_()
        return r is False

    def rename_in_summary(self, srt):
        """成員改名後,這個字幕已經整理好的摘要直接換名字;回傳有沒有改"""
        p = sub_base(srt) + ".summary.json"
        w = next((w for w in self.winfo_children() if isinstance(w, SummaryWindow) and w.winfo_exists() and w.base == sub_base(srt)), None)
        r = w.r if w and w.r else load_json(p, {})
        if not r or not rename_summary(r): return False
        try: save_summary(srt, r, load_names(srt), src=self.media_of_srt(srt) or find_media(srt))
        except OSError: return False
        if w and not w.busy: w.show()
        return True

    def pick_main(self, p, parent=None):
        """選到雙語 / 標註字幕:改用原字幕;沒有原字幕時問要不要取出原文另存。回傳要用的字幕(取消 = 空白)"""
        m = main_srt(p)
        if m != p or not p.lower().endswith(SIDE_SRT): return m
        n = os.path.basename(p)
        if not messagebox.askyesno("找不到原字幕", f"「{n}」是雙語或標註說話者的字幕,旁邊沒有原字幕。\n\n要取出裡面的原文,另存成原字幕(.srt)再整理嗎?", parent=parent or self): return ""
        return srt_from_bi(p)

    def ai_tasks(self):
        a = self.ai_store()
        return dict(fix=a["fix"], tr=a["tr"], summary=a["summary"])

    def refresh_ai(self):
        a = self.ai_set
        eng = {"google": "Google 翻譯", "deepl": "DeepL"}.get(a.get("tr_engine"), "AI")
        tl = dict((y, x) for x, y in AI_TL).get(a.get("tl"), a.get("tl"))
        self.ai_lbl_text = f"AI 來源:{AI(a).label()}|翻譯:{eng} → {tl}"
        self.ai_lbl_tip.text = f"AI 來源:{AI(a).label()}\n翻譯:{eng} → {tl}"
        try: self.fit_ai_lbl()
        except tk.TclError: pass

    def fit_ai_lbl(self):
        # 放不下時縮短模型名稱的中間,後面的翻譯引擎與語言保留
        a, _, b = self.ai_lbl_text.partition("|")
        w, f, t = self.ai_lbl.winfo_width() - px(8), tkfont.nametofont("TkDefaultFont"), self.ai_lbl_text
        n = len(a)
        while n > 8 and f.measure(t) > w:
            n -= 1; t = a[:n].rstrip() + "\u2026|" + b
        self.ai_lbl.config(text=t)

    def ai_existing(self):
        first = self.lb.get(0) if self.lb.size() else ""
        fs = filedialog.askopenfilenames(title="選擇要做 AI 後製的字幕", filetypes=[("SRT 字幕", "*.srt")],
                                         initialdir=self.outdir.get().strip() or (os.path.dirname(first) if first else None))
        fs = [self.pick_main(f) for f in fs if not f.lower().endswith((".orig.srt", ".partial.srt"))]
        fs = list(dict.fromkeys(f for f in fs if f))
        if fs: AiRunDialog(self, fs)

    def open_summary(self):
        sel = self.lb.curselection()
        s = self.srt_for(self.lb.get(sel[0])) if sel else None
        if not s:
            first = self.lb.get(0) if self.lb.size() else ""
            s = filedialog.askopenfilename(title="選擇要整理的字幕", filetypes=[("SRT 字幕", "*.srt")],
                                           initialdir=self.outdir.get().strip() or (os.path.dirname(first) if first else None))
        m = self.pick_main(s) if s else ""
        if m:
            w = SummaryWindow(self, m)
            if m != s: w.merge_lbl.config(text="已改用原字幕(含說話者標註)")

    def run_ai_job(self, srts, tasks, label):
        """srts:字幕清單(全部做 tasks),或 [(字幕, tasks), ...](「繼續未完成」每個字幕的項目可能不同)"""
        if self.ai_thread and self.ai_thread.is_alive():
            return messagebox.showinfo("提示", "AI 後製正在進行中,請等目前的工作結束")
        jobs = [(x, tasks) if isinstance(x, str) else tuple(x) for x in srts]
        if self.ai_idle_id: self.after_cancel(self.ai_idle_id); self.ai_idle_id = None
        self.ai_cancel = threading.Event()
        c, dp, cancel, pause = dict(self.ai_set), self.cur_dict_path(), self.ai_cancel, self.ai_pause
        self.btn_start.config(state="disabled"); self.btn_stop.config(state="normal"); self.btn_pause.config(state="normal")
        self.btn_resume.config(state="disabled")
        self.logp(f"=== {label}:{len(jobs)} 個字幕 ===")
        self.ai_t0 = time.time()

        def work():
            st = {k: [0, 0] for k in TASK_NAME}  # 各項 [成功, 失敗]
            left = []  # 沒做完的:(字幕, 還要做的項目)
            for k, (srt, tk_) in enumerate(jobs, 1):
                want = [x for x in TASK_NAME if (tk_.get(x, "off") != "off" if x == "fix" else tk_.get(x))]
                if cancel.is_set():
                    left.append((srt, tk_)); continue
                self.q.put(("status", dict(text=f"AI 後製 [{k}/{len(jobs)}] {os.path.basename(srt)}", busy=True)))
                self.q.put(("log", f"[{k}/{len(jobs)}] {os.path.basename(srt)}"))
                t_file = time.time()
                try:
                    errs = run_ai_tasks(srt, c, tk_, dp, log=lambda t: self.q.put(("log", t)), cancel=cancel, pause=pause)["errors"]
                except Exception as e:
                    self.q.put(("log", f"  失敗:{e}")); errs = {x: str(e) for x in want}
                if len(jobs) > 1: self.q.put(("log", f"  這個字幕用了 {fmt_dur(time.time() - t_file)}"))
                for x in want:
                    if x in errs:
                        if errs[x] != "已停止": st[x][1] += 1
                    else: st[x][0] += 1
                if errs:  # 只留下沒成功的項目(校正已完成就不用再做)
                    left.append((srt, dict(tk_, fix=tk_.get("fix", "off") if "fix" in errs else "off",
                                           tr="tr" in errs, summary="summary" in errs)))
            # 更新「繼續未完成」清單:這次處理過的字幕換成最新狀態
            done = {os.path.normcase(s) for s, _ in jobs}
            items = [x for x in load_pending() if os.path.normcase(x["srt"]) not in done] + \
                    [dict(srt=s, tasks=t) for s, t in left]
            try: save_pending(items)
            except OSError: pass
            self.q.put(("aidone", dict(stats=st, stopped=cancel.is_set(), left=len(left), pending=len(items),
                                      elapsed=time.time() - self.ai_t0, srts=[s for s, _ in jobs])))
        self.ai_thread = threading.Thread(target=work, daemon=True); self.ai_thread.start()

    def tick(self):
        """轉錄 / AI 後製進行中:顯示已執行多久(每秒更新)"""
        try:
            tr = self.proc is not None and self.proc.poll() is None
            ai = bool(self.ai_thread and self.ai_thread.is_alive())
            if tr and self.job_t0: t = f"轉錄已執行 {fmt_dur(time.time() - self.job_t0)}"
            elif ai and self.ai_t0: t = f"AI 後製已執行 {fmt_dur(time.time() - self.ai_t0)}"
            else: t = ""
            if self.paused and t: t += "(暫停中)"
            self.time_lbl.config(text=t)
        except tk.TclError:
            return
        self.after(1000, self.tick)

    def ai_resume(self):
        items = load_pending()
        if not items:
            self.btn_resume.config(state="disabled")
            return messagebox.showinfo("提示", "沒有未完成的 AI 後製")
        self.run_ai_job([(x["srt"], x["tasks"]) for x in items], None, "繼續未完成的 AI 後製")

    def refresh_resume(self):
        busy = self.ai_thread and self.ai_thread.is_alive()
        try: self.btn_resume.config(state="normal" if load_pending() and not busy else "disabled")
        except tk.TclError: pass

    def toggle_pause(self):
        if self.paused: return self.unpause("已繼續")
        tr = self.proc and self.proc.poll() is None
        self.paused = True
        if tr:
            try: open(WORKER_PAUSE_FLAG, "w").close()
            except OSError: pass
        self.ai_pause.set()
        self.btn_pause.config(text="繼續")
        self.logp("暫停:" + ("轉錄會在目前這一段辨識完後停住" if tr else "AI 後製會在目前這一批回應後停住") + ",按「繼續」接著做")
        self.status.config(text="已暫停")

    def unpause(self, msg=None):
        was = self.paused
        self.paused = False
        try: os.remove(WORKER_PAUSE_FLAG)
        except OSError: pass
        self.ai_pause.clear()
        try: self.btn_pause.config(text="暫停")
        except tk.TclError: pass
        if was and msg: self.logp(msg)

    def ai_idle(self, minutes=5):
        # 本程式啟動的 llama-server 閒置 5 分鐘後關閉,釋放顯示卡記憶體
        if self.ai_idle_id: self.after_cancel(self.ai_idle_id)
        def stop():
            self.ai_idle_id = None
            busy = (self.ai_thread and self.ai_thread.is_alive()) or any(
                getattr(w, "busy", False) or getattr(w, "ai_busy", False) for w in self.winfo_children())
            if busy: return self.ai_idle(minutes)
            if LLAMA.ours(): LLAMA.stop(); self.logp("本機 AI 閒置 5 分鐘,已關閉 llama-server")
        self.ai_idle_id = self.after(int(minutes * 60000), stop)

    def sep_mode(self):
        return SEP_MODES[max(self.sep.current(), 0)][1]

    def ext_device(self):
        """擴充引擎的裝置:自動模式交給引擎自己選(Vulkan / CUDA);手動選 CPU 時才強制 CPU"""
        return "cpu" if not self.auto.get() and self.dev.get() == "cpu" else "auto"

    def fill_models(self, keep=None):
        """模型選單 = 內建 MODELS + 線上清單 / 自訂模型新增的;keep = 要維持選取的模型"""
        ms = MODELS + EXTRA_MODELS
        self.model_names = [m[0] for m in ms]
        self.model_cb.config(values=[f"{n}{' ★推薦' if n == self.rec[0] else ''} — {d}(約 {v}GB VRAM)" for n, v, d in ms])
        self.model_cb.current(self.model_names.index(keep) if keep in self.model_names else self.model_names.index(self.rec[0]))

    def reload_models(self):
        cur = self.model_names[self.model_cb.current()] if self.model_cb.current() >= 0 else None
        self.model_cat = apply_catalog(self.custom_models)
        self.fill_models(cur); self.refresh_ext()
        return self.model_cat

    def check_models_bg(self, force=False, done=None):
        """背景檢查線上的辨識模型清單(一天一次);有變動就更新模型選單"""
        if not force and time.time() - (load_remote_models().get("checkedAt") or 0) < 86400:
            return done and done(None)
        before = json.dumps(self.model_cat["asr"], sort_keys=True)

        def work():
            r = fetch_remote_models()
            def fin():
                if not self.winfo_exists(): return
                cat = self.reload_models()
                if json.dumps(cat["asr"], sort_keys=True) != before:
                    self.logp(f"辨識模型清單已更新({cat['updated']},{'線上' if cat['source'] == 'remote' else '內建'})")
                if done: done(r)
            self.after(0, fin)
        threading.Thread(target=work, daemon=True).start()

    def refresh_ext(self):
        # 選到尚未安裝的擴充引擎、或開了人聲分離卻還沒安裝時,在模型下方提示
        try:
            model = self.model_names[self.model_cb.current()]
        except (tk.TclError, IndexError):
            return
        msg = []
        self.haas_cb.config(state="normal" if (SPEECH.get(model) or {}).get("modes") else "disabled")
        if model in EXT_MODELS and not ext_ready(model):
            msg.append(f"{model} 尚未安裝,請按上方「擴充元件...」")
        elif model in EXT_MODELS:
            if model in SPEECH and not ver_ge(speech_version(), SPEECH[model].get("min", "0")):
                fb = SPEECH[model].get("fallback")
                msg.append(f"speech.cpp {speech_version()} 太舊,{model} 需要 {SPEECH[model]['min']} 以上(「擴充元件...」更新)"
                           + (f";更新前暫用 {fb}" if fb else ""))
            msg.append(f"{model} 沒有逐字時間,斷句時依字數估算時間;不支援翻譯與提示詞")
        if self.sep_mode() != "off" and not sep_ready():
            msg.append("人聲分離尚未安裝")
        self.ext_lbl.config(text=";".join(msg))

    def open_components(self):
        if getattr(self, "comp_win", None) and self.comp_win.winfo_exists():
            self.comp_win.lift(); self.comp_win.focus_force()
        else:
            self.comp_win = ComponentWindow(self)

    def open_bench(self):
        if getattr(self, "bench_win", None) and self.bench_win.winfo_exists():
            return self.bench_win.lift()
        sel = self.lb.curselection()
        f = self.lb.get(sel[0]) if sel else (self.lb.get(0) if self.lb.size() else "")
        self.bench_win = BenchWindow(self, f)

    def asr_device(self):
        """重新辨識用的裝置與精度:沿用主視窗的設定(自動 = 依硬體建議)"""
        dev, ct = (self.rec[1], self.rec[2]) if self.auto.get() else (self.dev.get(), self.ctype.get())
        if dev == "cuda" and self.hw["vram"] < 6: ct = "int8_float16"
        if dev == "cpu" and ct in ("float16", "int8_float16"): ct = "int8"
        return dev, ct

    def open_url(self):
        UrlDialog(self)

    def open_search(self):
        if getattr(self, "search_win", None) and self.search_win.winfo_exists():
            self.search_win.lift(); self.search_win.focus_force()
        else:
            self.search_win = SearchWindow(self)

    def build_cfg(self, files):
        model = self.model_names[self.model_cb.current()]
        lang = LANGS[self.lang.current()][1]
        task = "translate" if self.task.current() == 1 else "transcribe"
        if self.auto.get():
            dev, ct, batch = self.rec[1], self.rec[2], self.rec[3]
            if dev == "cuda" and self.hw["vram"] < 6 and model in ("large-v3", "large-v2"):
                ct, batch = "int8_float16", 1
            p = PRESETS[DEFAULT_PRESET]
        else:
            dev, ct, batch = self.dev.get(), self.ctype.get(), int(self.batch.get())
            p = dict(beam=int(self.beam.get()), vad=self.vad.get(), cond=self.cond.get(),
                     tfall=self.tfall.get(), word=self.word.get())
        if dev == "cpu":
            batch = 1
            if ct in ("float16", "int8_float16"): ct = "int8"
        if model in EXT_MODELS:
            dev = self.ext_device()
        return dict(model=model, device=dev, compute_type=ct, batch_size=batch, language=lang,
                    task=task, beam_size=p["beam"], vad=p["vad"], word_ts=p["word"],
                    cond_prev=p["cond"], temperature=TEMPS if p["tfall"] else 0.0,
                    prompt=self.prompt.get().strip(), trad=self.trad.get(),
                    dedupe=self.dedupe.get(), blacklist=self.blacklist.get(), low_priority=self.low_prio.get(),
                    haas_mode="intended" if self.haas_mode.get() and (SPEECH.get(model) or {}).get("modes") else "",
                    suggest=True, suggest_path=SUGGEST_PATH,
                    skip_existing=self.skip.get(), files=files, dict_path=self.cur_dict_path(),
                    reseg=self.reseg.get(), use_subs=self.use_subs.get(), use_auto_subs=self.use_auto_subs.get(),
                    sep=self.sep_mode(), level=self.level.get(), **self.reseg_opts())

    def start(self):
        files = list(dict.fromkeys(self.lb.get(0, "end")))  # 去除重複加入的同一檔案
        if not files: return messagebox.showinfo("提示", "請先加入檔案")
        if not self.refresh_env(): return messagebox.showinfo("提示", "請先安裝環境")
        fm = [k for k, v in self.fmt.items() if v.get()]
        if not fm: return messagebox.showinfo("提示", "請至少選一種輸出格式")
        if not self.dict_check(files): return
        cfg = self.build_cfg(files)
        if cfg["model"] in EXT_MODELS:
            if not ext_ready(cfg["model"]):
                if messagebox.askyesno("提示", f"{cfg['model']} 是擴充引擎,尚未安裝。\n要開啟「擴充元件」安裝嗎?"):
                    self.open_components()
                return
            if cfg["task"] == "translate":
                return messagebox.showinfo("提示", f"{cfg['model']} 不支援翻譯,請改用 large-v3 / large-v2 / medium")
        if cfg["sep"] != "off" and not sep_ready():
            r = messagebox.askyesnocancel("人聲分離尚未安裝", "人聲分離還沒安裝。\n\n「是」開啟擴充元件安裝\n「否」這次不分離,直接轉錄")
            if r is None: return
            if r: return self.open_components()
            cfg["sep"] = "off"
        if cfg["task"] == "translate" and cfg["model"] in ({"large-v3-turbo"} | JA_ONLY):
            return messagebox.showinfo("提示", f"{cfg['model']} 不支援翻譯,請改用 large-v3 / large-v2 / medium")
        if cfg["model"] in JA_ONLY:
            # 日文專用模型:語言固定日文;選了其他語言時提醒
            if cfg["language"] not in (None, "ja"):
                return messagebox.showinfo("提示", f"{cfg['model']} 只能辨識日文,請把語言改成「日文」或「自動偵測」,或改用其他模型")
            if cfg["language"] is None:
                cfg["language"] = "ja"
                self.logp(f"{cfg['model']} 只能辨識日文,語言固定為日文")
        cfg.update(formats=fm, out_dir=self.outdir.get().strip(), model_dir=MODEL_DIR)
        cfg["bases"], renamed = assign_bases(files, cfg["out_dir"])
        for src, b in renamed:
            self.logp(f"檔名衝突:{os.path.basename(src)} 輸出改為 {os.path.basename(b)}.*")
        os.makedirs(MODEL_DIR, exist_ok=True)
        open(WORKER_PATH, "w", encoding="utf-8").write(WORKER_CODE)
        json.dump(cfg, open(CFG_PATH, "w", encoding="utf-8"), ensure_ascii=False)
        self.save_settings()
        self.logp("參數: " + json.dumps({k: v for k, v in cfg.items() if k not in ("files", "bases")}, ensure_ascii=False))
        self.btn_start.config(state="disabled"); self.btn_stop.config(state="normal"); self.btn_pause.config(state="normal")
        self.unpause()  # 清掉上次留下的暫停旗標
        self.job_files, self.job_t0, self.user_stopped = files, time.time(), False
        self.hf_warned = False
        self.set_busy(False); self.pb["value"] = 0
        self.status.config(text="啟動轉錄程序中...")
        self.proc = subprocess.Popen([VENV_PY, "-u", WORKER_PATH, CFG_PATH], stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                     errors="replace", env=dict(clean_env(), FW_PAUSE_FLAG=WORKER_PAUSE_FLAG),
                                     creationflags=NOWIN)
        threading.Thread(target=self.reader, daemon=True).start()

    def after_transcribe(self):
        # 轉錄結束後接著做 AI 後製(只處理這次新產生的字幕;按過停止就不做)
        t = self.ai_tasks()
        if self.user_stopped or (t["fix"] == "off" and not t["tr"] and not t["summary"]): return
        jobs = []
        for f in self.job_files:
            s = self.srt_for(f)
            if s and not s.endswith(".partial.srt") and os.path.getmtime(s) >= self.job_t0 - 1:
                jobs.append((s, dict(t, src=f)))  # 原始影音檔路徑:判斷頻道(頻道專用術語)用
        if jobs: self.run_ai_job(jobs, t, "轉錄後 AI 後製")

    def reader(self):
        for line in self.proc.stdout:
            line = line.rstrip()
            if "unauthenticated requests" in line:
                if not self.hf_warned:
                    self.hf_warned = True
                    self.q.put(("log", "(HuggingFace 提示未登入,屬正常現象,可忽略)"))
                continue
            try:
                d = json.loads(line)
                t = d.get("type")
                if t == "log": self.q.put(("log", d["msg"]))
                elif t == "progress": self.q.put(("pb", d))
                elif t in ("dl", "dlend", "done", "status", "filedone"): self.q.put((t, d))
            except Exception:
                if line: self.q.put(("log", line))
        self.proc.wait()
        self.q.put(("finished", self.proc.returncode))

    def stop(self):
        self.user_stopped = True
        self.ai_cancel.set()  # 先設停止,再解除暫停:暫停中的 AI 後製會直接結束
        self.unpause()
        if self.proc and self.proc.poll() is None:
            kill_tree(self.proc); self.logp("已停止")  # 連同擴充引擎的辨識服務一起結束
        if self.ai_thread and self.ai_thread.is_alive():
            self.logp("AI 後製停止中(等目前這一批回應)...")

    def poll(self):
        try:
            while True:
                k, v = self.q.get_nowait()
                if k == "log": self.logp(v)
                elif k == "status":
                    self.status.config(text=v["text"]); self.set_busy(v.get("busy", True))
                elif k == "pb":
                    self.set_busy(False)
                    self.pb["value"] = v["value"]
                    self.status.config(text=f"{v.get('name', '')} {v.get('label', '轉錄中')} {v['value']*100:.0f}%")
                elif k == "dl":
                    if v["cur"] <= 0:
                        self.set_busy(True)
                        self.status.config(text=f"已連線 HuggingFace,等待伺服器開始傳送資料,已等待 {v['elapsed']} 秒"
                                                "(首次下載前的停頓屬正常,並非當機)")
                    else:
                        self.set_busy(False)
                        if v["total"]:
                            self.pb["value"] = v["pct"]
                            self.status.config(text=f"下載模型 {v['pct']*100:.0f}%"
                                                    f"({v['cur']/1024**3:.2f} / {v['total']/1024**3:.2f} GB),"
                                                    f"速度約 {v['speed']:.1f} MB/s")
                        else:
                            self.status.config(text=f"下載模型中,已下載 {v['cur']/1024**3:.2f} GB,速度約 {v['speed']:.1f} MB/s")
                elif k == "dlend":
                    self.set_busy(False); self.status.config(text="模型下載完成")
                elif k == "done":
                    el = time.time() - self.job_t0 if self.job_t0 else 0
                    sp = f"(影片共 {fmt_dur(v['audio'])},約 {v['audio'] / el:.1f} 倍速)" if v.get("audio") and el > 1 else ""
                    self.logp(f"=== 完成:成功 {v['ok']},失敗 {v['fail']},略過 {v['skip']},共用了 {fmt_dur(el)}{sp} ===")
                    if v["ok"] or v["skip"]:
                        self.logp("在檔案清單雙擊綠色的檔案即可開啟校對")
                elif k == "filedone":
                    self.refresh_marks()
                elif k == "envdone":
                    self.btn_install.config(state="normal"); self.refresh_env()
                elif k == "finished":
                    self.set_busy(False)
                    self.btn_start.config(state="normal"); self.btn_stop.config(state="disabled")
                    try: os.remove(WORKER_PAUSE_FLAG)  # 轉錄程序已結束;暫停狀態留給接著的 AI 後製
                    except OSError: pass
                    if not (self.ai_thread and self.ai_thread.is_alive()): self.btn_pause.config(state="disabled")
                    self.status.config(text="")
                    self.refresh_marks()
                    self.after_transcribe()
                    if not (self.ai_thread and self.ai_thread.is_alive()):
                        self.unpause(); self.btn_pause.config(state="disabled")
                elif k == "aidone":
                    self.set_busy(False)
                    self.btn_start.config(state="normal"); self.btn_stop.config(state="disabled")
                    self.status.config(text="")
                    self.unpause(); self.btn_pause.config(state="disabled")
                    parts = [f"{TASK_NAME[x]} 成功 {a}" + (f"、失敗 {b}" if b else "") for x, (a, b) in v["stats"].items() if a or b]
                    self.logp(f"=== AI 後製{'已停止' if v['stopped'] else '完成'}:" + (",".join(parts) or "沒有完成的項目")
                              + f",共用了 {fmt_dur(v.get('elapsed', 0))} ===")
                    if v["left"]:
                        self.logp(f"有 {v['left']} 個字幕沒做完,按「AI 後製」區的「繼續未完成」會從中斷處接著做")
                    rows = []
                    for s_ in v.get("srts") or []:
                        p_ = sub_base(s_) + ".summary.json"
                        try:
                            if os.path.getmtime(p_) < self.ai_t0 - 1: raise OSError
                            td = summary_todos(norm_summary(json.load(open(p_, encoding="utf-8"))), self.ai_set, self.cur_dict_path(), s_, self.media_of_srt(s_))
                        except (OSError, ValueError):
                            td = [] if v["stopped"] else collab_todos(s_, self.ai_set, self.media_of_srt(s_) or find_media(s_))
                        if td: rows.append((s_, td))
                    if rows:
                        self.logp(f"有 {len(rows)} 個字幕有待補的資料,已列在「待補清單」")
                        TodoListWindow(self, rows)
                    for w in self.winfo_children():
                        if isinstance(w, ProofWindow): w.bi_refresh()
                    self.ai_idle(); self.refresh_marks(); self.refresh_resume()
        except queue.Empty:
            pass
        self.after(100, self.poll)


if __name__ == "__main__":
    os.makedirs(APP_DIR, exist_ok=True)
    set_dpi_aware()
    App().mainloop()
