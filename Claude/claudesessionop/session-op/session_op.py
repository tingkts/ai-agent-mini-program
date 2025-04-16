"""Claude Code session 操作工具（session-op skill 用）。

名稱規則比照 claude -r：自訂名稱 (custom-title) > AI 標題 (ai-title) > 最後一句提示 (last-prompt)。
環境：windows（本機）、wsl（wsl -u ting）、thor / ironman（ssh 金鑰登入）。
遠端不需事先放檔案：本腳本經由 stdin 送過去，用 python3 執行。

在 Windows 端執行的指令：
  python session_op.py export [windows] [wsl] [thor] [ironman] [all] [--out 目錄] [--wsl-user ting] [--current SessionId] [--sort group|name|time]
      列出 session，匯出框線表格到 session-list.txt（固定檔名、每次覆蓋；預設在 C:/Users/tingsung/Desktop/workspace）。
      排序預設 group（名稱最後一個「 > 」之前為群名，群名 A→Z，群內最後使用新→舊）；
      --sort name 依名稱 A→Z；--sort time 依最後使用新→舊。
  python session_op.py find <SessionId 或開頭至少 8 碼> [環境...] [--wsl-user ting]
      在各環境找這個 session，印出表格與 MATCH 列（Tab 分隔）：
      MATCH  序號  環境  最後使用  名稱來源  名稱  SessionId  專案路徑  紀錄檔路徑  距上次寫入秒數
  python session_op.py rename <環境> <紀錄檔路徑> <新名稱> [--wsl-user ting]
      在指定環境的那個紀錄檔尾端加一筆 custom-title（和 /rename 寫的格式相同），再讀回確認。
  python session_op.py enter <環境> <專案路徑> <完整 SessionId> [--dry-run] [--wsl-user ting]
      在新的 Windows Terminal 視窗進入該 session（windows：cmd；wsl：wsl -u ting；thor / ironman：ssh -t），
      先 cd 到專案路徑再 claude -r <ID>；claude 結束後留在 shell。印出 CMD / WARN / LAUNCHED 列。
  python session_op.py delete <環境> <完整 SessionId> [--dry-run] [--wsl-user ting]
      刪除 session：紀錄檔、附屬資料夾、file-history、session-env 等移到該環境的 ~/.claude/session-trash/<時間>-<ID>/（可還原）。
      印出 ITEM<Tab>類型<Tab>位元組<Tab>路徑、KEEP<Tab>路徑（memory 內的不動）、DRYRUN 或 TRASHED<Tab>垃圾桶路徑。
  python session_op.py empty-trash [環境...] [--older-than 天數] [--dry-run] [--wsl-user ting]
      永久刪除各環境 ~/.claude/session-trash/ 裡由 delete 放進來的項目（名稱是 <時間>-<SessionId> 的資料夾；其他東西不碰）。
      每筆印 TRASH<Tab>環境<Tab>刪除時間<Tab>SessionId<Tab>名稱<Tab>位元組<Tab>路徑；
      --dry-run 印 SUMMARY<Tab>環境<Tab>筆數<Tab>位元組，否則印 PURGED<Tab>環境<Tab>筆數<Tab>位元組；失敗印 ERROR。

在各環境內部執行的指令（由上面的指令自動呼叫）：
  scan <標籤>                 每列：標籤 時間 名稱來源 名稱 SessionId 專案路徑
  locate <標籤> <ID 開頭>      每列：上面 6 欄 + 紀錄檔路徑 + 距上次寫入秒數
  set-title <路徑hex> <名稱hex> 改名，印出 OK<Tab>新名稱
  isdir <路徑hex>              目錄存在印 1，否則印 0
  trash-local <標籤> <天數|all> [dry]   empty-trash 在各環境內部執行的部分
  delete-local <SessionId> [dry]  把 ~/.claude 下名稱含此 ID 的檔案 / 資料夾移到 ~/.claude/session-trash/（memory/ 不動）
"""
import binascii
import datetime
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata

CWD_RE = re.compile(r'"cwd":"((?:[^"\\]|\\.)*)"')
DEFAULT_OUT = r"C:\Users\tingsung\Desktop\workspace"  # 匯出檔固定存放位置（可用 --out 覆蓋）
# 備份目的地：本 skill 的檔案與 session-list.txt 有更新都要複製一份到這裡
MIRROR_DIR = r"C:\Users\tingsung\Desktop\trash\ai-agent-mini-program\Claude\claudesessionop"
KEYS = ('"type":"custom-title"', '"type":"ai-title"', '"type":"last-prompt"')
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")

SSH_OPTS = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=8"]
# 遠端主機（SSH 金鑰登入，對方要有 python3）
REMOTES = {
    "thor": ("thor", "tingsung@172.16.127.109"),
    "ironman": ("ironman", "tingsung@172.16.127.108"),
}
TARGET_ORDER = ["windows", "wsl", "thor", "ironman"]


# ---------------------------------------------------------------- 本機讀取

def session_files():
    root = os.path.normpath(os.path.expanduser("~/.claude/projects"))
    return glob.glob(os.path.join(root, "*", "*.jsonl"))


def read_meta(f):
    """讀一個 session 紀錄檔：回傳 (名稱, 來源, 專案路徑)。"""
    custom = ai = last = None
    cwds = []
    with open(f, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if '"cwd":"' in line:
                m = CWD_RE.search(line)
                if m:
                    try:
                        v = json.loads('"' + m.group(1) + '"')
                        if v not in cwds:
                            cwds.append(v)
                    except Exception:
                        pass
            if not any(k in line for k in KEYS):
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            t = d.get("type")
            if t == "custom-title":
                custom = d.get("customTitle") or custom
            elif t == "ai-title":
                ai = d.get("aiTitle") or ai
            elif t == "last-prompt":
                last = d.get("lastPrompt") or last
    if custom:
        name, src = custom, "自訂"
    elif ai:
        name, src = ai, "AI標題"
    elif last:
        name, src = last, "最後提示"
    else:
        name, src = "(無)", "-"
    name = " ".join(str(name).split())
    folder = os.path.basename(os.path.dirname(f))
    # 專案資料夾名稱 = cwd 把非英數字元換成 -；優先選對得上的 cwd
    match = [v for v in cwds if re.sub(r"[^A-Za-z0-9]", "-", v) == folder]
    proj = (match or cwds or [folder])[0]
    return name, src, proj


def row_for(f, label):
    name, src, proj = read_meta(f)
    mt = os.path.getmtime(f)
    ts = datetime.datetime.fromtimestamp(mt).strftime("%Y-%m-%d %H:%M")
    return mt, (label, ts, src, name, os.path.basename(f)[:-6], proj)


def scan(label, prefix=None, with_path=False):
    rows = []
    for f in session_files():
        sid = os.path.basename(f)[:-6]
        if prefix and not sid.startswith(prefix):
            continue
        try:
            mt, r = row_for(f, label)
        except OSError:
            continue
        if with_path:
            r = r + (f, str(int(time.time() - mt)))
        rows.append((mt, r))
    rows.sort(key=lambda x: x[0], reverse=True)
    return [r for _, r in rows]


def fail(msg):
    print("ERROR\t%s" % msg)
    sys.stdout.flush()
    sys.exit(1)


def set_title(path, title):
    """在紀錄檔尾端加一筆 custom-title（與 /rename 相同格式）。"""
    sid = os.path.basename(path)[:-6]
    root = os.path.realpath(os.path.expanduser("~/.claude/projects"))
    if not path.endswith(".jsonl") or not UUID_RE.match(sid):
        fail("不是 session 紀錄檔：%s" % path)
    if not os.path.realpath(path).startswith(root + os.sep):
        fail("檔案不在 ~/.claude/projects 底下：%s" % path)
    if not os.path.isfile(path):
        fail("找不到檔案：%s" % path)
    entry = json.dumps({"type": "custom-title", "customTitle": title, "sessionId": sid},
                       ensure_ascii=False, separators=(",", ":"))
    with open(path, "rb") as fh:
        fh.seek(0, os.SEEK_END)
        need_nl = False
        if fh.tell() > 0:
            fh.seek(-1, os.SEEK_END)
            need_nl = fh.read(1) != b"\n"
    with open(path, "ab") as fh:
        fh.write((("\n" if need_nl else "") + entry + "\n").encode("utf-8"))
    name, src, _ = read_meta(path)
    print("OK\t%s\t%s" % (src, name))


def to_tsv(rows):
    return "".join("\t".join(r) + "\n" for r in rows)


def hx(s):
    return binascii.hexlify(s.encode("utf-8")).decode("ascii")


def unhx(s):
    return binascii.unhexlify(s.encode("ascii")).decode("utf-8")


# ---------------------------------------------------------------- 遠端執行

def env_title(t, user):
    if t == "windows":
        return "Windows"
    if t == "wsl":
        return "WSL %s" % user
    return "%s（%s）" % (REMOTES[t][0], REMOTES[t][1])


def run_in(env, args, user):
    """在指定環境執行本腳本的內部指令，回傳 stdout 文字。"""
    if env == "windows":
        cmd = [sys.executable, "-I", os.path.abspath(__file__)] + args
        p = subprocess.run(cmd, capture_output=True, timeout=120,
                           env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    else:
        with open(os.path.abspath(__file__), encoding="utf-8") as fh:
            src = fh.read()
        prefix = ["wsl", "-u", user, "--"] if env == "wsl" else ["ssh"] + SSH_OPTS + [REMOTES[env][1]]
        p = subprocess.run(prefix + ["python3", "-I", "-"] + args,
                           input=src.encode("utf-8"), capture_output=True, timeout=120)
    out = p.stdout.decode("utf-8", "replace")
    if p.returncode != 0:
        err = out.strip() if out.startswith("ERROR\t") else (
            p.stderr.decode("utf-8", "replace").strip() or out.strip() or "exit %d" % p.returncode)
        raise RuntimeError(err)
    return out


def parse_rows(text, ncols):
    rows = []
    for line in text.splitlines():
        parts = line.split("\t")
        if len(parts) == ncols:
            rows.append(tuple(parts))
    return rows


def parse_targets(argv, allow_value_flags=("--out", "--wsl-user", "--current", "--sort")):
    targets, opts, rest = [], {}, []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "all":
            targets = list(TARGET_ORDER)
        elif a in TARGET_ORDER:
            if a not in targets:
                targets.append(a)
        elif a in allow_value_flags:
            i += 1
            opts[a] = argv[i]
        else:
            rest.append(a)
        i += 1
    if not targets:
        targets = list(TARGET_ORDER)
    targets.sort(key=TARGET_ORDER.index)
    return targets, opts, rest


# ---------------------------------------------------------------- 表格

def disp_width(s):
    """終端機顯示寬度：全形 / 中日韓字元算 2 格。"""
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in s)


def pad(s, width, right=False):
    gap = " " * (width - disp_width(s))
    return gap + s if right else s + gap


def box_table(header, rows, right_align=()):
    """畫出類似 console 的框線表格。"""
    cols = len(header)
    widths = [max(disp_width(str(r[i])) for r in [header] + rows) for i in range(cols)]

    def border(l, m, r):
        return l + m.join("─" * (w + 2) for w in widths) + r

    def row(cells):
        return "│" + "│".join(" " + pad(str(c), widths[i], i in right_align) + " " for i, c in enumerate(cells)) + "│"

    out = [border("┌", "┬", "┐"), row(header), border("├", "┼", "┤")]
    for r in rows:
        out.append(row(r))
    out.append(border("└", "┴", "┘"))
    return out


def restore_path(proj, env):
    """紀錄裡有 cwd 就直接用；只有資料夾名稱時才還原（有損：. _ 空白 - 都分不出來）。"""
    if ("\\" in proj) or proj.startswith("/"):
        return proj
    if env == "windows" and len(proj) > 2 and proj[1:3] == "--":
        return proj[0] + ":\\" + proj[3:].replace("-", "\\")
    if env != "windows":
        return proj.replace("-", "/")
    return proj


def src_note(src):
    return {"AI標題": "（AI 標題）", "最後提示": "（最後提示）"}.get(src, "")


# ---------------------------------------------------------------- 功能：list

def name_group(name):
    """群名：名稱最後一個「 > 」之前的部分；沒有「 > 」的自成一群。"""
    return name.rsplit(" > ", 1)[0] if " > " in name else name


def sort_rows(rows, sort_by):
    """rows 每筆 (_, 最後使用, 名稱來源, 名稱, SessionId, 專案路徑)。
    group：群名 A→Z，群內最後使用新→舊（同時間再依名稱）；name：名稱 A→Z（同名新→舊）；time：新→舊。"""
    by_time = sorted(rows, key=lambda r: r[1], reverse=True)
    if sort_by == "time":
        return by_time
    if sort_by == "name":
        return sorted(by_time, key=lambda r: r[3].casefold())
    by_name = sorted(rows, key=lambda r: r[3].casefold())
    by_name.sort(key=lambda r: r[1], reverse=True)
    return sorted(by_name, key=lambda r: name_group(r[3]).casefold())


def export(argv):
    targets, opts, rest = parse_targets(argv)
    if rest:
        raise SystemExit("未知的參數：%s（可用：%s / all）" % (" ".join(rest), " / ".join(TARGET_ORDER)))
    out = opts.get("--out", DEFAULT_OUT)
    user = opts.get("--wsl-user", "ting")
    current = opts.get("--current")
    sort_by = opts.get("--sort", "group")  # 預設：分群 + 群內依時間（使用者要求）
    if sort_by not in ("group", "name", "time"):
        raise SystemExit("--sort 只能是 group、name 或 time")

    now = datetime.datetime.now()
    sections, errors = [], []
    for t in targets:
        title = env_title(t, user)
        try:
            if t == "windows":
                rows = scan("windows")
            else:
                rows = parse_rows(run_in(t, ["scan", t], user), 6)
            rows = sort_rows(rows, sort_by)
            sections.append((title, t, rows))
        except Exception as e:
            errors.append("%s：無法列出（%s）" % (title, e))

    scope_text = " + ".join({"windows": "Windows", "wsl": "WSL %s" % user}.get(t, t) for t in targets)
    lines = [
        "Claude Code session 清單",
        "",
        "  匯出時間：%s" % now.strftime("%Y-%m-%d %H:%M:%S"),
        "  範圍：%s" % scope_text,
        "  名稱：claude -r 顯示的名稱（自訂名稱 > AI 標題 > 最後一句提示）",
        "  排序：%s" % {
            "group": "分群（名稱最後一個「 > 」之前為群名，群名 A→Z）+ 群內最後使用新→舊",
            "name": "Session 名稱（A→Z，不分大小寫）",
            "time": "最後使用（新→舊）",
        }[sort_by],
        "",
    ]
    header = ["#", "最後使用", "Session 名稱", "專案路徑", "Session ID"]
    for title, env, rows in sections:
        body = []
        for n, (_, ts, src, name, sid, proj) in enumerate(rows, 1):
            note = src_note(src)
            if current and sid == current:
                note += "（目前 session）"
            body.append([str(n), ts[5:], name + note, restore_path(proj, env), sid])
        lines += ["", "%s（%d 個）" % (title, len(rows)), ""]
        lines += box_table(header, body, right_align={0})
        lines.append("")
    for e in errors:
        lines += ["", "!! %s" % e, ""]
    lines += [
        "",
        "備註",
        "  * 專案路徑取自 session 紀錄裡的實際工作目錄（cwd）；紀錄裡沒有 cwd 時才由資料夾名稱推測，可能不準。",
        "  * 接續 session：在它所屬的環境 cd 到專案路徑，執行  claude -r <Session ID>",
        "  * 表格請用等寬字型檢視（VS Code、Windows Terminal 的 Get-Content / cat）；記事本的中文字寬可能對不齊。",
        "",
    ]

    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, "session-list.txt")  # 固定檔名，每次覆蓋
    # UTF-8 含 BOM、Windows 換行，記事本開啟不會亂碼
    with open(path, "w", encoding="utf-8-sig", newline="\r\n") as fh:
        fh.write("\n".join(lines))
    print("FILE\t%s" % path)
    # 同步一份到備份目的地（使用者要求：session-list.txt 有更新就複製過去）
    if os.path.isdir(MIRROR_DIR):
        mirror = os.path.join(MIRROR_DIR, "session-list.txt")  # 放在備份資料夾根目錄
        shutil.copy2(path, mirror)
        print("MIRROR\t%s" % mirror)
    for title, _, rows in sections:
        print("COUNT\t%s\t%d" % (title, len(rows)))
    for e in errors:
        print("ERROR\t%s" % e)


