#!/usr/bin/env python3
"""
Antigravity Conversation Manager (Cross-platform GUI: Windows / Ubuntu)
Lists, searches, renames, migrates, and multi-deletes conversations across:
  - Antigravity CLI  (~/.gemini/antigravity-cli)
  - Antigravity App  (~/.gemini/antigravity)
  - Antigravity IDE  (~/.gemini/antigravity-ide)

Uses Python standard library only (tkinter, sqlite3).
"""

import getpass
import os
import re
import shlex
import shutil
import sqlite3
import subprocess
import sys
import threading
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import unquote

try:
    import wsl_conversations as wsl_bridge
except ImportError:
    wsl_bridge = None  # type: ignore[assignment]

try:
    import tkinter as tk
    from tkinter import messagebox, simpledialog, ttk
except ModuleNotFoundError as exc:
    if sys.platform != "win32":
        sys.stderr.write(
            "找不到 tkinter 模組。在 Ubuntu 上請先安裝：\n"
            "  sudo apt update && sudo apt install -y python3-tk\n"
        )
        sys.exit(1)
    raise exc

if sys.platform == "win32":
    GEMINI_ROOT = Path(os.path.expandvars(r"%USERPROFILE%\.gemini"))
    LOCALAPPDATA = Path(os.path.expandvars(r"%LOCALAPPDATA%"))
    ANTIGRAVITY_APP_EXE = LOCALAPPDATA / "Programs" / "antigravity" / "Antigravity.exe"
    ANTIGRAVITY_IDE_EXE = LOCALAPPDATA / "Programs" / "Antigravity IDE" / "Antigravity IDE.exe"
else:
    GEMINI_ROOT = Path.home() / ".gemini"
    LOCALAPPDATA = Path.home() / ".local" / "share"
    ANTIGRAVITY_APP_EXE = Path("/usr/bin/antigravity")
    ANTIGRAVITY_IDE_EXE = Path("/usr/bin/antigravity-ide")

SOURCES = [
    ("antigravity-cli", "agy CLI"),
    ("antigravity", "Antigravity App"),
    ("antigravity-ide", "Antigravity IDE"),
]

TITLE_RE = re.compile(r'title\s*:\s*"((?:[^"\\]|\\.)*)"')


@dataclass
class ConversationItem:
    conv_id: str                                   # UUID
    sources: List[Tuple[str, str, Path]] = field(default_factory=list)  # [(source_dir, source_label, db_path)]
    title: str = ""
    workspace: str = ""
    size_bytes: int = 0
    last_modified: datetime = field(default_factory=lambda: datetime.fromtimestamp(0))
    is_wsl_item: bool = False
    wsl_distro: str = ""
    wsl_paths: Dict[str, str] = field(default_factory=dict)  # {source_dir: "/home/.../id.db"}
    is_subagent: bool = False
    parent_id: str = ""

    @property
    def source_label(self) -> str:
        return ", ".join(label for _, label, _ in self.sources)

    @property
    def source_dirs(self) -> Set[str]:
        return {src_dir for src_dir, _, _ in self.sources}

    @property
    def primary_db_path(self) -> Path:
        return self.sources[0][2]

    @property
    def primary_wsl_path(self) -> str:
        if not self.sources:
            return ""
        src_dir = self.sources[0][0]
        return self.wsl_paths.get(src_dir, "")

    @property
    def size_mb(self) -> float:
        return self.size_bytes / (1024 * 1024)

    @property
    def modified_str(self) -> str:
        return self.last_modified.strftime("%Y-%m-%d %H:%M:%S")

    @property
    def uid(self) -> str:
        return f"wsl::{self.conv_id}" if self.is_wsl_item else self.conv_id


def unescape_pbtxt_string(raw: str) -> str:
    """Decode basic protobuf text format string escapes."""
    def _repl(match: re.Match) -> str:
        seq = match.group(0)
        if seq == r'\"':
            return '"'
        if seq == r'\\':
            return '\\'
        if seq == r'\n':
            return '\n'
        if seq == r'\t':
            return '\t'
        return seq

    # Handle octal byte escapes (e.g. \344\270\255 for UTF-8) if present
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
    return re.sub(r'\\["\\nt]', _repl, raw)


def escape_pbtxt_string(text: str) -> str:
    return text.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n').replace('\r', '')


def read_pbtxt_title(pbtxt_path: Path) -> Optional[str]:
    if not pbtxt_path.exists():
        return None
    try:
        content = pbtxt_path.read_text(encoding="utf-8", errors="ignore")
        m = TITLE_RE.search(content)
        if m:
            return unescape_pbtxt_string(m.group(1))
    except OSError:
        pass
    return None


def write_pbtxt_title(pbtxt_path: Path, new_title: str) -> None:
    pbtxt_path.parent.mkdir(parents=True, exist_ok=True)
    escaped = escape_pbtxt_string(new_title)
    new_field = f'title:"{escaped}"'
    if pbtxt_path.exists():
        content = pbtxt_path.read_text(encoding="utf-8", errors="ignore")
        if TITLE_RE.search(content):
            updated = TITLE_RE.sub(new_field, content, count=1)
        else:
            sep = "\n" if content and not content.endswith("\n") else ""
            updated = f"{content}{sep}{new_field}\n"
    else:
        updated = f"{new_field}\n"
    pbtxt_path.write_text(updated, encoding="utf-8")


def load_summaries_db(db_path: Path) -> Dict[str, Tuple[str, str, Optional[str], bool, str]]:
    """Return {conversation_id: (title_or_preview, workspace, last_modified_str, is_subagent, parent_id)}."""
    result: Dict[str, Tuple[str, str, Optional[str], bool, str]] = {}
    if not db_path.exists():
        return result
    try:
        con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=2.0)
        parent_map: Dict[str, str] = {}
        try:
            for cid, pid in con.execute("SELECT conversation_id, parent_id FROM conversation_parents").fetchall():
                if pid:
                    parent_map[cid] = pid
        except sqlite3.Error:
            pass

        try:
            cur = con.execute(
                "SELECT conversation_id, title, preview, workspace_uris, last_modified_time, "
                "parent_conversation_id, nesting_depth, agent_name "
                "FROM conversation_summaries"
            )
            rows = cur.fetchall()
            has_parent_cols = True
        except sqlite3.Error:
            cur = con.execute(
                "SELECT conversation_id, title, preview, workspace_uris, last_modified_time "
                "FROM conversation_summaries"
            )
            rows = cur.fetchall()
            has_parent_cols = False

        for row in rows:
            if has_parent_cols:
                cid, title, preview, ws, lmt, parent_cid, nesting_depth, agent_name = row
            else:
                cid, title, preview, ws, lmt = row
                parent_cid, nesting_depth, agent_name = "", 0, ""
            ws_clean = format_workspace(ws or "")
            display_title = (title or "").strip()
            if not display_title and preview:
                first_line = preview.strip().splitlines()[0].strip()
                display_title = (first_line[:80] + "...") if len(first_line) > 80 else first_line
            pid = (parent_cid or "").strip() or parent_map.get(cid, "")
            is_sub = bool(pid) or int(nesting_depth or 0) > 0 or bool((agent_name or "").strip())
            result[cid] = (display_title, ws_clean, lmt, is_sub, pid)

        for cid, pid in parent_map.items():
            if cid not in result:
                result[cid] = ("", "", None, True, pid)

        con.close()
    except sqlite3.Error:
        pass
    return result


def format_workspace(raw_ws: str) -> str:
    if not raw_ws:
        return ""
    # workspace_uris may be JSON array or newline/comma separated file:/// URIs
    cleaned = raw_ws.strip().strip("[]").replace('"', "").replace("'", "")
    parts = [p.strip() for p in re.split(r"[\n,]+", cleaned) if p.strip()]
    out = []
    for p in parts:
        p = unquote(p)
        if sys.platform == "win32":
            if p.lower().startswith("file:///"):
                p = p[8:]
            p = p.replace("/", "\\")
        else:
            if p.lower().startswith("file:///"):
                p = "/" + p[8:].lstrip("/")
            elif p.lower().startswith("file://localhost/"):
                p = "/" + p[17:].lstrip("/")
        out.append(p)
    return "; ".join(out)


