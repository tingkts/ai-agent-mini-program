#!/usr/bin/env python3
"""Claude Code session 刪除工具：徹底刪除一個 session 在本機的所有殘留檔。

獨立執行，不需要 Claude Code；只用 Python 標準函式庫（Python 3.8+）。
跨平台：Windows 與 Linux（Ubuntu 等）；macOS 也能刪檔，但不清垃圾桶。
有設定 CLAUDE_CONFIG_DIR 環境變數時，以它取代 ~/.claude。

用法（Windows 用 python 或 py，Ubuntu 用 python3）：
  python3 delete_claude_session.py                         # 互動選單：↑↓ 移動、Enter 勾選，可一次刪多個
  python3 delete_claude_session.py list                    # 列出所有 session
  python3 delete_claude_session.py find <ID 開頭 或 名稱關鍵字>
  python3 delete_claude_session.py delete <完整 session-id>          # 預演，只列出會刪什麼
  python3 delete_claude_session.py delete <完整 session-id> --yes    # 真的刪除（永久，無法復原）
  --force 只能略過「10 分鐘內有寫入」的保護；2 分鐘內有寫入的一律不刪。

結束代碼：0 成功／1 找不到／2 參數錯誤／3 session 可能正在使用／4 刪完驗證仍有殘留
          5 ID 出現在全域資料／6 不是 session／7 安全檢查中止／130 使用者取消
          8 保護檢查：本工具刪到不該刪的東西／9 保護檢查：刪除期間有其他程式移除了檔案
每次刪除後都會做「保護檢查」：比對刪除前後的 ~/.claude 與回收筒，確認同專案的其他 session、
其他專案的 session、全域資料都一個不少，共用 memory 裡其他 session 的內容也都還在。

安全設計（最高原則：不確定就不動，寧可少刪、絕不多刪）：
  1. 只刪「允許清單」內、路徑可精確對應到這個 session ID 的項目；清單外即使名稱含 ID 也只回報、不刪。
  2. ID 若出現在全域資料（skills、plugins、cache…）的名稱或全域設定檔內容，代表它不是 session ID，整個中止。
  3. 必須在 projects/ 底下找得到這個 session 的痕跡（.jsonl 或同名資料夾），否則中止。
  4. 共用的 memory 檔只做「可確定只屬於此 session」的修改，任何不確定就整檔不改、只回報：
     - 略過清單：只移除「- Session <ID>…」這種單一項目，或「## Session <ID>」底下只有一般清單項目的段落；
       段落內出現其他 session ID、分隔線、一般段落文字，或移除後檔內其他地方仍提到此 ID → 整檔不改。
     - MEMORY.md：只移除「所有連結都指向這次整檔刪除的檔案」的索引行。
     - 寫入前重新讀檔並比對大小/時間，期間被其他 session 改過就不寫；暫存檔名唯一，失敗會清掉。
  5. 先刪 session 專屬項目，最後才改共用 memory；中途出錯時共用檔維持原樣。
  6. 「正在使用」檢查在預演與真正刪除前各做一次，檢查 session 所有相關資料夾內最新的寫入時間。
  7. 空資料夾只用 rmdir（非空就保留）；每個要刪/改的路徑都確認真實位置在 ~/.claude 內，捷徑/junction 只移除捷徑本身。
  8. 資源回收筒／垃圾桶只清「原始路徑在 ~/.claude 內且符合允許清單」的項目：
     Windows 讀 $Recycle.Bin 的 $I 檔；Linux 讀 freedesktop Trash 的 .trashinfo
     （~/.local/share/Trash，以及 ~/.claude 所在磁碟的 .Trash-<uid>、.Trash/<uid>）。
"""
import json
import os
import re
import shutil
import stat
import struct
import sys
import time
import unicodedata
import uuid as _uuid
from urllib.parse import unquote

IS_WINDOWS = os.name == "nt"
IS_LINUX = sys.platform.startswith("linux")

HOME = os.path.expanduser("~")
_CLAUDE_RAW = os.path.abspath(os.path.expanduser(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(HOME, ".claude")))
CLAUDE = os.path.realpath(_CLAUDE_RAW)
# 回收筒裡記錄的原始路徑可能是解析捷徑前或後的寫法，兩種都認
CLAUDE_ALIASES = sorted({CLAUDE, _CLAUDE_RAW})
PROJECTS = os.path.join(CLAUDE, "projects")
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
HEXID_RE = re.compile(r"(?<![0-9a-fA-F])[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){0,3}(?:-[0-9a-fA-F]{12})?(?![0-9a-fA-F])")
SOFT_RECENT = 600   # 10 分鐘內有寫入：預設擋下，可 --force
HARD_RECENT = 120   # 2 分鐘內有寫入：一律擋下（目前這個 session 每次工具呼叫都會寫入）

GLOBAL_DIRS = ("skills", "plugins", "cache", "ide", "daemon", "downloads", "backups")
# （~/.claude.json 會以 lastSessionId 正常記錄 session ID，不列入中止條件；它是全域檔，一律不改，只回報）
GLOBAL_FILES = ("settings.json", "settings.local.json", ".credentials.json", "CLAUDE.md",
                "policy-limits.json", "remote-settings.json")
SKIPS_FILE = "conversation-export-skips.md"


class Unsafe(Exception):
    pass


# ---------- 共用 ----------
def fmt_time(t):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t))


def fmt_size(n):
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return f"{n:.0f} {u}" if u == "B" else f"{n:.1f} {u}"
        n /= 1024


def is_link(p):
    return os.path.islink(p) or (hasattr(os.path, "isjunction") and os.path.isjunction(p))


def is_under(p, root):
    """p 是否在 root 底下（不含 root 本身）；只比字串，不解析捷徑。"""
    try:
        a, b = os.path.normcase(os.path.normpath(p)), os.path.normcase(os.path.normpath(root))
        return os.path.commonpath([a, b]) == b and a != b
    except ValueError:
        return False


def inside_claude(p):
    try:
        rp = os.path.realpath(os.path.dirname(p) if is_link(p) else p)
        if is_link(p):
            rp = os.path.join(rp, os.path.basename(p))
        return is_under(rp, CLAUDE)
    except OSError:
        return False


def rel_to_claude(p):
    """回收筒記錄的原始路徑 → 相對 ~/.claude 的 / 分隔路徑；不在 ~/.claude 內回傳 None。"""
    for base in CLAUDE_ALIASES:
        if is_under(p, base):
            return os.path.relpath(os.path.normpath(p), base).replace(os.sep, "/")
    return None