# ---------------------------------------------------------------- 功能：rename

def find(argv):
    targets, opts, rest = parse_targets(argv, ("--wsl-user",))
    user = opts.get("--wsl-user", "ting")
    if len(rest) != 1:
        raise SystemExit("用法：find <SessionId 或開頭至少 8 碼> [環境...]")
    prefix = rest[0].strip().lower()
    if len(prefix) < 8 or not re.match(r"^[0-9a-f-]+$", prefix):
        fail("Session ID 至少要給開頭 8 碼（0-9 a-f -）：%s" % prefix)

    matches, errors = [], []
    for t in targets:
        try:
            if t == "windows":
                rows = scan("windows", prefix, True)
            else:
                rows = parse_rows(run_in(t, ["locate", t, prefix], user), 8)
            matches += rows
        except Exception as e:
            errors.append("%s：無法搜尋（%s）" % (env_title(t, user), e))

    body = []
    for n, (env, ts, src, name, sid, proj, path, age) in enumerate(matches, 1):
        body.append([str(n), env_title(env, user), ts[5:], name + src_note(src), restore_path(proj, env), sid])
    if body:
        for line in box_table(["#", "環境", "最後使用", "目前名稱", "專案路徑", "Session ID"], body, right_align={0}):
            print(line)
    print("FOUND\t%d" % len(matches))
    for n, r in enumerate(matches, 1):
        print("MATCH\t%d\t%s" % (n, "\t".join(r)))
    for e in errors:
        print("ERROR\t%s" % e)