def dir_size(path: Path) -> int:
    total = 0
    if not path.exists():
        return 0
    if path.is_file():
        try:
            return path.stat().st_size
        except OSError:
            return 0
    for root, _, files in os.walk(path):
        for f in files:
            try:
                total += (Path(root) / f).stat().st_size
            except OSError:
                pass
    return total


def calc_conversation_size(source_root: Path, conv_id: str, db_path: Path) -> int:
    total = 0
    # Main db + sidecar files
    for suffix in ("", "-wal", "-shm", ".done"):
        p = Path(str(db_path) + suffix) if suffix != ".done" else db_path.with_suffix(".done")
        if p.exists() and p.is_file():
            try:
                total += p.stat().st_size
            except OSError:
                pass
    # Annotation
    ann = source_root / "annotations" / f"{conv_id}.pbtxt"
    if ann.exists():
        try:
            total += ann.stat().st_size
        except OSError:
            pass
    # Brain directory
    brain = source_root / "brain" / conv_id
    if brain.exists():
        total += dir_size(brain)
    return total


def scan_all_conversations() -> List[ConversationItem]:
    merged: Dict[str, ConversationItem] = {}

    # Preload summaries from antigravity-cli and antigravity
    summaries_map: Dict[str, Dict[str, Tuple[str, str, Optional[str], bool, str]]] = {}
    for src_dir, _ in SOURCES:
        db = GEMINI_ROOT / src_dir / "conversation_summaries.db"
        summaries_map[src_dir] = load_summaries_db(db)

    app_summaries = summaries_map.get("antigravity", {})

    for src_dir, src_label in SOURCES:
        root = GEMINI_ROOT / src_dir
        conv_dir = root / "conversations"
        if not conv_dir.exists():
            continue

        seen_ids = set()
        for entry in conv_dir.iterdir():
            if not entry.is_file():
                continue
            if entry.suffix not in (".db", ".pb"):
                continue
            conv_id = entry.stem
            if conv_id in seen_ids:
                continue
            seen_ids.add(conv_id)

            # Title priority: own annotations/*.pbtxt -> own summaries DB -> (for IDE) app annotations/DB
            title = read_pbtxt_title(root / "annotations" / f"{conv_id}.pbtxt") or ""
            ws = ""
            is_sub = False
            parent_id = ""

            src_sum = summaries_map.get(src_dir, {}).get(conv_id)
            if src_sum:
                if not title:
                    title = src_sum[0]
                ws = src_sum[1]
                is_sub = is_sub or src_sum[3]
                if not parent_id and src_sum[4]:
                    parent_id = src_sum[4]

            if src_dir == "antigravity-ide":
                if not title:
                    title = read_pbtxt_title(GEMINI_ROOT / "antigravity" / "annotations" / f"{conv_id}.pbtxt") or ""
                if conv_id in app_summaries:
                    if not title:
                        title = app_summaries[conv_id][0]
                    if not ws:
                        ws = app_summaries[conv_id][1]
                    is_sub = is_sub or app_summaries[conv_id][3]
                    if not parent_id and app_summaries[conv_id][4]:
                        parent_id = app_summaries[conv_id][4]

            size_bytes = calc_conversation_size(root, conv_id, entry)
            try:
                mtime = datetime.fromtimestamp(entry.stat().st_mtime)
            except OSError:
                mtime = datetime.fromtimestamp(0)

            if conv_id in merged:
                existing = merged[conv_id]
                existing.sources.append((src_dir, src_label, entry))
                existing.size_bytes += size_bytes
                if mtime > existing.last_modified:
                    existing.last_modified = mtime
                if (not existing.title or existing.title == "(無標題)") and title:
                    existing.title = title
                if not existing.workspace and ws:
                    existing.workspace = ws
                if is_sub:
                    existing.is_subagent = True
                if not existing.parent_id and parent_id:
                    existing.parent_id = parent_id
            else:
                merged[conv_id] = ConversationItem(
                    conv_id=conv_id,
                    sources=[(src_dir, src_label, entry)],
                    title=title or "(無標題)",
                    workspace=ws,
                    size_bytes=size_bytes,
                    last_modified=mtime,
                    is_subagent=is_sub,
                    parent_id=parent_id,
                )

    items = list(merged.values())
    items.sort(key=lambda x: x.last_modified, reverse=True)
    return items


def scan_wsl_conversations() -> Tuple[bool, str, List[ConversationItem]]:
    """Scan conversations inside WSL (Windows host only)."""
    if sys.platform != "win32" or wsl_bridge is None:
        return True, "", []
    ok, err, parsed = wsl_bridge.scan_wsl_raw()
    if not ok:
        return False, err, []

    distro = str(parsed.get("distro", ""))
    items: List[ConversationItem] = []
    for raw in parsed.get("items", []):
        sources: List[Tuple[str, str, Path]] = []
        wsl_paths: Dict[str, str] = {}
        for s_dir, s_label, linux_path in raw.get("sources", []):
            sources.append((s_dir, s_label, Path(linux_path)))
            wsl_paths[s_dir] = linux_path
        if not sources:
            continue
        try:
            mtime = datetime.fromtimestamp(float(raw.get("last_modified", 0.0)))
        except (OSError, ValueError, TypeError):
            mtime = datetime.fromtimestamp(0)
        items.append(
            ConversationItem(
                conv_id=str(raw["conv_id"]),
                sources=sources,
                title=str(raw.get("title") or "(無標題)"),
                workspace=str(raw.get("workspace") or ""),
                size_bytes=int(raw.get("size_bytes") or 0),
                last_modified=mtime,
                is_wsl_item=True,
                wsl_distro=distro,
                wsl_paths=wsl_paths,
                is_subagent=bool(raw.get("is_subagent", False)),
                parent_id=str(raw.get("parent_id") or ""),
            )
        )
    items.sort(key=lambda x: x.last_modified, reverse=True)
    return True, "", items


def update_summary_db_title(db_path: Path, conv_id: str, new_title: str) -> Optional[str]:
    if not db_path.exists():
        return None
    try:
        con = sqlite3.connect(str(db_path), timeout=2.0)
        con.execute(
            "UPDATE conversation_summaries SET title = ? WHERE conversation_id = ?",
            (new_title, conv_id),
        )
        con.commit()
        con.close()
        return None
    except sqlite3.Error as e:
        return str(e)


def delete_summary_db_row(db_path: Path, conv_id: str) -> Optional[str]:
    if not db_path.exists():
        return None
    try:
        con = sqlite3.connect(str(db_path), timeout=2.0)
        con.execute("DELETE FROM conversation_summaries WHERE conversation_id = ?", (conv_id,))
        try:
            con.execute("DELETE FROM conversations_fts WHERE conversation_id = ?", (conv_id,))
        except sqlite3.Error:
            pass
        con.commit()
        con.close()
        return None
    except sqlite3.Error as e:
        return str(e)