def read_text(p):
    with open(p, encoding="utf8", errors="strict", newline="") as f:
        return f.read()


def fstamp(p):
    st = os.stat(p)
    return (st.st_size, st.st_mtime_ns)


def safe_write(p, expected_stamp, text):
    """只有在檔案自讀取後沒被改過時才寫入；回傳 True=已寫入。"""
    if not inside_claude(p):
        raise Unsafe(f"拒絕寫入 ~/.claude 以外的路徑：{p}")
    tmp = f"{p}.tmp-delete-session-{os.getpid()}-{_uuid.uuid4().hex[:8]}"
    try:
        with open(tmp, "w", encoding="utf8", newline="") as f:
            f.write(text)
        if fstamp(p) != expected_stamp:
            return False
        os.replace(tmp, p)
        return True
    finally:
        if os.path.lexists(tmp):
            os.remove(tmp)


def project_dirs():
    if not os.path.isdir(PROJECTS):
        return []
    return [os.path.join(PROJECTS, d) for d in os.listdir(PROJECTS)
            if os.path.isdir(os.path.join(PROJECTS, d)) and not is_link(os.path.join(PROJECTS, d))]


def newest_mtime(paths):
    """這些路徑（含資料夾內所有檔案，不追捷徑）的最新修改時間。"""
    newest = 0
    for p in paths:
        if not os.path.lexists(p):
            continue
        newest = max(newest, os.lstat(p).st_mtime)
        if os.path.isdir(p) and not is_link(p):
            for r, ds, fs in os.walk(p):
                ds[:] = [d for d in ds if not is_link(os.path.join(r, d))]
                for n in ds + fs:
                    try:
                        newest = max(newest, os.lstat(os.path.join(r, n)).st_mtime)
                    except OSError:
                        pass
    return newest


# ---------- session 資訊 ----------
def session_info(sid, pdir):
    jsonl = os.path.join(pdir, sid + ".jsonl")
    titles = {"custom": None, "ai": None, "summary": None}
    cwd, first_prompt = None, None
    ct = os.path.join(pdir, sid, "custom-title.json")
    if os.path.isfile(ct):
        try:
            titles["custom"] = json.load(open(ct, encoding="utf8")).get("customTitle")
        except (OSError, ValueError):
            pass
    if os.path.isfile(jsonl):
        with open(jsonl, encoding="utf8", errors="replace") as f:
            for line in f:
                try:
                    o = json.loads(line)
                except ValueError:
                    continue
                t = o.get("type")
                if t == "custom-title" and o.get("customTitle"):
                    titles["custom"] = o["customTitle"]
                elif t == "ai-title" and o.get("aiTitle"):
                    titles["ai"] = o["aiTitle"]
                elif t == "summary" and o.get("summary"):
                    titles["summary"] = o["summary"]
                if cwd is None and o.get("cwd"):
                    cwd = o["cwd"]
                if first_prompt is None and t == "user":
                    c = (o.get("message") or {}).get("content")
                    if isinstance(c, str) and c.strip() and not c.startswith("<"):
                        first_prompt = c.strip().splitlines()[0][:60]
    return {
        "id": sid, "project_dir": pdir, "jsonl": jsonl if os.path.isfile(jsonl) else None,
        "title": titles["custom"] or titles["ai"] or titles["summary"] or first_prompt or "(無標題)",
        "all_titles": [x for x in titles.values() if x],
        "cwd": cwd, "size": os.path.getsize(jsonl) if os.path.isfile(jsonl) else 0,
        "mtime": newest_mtime([jsonl, os.path.join(pdir, sid)]),
    }


def sessions_in(pdir):
    ids = set()
    for n in os.listdir(pdir):
        base = n[:-6] if n.endswith(".jsonl") else n
        if UUID_RE.match(base):
            ids.add(base)
    return [session_info(s, pdir) for s in sorted(ids)]


def all_sessions():
    return [s for pdir in project_dirs() for s in sessions_in(pdir)]


def match_sessions(query, sessions=None):
    q = query.strip().lower()
    hits = [s for s in (all_sessions() if sessions is None else sessions)
            if s["id"].startswith(q) or any(q in t.lower() for t in s["all_titles"] + [s["title"]])]
    return sorted(hits, key=lambda x: -x["mtime"])


def print_sessions(items):
    for i, h in enumerate(items, 1):
        print(f"\n[{i}] {h['title']}")
        print(f"    Session ID：{h['id']}")
        print(f"    工作目錄：{h['cwd']}")
        print(f"    最後寫入：{fmt_time(h['mtime'])}　大小：{fmt_size(h['size'])}")


def cmd_list():
    items = sorted(all_sessions(), key=lambda x: -x["mtime"])
    if not items:
        print(f"{PROJECTS} 底下沒有任何 session。")
        return 1
    print(f"共 {len(items)} 個 session（新到舊）：")
    print_sessions(items)
    return 0


def cmd_find(query):
    if not query.strip():
        print("請給 session ID 開頭或名稱關鍵字。")
        return 2
    hits = match_sessions(query)
    if not hits:
        print(f"找不到符合「{query}」的 session。")
        return 1
    print(f"找到 {len(hits)} 個符合「{query}」的 session：")
    print_sessions(hits)
    return 0


# ---------- 安全檢查 ----------
def global_conflicts(sid):
    hits = []
    for g in GLOBAL_DIRS:
        root = os.path.join(CLAUDE, g)
        if not os.path.isdir(root):
            continue
        for r, ds, fs in os.walk(root):
            ds[:] = [d for d in ds if not is_link(os.path.join(r, d))]
            for n in ds + fs:
                if sid in n.lower():
                    hits.append(os.path.join(r, n))
    for g in GLOBAL_FILES:
        for base in (CLAUDE, HOME):
            p = os.path.join(base, g)
            if os.path.isfile(p):
                try:
                    if sid in open(p, encoding="utf8", errors="replace").read().lower():
                        hits.append(p)
                except OSError:
                    pass
    return hits


def session_paths(sid, pdirs):
    """用來判斷「是否仍在使用」的路徑。"""
    ps = []
    for pdir in pdirs:
        ps += [os.path.join(pdir, sid + ".jsonl"), os.path.join(pdir, sid)]
    ps += [os.path.join(CLAUDE, d, sid) for d in ("file-history", "session-env", "tasks")]
    return ps