def rename(argv):
    user, rest = "ting", []
    i = 0
    while i < len(argv):
        if argv[i] == "--wsl-user":
            i += 1
            user = argv[i]
        else:
            rest.append(argv[i])
        i += 1
    if len(rest) != 3 or rest[0] not in TARGET_ORDER:
        raise SystemExit("用法：rename <%s> <紀錄檔路徑> <新名稱>" % "|".join(TARGET_ORDER))
    env, path, title = rest
    title = " ".join(title.split())
    if not title:
        fail("新名稱不能是空的")
    try:
        out = run_in(env, ["set-title", hx(path), hx(title)], user)
    except Exception as e:
        msg = str(e)
        fail(msg[6:] if msg.startswith("ERROR\t") else "%s：%s" % (env_title(env, user), msg))
    sys.stdout.write(out)


# ---------------------------------------------------------------- 功能：enter

def shq(s):
    """POSIX shell 單引號跳脫。"""
    return "'" + s.replace("'", "'\\''") + "'"


def launch_argv(env, cwd, sid, user, run=None):
    """組出在新的 Windows Terminal 視窗開啟 session 的指令（list 形式）。

    run：要執行的指令（預設 claude -r <sid>）；測試時可換成別的。
    Linux 端用 bash -lic 才會載入 ~/.local/bin 的 PATH；claude 結束後留在 shell。
    指令中不能有分號（wt 會把 ; 當成分頁分隔符號）。
    """
    run = run or "claude -r %s" % sid
    title = "%s %s" % (env, sid[:8])
    wt = ["wt", "-w", "new", "new-tab", "--title", title]  # -w new：每次開一個新視窗
    if env == "windows":
        d = cwd or os.path.expanduser("~")
        return wt + ["-d", d, "cmd", "/k", run]
    tail = run + " || true && exec bash -l"
    if env == "wsl":
        cd = ["--cd", cwd] if cwd else ["--cd", "~"]
        return wt + ["wsl", "-u", user] + cd + ["-e", "bash", "-lic", tail]
    inner = ("cd %s && " % shq(cwd) if cwd else "") + tail
    return wt + ["ssh", "-t", REMOTES[env][1], "bash -lic " + shq(inner)]