def rename_conversation(item: ConversationItem, new_title: str) -> Tuple[bool, str]:
    if item.is_wsl_item:
        if wsl_bridge is None:
            return False, "缺少 wsl_conversations 模組。"
        return wsl_bridge.rename_wsl(item.conv_id, sorted(item.source_dirs), new_title)

    target_srcs: List[str] = [
        src_dir for src_dir in ("antigravity-cli", "antigravity") if src_dir in item.source_dirs
    ]
    note = ""
    if not target_srcs and "antigravity-ide" in item.source_dirs:
        if (GEMINI_ROOT / "antigravity").exists():
            target_srcs = ["antigravity"]
            note = "（已同步寫入 antigravity 的標題索引）"
        else:
            return False, "antigravity-ide 本身沒有獨立的 annotations 目錄，且找不到 antigravity 目錄。"

    db_warnings: List[str] = []
    for target_src in target_srcs:
        target_root = GEMINI_ROOT / target_src
        ann_path = target_root / "annotations" / f"{item.conv_id}.pbtxt"
        try:
            write_pbtxt_title(ann_path, new_title)
        except OSError as e:
            return False, f"寫入 {ann_path} 失敗：{e}"

        db_err = update_summary_db_title(target_root / "conversation_summaries.db", item.conv_id, new_title)
        if db_err:
            db_warnings.append(f"{target_src}: {db_err}")

    if db_warnings:
        return True, f"已更新 annotation 標題{note}，但 summaries DB 暫時被鎖定（重開 App 後會自動同步）：{'; '.join(db_warnings)}"
    return True, f"已重新命名為「{new_title}」{note}"


def get_first_valid_workspace(workspace_str: str) -> Optional[str]:
    if not workspace_str:
        return None
    for part in workspace_str.split(";"):
        p = part.strip()
        if p and Path(p).is_dir():
            return p
    return None


def _terminal_label() -> str:
    return "CMD" if sys.platform == "win32" else "終端機"


def _find_linux_executable(binary_name: str, extra_paths: List[Path]) -> Optional[str]:
    exe = shutil.which(binary_name)
    if exe:
        return exe
    extra_dirs = [str(p.parent) for p in extra_paths]
    # Use shutil.which with explicit path list so mocked shutil.which stays isolated in tests
    return shutil.which(binary_name, path=os.pathsep.join(extra_dirs))


def find_agy_executable() -> Optional[str]:
    exe = shutil.which("agy")
    if exe or sys.platform == "win32":
        return exe
    extra_dirs = [
        str(Path.home() / ".local" / "bin"),
        "/usr/local/bin",
        "/usr/bin",
    ]
    return shutil.which("agy", path=os.pathsep.join(extra_dirs))


def is_wsl() -> bool:
    """Return True when running inside Windows Subsystem for Linux (WSL)."""
    if sys.platform == "win32":
        return False
    if os.environ.get("WSL_DISTRO_NAME") or os.environ.get("WSL_INTEROP"):
        return True
    try:
        return "microsoft" in Path("/proc/version").read_text(encoding="utf-8", errors="ignore").lower()
    except OSError:
        return False


def _find_wsl_windows_exe(exe_name: str) -> Optional[str]:
    exe = shutil.which(exe_name)
    if exe:
        return exe
    extra_dirs: List[str] = ["/mnt/c/Windows/System32"]
    users_root = Path("/mnt/c/Users")
    if users_root.is_dir():
        try:
            user_dirs = list(users_root.iterdir())
        except OSError:
            user_dirs = []
        for user_dir in user_dirs:
            try:
                win_apps = user_dir / "AppData" / "Local" / "Microsoft" / "WindowsApps"
                if win_apps.is_dir():
                    extra_dirs.append(str(win_apps))
            except OSError:
                continue
    return shutil.which(exe_name, path=os.pathsep.join(extra_dirs))


def _is_xterm_family(term_exe: str) -> bool:
    try:
        real_name = Path(term_exe).resolve().name.lower()
    except OSError:
        real_name = Path(term_exe).name.lower()
    return real_name in ("xterm", "uxterm", "lxterm", "koi8rxterm")


def build_linux_terminal_cmd(
    agy_exe: str, conv_id: str, valid_ws: Optional[str]
) -> Optional[Tuple[str, List[str]]]:
    """Find an available Ubuntu/WSL console and build argv to run `agy -r <conv_id>`."""
    shell_bin = os.environ.get("SHELL") or shutil.which("bash") or "/bin/sh"
    shell_name = Path(shell_bin).name.lower()
    # Use login+interactive shell for bash/zsh so ~/.profile and ~/.bashrc are loaded
    shell_flag = "-lic" if shell_name in ("bash", "zsh") else "-c"
    exec_shell = f"{shlex.quote(shell_bin)} -l" if shell_name in ("bash", "zsh") else shlex.quote(shell_bin)
    # Avoid semicolons so terminals like wt.exe never split this command string
    run_part = f"({shlex.quote(agy_exe)} -r {shlex.quote(conv_id)} || true) && exec {exec_shell}"
    if valid_ws:
        shell_cmd = f"(cd {shlex.quote(valid_ws)} || true) && {run_part}"
    else:
        shell_cmd = run_part

    def _build_wsl_console_cmd() -> Optional[Tuple[str, List[str]]]:
        if not _find_wsl_windows_exe("wsl.exe"):
            return None
        wsl_args: List[str] = ["wsl.exe"]
        distro = os.environ.get("WSL_DISTRO_NAME", "").strip()
        if distro:
            wsl_args.extend(["-d", distro])
        current_user = os.environ.get("USER", "").strip()
        if not current_user:
            try:
                current_user = getpass.getuser()
            except Exception:
                current_user = ""
        if current_user:
            wsl_args.extend(["-u", current_user])
        if valid_ws:
            wsl_args.extend(["--cd", valid_ws])
        wsl_args.extend(["--", shell_bin, shell_flag, run_part])

        wt_exe = _find_wsl_windows_exe("wt.exe")
        if wt_exe:
            return (
                "Windows Terminal (Ubuntu)",
                [wt_exe, "-w", "new", "new-tab", "--title", "agy CLI", "--", *wsl_args],
            )

        cmd_exe = _find_wsl_windows_exe("cmd.exe")
        if cmd_exe:
            return "Ubuntu Console (WSL)", [cmd_exe, "/c", "start", "agy CLI", *wsl_args]
        return None

    def _build_for(term_name: str, term_exe: str) -> List[str]:
        base = Path(term_name).name
        if base == "gnome-terminal":
            cmd = [term_exe]
            if valid_ws:
                cmd.append(f"--working-directory={valid_ws}")
            cmd.extend(["--", shell_bin, shell_flag, shell_cmd])
            return cmd
        if base in ("ptyxis", "kgx"):
            cmd = [term_exe]
            if valid_ws:
                cmd.extend(["--working-directory", valid_ws])
            cmd.extend(["--", shell_bin, shell_flag, shell_cmd])
            return cmd
        if base == "konsole":
            cmd = [term_exe]
            if valid_ws:
                cmd.extend(["--workdir", valid_ws])
            cmd.extend(["-e", shell_bin, shell_flag, shell_cmd])
            return cmd
        if base in ("xfce4-terminal", "mate-terminal"):
            cmd = [term_exe]
            if valid_ws:
                cmd.append(f"--working-directory={valid_ws}")
            cmd.extend(["-x", shell_bin, shell_flag, shell_cmd])
            return cmd
        if base in ("qterminal", "lxterminal"):
            cmd = [term_exe]
            if valid_ws:
                cmd.extend(["--workdir", valid_ws])
            cmd.extend(["-e", shell_bin, shell_flag, shell_cmd])
            return cmd
        if base == "terminator":
            cmd = [term_exe]
            if valid_ws:
                cmd.extend(["--working-directory", valid_ws])
            cmd.extend(["-x", shell_bin, shell_flag, shell_cmd])
            return cmd
        if base == "tilix":
            cmd = [term_exe]
            if valid_ws:
                cmd.extend(["--working-directory", valid_ws])
            cmd.extend(["-e", f"{shell_bin} {shell_flag} {shlex.quote(shell_cmd)}"])
            return cmd
        if base == "kitty":
            cmd = [term_exe]
            if valid_ws:
                cmd.extend(["--directory", valid_ws])
            cmd.extend([shell_bin, shell_flag, shell_cmd])
            return cmd
        if base == "alacritty":
            cmd = [term_exe]
            if valid_ws:
                cmd.extend(["--working-directory", valid_ws])
            cmd.extend(["-e", shell_bin, shell_flag, shell_cmd])
            return cmd
        if base == "wezterm":
            cmd = [term_exe, "start"]
            if valid_ws:
                cmd.extend(["--cwd", valid_ws])
            cmd.extend(["--", shell_bin, shell_flag, shell_cmd])
            return cmd
        if _is_xterm_family(term_exe):
            return [
                term_exe,
                "-fa",
                "Ubuntu Mono",
                "-fs",
                "12",
                "-bg",
                "#1e1e1e",
                "-fg",
                "#f0f0f0",
                "-geometry",
                "120x35",
                "-e",
                shell_bin,
                shell_flag,
                shell_cmd,
            ]
        return [term_exe, "-e", shell_bin, shell_flag, shell_cmd]

    env_term = os.environ.get("TERMINAL", "").strip()
    if env_term:
        resolved = shutil.which(env_term)
        if resolved:
            return Path(env_term).name, _build_for(env_term, resolved)

    # On WSL, prefer native Windows Terminal / WSL Ubuntu console instead of legacy xterm/uxterm
    if is_wsl():
        wsl_console = _build_wsl_console_cmd()
        if wsl_console:
            return wsl_console

    candidates = (
        "gnome-terminal",
        "ptyxis",
        "kgx",
        "konsole",
        "xfce4-terminal",
        "mate-terminal",
        "qterminal",
        "lxterminal",
        "terminator",
        "tilix",
        "kitty",
        "alacritty",
        "wezterm",
        "x-terminal-emulator",
        "uxterm",
        "xterm",
    )
    for term_name in candidates:
        resolved = shutil.which(term_name)
        if resolved:
            return term_name, _build_for(term_name, resolved)
    return None