# ---------- 允許清單 ----------
def allowlisted(rel, sid):
    """rel：相對 ~/.claude 的路徑（用 / 分隔，大小寫需完全相同）。只有這些形式可以刪。"""
    parts = rel.split("/")
    if len(parts) == 3 and parts[0] == "projects" and parts[2] in (sid + ".jsonl", sid):
        return True
    if len(parts) == 4 and parts[0] == "projects" and parts[2] == "memory" \
            and parts[3] == f"export-history-{sid}.md":
        return True
    if len(parts) == 2 and parts[0] in ("file-history", "session-env", "tasks") and parts[1] == sid:
        return True
    if len(parts) == 2 and parts[0] in ("todos", "debug") \
            and re.fullmatch(re.escape(sid) + r"([-.][\w.-]*)?", parts[1]):
        return True
    return False


def collect_targets(sid):
    targets, report_only = [], []
    for r, ds, fs in os.walk(CLAUDE):
        rel_root = os.path.relpath(r, CLAUDE).replace(os.sep, "/")
        rel_root = "" if rel_root == "." else rel_root + "/"
        if rel_root.split("/")[0] in GLOBAL_DIRS:
            ds[:] = []
            continue
        keep = []
        for d in ds:
            full = os.path.join(r, d)
            if sid in d.lower():
                (targets if allowlisted(rel_root + d, sid) else report_only).append(full)
            elif not is_link(full):
                keep.append(d)
        ds[:] = keep
        for f in fs:
            if sid in f.lower():
                (targets if allowlisted(rel_root + f, sid) else report_only).append(os.path.join(r, f))
    return targets, report_only


# ---------- 共用 memory 的修改（不確定就不改） ----------
def _other_ids(line, sid):
    return [m for m in HEXID_RE.findall(line) if not sid.startswith(m.lower()) and m.lower() != sid]


def skips_transform(text, sid):
    """回傳 ("none"|"delete"|"edit"|"unsafe", 新內容或原因)。"""
    m = re.match(r"^---\r?\n.*?\r?\n---\r?\n", text, flags=re.S)
    head, body = (text[:m.end()], text[m.end():]) if m else ("", text)
    if sid not in body.lower():
        return "none", None
    lines = body.splitlines(keepends=True)
    drop = set()
    bullet_re = re.compile(r"^\s*[-*]\s+Session\s+" + re.escape(sid) + r"(?![0-9a-fA-F-])", re.I)
    head_re = re.compile(r"^##\s+Session\s+" + re.escape(sid) + r"\s*$", re.I)
    i = 0
    while i < len(lines):
        ln = lines[i]
        if bullet_re.match(ln):
            if _other_ids(ln, sid):
                return "unsafe", f"第 {i + 1} 行同時提到其他 ID"
            drop.add(i)
            j = i + 1
            while j < len(lines) and lines[j].strip() and lines[j][:1] in (" ", "\t"):
                if _other_ids(lines[j], sid) or re.search(r"session", lines[j], re.I):
                    return "unsafe", f"第 {j + 1} 行的續行提到其他 session"
                drop.add(j)
                j += 1
            i = j
            continue
        if head_re.match(ln.rstrip("\r\n")):
            drop.add(i)
            j = i + 1
            while j < len(lines) and not lines[j].lstrip().startswith("#"):
                s = lines[j].strip()
                if s == "":
                    pass
                elif re.match(r"^([-*]|\d+[.)])\s+", s) or re.fullmatch(r"相關：\s*\[\[export-history-" + re.escape(sid) + r"\]\]", s):
                    if _other_ids(s, sid) or re.search(r"session", s, re.I):
                        return "unsafe", f"第 {j + 1} 行提到其他 session"
                else:
                    return "unsafe", f"第 {j + 1} 行不是一般清單項目（可能屬於其他內容）"
                drop.add(j)
                j += 1
            i = j
            continue
        i += 1
    if not drop:
        return "unsafe", "有提到此 session，但不是可辨識的「- Session <ID>」或「## Session <ID>」格式"
    kept = [l for k, l in enumerate(lines) if k not in drop]
    rest = "".join(kept)
    if sid in rest.lower():
        return "unsafe", "移除後檔內其他地方仍提到此 session"
    if not rest.strip():
        return "delete", None
    rest = re.sub(r"(\r?\n){3,}", lambda mm: mm.group(1) * 2, rest)
    return "edit", head + rest


def index_transform(text, deleted_names):
    """MEMORY.md：只移除「所有連結都指向已刪檔」的行。回傳 (新內容, 移除行數, 含已刪連結但保留的行數)。"""
    lines = text.splitlines(keepends=True)
    kept, removed, partial = [], 0, 0
    for l in lines:
        links = re.findall(r"\]\(([^)]+)\)", l)
        hit = [x for x in links if x in deleted_names]
        if hit and len(hit) == len(links):
            removed += 1
            continue
        if hit:
            partial += 1
        kept.append(l)
    return "".join(kept), removed, partial


def memory_plan(sid, pdirs, targets):
    """預演用。回傳 (edits, notes, mentions)。edits：[(路徑, 'delete'/'edit', 說明)]。"""
    edits, notes, mentions = [], [], []
    tset = set(targets)
    for pdir in pdirs:
        mem = os.path.join(pdir, "memory")
        if not os.path.isdir(mem) or is_link(mem):
            continue
        deleted = {os.path.basename(t) for t in tset if os.path.dirname(t) == mem}
        skips = os.path.join(mem, SKIPS_FILE)
        if os.path.isfile(skips):
            try:
                st, why = skips_transform(read_text(skips), sid)
            except UnicodeDecodeError:
                st, why = "unsafe", "不是 UTF-8"
            if st == "delete":
                edits.append((skips, "delete", "檔內只有此 session 的項目，整檔刪除"))
                deleted.add(SKIPS_FILE)
            elif st == "edit":
                edits.append((skips, "edit", "只移除此 session 的項目"))
            elif st == "unsafe":
                notes.append(f"{skips}：{why} → 為安全起見不修改，請自行處理")
        idx = os.path.join(mem, "MEMORY.md")
        if os.path.isfile(idx) and deleted:
            try:
                _, n, partial = index_transform(read_text(idx), deleted)
            except UnicodeDecodeError:
                n, partial = 0, 0
                notes.append(f"{idx}：不是 UTF-8 → 不修改")
            if n:
                edits.append((idx, "edit", f"只移除 {n} 行指向已刪檔的索引"))
            if partial:
                notes.append(f"{idx}：有 {partial} 行同時連到已刪檔與其他筆記 → 保留不改")
        handled = {p for p, _, _ in edits} | tset | {skips}
        for fn in os.listdir(mem):
            p = os.path.join(mem, fn)
            if p not in handled and os.path.isfile(p):
                try:
                    if sid in read_text(p).lower():
                        mentions.append(p)
                except (OSError, UnicodeDecodeError):
                    pass
    return edits, notes, mentions


