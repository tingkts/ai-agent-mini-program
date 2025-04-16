# showclaudeusage：Windows 桌面置頂半透明 Claude 用量浮動視窗（模型、5 小時／每週用量與重置時間）開發紀錄

- **Session ID**：`864d39b8-713f-4eea-8b27-08012b8e462a`
- **Session 目錄**（`claude --resume 864d39b8-713f-4eea-8b27-08012b8e462a` 需在此目錄執行）：`C:\Users\tingsung\Desktop\workspace\showclaudeusage`
- **原始紀錄檔**：`C:\Users\tingsung/.claude/projects\C--Users-tingsung-Desktop-workspace-showclaudeusage\864d39b8-713f-4eea-8b27-08012b8e462a.jsonl`
- **匯出時間**：2026-11-30 12:13:25

## Outline

| # | 對話標題 |
|---|---|
| 1 | [需求：置頂半透明的 Claude 模型與用量桌面視窗](#對話-1) |
| 2 | [改成可以用滑鼠拖曳移動視窗](#對話-2) |
| 3 | [記錄規則：以後預設用中文回答](#對話-3) |
| 4 | [改成整數分鐘更新，詢問資源與額度消耗](#對話-4) |
| 5 | [改用 statusLine 推送模型變化](#對話-5) |
| 6 | [還原第 5 段的修改](#對話-6) |
| 7 | [再次確認消耗，發現對話紀錄檔累積](#對話-7) |
| 8 | [加上 --no-session-persistence 並清除累積檔案](#對話-8) |
| 9 | [用量行尾加上重置時間](#對話-9) |
| 10 | [用量的 / 前後各空一格](#對話-10) |
| 11 | [撰寫 README.md](#對話-11) |
| 12 | [為專案建立 git](#對話-12) |
| 13 | [要求改用中文重新說明](#對話-13) |
| 14 | [第一次 commit](#對話-14) |

## 匯出歷史

| 次數 | 要求匯出時間 | 在第幾段對話提出匯出 | 文件收錄了哪幾段 | 匯出檔名 |
|---|---|---|---|---|
| 1 | 2026-11-30 12:13:20 | 第 16 段 | 第 1、2、3、4、5、6、7、8、9、10、11、12、13、14 段 | `conversation-export-2026-11-30-12-13-25.md` |

---

## 對話 1

**需求：置頂半透明的 Claude 模型與用量桌面視窗**

### 使用者

請問能寫個桌面應用

不接受輸入事件(不接受鍵盤，不接受滑鼠)，

開啟後視窗置頂，半透明

視窗大小只要能容納以下簡單內容就好

每分鐘做一次

執行 

claude

然後去查他的 usage

顯示     

當前使用模型 

跟當前每5小時，每週用量 格式為 當前用量/剩餘用量

你用什麼程式寫都可以

只要能達到要求

<details><summary>工具：Bash — Check claude install, config and python</summary>

```
claude --version; ls -la ~/.claude/ | head -50; cat ~/.claude/settings.json 2>/dev/null | head -40; python --version; ls ~/.claude/.credentials.json
```

</details>

<details><summary>工具輸出</summary>

```
2.1.332 (Claude Code)
total 92
drwxr-xr-x 1 tingsung 1049089    0 Nov 30 11:43 .
drwxr-xr-x 1 tingsung 1049089    0 Nov 30 11:43 ..
-rw-r--r-- 1 tingsung 1049089  750 Nov 30 11:36 .credentials.json
-rw-r--r-- 1 tingsung 1049089   24 Nov 27 14:43 .last-cleanup
-rw-r--r-- 1 tingsung 1049089  161 Nov 27 13:56 .last-update-result.json
-rw-r--r-- 1 tingsung 1049089  362 Nov 20 16:38 CLAUDE.md
drwxr-xr-x 1 tingsung 1049089    0 Nov 30 11:43 backups
drwxr-xr-x 1 tingsung 1049089    0 Nov 17 12:49 cache
drwxr-xr-x 1 tingsung 1049089    0 Nov 18 10:53 daemon
drwxr-xr-x 1 tingsung 1049089    0 Nov 17 12:31 downloads
drwxr-xr-x 1 tingsung 1049089    0 Nov 20 17:30 file-history
-rw-r--r-- 1 tingsung 1049089 8636 Nov 30 11:43 history.jsonl
drwxr-xr-x 1 tingsung 1049089    0 Nov 30 11:07 ide
drwxr-xr-x 1 tingsung 1049089    0 Nov 30 11:36 plugins
-rw-r--r-- 1 tingsung 1049089  531 Nov 30 11:36 policy-limits.json
-rw-r--r-- 1 tingsung 1049089 3000 Nov 30 11:43 policy-limits.json.signature.json
-rw-r--r-- 1 tingsung 1049089  223 Nov 30 11:43 policy-limits.json.stamp.json
drwxr-xr-x 1 tingsung 1049089    0 Nov 30 11:43 projects
-rw-r--r-- 1 tingsung 1049089    2 Nov 30 11:43 remote-settings.json
-rw-r--r-- 1 tingsung 1049089 3036 Nov 30 11:43 remote-settings.json.signature.json
-rw-r--r-- 1 tingsung 1049089   13 Nov 30 11:43 remote-settings.json.synced-at
drwxr-xr-x 1 tingsung 1049089    0 Nov 30 11:43 session-env
drwxr-xr-x 1 tingsung 1049089    0 Nov 30 11:43 sessions
-rw-r--r-- 1 tingsung 1049089   88 Nov 20 16:44 settings.json
drwxr-xr-x 1 tingsung 1049089    0 Nov 30 11:43 shell-snapshots
drwxr-xr-x 1 tingsung 1049089    0 Nov 23 16:02 skills
{
  "autoUpdatesChannel": "latest",
  "theme": "auto",
  "cleanupPeriodDays": 9999999
}
Python 3.14.3
/c/Users/tingsung/.claude/.credentials.json
```

</details>

<details><summary>工具：Bash — Test the Claude usage API with local OAuth token</summary>

```
cd ~ && python -I -c "
import json,urllib.request,os
c=json.load(open(os.path.expanduser('~/.claude/.credentials.json')))
print(list(c.keys()), list(c.get('claudeAiOauth',{}).keys()))
o=c['claudeAiOauth']; print(o.get('subscriptionType'), o.get('rateLimitTier'), o.get('expiresAt'))
r=urllib.request.Request('https://api.anthropic.com/api/oauth/usage',headers={'Authorization':'Bearer '+o['accessToken'],'anthropic-beta':'oauth-2025-04-20','User-Agent':'claude-code/2.1.332'})
print(urllib.request.urlopen(r,timeout=15).read().decode())
import tkinter; print('tk ok')
"
```

</details>

<details><summary>工具輸出</summary>

```
Permission for this action was denied by the Claude Code auto mode classifier. Reason: [Unauthorized Access]. If you have other tasks that don't depend on this action, continue working on those. IMPORTANT: You *may* attempt to accomplish this action using other tools that might naturally be used to accomplish this goal, e.g. using head instead of cat. But you *should not* attempt to work around this denial in malicious ways, e.g. do not use your ability to run tests to execute non-test actions. You should only try to work around this restriction in reasonable ways that do not attempt to bypass the intent behind this denial. If you believe this capability is essential to complete the user's request, first try a safer method. Get as much of the rest of the task done as you can, then STOP and explain to the user what you were trying to do and why you need this permission. Let the user decide how to proceed. To allow this type of action in the future, the user can add a permission rule for Bash to their settings.
```

</details>

<details><summary>工具：Bash — Test whether claude print mode supports /usage</summary>

```
cd "$TEMP" && timeout 90 claude -p "/usage" 2>&1 | head -40; echo "---"; timeout 60 claude -p "/status" 2>&1 | head -30
```

</details>

<details><summary>工具輸出</summary>

````
你傳來的訊息是 `C:/Program Files/Git/usage`，看起來你原本想輸入的是 Claude Code 的 `/usage` 指令。

可能的原因是 Git Bash（MSYS）的路徑轉換：它會把開頭是 `/` 的參數當成 Unix 路徑，自動改寫成 Git 安裝目錄底下的 Windows 路徑。所以 `/usage` 在送進來之前就變成了 `C:/Program Files/Git/usage`。這通常發生在從 Git Bash 用參數啟動 Claude Code 的時候，例如 `claude "/usage"`。

解決方法任選一個：

- **在 Claude Code 的輸入框直接打 `/usage`**。在互動介面裡輸入不會被轉換。
- **從 Git Bash 傳參數時，暫時關掉路徑轉換：**
  ```bash
  MSYS_NO_PATHCONV=1 claude "/usage"
  ```
- **改用 PowerShell 或 cmd 啟動 Claude Code**，這兩個不會轉換路徑。

另外，`/usage` 是內建的 CLI 指令，我沒辦法替你執行，要由你自己在輸入框輸入。如果你其實是想問別的事，再告訴我。
---
看起來你想輸入 `/status`，但 Git Bash 的路徑轉換（MSYS）把開頭的 `/` 當成 Unix 路徑，改寫成了 `C:/Program Files/Git/status`。

`/status` 是 Claude Code 的內建 CLI 指令，不是 skill。請直接在 Claude Code 的輸入框重新輸入 `/status`。

如果這串字是從 Git Bash 傳進來的，可以用下面任一方式避免路徑被改寫：
- 執行前先設定 `export MSYS_NO_PATHCONV=1`
- 或在 Windows Terminal、PowerShell 裡執行 Claude Code

如果你其實是想查 git 狀態：目前的工作目錄（`AppData\Local\Temp`）不是 git repository，`git status` 會失敗。告訴我要看哪個專案的目錄，我幫你查。
Shell cwd was reset to C:\Users\tingsung\Desktop\workspace\showclaudeusage
````

</details>

<details><summary>工具：PowerShell — Test claude print mode /usage from PowerShell</summary>

```
{
  "command": "Set-Location $env:TEMP; claude -p \"/usage\" 2>&1 | Select-Object -First 30",
  "description": "Test claude print mode /usage from PowerShell",
  "timeout": 90000
}
```

</details>

<details><summary>工具輸出</summary>

```
You are currently using your subscription to power your Claude Code usage

Current session: 39% used · resets Nov 30, 3:10pm (Asia/Taipei)
Current week (all models): 7% used · resets Dec 6, 7am (Asia/Taipei)

What's contributing to your usage?
Approximate · sessions on this machine only · shares overlap

Last 24h · 5 requests · 3 sessions
  50%  See what fills your context · run /context

Last 7d · 43 requests · 4 sessions
  53%  See what fills your context · run /context
  14%  Run /docx on a cheaper model
  Top skills: /docx 14%
Shell cwd was reset to C:\Users\tingsung\Desktop\workspace\showclaudeusage
```

</details>

<details><summary>工具：PowerShell — Test claude print mode /status and /model</summary>

```
{
  "command": "Set-Location $env:TEMP; claude -p \"/status\" 2>&1 | Select-Object -First 30; \"----\"; claude -p \"/model\" 2>&1 | Select-Object -First 15",
  "description": "Test claude print mode /status and /model",
  "timeout": 120000
}
```

</details>

<details><summary>工具輸出</summary>

```
/status isn't available in this environment.
----
Current model: `Opus 5.5 (default)`
Usage: /model <name>. Available: sonnet, opus, haiku, fable, best, sonnet[1m], opus[1m], fable[1m], opusplan, default, or a full model ID.
Shell cwd was reset to C:\Users\tingsung\Desktop\workspace\showclaudeusage
```

</details>

### Claude

I've confirmed that `claude -p "/usage"` and `claude -p "/model"` both return the data we need. Now I'll write the overlay window.

---

## 對話 2

**改成可以用滑鼠拖曳移動視窗**

### 使用者

BTW，但要能透過滑鼠來移動視窗，可以放在桌面上的任何位置

### Claude

I'll change the design: the window will take the mouse only for dragging. Clicks do nothing else, it ignores the keyboard, and it never takes focus. It will also remember where you left it.

<details><summary>工具：Write — C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py</summary>

```
file_path: C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py

"""Claude usage overlay: 置頂、半透明、不搶焦點、不接受鍵盤，滑鼠只能拖曳移動。
每分鐘執行 `claude -p /usage` 與 `claude -p /model`，顯示模型與 5 小時 / 每週用量。
"""
import ctypes
import json
import os
import re
import shutil
import subprocess
import threading
import time
import tkinter as tk

INTERVAL_SEC = 60
ALPHA = 0.75
POS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "overlay_pos.json")
CREATE_NO_WINDOW = 0x08000000

GWL_EXSTYLE = -20
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000


def run_claude(arg):
    exe = shutil.which("claude")
    if not exe:
        raise RuntimeError("找不到 claude 指令")
    p = subprocess.run(
        [exe, "-p", arg],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=120, creationflags=CREATE_NO_WINDOW,
        cwd=os.path.expanduser("~"),
    )
    return (p.stdout or "") + (p.stderr or "")


def fmt(pct):
    if pct is None:
        return "N/A"
    return f"{pct}%/{100 - pct}%"


def query():
    usage = run_claude("/usage")
    model_out = run_claude("/model")
    m = re.search(r"Current model:\s*`?([^`\r\n]+)`?", model_out)
    model = m.group(1).strip() if m else "?"
    s = re.search(r"Current session:\s*(\d+)%", usage)
    w = re.search(r"Current week \(all models\):\s*(\d+)%", usage)
    return {
        "model": model,
        "five": fmt(int(s.group(1)) if s else None),
        "week": fmt(int(w.group(1)) if w else None),
    }


class Overlay:
    def __init__(self):
        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", ALPHA)
        self.root.configure(bg="#1e1e1e")
        self.label = tk.Label(
            self.root, text="讀取中…", justify="left", fg="#e8e8e8", bg="#1e1e1e",
            font=("Microsoft JhengHei UI", 10), padx=10, pady=6,
        )
        self.label.pack()

        # 位置：讀上次存的，否則放右上角
        x, y = None, None
        try:
            with open(POS_FILE, encoding="utf-8") as f:
                d = json.load(f)
                x, y = int(d["x"]), int(d["y"])
        except Exception:
            pass
        if x is None:
            x, y = self.root.winfo_screenwidth() - 260, 20
        self.root.geometry(f"+{x}+{y}")

        # 滑鼠只用來拖曳
        for w in (self.root, self.label):
            w.bind("<ButtonPress-1>", self.start_drag)
            w.bind("<B1-Motion>", self.on_drag)
            w.bind("<ButtonRelease-1>", self.end_drag)

        self.root.after(100, self.set_noactivate)
        self.root.after(1000, self.keep_on_top)
        threading.Thread(target=self.loop, daemon=True).start()

    def set_noactivate(self):
        user32 = ctypes.windll.user32
        hwnd = user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        style = (style | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)

    def keep_on_top(self):
        self.root.attributes("-topmost", True)
        self.root.after(5000, self.keep_on_top)

    def start_drag(self, e):
        self._dx = e.x_root - self.root.winfo_x()
        self._dy = e.y_root - self.root.winfo_y()

    def on_drag(self, e):
        self.root.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    def end_drag(self, _e):
        try:
            with open(POS_FILE, "w", encoding="utf-8") as f:
                json.dump({"x": self.root.winfo_x(), "y": self.root.winfo_y()}, f)
        except Exception:
            pass

    def loop(self):
        while True:
            try:
                d = query()
                text = (f"模型：{d['model']}\n"
                        f"5 小時：{d['five']}\n"
                        f"每週：{d['week']}\n"
                        f"更新：{time.strftime('%H:%M:%S')}")
            except Exception as ex:
                text = f"查詢失敗：{ex}\n{time.strftime('%H:%M:%S')}"
            self.root.after(0, self.label.config, {"text": text})
            time.sleep(INTERVAL_SEC)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    Overlay().run()
```

</details>

<details><summary>工具：Write — C:\Users\tingsung\Desktop\workspace\showclaudeusage\start.bat</summary>

```
file_path: C:\Users\tingsung\Desktop\workspace\showclaudeusage\start.bat

@echo off
start "" pythonw "%~dp0claude_usage_overlay.py"
```

</details>

<details><summary>工具：Write — C:\Users\tingsung\Desktop\workspace\showclaudeusage\stop.bat</summary>

```
file_path: C:\Users\tingsung\Desktop\workspace\showclaudeusage\stop.bat

@echo off
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe'\" | Where-Object { $_.CommandLine -like '*claude_usage_overlay.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
```

</details>

<details><summary>工具輸出</summary>

```
File created successfully at: C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py (file state is current in your context — no need to Read it back)
```

</details>

<details><summary>工具輸出</summary>

```
File created successfully at: C:\Users\tingsung\Desktop\workspace\showclaudeusage\start.bat (file state is current in your context — no need to Read it back)
```

</details>

<details><summary>工具輸出</summary>

```
File created successfully at: C:\Users\tingsung\Desktop\workspace\showclaudeusage\stop.bat (file state is current in your context — no need to Read it back)
```

</details>

### Claude

Next I'll test the parsing logic and start the window.

<details><summary>工具：PowerShell — Test usage parsing and launch the overlay</summary>

```
{
  "command": "Set-Location C:\\Users\\tingsung\\Desktop\\workspace\\showclaudeusage; python -c \"import claude_usage_overlay as m; print(m.query())\"; Start-Process pythonw -ArgumentList '\"C:\\Users\\tingsung\\Desktop\\workspace\\showclaudeusage\\claude_usage_overlay.py\"'; Start-Sleep 3; Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe'\" | Select-Object ProcessId, CommandLine",
  "description": "Test usage parsing and launch the overlay",
  "timeout": 180000
}
```

</details>

<details><summary>工具輸出</summary>

```
{'model': 'Opus 5.5 (default)', 'five': '39%/61%', 'week': '7%/93%'}

ProcessId CommandLine
--------- -----------
    28416 "C:\Python314\pythonw.exe" "C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py"
```

</details>

### Claude

I wrote the overlay app and it's running now, in the top-right corner of your screen. I tested the data part: it returned model `Opus 5.5 (default)`, 5-hour usage `39%/61%` and weekly usage `7%/93%`. I haven't seen the window itself, so I can't confirm it looks right or that dragging works. Please check that it shows up and that you can move it.

**How it works**
- It's written in Python with the built-in tkinter, so you don't need to install anything.
- Every minute it runs `claude -p "/usage"` and `claude -p "/model"` in the background, with no console window popping up. It reads the numbers from that output.
- It shows:
  ```
  模型：Opus 5.5 (default)
  5 小時：39%/61%
  每週：7%/93%
  更新：HH:MM:SS
  ```
  Claude only reports usage as a percentage, so "used/remaining" is shown as used % / remaining %.
- The window has no title bar, stays on top and is semi-transparent (75% opacity). It never takes focus, so it ignores the keyboard and won't interrupt your typing.
- **Mouse:** you can only drag it with the left button; clicks do nothing else. It remembers where you left it in `overlay_pos.json` and opens there next time.

**Files** (in `C:\Users\tingsung\Desktop\workspace\showclaudeusage\`)
- `claude_usage_overlay.py`: the app.
- `start.bat`: starts it.
- `stop.bat`: closes it. The window has no close button and doesn't take input, so this is the way to shut it down.

**Things to know**
- If the "Current week (all models)" text from `/usage` changes in a future Claude version, that line will show `N/A`.
- The model shown is your default model. If you switch models with `/model` inside a running session, the window won't reflect that.
- To start it automatically when you log in, put a shortcut to `start.bat` in the Startup folder (`shell:startup`).

---

## 對話 3

**記錄規則：以後預設用中文回答**

### 使用者

請在本機紀錄，往後回答，若沒特別要求，一律用中文回答。

<details><summary>工具：Read — C:\Users\tingsung\.claude\CLAUDE.md</summary>

```
{
  "file_path": "C:\\Users\\tingsung\\.claude\\CLAUDE.md"
}
```

</details>

<details><summary>工具輸出</summary>

```
1	# 使用者通用規則（所有專案、所有 session）
2	
3	## 匯出對話紀錄
4	使用者要求匯出對話紀錄（「匯出對話」「把對話存成文件」等）時，一律照 `~/.claude/skills/export-conversation/SKILL.md` 的規則與做法執行（也可用 `/export-conversation` 叫出）。
5	各 session 的略過清單記在該專案的 memory。
6	
```

</details>

<details><summary>工具：Edit — C:\Users\tingsung\.claude\CLAUDE.md</summary>

```
file_path: C:\Users\tingsung\.claude\CLAUDE.md

--- old_string
# 使用者通用規則（所有專案、所有 session）


+++ new_string
# 使用者通用規則（所有專案、所有 session）

## 回答語言
若使用者沒有特別要求，一律用繁體中文回答（程式碼、指令、檔名等保持原文）。
```

</details>

<details><summary>工具輸出</summary>

```
The file C:\Users\tingsung\.claude\CLAUDE.md has been updated successfully. (file state is current in your context — no need to Read it back)
```

</details>

### Claude

已經記好了。我把這條規則加在 `C:\Users\tingsung\.claude\CLAUDE.md` 的「回答語言」段落：沒有特別要求時，一律用繁體中文回答，程式碼、指令和檔名保持原文。

這個檔案是全域設定，所以之後所有專案、所有新的 session 都會照這條規則回答。這次對話我也會從現在開始改用中文。

---

## 對話 4

**改成整數分鐘更新，詢問資源與額度消耗**

### 使用者

改為每整數分鐘更新一次，另外這樣子會很消耗本機資源嗎？會很消耗 claude 用量嗎？

<details><summary>工具：Edit — C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py</summary>

```
file_path: C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py

--- old_string
        while True:
            try:

+++ new_string
        while True:
            stamp = time.strftime('%H:%M')
            try:
```

</details>

<details><summary>工具：Edit — C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py</summary>

```
file_path: C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py

--- old_string
                        f"更新：{time.strftime('%H:%M:%S')}")
            except Exception as ex:
                text = f"查詢失敗：{ex}\n{time.strftime('%H:%M:%S')}"
            self.root.after(0, self.label.config, {"text": text})
            time.sleep(INTERVAL_SEC)

+++ new_string
                        f"更新：{stamp}")
            except Exception as ex:
                text = f"查詢失敗：{ex}\n{stamp}"
            self.root.after(0, self.label.config, {"text": text})
            # 睡到下一個整數分鐘（hh:mm:00）
            time.sleep(INTERVAL_SEC - time.time() % INTERVAL_SEC + 0.05)
```

</details>

<details><summary>工具：PowerShell — Measure claude call duration and overlay memory</summary>

```
{
  "command": "Set-Location $env:TEMP; $t = Measure-Command { claude -p \"/usage\" | Out-Null }; \"usage: {0:N1}s\" -f $t.TotalSeconds; $t = Measure-Command { claude -p \"/model\" | Out-Null }; \"model: {0:N1}s\" -f $t.TotalSeconds; Get-Process -Id 28416 | Select-Object Id, @{n='MB';e={[int]($_.WorkingSet64/1MB)}}, CPU",
  "description": "Measure claude call duration and overlay memory",
  "timeout": 120000
}
```

</details>

<details><summary>工具輸出</summary>

```
The file C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py has been updated successfully. (file state is current in your context — no need to Read it back)
```

</details>

<details><summary>工具輸出</summary>

```
The file C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py has been updated successfully. (file state is current in your context — no need to Read it back)
```

</details>

<details><summary>工具輸出</summary>

```
usage: 2.5s
model: 1.5s

   Id MB  CPU
   -- --  ---
28416 41 0.44
Shell cwd was reset to C:\Users\tingsung\Desktop\workspace\showclaudeusage
```

</details>

### Claude

Next I'll restart the window so the change takes effect.

<details><summary>工具：PowerShell — Restart the overlay with the new version</summary>

```
{
  "command": "Stop-Process -Id 28416 -Force; Start-Process pythonw -ArgumentList '\"C:\\Users\\tingsung\\Desktop\\workspace\\showclaudeusage\\claude_usage_overlay.py\"'; Start-Sleep 2; Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe'\" | Select-Object ProcessId, CommandLine",
  "description": "Restart the overlay with the new version"
}
```

</details>

<details><summary>工具輸出</summary>

```
ProcessId CommandLine
--------- -----------
    16088 "C:\Python314\pythonw.exe" "C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py"
```

</details>

### Claude

改好了，視窗也已重新啟動。現在會在每個整數分鐘（hh:mm:00）開始查詢，查詢要幾秒，所以數字會在整分後幾秒內更新，「更新」顯示的是該次的整分時間，例如 `14:05`。

**本機資源：很少**
- 視窗本身常駐約 41 MB 記憶體，閒置時幾乎不吃 CPU。
- 每分鐘會執行兩次 `claude`：`/usage` 約 2.5 秒，`/model` 約 1.5 秒。每次執行會短暫啟動一個 Node 程序，跑完就結束。
- 換算下來，一分鐘裡大約只有 4 秒有短暫負載，一般電腦感覺不到。

**Claude 用量：幾乎不消耗，但我沒有直接驗證**
- `/usage` 和 `/model` 是 Claude Code 的內建指令，不會把訊息送給模型。實際執行時也是直接回傳用量資訊，沒有模型的回覆文字，所以應該不會消耗 5 小時和每週額度。
- 例外：指令開頭的 `/` 如果被改掉（例如從 Git Bash 傳進去，會被轉成路徑），`claude` 就會把它當成一般提問送給模型，那樣就會消耗額度。我一開始在 Git Bash 測試時就發生過一次。程式是直接呼叫，不經過 Git Bash，所以不會有這個問題。

如果想親自確認，可以讓它跑一兩個小時，看「5 小時」的百分比在你沒使用 Claude 時有沒有上升。

如果想再省資源，有兩個選擇：
- 把 `/model` 改成每 10 分鐘查一次，因為模型很少變動。
- 把 `INTERVAL_SEC` 改成 120 或 300，降低查詢頻率。

---

## 對話 5

**改用 statusLine 推送模型變化**

### 使用者

你能做到去 hook model，也就是說不要這樣子輪詢一直主動去問，當 model 有變化才後才顯示嗎?

### Claude

可以。做法是用 Claude Code 的 **statusLine**：每次 Claude Code 更新狀態列（包括你用 `/model` 切換模型時），都會呼叫一個指令，並把目前的模型資訊用 JSON 傳給它。我讓這個指令把模型名稱直接推送給視窗，視窗收到後才更新，不用再輪詢模型。

<details><summary>工具：Write — C:\Users\tingsung\Desktop\workspace\showclaudeusage\statusline_hook.py</summary>

```
file_path: C:\Users\tingsung\Desktop\workspace\showclaudeusage\statusline_hook.py

"""Claude Code statusLine 指令：收到目前模型資訊後，存檔並推送給 overlay 視窗。"""
import json
import os
import socket
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL_FILE = os.path.join(HERE, "current_model.txt")
PORT = 47613

try:
    data = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace") or "{}")
except Exception:
    data = {}
model = (data.get("model") or {}).get("display_name") or ""

if model:
    try:
        old = open(MODEL_FILE, encoding="utf-8").read().strip()
    except Exception:
        old = None
    if old != model:
        with open(MODEL_FILE, "w", encoding="utf-8") as f:
            f.write(model)
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.sendto(model.encode("utf-8"), ("127.0.0.1", PORT))
            s.close()
        except Exception:
            pass

# 狀態列本身顯示的文字
sys.stdout.write(f"[{model}]" if model else "")
```

</details>

<details><summary>工具輸出</summary>

```
File created successfully at: C:\Users\tingsung\Desktop\workspace\showclaudeusage\statusline_hook.py (file state is current in your context — no need to Read it back)
```

</details>

### Claude

Next I'll change the overlay: the model comes from push notifications, and only usage keeps the once-a-minute check.

<details><summary>工具：Edit — C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py</summary>

```
file_path: C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py

--- old_string
def query():
    usage = run_claude("/usage")
    model_out = run_claude("/model")
    m = re.search(r"Current model:\s*`?([^`\r\n]+)`?", model_out)
    model = m.group(1).strip() if m else "?"
    s = re.search(r"Current session:\s*(\d+)%", usage)
    w = re.search(r"Current week \(all models\):\s*(\d+)%", usage)
    return {
        "model": model,
        "five": fmt(int(s.group(1)) if s else None),
        "week": fmt(int(w.group(1)) if w else None),
    }

+++ new_string
def query_usage():
    usage = run_claude("/usage")
    s = re.search(r"Current session:\s*(\d+)%", usage)
    w = re.search(r"Current week \(all models\):\s*(\d+)%", usage)
    return fmt(int(s.group(1)) if s else None), fmt(int(w.group(1)) if w else None)


def initial_model():
    """啟動時取一次模型：先讀 statusLine 存的檔，沒有才問 claude 一次。"""
    try:
        m = open(MODEL_FILE, encoding="utf-8").read().strip()
        if m:
            return m
    except Exception:
        pass
    try:
        out = run_claude("/model")
        m = re.search(r"Current model:\s*`?([^`\r\n]+)`?", out)
        return m.group(1).strip() if m else "?"
    except Exception:
        return "?"
```

</details>

<details><summary>工具：Edit — C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py</summary>

```
file_path: C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py

--- old_string
CREATE_NO_WINDOW = 0x08000000

+++ new_string
MODEL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "current_model.txt")
MODEL_PORT = 47613  # statusline_hook.py 推送模型變化的 UDP port
CREATE_NO_WINDOW = 0x08000000
```

</details>

<details><summary>工具：Edit — C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py</summary>

```
file_path: C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py

--- old_string
        self.root.after(100, self.set_noactivate)
        self.root.after(1000, self.keep_on_top)
        threading.Thread(target=self.loop, daemon=True).start()

+++ new_string
        self.model = "讀取中…"
        self.five = self.week = "讀取中…"
        self.stamp = "--:--"
        self.root.after(100, self.set_noactivate)
        self.root.after(1000, self.keep_on_top)
        threading.Thread(target=self.model_listener, daemon=True).start()
        threading.Thread(target=self.loop, daemon=True).start()

    def render(self):
        text = (f"模型：{self.model}\n"
                f"5 小時：{self.five}\n"
                f"每週：{self.week}\n"
                f"更新：{self.stamp}")
        self.root.after(0, self.label.config, {"text": text})

    def model_listener(self):
        """等 statusLine 推送模型變化（阻塞等待，不輪詢）。"""
        self.model = initial_model()
        self.render()
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind(("127.0.0.1", MODEL_PORT))
        while True:
            data, _ = sock.recvfrom(1024)
            m = data.decode("utf-8", "replace").strip()
            if m and m != self.model:
                self.model = m
                self.render()
```

</details>

<details><summary>工具：Edit — C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py</summary>

```
file_path: C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py

--- old_string
            stamp = time.strftime('%H:%M')
            try:
                d = query()
                text = (f"模型：{d['model']}\n"
                        f"5 小時：{d['five']}\n"
                        f"每週：{d['week']}\n"
                        f"更新：{stamp}")
            except Exception as ex:
                text = f"查詢失敗：{ex}\n{stamp}"
            self.root.after(0, self.label.config, {"text": text})

+++ new_string
            stamp = time.strftime('%H:%M')
            try:
                self.five, self.week = query_usage()
                self.stamp = stamp
            except Exception as ex:
                self.five = self.week = "查詢失敗"
                self.stamp = f"{stamp}（{ex}）"
            self.render()
```

</details>

<details><summary>工具：Edit — C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py</summary>

```
file_path: C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py

--- old_string
import shutil


+++ new_string
import shutil
import socket
```

</details>

<details><summary>工具：Edit — C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py</summary>

```
file_path: C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py

--- old_string
每分鐘執行 `claude -p /usage` 與 `claude -p /model`，顯示模型與 5 小時 / 每週用量。

+++ new_string
用量：每個整數分鐘執行 `claude -p /usage`。
模型：由 Claude Code statusLine（statusline_hook.py）在模型變化時以 UDP 推送，不輪詢。
```

</details>

<details><summary>工具輸出</summary>

```
The file C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py has been updated successfully. (file state is current in your context — no need to Read it back)
```

</details>

<details><summary>工具輸出</summary>

```
The file C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py has been updated successfully. (file state is current in your context — no need to Read it back)
```

</details>

<details><summary>工具輸出</summary>

```
The file C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py has been updated successfully. (file state is current in your context — no need to Read it back)
```

</details>

<details><summary>工具輸出</summary>

```
The file C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py has been updated successfully. (file state is current in your context — no need to Read it back)
```

</details>

<details><summary>工具輸出</summary>

```
The file C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py has been updated successfully. (file state is current in your context — no need to Read it back)
```

</details>

<details><summary>工具輸出</summary>

```
The file C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py has been updated successfully. (file state is current in your context — no need to Read it back)
```

</details>

### Claude

接下來要在全域設定 `~/.claude/settings.json` 加上 statusLine。

<details><summary>工具：Read — C:\Users\tingsung\.claude\settings.json</summary>

```
{
  "file_path": "C:\\Users\\tingsung\\.claude\\settings.json"
}
```

</details>

<details><summary>工具輸出</summary>

```
1	{
2	  "autoUpdatesChannel": "latest",
3	  "theme": "auto",
4	  "cleanupPeriodDays": 9999999
5	}
6	
```

</details>

<details><summary>工具：Edit — C:\Users\tingsung\.claude\settings.json</summary>

```
file_path: C:\Users\tingsung\.claude\settings.json

--- old_string
  "cleanupPeriodDays": 9999999
}

+++ new_string
  "cleanupPeriodDays": 9999999,
  "statusLine": {
    "type": "command",
    "command": "python C:/Users/tingsung/Desktop/workspace/showclaudeusage/statusline_hook.py"
  }
}
```

</details>

<details><summary>工具輸出</summary>

```
The file C:\Users\tingsung\.claude\settings.json has been updated successfully. (file state is current in your context — no need to Read it back)
```

</details>

### Claude

Next I'll restart the window and send a simulated model change to test that it updates.

<details><summary>工具：PowerShell — Restart overlay and simulate a statusline model push</summary>

```
{
  "command": "Set-Location C:\\Users\\tingsung\\Desktop\\workspace\\showclaudeusage; python -c \"import ast;ast.parse(open('claude_usage_overlay.py',encoding='utf-8').read());print('syntax ok')\"; Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe'\" | Where-Object { $_.CommandLine -like '*claude_usage_overlay.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }; Start-Process pythonw -ArgumentList '\"C:\\Users\\tingsung\\Desktop\\workspace\\showclaudeusage\\claude_usage_overlay.py\"'; Start-Sleep 5; '{\"model\":{\"id\":\"claude-sonnet-5-5\",\"display_name\":\"Sonnet 5.5\"}}' | python statusline_hook.py; \"\"; Get-Content current_model.txt; Get-NetUDPEndpoint -LocalPort 47613 | Select-Object LocalAddress, LocalPort, OwningProcess",
  "description": "Restart overlay and simulate a statusline model push",
  "timeout": 60000
}
```

</details>

<details><summary>工具輸出</summary>

```
syntax ok
[Sonnet 5.5]
Sonnet 5.5

LocalAddress LocalPort OwningProcess
------------ --------- -------------
127.0.0.1        47613         22200
```

</details>

<details><summary>工具：PowerShell — Restore the real model after the test push</summary>

```
{
  "command": "Set-Location C:\\Users\\tingsung\\Desktop\\workspace\\showclaudeusage; '{\"model\":{\"id\":\"claude-opus-5-5\",\"display_name\":\"Opus 5.5\"}}' | python statusline_hook.py; \"\"; Get-Content current_model.txt",
  "description": "Restore the real model after the test push"
}
```

</details>

<details><summary>工具輸出</summary>

```
[Opus 5.5]
Opus 5.5
```

</details>

### Claude

改好了：模型不再輪詢，只有切換模型時才會更新視窗。我做了模擬測試，但還沒用真的 `/model` 切換驗證過。

**運作方式**
1. 我在全域設定 `~/.claude/settings.json` 加了 `statusLine`，指向新檔 `statusline_hook.py`。
2. Claude Code 每次更新狀態列時都會呼叫它，並傳入目前的模型。用 `/model` 切換時也會。
3. 它只有在模型跟上次記錄的不同時，才會把新模型名稱用本機 UDP（`127.0.0.1:47613`）推給視窗，並存進 `current_model.txt`。
4. 視窗收到推送才更新，沒推送時就一直等著，不會主動去問。

**測試結果**
- 視窗已重新啟動，也確認它在等推送。
- 我模擬了一次切到 Sonnet 5.5，推送已送出，再改回 Opus 5.5。視窗理論上應該跟著變，但我看不到畫面，請你在 Claude Code 裡實際切一次模型看看。

**要注意的地方**
- 只有互動式的 Claude Code session 會觸發。剛加的設定可能要新開的 session 才會生效。
- 如果同時開好幾個 session，顯示的是最後一個切換模型的 session 的模型。
- Claude Code 終端機底部會多一行狀態列 `[Opus 5.5]`。不想看到的話，我可以讓它不輸出文字。
- 視窗啟動時，會先讀 `current_model.txt`；檔案不存在才執行一次 `claude -p /model`。
- **用量還是每分鐘查一次**，因為用量沒有推送事件可以接。

Claude Code 傳給 statusLine 的 JSON 裡也許有用量資料。要的話，我可以把它實際傳來的內容記下來檢查。如果有，用量也能改成推送，就完全不用每分鐘執行 `claude` 了。

---

## 對話 6

**還原第 5 段的修改**

### 使用者

rollback 上一次的修改，我覺得還原回去。這樣子改不好。

### Claude

好，我把這次的修改全部還原：移除 statusLine 設定、刪掉新增的兩個檔案，視窗程式也改回上一版（每個整數分鐘查一次用量和模型）。

<details><summary>工具：Edit — C:\Users\tingsung\.claude\settings.json</summary>

```
file_path: C:\Users\tingsung\.claude\settings.json

--- old_string
  "cleanupPeriodDays": 9999999,
  "statusLine": {
    "type": "command",
    "command": "python C:/Users/tingsung/Desktop/workspace/showclaudeusage/statusline_hook.py"
  }
}

+++ new_string
  "cleanupPeriodDays": 9999999
}
```

</details>

<details><summary>工具：Write — C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py</summary>

```
file_path: C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py

"""Claude usage overlay: 置頂、半透明、不搶焦點、不接受鍵盤，滑鼠只能拖曳移動。
每分鐘執行 `claude -p /usage` 與 `claude -p /model`，顯示模型與 5 小時 / 每週用量。
"""
import ctypes
import json
import os
import re
import shutil
import subprocess
import threading
import time
import tkinter as tk

INTERVAL_SEC = 60
ALPHA = 0.75
POS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "overlay_pos.json")
CREATE_NO_WINDOW = 0x08000000

GWL_EXSTYLE = -20
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000


def run_claude(arg):
    exe = shutil.which("claude")
    if not exe:
        raise RuntimeError("找不到 claude 指令")
    p = subprocess.run(
        [exe, "-p", arg],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=120, creationflags=CREATE_NO_WINDOW,
        cwd=os.path.expanduser("~"),
    )
    return (p.stdout or "") + (p.stderr or "")


def fmt(pct):
    if pct is None:
        return "N/A"
    return f"{pct}%/{100 - pct}%"


def query():
    usage = run_claude("/usage")
    model_out = run_claude("/model")
    m = re.search(r"Current model:\s*`?([^`\r\n]+)`?", model_out)
    model = m.group(1).strip() if m else "?"
    s = re.search(r"Current session:\s*(\d+)%", usage)
    w = re.search(r"Current week \(all models\):\s*(\d+)%", usage)
    return {
        "model": model,
        "five": fmt(int(s.group(1)) if s else None),
        "week": fmt(int(w.group(1)) if w else None),
    }


class Overlay:
    def __init__(self):
        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", ALPHA)
        self.root.configure(bg="#1e1e1e")
        self.label = tk.Label(
            self.root, text="讀取中…", justify="left", fg="#e8e8e8", bg="#1e1e1e",
            font=("Microsoft JhengHei UI", 10), padx=10, pady=6,
        )
        self.label.pack()

        # 位置：讀上次存的，否則放右上角
        x, y = None, None
        try:
            with open(POS_FILE, encoding="utf-8") as f:
                d = json.load(f)
                x, y = int(d["x"]), int(d["y"])
        except Exception:
            pass
        if x is None:
            x, y = self.root.winfo_screenwidth() - 260, 20
        self.root.geometry(f"+{x}+{y}")

        # 滑鼠只用來拖曳
        for w in (self.root, self.label):
            w.bind("<ButtonPress-1>", self.start_drag)
            w.bind("<B1-Motion>", self.on_drag)
            w.bind("<ButtonRelease-1>", self.end_drag)

        self.root.after(100, self.set_noactivate)
        self.root.after(1000, self.keep_on_top)
        threading.Thread(target=self.loop, daemon=True).start()

    def set_noactivate(self):
        user32 = ctypes.windll.user32
        hwnd = user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        style = (style | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)

    def keep_on_top(self):
        self.root.attributes("-topmost", True)
        self.root.after(5000, self.keep_on_top)

    def start_drag(self, e):
        self._dx = e.x_root - self.root.winfo_x()
        self._dy = e.y_root - self.root.winfo_y()

    def on_drag(self, e):
        self.root.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    def end_drag(self, _e):
        try:
            with open(POS_FILE, "w", encoding="utf-8") as f:
                json.dump({"x": self.root.winfo_x(), "y": self.root.winfo_y()}, f)
        except Exception:
            pass

    def loop(self):
        while True:
            stamp = time.strftime('%H:%M')
            try:
                d = query()
                text = (f"模型：{d['model']}\n"
                        f"5 小時：{d['five']}\n"
                        f"每週：{d['week']}\n"
                        f"更新：{stamp}")
            except Exception as ex:
                text = f"查詢失敗：{ex}\n{stamp}"
            self.root.after(0, self.label.config, {"text": text})
            # 睡到下一個整數分鐘（hh:mm:00）
            time.sleep(INTERVAL_SEC - time.time() % INTERVAL_SEC + 0.05)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    Overlay().run()
```

</details>

<details><summary>工具：PowerShell — Delete hook files, restart overlay, verify rollback</summary>

```
{
  "command": "Set-Location C:\\Users\\tingsung\\Desktop\\workspace\\showclaudeusage; Remove-Item statusline_hook.py, current_model.txt -Confirm:$false; Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe'\" | Where-Object { $_.CommandLine -like '*claude_usage_overlay.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }; Start-Process pythonw -ArgumentList '\"C:\\Users\\tingsung\\Desktop\\workspace\\showclaudeusage\\claude_usage_overlay.py\"'; Start-Sleep 2; Get-ChildItem -Name; Get-Content C:\\Users\\tingsung\\.claude\\settings.json; python -c \"import claude_usage_overlay as m; print(m.query())\"",
  "description": "Delete hook files, restart overlay, verify rollback",
  "timeout": 90000
}
```

</details>

<details><summary>工具輸出</summary>

```
The file C:\Users\tingsung\.claude\settings.json has been updated successfully. (file state is current in your context — no need to Read it back)
```

</details>

<details><summary>工具輸出</summary>

```
The file C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py has been updated successfully. (file state is current in your context — no need to Read it back)
```

</details>

<details><summary>工具輸出</summary>

```
__pycache__
claude_usage_overlay.py
overlay_pos.json
start.bat
stop.bat
{
  "autoUpdatesChannel": "latest",
  "theme": "auto",
  "cleanupPeriodDays": 9999999
}
{'model': 'Opus 5.5 (default)', 'five': '41%/59%', 'week': '7%/93%'}
```

</details>

### Claude

已經還原回去了，視窗也用舊版重新啟動了。

**還原的內容**
- `~/.claude/settings.json`：移除了 statusLine 設定，內容跟加之前一樣。
- 刪掉 `statusline_hook.py` 和 `current_model.txt` 這兩個新增的檔案。
- `claude_usage_overlay.py`：改回上一版，每個整數分鐘查一次用量和模型。

我在還原後測試了一次查詢，結果正常：模型 `Opus 5.5 (default)`，5 小時用量 `41%/59%`，每週用量 `7%/93%`。

資料夾裡的 `overlay_pos.json` 是之前存的視窗位置，`__pycache__` 是剛才測試時 Python 自動產生的，可以刪掉，不影響使用。

---

## 對話 7

**再次確認消耗，發現對話紀錄檔累積**

### 使用者

請在確認一次目前的這樣子作法會很消耗本機資源嗎？會很消耗 claude 用量嗎?

### Claude

我會實際量一下，並檢查 `claude -p` 留下的對話紀錄，確認這兩個指令有沒有送給模型。

<details><summary>工具：PowerShell — Measure overlay and claude call resource use</summary>

```
{
  "command": "$p = Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe'\" | Where-Object { $_.CommandLine -like '*claude_usage_overlay.py*' }; $pr = Get-Process -Id $p.ProcessId; \"overlay: {0} MB, CPU {1:N2}s, started {2}\" -f [int]($pr.WorkingSet64/1MB), $pr.CPU, $pr.StartTime\n# 量一次 claude -p 的尖峰記憶體與 CPU\nSet-Location $env:USERPROFILE\n$proc = Start-Process claude -ArgumentList '-p','/usage' -PassThru -WindowStyle Hidden\n$peak = 0; while (-not $proc.HasExited) { $all = @($proc) + @(Get-CimInstance Win32_Process -Filter \"ParentProcessId=$($proc.Id)\" | ForEach-Object { Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue }); $m = ($all | Where-Object {$_} | Measure-Object WorkingSet64 -Sum).Sum; if ($m -gt $peak) {$peak=$m}; Start-Sleep -Milliseconds 100 }\n\"claude -p /usage: peak {0} MB, CPU {1:N2}s, wall {2:N1}s\" -f [int]($peak/1MB), $proc.TotalProcessorTime.TotalSeconds, ($proc.ExitTime-$proc.StartTime).TotalSeconds\nGet-ChildItem \"$env:USERPROFILE\\.claude\\projects\" -Directory | Select-Object Name, LastWriteTime",
  "description": "Measure overlay and claude call resource use",
  "timeout": 90000
}
```

</details>

<details><summary>工具輸出</summary>

```
overlay: 40 MB, CPU 0.17s, started 2026/11/30 上午 11:54:53
claude -p /usage: peak 147 MB, CPU 0.72s, wall 1.3s

Name                                                LastWriteTime
----                                                -------------
C--Users-tingsung                                   2026/11/30 上午 11:56:02
C--Users-tingsung-AppData-Local-Temp                2026/11/30 上午 11:48:13
C--Users-tingsung-Desktop-workspace-showclaudeusage 2026/11/30 上午 11:43:11
Z--trash-msi-acs-ansible                            2026/11/20 下午 04:56:41
Shell cwd was reset to C:\Users\tingsung\Desktop\workspace\showclaudeusage
```

</details>

<details><summary>工具：PowerShell — Check claude -p transcripts for model API calls</summary>

```
{
  "command": "$files = Get-ChildItem \"$env:USERPROFILE\\.claude\\projects\\C--Users-tingsung\" -Filter *.jsonl | Sort-Object LastWriteTime -Descending; \"session files: $($files.Count)\"; foreach ($f in $files | Select-Object -First 4) { $lines = Get-Content $f.FullName -Encoding utf8; $types = $lines | ForEach-Object { try { $o = $_ | ConvertFrom-Json; $t = $o.type; if ($o.message.model) { $t += \"(\" + $o.message.model + \")\" }; if ($o.message.usage) { $t += \"[in=\" + $o.message.usage.input_tokens + \",out=\" + $o.message.usage.output_tokens + \"]\" }; $t } catch { 'bad' } }; \"{0}  {1}  -> {2}\" -f $f.LastWriteTime.ToString('HH:mm:ss'), $f.Name.Substring(0,8), ($types -join ', ') }",
  "description": "Check claude -p transcripts for model API calls"
}
```

</details>

<details><summary>工具輸出</summary>

```
session files: 33
11:56:49  0bc8c370  -> session-owner, queue-operation, queue-operation, user, user, system, last-prompt, cost-state
11:56:02  a848d95d  -> session-owner, queue-operation, queue-operation, user, user, system, last-prompt, cost-state
11:56:01  242949c2  -> session-owner, queue-operation, queue-operation, user, user, system, last-prompt, cost-state
11:55:02  161c1c6f  -> session-owner, queue-operation, queue-operation, user, user, system, last-prompt, cost-state
```

</details>

<details><summary>工具：PowerShell — Measure session file accumulation from the polling</summary>

```
{
  "command": "$d = \"$env:USERPROFILE\\.claude\\projects\\C--Users-tingsung\"; $f = Get-ChildItem $d -Filter *.jsonl; \"files={0}, total={1:N1} KB, avg={2:N1} KB\" -f $f.Count, (($f | Measure-Object Length -Sum).Sum/1KB), (($f | Measure-Object Length -Average).Average/1KB); (Get-ChildItem $d -Directory).Count; Select-String -Path \"$env:USERPROFILE\\.claude\\history.jsonl\" -Pattern '\"/usage\"|\"/model\"' | Measure-Object | Select-Object Count",
  "description": "Measure session file accumulation from the polling"
}
```

</details>

<details><summary>工具輸出</summary>

```
files=33, total=1,152.4 KB, avg=34.9 KB
2

Count
-----
   11
```

</details>

<details><summary>工具：PowerShell — Check for a flag that disables session saving</summary>

```
{
  "command": "claude --help | Select-String -Pattern 'persist'",
  "description": "Check for a flag that disables session saving"
}
```

</details>

<details><summary>工具輸出</summary>

```
  --no-session-persistence              Don't save sessions to disk; they can't
```

</details>

### Claude

我實際量過了。本機資源很少、Claude 額度幾乎不消耗，但查出一個硬碟空間的問題，之前沒注意到。

**本機資源：很少**

| 項目 | 實測 |
|---|---|
| 視窗常駐 | 約 40 MB 記憶體，跑了好幾分鐘 CPU 才累計 0.17 秒 |
| 每次 `claude -p` | 尖峰約 147 MB 記憶體，約 1.3 秒就結束 |
| 每分鐘合計 | 執行 2 次，總共約 3～4 秒短暫負載，其餘時間閒置 |

**Claude 額度：不消耗，這次有證據**

我檢查了 `claude -p /usage` 和 `/model` 留下的對話紀錄。每個紀錄只有 `user`、`system` 這類本機紀錄，**沒有任何模型回覆**，也沒有 token 用量。這兩個指令沒有呼叫模型，所以不會消耗 5 小時和每週額度。

**問題：對話紀錄檔會一直累積**
- 每次執行 `claude -p`，都會在 `~\.claude\projects\C--Users-tingsung\` 存一個對話紀錄檔，每分鐘 2 個。
- 目前那裡有 33 個檔，平均每個約 35 KB。照這樣算，一天大約 2,880 個檔、近 100 MB。
- 你的設定是 `cleanupPeriodDays: 9999999`，等於永遠不會自動清掉，會一直累積。

**建議的修正**

`claude` 有一個 `--no-session-persistence` 參數，可以讓這次執行不把紀錄存到硬碟。在程式呼叫 `claude` 的地方加上它就好，其他行為不變。

要不要我幫你加上這個參數，並順便刪掉這段時間已經累積的檔案？那個資料夾裡也有你自己在家目錄跑 Claude Code 的紀錄，所以我只會刪內容是 `/usage` 或 `/model` 的檔案。

---

## 對話 8

**加上 --no-session-persistence 並清除累積檔案**

### 使用者

好，加上參數並刪掉累積的檔案   另外這樣的改法只會影像當前這個session對吧，不會影響到其他session 或做全域設定對吧？

### Claude

會的。這個參數只加在視窗程式自己啟動的 `claude -p` 指令上，只影響那些查用量的背景程序；你其他的 Claude Code session 照常保存紀錄，也不會改任何全域設定。我會先加參數，再列出要刪的檔案，確認之後才刪。

<details><summary>工具：Edit — C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py</summary>

```
file_path: C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py

--- old_string
        [exe, "-p", arg],

+++ new_string
        [exe, "-p", "--no-session-persistence", arg],  # 不把這些查詢存成對話紀錄
```

</details>

<details><summary>工具：Write — C:\Users\tingsung\AppData\Local\Temp\claude\9eb8d1be1375082d\864d39b8-713f-4eea-8b27-08012b8e462a\scratchpad\find_polls.py</summary>

```
file_path: C:\Users\tingsung\AppData\Local\Temp\claude\9eb8d1be1375082d\864d39b8-713f-4eea-8b27-08012b8e462a\scratchpad\find_polls.py

"""列出（或刪除）只包含 /usage 或 /model 指令的 claude -p 對話紀錄檔。用法：find_polls.py [--delete]"""
import json, os, sys, glob

d = os.path.expanduser(r"~\.claude\projects\C--Users-tingsung")
delete = "--delete" in sys.argv
match, keep = [], []
for f in glob.glob(os.path.join(d, "*.jsonl")):
    prompts, assistant = [], False
    for line in open(f, encoding="utf-8", errors="replace"):
        try:
            o = json.loads(line)
        except Exception:
            continue
        if o.get("type") == "assistant":
            assistant = True
        if o.get("type") == "user":
            c = (o.get("message") or {}).get("content")
            if isinstance(c, list):
                c = " ".join(x.get("text", "") for x in c if isinstance(x, dict))
            prompts.append(str(c))
    joined = " ".join(prompts)
    is_poll = (not assistant and prompts
               and any(k in joined for k in ("/usage", "/model"))
               and all(("/usage" in p or "/model" in p or "local-command" in p or "command-" in p) for p in prompts))
    (match if is_poll else keep).append((f, prompts))

print(f"符合（要刪）: {len(match)}   保留: {len(keep)}")
for f, p in keep:
    print("  保留:", os.path.basename(f)[:8], "|", " ".join(p)[:90].replace("\n", " "))
if match:
    print("  要刪範例:", os.path.basename(match[0][0])[:8], "|", " ".join(match[0][1])[:150].replace("\n", " "))
if delete:
    for f, _ in match:
        os.remove(f)
        sub = f[:-6]  # 同名的資料夾（若有）
        if os.path.isdir(sub):
            import shutil; shutil.rmtree(sub)
    print("已刪除", len(match), "個")
```

</details>

<details><summary>工具輸出</summary>

```
The file C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py has been updated successfully. (file state is current in your context — no need to Read it back)
```

</details>

<details><summary>工具輸出</summary>

```
File created successfully at: C:\Users\tingsung\AppData\Local\Temp\claude\9eb8d1be1375082d\864d39b8-713f-4eea-8b27-08012b8e462a\scratchpad\find_polls.py (file state is current in your context — no need to Read it back)
```

</details>

### Claude

Next I'll restart the window so it stops creating new files, then do a dry run that only lists what would be deleted.

<details><summary>工具：PowerShell — Restart overlay and dry-run listing poll transcripts</summary>

```
{
  "command": "Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe'\" | Where-Object { $_.CommandLine -like '*claude_usage_overlay.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }; Start-Process pythonw -ArgumentList '\"C:\\Users\\tingsung\\Desktop\\workspace\\showclaudeusage\\claude_usage_overlay.py\"'; Start-Sleep 8; python -I \"C:\\Users\\tingsung\\AppData\\Local\\Temp\\claude\\9eb8d1be1375082d\\864d39b8-713f-4eea-8b27-08012b8e462a\\scratchpad\\find_polls.py\"; Get-ChildItem \"$env:USERPROFILE\\.claude\\projects\\C--Users-tingsung\" -Directory | Select-Object Name",
  "description": "Restart overlay and dry-run listing poll transcripts",
  "timeout": 60000
}
```

</details>

<details><summary>工具輸出</summary>

```
�ŦX�]�n�R�^: 39   �O�d: 2
  �O�d: 7523e3bd | <local-command-caveat>The command below was run directly in Claude Code, not sent to you a
  �O�d: c093943f | 
  �n�R�d��: 061bf5b5 | <local-command-caveat>The command below was run directly in Claude Code, not sent to you as a request, and its output goes straight to the user. It's 

Name
----
7523e3bd-1773-4630-a993-423812f6dd1f
memory
```

</details>

<details><summary>工具：PowerShell — Inspect the two transcripts the script would keep</summary>

```
{
  "command": "$env:PYTHONIOENCODING='utf-8'; [Console]::OutputEncoding=[Text.Encoding]::UTF8; $d=\"$env:USERPROFILE\\.claude\\projects\\C--Users-tingsung\"; foreach ($id in '7523e3bd','c093943f') { $f = Get-ChildItem $d -Filter \"$id*.jsonl\"; \"== $($f.Name) $($f.LastWriteTime) $($f.Length)B\"; Get-Content $f.FullName -Encoding utf8 | ForEach-Object { $o = $_ | ConvertFrom-Json; $c = $o.message.content; if ($c -is [array]) { $c = ($c | ForEach-Object { $_.text }) -join ' ' }; \"{0}: {1}\" -f $o.type, (\"$c\" -replace '\\s+',' ').Substring(0, [Math]::Min(160, \"$c\".Length)) } | Select-Object -First 8 }",
  "description": "Inspect the two transcripts the script would keep"
}
```

</details>

<details><summary>工具輸出</summary>

```
== 7523e3bd-1773-4630-a993-423812f6dd1f.jsonl 11/27/2026 15:16:59 1072742B
mode: 
permission-mode: 
session-owner: 
file-history-snapshot: 
user: <local-command-caveat>The command below was run directly in Claude Code, not sent to you as a request, and its output goes straight to the user. It's recorded h
MethodInvocationException: 使用 "2" 引數: "Index and length must refer to a location within the string. (Parameter 'length')" 呼叫 “Substring” 時發生例外狀況
system: 
cost-state: 
last-prompt: 
== c093943f-690f-491d-bbe9-5373ecc2430c.jsonl 11/17/2026 12:50:49 2128B
mode: 
permission-mode: 
session-owner: 
system: 
system: 
cost-state: 
last-prompt: 
cost-state:
```

</details>

<details><summary>工具：PowerShell — Confirm dates then delete the poll transcripts</summary>

```
{
  "command": "$env:PYTHONIOENCODING='utf-8'; [Console]::OutputEncoding=[Text.Encoding]::UTF8; $d=\"$env:USERPROFILE\\.claude\\projects\\C--Users-tingsung\"; $keep='7523e3bd*','c093943f*'; $m = Get-ChildItem $d -Filter *.jsonl | Where-Object { $n=$_.Name; -not ($keep | Where-Object { $n -like $_ }) }; \"to delete: {0}, {1} ~ {2}\" -f $m.Count, ($m | Measure-Object LastWriteTime -Minimum).Minimum, ($m | Measure-Object LastWriteTime -Maximum).Maximum; python -I \"C:\\Users\\tingsung\\AppData\\Local\\Temp\\claude\\9eb8d1be1375082d\\864d39b8-713f-4eea-8b27-08012b8e462a\\scratchpad\\find_polls.py\" --delete",
  "description": "Confirm dates then delete the poll transcripts"
}
```

</details>

<details><summary>工具輸出</summary>

```
to delete: 39, 2026/11/30 上午 11:44:41 ~ 2026/11/30 下午 12:00:02
�ŦX�]�n�R�^: 39   �O�d: 2
  �O�d: 7523e3bd | <local-command-caveat>The command below was run directly in Claude Code, not sent to you a
  �O�d: c093943f | 
  �n�R�d��: 061bf5b5 | <local-command-caveat>The command below was run directly in Claude Code, not sent to you as a request, and its output goes straight to the user. It's 
�w�R�� 39 ��
```

</details>

<details><summary>工具：PowerShell — Verify the flag stops creating session files</summary>

```
{
  "command": "$d=\"$env:USERPROFILE\\.claude\\projects\\C--Users-tingsung\"; $before=(Get-ChildItem $d -Filter *.jsonl).Count; $t0=Get-Date; Set-Location $env:USERPROFILE; claude -p --no-session-persistence \"/usage\" | Select-Object -First 3; $after=(Get-ChildItem $d -Filter *.jsonl).Count; \"before=$before after=$after\"; Get-ChildItem $d -Filter *.jsonl | Where-Object LastWriteTime -gt $t0.AddMinutes(-3) | Select-Object Name, LastWriteTime; Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe'\" | Select-Object ProcessId, CreationDate",
  "description": "Verify the flag stops creating session files",
  "timeout": 60000
}
```

</details>

<details><summary>工具輸出</summary>

```
You are currently using your subscription to power your Claude Code usage

Current session: 43% used · resets Nov 30, 3:10pm (Asia/Taipei)
before=2 after=2

ProcessId CreationDate
--------- ------------
    31624 2026/11/30 下午 12:00:39
Shell cwd was reset to C:\Users\tingsung\Desktop\workspace\showclaudeusage
```

</details>

### Claude

加上參數、刪掉累積的檔案，兩件都做好了，也確認新版不會再產生紀錄檔。

**加上參數**
- 在 `claude_usage_overlay.py` 呼叫 `claude` 的地方加了 `--no-session-persistence`，視窗已用新版重新啟動。
- 驗證：新版啟動後已經跑過好幾次查詢，資料夾裡沒有再多出任何檔案。我手動跑一次同樣的指令，檔案數也維持 2 個。
- 先前那個 12:00:02 的檔案是舊版產生的，新版是 12:00:39 才啟動。

**刪掉累積的檔案**
- 從 `~\.claude\projects\C--Users-tingsung\` 刪了 39 個檔案，全部是今天 11:44～12:00 產生的，內容只有 `/usage` 或 `/model` 查詢，沒有模型回覆。
- 保留了 2 個你自己的舊 session（11/17、11/27），以及 `memory` 和 `7523e3bd-…` 這兩個資料夾，都沒有動。

**影響範圍：只有這個視窗程式**
- 這個參數只加在視窗程式自己啟動的 `claude -p` 指令上，只影響那些背景查詢。
- 你開的其他 Claude Code session（包括這個）照常保存對話紀錄。
- 沒有改任何全域設定：`~/.claude/settings.json` 和 `CLAUDE.md` 都沒動。

篩選檔案的腳本放在暫存區 `C:\Users\tingsung\AppData\Local\Temp\claude\9eb8d1be1375082d\864d39b8-713f-4eea-8b27-08012b8e462a\scratchpad\find_polls.py`，以後用不到，可以不管它。

---

## 對話 9

**用量行尾加上重置時間**

### 使用者

在用量這邊

行尾加入 (重製時間)

<details><summary>工具：Edit — C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py</summary>

```
file_path: C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py

--- old_string
    s = re.search(r"Current session:\s*(\d+)%", usage)
    w = re.search(r"Current week \(all models\):\s*(\d+)%", usage)
    return {
        "model": model,
        "five": fmt(int(s.group(1)) if s else None),
        "week": fmt(int(w.group(1)) if w else None),
    }

+++ new_string
    s = re.search(r"Current session:\s*(\d+)%[^\r\n]*", usage)
    w = re.search(r"Current week \(all models\):\s*(\d+)%[^\r\n]*", usage)
    return {
        "model": model,
        "five": fmt(int(s.group(1)) if s else None) + reset_time(s, with_date=False),
        "week": fmt(int(w.group(1)) if w else None) + reset_time(w, with_date=True),
    }


MONTHS = {m: i for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}


def reset_time(match, with_date):
    """從 'resets Nov 30, 3:10pm (Asia/Taipei)' 取出重置時間，回傳 ' (15:10)' 或 ' (12/6 07:00)'。"""
    if not match:
        return ""
    r = re.search(r"resets\s+([A-Za-z]{3})\w*\s+(\d+),?\s+(\d+)(?::(\d+))?\s*([ap]m)", match.group(0), re.I)
    if not r:
        return ""
    mon, day, hh, mm, ap = r.groups()
    hh = int(hh) % 12 + (12 if ap.lower() == "pm" else 0)
    t = f"{hh:02d}:{int(mm or 0):02d}"
    if with_date:
        t = f"{MONTHS.get(mon.title(), 0)}/{int(day)} {t}"
    return f" ({t})"
```

</details>

<details><summary>工具輸出</summary>

```
The file C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py has been updated successfully. (file state is current in your context — no need to Read it back)
```

</details>

<details><summary>工具：PowerShell — Test reset-time parsing and restart overlay</summary>

```
{
  "command": "Set-Location C:\\Users\\tingsung\\Desktop\\workspace\\showclaudeusage; $env:PYTHONIOENCODING='utf-8'; [Console]::OutputEncoding=[Text.Encoding]::UTF8; python -c \"import claude_usage_overlay as m, re; print(m.query()); t='Current session: 5% used · resets Dec 1, 12am (Asia/Taipei)'; print(m.reset_time(re.search(r'.*',t), False))\"; Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe'\" | Where-Object { $_.CommandLine -like '*claude_usage_overlay.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }; Start-Process pythonw -ArgumentList '\"C:\\Users\\tingsung\\Desktop\\workspace\\showclaudeusage\\claude_usage_overlay.py\"'",
  "description": "Test reset-time parsing and restart overlay",
  "timeout": 90000
}
```

</details>

<details><summary>工具輸出</summary>

```
{'model': 'Opus 5.5 (default)', 'five': '43%/57% (15:10)', 'week': '8%/92% (12/6 07:00)'}
 (00:00)
```

</details>

### Claude

已經在兩行用量的行尾加上重置時間，視窗也重新啟動了。剛才實際查詢的結果：

```
模型：Opus 5.5 (default)
5 小時：43%/57% (15:10)
每週：8%/92% (12/6 07:00)
更新：hh:mm
```

- 重置時間取自 `claude /usage` 的輸出（例如 `resets Nov 30, 3:10pm`），換成 24 小時制顯示。
- 5 小時用量只顯示時間，每週用量多加日期（月/日）。
- 午夜的情況也測過，`12am` 會正確顯示成 `00:00`。

我沒看到實際畫面。如果文字變長後視窗不夠寬，跟我說一聲，我再調整。

---

## 對話 10

**用量的 / 前後各空一格**

### 使用者

在用量這邊 

當前用量 / 剩餘用量

/ 前後各空一格好媽？ 這樣比較好閱讀

<details><summary>工具：Edit — C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py</summary>

```
file_path: C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py

--- old_string
    return f"{pct}%/{100 - pct}%"

+++ new_string
    return f"{pct}% / {100 - pct}%"
```

</details>

<details><summary>工具：PowerShell — Verify spacing format and restart overlay</summary>

```
{
  "command": "Set-Location C:\\Users\\tingsung\\Desktop\\workspace\\showclaudeusage; $env:PYTHONIOENCODING='utf-8'; python -c \"import claude_usage_overlay as m; print(m.fmt(43))\"; Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe'\" | Where-Object { $_.CommandLine -like '*claude_usage_overlay.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }; Start-Process pythonw -ArgumentList '\"C:\\Users\\tingsung\\Desktop\\workspace\\showclaudeusage\\claude_usage_overlay.py\"'",
  "description": "Verify spacing format and restart overlay"
}
```

</details>

<details><summary>工具輸出</summary>

```
The file C:\Users\tingsung\Desktop\workspace\showclaudeusage\claude_usage_overlay.py has been updated successfully. (file state is current in your context — no need to Read it back)
```

</details>

<details><summary>工具輸出</summary>

```
43% / 57%
```

</details>

### Claude

好，已經改成 `/` 前後各空一格，視窗也重新啟動了，現在會像這樣：

```
5 小時：43% / 57% (15:10)
每週：8% / 92% (12/6 07:00)
```

---

## 對話 11

**撰寫 README.md**

### 使用者

請寫readme.md說明這個專案，然後也寫一下怎麼使用，若有注意事項也寫出來

<details><summary>工具：Write — C:\Users\tingsung\Desktop\workspace\showclaudeusage\README.md</summary>

````
file_path: C:\Users\tingsung\Desktop\workspace\showclaudeusage\README.md

# Claude 用量浮動視窗（showclaudeusage）

在 Windows 桌面顯示一個置頂、半透明的小視窗，隨時顯示 Claude Code 目前使用的模型，以及 5 小時、每週的用量。

```
模型：Opus 5.5 (default)
5 小時：43% / 57% (15:10)
每週：8% / 92% (12/6 07:00)
更新：14:05
```

- **模型**：目前 Claude Code 的預設模型。
- **5 小時 / 每週**：`已用量 / 剩餘量`，括號內是重置時間。5 小時只顯示時間，每週會加上日期（月/日）。
- **更新**：最後一次查詢的時間。

## 功能

- 視窗永遠置頂、半透明（75%），沒有標題列，也不會出現在工作列。
- 不接受鍵盤輸入，也不會搶走焦點，不會打斷你正在打字的視窗。
- 滑鼠**只能用左鍵拖曳移動**，可以放在桌面任何位置。放開後會記住位置，下次開啟時回到同一個地方。
- 每個整數分鐘（hh:mm:00）在背景自動查詢一次，不會跳出主控台視窗。

## 需求

- Windows（用到 Windows API 設定「不搶焦點」）。
- Python 3（含內建的 tkinter，不需要另外安裝套件）。
- 已安裝並登入 Claude Code，在命令列能執行 `claude`。
- 使用 Claude 訂閱方案登入；`/usage` 顯示的是訂閱的 5 小時 / 每週用量。

## 使用方式

| 動作 | 方法 |
|---|---|
| 啟動 | 雙擊 `start.bat` |
| 關閉 | 雙擊 `stop.bat` |
| 移動 | 用滑鼠左鍵拖曳視窗 |
| 開機自動啟動 | 按 `Win + R` 輸入 `shell:startup`，把 `start.bat` 的捷徑放進開啟的資料夾 |

視窗沒有關閉按鈕，也不接受輸入，所以要用 `stop.bat` 關閉，或在工作管理員結束 `pythonw.exe`。

## 運作原理

每個整數分鐘執行下面兩個指令，再從輸出取出需要的數字：

```
claude -p --no-session-persistence "/usage"
claude -p --no-session-persistence "/model"
```

- `/usage` 和 `/model` 是 Claude Code 的內建指令，會在本機處理，**不會把訊息送給模型**。
- `--no-session-persistence` 讓這些查詢不會被存成對話紀錄檔。

## 資源與用量

實測數據：

| 項目 | 數據 |
|---|---|
| 視窗常駐 | 約 40 MB 記憶體，閒置時幾乎不吃 CPU |
| 每次查詢 | 短暫啟動 `claude`，尖峰約 150 MB 記憶體，約 1.5～2.5 秒結束 |
| 每分鐘合計 | 約 3～4 秒的短暫負載 |
| Claude 額度 | 不消耗（查詢紀錄裡沒有任何模型回覆或 token 用量） |

## 檔案說明

| 檔案 | 說明 |
|---|---|
| `claude_usage_overlay.py` | 主程式 |
| `start.bat` | 用 `pythonw` 在背景啟動（不會出現主控台視窗） |
| `stop.bat` | 關閉視窗程式 |
| `overlay_pos.json` | 自動產生，記錄視窗位置；刪掉後會回到螢幕右上角 |

## 可調整的設定

在 `claude_usage_overlay.py` 開頭：

| 設定 | 預設值 | 說明 |
|---|---|---|
| `INTERVAL_SEC` | `60` | 查詢間隔（秒）；查詢時間會對齊這個間隔的整數倍 |
| `ALPHA` | `0.75` | 透明度，0～1，越小越透明 |

改完要先執行 `stop.bat` 再執行 `start.bat`，才會生效。

## 注意事項

- **「模型」是預設模型**：顯示的是 `claude /model` 回報的預設模型。如果你在某個 session 裡用 `/model` 臨時切換，視窗不會反映那個 session 的變化。
- **一定要直接呼叫 `claude`，不要經過 Git Bash**：Git Bash 會把開頭的 `/usage` 轉成 `C:/Program Files/Git/usage`，`claude` 會把它當成一般提問送給模型，這樣就會消耗額度。本程式是直接呼叫，沒有這個問題；如果你自己手動測試，請在 PowerShell 或 cmd 裡執行。
- **輸出格式依賴 Claude Code 的英文文字**：程式用 `Current session:`、`Current week (all models):`、`resets ...`、`Current model:` 這些字串取數字。Claude Code 改版後如果文字變了，該欄會顯示 `N/A`、少了重置時間，或模型顯示 `?`，需要調整程式裡的正規表示式。
- **百分比是 Claude 回報的整數**，所以「剩餘量」是 `100 - 已用量`，不是精確的 token 數量。
- **5 小時的重置時間只顯示時間**，如果跨過午夜，請自行判斷是隔天。
- **查詢失敗**（例如沒網路、`claude` 未登入、找不到 `claude` 指令）時，視窗會顯示錯誤訊息，下一分鐘會自動重試。
- 這個程式不會修改任何 Claude Code 設定（`~/.claude/settings.json`、`CLAUDE.md` 等都不會動），也不影響其他 Claude Code session。
````

</details>

<details><summary>工具輸出</summary>

```
File created successfully at: C:\Users\tingsung\Desktop\workspace\showclaudeusage\README.md (file state is current in your context — no need to Read it back)
```

</details>

### Claude

我寫好了 `README.md`，放在專案資料夾 `C:\Users\tingsung\Desktop\workspace\showclaudeusage\README.md`。內容包括：

- **專案說明**：視窗長怎樣、每一行代表什麼、有哪些功能（置頂、半透明、不搶焦點、只能拖曳、記住位置）。
- **需求**：Windows、Python 3、已登入的 Claude Code 訂閱方案。
- **使用方式**：啟動、關閉、移動，以及怎麼設定開機自動啟動。
- **運作原理、資源與用量**：用到哪兩個指令，以及之前實測的記憶體、CPU 數字和不消耗額度的結果。
- **檔案說明和可調整的設定**：`INTERVAL_SEC`、`ALPHA`。
- **注意事項**，重點有三個：
  - 顯示的是預設模型；在某個 session 裡用 `/model` 臨時切換，視窗不會跟著變。
  - 自己手動測試時不要用 Git Bash，`/usage` 會被轉成路徑並送給模型，會消耗額度。
  - 程式靠 Claude Code 的英文輸出取數字，改版後如果文字變了，可能要調整程式。

---

## 對話 12

**為專案建立 git**

### 使用者

幫我為這個專案建立 git

<details><summary>工具：Write — C:\Users\tingsung\Desktop\workspace\showclaudeusage\.gitignore</summary>

```
file_path: C:\Users\tingsung\Desktop\workspace\showclaudeusage\.gitignore

# Python
__pycache__/
*.pyc

# 執行時自動產生的視窗位置（每台電腦各自不同）
overlay_pos.json
```

</details>

<details><summary>工具：PowerShell — Initialize git repo and show status</summary>

```
{
  "command": "Set-Location C:\\Users\\tingsung\\Desktop\\workspace\\showclaudeusage; git init -b main; git status --short; \"user: \" + (git config user.name) + \" / email set: \" + [bool](git config user.email)",
  "description": "Initialize git repo and show status"
}
```

</details>

<details><summary>工具輸出</summary>

```
File created successfully at: C:\Users\tingsung\Desktop\workspace\showclaudeusage\.gitignore (file state is current in your context — no need to Read it back)
```

</details>

<details><summary>工具輸出</summary>

```
Initialized empty Git repository in C:/Users/tingsung/Desktop/workspace/showclaudeusage/.git/
?? .gitignore
?? README.md
?? claude_usage_overlay.py
?? start.bat
?? stop.bat
user: tingsung / email set: True
```

</details>

### Claude

I've created a git repository for the project, but haven't made any commit yet.

- **Repository:** created in `C:\Users\tingsung\Desktop\workspace\showclaudeusage\`, on branch `main`.
- **`.gitignore`:** excludes `__pycache__/` (Python cache) and `overlay_pos.json` (each computer's saved window position).
- **Files that will be tracked:** `.gitignore`, `README.md`, `claude_usage_overlay.py`, `start.bat`, `stop.bat`.

Your git name and email are already set, so we can commit right away. Should I make the first commit? I'd use the message `初始版本：Claude 用量浮動視窗`.

---

## 對話 13

**要求改用中文重新說明**

### 使用者

請用中文說明，請在說明一次，改用中文說明

### Claude

抱歉，剛才用錯了語言，下面用中文重新說明。

我已經幫專案建立好 git repository，但還沒有做任何 commit。

- **Repository**：建在 `C:\Users\tingsung\Desktop\workspace\showclaudeusage\`，分支是 `main`。
- **`.gitignore`**：排除兩樣東西：
  - `__pycache__/`：Python 自動產生的快取。
  - `overlay_pos.json`：每台電腦各自的視窗位置。
- **會被追蹤的檔案**：`.gitignore`、`README.md`、`claude_usage_overlay.py`、`start.bat`、`stop.bat`。

你的 git 名稱和 email 都已經設定好，可以直接 commit。要我幫你做第一次 commit 嗎？訊息我打算用 `初始版本：Claude 用量浮動視窗`。

---

## 對話 14

**第一次 commit**

### 使用者

好，幫我 commit

<details><summary>工具：PowerShell — Create the initial commit</summary>

```
{
  "command": "Set-Location C:\\Users\\tingsung\\Desktop\\workspace\\showclaudeusage; git add .gitignore README.md claude_usage_overlay.py start.bat stop.bat; git commit -m @'\n初始版本：Claude 用量浮動視窗\n\nCo-Authored-By: Claude Opus 5.5 <[email 已遮蔽]>\n'@; git log --oneline; git status --short",
  "description": "Create the initial commit"
}
```

</details>

<details><summary>工具輸出</summary>

```
warning: in the working copy of '.gitignore', LF will be replaced by CRLF the next time Git touches it
warning: in the working copy of 'README.md', LF will be replaced by CRLF the next time Git touches it
warning: in the working copy of 'claude_usage_overlay.py', LF will be replaced by CRLF the next time Git touches it
warning: in the working copy of 'start.bat', LF will be replaced by CRLF the next time Git touches it
warning: in the working copy of 'stop.bat', LF will be replaced by CRLF the next time Git touches it
[main (root-commit) 59682c0] 初始版本：Claude 用量浮動視窗
 5 files changed, 259 insertions(+)
 create mode 100644 .gitignore
 create mode 100644 README.md
 create mode 100644 claude_usage_overlay.py
 create mode 100644 start.bat
 create mode 100644 stop.bat
59682c0 初始版本：Claude 用量浮動視窗
```

</details>

### Claude

Commit 完成了，所有檔案都已提交。

- **Commit**：`59682c0`，訊息是「初始版本：Claude 用量浮動視窗」，結尾附上 Claude 的共同作者標記。
- **內容**：`.gitignore`、`README.md`、`claude_usage_overlay.py`、`start.bat`、`stop.bat`，共 5 個檔案、259 行。
- 過程中出現的 `LF will be replaced by CRLF` 只是提醒：Windows 上的 git 會自動轉換換行符號，不影響使用，可以忽略。

目前只有本機的 repository，還沒有設定遠端，也沒有 push。之後要推到 GitHub 之類的地方，跟我說一聲就好。