def open_in_agy_cli(item: ConversationItem) -> Tuple[bool, str]:
    agy_exe = find_agy_executable()
    if not agy_exe:
        return False, "找不到 agy 執行檔，請確認 agy 已加入系統 PATH。"
    valid_ws = get_first_valid_workspace(item.workspace)
    ws_note = f"（工作目錄：{valid_ws}）" if valid_ws else "（原工作目錄不存在，已於目前目錄啟動）"

    if sys.platform == "win32":
        try:
            subprocess.Popen(
                ["cmd.exe", "/k", agy_exe, "-r", item.conv_id],
                cwd=valid_ws if valid_ws else None,
                creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
            )
            return True, f"已開啟新 CMD 視窗並進入 agy CLI 對話 {item.conv_id}{ws_note}"
        except OSError as e:
            return False, f"啟動 CMD 失敗：{e}"

    term_info = build_linux_terminal_cmd(agy_exe, item.conv_id, valid_ws)
    if not term_info:
        return (
            False,
            "找不到可用的終端機程式（例如 gnome-terminal、konsole、xfce4-terminal、x-terminal-emulator、xterm）。",
        )
    term_name, term_cmd = term_info
    # When launching Windows executables from WSL (wt.exe/cmd.exe), pass cwd=None because wsl.exe --cd handles it
    popen_cwd = None if Path(term_cmd[0]).suffix.lower() == ".exe" else (valid_ws if valid_ws else None)
    try:
        subprocess.Popen(
            term_cmd,
            cwd=popen_cwd,
            start_new_session=True,
        )
        return True, f"已開啟新終端機（{term_name}）並進入 agy CLI 對話 {item.conv_id}{ws_note}"
    except OSError as e:
        return False, f"啟動終端機（{term_name}）失敗：{e}"


def open_in_desktop_app(item: ConversationItem) -> Tuple[bool, str]:
    if sys.platform == "win32":
        if ANTIGRAVITY_APP_EXE.exists():
            try:
                subprocess.Popen([str(ANTIGRAVITY_APP_EXE)])
                return True, "已啟動 Antigravity App（已複製標題/ID 至剪貼簿，可於 App 內按 Ctrl+K 快速定位此對話）"
            except OSError as e:
                return False, f"啟動 Antigravity App 失敗：{e}"
        try:
            os.startfile("antigravity://")  # type: ignore[attr-defined]
            return True, "已透過協定啟動 Antigravity App（已複製標題/ID 至剪貼簿）"
        except OSError as e:
            return False, f"找不到 Antigravity App（{ANTIGRAVITY_APP_EXE}）：{e}"

    exe: Optional[str] = None
    if ANTIGRAVITY_APP_EXE.exists():
        exe = str(ANTIGRAVITY_APP_EXE)
    else:
        exe = _find_linux_executable(
            "antigravity",
            [
                Path("/opt/antigravity/antigravity"),
                Path("/usr/share/antigravity/antigravity"),
                Path("/usr/local/bin/antigravity"),
                Path.home() / ".local" / "bin" / "antigravity",
            ],
        )
    if exe:
        try:
            subprocess.Popen([exe], start_new_session=True)
            return True, "已啟動 Antigravity App（已複製標題/ID 至剪貼簿，可於 App 內按 Ctrl+K 快速定位此對話）"
        except OSError as e:
            return False, f"啟動 Antigravity App 失敗：{e}"

    xdg_open = shutil.which("xdg-open")
    if xdg_open:
        try:
            subprocess.Popen([xdg_open, "antigravity://"], start_new_session=True)
            return True, "已透過協定啟動 Antigravity App（已複製標題/ID 至剪貼簿）"
        except OSError as e:
            return False, f"透過 xdg-open 啟動 Antigravity App 失敗：{e}"
    return False, f"找不到 Antigravity App（{ANTIGRAVITY_APP_EXE}），也找不到 xdg-open。"


def open_in_desktop_ide(item: ConversationItem) -> Tuple[bool, str]:
    valid_ws = get_first_valid_workspace(item.workspace)
    exe: Optional[str] = None
    if ANTIGRAVITY_IDE_EXE.exists():
        exe = str(ANTIGRAVITY_IDE_EXE)
    elif sys.platform == "win32":
        exe = shutil.which("antigravity-ide")
    else:
        exe = _find_linux_executable(
            "antigravity-ide",
            [
                Path("/opt/antigravity-ide/antigravity-ide"),
                Path("/usr/share/antigravity-ide/antigravity-ide"),
                Path("/usr/local/bin/antigravity-ide"),
                Path.home() / ".local" / "bin" / "antigravity-ide",
            ],
        )
    if not exe:
        return False, f"找不到 Antigravity IDE（{ANTIGRAVITY_IDE_EXE}）。"
    try:
        cmd = [exe, valid_ws] if valid_ws else [exe]
        if sys.platform == "win32":
            subprocess.Popen(cmd)
        else:
            subprocess.Popen(cmd, start_new_session=True)
        ws_note = f"並開啟工作目錄 {valid_ws}" if valid_ws else ""
        return True, f"已啟動 Antigravity IDE {ws_note}（已複製標題/ID 至剪貼簿，可於 IDE 內快速定位此對話）"
    except OSError as e:
        return False, f"啟動 Antigravity IDE 失敗：{e}"