def apply_memory(sid, pdirs, targets):
    """真正執行：每個檔都重新讀、重新算，寫入前確認沒被別人改過。回傳警告清單。"""
    warns = []
    for pdir in pdirs:
        mem = os.path.join(pdir, "memory")
        if not os.path.isdir(mem) or is_link(mem) or not inside_claude(mem):
            continue
        deleted = {os.path.basename(t) for t in targets if os.path.dirname(t) == mem}
        skips = os.path.join(mem, SKIPS_FILE)
        if os.path.isfile(skips):
            stamp = fstamp(skips)
            try:
                st, new = skips_transform(read_text(skips), sid)
            except UnicodeDecodeError:
                st = "unsafe"
            if st == "delete":
                if fstamp(skips) == stamp:
                    remove_path(skips)
                    deleted.add(SKIPS_FILE)
                else:
                    warns.append(f"{skips} 剛被其他 session 修改，未刪除")
            elif st == "edit":
                if not safe_write(skips, stamp, new):
                    warns.append(f"{skips} 剛被其他 session 修改，未寫入")
        idx = os.path.join(mem, "MEMORY.md")
        if os.path.isfile(idx) and deleted:
            stamp = fstamp(idx)
            try:
                new, n, _ = index_transform(read_text(idx), deleted)
            except UnicodeDecodeError:
                n = 0
            if n and not safe_write(idx, stamp, new):
                warns.append(f"{idx} 剛被其他 session 修改，未寫入")
    return warns


def recycle_plan(sid):
    """回傳 [(要移除的路徑們, 所屬回收筒根目錄, 原始路徑)]。sid=None：列出所有原本在 ~/.claude 內的項目（保護檢查用）。"""
    if IS_WINDOWS:
        return _windows_recycle_items(sid)
    if IS_LINUX:
        return [it for tdir, top in linux_trash_dirs() for it in scan_trash_dir(tdir, top, sid)]
    return []  # macOS 等：~/.Trash 沒有原始路徑資訊，無法安全比對，不處理


def recycle_label():
    return "資源回收筒" if IS_WINDOWS else "垃圾桶"


def _windows_recycle_items(sid):
    items = []
    for c in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        rb = f"{c}:\\$Recycle.Bin"
        try:
            sdirs = os.listdir(rb)
        except OSError:
            continue
        for s in sdirs:
            sdir = os.path.join(rb, s)
            try:
                names = os.listdir(sdir)
            except OSError:
                continue
            for n in names:
                if not n.startswith("$I"):
                    continue
                ipath = os.path.join(sdir, n)
                try:
                    data = open(ipath, "rb").read()
                    ver = struct.unpack_from("<q", data, 0)[0]
                    if ver == 2:
                        ln = struct.unpack_from("<i", data, 24)[0]
                        orig = data[28:28 + ln * 2].decode("utf-16-le").rstrip("\0")
                    else:
                        orig = data[24:24 + 520].decode("utf-16-le").split("\0")[0]
                except (OSError, struct.error, UnicodeDecodeError):
                    continue
                if sid and sid not in orig.lower():
                    continue
                rel = rel_to_claude(orig)
                if rel and (sid is None or allowlisted(rel, sid)):
                    items.append(([os.path.join(sdir, "$R" + n[2:]), ipath], sdir, orig))
    return items


# ---------- Linux：freedesktop.org Trash ----------
def _mount_point(p):
    p = os.path.realpath(p)
    while not os.path.ismount(p):
        parent = os.path.dirname(p)
        if parent == p:
            break
        p = parent
    return p


def linux_trash_dirs():
    """回傳 [(垃圾桶資料夾, topdir 或 None)]；topdir 用來解析 .trashinfo 裡的相對路徑。"""
    out = []
    data_home = os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local", "share")
    home_trash = os.path.join(data_home, "Trash")
    if os.path.isdir(home_trash) and not os.path.islink(home_trash):
        out.append((home_trash, None))
    top = _mount_point(CLAUDE)
    if top != _mount_point(data_home):
        uid = str(os.getuid())
        shared = os.path.join(top, ".Trash")
        # 規範：.Trash 必須是真的資料夾（非捷徑）且有 sticky bit，否則不可信任
        try:
            st = os.lstat(shared)
            if stat.S_ISDIR(st.st_mode) and st.st_mode & stat.S_ISVTX:
                d = os.path.join(shared, uid)
                if os.path.isdir(d) and not os.path.islink(d):
                    out.append((d, top))
        except OSError:
            pass
        d = os.path.join(top, ".Trash-" + uid)
        if os.path.isdir(d) and not os.path.islink(d):
            out.append((d, top))
    return out


def scan_trash_dir(tdir, topdir, sid):
    items = []
    info_dir, files_dir = os.path.join(tdir, "info"), os.path.join(tdir, "files")
    try:
        names = os.listdir(info_dir)
    except OSError:
        return items
    for n in names:
        if not n.endswith(".trashinfo"):
            continue
        ipath = os.path.join(info_dir, n)
        orig = None
        try:
            with open(ipath, encoding="utf8", errors="strict") as f:
                in_section = False
                for line in f:
                    line = line.strip()
                    if line.startswith("["):
                        in_section = line == "[Trash Info]"
                    elif in_section and line.startswith("Path="):
                        orig = unquote(line[5:], errors="strict")
                        break
        except (OSError, UnicodeDecodeError):
            continue
        if not orig or sid and sid not in orig.lower():
            continue
        if not os.path.isabs(orig):
            if topdir is None:  # 家目錄垃圾桶規定要絕對路徑
                continue
            orig = os.path.join(topdir, orig)
        rel = rel_to_claude(orig)
        if rel and (sid is None or allowlisted(rel, sid)):
            items.append(([os.path.join(files_dir, n[:-len(".trashinfo")]), ipath], tdir, orig))
    return items


# ---------- 刪除 ----------
def _rm_retry(func, path, _exc):
    """唯讀檔造成刪除失敗時補權限重試：Windows 要拿掉檔案的唯讀屬性，Linux 要讓上層資料夾可寫。"""
    for p in (path, os.path.dirname(path)):
        try:
            if not os.path.islink(p):
                os.chmod(p, os.lstat(p).st_mode | stat.S_IWRITE | (stat.S_IRWXU if os.path.isdir(p) else 0))
        except OSError:
            pass
    func(path)