def dir_exists(env, path, user):
    if env == "windows":
        return os.path.isdir(path)
    return run_in(env, ["isdir", hx(path)], user).strip() == "1"


def enter(argv):
    user, dry, rest = "ting", False, []
    i = 0
    while i < len(argv):
        if argv[i] == "--wsl-user":
            i += 1
            user = argv[i]
        elif argv[i] == "--dry-run":
            dry = True
        else:
            rest.append(argv[i])
        i += 1
    if len(rest) != 3 or rest[0] not in TARGET_ORDER:
        raise SystemExit("用法：enter <%s> <專案路徑> <SessionId> [--dry-run]" % "|".join(TARGET_ORDER))
    env, cwd, sid = rest
    if not UUID_RE.match(sid):
        fail("Session ID 要完整 36 碼：%s" % sid)
    try:
        if cwd and not dir_exists(env, cwd, user):
            print("WARN\t專案路徑不存在：%s（改從家目錄開啟，claude -r 可能找不到這個 session）" % cwd)
            cwd = None
    except Exception as e:
        fail("%s：無法連線（%s）" % (env_title(env, user), e))
    args = launch_argv(env, cwd, sid, user)
    print("CMD\t%s" % subprocess.list2cmdline(args))
    if dry:
        print("DRYRUN")
        return
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen(args, creationflags=flags, close_fds=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("LAUNCHED\t%s\t%s" % (env_title(env, user), cwd or "~"))


# ---------------------------------------------------------------- 功能：delete

TRASH_DIR = "session-trash"  # ~/.claude/session-trash：刪除的 session 移到這裡，可還原


def path_size(p):
    if os.path.isfile(p):
        return os.path.getsize(p)
    total = 0
    for dp, _, fns in os.walk(p):
        for fn in fns:
            try:
                total += os.path.getsize(os.path.join(dp, fn))
            except OSError:
                pass
    return total


def session_items(sid):
    """~/.claude 底下名稱含這個 Session ID 的檔案 / 資料夾（不含 memory/ 與 session-trash/）。"""
    root = os.path.normpath(os.path.expanduser("~/.claude"))
    items, kept = [], []
    for dp, dns, fns in os.walk(root):
        rel = os.path.relpath(dp, root)
        if rel == TRASH_DIR or rel.startswith(TRASH_DIR + os.sep):
            dns[:] = []
            continue
        is_mem = os.path.basename(dp) == "memory"
        for name in list(dns) + fns:
            if sid in name:
                full = os.path.join(dp, name)
                (kept if is_mem else items).append(full)
                if name in dns:
                    dns.remove(name)  # 整個資料夾一起處理，不用再往下找
    return root, sorted(items), kept


def delete_local(sid, dry):
    if not UUID_RE.match(sid):
        fail("Session ID 要完整 36 碼：%s" % sid)
    root, items, kept = session_items(sid)
    if not any(p.endswith(sid + ".jsonl") for p in items):
        fail("找不到這個 session 的紀錄檔（%s.jsonl）" % sid)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    trash = os.path.join(root, TRASH_DIR, "%s-%s" % (stamp, sid))
    for p in items:
        kind = "dir" if os.path.isdir(p) else "file"
        print("ITEM\t%s\t%d\t%s" % (kind, path_size(p), p))
    for p in kept:
        print("KEEP\t%s" % p)
    if dry:
        print("DRYRUN\t%s" % trash)
        return
    for p in items:
        dest = os.path.join(trash, os.path.relpath(p, root))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.move(p, dest)
    left = [p for p in items if os.path.exists(p)]
    if left:
        fail("有 %d 項沒有搬走：%s" % (len(left), " ; ".join(left)))
    print("TRASHED\t%s" % trash)


def delete(argv):
    user, dry, rest = "ting", False, []
    i = 0
    while i < len(argv):
        if argv[i] == "--wsl-user":
            i += 1
            user = argv[i]
        elif argv[i] == "--dry-run":
            dry = True
        else:
            rest.append(argv[i])
        i += 1
    if len(rest) != 2 or rest[0] not in TARGET_ORDER:
        raise SystemExit("用法：delete <%s> <完整 SessionId> [--dry-run]" % "|".join(TARGET_ORDER))
    env, sid = rest
    try:
        out = run_in(env, ["delete-local", sid] + (["dry"] if dry else []), user)
    except Exception as e:
        msg = str(e)
        fail(msg[6:] if msg.startswith("ERROR\t") else "%s：%s" % (env_title(env, user), msg))
    sys.stdout.write(out)


TRASH_NAME_RE = re.compile(r"^(\d{8}-\d{6})-([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$")


def trash_local(label, days, dry):
    """列出（並清空）本機 ~/.claude/session-trash 底下的項目。

    days：只處理放進垃圾桶超過幾天的（None = 全部）。
    每筆印 TRASH<Tab>標籤<Tab>刪除時間<Tab>SessionId<Tab>名稱<Tab>位元組<Tab>路徑。
    """
    root = os.path.normpath(os.path.expanduser("~/.claude"))
    trash = os.path.join(root, TRASH_DIR)
    entries = []
    if os.path.isdir(trash):
        for name in sorted(os.listdir(trash)):
            full = os.path.join(trash, name)
            m = TRASH_NAME_RE.match(name)
            if not m or not os.path.isdir(full) or os.path.islink(full):
                continue  # 不是 delete 放進來的東西，不碰
            when = datetime.datetime.strptime(m.group(1), "%Y%m%d-%H%M%S")
            if days is not None and (datetime.datetime.now() - when).days < days:
                continue
            sid = m.group(2)
            title = "(無)"
            for f in glob.glob(os.path.join(full, "projects", "*", sid + ".jsonl")):
                try:
                    title = read_meta(f)[0]
                except OSError:
                    pass
            entries.append((when, sid, title, path_size(full), full))
    total = 0
    for when, sid, title, size, full in entries:
        total += size
        print("TRASH\t%s\t%s\t%s\t%s\t%d\t%s" % (label, when.strftime("%Y-%m-%d %H:%M"), sid, title, size, full))
    if dry:
        print("SUMMARY\t%s\t%d\t%d" % (label, len(entries), total))
        return
    failed = []
    for _, _, _, _, full in entries:
        try:
            shutil.rmtree(full)
        except OSError as e:
            failed.append("%s（%s）" % (full, e))
    print("PURGED\t%s\t%d\t%d" % (label, len(entries) - len(failed), total))
    if failed:
        fail("有 %d 項刪不掉：%s" % (len(failed), " ; ".join(failed)))


def empty_trash(argv):
    targets, opts, rest = parse_targets(argv, ("--wsl-user", "--older-than"))
    user = opts.get("--wsl-user", "ting")
    days = opts.get("--older-than")
    dry = "--dry-run" in rest
    rest = [a for a in rest if a != "--dry-run"]
    if rest:
        raise SystemExit("未知的參數：%s" % " ".join(rest))
    if days is not None and not days.isdigit():
        fail("--older-than 要給天數（整數）：%s" % days)
    args_tail = [days or "all"] + (["dry"] if dry else [])
    for t in targets:
        try:
            if t == "windows":
                trash_local("windows", int(days) if days else None, dry)
            else:
                sys.stdout.write(run_in(t, ["trash-local", t] + args_tail, user))
        except SystemExit:
            raise
        except Exception as e:
            msg = str(e)
            print("ERROR\t%s：%s" % (env_title(t, user), msg[6:] if msg.startswith("ERROR\t") else msg))
        sys.stdout.flush()


# ---------------------------------------------------------------- 進入點

def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    args = sys.argv[1:]
    cmd = args[0] if args else "scan"
    if cmd == "export":
        export(args[1:])
    elif cmd == "find":
        find(args[1:])
    elif cmd == "rename":
        rename(args[1:])
    elif cmd == "enter":
        enter(args[1:])
    elif cmd == "delete":
        delete(args[1:])
    elif cmd == "delete-local":
        delete_local(args[1], len(args) > 2 and args[2] == "dry")
    elif cmd == "empty-trash":
        empty_trash(args[1:])
    elif cmd == "trash-local":
        trash_local(args[1], None if args[2] == "all" else int(args[2]), len(args) > 3 and args[3] == "dry")
    elif cmd == "isdir":
        print("1" if os.path.isdir(unhx(args[1])) else "0")
    elif cmd == "scan":
        sys.stdout.write(to_tsv(scan(args[1] if len(args) > 1 else "local")))
    elif cmd == "locate":
        sys.stdout.write(to_tsv(scan(args[1], args[2], True)))
    elif cmd == "set-title":
        set_title(unhx(args[1]), unhx(args[2]))
    else:
        raise SystemExit("未知的指令：%s" % cmd)


if __name__ == "__main__":
    main()