def open_folder_for_path(target: Path) -> Tuple[bool, str]:
    if sys.platform == "win32":
        try:
            if target.exists():
                subprocess.Popen(["explorer", "/select,", str(target)])
            else:
                subprocess.Popen(["explorer", str(target.parent)])
            return True, f"已開啟所在資料夾：{target.parent}"
        except OSError as e:
            return False, f"開啟資料夾失敗：{e}"

    folder = target.parent
    if not folder.exists():
        return False, f"找不到資料夾：{folder}"

    # On Linux desktops (GNOME / KDE / Cinnamon / XFCE), try highlighting the file via D-Bus
    if target.exists():
        dbus_send = shutil.which("dbus-send")
        if dbus_send:
            try:
                proc = subprocess.run(
                    [
                        dbus_send,
                        "--session",
                        "--print-reply",
                        "--dest=org.freedesktop.FileManager1",
                        "/org/freedesktop/FileManager1",
                        "org.freedesktop.FileManager1.ShowItems",
                        f"array:string:{target.resolve().as_uri()}",
                        "string:",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=2,
                )
                if proc.returncode == 0:
                    return True, f"已在檔案管理員中顯示：{target}"
            except Exception:
                pass

    opener = (
        shutil.which("xdg-open")
        or shutil.which("nautilus")
        or shutil.which("dolphin")
        or shutil.which("thunar")
        or shutil.which("nemo")
        or shutil.which("pcmanfm")
    )
    if not opener:
        return False, f"找不到檔案管理員（xdg-open），請手動開啟：{folder}"
    try:
        subprocess.Popen([opener, str(folder)], start_new_session=True)
        return True, f"已開啟所在資料夾：{folder}"
    except OSError as e:
        return False, f"開啟資料夾失敗：{e}"


def backup_sqlite_db(src_db: Path, dst_db: Path) -> None:
    """Safely copy a SQLite database (including WAL changes) using sqlite3 backup API."""
    dst_db.parent.mkdir(parents=True, exist_ok=True)
    src_con = sqlite3.connect(f"file:{src_db}?mode=ro", uri=True, timeout=5.0)
    try:
        dst_con = sqlite3.connect(str(dst_db), timeout=5.0)
        try:
            src_con.backup(dst_con)
        finally:
            dst_con.close()
    finally:
        src_con.close()


def copy_summary_row_to_cli(conv_id: str, src_root: Path, cli_root: Path) -> Optional[str]:
    """Copy conversation_summaries row from source DB (or antigravity DB) into antigravity-cli DB."""
    src_db = src_root / "conversation_summaries.db"
    if not src_db.exists():
        alt_db = GEMINI_ROOT / "antigravity" / "conversation_summaries.db"
        if alt_db.exists():
            src_db = alt_db
        else:
            return None

    cli_db = cli_root / "conversation_summaries.db"
    if not cli_db.exists():
        return None

    try:
        src_con = sqlite3.connect(f"file:{src_db}?mode=ro", uri=True, timeout=3.0)
        src_con.row_factory = sqlite3.Row
        row = src_con.execute(
            "SELECT * FROM conversation_summaries WHERE conversation_id = ?",
            (conv_id,),
        ).fetchone()
        src_con.close()
        if not row:
            return None

        cli_con = sqlite3.connect(str(cli_db), timeout=3.0)
        cli_cols = [r[1] for r in cli_con.execute("PRAGMA table_info(conversation_summaries)").fetchall()]
        common_cols = [c for c in row.keys() if c in cli_cols]
        values = []
        for c in common_cols:
            if c == "app_data_dir":
                values.append("antigravity-cli")
            elif c == "source":
                values.append("")
            else:
                values.append(row[c])

        placeholders = ", ".join("?" for _ in common_cols)
        col_sql = ", ".join(f"`{c}`" for c in common_cols)
        cli_con.execute(
            f"INSERT OR REPLACE INTO conversation_summaries ({col_sql}) VALUES ({placeholders})",
            values,
        )
        cli_con.commit()
        cli_con.close()
        return None
    except sqlite3.Error as e:
        return str(e)


def migrate_to_agy_cli(item: ConversationItem, remove_source: bool = True) -> Tuple[bool, str]:
    """Copy or move an Antigravity App / IDE conversation into antigravity-cli."""
    if item.is_wsl_item:
        return False, "WSL 對話不支援使用此按鈕搬移至 Windows agy CLI。"
    if "antigravity-cli" in item.source_dirs:
        return False, "此對話已經存在於 agy CLI 中。"

    # Prefer antigravity (App) over antigravity-ide if both exist
    preferred: Optional[Tuple[str, str, Path]] = None
    for s in item.sources:
        if s[0] == "antigravity":
            preferred = s
            break
    if preferred is None:
        preferred = item.sources[0]

    src_dir, _, src_db_path = preferred
    src_root = GEMINI_ROOT / src_dir
    cli_root = GEMINI_ROOT / "antigravity-cli"

    dst_db_path = cli_root / "conversations" / f"{item.conv_id}{src_db_path.suffix}"
    if dst_db_path.exists():
        return False, f"目標檔案已存在：{dst_db_path}"

    # 1. Copy conversation DB safely
    try:
        if src_db_path.suffix == ".db":
            backup_sqlite_db(src_db_path, dst_db_path)
        else:
            dst_db_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_db_path, dst_db_path)
    except Exception as e:
        return False, f"複製對話資料庫失敗：{e}"

    # 2. Copy annotation (prefer source, fallback to antigravity)
    ann_src = src_root / "annotations" / f"{item.conv_id}.pbtxt"
    if not ann_src.exists():
        alt_ann = GEMINI_ROOT / "antigravity" / "annotations" / f"{item.conv_id}.pbtxt"
        if alt_ann.exists():
            ann_src = alt_ann
    if ann_src.exists():
        try:
            ann_dst = cli_root / "annotations" / f"{item.conv_id}.pbtxt"
            ann_dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ann_src, ann_dst)
        except OSError:
            pass

    # 3. Copy brain directory from all non-CLI sources (IDE first, then App so App overrides)
    cli_brain = cli_root / "brain" / item.conv_id
    ordered_srcs = sorted(item.sources, key=lambda x: 0 if x[0] == "antigravity-ide" else 1)
    for s_dir, _, _ in ordered_srcs:
        s_brain = GEMINI_ROOT / s_dir / "brain" / item.conv_id
        if s_brain.exists():
            try:
                shutil.copytree(s_brain, cli_brain, dirs_exist_ok=True)
            except OSError:
                pass

    # 4. Sync summary row into antigravity-cli/conversation_summaries.db
    warnings: List[str] = []
    db_err = copy_summary_row_to_cli(item.conv_id, src_root, cli_root)
    if db_err:
        warnings.append(f"CLI 摘要索引未即時更新（不影響 agy -r 進入）：{db_err}")

    # 5. Optionally remove original App / IDE copies
    if remove_source:
        del_ok, del_msg = delete_conversation(item, delete_brain=True)
        if not del_ok:
            warnings.append(f"已複製到 agy CLI，但刪除原來源時發生警告：{del_msg}")

    action_word = "已搬移" if remove_source else "已複製"
    if warnings:
        return True, f"{action_word}至 agy CLI（{'; '.join(warnings)}）"
    return True, f"{action_word}至 agy CLI"


def delete_conversation(item: ConversationItem, delete_brain: bool = True) -> Tuple[bool, str]:
    if item.is_wsl_item:
        if wsl_bridge is None:
            return False, "缺少 wsl_conversations 模組。"
        src_tuples = [
            (src_dir, src_label, item.wsl_paths.get(src_dir, str(db_path)))
            for src_dir, src_label, db_path in item.sources
        ]
        return wsl_bridge.delete_wsl(item.conv_id, src_tuples, delete_brain=delete_brain)

    errors: List[str] = []

    for src_dir, src_label, db_path in item.sources:
        root = GEMINI_ROOT / src_dir

        # For agy CLI, try official `agy conversations clean -y <id>` first
        if src_dir == "antigravity-cli":
            agy_exe = find_agy_executable()
            if agy_exe:
                try:
                    run_kwargs = {
                        "capture_output": True,
                        "text": True,
                        "timeout": 15,
                    }
                    if sys.platform == "win32":
                        run_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
                    proc = subprocess.run(
                        [agy_exe, "conversations", "clean", "-y", item.conv_id],
                        **run_kwargs,
                    )
                    if proc.returncode != 0 and proc.stderr.strip():
                        errors.append(f"[{src_label}] agy clean: {proc.stderr.strip()}")
                except Exception as e:
                    errors.append(f"[{src_label}] agy clean 執行失敗: {e}")

        # Ensure remaining files are cleaned up (for App, IDE, or CLI fallback)
        candidates = [
            db_path,
            Path(str(db_path) + "-wal"),
            Path(str(db_path) + "-shm"),
            db_path.with_suffix(".done"),
            root / "annotations" / f"{item.conv_id}.pbtxt",
        ]
        for p in candidates:
            if p.exists():
                try:
                    p.unlink()
                except OSError as e:
                    errors.append(f"[{src_label}] 無法刪除 {p.name}: {e}")

        if delete_brain:
            brain_dir = root / "brain" / item.conv_id
            if brain_dir.exists():
                try:
                    shutil.rmtree(brain_dir)
                except OSError as e:
                    errors.append(f"[{src_label}] 無法刪除 brain 資料夾: {e}")

        db_err = delete_summary_db_row(root / "conversation_summaries.db", item.conv_id)
        if db_err:
            errors.append(f"[{src_label}] DB 索引未更新（可能被開啟中的程式鎖定）: {db_err}")

    if errors:
        return False, "; ".join(errors)
    return True, "已刪除"


class ConversationManagerApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        if sys.platform != "win32":
            style = ttk.Style(self)
            if "clam" in style.theme_names():
                style.theme_use("clam")
        # Keep native OS titlebar blank (a single space prevents Tk from falling back to "tk")
        self.title(" ")
        self.geometry("1220x640")
        self.minsize(920, 480)

        self.all_items: List[ConversationItem] = []
        self.local_items: List[ConversationItem] = []
        self.wsl_items: List[ConversationItem] = []
        self.item_by_uid: Dict[str, ConversationItem] = {}
        self.sort_col = "modified"
        self.sort_reverse = True
        self._refresh_gen = 0
        self._wsl_loading = False
        self._wsl_error = ""
        self._wsl_supported = sys.platform == "win32" and wsl_bridge is not None

        self.source_vars: Dict[str, tk.BooleanVar] = {
            src_dir: tk.BooleanVar(value=True) for src_dir, _ in SOURCES
        }
        if self._wsl_supported:
            self.source_vars[wsl_bridge.WSL_SOURCE_KEY] = tk.BooleanVar(value=True)
        self.search_var = tk.StringVar()
        self.show_subagents_var = tk.BooleanVar(value=False)
        self.delete_brain_var = tk.BooleanVar(value=True)

        self._build_ui()
        self.refresh_data()

    def _build_ui(self) -> None:
        # App title row above filter bar (normal UI font, not bold, left-aligned)
        title_row = ttk.Frame(self, padding=(10, 8, 10, 0))
        title_row.pack(fill=tk.X)
        app_heading = (
            "Antigravity Conversation Manager (Windows + WSL)"
            if self._wsl_supported
            else "Antigravity Conversation Manager (CLI / App / IDE)"
        )
        ttk.Label(
            title_row,
            text=app_heading,
            anchor=tk.W,
        ).pack(side=tk.LEFT, fill=tk.X)

        # Top filter bar
        top = ttk.Frame(self, padding=(10, 8))
        top.pack(fill=tk.X)

        ttk.Label(top, text="來源篩選：").pack(side=tk.LEFT)
        for src_dir, src_label in SOURCES:
            cb = ttk.Checkbutton(
                top,
                text=src_label,
                variable=self.source_vars[src_dir],
                command=self.apply_filter,
            )
            cb.pack(side=tk.LEFT, padx=(0, 10))
        if self._wsl_supported:
            cb_wsl = ttk.Checkbutton(
                top,
                text=wsl_bridge.WSL_SOURCE_LABEL,
                variable=self.source_vars[wsl_bridge.WSL_SOURCE_KEY],
                command=self.apply_filter,
            )
            cb_wsl.pack(side=tk.LEFT, padx=(0, 10))

        ttk.Checkbutton(
            top,
            text="顯示子代理",
            variable=self.show_subagents_var,
            command=self.apply_filter,
        ).pack(side=tk.LEFT, padx=(4, 10))

        ttk.Label(top, text="搜尋：").pack(side=tk.LEFT, padx=(12, 4))
        search_entry = ttk.Entry(top, textvariable=self.search_var, width=32)
        search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.search_var.trace_add("write", lambda *_: self.apply_filter())

        ttk.Button(top, text="重新整理 (F5)", command=self.refresh_data).pack(side=tk.RIGHT, padx=(8, 0))

        # Main Treeview table
        table_frame = ttk.Frame(self, padding=(10, 0))
        table_frame.pack(fill=tk.BOTH, expand=True)

        cols = ("source", "title", "size", "modified", "id", "workspace")
        self.tree = ttk.Treeview(
            table_frame,
            columns=cols,
            show="headings",
            selectmode="extended",
        )

        col_specs = [
            ("source", "來源", 210, tk.W),
            ("title", "標題", 280, tk.W),
            ("size", "大小 (MB)", 90, tk.E),
            ("modified", "最後修改時間", 150, tk.CENTER),
            ("id", "Conversation ID", 260, tk.W),
            ("workspace", "工作目錄", 200, tk.W),
        ]
        for key, text, width, anchor in col_specs:
            self.tree.heading(key, text=text, command=lambda k=key: self.sort_by(k))
            self.tree.column(key, width=width, anchor=anchor, stretch=(key in ("title", "workspace")))

        self.tree.tag_configure("wsl", background="#eef5ff")

        vsb = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(table_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        # Bindings
        self.tree.bind("<Double-1>", lambda _e: self.on_open_conversation())
        self.tree.bind("<Return>", lambda _e: self.on_open_conversation())
        self.tree.bind("<Button-3>", self.on_right_click)
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self.update_status())
        self.bind("<F2>", lambda _e: self.on_rename())
        self.bind("<F5>", lambda _e: self.refresh_data())
        self.bind("<Delete>", lambda _e: self.on_delete())

        # Bottom action bar
        bottom = ttk.Frame(self, padding=(10, 8))
        bottom.pack(fill=tk.X)

        ttk.Button(bottom, text="開啟對話 (Enter)", command=self.on_open_conversation).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(bottom, text="搬移至 agy CLI", command=self.on_migrate_to_cli).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(bottom, text="重新命名 (F2)", command=self.on_rename).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(bottom, text="刪除選取項目 (Del)", command=self.on_delete).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(bottom, text="開啟所在資料夾", command=self.on_open_folder).pack(side=tk.LEFT, padx=(0, 12))

        ttk.Checkbutton(
            bottom,
            text="刪除時一併移除 brain 資料夾（Artifacts / Logs）",
            variable=self.delete_brain_var,
        ).pack(side=tk.LEFT)

        # Status bar
        self.status_var = tk.StringVar(value="就緒")
        status_bar = ttk.Label(self, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W, padding=(8, 3))
        status_bar.pack(fill=tk.X, side=tk.BOTTOM)

    def refresh_data(self) -> None:
        self._refresh_gen += 1
        gen = self._refresh_gen
        self.local_items = scan_all_conversations()
        self.all_items = list(self.local_items) + list(self.wsl_items)
        self.item_by_uid = {item.uid: item for item in self.all_items}

        if self._wsl_supported:
            self._wsl_loading = True
            self._wsl_error = ""
            self.apply_filter()
            threading.Thread(target=self._load_wsl_worker, args=(gen,), daemon=True).start()
        else:
            self.apply_filter()

    def _load_wsl_worker(self, gen: int) -> None:
        ok, err, wsl_items = scan_wsl_conversations()
        try:
            self.after(0, lambda: self._on_wsl_loaded(gen, ok, err, wsl_items))
        except (tk.TclError, RuntimeError):
            pass

    def _on_wsl_loaded(self, gen: int, ok: bool, err: str, wsl_items: List[ConversationItem]) -> None:
        if gen != self._refresh_gen:
            return
        self._wsl_loading = False
        if ok:
            self._wsl_error = ""
            self.wsl_items = wsl_items
        else:
            self._wsl_error = err
            self.wsl_items = []
        self.all_items = list(self.local_items) + list(self.wsl_items)
        self.item_by_uid = {item.uid: item for item in self.all_items}
        self.apply_filter()

    def apply_filter(self) -> None:
        kw = self.search_var.get().strip().lower()
        enabled_sources = {k for k, v in self.source_vars.items() if v.get()}
        wsl_enabled = (
            self.source_vars[wsl_bridge.WSL_SOURCE_KEY].get()
            if self._wsl_supported and wsl_bridge.WSL_SOURCE_KEY in self.source_vars
            else False
        )

        show_subagents = self.show_subagents_var.get()

        filtered = []
        for item in self.all_items:
            if item.is_subagent and not show_subagents:
                continue
            if item.is_wsl_item:
                if not wsl_enabled:
                    continue
            else:
                if not (item.source_dirs & enabled_sources):
                    continue
            if kw:
                haystack = f"{item.source_label} {item.title} {item.conv_id} {item.workspace}".lower()
                if kw not in haystack:
                    continue
            filtered.append(item)

        self._sort_items(filtered)

        self.tree.delete(*self.tree.get_children())
        for item in filtered:
            tags = ("wsl",) if item.is_wsl_item else ()
            self.tree.insert(
                "",
                tk.END,
                iid=item.uid,
                tags=tags,
                values=(
                    item.source_label,
                    item.title,
                    f"{item.size_mb:.2f}",
                    item.modified_str,
                    item.conv_id,
                    item.workspace,
                ),
            )
        self.update_status()

    def _sort_items(self, items: List[ConversationItem]) -> None:
        key_map = {
            "source": lambda x: x.source_label.lower(),
            "title": lambda x: x.title.lower(),
            "size": lambda x: x.size_bytes,
            "modified": lambda x: x.last_modified,
            "id": lambda x: x.conv_id.lower(),
            "workspace": lambda x: x.workspace.lower(),
        }
        key_fn = key_map.get(self.sort_col, lambda x: x.last_modified)
        items.sort(key=key_fn, reverse=self.sort_reverse)

    def sort_by(self, col: str) -> None:
        if self.sort_col == col:
            self.sort_reverse = not self.sort_reverse
        else:
            self.sort_col = col
            self.sort_reverse = col in ("size", "modified")
        self.apply_filter()

    def get_selected_items(self) -> List[ConversationItem]:
        return [self.item_by_uid[uid] for uid in self.tree.selection() if uid in self.item_by_uid]

    def update_status(self) -> None:
        visible = self.tree.get_children()
        total_mb = sum(self.item_by_uid[uid].size_mb for uid in visible if uid in self.item_by_uid)
        sel = self.get_selected_items()
        sel_mb = sum(x.size_mb for x in sel)
        hidden_subs = (
            sum(1 for x in self.all_items if x.is_subagent) if not self.show_subagents_var.get() else 0
        )
        sub_note = f"，已隱藏 {hidden_subs} 筆子代理" if hidden_subs else ""
        if self._wsl_supported:
            local_main = sum(1 for x in self.local_items if not x.is_subagent or self.show_subagents_var.get())
            wsl_main = sum(1 for x in self.wsl_items if not x.is_subagent or self.show_subagents_var.get())
            if self._wsl_loading:
                env_note = f"Windows {local_main} 筆 + WSL 載入中..."
            elif self._wsl_error:
                env_note = f"Windows {local_main} 筆（WSL 無法載入：{self._wsl_error[:40]}）"
            else:
                env_note = f"Windows {local_main} 筆 + WSL {wsl_main} 筆"
            summary_part = f"顯示 {len(visible)} 筆（{env_note}{sub_note}，合計 {total_mb:.2f} MB）"
        else:
            summary_part = f"顯示 {len(visible)} / 共 {len(self.all_items)} 筆（合計 {total_mb:.2f} MB{sub_note}）"
        self.status_var.set(
            f"{summary_part}"
            f"  |  已選取 {len(sel)} 筆（{sel_mb:.2f} MB）"
            f"  |  提示：雙擊/Enter 開啟對話，右鍵更多選項，F2 改名，Ctrl/Shift 多選"
        )

    def _copy_to_clipboard(self, text: str) -> None:
        try:
            self.clipboard_clear()
            self.clipboard_append(text)
            self.update_idletasks()
        except tk.TclError:
            pass

    def _open_with_target(self, item: ConversationItem, target_src: str) -> None:
        if item.is_wsl_item:
            if wsl_bridge is None:
                messagebox.showerror("開啟失敗", "缺少 wsl_conversations 模組。")
                return
            ok, msg = wsl_bridge.open_wsl_in_cmd(item.conv_id, item.workspace)
            if ok:
                self.status_var.set(msg)
            else:
                messagebox.showerror("開啟失敗", msg)
            return

        clip_text = item.conv_id if item.title == "(無標題)" else item.title
        if target_src == "antigravity-cli":
            ok, msg = open_in_agy_cli(item)
        elif target_src == "antigravity":
            self._copy_to_clipboard(clip_text)
            ok, msg = open_in_desktop_app(item)
        else:
            self._copy_to_clipboard(clip_text)
            ok, msg = open_in_desktop_ide(item)

        if ok:
            self.status_var.set(msg)
        else:
            messagebox.showerror("開啟失敗", msg)

    def _choose_open_target_dialog(self, item: ConversationItem) -> Optional[str]:
        """Ask user which app to open when a conversation belongs to multiple sources."""
        chosen: Dict[str, Optional[str]] = {"src": None}
        dlg = tk.Toplevel(self)
        dlg.title("選擇開啟方式")
        dlg.resizable(False, False)
        dlg.transient(self)
        dlg.grab_set()

        ttk.Label(
            dlg,
            text=f"此對話同時存在於多個來源：\n{item.title}\n\n請選擇要開啟的程式：",
            padding=(16, 12),
        ).pack(anchor=tk.W)

        btn_frame = ttk.Frame(dlg, padding=(16, 0, 16, 14))
        btn_frame.pack(fill=tk.X)

        def pick(src_dir: str) -> None:
            chosen["src"] = src_dir
            dlg.destroy()

        for src_dir, src_label, _ in item.sources:
            label = f"用 {src_label} 開啟" + (f" (新 {_terminal_label()})" if src_dir == "antigravity-cli" else "")
            ttk.Button(btn_frame, text=label, command=lambda s=src_dir: pick(s)).pack(fill=tk.X, pady=3)

        ttk.Button(btn_frame, text="取消", command=dlg.destroy).pack(fill=tk.X, pady=(6, 0))

        dlg.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - dlg.winfo_width()) // 2
        y = self.winfo_rooty() + (self.winfo_height() - dlg.winfo_height()) // 2
        dlg.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        self.wait_window(dlg)
        return chosen["src"]

    def on_open_conversation(self, forced_src: Optional[str] = None) -> None:
        sel = self.get_selected_items()
        if not sel:
            messagebox.showinfo("提示", "請先選取一筆要開啟的 conversation。")
            return
        if len(sel) > 1:
            messagebox.showinfo("提示", "一次只能開啟一筆 conversation。")
            return

        item = sel[0]
        if forced_src:
            self._open_with_target(item, forced_src)
            return

        if len(item.sources) == 1:
            self._open_with_target(item, item.sources[0][0])
        else:
            picked = self._choose_open_target_dialog(item)
            if picked:
                self._open_with_target(item, picked)

    def on_migrate_to_cli(self) -> None:
        sel = self.get_selected_items()
        if not sel:
            messagebox.showinfo("提示", "請先選取要搬移至 agy CLI 的 conversation（可多選）。")
            return

        migratable = [x for x in sel if not x.is_wsl_item and "antigravity-cli" not in x.source_dirs]
        if not migratable:
            messagebox.showinfo("提示", "選取的項目都已經在 agy CLI 中，或屬於 WSL 對話（不適用此搬移）。")
            return

        preview = [f"- [{x.source_label}] {x.title} ({x.conv_id})" for x in migratable[:12]]
        if len(migratable) > 12:
            preview.append(f"... 以及另外 {len(migratable) - 12} 筆")

        ans = messagebox.askyesnocancel(
            "搬移至 agy CLI",
            f"即將把以下 {len(migratable)} 筆 conversation 匯入到 agy CLI：\n\n"
            + "\n".join(preview)
            + "\n\n要「搬移（刪除原本 App / IDE 的複本）」嗎？\n"
            "• [是] = 搬移（複製到 agy CLI 並刪除原來源）\n"
            "• [否] = 僅複製（保留原本 App / IDE 的複本）\n"
            "• [取消] = 放棄操作",
            icon="question",
        )
        if ans is None:
            return

        remove_source = bool(ans)
        ok_count = 0
        msgs: List[str] = []
        for item in migratable:
            ok, msg = migrate_to_agy_cli(item, remove_source=remove_source)
            if ok:
                ok_count += 1
                if "警告" in msg or "未即時更新" in msg:
                    msgs.append(f"{item.conv_id}: {msg}")
            else:
                msgs.append(f"{item.conv_id} 失敗: {msg}")

        self.refresh_data()
        action_word = "搬移" if remove_source else "複製"
        if msgs:
            messagebox.showwarning(
                f"{action_word}結果",
                f"成功 {ok_count} / {len(migratable)} 筆。\n\n詳細訊息：\n" + "\n".join(msgs[:10]),
            )
        else:
            self.status_var.set(
                f"已成功{action_word} {ok_count} 筆 conversation 至 agy CLI，現在可直接雙擊用 {_terminal_label()} 進入！"
            )

    def on_right_click(self, event: tk.Event) -> None:
        row_id = self.tree.identify_row(event.y)
        if not row_id:
            return
        if row_id not in self.tree.selection():
            self.tree.selection_set(row_id)
        sel = self.get_selected_items()
        if not sel:
            return

        menu = tk.Menu(self, tearoff=0)
        if len(sel) == 1:
            item = sel[0]
            if item.is_wsl_item:
                menu.add_command(
                    label=f"用 {item.source_label} 開啟 (新 CMD)",
                    command=lambda: self.on_open_conversation(forced_src=item.sources[0][0]),
                )
            else:
                for src_dir, src_label, _ in item.sources:
                    suffix = f" (新 {_terminal_label()})" if src_dir == "antigravity-cli" else ""
                    menu.add_command(
                        label=f"用 {src_label} 開啟{suffix}",
                        command=lambda s=src_dir: self.on_open_conversation(forced_src=s),
                    )
            menu.add_separator()
            if not item.is_wsl_item and "antigravity-cli" not in item.source_dirs:
                menu.add_command(label="搬移 / 複製至 agy CLI...", command=self.on_migrate_to_cli)
            menu.add_command(label="重新命名 (F2)", command=self.on_rename)
            menu.add_command(
                label="複製 Conversation ID",
                command=lambda cid=item.conv_id: (
                    self._copy_to_clipboard(cid),
                    self.status_var.set(f"已複製 ID：{cid}"),
                ),
            )
            folder_label = "在檔案總管開啟 WSL 資料夾" if item.is_wsl_item else "開啟所在資料夾"
            menu.add_command(label=folder_label, command=self.on_open_folder)
            menu.add_separator()
        else:
            if any(not x.is_wsl_item and "antigravity-cli" not in x.source_dirs for x in sel):
                menu.add_command(
                    label=f"搬移 / 複製選取項目至 agy CLI ({len(sel)} 筆)...",
                    command=self.on_migrate_to_cli,
                )
                menu.add_separator()

        menu.add_command(label=f"刪除選取項目 ({len(sel)} 筆) (Del)", command=self.on_delete)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def on_rename(self) -> None:
        sel = self.get_selected_items()
        if not sel:
            messagebox.showinfo("提示", "請先選取一筆要重新命名的 conversation。")
            return
        if len(sel) > 1:
            messagebox.showinfo("提示", "重新命名一次只能選取一筆 conversation。")
            return

        item = sel[0]
        initial = "" if item.title == "(無標題)" else item.title
        new_title = simpledialog.askstring(
            "重新命名 Conversation",
            f"來源：{item.source_label}\nID：{item.conv_id}\n\n請輸入新名稱：",
            initialvalue=initial,
            parent=self,
        )
        if new_title is None:
            return
        new_title = new_title.strip()
        if not new_title:
            messagebox.showwarning("無效名稱", "名稱不能為空白。")
            return

        ok, msg = rename_conversation(item, new_title)
        if ok:
            self.refresh_data()
            if item.uid in self.tree.get_children():
                self.tree.selection_set(item.uid)
                self.tree.see(item.uid)
            self.status_var.set(msg)
        else:
            messagebox.showerror("重新命名失敗", msg)

    def on_delete(self) -> None:
        sel = self.get_selected_items()
        if not sel:
            messagebox.showinfo("提示", "請先選取要刪除的 conversation（可用 Ctrl / Shift 多選）。")
            return

        preview_lines = [f"- [{x.source_label}] {x.title} ({x.conv_id})" for x in sel[:15]]
        if len(sel) > 15:
            preview_lines.append(f"... 以及另外 {len(sel) - 15} 筆")

        total_mb = sum(x.size_mb for x in sel)
        confirm_msg = (
            f"確定要「永久刪除」以下 {len(sel)} 筆 conversation（共 {total_mb:.2f} MB）嗎？\n"
            f"此操作無法復原（不會移至資源回收筒）。\n"
            f"（若目標對話正在 Antigravity / IDE / CLI 中開啟，建議先關閉再刪）\n\n"
            + "\n".join(preview_lines)
        )
        if not messagebox.askyesno("確認永久刪除", confirm_msg, icon="warning"):
            return

        del_brain = self.delete_brain_var.get()
        ok_count = 0
        fail_msgs: List[str] = []
        for item in sel:
            ok, msg = delete_conversation(item, delete_brain=del_brain)
            if ok:
                ok_count += 1
            else:
                fail_msgs.append(f"[{item.source_label}] {item.conv_id}: {msg}")

        self.refresh_data()
        if fail_msgs:
            messagebox.showwarning(
                "部分刪除完成",
                f"成功刪除 {ok_count} 筆，失敗或有警告 {len(fail_msgs)} 筆：\n\n" + "\n".join(fail_msgs[:10]),
            )
        else:
            self.status_var.set(f"已成功刪除 {ok_count} 筆 conversation。")

    def on_open_folder(self) -> None:
        sel = self.get_selected_items()
        if not sel:
            messagebox.showinfo("提示", "請先選取一筆 conversation。")
            return
        item = sel[0]
        if item.is_wsl_item:
            if wsl_bridge is None:
                messagebox.showerror("開啟資料夾失敗", "缺少 wsl_conversations 模組。")
                return
            ok, msg = wsl_bridge.open_wsl_folder_in_explorer(item.wsl_distro, item.primary_wsl_path)
        else:
            ok, msg = open_folder_for_path(item.primary_db_path)
        if ok:
            self.status_var.set(msg)
        else:
            messagebox.showerror("開啟資料夾失敗", msg)


if __name__ == "__main__":
    try:
        app = ConversationManagerApp()
    except tk.TclError as exc:
        if sys.platform != "win32":
            sys.stderr.write(
                f"無法啟動圖形介面（{exc}）。請確認目前環境有可用的桌面/X11/Wayland（DISPLAY）。\n"
            )
            sys.exit(1)
        raise
    app.mainloop()