def rmtree(p):
    if sys.version_info >= (3, 12):
        shutil.rmtree(p, onexc=_rm_retry)
    else:  # Ubuntu 22.04 是 Python 3.10，沒有 onexc
        shutil.rmtree(p, onerror=_rm_retry)


REMOVED = []        # 稽核紀錄：本工具刪除的路徑（含底下全部內容）
REMOVED_EXACT = []  # 稽核紀錄：本工具只刪了它本身（空資料夾 rmdir、空的 MEMORY.md）


def _key(p):
    return os.path.normcase(os.path.abspath(p))


def remove_path(p):
    if not inside_claude(p):
        raise Unsafe(f"拒絕刪除 ~/.claude 以外的路徑：{p}")
    REMOVED.append(_key(p))
    if is_link(p):
        if os.path.islink(p) and not os.path.isdir(p):
            os.unlink(p)
        else:
            os.rmdir(p)  # 目錄捷徑/junction：只移除捷徑本身
    elif os.path.isdir(p):
        rmtree(p)
    elif os.path.lexists(p):
        try:
            os.remove(p)
        except PermissionError:
            _rm_retry(os.remove, p, None)


def remove_recycled(path, root):
    if not is_under(path, root):
        raise Unsafe(f"拒絕刪除{recycle_label()}以外的路徑：{path}")
    REMOVED.append(_key(path))
    if is_link(path):
        if os.path.islink(path) and not os.path.isdir(path):
            os.unlink(path)
        else:
            os.rmdir(path)
    elif os.path.isdir(path):
        rmtree(path)
    elif os.path.lexists(path):
        try:
            os.remove(path)
        except PermissionError:
            _rm_retry(os.remove, path, None)


# ---------- 保護檢查：刪除前拍快照，刪除後比對，確認沒動到其他 session 與全域資料 ----------
UUID_ANY = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")


def _hex_tokens(text, sid):
    """共用 memory 裡提到的其他 session ID（含只寫開頭幾碼的）。"""
    return {m.lower() for m in HEXID_RE.findall(text) if not sid.startswith(m.lower())}


def _shared_memory_files(pdirs):
    return [os.path.join(pdir, "memory", n) for pdir in pdirs for n in (SKIPS_FILE, "MEMORY.md")]


def take_snapshot(sid, pdirs):
    """記下 ~/.claude 內所有檔案與資料夾、回收筒中原本在 ~/.claude 的項目、共用 memory 提到的其他 session ID。"""
    paths = []
    for r, ds, fs in os.walk(CLAUDE):
        paths += [os.path.join(r, n) for n in ds + fs]
        ds[:] = [d for d in ds if not is_link(os.path.join(r, d))]
    bin_paths = [(p, orig) for paths_, _, orig in recycle_plan(None) for p in paths_]
    ids, texts = {}, {}
    for p in _shared_memory_files(pdirs):
        try:
            texts[p] = read_text(p)
            ids[p] = _hex_tokens(texts[p], sid)
        except (OSError, UnicodeDecodeError):
            pass
    return {"paths": paths, "bin": bin_paths, "ids": ids, "texts": texts}


def _index_lines_lost(before, after, sid, skips_gone):
    """MEMORY.md：除了「所有連結都指向本 session 已刪檔」的行，其他每一行刪除後都必須還在。"""
    removable = {f"export-history-{sid}.md"} | ({SKIPS_FILE} if skips_gone else set())
    kept = {l.strip() for l in (after or "").splitlines()}
    lost = []
    for l in before.splitlines():
        links = re.findall(r"\]\(([^)]+)\)", l)
        if not l.strip() or (links and all(x in removable for x in links)):
            continue
        if l.strip() not in kept:
            lost.append(l.strip())
    return lost


def _category(p, sid, pdirs, sib_ids):
    """same=同專案資料夾的其他 session（含它們在 file-history 等處的資料）、other=其他專案的 session、global=其餘。"""
    others = {m.lower() for m in UUID_ANY.findall(os.path.relpath(p, CLAUDE))} - {sid}
    if others & sib_ids or others and any(is_under(p, d) for d in pdirs):
        return "same", others
    if others:
        return "other", others
    return "global", set()


def _allowed_gone(p, sid):
    """不依賴刪除流程算出的清單，用允許清單規則獨立判斷：這個路徑（或它的上層）是不是本 session 專屬。"""
    rel = os.path.relpath(p, CLAUDE).replace(os.sep, "/").split("/")
    return any(allowlisted("/".join(rel[:i]), sid) for i in range(2, len(rel) + 1))


