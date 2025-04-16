#!/usr/bin/env python3
"""
WSL bridge for Antigravity Conversation Manager (Windows host -> WSL guest).

Executes read/rename/delete operations natively inside WSL (`wsl -u <user>`)
using Python 3 so SQLite WAL/SHM locking stays on native Linux filesystems
instead of 9P UNC paths, and launches new CMD windows running `wsl -u <user>`
directly into `agy -r <conversation-id>`.
"""

import base64
import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

WSL_USER = "ting"
WSL_SOURCE_KEY = "wsl"
WSL_SOURCE_LABEL = f"WSL ({WSL_USER})"

WSL_SOURCE_LABELS = {
    "antigravity-cli": "WSL (agy CLI)",
    "antigravity": "WSL (Antigravity App)",
    "antigravity-ide": "WSL (Antigravity IDE)",
}


def find_wsl_executable() -> Optional[str]:
    if sys.platform != "win32":
        return None
    return shutil.which("wsl.exe") or shutil.which("wsl")


def _run_wsl_python(
    script: str,
    payload: Optional[Dict[str, Any]] = None,
    user: str = WSL_USER,
    timeout: int = 20,
) -> Tuple[bool, str]:
    wsl_exe = find_wsl_executable()
    if not wsl_exe:
        return False, "找不到 wsl.exe"

    stdin_data = json.dumps(payload or {}, ensure_ascii=False)
    b64 = base64.b64encode(script.encode("utf-8")).decode("ascii")
    runner = f"import base64; exec(compile(base64.b64decode('{b64}').decode('utf-8'), '<wsl>', 'exec'))"
    try:
        proc = subprocess.run(
            [wsl_exe, "-u", user, "--", "python3", "-c", runner],
            input=stdin_data,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired:
        return False, "WSL 執行逾時"
    except OSError as e:
        return False, f"無法呼叫 WSL：{e}"

    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()
        return False, err or f"WSL 回傳錯誤碼 {proc.returncode}"
    return True, proc.stdout


_WSL_SCAN_SCRIPT = r"""
import json, os, re, sqlite3, sys
from pathlib import Path
from urllib.parse import unquote

TITLE_RE = re.compile(r'title\s*:\s*"((?:[^"\\]|\\.)*)"')
SOURCES = [
    ("antigravity-cli", "WSL (agy CLI)"),
    ("antigravity", "WSL (Antigravity App)"),
    ("antigravity-ide", "WSL (Antigravity IDE)"),
]

def unescape_pbtxt(raw):
    if re.search(r'\\[0-7]{3}', raw):
        raw_bytes = bytearray()
        i = 0
        while i < len(raw):
            if raw[i] == '\\' and i + 3 < len(raw) and all(c in '01234567' for c in raw[i + 1:i + 4]):
                raw_bytes.append(int(raw[i + 1:i + 4], 8))
                i += 4
            elif raw[i] == '\\' and i + 1 < len(raw):
                nxt = raw[i + 1]
                mapping = {'"': b'"', '\\': b'\\', 'n': b'\n', 't': b'\t', 'r': b'\r'}
                raw_bytes.extend(mapping.get(nxt, nxt.encode('utf-8')))
                i += 2
            else:
                raw_bytes.extend(raw[i].encode('utf-8'))
                i += 1
        try:
            return raw_bytes.decode('utf-8')
        except UnicodeDecodeError:
            pass
    return (
        raw.replace(r'\"', '"')
           .replace(r'\\', '\\')
           .replace(r'\n', '\n')
           .replace(r'\t', '\t')
    )

def read_pbtxt_title(p):
    if not p.exists():
        return ""
    try:
        m = TITLE_RE.search(p.read_text(encoding="utf-8", errors="ignore"))
        return unescape_pbtxt(m.group(1)) if m else ""
    except OSError:
        return ""

def fmt_ws(raw_ws):
    if not raw_ws:
        return ""
    cleaned = raw_ws.strip().strip("[]").replace('"', "").replace("'", "")
    parts = [p.strip() for p in re.split(r"[\n,]+", cleaned) if p.strip()]
    out = []
    for p in parts:
        p = unquote(p)
        if p.lower().startswith("file:///"):
            p = "/" + p[8:].lstrip("/")
        elif p.lower().startswith("file://localhost/"):
            p = "/" + p[17:].lstrip("/")
        out.append(p)
    return "; ".join(out)

def load_summaries(db_path):
    res = {}
    if not db_path.exists():
        return res
    try:
        con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=2.0)
        parent_map = {}
        try:
            for cid, pid in con.execute("SELECT conversation_id, parent_id FROM conversation_parents").fetchall():
                if pid:
                    parent_map[cid] = pid
        except sqlite3.Error:
            pass
        try:
            rows = con.execute(
                "SELECT conversation_id, title, preview, workspace_uris, "
                "parent_conversation_id, nesting_depth, agent_name FROM conversation_summaries"
            ).fetchall()
            has_parent = True
        except sqlite3.Error:
            rows = con.execute(
                "SELECT conversation_id, title, preview, workspace_uris FROM conversation_summaries"
            ).fetchall()
            has_parent = False
        for row in rows:
            if has_parent:
                cid, title, preview, ws, parent_cid, nesting_depth, agent_name = row
            else:
                cid, title, preview, ws = row
                parent_cid, nesting_depth, agent_name = "", 0, ""
            t = (title or "").strip()
            if not t and preview:
                first = preview.strip().splitlines()[0].strip()
                t = (first[:80] + "...") if len(first) > 80 else first
            pid = (parent_cid or "").strip() or parent_map.get(cid, "")
            is_sub = bool(pid) or int(nesting_depth or 0) > 0 or bool((agent_name or "").strip())
            res[cid] = (t, fmt_ws(ws or ""), is_sub, pid)
        for cid, pid in parent_map.items():
            if cid not in res:
                res[cid] = ("", "", True, pid)
        con.close()
    except sqlite3.Error:
        pass
    return res

def dir_size(path):
    if not path.exists():
        return 0
    if path.is_file():
        try:
            return path.stat().st_size
        except OSError:
            return 0
    total = 0
    for r, _, files in os.walk(path):
        for f in files:
            try:
                total += (Path(r) / f).stat().st_size
            except OSError:
                pass
    return total

def conv_size(root, cid, db_path):
    total = 0
    for suffix in ("", "-wal", "-shm", ".done"):
        p = Path(str(db_path) + suffix) if suffix != ".done" else db_path.with_suffix(".done")
        if p.exists() and p.is_file():
            try:
                total += p.stat().st_size
            except OSError:
                pass
    ann = root / "annotations" / f"{cid}.pbtxt"
    if ann.exists():
        try:
            total += ann.stat().st_size
        except OSError:
            pass
    total += dir_size(root / "brain" / cid)
    return total

gemini = Path.home() / ".gemini"
summaries = {s: load_summaries(gemini / s / "conversation_summaries.db") for s, _ in SOURCES}
app_sum = summaries.get("antigravity", {})
merged = {}

for src_dir, src_label in SOURCES:
    root = gemini / src_dir
    cdir = root / "conversations"
    if not cdir.exists():
        continue
    seen = set()
    for entry in cdir.iterdir():
        if not entry.is_file() or entry.suffix not in (".db", ".pb"):
            continue
        cid = entry.stem
        if cid in seen:
            continue
        seen.add(cid)
        title = read_pbtxt_title(root / "annotations" / f"{cid}.pbtxt")
        ws = ""
        is_sub = False
        parent_id = ""
        s_info = summaries.get(src_dir, {}).get(cid)
        if s_info:
            if not title:
                title = s_info[0]
            ws = s_info[1]
            is_sub = is_sub or s_info[2]
            if not parent_id and s_info[3]:
                parent_id = s_info[3]
        if src_dir == "antigravity-ide":
            if not title:
                title = read_pbtxt_title(gemini / "antigravity" / "annotations" / f"{cid}.pbtxt")
            if cid in app_sum:
                if not title:
                    title = app_sum[cid][0]
                if not ws:
                    ws = app_sum[cid][1]
                is_sub = is_sub or app_sum[cid][2]
                if not parent_id and app_sum[cid][3]:
                    parent_id = app_sum[cid][3]
        sz = conv_size(root, cid, entry)
        try:
            mtime = entry.stat().st_mtime
        except OSError:
            mtime = 0.0
        if cid in merged:
            ex = merged[cid]
            ex["sources"].append([f"wsl:{src_dir}", src_label, str(entry)])
            ex["size_bytes"] += sz
            if mtime > ex["last_modified"]:
                ex["last_modified"] = mtime
            if (not ex["title"] or ex["title"] == "(無標題)") and title:
                ex["title"] = title
            if not ex["workspace"] and ws:
                ex["workspace"] = ws
            if is_sub:
                ex["is_subagent"] = True
            if not ex["parent_id"] and parent_id:
                ex["parent_id"] = parent_id
        else:
            merged[cid] = {
                "conv_id": cid,
                "sources": [[f"wsl:{src_dir}", src_label, str(entry)]],
                "title": title or "(無標題)",
                "workspace": ws,
                "size_bytes": sz,
                "last_modified": mtime,
                "is_subagent": is_sub,
                "parent_id": parent_id,
            }

print(json.dumps({
    "distro": os.environ.get("WSL_DISTRO_NAME", ""),
    "home": str(Path.home()),
    "items": list(merged.values()),
}, ensure_ascii=False))
"""


_WSL_RENAME_SCRIPT = r"""
import json, re, sqlite3, sys
from pathlib import Path

TITLE_RE = re.compile(r'title\s*:\s*"((?:[^"\\]|\\.)*)"')
data = json.loads(sys.stdin.read())
conv_id = data["conv_id"]
new_title = data["new_title"]
raw_dirs = [d.replace("wsl:", "", 1) for d in data["source_dirs"]]

gemini = Path.home() / ".gemini"
targets = [d for d in ("antigravity-cli", "antigravity") if d in raw_dirs]
note = ""
if not targets and "antigravity-ide" in raw_dirs:
    if (gemini / "antigravity").exists():
        targets = ["antigravity"]
        note = "（已同步寫入 WSL antigravity 的標題索引）"
    else:
        print(json.dumps({"ok": False, "msg": "WSL antigravity-ide 沒有獨立的 annotations 目錄。"}, ensure_ascii=False))
        sys.exit(0)

escaped = new_title.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "")
new_field = f'title:"{escaped}"'
db_warnings = []

for t in targets:
    root = gemini / t
    ann = root / "annotations" / f"{conv_id}.pbtxt"
    try:
        ann.parent.mkdir(parents=True, exist_ok=True)
        if ann.exists():
            content = ann.read_text(encoding="utf-8", errors="ignore")
            if TITLE_RE.search(content):
                updated = TITLE_RE.sub(new_field, content, count=1)
            else:
                sep = "\n" if content and not content.endswith("\n") else ""
                updated = f"{content}{sep}{new_field}\n"
        else:
            updated = f"{new_field}\n"
        ann.write_text(updated, encoding="utf-8")
    except OSError as e:
        print(json.dumps({"ok": False, "msg": f"寫入 {ann} 失敗：{e}"}, ensure_ascii=False))
        sys.exit(0)

    db = root / "conversation_summaries.db"
    if db.exists():
        try:
            con = sqlite3.connect(str(db), timeout=2.0)
            con.execute("UPDATE conversation_summaries SET title = ? WHERE conversation_id = ?", (new_title, conv_id))
            con.commit()
            con.close()
        except sqlite3.Error as e:
            db_warnings.append(f"{t}: {e}")

if db_warnings:
    msg = f"已更新 WSL annotation 標題{note}，但 summaries DB 暫時被鎖定：{'; '.join(db_warnings)}"
else:
    msg = f"已重新命名 WSL 對話為「{new_title}」{note}"
print(json.dumps({"ok": True, "msg": msg}, ensure_ascii=False))
"""


_WSL_DELETE_SCRIPT = r"""
import json, os, shutil, sqlite3, subprocess, sys
from pathlib import Path

data = json.loads(sys.stdin.read())
conv_id = data["conv_id"]
sources = data["sources"]  # [[src_dir, src_label, linux_db_path], ...]
delete_brain = bool(data.get("delete_brain", True))

gemini = Path.home() / ".gemini"
errors = []

def find_agy():
    exe = shutil.which("agy")
    if exe:
        return exe
    extra = os.pathsep.join([str(Path.home() / ".local" / "bin"), "/usr/local/bin", "/usr/bin"])
    return shutil.which("agy", path=extra)

for raw_src_dir, src_label, db_str in sources:
    src_dir = raw_src_dir.replace("wsl:", "", 1)
    root = gemini / src_dir
    db_path = Path(db_str)

    if src_dir == "antigravity-cli":
        agy_exe = find_agy()
        if agy_exe:
            try:
                proc = subprocess.run(
                    [agy_exe, "conversations", "clean", "-y", conv_id],
                    capture_output=True, text=True, timeout=15
                )
                if proc.returncode != 0 and proc.stderr.strip():
                    errors.append(f"[{src_label}] agy clean: {proc.stderr.strip()}")
            except Exception as e:
                errors.append(f"[{src_label}] agy clean 執行失敗: {e}")

    for p in [
        db_path,
        Path(str(db_path) + "-wal"),
        Path(str(db_path) + "-shm"),
        db_path.with_suffix(".done"),
        root / "annotations" / f"{conv_id}.pbtxt",
    ]:
        if p.exists():
            try:
                p.unlink()
            except OSError as e:
                errors.append(f"[{src_label}] 無法刪除 {p.name}: {e}")

    if delete_brain:
        brain_dir = root / "brain" / conv_id
        if brain_dir.exists():
            try:
                shutil.rmtree(brain_dir)
            except OSError as e:
                errors.append(f"[{src_label}] 無法刪除 brain 資料夾: {e}")

    sum_db = root / "conversation_summaries.db"
    if sum_db.exists():
        try:
            con = sqlite3.connect(str(sum_db), timeout=2.0)
            con.execute("DELETE FROM conversation_summaries WHERE conversation_id = ?", (conv_id,))
            try:
                con.execute("DELETE FROM conversations_fts WHERE conversation_id = ?", (conv_id,))
            except sqlite3.Error:
                pass
            con.commit()
            con.close()
        except sqlite3.Error as e:
            errors.append(f"[{src_label}] DB 索引未更新: {e}")

if errors:
    print(json.dumps({"ok": False, "msg": "; ".join(errors)}, ensure_ascii=False))
else:
    print(json.dumps({"ok": True, "msg": "已刪除"}, ensure_ascii=False))
"""


def scan_wsl_raw(user: str = WSL_USER) -> Tuple[bool, str, Dict[str, Any]]:
    """Scan conversations inside WSL. Returns (ok, error_msg, parsed_json)."""
    ok, out = _run_wsl_python(_WSL_SCAN_SCRIPT, user=user, timeout=20)
    if not ok:
        return False, out, {}
    try:
        parsed = json.loads(out)
        return True, "", parsed
    except json.JSONDecodeError as e:
        return False, f"解析 WSL 回傳資料失敗：{e}", {}


def rename_wsl(
    conv_id: str,
    source_dirs: List[str],
    new_title: str,
    user: str = WSL_USER,
) -> Tuple[bool, str]:
    ok, out = _run_wsl_python(
        _WSL_RENAME_SCRIPT,
        payload={"conv_id": conv_id, "source_dirs": source_dirs, "new_title": new_title},
        user=user,
        timeout=15,
    )
    if not ok:
        return False, f"WSL 重新命名失敗：{out}"
    try:
        res = json.loads(out)
        return bool(res.get("ok")), str(res.get("msg", ""))
    except json.JSONDecodeError as e:
        return False, f"解析 WSL 回傳失敗：{e}"


def delete_wsl(
    conv_id: str,
    sources: List[Tuple[str, str, str]],
    delete_brain: bool = True,
    user: str = WSL_USER,
) -> Tuple[bool, str]:
    ok, out = _run_wsl_python(
        _WSL_DELETE_SCRIPT,
        payload={
            "conv_id": conv_id,
            "sources": [[s, l, p] for s, l, p in sources],
            "delete_brain": delete_brain,
        },
        user=user,
        timeout=25,
    )
    if not ok:
        return False, f"WSL 刪除失敗：{out}"
    try:
        res = json.loads(out)
        return bool(res.get("ok")), str(res.get("msg", ""))
    except json.JSONDecodeError as e:
        return False, f"解析 WSL 回傳失敗：{e}"


def _first_posix_workspace(workspace_str: str) -> Optional[str]:
    if not workspace_str:
        return None
    for part in workspace_str.split(";"):
        p = part.strip()
        if p.startswith("/"):
            return p
    return None


def open_wsl_in_cmd(conv_id: str, workspace: str = "", user: str = WSL_USER) -> Tuple[bool, str]:
    """Open a new Windows CMD window entering `wsl -u <user>` and `agy -r <conv_id>`."""
    wsl_exe = find_wsl_executable()
    if not wsl_exe:
        return False, "找不到 wsl.exe，請確認 Windows 已安裝 WSL。"

    ws = _first_posix_workspace(workspace)
    run_agy = f"agy -r {shlex.quote(conv_id)}"
    if ws:
        bash_cmd = f"(cd {shlex.quote(ws)} 2>/dev/null || true); {run_agy}; exec bash -l"
        ws_note = f"（工作目錄：{ws}）"
    else:
        bash_cmd = f"{run_agy}; exec bash -l"
        ws_note = ""

    try:
        subprocess.Popen(
            ["cmd.exe", "/k", wsl_exe, "-u", user, "--", "bash", "-lic", bash_cmd],
            creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
        )
        return True, f"已開啟新 CMD 視窗並進入 WSL ({user}) 對話 {conv_id}{ws_note}"
    except OSError as e:
        return False, f"啟動 WSL CMD 失敗：{e}"


def open_wsl_folder_in_explorer(distro: str, linux_path: str) -> Tuple[bool, str]:
    """Open Windows Explorer pointing at a WSL file/folder via \\\\wsl.localhost\\<distro>."""
    if not distro:
        return False, "無法取得 WSL 發行版名稱（WSL_DISTRO_NAME）。"
    rel = linux_path.lstrip("/").replace("/", "\\")
    unc = f"\\\\wsl.localhost\\{distro}\\{rel}"
    parent_unc = str(Path(unc).parent)
    try:
        if os.path.exists(unc):
            subprocess.Popen(["explorer", "/select,", unc])
        else:
            subprocess.Popen(["explorer", parent_unc])
        return True, f"已開啟 WSL 資料夾：{parent_unc}"
    except OSError as e:
        return False, f"開啟 WSL 資料夾失敗：{e}"