def protection_check(sid, pdirs, snap):
    """回傳 (違規清單, 其他程式移除的清單)。違規 = 本工具刪掉了不該刪的東西。"""
    # 只有「變空才 rmdir」的資料夾與共用 memory 檔可以不見（共用 memory 另外檢查其他 session 的內容）
    allowed_exact = {_key(p) for pdir in pdirs
                     for p in (pdir, os.path.join(pdir, "memory"), *_shared_memory_files([pdir]))}
    removed, removed_exact = REMOVED[:], set(REMOVED_EXACT)
    sib_ids = {m.lower() for p in snap["paths"] if any(is_under(p, d) for d in pdirs)
               for m in UUID_ANY.findall(os.path.relpath(p, CLAUDE))} - {sid}

    def under_any(k, roots):
        return any(k == r or k.startswith(r.rstrip(os.sep) + os.sep) for r in roots)

    bad, foreign = [], []
    # 每類：[檔案數, session ID 集合, 本工具刪掉的數量, 其他程式刪掉的數量]
    stats = {c: [0, set(), 0, 0] for c in ("same", "other", "global", "bin")}

    def gone(p, k, cat):
        if os.path.lexists(p):
            return
        if k in removed_exact or under_any(k, removed):
            bad.append(p)
            stats[cat][2] += 1
        else:
            foreign.append(p)
            stats[cat][3] += 1

    for p in snap["paths"]:
        k = _key(p)
        if _allowed_gone(p, sid) or k in allowed_exact:
            continue
        cat, ids = _category(p, sid, pdirs, sib_ids)
        stats[cat][0] += 1
        stats[cat][1] |= ids
        gone(p, k, cat)
    for p, orig in snap["bin"]:
        rel = rel_to_claude(orig)
        if rel and allowlisted(rel, sid):
            continue
        stats["bin"][0] += 1
        gone(p, _key(p), "bin")
    mem_bad = []
    for p, ids in snap["ids"].items():
        if os.path.lexists(p):
            try:
                lost = ids - _hex_tokens(read_text(p), sid)
            except (OSError, UnicodeDecodeError):
                lost = set()
        else:
            lost = ids
        if lost:
            mem_bad.append(f"{p}：其他 session 的 ID 不見了：{', '.join(sorted(lost))}")
    for p, before in snap["texts"].items():
        if os.path.basename(p) != "MEMORY.md":
            continue
        skips_gone = not os.path.lexists(os.path.join(os.path.dirname(p), SKIPS_FILE))
        try:
            after = read_text(p) if os.path.lexists(p) else ""
        except (OSError, UnicodeDecodeError):
            continue
        for l in _index_lines_lost(before, after, sid, skips_gone):
            mem_bad.append(f"{p}：不屬於此 session 的索引行不見了：{l}")

    print("\n保護檢查（刪除前後比對）：")
    labels = {"same": "同專案資料夾內的其他 session", "other": "其他專案的 session",
              "global": "全域資料與其他檔案（設定、skills、plugins、共用 memory…）",
              "bin": f"{recycle_label()}裡其他原本在 ~/.claude 的項目"}
    for cat in ("same", "other", "global", "bin"):
        n, ids, ours, theirs = stats[cat]
        extra = f"（{len(ids)} 個 session）" if cat in ("same", "other") else ""
        mark = "✖" if ours else "⚠" if theirs else "✔"
        msg = "全部都還在" if not (ours or theirs) else "，".join(
            x for x in (f"本工具刪掉 {ours} 個" if ours else "", f"其他程式刪掉 {theirs} 個" if theirs else "") if x)
        print(f"  {mark} {labels[cat]}{extra}：{n} 個，{msg}")
    print(f"  {'✔' if not mem_bad else '✖'} 共用 memory 裡其他 session 的內容："
          + ("都還在" if not mem_bad else "有缺少"))
    for p in bad:
        print(f"  ✖ 本工具刪掉了不該刪的項目：{p}")
    for m in mem_bad:
        print(f"  ✖ {m}")
    for p in foreign:
        print(f"  ⚠ 刪除期間不見了，但不是本工具刪的（可能是其他正在執行的 Claude Code 自己清掉的）：{p}")
    return bad + mem_bad, foreign


def in_use_check(sid, pdirs, force):
    age = time.time() - newest_mtime(session_paths(sid, pdirs))
    if age < HARD_RECENT:
        print(f"✖ 中止：這個 session {int(age)} 秒前還有寫入，正在執行中（可能就是目前這個 session），一律不刪。")
        return 3
    if age < SOFT_RECENT and not force:
        print(f"⚠ 這個 session {int(age)} 秒前還有寫入，可能仍開著。確認沒在使用後加 --force。")
        return 3
    return 0


def cmd_delete(sid, yes, force, dry_note=True):
    """yes=False 只預演；dry_note=False 時預演結尾不印「加 --yes」的提示（互動選單用）。"""
    if not UUID_RE.match(sid):
        print("delete 需要完整的 session ID（先用 find 查）。")
        return 2

    conflicts = global_conflicts(sid)
    if conflicts:
        print("✖ 中止：這個 ID 出現在全域資料中，它不是（或不只是）session ID，不刪任何東西：")
        for p in conflicts[:20]:
            print(f"   {p}")
        return 5

    pdirs = [p for p in project_dirs()
             if os.path.exists(os.path.join(p, sid + ".jsonl")) or os.path.isdir(os.path.join(p, sid))]
    if not pdirs:
        print(f"✖ 中止：projects/ 底下找不到 session {sid} 的對話紀錄或資料夾，無法確認它是 session，不刪任何東西。")
        return 6

    for pdir in pdirs:
        info = session_info(sid, pdir)
        print(f"Session：{info['title']}")
        print(f"Session ID：{sid}")
        print(f"專案紀錄資料夾：{pdir}")
        print(f"工作目錄：{info['cwd']}（專案本身的檔案不會動）")
        print(f"大小：{fmt_size(info['size'])}\n")
    rc = in_use_check(sid, pdirs, force)
    if rc:
        return rc

    targets, report_only = collect_targets(sid)
    edits, notes, mentions = memory_plan(sid, pdirs, targets)
    bin_items = recycle_plan(sid)
    for p in targets:
        if not inside_claude(p):
            print(f"✖ 中止：目標不在 ~/.claude 內（可能是捷徑）：{p}")
            return 7

    print("要永久刪除／修改的項目：")
    for p in targets:
        print(f"  - [{'資料夾' if os.path.isdir(p) and not is_link(p) else '檔案'}] {p}")
    for p, _, why in edits:
        print(f"  - [共用 memory] {p}：{why}")
    for _, _, orig in bin_items:
        print(f"  - [{recycle_label()}] {orig}")
    print("  - [若變空才移除] 該專案的 memory 資料夾、專案紀錄資料夾（rmdir，非空就保留）")
    siblings = sorted((s for pdir in pdirs for s in sessions_in(pdir) if s["id"] != sid),
                      key=lambda x: -x["mtime"])
    if siblings:
        print(f"\n同專案資料夾內的其他 session（{len(siblings)} 個，不會動，刪完會逐一檢查）：")
        for s in siblings[:10]:
            print(f"  ✔ {s['title']}　{s['id']}")
        if len(siblings) > 10:
            print(f"  …還有 {len(siblings) - 10} 個")
    for cj in dict.fromkeys([os.path.join(HOME, ".claude.json"), os.path.join(CLAUDE, ".claude.json")]):
        try:
            with open(cj, encoding="utf8", errors="replace") as f:
                if sid in f.read():
                    mentions.append(cj + "（全域設定，lastSessionId 引用，不修改）")
        except OSError:
            pass
    if notes:
        print("\n為安全起見不自動修改（請自行判斷）：")
        for n in notes:
            print(f"  ! {n}")
    if report_only or mentions:
        print("\n名稱或內容含此 ID、但不在允許清單內 → 不刪不改，僅供參考：")
        for p in report_only + mentions:
            print(f"  · {p}")
    if not (targets or edits or bin_items):
        print("  （沒有找到可刪的殘留）")
        return 0
    if not yes:
        if dry_note:
            print("\n（預演，尚未刪除任何東西。確認後加 --yes 執行。）")
        return 0

    # ---- 執行前再檢查一次是否正在使用 ----
    rc = in_use_check(sid, pdirs, force)
    if rc:
        return rc

    snap = take_snapshot(sid, pdirs)  # 保護檢查用：刪除前的完整清單
    del REMOVED[:], REMOVED_EXACT[:]

    # ---- 執行：先刪 session 專屬項目，最後才改共用 memory ----
    for p in targets:
        remove_path(p)
    for paths, root, _ in bin_items:
        for p in paths:  # 先刪內容，最後才刪記錄原始路徑的檔
            remove_recycled(p, root)
    warns = apply_memory(sid, pdirs, targets)
    for pdir in pdirs:
        mem = os.path.join(pdir, "memory")
        idx = os.path.join(mem, "MEMORY.md")
        try:
            if os.path.isdir(mem) and not is_link(mem) and inside_claude(idx) \
                    and os.listdir(mem) == ["MEMORY.md"] and not read_text(idx).strip():
                REMOVED_EXACT.append(_key(idx))
                os.remove(idx)
        except (OSError, UnicodeDecodeError):
            pass
        for d in (mem, pdir):
            try:
                if os.path.isdir(d) and not is_link(d) and inside_claude(d):
                    os.rmdir(d)  # 非空會失敗 → 保留
                    REMOVED_EXACT.append(_key(d))
            except OSError:
                pass

    # ---- 驗證 ----
    left, _ = collect_targets(sid)
    left_bin = recycle_plan(sid)
    print("\n刪除完成。驗證：")
    print(f"  允許清單內仍存在的項目：{len(left)}")
    print(f"  {recycle_label()}內的相關項目：{len(left_bin)}")
    for p in left + [o for _, _, o in left_bin]:
        print(f"  ⚠ 仍存在：{p}")
    for w in warns:
        print(f"  ⚠ {w}")
    bad, foreign = protection_check(sid, pdirs, snap)
    if bad:
        return 8
    if foreign:
        return 9
    return 4 if (left or left_bin or warns) else 0


# ---------- 互動選單（方向鍵移動、Enter 勾選，不用打字） ----------
REV, DIM, BOLD, YEL, RST = "\x1b[7m", "\x1b[2m", "\x1b[1m", "\x1b[33m", "\x1b[0m"
_WIN_KEYS = {"H": "up", "P": "down", "K": "left", "M": "right",
             "I": "pgup", "Q": "pgdn", "G": "home", "O": "end"}
_ESC_KEYS = {"[A": "up", "[B": "down", "[D": "left", "[C": "right", "OA": "up", "OB": "down",
             "OD": "left", "OC": "right", "[5~": "pgup", "[6~": "pgdn", "[H": "home", "[F": "end",
             "OH": "home", "OF": "end", "[1~": "home", "[4~": "end", "[7~": "home", "[8~": "end"}


def _key_name(ch):
    if ch == "\x03":
        raise KeyboardInterrupt
    if ch in ("\r", "\n"):
        return "enter"
    if ch == " ":
        return "space"
    if ch in ("\x1b", "q", "Q"):
        return "quit"
    return ""


def read_key():
    """讀一個按鍵，回傳 up/down/left/right/pgup/pgdn/home/end/enter/space/quit 或空字串。"""
    if IS_WINDOWS:
        import msvcrt
        ch = msvcrt.getwch()
        if ch in ("\x00", "\xe0"):
            return _WIN_KEYS.get(msvcrt.getwch(), "")
        return _key_name(ch)
    import select
    import termios
    import tty
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        b = os.read(fd, 1)
        if b != b"\x1b":
            return _key_name(b.decode("latin-1"))
        seq = b""
        while select.select([fd], [], [], 0.05)[0]:
            seq += os.read(fd, 1)
            if len(seq) >= 2 and (seq[-1:].isalpha() or seq.endswith(b"~")):
                break
        return _ESC_KEYS.get(seq.decode("latin-1"), "") if seq else "quit"
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def _enable_ansi():
    """Windows 10+ 主控台要開啟 VT 模式才看得懂 ANSI 控制碼。"""
    if not IS_WINDOWS:
        return
    try:
        import ctypes
        k = ctypes.windll.kernel32
        h = k.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        if k.GetConsoleMode(h, ctypes.byref(mode)):
            k.SetConsoleMode(h, mode.value | 0x0004)
    except Exception:
        pass


def _width(s):
    return sum(0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)


def _fit(s, width):
    """依顯示寬度（中文算 2 格）截斷，避免換行把畫面弄亂。"""
    s = "".join(c if c.isprintable() else " " for c in str(s))
    if _width(s) <= width:
        return s
    out, w = "", 0
    for c in s:
        cw = _width(c)
        if w + cw > width - 3:
            break
        out, w = out + c, w + cw
    return out + "..."


def select_sessions(sessions, checked, read, out):
    """勾選畫面。回傳勾選的 session 清單；使用者離開回傳 None。checked 會就地更新。"""
    n = len(sessions)          # 第 n 列是「完成選擇」
    cur, top, msg = 0, 0, ""
    while True:
        cols, rows = shutil.get_terminal_size((100, 30))
        w = max(20, cols - 1)
        per = max(1, (rows - 9) // 2)
        if cur < top:
            top = cur
        elif cur >= top + per:
            top = min(cur, n) - per + 1
        top = max(0, min(top, n - per))
        lines = [BOLD + _fit("Claude Code session 刪除工具", w) + RST,
                 _fit("↑↓ 移動　Enter／空白鍵 勾選或取消　選好後移到最下面「完成選擇」按 Enter　Esc／q 離開", w),
                 DIM + _fit(f"資料位置：{CLAUDE}　共 {n} 個 session（新到舊）", w) + RST,
                 DIM + (f"  ↑ 上面還有 {top} 個" if top else "") + RST]
        for i in range(top, min(n, top + per)):
            s = sessions[i]
            box = "[x]" if s["id"] in checked else "[ ]"
            tag = "（使用中，不能刪）" if s["_age"] < HARD_RECENT else \
                  "（10 分鐘內有寫入）" if s["_age"] < SOFT_RECENT else ""
            l1 = _fit(f"{'>' if i == cur else ' '} {box} {s['title']}{tag}", w)
            l2 = _fit(f"      {s['id']}　{fmt_time(s['mtime'])}　{fmt_size(s['size'])}　{s['cwd'] or ''}", w)
            lines += [(REV + l1 + RST) if i == cur else l1, DIM + l2 + RST]
        rest = n - min(n, top + per)
        lines.append(DIM + (f"  ↓ 下面還有 {rest} 個" if rest else "") + RST)
        done = _fit(f"{'>' if cur == n else ' '} [ 完成選擇，下一步 → ]　已勾選 {len(checked)} 個", w)
        lines += ["", (REV + done + RST) if cur == n else BOLD + done + RST, YEL + _fit(msg, w) + RST]
        out.write("\x1b[H\x1b[2J" + "\n".join(lines))
        out.flush()

        k, msg = read(), ""
        if k == "up":
            cur = (cur - 1) % (n + 1)
        elif k == "down":
            cur = (cur + 1) % (n + 1)
        elif k == "pgup":
            cur = max(0, cur - per)
        elif k == "pgdn":
            cur = min(n, cur + per)
        elif k == "home":
            cur = 0
        elif k == "end":
            cur = n
        elif k == "quit":
            return None
        elif k in ("enter", "space") and cur < n:
            s = sessions[cur]
            if s["id"] in checked:
                checked.discard(s["id"])
            elif s["_age"] < HARD_RECENT:
                msg = "這個 session 2 分鐘內還有寫入，正在使用中，不能刪。"
            else:
                checked.add(s["id"])
        elif k == "enter" and cur == n:
            if checked:
                return [s for s in sessions if s["id"] in checked]
            msg = "還沒有勾選任何 session（在 session 上按 Enter 勾選）。"


def choose(options, default, read, out):
    """單行選擇：←→（或 ↑↓）切換，Enter 確定；回傳選項索引，Esc／q 回傳 None。"""
    cur = default
    out.write("\x1b[?25l")
    try:
        while True:
            out.write("\r\x1b[2K" + "　".join(f"{REV} {o} {RST}" if i == cur else f" {o} "
                                             for i, o in enumerate(options)))
            out.flush()
            k = read()
            if k in ("left", "up"):
                cur = (cur - 1) % len(options)
            elif k in ("right", "down"):
                cur = (cur + 1) % len(options)
            elif k == "enter":
                return cur
            elif k == "quit":
                return None
    finally:
        out.write("\x1b[?25h\n")
        out.flush()


RESULT_TEXT = {
    0: "✔ 已刪除，保護檢查通過",
    4: "⚠ 已刪除，但有殘留或共用 memory 沒改到（見上方）",
    8: "✖ 保護檢查失敗：刪到不該刪的東西（見上方）",
    9: "⚠ 已刪除；刪除期間有其他程式移除了檔案（不是本工具刪的，見上方）",
}


def interactive(read=None, out=None):
    if read is None:
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            print("互動選單要在終端機視窗裡執行。也可以用命令列模式：list／find／delete（見下方說明）。")
            print(__doc__)
            return 2
        read = read_key
    out = out or sys.stdout
    _enable_ansi()
    sessions = sorted(all_sessions(), key=lambda x: -x["mtime"])
    if not sessions:
        print(f"{PROJECTS} 底下沒有任何 session。")
        return 1
    for s in sessions:
        s["_age"] = time.time() - newest_mtime(session_paths(s["id"], [s["project_dir"]]))

    checked = set()
    while True:
        out.write("\x1b[?1049h\x1b[?25l")   # 切到暫用畫面，離開時還原原本的終端機內容
        try:
            picked = select_sessions(sessions, checked, read, out)
        finally:
            out.write("\x1b[?25h\x1b[?1049l")
            out.flush()
        if picked is None:
            print("已離開，沒有刪除任何東西。")
            return 0

        # ---- 預演：列出每個 session 會刪什麼 ----
        print(f"{BOLD}已勾選 {len(picked)} 個 session，以下是會永久刪除／修改的項目：{RST}")
        ok = []
        for i, s in enumerate(picked, 1):
            print(f"\n{'=' * 60}\n({i}/{len(picked)})")
            try:
                rc = cmd_delete(s["id"], False, True, dry_note=False)
            except Unsafe as e:
                print(f"✖ 中止：{e}")
                rc = 7
            if rc:
                print(f"{YEL}✖ 這個 session 無法刪除，執行時會略過。{RST}")
                continue
            if s["_age"] < SOFT_RECENT:
                print(f"{YEL}⚠ 這個 session 10 分鐘內有寫入，請確認它沒有在任何 Claude Code 視窗開著。{RST}")
            ok.append(s)
        print("=" * 60)
        if not ok:
            print("\n勾選的 session 都無法刪除。")
            choice = choose(["回到清單重選", "離開"], 0, read, out)
            if choice == 0:
                continue
            print("已離開，沒有刪除任何東西。")
            return 0
        print(f"\n{BOLD}{YEL}⚠ 刪除是永久的，無法復原。{RST}")
        print(f"{BOLD}以上 {len(ok)} 個 session 的清單全部確認過了嗎？{RST}（←→ 選擇，Enter 確定）")
        choice = choose(["是，開始刪除", "否，回到清單", "離開"], 1, read, out)
        if choice == 0:
            break
        if choice == 1:
            continue
        print("已離開，沒有刪除任何東西。")
        return 0

    # ---- 執行 ----
    results = []
    for i, s in enumerate(ok, 1):
        print(f"\n{'=' * 60}\n刪除中 ({i}/{len(ok)})")
        try:
            rc = cmd_delete(s["id"], True, True)
        except Unsafe as e:
            print(f"✖ 中止：{e}")
            rc = 7
        results.append((s, rc))
    print(f"\n{'=' * 60}\n{BOLD}結果：{RST}")
    for s, rc in results:
        print(f"  {RESULT_TEXT.get(rc, f'✖ 未完成（代碼 {rc}）')}　{s['title']}　{s['id']}")
    if all(rc == 0 for _, rc in results):
        print("\n保護檢查全部通過：沒有刪到其他 session（含同專案資料夾內的）與全域資料。")
        return 0
    return max(rc for _, rc in results)


def main(argv):
    for s in (sys.stdout, sys.stderr):  # 避免 Windows cp950 主控台印中文/符號出錯
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    try:
        if not argv:
            return interactive()
        if argv[0] == "list":
            return cmd_list()
        if argv[0] == "find" and len(argv) >= 2:
            return cmd_find(" ".join(a for a in argv[1:] if not a.startswith("--")))
        if argv[0] == "delete" and len(argv) >= 2:
            return cmd_delete(argv[1].strip().lower(), "--yes" in argv, "--force" in argv)
        print(__doc__)
        return 2
    except Unsafe as e:
        print(f"✖ 中止：{e}")
        return 7
    except KeyboardInterrupt:
        print("\n已取消。")
        return 130


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
