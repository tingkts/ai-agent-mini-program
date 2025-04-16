# launch4camerapreview：Jetson 四分割攝影機預覽的 install.sh 試跑與 CameraTool 相容性檢查、ESC 退出修正、4K 全螢幕修正開發紀錄

- **Session ID**：`9450c959-9386-48c3-a66a-2e6eb631932b`
- **Session 目錄**（`claude --resume 9450c959-9386-48c3-a66a-2e6eb631932b` 需在此目錄執行）：`/media/jetsonorinnanohome/task-demo-chat/camera4previewinone`
- **原始紀錄檔**：`/home/ting/.claude/projects/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/9450c959-9386-48c3-a66a-2e6eb631932b.jsonl`
- **匯出時間**：2026-11-20 10:28:41

## Outline

| # | 對話標題 |
|---|---|
| 3 | [install.sh 安裝哪些套件、對系統的影響](#對話-3) |
| 4 | [install.sh 加入試跑 (dry-run) 功能](#對話-4) |
| 5 | [Review CameraTool.desktop 與「不可影響 CameraTool」準則](#對話-5) |
| 6 | [加入 CameraTool 相容性檢查與「不可修改 CameraTool 代碼」準則](#對話-6) |
| 7 | [背景搜尋完成：另一份 CameraTool.desktop 備份](#對話-7) |
| 8 | [ESC 退出修正與資源釋放檢查](#對話-8) |
| 9 | [整理要加入 git 的檔案 (只說明)](#對話-9) |
| 20 | [4K 螢幕只顯示左上角：改為原生解析度全螢幕與自動挑選攝影機模式](#對話-20) |

## 匯出歷史

| 次數 | 要求匯出時間 | 在第幾段對話提出匯出 | 文件收錄了哪幾段 | 匯出檔名 |
|---|---|---|---|---|
| 1 | 2026-11-19 11:05:59 | 第 19 段 | 第 3、4、5、6、7、8、9 段 | `conversation-export-2026-11-19-11-06-09.md` |
| 2 | 2026-11-20 10:28:35 | 第 22 段 | 第 3、4、5、6、7、8、9、20 段 | `conversation-export-2026-11-20-10-28-41.md` |

---

## 對話 3

**install.sh 安裝哪些套件、對系統的影響**

### 使用者

@install.sh 請問這裡面裝了那些套件？這些套件會影響到目前的系統？

### Claude

## install.sh 會安裝哪些套件

腳本只裝**目前缺少的**套件。每一項都會先檢查，已經有的就跳過。

| 檢查條件 | 缺少時安裝 | 用途 | 大小 |
|---|---|---|---|
| `import numpy` 失敗 | `python3-numpy` | 陣列運算 | 小 |
| `import cv2` 失敗 | `python3-opencv` | 影像處理 | **大，有風險（見下方）** |
| `import PIL` 失敗 | `python3-pil` | 繪製中文字 | 小 |
| `gi` 或 GStreamer binding 無法載入 | `python3-gi`、`gir1.2-gstreamer-1.0`、`gir1.2-gst-plugins-base-1.0` | Python 呼叫 GStreamer | 小 |
| 找不到 `xrandr` | `x11-xserver-utils` | 查詢螢幕解析度 | 小 |
| 找不到 `zenity` | `zenity` | 錯誤或提示對話框 | 中（會帶入 GTK 相關套件） |
| 系統沒有 Noto Sans CJK 字型 | `fonts-noto-cjk` | 中文字型 | 約 100 MB 以上 |

只要有任何一項缺少，腳本就會先執行 `sudo apt-get update`。這個指令只更新套件清單，不會升級系統。

## 對目前系統的影響

**大多數情況影響很小。** 這些都是 Ubuntu 官方套件，而且已經有的不會重裝。在一般 JetPack 系統上，通常只會裝到 `zenity` 或 `fonts-noto-cjk`。

**需要注意的地方：**

1. **`python3-opencv` 的風險最大。** JetPack 內建 NVIDIA 版 OpenCV（套件名稱如 `libopencv`、`libopencv-python`），正常情況下 `import cv2` 會成功，腳本就不會安裝。但如果 cv2 剛好無法 import（例如 OpenCV 被移除過，或系統是精簡安裝），apt 會改裝 Ubuntu 版的 `libopencv-*`。Ubuntu 版可能和 NVIDIA 版衝突，甚至導致 NVIDIA 版被移除，失去 CUDA 加速版本。建議安裝前先自己檢查：
   ```bash
   python3 -c "import cv2; print(cv2.__version__)"
   ```
2. **`apt-get install -y` 會自動同意。** 如果新套件需要較新版本的相依函式庫，這些函式庫可能被一起升級，而且不會先詢問。
3. **檢查和執行用的 Python 可能不同。** 檢查時用的是 PATH 裡的 `python3`，但桌面捷徑固定用 `/usr/bin/python3` 執行。如果您在 venv 或 conda 環境裡執行 install.sh，可能檢查通過，實際執行時卻缺套件。建議在沒有啟用任何虛擬環境的終端機執行。

## 套件以外的系統變更

- **使用者群組**：如果您還不在 `video` 群組，腳本會執行 `sudo usermod -aG video $USER`，重新登入後生效。這是修改帳號權限，不是安裝套件。
- **產生的檔案**（都在使用者目錄內，不影響系統）：
  - 專案目錄下的 `launch4camerapreview.png`（圖示）和 `launch4camerapreview.desktop`
  - `~/.local/share/applications/launch4camerapreview.desktop`（應用程式選單）
  - 桌面上的 `launch4camerapreview.desktop`，並用 `gio` 標記為可信任
- 腳本只會檢查 `nvarguscamerasrc` 存不存在，找不到時只會顯示警告，不會安裝任何東西。

如果想先看實際會裝哪些套件再決定，可以把第 21–22 行改成先印出 `PKGS` 並詢問確認，或把 `-y` 拿掉。需要的話我可以幫您改。

---

## 對話 4

**install.sh 加入試跑 (dry-run) 功能**

### 使用者

請先修改 install.sh 加入 dry run 功能

先什麼都不要裝，也什麼都不要改設定
，或是需要的設定哪些還有有設過

最後列表出來什麼套件已經滿足，什麼套件沒有

原則就是試跑一次什麼都不要修改

<details><summary>工具：Write — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/install.sh</summary>

```
file_path: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/install.sh

#!/usr/bin/env bash
# 安裝 launch4camerapreview 桌面應用 (應用程式選單 + 桌面圖示)
# 用法: ./install.sh            實際安裝
#       ./install.sh --dry-run  試跑: 只檢查並列出狀態, 不安裝、不修改任何東西
set -e

DRY_RUN=0
case "${1:-}" in
    -n|--dry-run) DRY_RUN=1 ;;
    -h|--help)    sed -n '2,4p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    "") ;;
    *) echo "未知參數: $1 (可用: --dry-run)" >&2; exit 2 ;;
esac

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
APP="$APP_DIR/launch4camerapreview.py"
ICON="$APP_DIR/launch4camerapreview.png"
DESKTOP_FILE="launch4camerapreview.desktop"
APPS_DIR="$HOME/.local/share/applications"
DESKTOP_DIR="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"

# ---- 相依套件檢查 (只讀, 不會修改系統) ----
PKGS=(); DEP_OK=(); DEP_MISS=()
dep() {   # dep <名稱> <缺少時要裝的套件> <檢查指令...>
    local name="$1" pkgs="$2" arr; shift 2
    if "$@" >/dev/null 2>&1; then
        DEP_OK+=("$name")
    else
        DEP_MISS+=("$name  →  $pkgs")
        read -ra arr <<<"$pkgs"; PKGS+=("${arr[@]}")
    fi
}
has_gst_gi()   { python3 -c "import gi; gi.require_version('Gst','1.0'); gi.require_version('GstVideo','1.0')"; }
has_cjk_font() { fc-list 2>/dev/null | grep -qi 'Noto Sans CJK'; }

dep "numpy"                    "python3-numpy"     python3 -c "import numpy"
dep "OpenCV (cv2)"             "python3-opencv"    python3 -c "import cv2"
dep "Pillow (PIL)"             "python3-pil"       python3 -c "import PIL"
dep "PyGObject + GStreamer"    "python3-gi gir1.2-gstreamer-1.0 gir1.2-gst-plugins-base-1.0" has_gst_gi
dep "xrandr"                   "x11-xserver-utils" command -v xrandr
dep "zenity"                   "zenity"            command -v zenity
dep "Noto Sans CJK 字型"       "fonts-noto-cjk"    has_cjk_font

# ======================================================================
#  試跑模式: 只列出狀態, 不做任何修改
# ======================================================================
if [ "$DRY_RUN" = 1 ]; then
    if [ -t 1 ]; then G=$'\e[32m'; R=$'\e[31m'; Y=$'\e[33m'; B=$'\e[1m'; N=$'\e[0m'; else G=; R=; Y=; B=; N=; fi
    ok()   { echo "  ${G}✔${N} $*"; }
    no()   { echo "  ${R}✘${N} $*"; }
    warn() { echo "  ${Y}!${N} $*"; }
    ACTIONS=()

    echo "${B}===== 試跑 (dry-run): 不會安裝、不會修改任何東西 =====${N}"
    echo

    echo "${B}【Python 環境】${N}"
    PY="$(command -v python3 || true)"
    if [ "$PY" = /usr/bin/python3 ]; then
        ok "python3 = $PY ($(python3 --version 2>&1))"
    else
        warn "python3 = ${PY:-找不到} — 但桌面捷徑使用 /usr/bin/python3, 檢查結果可能與實際執行不同 (是否在 venv/conda 中?)"
    fi
    echo

    echo "${B}【相依套件】${N}"
    for d in "${DEP_OK[@]}";   do ok "$d"; done
    for d in "${DEP_MISS[@]}"; do no "$d"; done
    if python3 -c "import cv2" >/dev/null 2>&1; then
        CV_INFO="$(python3 -c "import cv2; print(cv2.__version__, cv2.__file__)" 2>/dev/null)"
        CV_FILE="${CV_INFO#* }"
        CV_PKG="$(dpkg -S "$CV_FILE" 2>/dev/null | cut -d: -f1 || true)"
        echo "      OpenCV ${CV_INFO%% *}  來源: ${CV_PKG:-非 apt 套件 (可能是 pip 或自行編譯)}"
    fi
    echo

    if [ ${#PKGS[@]} -gt 0 ]; then
        echo "${B}【apt 模擬安裝】${N} (apt-get -s, 使用目前的套件清單, 未執行 apt-get update)"
        SIM="$(LC_ALL=C apt-get -s install "${PKGS[@]}" 2>&1)" || true
        INST="$(grep '^Inst ' <<<"$SIM" || true)"
        REMV="$(grep '^Remv ' <<<"$SIM" || true)"
        ERRS="$(grep '^E:' <<<"$SIM" || true)"
        if [ -n "$INST" ]; then
            echo "  將安裝/升級 $(wc -l <<<"$INST") 個套件 (含相依):"
            sed -E 's/^Inst ([^ ]+) (\[[^]]+\] )?\(([^ ]+).*/\1 \2→ \3/; s/^/    /' <<<"$INST"
            UPG="$(grep -c '^Inst [^ ]* \[' <<<"$INST" || true)"
            [ "$UPG" -gt 0 ] && warn "其中 $UPG 個是升級既有套件 (上方標有 [舊版本] 者)"
        fi
        if [ -n "$REMV" ]; then
            no "${R}將會移除下列既有套件, 請特別注意:${N}"
            sed 's/^Remv /    /' <<<"$REMV"
        fi
        [ -n "$ERRS" ] && { warn "apt 回報錯誤:"; sed 's/^/    /' <<<"$ERRS"; }
        echo
        ACTIONS+=("sudo apt-get update && sudo apt-get install -y ${PKGS[*]}")
    fi

    echo "${B}【系統設定】${N}"
    if gst-inspect-1.0 nvarguscamerasrc >/dev/null 2>&1; then
        ok "GStreamer nvarguscamerasrc 外掛"
    else
        warn "找不到 nvarguscamerasrc (需 JetPack 多媒體套件 nvidia-l4t-gstreamer, 本腳本不會安裝)"
    fi
    if id -nG "$USER" | grep -qw video; then
        if id -nG | grep -qw video; then
            ok "使用者 $USER 已在 video 群組"
        else
            warn "使用者 $USER 已加入 video 群組, 但目前登入階段尚未生效 (需重新登入)"
        fi
    else
        no "使用者 $USER 不在 video 群組"
        ACTIONS+=("sudo usermod -aG video $USER  (重新登入後生效)")
    fi
    echo

    echo "${B}【應用程式檔案】${N}"
    if [ ! -e "$APP" ]; then no "找不到主程式 $APP"
    elif [ -x "$APP" ]; then ok "主程式可執行: $APP"
    else no "主程式沒有執行權限: $APP"; ACTIONS+=("chmod +x $APP"); fi

    if [ -f "$ICON" ]; then ok "圖示已存在: $ICON"; ACTIONS+=("重新產生圖示 (覆寫) $ICON")
    else no "圖示不存在: $ICON"; ACTIONS+=("產生圖示 $ICON"); fi

    for f in "$APP_DIR/$DESKTOP_FILE" "$APPS_DIR/$DESKTOP_FILE" "$DESKTOP_DIR/$DESKTOP_FILE"; do
        if [ -f "$f" ]; then ok "捷徑已存在: $f"; ACTIONS+=("覆寫捷徑 $f")
        else no "捷徑不存在: $f"; ACTIONS+=("建立捷徑 $f"); fi
    done
    if [ -f "$DESKTOP_DIR/$DESKTOP_FILE" ]; then
        if gio info -a metadata::trusted "$DESKTOP_DIR/$DESKTOP_FILE" 2>/dev/null | grep -q 'metadata::trusted: true'; then
            ok "桌面捷徑已標記為可信任"
        else
            no "桌面捷徑尚未標記為可信任"
        fi
    fi
    ACTIONS+=("更新應用程式選單資料庫 / 將桌面捷徑標記為可信任")
    echo

    echo "${B}===== 總結 =====${N}"
    echo "  相依套件: 已滿足 ${#DEP_OK[@]} 項, 缺少 ${#DEP_MISS[@]} 項"
    if [ ${#PKGS[@]} -gt 0 ]; then echo "  需安裝:   ${PKGS[*]}"; else echo "  需安裝:   (無)"; fi
    echo
    echo "  實際執行 ./install.sh 時會進行的動作:"
    for a in "${ACTIONS[@]}"; do echo "    • $a"; done
    echo
    echo "  (本次為試跑, 以上皆未執行)"
    exit 0
fi

# ======================================================================
#  實際安裝
# ======================================================================
chmod +x "$APP"

# ---- 相依套件 (只安裝缺少的; JetPack 內建的 OpenCV 不會被覆蓋) ----
if [ ${#PKGS[@]} -gt 0 ]; then
    echo "安裝相依套件: ${PKGS[*]}"
    sudo apt-get update
    sudo apt-get install -y "${PKGS[@]}"
fi

if ! gst-inspect-1.0 nvarguscamerasrc >/dev/null 2>&1; then
    echo "警告: 找不到 nvarguscamerasrc, 請確認已安裝 JetPack 多媒體套件 (nvidia-l4t-gstreamer)"
fi

# ---- 攝影機權限 ----
if ! id -nG "$USER" | grep -qw video; then
    echo "將 $USER 加入 video 群組 (重新登入後生效)"
    sudo usermod -aG video "$USER"
fi

# ---- 圖示 (2x2 四分割) ----
python3 - "$ICON" <<'EOF'
import sys, numpy as np, cv2
s = 256; img = np.zeros((s, s, 4), np.uint8)
cv2.rectangle(img, (8, 8), (s - 8, s - 8), (40, 40, 40, 255), -1)
colors = [(230, 150, 40), (80, 200, 80), (60, 120, 230), (200, 80, 200)]
for i, c in enumerate(colors):
    r, k = divmod(i, 2); x, y = 20 + k * 114, 20 + r * 114
    cv2.rectangle(img, (x, y), (x + 102, y + 102), c + (255,), -1)
    cv2.circle(img, (x + 51, y + 51), 26, (30, 30, 30, 255), -1)
    cv2.circle(img, (x + 51, y + 51), 14, (230, 230, 230, 255), -1)
cv2.imwrite(sys.argv[1], img)
EOF

# ---- .desktop ----
cat > "$APP_DIR/$DESKTOP_FILE" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=launch4camerapreview
Name[zh_TW]=四分割攝影機預覽
Comment=Jetson CSI camera 2x2 fullscreen preview (/dev/video0-3)
Comment[zh_TW]=CSI 攝影機全螢幕四分割預覽 (/dev/video0-3)
Exec=/usr/bin/python3 "$APP"
Path=$APP_DIR
Icon=$ICON
Terminal=false
StartupNotify=false
Categories=AudioVideo;Video;
EOF
chmod +x "$APP_DIR/$DESKTOP_FILE"

mkdir -p "$APPS_DIR"
cp "$APP_DIR/$DESKTOP_FILE" "$APPS_DIR/"
update-desktop-database "$APPS_DIR" 2>/dev/null || true

mkdir -p "$DESKTOP_DIR"
cp "$APP_DIR/$DESKTOP_FILE" "$DESKTOP_DIR/"
chmod +x "$DESKTOP_DIR/$DESKTOP_FILE"
# GNOME: 標記為可信任, 才能直接雙擊啟動
gio set "$DESKTOP_DIR/$DESKTOP_FILE" metadata::trusted true 2>/dev/null || true

echo
echo "安裝完成!"
echo "  • 桌面圖示: $DESKTOP_DIR/$DESKTOP_FILE"
echo "  • 應用程式選單: launch4camerapreview / 四分割攝影機預覽"
echo "  • 偵測結果檢查: $APP --probe"
echo "  • 執行記錄: ~/.cache/launch4camerapreview/launch4camerapreview.log"
```

</details>

<details><summary>工具輸出</summary>

```
The file /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/install.sh has been updated successfully. (file state is current in your context — no need to Read it back)
```

</details>

### Claude

Here's a syntax check, followed by a test run of dry-run mode in this environment (read-only, makes no changes):

<details><summary>工具：Bash — Syntax-check install.sh and run it in dry-run mode</summary>

```
bash -n install.sh && echo SYNTAX_OK && ls -la --time-style=+%T . > "$TMPDIR/before.txt" 2>/dev/null; bash install.sh --dry-run; echo "exit=$?"
```

</details>

<details><summary>工具輸出</summary>

```
SYNTAX_OK
/bin/bash: line 1: /before.txt: Permission denied
===== 試跑 (dry-run): 不會安裝、不會修改任何東西 =====

【Python 環境】
  ✔ python3 = /usr/bin/python3 (Python 3.10.12)

【相依套件】
  ✔ numpy
  ✔ OpenCV (cv2)
  ✔ Pillow (PIL)
  ✔ PyGObject + GStreamer
  ✔ xrandr
  ✔ zenity
  ✘ Noto Sans CJK 字型  →  fonts-noto-cjk
      OpenCV 4.5.4  來源: python3-opencv

【apt 模擬安裝】 (apt-get -s, 使用目前的套件清單, 未執行 apt-get update)
  將安裝/升級 1 個套件 (含相依):
    fonts-noto-cjk → 1:20220127+repack1-1

【系統設定】
  ! 找不到 nvarguscamerasrc (需 JetPack 多媒體套件 nvidia-l4t-gstreamer, 本腳本不會安裝)
  ✔ 使用者 ting 已在 video 群組

【應用程式檔案】
  ✔ 主程式可執行: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py
  ✘ 圖示不存在: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.png
  ✘ 捷徑不存在: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.desktop
  ✘ 捷徑不存在: /home/ting/.local/share/applications/launch4camerapreview.desktop
  ✘ 捷徑不存在: /home/ting/Desktop/launch4camerapreview.desktop

===== 總結 =====
  相依套件: 已滿足 6 項, 缺少 1 項
  需安裝:   fonts-noto-cjk

  實際執行 ./install.sh 時會進行的動作:
    • sudo apt-get update && sudo apt-get install -y fonts-noto-cjk
    • 產生圖示 /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.png
    • 建立捷徑 /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.desktop
    • 建立捷徑 /home/ting/.local/share/applications/launch4camerapreview.desktop
    • 建立捷徑 /home/ting/Desktop/launch4camerapreview.desktop
    • 更新應用程式選單資料庫 / 將桌面捷徑標記為可信任

  (本次為試跑, 以上皆未執行)
exit=0
```

</details>

### Claude

我在 `install.sh` 加了試跑模式。用法：

```bash
./install.sh --dry-run    # 或 -n
```

試跑只做檢查，不安裝套件，也不改任何設定或檔案。不加參數執行 `./install.sh` 時，安裝流程和原本一樣。

我在目前這台機器上試跑過一次（這是 WSL 環境，不是 Jetson），可以正常跑完。圖示和捷徑試跑後仍然不存在，表示確實沒有寫入任何檔案。

## 試跑會列出的項目

- **Python 環境**：顯示 `python3` 的位置。如果不是 `/usr/bin/python3`，會提醒您：桌面捷徑用的是 `/usr/bin/python3`，檢查結果可能和實際執行時不同（例如您在 venv 或 conda 裡）。
- **相依套件**：已滿足的打 ✔，缺少的打 ✘，並註明缺少時要裝哪個套件。另外會顯示 OpenCV 的版本，以及它是由哪個 apt 套件提供，方便確認是不是 JetPack 內建的 NVIDIA 版。
- **apt 模擬安裝**：用 `apt-get -s` 模擬安裝，不會真的安裝，可以看到：
  - 實際會裝進哪些套件，包含連帶的相依套件
  - 會不會升級您已經裝好的套件
  - **會不會移除既有的套件**（有的話會用紅字警告，例如 OpenCV 衝突的情況）
  
  模擬時用的是目前的套件清單，不會先執行 `apt-get update`。
- **系統設定**：
  - `nvarguscamerasrc` 外掛是否存在
  - 使用者是否已在 `video` 群組，包括「已加入但要重新登入才生效」的情況
- **應用程式檔案**：主程式有沒有執行權限、圖示是否存在、三個 `.desktop` 捷徑是否存在、桌面捷徑有沒有標記為可信任。
- **總結**：已滿足和缺少的套件數量、需要安裝的套件，以及正式安裝時會做哪些動作（新建或覆寫哪些檔案、哪些步驟要 sudo）。

## 在這台機器上的試跑結果

- 已滿足 6 項：numpy、OpenCV 4.5.4（來自 Ubuntu 的 `python3-opencv`）、Pillow、PyGObject + GStreamer、xrandr、zenity
- 缺少 1 項：Noto Sans CJK 字型，正式安裝時會裝 `fonts-noto-cjk`
- 找不到 `nvarguscamerasrc`；這台不是 Jetson，所以是預期中的結果

到 Jetson 上執行 `./install.sh --dry-run`，就能看到那台機器的實際狀態。

---

## 對話 5

**Review CameraTool.desktop 與「不可影響 CameraTool」準則**

### 使用者

之前有寫一隻應用 CameraTool.desktop 放在桌面上
請 review 這隻代碼

原則上你新實做的應用
不然影響到 CameraTool.desktop 這個應用

不能你新寫的能執行
原本的  CameraTool.desktop 變得又不能執行

請牢記這個準則
以後我不再贅述

<details><summary>工具：Bash — Locate CameraTool.desktop on this machine</summary>

```
ls -la ~/Desktop 2>/dev/null; xdg-user-dir DESKTOP 2>/dev/null; find / -name 'CameraTool*' -not -path '/proc/*' 2>/dev/null | head -20
```

</details>

<details><summary>工具輸出</summary>

```
/home/ting/Desktop
Command did not complete within its 120s timeout and was moved to the background (ID: bkxrxvt69). Output is being written to: /tmp/claude-1000/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/9450c959-9386-48c3-a66a-2e6eb631932b/tasks/bkxrxvt69.output. You will be notified when it completes. It is running now: do not start a second copy while it runs. If it is no longer needed, stop it with TaskStop. To check interim output, use Read on that file path.
```

</details>

<details><summary>工具：Bash — Search the Jetson home mount for CameraTool</summary>

```
ls /media/jetsonorinnanohome; ls -la /media/jetsonorinnanohome/Desktop /media/jetsonorinnanohome/桌面 2>/dev/null; timeout 60 find /media/jetsonorinnanohome -maxdepth 4 -iname '*CameraTool*' 2>/dev/null
```

</details>

<details><summary>工具輸出</summary>

```
Exit code 1
Desktop
Documents
Downloads
Music
Pictures
Public
Templates
Videos
deepstream_tao_apps
jetson-gpu-burn
last_boot_tail.log
mnist.engine
msi_camera_tool.py
pstore_log.tar.gz
set-usb-speaker-CM102.sh
snap
task-demo-chat
test_mic2.wav
thermal_test
/media/jetsonorinnanohome/Desktop:
total 60
drwxr-xr-x 1 ting ting 4096 Nov 18 15:14 .
drwxr-x--- 1 ting ting 4096 Nov 18 15:14 ..
-rwxrw-r-- 1 ting ting  193 May 29 10:03 CameraTool.desktop
-rwxrwxr-x 1 ting ting  357 Nov 18 15:14 cab-demo-launcher.desktop
-rwxrw-r-- 1 ting ting  390 May 29 16:40 deepstream-lpr-app-mp4.desktop
-rwxrw-r-- 1 ting ting  394 May 29 16:35 deepstream-lpr-app-v4l2camera.desktop
-rwxr-xr-x 1 ting ting 1304 May 28 15:00 gnome-terminal.desktop
-rwxrwxr-x 1 ting ting  385 Nov 17 16:21 headliner-cab.desktop
-rwxr-xr-x 1 ting ting 1790 May 28 15:00 nv_devzone.desktop
-rwxr-xr-x 1 ting ting 1809 May 28 15:00 nv_forums.desktop
-rwxr-xr-x 1 ting ting 1386 May 28 15:00 nv_jetson_projects.desktop
-rwxr-xr-x 1 ting ting 1758 May 28 15:00 nv_jetson_zoo.desktop
-rwxr-xr-x 1 ting ting 1289 May 28 15:00 nv_l4t_readme.desktop
-rwxrwxr-x 1 ting ting  254 May 22 14:18 thermal.desktop
-rwxr-xr-x 1 ting ting  294 Nov 17 17:28 usb-speaker-test-CM102.desktop
/media/jetsonorinnanohome/Desktop/CameraTool.desktop
```

</details>

<details><summary>工具：Bash — Show CameraTool.desktop and size of its script</summary>

```
cd /media/jetsonorinnanohome; cat Desktop/CameraTool.desktop; echo ----; wc -l msi_camera_tool.py
```

</details>

<details><summary>工具：TaskStop — </summary>

```
{}
```

</details>

<details><summary>工具輸出</summary>

```
<tool_use_error>Missing required parameter: task_id</tool_use_error>
```

</details>

<details><summary>工具輸出</summary>

```
[Desktop Entry]
Version=1.0
Type=Application
Name=MSI Cam Tool
Comment=Launch 6-Cam Previews
Exec=python3 /home/nano/msi_camera_tool.py
Icon=camera-video
Terminal=false
Categories=Development;
----
249 msi_camera_tool.py
Shell cwd was reset to /media/jetsonorinnanohome/task-demo-chat/camera4previewinone
```

</details>

<details><summary>工具：Read — /media/jetsonorinnanohome/msi_camera_tool.py</summary>

```
{
  "file_path": "/media/jetsonorinnanohome/msi_camera_tool.py"
}
```

</details>

<details><summary>工具：Bash — List project files and size of new app</summary>

```
cd /media/jetsonorinnanohome/task-demo-chat/camera4previewinone; ls -la; wc -l launch4camerapreview.py
```

</details>

<details><summary>工具輸出</summary>

```
total 64
drwxr-xr-x 1 ting ting  4096 Nov 18 17:02 .
drwx------ 1 ting ting  4096 Nov 18 16:06 ..
-rwxr-xr-x 1 ting ting  9078 Nov 18 17:02 install.sh
-rwxr-xr-x 1 ting ting 41474 Nov 18 16:31 launch4camerapreview.py
937 launch4camerapreview.py
```

</details>

<details><summary>工具輸出</summary>

```
1	import tkinter as tk
2	from tkinter import scrolledtext
3	import subprocess
4	import threading
5	import time
6	import os
7	import sys
8	
9	# 強制設定顯示器變數，避免找不到螢幕
10	#os.environ["DISPLAY"] = ":0"
11	
12	# 👇 加上這行：拿取 nano 帳號的桌面視窗開啟權限
13	#os.environ["XAUTHORITY"] = "/home/nano/.Xauthority"
14	
15	# =====================================================================
16	# 獨立的 OpenCV 電視牆進程 (封裝在函數內以避開 Tkinter 閃退衝突)
17	# =====================================================================
18	def run_mosaic_worker():
19	    # 必須在這裡才 import cv2，絕對不能放到檔案最上方
20	    import cv2
21	    import numpy as np
22	
23	    # 1. 偵測解析度
24	    try:
25	        res = subprocess.getoutput("xrandr | grep '*' | awk '{print $1}' | head -n 1").strip()
26	        w_str, h_str = res.split('x')
27	        screen_w, screen_h = int(w_str), int(h_str)
28	    except Exception:
29	        screen_w, screen_h = 1920, 1080
30	
31	    W, H = screen_w // 3, screen_h // 2
32	    window_name = "MSI 6-Cam Mosaic"
33	    
34	    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
35	    cv2.setWindowProperty(window_name, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
36	    # 強制將視窗置頂
37	    cv2.setWindowProperty(window_name, cv2.WND_PROP_TOPMOST, 1)
38	
39	    # --- 終極退出防線：滑鼠點擊攔截 ---
40	    exit_flag = [False]
41	
42	    def mouse_escape_hatch(event, x, y, flags, param):
43	        # 點擊右上角 EXIT 按鈕區域
44	        if event == cv2.EVENT_LBUTTONDOWN and x > screen_w - 250 and y < 80:
45	            param[0] = True
46	        # 在畫面上任何地方雙擊
47	        elif event == cv2.EVENT_LBUTTONDBLCLK:
48	            param[0] = True
49	
50	    cv2.setMouseCallback(window_name, mouse_escape_hatch, param=exit_flag)
51	
52	    caps = []
53	    for i in range(6):
54	        # 繪製進度條與退出提示
55	        loading_frame = np.zeros((screen_h, screen_w, 3), dtype=np.uint8)
56	        cv2.putText(loading_frame, "MSI Jetson Camera System", (screen_w//2 - 350, screen_h//2 - 100), 
57	                    cv2.FONT_HERSHEY_DUPLEX, 1.5, (0, 255, 255), 3)
58	        cv2.putText(loading_frame, f"Initializing Camera {i+1} / 6 ...", (screen_w//2 - 250, screen_h//2), 
59	                    cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 2)
60	        
61	        # 畫右上角的 EXIT 按鈕
62	        cv2.rectangle(loading_frame, (screen_w - 250, 0), (screen_w, 80), (0, 0, 255), -1)
63	        cv2.putText(loading_frame, "EXIT", (screen_w - 180, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (255, 255, 255), 3)
64	        cv2.putText(loading_frame, "-> Click EXIT or Double-Click anywhere to quit <-", (screen_w//2 - 400, screen_h - 100), 
65	                    cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 255), 2)
66	        
67	        # 進度條
68	        bar_start_x, bar_start_y = screen_w//2 - 300, screen_h//2 + 100
69	        cv2.rectangle(loading_frame, (bar_start_x, bar_start_y), (bar_start_x + 600, bar_start_y + 30), (255, 255, 255), 2)
70	        cv2.rectangle(loading_frame, (bar_start_x, bar_start_y), (bar_start_x + (i)*100, bar_start_y + 30), (0, 255, 0), -1)
71	        
72	        cv2.imshow(window_name, loading_frame)
73	        
74	        if exit_flag[0] or (cv2.waitKey(10) & 0xFF in [ord('q'), ord('Q'), 27]): 
75	            sys.exit(0)
76	        
77	        gst_str = (
78	            f"nvv4l2camerasrc device=/dev/video{i} ! "
79	            f"video/x-raw(memory:NVMM), width=1280, height=720, format=UYVY, framerate=30/1 ! "
80	            f"nvvidconv ! video/x-raw, width={W}, height={H}, format=BGRx ! "
81	            f"videoconvert ! video/x-raw, format=BGR ! appsink drop=true max-buffers=1 sync=false"
82	        )
83	        cap = cv2.VideoCapture(gst_str, cv2.CAP_GSTREAMER)
84	        if cap.isOpened(): 
85	            caps.append(cap)
86	            
87	        time.sleep(4)
88	
89	    last_frames = [np.zeros((H, W, 3), dtype=np.uint8) for _ in range(6)]
90	    
91	    while True:
92	        frames = []
93	        for i, cap in enumerate(caps):
94	            ret, frame = cap.read()
95	            if ret:
96	                frames.append(frame)
97	                last_frames[i] = frame
98	            else:
99	                frames.append(last_frames[i])
100	                
101	        if len(frames) == 6:
102	            top_row = np.hstack((frames[0], frames[1], frames[2]))
103	            bottom_row = np.hstack((frames[3], frames[4], frames[5]))
104	            mosaic = np.vstack((top_row, bottom_row))
105	            
106	            # 在畫面上疊加實體 EXIT 按鈕
107	            cv2.rectangle(mosaic, (screen_w - 250, 0), (screen_w, 80), (0, 0, 255), -1)
108	            cv2.putText(mosaic, "EXIT", (screen_w - 180, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (255, 255, 255), 3)
109	            cv2.imshow(window_name, mosaic)
110	
111	        # 雙重偵測：滑鼠或鍵盤
112	        if exit_flag[0] or (cv2.waitKey(10) & 0xFF in [ord('q'), ord('Q'), 27]):
113	            break
114	
115	    for cap in caps: 
116	        cap.release()
117	    cv2.destroyAllWindows()
118	    sys.exit(0)
119	
120	# =====================================================================
121	# 主控端 UI 介面
122	# =====================================================================
123	class MSI_CameraTool:
124	    def __init__(self, root):
125	        self.root = root
126	        self.root.title("MSI Jetson Camera Utility")
127	        self.root.geometry("800x750") 
128	        self.create_widgets()
129	
130	    def create_widgets(self):
131	        btn_frame = tk.Frame(self.root)
132	        btn_frame.pack(pady=10)
133	
134	        # 第一排
135	        btn1 = tk.Button(btn_frame, text="1. 掃描裝置", command=self.list_devices, bg="#2ecc71", fg="white", width=25)
136	        btn1.grid(row=0, column=0, padx=5, pady=5)
137	        
138	        btn2 = tk.Button(btn_frame, text="2. 初始化 30 FPS", command=self.init_fps, bg="#3498db", fg="white", width=25)
139	        btn2.grid(row=0, column=1, padx=5, pady=5)
140	        
141	        btn3 = tk.Button(btn_frame, text="3. 啟動預覽 (重疊)", command=self.launch_previews_thread, bg="#e74c3c", fg="white", width=25)
142	        btn3.grid(row=0, column=2, padx=5, pady=5)
143	
144	        # 第二排
145	        btn4 = tk.Button(btn_frame, text="4. 啟動 6 鏡頭預覽 (自動並排)", command=self.launch_mosaic_thread, bg="#f39c12", fg="white", font=("Arial", 10, "bold"), width=80)
146	        btn4.grid(row=1, column=0, columnspan=3, padx=5, pady=5)
147	
148	        # 第三排
149	        btn5 = tk.Button(btn_frame, text="⭐ 5. 啟動電視牆", command=self.launch_cv2_mosaic_process, bg="#8e44ad", fg="white", font=("Arial", 10, "bold"), width=80)
150	        btn5.grid(row=2, column=0, columnspan=3, padx=5, pady=5)
151	
152	        # 第四排
153	        btn6 = tk.Button(btn_frame, text="🔥 6. 深度清理", command=self.force_cleanup_thread, bg="#c0392b", fg="white", font=("Arial", 10, "bold"), width=80)
154	        btn6.grid(row=3, column=0, columnspan=3, padx=5, pady=10)
155	
156	        self.output_area = scrolledtext.ScrolledText(self.root, width=95, height=22)
157	        self.output_area.pack(pady=10, padx=10)
158	        self.log("系統就緒...")
159	
160	    def log(self, message):
161	        self.output_area.insert(tk.END, f"[{time.strftime('%H:%M:%S')}] {message}\n")
162	        self.output_area.see(tk.END)
163	
164	    def list_devices(self):
165	        try:
166	            res = subprocess.check_output(["v4l2-ctl", "--list-devices"], stderr=subprocess.STDOUT)
167	            self.output_area.delete('1.0', tk.END)
168	            self.log(res.decode('utf-8'))
169	        except Exception as e: 
170	            self.log(f"錯誤: {str(e)}")
171	
172	    def init_fps(self):
173	        for i in range(6):
174	            subprocess.run(f"v4l2-ctl -d /dev/video{i} --set-parm=30".split())
175	        self.log("所有節點 30 FPS 設定完成。")
176	
177	    def launch_previews_thread(self): 
178	        threading.Thread(target=self.launch_previews, daemon=True).start()
179	
180	    def launch_previews(self):
181	        for i in range(6):
182	            gst_cmd = (f"gst-launch-1.0 nvv4l2camerasrc device=/dev/video{i} ! "
183	                       f"'video/x-raw(memory:NVMM), width=1280, height=720, format=UYVY' ! "
184	                       f"queue ! nvvidconv ! xvimagesink sync=false")
185	            subprocess.Popen(gst_cmd, shell=True)
186	            time.sleep(3)
187	
188	    def launch_mosaic_thread(self): 
189	        threading.Thread(target=self.launch_mosaic, daemon=True).start()
190	
191	    def launch_mosaic(self):
192	        try:
193	            res = subprocess.getoutput("xrandr | grep '*' | awk '{print $1}' | head -n 1").strip()
194	            sw, sh = map(int, res.split('x'))
195	        except: 
196	            sw, sh = 1920, 1080
197	            
198	        W, H = sw // 3, sh // 2
199	        X, Y = [0, W, W*2, 0, W, W*2], [0, 0, 0, H, H, H]
200	        for i in range(6):
201	            gst_cmd = (f"gst-launch-1.0 nvv4l2camerasrc device=/dev/video{i} ! "
202	                       f"'video/x-raw(memory:NVMM), width=1280, height=720, format=UYVY' ! "
203	                       f"queue ! nvvidconv ! nv3dsink window-x={X[i]} window-y={Y[i]} window-width={W} window-height={H} sync=false")
204	            subprocess.Popen(gst_cmd, shell=True)
205	            time.sleep(2)
206	
207	    def launch_cv2_mosaic_process(self):
208	        self.log("啟動 OpenCV 電視牆進程 (已啟用滑鼠雙擊退出)...")
209	        subprocess.Popen([sys.executable, __file__, "run_mosaic"], start_new_session=True)
210	
211	    def force_cleanup_thread(self): 
212	        threading.Thread(target=self.force_cleanup, daemon=True).start()
213	
214	    def force_cleanup(self):
215	        self.log("⚠️ 啟動核彈級強制清理程序...")
216	        self.log("正在獵殺所有 GStreamer 與 OpenCV 殘留視窗...")
217	        
218	        # 移除 sudo，直接針對當前使用者的視窗進行無情獵殺
219	        commands_to_kill = [
220	            "pkill -9 -f gst-launch-1.0",
221	            "pkill -9 -f nvv4l2camerasrc",
222	            "pkill -9 -f run_mosaic",
223	            "pkill -9 -f xvimagesink",
224	            "pkill -9 -f nv3dsink"
225	        ]
226	        
227	        for cmd in commands_to_kill:
228	            subprocess.run(cmd, shell=True, stderr=subprocess.DEVNULL)
229	        
230	        # 重置硬體 (設定 timeout 避免卡密碼導致程式當機)
231	        self.log("正在重置相機硬體鎖 (nvargus-daemon)...")
232	        try:
233	            subprocess.run("sudo systemctl restart nvargus-daemon", shell=True, timeout=3, stderr=subprocess.DEVNULL)
234	        except subprocess.TimeoutExpired:
235	            self.log("⚠️ 警告: 重置硬體超時跳過，但不影響視窗關閉。")
236	            
237	        subprocess.run("rm -rf ~/.cache/gstreamer-1.0", shell=True)
238	        time.sleep(1)
239	        self.log("--------------------------------------------------")
240	        self.log("✅ 清理完成，所有殘留視窗已被強制殲滅！")
241	        self.log("--------------------------------------------------")
242	
243	if __name__ == "__main__":
244	    if len(sys.argv) > 1 and sys.argv[1] == "run_mosaic":
245	        run_mosaic_worker()
246	    else:
247	        root = tk.Tk()
248	        app = MSI_CameraTool(root)
249	        root.mainloop()
250	
```

</details>

<details><summary>工具：Bash — Grep new app for system-affecting operations</summary>

```
cd /media/jetsonorinnanohome/task-demo-chat/camera4previewinone; grep -nE 'nvargus|nvv4l2|v4l2src|pkill|killall|kill\(|systemctl|sudo|v4l2-ctl|set-parm|set-ctrl|os\.environ|putenv|\.cache|rm |unlink|remove|shutil|xrandr|--probe|def ' launch4camerapreview.py | head -150
```

</details>

<details><summary>工具輸出</summary>

```
9:* Bayer 感測器 (RG10 等) 走 nvarguscamerasrc (ISP), YUV 感測器走 v4l2src
33:CACHE_DIR = os.path.join(os.path.expanduser("~"), ".cache", APP_NAME)
45:def fatal(title, message):
71:def setup_logging():
83:def single_instance_lock():
94:def load_dependencies():
127:# V4L2 裝置探測 (直接 ioctl, 不依賴 v4l2-ctl)
129:def _ioc(direction, nr, size):
146:    def __init__(self, fourcc, width, height, rates):
151:    def max_fps(self):
154:    def __repr__(self):
159:    def __init__(self, device):
168:    def is_bayer(self):
172:def _fourcc_str(v):
176:def probe_device(device):
209:def _enum_sizes(fd, pix):
228:def _enum_rates(fd, pix, w, h):
250:def nice_fps(fps):
257:def choose_mode(modes, cell_w, cell_h, max_fps):
276:def fit_size(src_w, src_h, cell_w, cell_h):
281:def has_element(name):
288:def build_pipeline(index, probe, args, cell_w, cell_h):
306:        if not has_element("nvarguscamerasrc"):
307:            raise RuntimeError(("缺少 nvarguscamerasrc 元件",
308:                                "nvarguscamerasrc element not found"))
314:        desc = (f"nvarguscamerasrc sensor-id={sensor_id} ! "
331:    desc = (f"v4l2src device={probe.device} ! "
341:def explain_gst_error(text):
350:    if any(k in t for k in ("capturesession", "no cameras available", "argus", "nvargus", "timeout")):
352:                ("檢查排線, 或執行 sudo systemctl restart nvargus-daemon",
353:                 "Check cable or: sudo systemctl restart nvargus-daemon"))
365:    def __init__(self, index, device, args, cell_w, cell_h):
382:    def snapshot(self):
388:    def _set(self, **kw):
393:    def _fail(self, state, title, detail, hint):
400:    def stop(self):
403:    def run(self):
417:    def _run_once(self):
498:                                      ("檢查排線, 或執行 sudo systemctl restart nvargus-daemon",
499:                                       "Check cable or: sudo systemctl restart nvargus-daemon"))
511:    def _to_array(sample):
537:def find_cjk_font():
557:def find_latin_font():
571:    def __init__(self):
581:        self.fonts, self.cache = {}, {}
584:    def pick(self, t):
591:    def _font(self, path, size):
597:    def _text_w(font, s):
603:    def _masks(self, text, size):
605:        if key in self.cache:
606:            return self.cache[key]
607:        if len(self.cache) > 400:
608:            self.cache.clear()
643:        self.cache[key] = res
646:    def width(self, text, size):
649:    def fit(self, text, size, max_w):
658:    def draw(self, img, text, x, y, size, color=(255, 255, 255), align="left", outline=(0, 0, 0)):
685:def draw_icon(cell, kind, cx, cy, r, t):
702:def draw_cell(cell, index, dev, snap, text, t):
744:def draw_global_banner(canvas, text, title, lines, color):
758:def compose(canvas, workers, devices, text, t, started):
780:            ("請執行: sudo usermod -aG video $USER  然後重新登入", "Run: sudo usermod -aG video $USER and re-login"),
784:            ("請檢查各畫面的錯誤訊息, 或嘗試: sudo systemctl restart nvargus-daemon",
785:             "See each panel, or try: sudo systemctl restart nvargus-daemon"),
798:def detect_screen():
800:        out = subprocess.run(["xrandr", "--current"], capture_output=True, text=True, timeout=3).stdout
803:            return int(m.group(1)), int(m.group(2)), "xrandr"
818:def render_size(sw, sh, max_w):
828:def parse_args():
832:                    help="各節點對應的 nvarguscamerasrc sensor-id (預設 0 1 2 3)")
834:                    help="auto: Bayer 感測器用 Argus, YUV 感測器用 v4l2src (預設)")
841:    ap.add_argument("--probe", action="store_true", help="只列出偵測結果與將使用的 pipeline, 不開視窗")
845:def main():
875:    if not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
```

</details>

### Claude

我已經讀完 CameraTool 的程式，現在正在比對新程式會不會跟它衝突。

<details><summary>工具：Bash — Inspect lock, V4L2 probe, and pipeline code</summary>

```
cd /media/jetsonorinnanohome/task-demo-chat/camera4previewinone; sed -n '83,93p;127,145p;176,208p;288,340p' launch4camerapreview.py; grep -nE 'VIDIOC_S|_IOWR|os\.open|O_RDWR|O_RDONLY' launch4camerapreview.py
```

</details>

<details><summary>工具輸出</summary>

```
def single_instance_lock():
    """避免重複點擊開啟第二個實例 (第二個實例必定搶不到攝影機)."""
    os.makedirs(CACHE_DIR, exist_ok=True)
    f = open(os.path.join(CACHE_DIR, APP_NAME + ".lock"), "w")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fatal("launch4camerapreview", "四分割預覽已經在執行中。")
    return f


# V4L2 裝置探測 (直接 ioctl, 不依賴 v4l2-ctl)
# --------------------------------------------------------------------------
def _ioc(direction, nr, size):
    return (direction << 30) | (size << 16) | (ord("V") << 8) | nr


VIDIOC_QUERYCAP = _ioc(2, 0, 104)
VIDIOC_ENUM_FMT = _ioc(3, 2, 64)
VIDIOC_ENUM_FRAMESIZES = _ioc(3, 74, 44)
VIDIOC_ENUM_FRAMEINTERVALS = _ioc(3, 75, 52)
BUF_TYPE_CAPTURE, BUF_TYPE_CAPTURE_MPLANE = 1, 9

BAYER_RE = re.compile(r"^(RG|BG|GB|GR|BA|pR|pB|pG|pg)[A-Z0-9]{2}$|^(RGGB|BGGR|GBRG|GRBG|BYR2)$")
# V4L2 fourcc -> GStreamer format, 依偏好排序
YUV_FORMATS = {"UYVY": "UYVY", "YUYV": "YUY2", "VYUY": "VYUY", "YVYU": "YVYU",
               "NV16": "NV16", "NV12": "NV12", "GREY": "GRAY8"}


class Mode:
def probe_device(device):
    res = ProbeResult(device)
    if not res.exists:
        return res
    try:
        fd = os.open(device, os.O_RDWR | os.O_NONBLOCK)
    except OSError as e:
        res.errno = e.errno
        return res
    try:
        try:
            buf = bytearray(104)
            fcntl.ioctl(fd, VIDIOC_QUERYCAP, buf, True)
            res.driver = buf[0:16].split(b"\0")[0].decode(errors="replace")
            res.card = buf[16:48].split(b"\0")[0].decode(errors="replace")
        except OSError:
            pass
        for buf_type in (BUF_TYPE_CAPTURE, BUF_TYPE_CAPTURE_MPLANE):
            for fi in range(64):
                buf = bytearray(struct.pack("<III32sII3I", fi, buf_type, 0, b"", 0, 0, 0, 0, 0))
                try:
                    fcntl.ioctl(fd, VIDIOC_ENUM_FMT, buf, True)
                except OSError:
                    break
                pix = struct.unpack_from("<I", buf, 44)[0]
                res.modes.extend(_enum_sizes(fd, pix))
            if res.modes:
                break
    finally:
        os.close(fd)
    return res


def build_pipeline(index, probe, args, cell_w, cell_h):
    """回傳 (pipeline 字串, 說明文字). 失敗時 raise RuntimeError((zh, en))."""
    if args.test_pattern:
        ow, oh = fit_size(1280, 720, cell_w, cell_h)
        return (f"videotestsrc is-live=true pattern={[0, 18, 24, 1][index % 4]} ! "
                "video/x-raw,width=1280,height=720,framerate=30/1 ! videoconvert ! videoscale ! "
                f"video/x-raw,format=BGRx,width={ow},height={oh} ! {APPSINK}",
                f"test 1280x720@30 -> {ow}x{oh}")

    scaler = "nvvidconv" if has_element("nvvidconv") and not args.no_nvvidconv else "videoconvert ! videoscale"
    backend = args.backend
    if backend == "auto":
        if probe.is_bayer or not probe.modes:
            backend = "argus"   # Jetson CSI Bayer 感測器 (或無法列舉時的預設)
        else:
            backend = "v4l2"

    if backend == "argus":
        if not has_element("nvarguscamerasrc"):
            raise RuntimeError(("缺少 nvarguscamerasrc 元件",
                                "nvarguscamerasrc element not found"))
        modes = probe.modes or [Mode("RG10", 1920, 1080, [Fraction(30)])]
        mode = choose_mode(modes, cell_w, cell_h, args.max_fps)
        fps = nice_fps(min(mode.max_fps, Fraction(args.max_fps)))
        ow, oh = fit_size(mode.width, mode.height, cell_w, cell_h)
        sensor_id = args.sensor_ids[index]
        desc = (f"nvarguscamerasrc sensor-id={sensor_id} ! "
                f"video/x-raw(memory:NVMM),width={mode.width},height={mode.height},"
                f"framerate={fps.numerator}/{fps.denominator},format=NV12 ! "
                f"nvvidconv ! video/x-raw,format=BGRx,width={ow},height={oh} ! {APPSINK}")
        return desc, f"Argus sensor-id={sensor_id} {mode.width}x{mode.height}@{float(fps):.0f} -> {ow}x{oh}"

    # v4l2 (YUV 輸出的 CSI 感測器 / 解串器)
    yuv = [m for m in probe.modes if m.fourcc in YUV_FORMATS]
    if not yuv:
        fmts = ", ".join(sorted({m.fourcc for m in probe.modes})) or "?"
        raise RuntimeError((f"不支援的影像格式: {fmts}", f"Unsupported pixel format: {fmts}"))
    order = list(YUV_FORMATS)
    best_fmt = min({m.fourcc for m in yuv}, key=order.index)
    mode = choose_mode([m for m in yuv if m.fourcc == best_fmt], cell_w, cell_h, args.max_fps)
    ok_rates = [r for r in mode.rates if r <= args.max_fps]
    fps = max(ok_rates) if ok_rates else min(mode.rates)
    ow, oh = fit_size(mode.width, mode.height, cell_w, cell_h)
    desc = (f"v4l2src device={probe.device} ! "
            f"video/x-raw,format={YUV_FORMATS[best_fmt]},width={mode.width},height={mode.height},"
            f"framerate={fps.numerator}/{fps.denominator} ! "
            f"{scaler} ! video/x-raw,format=BGRx,width={ow},height={oh} ! {APPSINK}")
    return desc, f"V4L2 {best_fmt} {mode.width}x{mode.height}@{float(fps):.0f} -> {ow}x{oh}"


# --------------------------------------------------------------------------
# 攝影機工作執行緒
# --------------------------------------------------------------------------
181:        fd = os.open(device, os.O_RDWR | os.O_NONBLOCK)
```

</details>

<details><summary>工具：Bash — Check camera release on exit in new app</summary>

```
cd /media/jetsonorinnanohome/task-demo-chat/camera4previewinone; grep -nE 'set_state|State\.NULL|signal\.|atexit|SIGTERM|SIGINT' launch4camerapreview.py
```

</details>

<details><summary>工具輸出</summary>

```
461:            if pipeline.set_state(Gst.State.PLAYING) == Gst.StateChangeReturn.FAILURE:
463:                text = msg.parse_error()[0].message if msg else "set_state(PLAYING) failed"
506:            pipeline.set_state(Gst.State.NULL)  # 一定要釋放, 否則 Argus 可能卡住攝影機
896:    signal.signal(signal.SIGINT, lambda *_: quit_flag.set())
897:    signal.signal(signal.SIGTERM, lambda *_: quit_flag.set())
```

</details>

<details><summary>工具：Bash — Check existing memory index</summary>

```
cat /home/ting/.claude/projects/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/memory/MEMORY.md 2>/dev/null; ls /home/ting/.claude/projects/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/memory/
```

</details>

<details><summary>工具輸出</summary>

```
(Bash completed with no output)
```

</details>

<details><summary>工具：Write — /home/ting/.claude/projects/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/memory/never-break-cameratool.md</summary>

```
file_path: /home/ting/.claude/projects/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/memory/never-break-cameratool.md

---
name: never-break-cameratool
description: Any new app/install script on the Jetson must not break the existing CameraTool.desktop (msi_camera_tool.py)
metadata:
  type: feedback
---

New apps (e.g. launch4camerapreview + install.sh) must never make the existing desktop app CameraTool.desktop stop working. "New one works but CameraTool broke" is unacceptable. The user said this is a standing rule and will not repeat it.

CameraTool facts (as of 2026-11-18):
- Desktop file: ~/Desktop/CameraTool.desktop, Exec=python3 /home/nano/msi_camera_tool.py (Jetson user is `nano`; this dev box sees that home at /media/jetsonorinnanohome).
- Depends on: python3 tkinter, cv2 built with GStreamer (JetPack/NVIDIA OpenCV), numpy, nvv4l2camerasrc / nvvidconv / nv3dsink / xvimagesink, v4l2-ctl, xrandr; cameras /dev/video0-5 as UYVY 1280x720.
- Its "深度清理" button runs pkill -9 on gst-launch-1.0/nvv4l2camerasrc/run_mosaic/xvimagesink/nv3dsink, restarts nvargus-daemon, and deletes ~/.cache/gstreamer-1.0.

**Why:** CameraTool is an existing working tool the user relies on; regressions from new work are not tolerated.

**How to apply:** Before changing system packages, OpenCV/GStreamer, groups, desktop files, shared caches, or camera/daemon state, check the effect on CameraTool's dependencies above. Prefer additive, user-local changes; never replace NVIDIA OpenCV, never remove packages, never touch CameraTool.desktop or msi_camera_tool.py unless explicitly asked. When proposing changes, state explicitly whether CameraTool is affected.
```

</details>

<details><summary>工具輸出</summary>

```
File created successfully at: /home/ting/.claude/projects/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/memory/never-break-cameratool.md
```

</details>

<details><summary>工具：Write — /home/ting/.claude/projects/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/memory/MEMORY.md</summary>

```
file_path: /home/ting/.claude/projects/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/memory/MEMORY.md

- [Never break CameraTool](never-break-cameratool.md) — standing rule: new apps/install must not break ~/Desktop/CameraTool.desktop (msi_camera_tool.py); its deps listed
```

</details>

<details><summary>工具輸出</summary>

```
File created successfully at: /home/ting/.claude/projects/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/memory/MEMORY.md (file state is current in your context — no need to Read it back)
```

</details>

### Claude

這個準則我已經記下來了：之後新寫的程式都不能讓 `CameraTool.desktop` 無法執行，也會優先檢查它依賴的東西。

我是從開發機上掛載的 Jetson 家目錄讀取程式碼，沒有在 Jetson 上實際執行，所以以下是讀程式碼得出的判斷。

CameraTool 的組成：
- `~/Desktop/CameraTool.desktop`，內容是 `Exec=python3 /home/nano/msi_camera_tool.py`
- 主程式 `msi_camera_tool.py`，用 Tkinter 做控制面板，攝影機走 `nvv4l2camerasrc`，格式是 UYVY 1280x720，共 6 支（`/dev/video0-5`）

## 一、新程式會不會讓 CameraTool 不能執行？

**結論：照目前的寫法不會。** 逐項對照如下：

| 新程式做的事 | 對 CameraTool 的影響 |
|---|---|
| `install.sh` 在 `import cv2` 失敗時才裝 `python3-opencv` | CameraTool 本來就需要 cv2。只要 CameraTool 現在能用，這一步就會跳過，不會換掉 JetPack 的 OpenCV |
| 安裝 `fonts-noto-cjk`、`zenity` 等 | 都是新增套件。Tk 按鈕上的中文可能反而顯示得更好 |
| `usermod -aG video` | 只是加群組 |
| 建立 `launch4camerapreview.desktop` | 檔名不同，不會碰到 `CameraTool.desktop` |
| 新程式本身 | 不會 kill 任何程式、不會重啟 daemon、不會刪快取，只會寫自己的 `~/.cache/launch4camerapreview/` |
| 偵測攝影機 | 只用唯讀的 QUERYCAP/ENUM 查詢，不會改格式或 fps |
| 結束時 | 會把 pipeline 設成 `NULL` 釋放攝影機，也有處理 SIGINT/SIGTERM |

**要注意的情況：**

1. **兩個程式不要同時開。** 兩者都用 `/dev/video0-3`。新程式開著時，CameraTool 打不開這些攝影機。CameraTool 的電視牆（按鈕 5）在這種情況下會一直卡在「Initializing 6/6」（原因見下方第 1 點）。請先關掉新程式再用 CameraTool，反過來也一樣。
2. **apt 移除套件的風險。** 萬一某天 cv2 無法 import，`install.sh` 會改裝 Ubuntu 版 OpenCV，可能把 NVIDIA 版擠掉。執行前先跑 `./install.sh --dry-run`，如果「apt 模擬安裝」區塊出現紅字「將會移除」，就不要正式安裝。
3. **CameraTool 的「深度清理」不會砍到新程式。** 它的 `pkill -f` 比對字串都不在新程式的命令列裡。不過它會刪除 `~/.cache/gstreamer-1.0`，下次啟動新程式時會慢幾秒重建，這不會造成錯誤。

## 二、CameraTool 本身的問題（依嚴重程度排列）

1. **沒接滿 6 支攝影機時，電視牆永遠不出畫面**（`msi_camera_tool.py:101`）。程式要求 `len(frames) == 6` 才顯示，所以只要有一支打不開（例如只接 4 支，或被新程式佔用），畫面就停在載入頁。另外 `last_frames[i]` 用的是「成功開啟的順序」，不是攝影機編號，畫面會錯位。
2. **在背景執行緒更新 Tk 介面**（`:215` 起的 `force_cleanup`、`self.log`）。Tkinter 不支援多執行緒，偶爾可能讓程式當掉，或在清理時卡住。
3. **「重置硬體」實際上沒有執行**（`:233`）。從桌面啟動時沒有終端機可以輸入 sudo 密碼，`sudo systemctl restart nvargus-daemon` 會直接失敗，錯誤訊息又被丟掉，結果還是顯示「清理完成」。除非該指令有設定 NOPASSWD。另外這支程式走的是 `nvv4l2camerasrc`，本來就不經過 nvargus，重啟它其實沒有作用。
4. **電視牆啟動期間無法操作**（`:87`）。每支攝影機之間 `time.sleep(4)`，6 支共約 24 秒。這段時間沒有呼叫 `waitKey`，視窗不會更新，點 EXIT 或按 q 都沒反應，看起來像當機。
5. **按鈕 1 和 2 會讓主視窗凍結**（`:164`、`:172`）。`v4l2-ctl` 直接在 UI 執行緒執行。不存在的節點會把錯誤印到 stderr，畫面上看不到。
6. **按鈕 3、4 用 `kill -9` 結束程式後，攝影機可能卡住**（`:185`、`:204`）。按鈕 3、4 開出的 `gst-launch` 程式沒有被追蹤，只能靠「深度清理」的 `kill -9` 結束。這樣結束容易讓攝影機處於不正常狀態，這應該就是需要「深度清理」的原因。
7. **路徑寫死，只適用 `nano` 帳號**：`.desktop` 裡的 `/home/nano/...`，以及 6 支攝影機、1280x720、UYVY 都寫死在程式裡。換帳號或換攝影機組合就不能用。
8. 小問題：`except:` 捕捉了所有例外，連 Ctrl-C 也會被吃掉；`xrandr` 在多螢幕時只取第一個解析度。

以上我都沒有修改，`CameraTool.desktop` 和 `msi_camera_tool.py` 維持原樣。我還沒實際在 Jetson 上把兩個程式交替執行驗證過，建議在 Jetson 上試一次：先開 CameraTool 確認正常，關掉後開新程式，再關掉後回到 CameraTool。

如果需要，我可以：
- 在 `install.sh --dry-run` 加一段「CameraTool 相容性檢查」，確認 tkinter、cv2 的 GStreamer 支援、`nvv4l2camerasrc` 都還在，而且 apt 模擬沒有移除任何套件
- 修正 CameraTool 的第 1、2 點；不過這需要您同意我修改原程式

---

## 對話 6

**加入 CameraTool 相容性檢查與「不可修改 CameraTool 代碼」準則**

### 使用者

是的請加入 「CameraTool 相容性檢查」

但請不要修改原本的 CameraTool.desktop 的相關連的任何代碼

請牢記這個準則
以後我不再贅述

<details><summary>工具：Write — /home/ting/.claude/projects/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/memory/never-break-cameratool.md</summary>

```
file_path: /home/ting/.claude/projects/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/memory/never-break-cameratool.md

---
name: never-break-cameratool
description: Standing rule — never break AND never modify the existing CameraTool.desktop / msi_camera_tool.py on the Jetson
metadata:
  type: feedback
---

Two standing rules the user stated (2026-11-18) and said they will not repeat:
1. New apps (e.g. launch4camerapreview + install.sh) must never make the existing desktop app CameraTool.desktop stop working. "New one works but CameraTool broke" is unacceptable.
2. Never modify CameraTool.desktop or any code related to it (msi_camera_tool.py etc.) — read-only access only, even for bug fixes, unless the user explicitly asks in that moment.

CameraTool facts (as of 2026-11-18):
- Desktop file: ~/Desktop/CameraTool.desktop, Exec=python3 /home/nano/msi_camera_tool.py (Jetson user is `nano`; this dev box sees that home at /media/jetsonorinnanohome).
- Depends on: python3 tkinter, cv2 built with GStreamer (JetPack/NVIDIA OpenCV), numpy, GStreamer elements nvv4l2camerasrc / nvvidconv / nv3dsink / xvimagesink / videoconvert / appsink, gst-launch-1.0, v4l2-ctl, xrandr; cameras /dev/video0-5 as UYVY 1280x720.
- Its "深度清理" button runs pkill -9 on gst-launch-1.0/nvv4l2camerasrc/run_mosaic/xvimagesink/nv3dsink, restarts nvargus-daemon, and deletes ~/.cache/gstreamer-1.0.
- install.sh has a "CameraTool 相容性檢查" (read-only) that runs in --dry-run and before/after a real install; real install aborts if apt would remove packages or upgrade OpenCV/GStreamer/NVIDIA/numpy/Tk packages.

**Why:** CameraTool is an existing working tool the user relies on; regressions or edits from new work are not tolerated.

**How to apply:** Before changing system packages, OpenCV/GStreamer, groups, desktop files, shared caches, or camera/daemon state, check the effect on CameraTool's dependencies above. Prefer additive, user-local changes; never replace NVIDIA OpenCV, never remove packages. Don't offer to "fix" CameraTool code by editing it. When proposing changes, state explicitly whether CameraTool is affected.
```

</details>

<details><summary>工具輸出</summary>

```
The file /home/ting/.claude/projects/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/memory/never-break-cameratool.md has been updated successfully.
```

</details>

<details><summary>工具：Write — /home/ting/.claude/projects/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/memory/MEMORY.md</summary>

```
file_path: /home/ting/.claude/projects/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/memory/MEMORY.md

- [Never break or modify CameraTool](never-break-cameratool.md) — standing rule: new work must not break ~/Desktop/CameraTool.desktop (msi_camera_tool.py) and must never edit its files; deps listed
```

</details>

<details><summary>工具輸出</summary>

```
The file /home/ting/.claude/projects/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/memory/MEMORY.md has been updated successfully. (file state is current in your context — no need to Read it back)
```

</details>

### Claude

Now rewriting install.sh to add the compatibility check:

<details><summary>工具：Write — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/install.sh</summary>

```
file_path: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/install.sh

#!/usr/bin/env bash
# 安裝 launch4camerapreview 桌面應用 (應用程式選單 + 桌面圖示)
# 用法: ./install.sh            實際安裝 (安裝前後都會做 CameraTool 相容性檢查)
#       ./install.sh --dry-run  試跑: 只檢查並列出狀態, 不安裝、不修改任何東西
set -e

DRY_RUN=0
case "${1:-}" in
    -n|--dry-run) DRY_RUN=1 ;;
    -h|--help)    sed -n '2,4p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    "") ;;
    *) echo "未知參數: $1 (可用: --dry-run)" >&2; exit 2 ;;
esac

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
APP="$APP_DIR/launch4camerapreview.py"
ICON="$APP_DIR/launch4camerapreview.png"
DESKTOP_FILE="launch4camerapreview.desktop"
APPS_DIR="$HOME/.local/share/applications"
DESKTOP_DIR="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"

if [ -t 1 ]; then G=$'\e[32m'; R=$'\e[31m'; Y=$'\e[33m'; B=$'\e[1m'; N=$'\e[0m'; else G=; R=; Y=; B=; N=; fi
ok()   { echo "  ${G}✔${N} $*"; }
no()   { echo "  ${R}✘${N} $*"; }
warn() { echo "  ${Y}!${N} $*"; }
hdr()  { echo "${B}$*${N}"; }

if [ "$DRY_RUN" = 1 ]; then
    # gst-inspect 會更新 ~/.cache/gstreamer-1.0 的 registry; 試跑改用暫存 registry, 結束後刪除
    GST_TMP_DIR="$(mktemp -d)"
    export GST_REGISTRY="$GST_TMP_DIR/registry.bin"
    trap 'rm -rf "$GST_TMP_DIR"' EXIT
fi
has_element() { gst-inspect-1.0 "$1" >/dev/null 2>&1; }

# ---- 相依套件檢查 (只讀, 不會修改系統) ----
PKGS=(); DEP_OK=(); DEP_MISS=()
dep() {   # dep <名稱> <缺少時要裝的套件> <檢查指令...>
    local name="$1" pkgs="$2" arr; shift 2
    if "$@" >/dev/null 2>&1; then
        DEP_OK+=("$name")
    else
        DEP_MISS+=("$name  →  $pkgs")
        read -ra arr <<<"$pkgs"; PKGS+=("${arr[@]}")
    fi
}
has_gst_gi()   { python3 -c "import gi; gi.require_version('Gst','1.0'); gi.require_version('GstVideo','1.0')"; }
has_cjk_font() { fc-list 2>/dev/null | grep -qi 'Noto Sans CJK'; }

dep "numpy"                    "python3-numpy"     python3 -c "import numpy"
dep "OpenCV (cv2)"             "python3-opencv"    python3 -c "import cv2"
dep "Pillow (PIL)"             "python3-pil"       python3 -c "import PIL"
dep "PyGObject + GStreamer"    "python3-gi gir1.2-gstreamer-1.0 gir1.2-gst-plugins-base-1.0" has_gst_gi
dep "xrandr"                   "x11-xserver-utils" command -v xrandr
dep "zenity"                   "zenity"            command -v zenity
dep "Noto Sans CJK 字型"       "fonts-noto-cjk"    has_cjk_font

# ---- apt 模擬 (apt-get -s, 不會實際安裝) ----
# SIM_RISKY: 會移除套件, 或會升級 CameraTool 依賴的套件 (OpenCV/GStreamer/NVIDIA/numpy/Tk)
SIM_INST=; SIM_REMV=; SIM_ERRS=; SIM_RISKY=
apt_simulate() {
    local sim
    sim="$(LC_ALL=C apt-get -s install "${PKGS[@]}" 2>&1)" || true
    SIM_INST="$(grep '^Inst ' <<<"$sim" || true)"
    SIM_REMV="$(grep '^Remv ' <<<"$sim" || true)"
    SIM_ERRS="$(grep '^E:' <<<"$sim" || true)"
    SIM_RISKY="$( { printf '%s\n' "$SIM_REMV"
                    grep -E '^Inst [^ ]+ \[' <<<"$SIM_INST" \
                      | grep -Ei '^Inst [^ ]*(opencv|gstreamer|gst-|nvidia|l4t|numpy|python3-tk|libtk|tk8)' || true
                  } | sed '/^$/d')"
}

# ---- CameraTool 相容性檢查 (只讀取 CameraTool 的檔案, 絕不修改) ----
CT_FOUND=0; CT_FAILS=()
ct() {    # ct <項目> <用途> <檢查指令...>
    local name="$1" use="$2"; shift 2
    if "$@" >/dev/null 2>&1; then ok "$name  ($use)"
    else no "$name  ($use)"; CT_FAILS+=("$name"); fi
}
cameratool_check() {
    CT_FOUND=0; CT_FAILS=()
    local f="" d exec_line py script e
    for d in "$DESKTOP_DIR" "$HOME/Desktop" "$APPS_DIR" /usr/share/applications; do
        if [ -f "$d/CameraTool.desktop" ]; then f="$d/CameraTool.desktop"; break; fi
    done
    if [ -z "$f" ]; then
        warn "找不到 CameraTool.desktop, 略過相容性檢查"
        return 0
    fi
    CT_FOUND=1
    echo "  捷徑: $f (只讀取, 不會修改)"
    exec_line="$(grep -m1 '^Exec=' "$f" | cut -d= -f2-)"
    py="${exec_line%% *}"
    case "$(basename "$py")" in
        python*) case "$py" in /*) ;; *) py="$(command -v "$py" 2>/dev/null || echo "$py")" ;; esac ;;
        *)       py=/usr/bin/python3 ;;
    esac
    script="$(grep -oE '[^ "]+\.py' <<<"$exec_line" | head -n 1)"

    ct "捷徑可執行"               "雙擊啟動"         test -x "$f"
    ct "主程式 ${script:-?}"      "Exec 指向的程式"  test -f "$script"
    ct "Python $py"               "執行環境"         test -x "$py"
    ct "tkinter"                  "主視窗"           "$py" -c "import tkinter"
    ct "numpy"                    "按鈕 5 電視牆"    "$py" -c "import numpy"
    ct "OpenCV (cv2)"             "按鈕 5 電視牆"    "$py" -c "import cv2"
    ct "OpenCV 的 GStreamer 支援" "按鈕 5 電視牆"    "$py" -c \
        "import cv2,re,sys; sys.exit(0 if re.search(r'GStreamer:\s*YES', cv2.getBuildInformation()) else 1)"
    for e in nvv4l2camerasrc nvvidconv; do ct "GStreamer 元件 $e" "按鈕 3/4/5" has_element "$e"; done
    for e in videoconvert appsink;       do ct "GStreamer 元件 $e" "按鈕 5"     has_element "$e"; done
    ct "GStreamer 元件 xvimagesink" "按鈕 3"          has_element xvimagesink
    ct "GStreamer 元件 nv3dsink"    "按鈕 4"          has_element nv3dsink
    ct "gst-launch-1.0"             "按鈕 3/4"        command -v gst-launch-1.0
    ct "v4l2-ctl"                   "按鈕 1/2"        command -v v4l2-ctl
    ct "xrandr"                     "按鈕 4/5 解析度" command -v xrandr
}

# ======================================================================
#  試跑模式: 只列出狀態, 不做任何修改
# ======================================================================
if [ "$DRY_RUN" = 1 ]; then
    ACTIONS=()
    hdr "===== 試跑 (dry-run): 不會安裝、不會修改任何東西 ====="
    echo

    hdr "【Python 環境】"
    PY="$(command -v python3 || true)"
    if [ "$PY" = /usr/bin/python3 ]; then
        ok "python3 = $PY ($(python3 --version 2>&1))"
    else
        warn "python3 = ${PY:-找不到} — 但桌面捷徑使用 /usr/bin/python3, 檢查結果可能與實際執行不同 (是否在 venv/conda 中?)"
    fi
    echo

    hdr "【相依套件】"
    for d in "${DEP_OK[@]}";   do ok "$d"; done
    for d in "${DEP_MISS[@]}"; do no "$d"; done
    if python3 -c "import cv2" >/dev/null 2>&1; then
        CV_INFO="$(python3 -c "import cv2; print(cv2.__version__, cv2.__file__)" 2>/dev/null)"
        CV_FILE="${CV_INFO#* }"
        CV_PKG="$(dpkg -S "$CV_FILE" 2>/dev/null | cut -d: -f1 || true)"
        echo "      OpenCV ${CV_INFO%% *}  來源: ${CV_PKG:-非 apt 套件 (可能是 pip 或自行編譯)}"
    fi
    echo

    if [ ${#PKGS[@]} -gt 0 ]; then
        hdr "【apt 模擬安裝】 (apt-get -s, 使用目前的套件清單, 未執行 apt-get update)"
        apt_simulate
        if [ -n "$SIM_INST" ]; then
            echo "  將安裝/升級 $(wc -l <<<"$SIM_INST") 個套件 (含相依):"
            sed -E 's/^Inst ([^ ]+) (\[[^]]+\] )?\(([^ ]+).*/\1 \2→ \3/; s/^/    /' <<<"$SIM_INST"
            UPG="$(grep -c '^Inst [^ ]* \[' <<<"$SIM_INST" || true)"
            [ "$UPG" -gt 0 ] && warn "其中 $UPG 個是升級既有套件 (上方標有 [舊版本] 者)"
        fi
        if [ -n "$SIM_REMV" ]; then
            no "${R}將會移除下列既有套件:${N}"
            sed 's/^Remv /    /' <<<"$SIM_REMV"
        fi
        [ -n "$SIM_ERRS" ] && { warn "apt 回報錯誤:"; sed 's/^/    /' <<<"$SIM_ERRS"; }
        echo
        ACTIONS+=("sudo apt-get update && sudo apt-get install -y ${PKGS[*]}")
    fi

    hdr "【系統設定】"
    if has_element nvarguscamerasrc; then
        ok "GStreamer nvarguscamerasrc 外掛"
    else
        warn "找不到 nvarguscamerasrc (需 JetPack 多媒體套件 nvidia-l4t-gstreamer, 本腳本不會安裝)"
    fi
    if id -nG "$USER" | grep -qw video; then
        if id -nG | grep -qw video; then
            ok "使用者 $USER 已在 video 群組"
        else
            warn "使用者 $USER 已加入 video 群組, 但目前登入階段尚未生效 (需重新登入)"
        fi
    else
        no "使用者 $USER 不在 video 群組"
        ACTIONS+=("sudo usermod -aG video $USER  (重新登入後生效)")
    fi
    echo

    hdr "【應用程式檔案】"
    if [ ! -e "$APP" ]; then no "找不到主程式 $APP"
    elif [ -x "$APP" ]; then ok "主程式可執行: $APP"
    else no "主程式沒有執行權限: $APP"; ACTIONS+=("chmod +x $APP"); fi

    if [ -f "$ICON" ]; then ok "圖示已存在: $ICON"; ACTIONS+=("重新產生圖示 (覆寫) $ICON")
    else no "圖示不存在: $ICON"; ACTIONS+=("產生圖示 $ICON"); fi

    for f in "$APP_DIR/$DESKTOP_FILE" "$APPS_DIR/$DESKTOP_FILE" "$DESKTOP_DIR/$DESKTOP_FILE"; do
        if [ -f "$f" ]; then ok "捷徑已存在: $f"; ACTIONS+=("覆寫捷徑 $f")
        else no "捷徑不存在: $f"; ACTIONS+=("建立捷徑 $f"); fi
    done
    if [ -f "$DESKTOP_DIR/$DESKTOP_FILE" ]; then
        if gio info -a metadata::trusted "$DESKTOP_DIR/$DESKTOP_FILE" 2>/dev/null | grep -q 'metadata::trusted: true'; then
            ok "桌面捷徑已標記為可信任"
        else
            no "桌面捷徑尚未標記為可信任"
        fi
    fi
    ACTIONS+=("更新應用程式選單資料庫 / 將桌面捷徑標記為可信任")
    echo

    hdr "【CameraTool 相容性檢查】"
    cameratool_check
    echo

    hdr "===== 總結 ====="
    echo "  相依套件: 已滿足 ${#DEP_OK[@]} 項, 缺少 ${#DEP_MISS[@]} 項"
    if [ ${#PKGS[@]} -gt 0 ]; then echo "  需安裝:   ${PKGS[*]}"; else echo "  需安裝:   (無)"; fi
    echo
    if [ "$CT_FOUND" = 1 ]; then
        echo "  CameraTool:"
        if [ ${#CT_FAILS[@]} -eq 0 ]; then
            ok "目前所有依賴項目都正常"
        else
            warn "目前就缺少 ${#CT_FAILS[@]} 項 (安裝前就存在, 與本安裝無關): ${CT_FAILS[*]}"
        fi
        if [ -n "$SIM_RISKY" ]; then
            no "${R}apt 會移除套件或升級 CameraTool 依賴的套件, 正式安裝時會自動中止:${N}"
            sed -E 's/^(Inst|Remv) /    /' <<<"$SIM_RISKY"
        else
            ok "本安裝不會移除套件, 也不會升級 CameraTool 依賴的套件"
        fi
        ok "本安裝不會修改 CameraTool.desktop 及其程式"
        echo
    fi
    echo "  實際執行 ./install.sh 時會進行的動作:"
    for a in "${ACTIONS[@]}"; do echo "    • $a"; done
    echo
    echo "  (本次為試跑, 以上皆未執行)"
    exit 0
fi

# ======================================================================
#  實際安裝
# ======================================================================
hdr "【安裝前: CameraTool 相容性檢查】"
cameratool_check
CT_BEFORE=("${CT_FAILS[@]}")
echo

chmod +x "$APP"

# ---- 相依套件 (只安裝缺少的; JetPack 內建的 OpenCV 不會被覆蓋) ----
if [ ${#PKGS[@]} -gt 0 ]; then
    echo "安裝相依套件: ${PKGS[*]}"
    sudo apt-get update
    apt_simulate
    if [ -n "$SIM_RISKY" ]; then
        no "${R}apt 會移除套件或升級 CameraTool 依賴的套件, 為避免影響 CameraTool, 中止安裝:${N}"
        sed -E 's/^(Inst|Remv) /    /' <<<"$SIM_RISKY"
        echo "  未安裝任何套件, 系統未變更。"
        exit 1
    fi
    sudo apt-get install -y "${PKGS[@]}"
fi

if ! has_element nvarguscamerasrc; then
    echo "警告: 找不到 nvarguscamerasrc, 請確認已安裝 JetPack 多媒體套件 (nvidia-l4t-gstreamer)"
fi

# ---- 攝影機權限 ----
if ! id -nG "$USER" | grep -qw video; then
    echo "將 $USER 加入 video 群組 (重新登入後生效)"
    sudo usermod -aG video "$USER"
fi

# ---- 圖示 (2x2 四分割) ----
python3 - "$ICON" <<'EOF'
import sys, numpy as np, cv2
s = 256; img = np.zeros((s, s, 4), np.uint8)
cv2.rectangle(img, (8, 8), (s - 8, s - 8), (40, 40, 40, 255), -1)
colors = [(230, 150, 40), (80, 200, 80), (60, 120, 230), (200, 80, 200)]
for i, c in enumerate(colors):
    r, k = divmod(i, 2); x, y = 20 + k * 114, 20 + r * 114
    cv2.rectangle(img, (x, y), (x + 102, y + 102), c + (255,), -1)
    cv2.circle(img, (x + 51, y + 51), 26, (30, 30, 30, 255), -1)
    cv2.circle(img, (x + 51, y + 51), 14, (230, 230, 230, 255), -1)
cv2.imwrite(sys.argv[1], img)
EOF

# ---- .desktop ----
cat > "$APP_DIR/$DESKTOP_FILE" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=launch4camerapreview
Name[zh_TW]=四分割攝影機預覽
Comment=Jetson CSI camera 2x2 fullscreen preview (/dev/video0-3)
Comment[zh_TW]=CSI 攝影機全螢幕四分割預覽 (/dev/video0-3)
Exec=/usr/bin/python3 "$APP"
Path=$APP_DIR
Icon=$ICON
Terminal=false
StartupNotify=false
Categories=AudioVideo;Video;
EOF
chmod +x "$APP_DIR/$DESKTOP_FILE"

mkdir -p "$APPS_DIR"
cp "$APP_DIR/$DESKTOP_FILE" "$APPS_DIR/"
update-desktop-database "$APPS_DIR" 2>/dev/null || true

mkdir -p "$DESKTOP_DIR"
cp "$APP_DIR/$DESKTOP_FILE" "$DESKTOP_DIR/"
chmod +x "$DESKTOP_DIR/$DESKTOP_FILE"
# GNOME: 標記為可信任, 才能直接雙擊啟動
gio set "$DESKTOP_DIR/$DESKTOP_FILE" metadata::trusted true 2>/dev/null || true

# ---- 安裝後再檢查一次 CameraTool, 比對是否有項目因本安裝而失效 ----
echo
hdr "【安裝後: CameraTool 相容性檢查】"
cameratool_check
REGRESS=()
for x in "${CT_FAILS[@]}"; do
    printf '%s\n' "${CT_BEFORE[@]}" | grep -qxF -- "$x" || REGRESS+=("$x")
done
if [ ${#REGRESS[@]} -gt 0 ]; then
    echo
    no "${R}警告: 下列 CameraTool 依賴項目在安裝前正常, 安裝後失效:${N}"
    for x in "${REGRESS[@]}"; do echo "    • $x"; done
    exit 1
fi
[ "$CT_FOUND" = 1 ] && ok "CameraTool 未受本安裝影響"

echo
echo "安裝完成!"
echo "  • 桌面圖示: $DESKTOP_DIR/$DESKTOP_FILE"
echo "  • 應用程式選單: launch4camerapreview / 四分割攝影機預覽"
echo "  • 偵測結果檢查: $APP --probe"
echo "  • 執行記錄: ~/.cache/launch4camerapreview/launch4camerapreview.log"
```

</details>

<details><summary>工具輸出</summary>

```
The file /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/install.sh has been updated successfully. (file state is current in your context — no need to Read it back)
```

</details>

<details><summary>工具：Bash — Syntax check, dry-run against Jetson home, verify CameraTool untouched</summary>

```
bash -n install.sh && echo SYNTAX_OK
J=/media/jetsonorinnanohome
md5sum $J/Desktop/CameraTool.desktop $J/msi_camera_tool.py > /tmp/claude-1000/ct_before.md5
stat -c '%y %A %n' $J/Desktop/CameraTool.desktop $J/msi_camera_tool.py
HOME=$J bash install.sh --dry-run; echo "exit=$?"
md5sum -c /tmp/claude-1000/ct_before.md5
stat -c '%y %A %n' $J/Desktop/CameraTool.desktop $J/msi_camera_tool.py; ls $J/.cache 2>/dev/null | grep -i launch4 || echo "no launch4 cache created"
```

</details>

<details><summary>工具輸出</summary>

```
SYNTAX_OK
2026-05-29 10:03:03.000000000 +0800 -rwxrw-r-- /media/jetsonorinnanohome/Desktop/CameraTool.desktop
2026-05-29 10:13:27.000000000 +0800 -rwxrwxrwx /media/jetsonorinnanohome/msi_camera_tool.py
===== 試跑 (dry-run): 不會安裝、不會修改任何東西 =====

【Python 環境】
  ✔ python3 = /usr/bin/python3 (Python 3.10.12)

【相依套件】
  ✔ numpy
  ✔ OpenCV (cv2)
  ✔ Pillow (PIL)
  ✔ PyGObject + GStreamer
  ✔ xrandr
  ✔ zenity
  ✘ Noto Sans CJK 字型  →  fonts-noto-cjk
      OpenCV 4.5.4  來源: python3-opencv

【apt 模擬安裝】 (apt-get -s, 使用目前的套件清單, 未執行 apt-get update)
  將安裝/升級 1 個套件 (含相依):
    fonts-noto-cjk → 1:20220127+repack1-1

【系統設定】
  ! 找不到 nvarguscamerasrc (需 JetPack 多媒體套件 nvidia-l4t-gstreamer, 本腳本不會安裝)
  ✔ 使用者 ting 已在 video 群組

【應用程式檔案】
  ✔ 主程式可執行: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py
  ✘ 圖示不存在: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.png
  ✘ 捷徑不存在: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.desktop
  ✘ 捷徑不存在: /media/jetsonorinnanohome/.local/share/applications/launch4camerapreview.desktop
  ✘ 捷徑不存在: /media/jetsonorinnanohome/Desktop/launch4camerapreview.desktop

【CameraTool 相容性檢查】
  捷徑: /media/jetsonorinnanohome/Desktop/CameraTool.desktop (只讀取, 不會修改)
  ✔ 捷徑可執行  (雙擊啟動)
  ✘ 主程式 /home/nano/msi_camera_tool.py  (Exec 指向的程式)
  ✔ Python /usr/bin/python3  (執行環境)
  ✔ tkinter  (主視窗)
  ✔ numpy  (按鈕 5 電視牆)
  ✔ OpenCV (cv2)  (按鈕 5 電視牆)
  ✔ OpenCV 的 GStreamer 支援  (按鈕 5 電視牆)
  ✘ GStreamer 元件 nvv4l2camerasrc  (按鈕 3/4/5)
  ✘ GStreamer 元件 nvvidconv  (按鈕 3/4/5)
  ✔ GStreamer 元件 videoconvert  (按鈕 5)
  ✔ GStreamer 元件 appsink  (按鈕 5)
  ✔ GStreamer 元件 xvimagesink  (按鈕 3)
  ✘ GStreamer 元件 nv3dsink  (按鈕 4)
  ✔ gst-launch-1.0  (按鈕 3/4)
  ✘ v4l2-ctl  (按鈕 1/2)
  ✔ xrandr  (按鈕 4/5 解析度)

===== 總結 =====
  相依套件: 已滿足 6 項, 缺少 1 項
  需安裝:   fonts-noto-cjk

  CameraTool:
  ! 目前就缺少 5 項 (安裝前就存在, 與本安裝無關): 主程式 /home/nano/msi_camera_tool.py GStreamer 元件 nvv4l2camerasrc GStreamer 元件 nvvidconv GStreamer 元件 nv3dsink v4l2-ctl
  ✔ 本安裝不會移除套件, 也不會升級 CameraTool 依賴的套件
  ✔ 本安裝不會修改 CameraTool.desktop 及其程式

  實際執行 ./install.sh 時會進行的動作:
    • sudo apt-get update && sudo apt-get install -y fonts-noto-cjk
    • 產生圖示 /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.png
    • 建立捷徑 /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.desktop
    • 建立捷徑 /media/jetsonorinnanohome/.local/share/applications/launch4camerapreview.desktop
    • 建立捷徑 /media/jetsonorinnanohome/Desktop/launch4camerapreview.desktop
    • 更新應用程式選單資料庫 / 將桌面捷徑標記為可信任

  (本次為試跑, 以上皆未執行)
exit=0
/media/jetsonorinnanohome/Desktop/CameraTool.desktop: OK
/media/jetsonorinnanohome/msi_camera_tool.py: OK
2026-05-29 10:03:03.000000000 +0800 -rwxrw-r-- /media/jetsonorinnanohome/Desktop/CameraTool.desktop
2026-05-29 10:13:27.000000000 +0800 -rwxrwxrwx /media/jetsonorinnanohome/msi_camera_tool.py
no launch4 cache created
```

</details>

### Claude

Next, a quick test of the "abort if risky" detection, using fake apt output:

<details><summary>工具：Bash — Unit-test the risky-package detection logic</summary>

```
SIM_INST=$'Inst fonts-noto-cjk (1:2022 Ubuntu:22.04)\nInst libopencv-core4.5d [4.5.4+a] (4.5.4+b Ubuntu)\nInst libgtk-3-0 [3.24.1] (3.24.2 Ubuntu)\nInst libgstreamer1.0-0 [1.20.1] (1.20.3 Ubuntu)'
SIM_REMV=$'Remv libopencv [4.8.0-1-g6371ee1]'
{ printf '%s\n' "$SIM_REMV"; grep -E '^Inst [^ ]+ \[' <<<"$SIM_INST" | grep -Ei '^Inst [^ ]*(opencv|gstreamer|gst-|nvidia|l4t|numpy|python3-tk|libtk|tk8)' || true; } | sed '/^$/d'
echo ---; SIM_REMV=; SIM_INST='Inst fonts-noto-cjk (1:2022 Ubuntu:22.04)'
{ printf '%s\n' "$SIM_REMV"; grep -E '^Inst [^ ]+ \[' <<<"$SIM_INST" | grep -Ei '^Inst [^ ]*(opencv|gstreamer|gst-|nvidia|l4t|numpy|python3-tk|libtk|tk8)' || true; } | sed '/^$/d' | wc -c
```

</details>

<details><summary>工具輸出</summary>

```
Remv libopencv [4.8.0-1-g6371ee1]
Inst libopencv-core4.5d [4.5.4+a] (4.5.4+b Ubuntu)
Inst libgstreamer1.0-0 [1.20.1] (1.20.3 Ubuntu)
---
0
```

</details>

### Claude

我在 `install.sh` 加好了「CameraTool 相容性檢查」，也用 `--dry-run` 實際跑過。CameraTool 的檔案只會被讀取，不會被修改。這次和以後都不會改 `CameraTool.desktop` 和 `msi_camera_tool.py`；這兩條準則（不弄壞 CameraTool、不改它的任何代碼）我都記住了。

## 相容性檢查會看哪些項目

它會先找到 `CameraTool.desktop`，從 `Exec=` 那一行找出它用的 Python 和主程式，再逐項檢查 CameraTool 需要的東西。每一項都會註明是哪個按鈕要用：

- 捷徑有執行權限、主程式檔案存在、Python 存在
- `tkinter`（主視窗）
- `numpy`、`cv2`，以及 **OpenCV 有沒有 GStreamer 支援**（按鈕 5 電視牆）
- GStreamer 元件：`nvv4l2camerasrc`、`nvvidconv`、`videoconvert`、`appsink`、`xvimagesink`、`nv3dsink`
- `gst-launch-1.0`、`v4l2-ctl`、`xrandr`

## 什麼時候會檢查

**試跑（`./install.sh --dry-run`）**
- 列出上面每一項的狀態。
- 用 apt 模擬安裝，判斷這次安裝會不會影響 CameraTool。
- 總結會分開寫兩件事：「CameraTool 本來就缺的項目（跟這次安裝無關）」和「這次安裝會不會影響 CameraTool」。

**正式安裝（`./install.sh`）會多三道保護**
1. **安裝前**先檢查一次，記下目前的狀態。
2. 執行 `apt-get update` 之後、真正安裝之前，再模擬一次。只要 apt 會**移除任何套件**，或**升級 OpenCV、GStreamer、NVIDIA/L4T、numpy、Tk 相關套件**，就**中止安裝，一個套件都不裝**。
3. **安裝後**再檢查一次，和安裝前比對。如果有項目從正常變成失效，會用紅字列出來，並以錯誤碼結束。

## 驗證結果

- **CameraTool 的檔案沒有被動到**：試跑前後的 md5 和修改時間都一樣。
- **試跑本身不寫入任何東西**：GStreamer 檢查改用暫存的 registry，跑完就刪掉，不會碰到 `~/.cache/gstreamer-1.0`。
- **中止判斷能正確分辨**：我用假的 apt 輸出測試過，移除 `libopencv`、升級 `libopencv-core` 或 `libgstreamer` 都會觸發中止；升級 GTK 或只裝新字型則不會。

這台開發機不是 Jetson，所以試跑時 CameraTool 有 5 項顯示缺少（`/home/nano/msi_camera_tool.py`、`nvv4l2camerasrc`、`nvvidconv`、`nv3dsink`、`v4l2-ctl`），這是正常的。在 Jetson 上執行時，這些項目應該都會正常。

請在 Jetson 上先跑一次 `./install.sh --dry-run`，確認 CameraTool 那一段全部是 ✔，而且總結裡出現「本安裝不會移除套件，也不會升級 CameraTool 依賴的套件」，再正式安裝。

---

## 對話 7

**背景搜尋完成：另一份 CameraTool.desktop 備份**

### 使用者

<task-notification>
<task-id>bkxrxvt69</task-id>
<tool-use-id>toolu_0114Mwx3V2uCczEQyhpsvzCw</tool-use-id>
<output-file>/tmp/claude-1000/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/9450c959-9386-48c3-a66a-2e6eb631932b/tasks/bkxrxvt69.output</output-file>
<status>completed</status>
<summary>Background command "Locate CameraTool.desktop on this machine" completed (exit code 0)</summary>
</task-notification>

<details><summary>工具：Bash — Show results of the earlier CameraTool search</summary>

```
cat /tmp/claude-1000/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/9450c959-9386-48c3-a66a-2e6eb631932b/tasks/bkxrxvt69.output
```

</details>

<details><summary>工具輸出</summary>

```
/home/ting/Desktop
/media/jetsonorinnanohome/Desktop/CameraTool.desktop
/mnt/c/Users/tingsung/Desktop/trash/2024.04_nvidia_jetson_orin_nano_bsp/msi-ms5t07.2026/task-appro-camera-porting/cameradesktop/CameraTool.desktop

[exited with code 0]
```

</details>

### Claude

先前那次搜尋 CameraTool 檔案的背景工作跑完了。除了 Jetson 桌面上那一份，Windows 端還有另一份 `CameraTool.desktop`：

`/mnt/c/Users/tingsung/Desktop/trash/2024.04_nvidia_jetson_orin_nano_bsp/msi-ms5t07.2026/task-appro-camera-porting/cameradesktop/CameraTool.desktop`

它在 Windows 的 BSP 移植資料夾裡，看起來是開發時的來源備份，Jetson 執行時不會用到它，我也不會去修改它。`install.sh` 的相容性檢查只看 Jetson 上真正會被執行的那一份（`~/Desktop/CameraTool.desktop`），所以這份備份不影響前面的結論。

---

## 對話 8

**ESC 退出修正與資源釋放檢查**

### 使用者

我在 jetson orin nano jetpack6.2.2試跑過，4分割畫面可行，

但請問要暗什麼按鍵退出？

我按了 Esc 號像沒有作用？

要按 4 才能退出嗎？

請加入按 Esc 退出的功能好嗎？

然後請也檢查一下是不是都有完整退出，資源都有釋放乾淨嗎？

完成後請跟我說你修改了哪些代碼，若有移除代碼請一定要跟我說。

<details><summary>工具：Read — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
{
  "file_path": "/media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py",
  "offset": 1,
  "limit": 126
}
```

</details>

<details><summary>工具輸出</summary>

```
1	#!/usr/bin/env python3
2	"""launch4camerapreview - Jetson CSI 攝影機全螢幕 2x2 四分割預覽
3	
4	    /dev/video0 | /dev/video1
5	    ------------+------------
6	    /dev/video2 | /dev/video3
7	
8	* 自動抓取桌面解析度, 依每格大小自動挑選最適合的感測器模式 (解析度/fps)
9	* Bayer 感測器 (RG10 等) 走 nvarguscamerasrc (ISP), YUV 感測器走 v4l2src
10	* 縮放/色彩轉換由 nvvidconv (VIC 硬體) 完成, CPU 只負責拼接畫面
11	* 偵測不到攝影機 / 權限不足 / 預覽失敗 / 影像中斷 皆會在對應格子顯示狀態並自動重試
12	
13	按鍵: ESC / Q 離開, F 切換全螢幕/視窗
14	"""
15	import argparse
16	import errno
17	import fcntl
18	import glob
19	import logging
20	import math
21	import os
22	import re
23	import signal
24	import struct
25	import subprocess
26	import sys
27	import threading
28	import time
29	from fractions import Fraction
30	
31	APP_NAME = "launch4camerapreview"
32	DEVICES = ["/dev/video0", "/dev/video1", "/dev/video2", "/dev/video3"]
33	CACHE_DIR = os.path.join(os.path.expanduser("~"), ".cache", APP_NAME)
34	LOG_FILE = os.path.join(CACHE_DIR, APP_NAME + ".log")
35	
36	log = logging.getLogger(APP_NAME)
37	
38	# 延遲載入 (import 失敗時要能顯示錯誤對話框)
39	np = cv2 = Gst = GLib = GstVideo = None
40	
41	
42	# --------------------------------------------------------------------------
43	# 錯誤對話框 / 記錄
44	# --------------------------------------------------------------------------
45	def fatal(title, message):
46	    """在 UI 建立前發生致命錯誤時, 用桌面對話框告知使用者 (從 .desktop 啟動看不到終端機)."""
47	    log.error("%s: %s", title, message)
48	    full = f"{message}\n\n詳細記錄: {LOG_FILE}"
49	    for cmd in (["zenity", "--error", "--no-wrap", "--title", title, "--text", full],
50	                ["notify-send", "-u", "critical", title, full]):
51	        try:
52	            subprocess.run(cmd, timeout=3600)
53	            break
54	        except (FileNotFoundError, subprocess.TimeoutExpired):
55	            continue
56	        except Exception:
57	            continue
58	    else:
59	        try:
60	            import tkinter
61	            from tkinter import messagebox
62	            root = tkinter.Tk()
63	            root.withdraw()
64	            messagebox.showerror(title, full)
65	            root.destroy()
66	        except Exception:
67	            pass
68	    sys.exit(1)
69	
70	
71	def setup_logging():
72	    os.makedirs(CACHE_DIR, exist_ok=True)
73	    fmt = logging.Formatter("%(asctime)s %(levelname)s [%(threadName)s] %(message)s")
74	    log.setLevel(logging.INFO)
75	    fh = logging.FileHandler(LOG_FILE, mode="w", encoding="utf-8")
76	    fh.setFormatter(fmt)
77	    log.addHandler(fh)
78	    sh = logging.StreamHandler()
79	    sh.setFormatter(fmt)
80	    log.addHandler(sh)
81	
82	
83	def single_instance_lock():
84	    """避免重複點擊開啟第二個實例 (第二個實例必定搶不到攝影機)."""
85	    os.makedirs(CACHE_DIR, exist_ok=True)
86	    f = open(os.path.join(CACHE_DIR, APP_NAME + ".lock"), "w")
87	    try:
88	        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
89	    except OSError:
90	        fatal("launch4camerapreview", "四分割預覽已經在執行中。")
91	    return f
92	
93	
94	def load_dependencies():
95	    global np, cv2, Gst, GLib, GstVideo
96	    missing = []
97	    try:
98	        import numpy
99	        np = numpy
100	    except ImportError:
101	        missing.append("python3-numpy")
102	    try:
103	        import cv2 as _cv2
104	        cv2 = _cv2
105	    except ImportError:
106	        missing.append("OpenCV (python3-opencv)")
107	    try:
108	        import gi
109	        gi.require_version("Gst", "1.0")
110	        from gi.repository import Gst as _Gst, GLib as _GLib
111	        Gst, GLib = _Gst, _GLib
112	        try:
113	            gi.require_version("GstVideo", "1.0")
114	            from gi.repository import GstVideo as _GstVideo
115	            GstVideo = _GstVideo
116	        except (ValueError, ImportError):
117	            GstVideo = None
118	    except (ImportError, ValueError):
119	        missing.append("GStreamer Python 綁定 (python3-gi gir1.2-gstreamer-1.0 gir1.2-gst-plugins-base-1.0)")
120	    if missing:
121	        fatal("launch4camerapreview - 缺少套件",
122	              "無法啟動, 缺少以下套件:\n  • " + "\n  • ".join(missing) + "\n\n請執行 install.sh 安裝。")
123	    Gst.init(None)
124	
125	
126	# --------------------------------------------------------------------------
```

</details>

<details><summary>工具：Read — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
{
  "file_path": "/media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py",
  "offset": 360,
  "limit": 180
}
```

</details>

<details><summary>工具輸出</summary>

```
360	
361	class CameraWorker(threading.Thread):
362	    START_TIMEOUT = 10.0   # 啟動後多久沒收到第一張影像視為失敗
363	    STALL_TIMEOUT = 3.0    # 串流中多久沒新影像視為中斷
364	
365	    def __init__(self, index, device, args, cell_w, cell_h):
366	        super().__init__(name=f"cam{index}", daemon=True)
367	        self.index, self.device, self.args = index, device, args
368	        self.cell_w, self.cell_h = cell_w, cell_h
369	        self.lock = threading.Lock()
370	        self.stop_event = threading.Event()
371	        self.frame = None
372	        self.state = "opening"     # opening | streaming | not_found | no_permission | error
373	        self.title = self.detail = self.hint = None
374	        self.mode_desc = ""
375	        self.card = ""
376	        self.fps = 0.0
377	        self.attempt = 0
378	        self.retry_at = 0.0
379	        self.pipeline = None
380	
381	    # ---- 給 UI 執行緒讀取 ----
382	    def snapshot(self):
383	        with self.lock:
384	            return dict(frame=self.frame, state=self.state, title=self.title, detail=self.detail,
385	                        hint=self.hint, mode=self.mode_desc, card=self.card, fps=self.fps,
386	                        attempt=self.attempt, retry_at=self.retry_at)
387	
388	    def _set(self, **kw):
389	        with self.lock:
390	            for k, v in kw.items():
391	                setattr(self, k, v)
392	
393	    def _fail(self, state, title, detail, hint):
394	        delay = min(3.0 + 2.0 * (self.attempt - 1), 10.0)
395	        self._set(state=state, title=title, detail=detail, hint=hint, frame=None, fps=0.0,
396	                  retry_at=time.time() + delay)
397	        log.warning("%s: %s | %s", self.device, title[1], detail[1] if detail else "")
398	        self.stop_event.wait(delay)
399	
400	    def stop(self):
401	        self.stop_event.set()
402	
403	    def run(self):
404	        # Argus 同時啟動多支攝影機偶爾會失敗, 錯開啟動時間
405	        if self.stop_event.wait(self.index * 0.8):
406	            return
407	        while not self.stop_event.is_set():
408	            self.attempt += 1
409	            self._set(state="opening", title=None, detail=None, hint=None, attempt=self.attempt)
410	            try:
411	                self._run_once()
412	            except Exception as e:  # 不讓任何意外錯誤殺掉執行緒
413	                log.exception("%s: unexpected error", self.device)
414	                self._fail("error", ("發生未預期的錯誤", "Unexpected error"), (str(e), str(e)),
415	                           ("詳見記錄檔", "See log file"))
416	
417	    def _run_once(self):
418	        args = self.args
419	        probe = None
420	        if not args.test_pattern:
421	            probe = probe_device(self.device)
422	            self._set(card=probe.card)
423	            if not probe.exists:
424	                return self._fail("not_found", ("偵測不到攝影機", "Camera not detected"),
425	                                  (f"{self.device} 不存在", f"{self.device} does not exist"),
426	                                  ("請確認排線、攝影機驅動與 device tree 設定",
427	                                   "Check cable, driver and device-tree overlay"))
428	            if probe.errno in (errno.EACCES, errno.EPERM):
429	                return self._fail("no_permission", ("沒有攝影機存取權限", "Permission denied"),
430	                                  (f"無法開啟 {self.device}", f"Cannot open {self.device}"),
431	                                  ("請將使用者加入 video 群組後重新登入",
432	                                   "Add user to 'video' group and re-login"))
433	            if probe.errno == errno.EBUSY:
434	                return self._fail("error", ("攝影機被其他程式佔用", "Camera is busy"),
435	                                  (f"{self.device} busy", f"{self.device} busy"),
436	                                  ("請關閉其他正在使用攝影機的程式", "Close other apps using the camera"))
437	            if probe.errno is not None:
438	                msg = os.strerror(probe.errno)
439	                return self._fail("error", ("無法開啟攝影機裝置", "Cannot open camera device"),
440	                                  (msg, msg), ("請檢查攝影機驅動", "Check camera driver"))
441	            log.info("%s: card=%r driver=%r modes=%s", self.device, probe.card, probe.driver, probe.modes)
442	
443	        try:
444	            desc, mode_desc = build_pipeline(self.index, probe, args, self.cell_w, self.cell_h)
445	        except RuntimeError as e:
446	            return self._fail("error", ("無法建立預覽", "Cannot build preview"), e.args[0],
447	                              ("請確認 JetPack 多媒體套件與攝影機驅動", "Check JetPack multimedia & driver"))
448	        self._set(mode_desc=mode_desc)
449	        log.info("%s: pipeline: %s", self.device, desc)
450	
451	        try:
452	            pipeline = Gst.parse_launch(desc)
453	        except GLib.Error as e:
454	            title, hint = explain_gst_error(e.message)
455	            return self._fail("error", title, (e.message, e.message), hint)
456	
457	        self.pipeline = pipeline
458	        sink = pipeline.get_by_name("sink")
459	        bus = pipeline.get_bus()
460	        try:
461	            if pipeline.set_state(Gst.State.PLAYING) == Gst.StateChangeReturn.FAILURE:
462	                msg = bus.timed_pop_filtered(Gst.SECOND, Gst.MessageType.ERROR)
463	                text = msg.parse_error()[0].message if msg else "set_state(PLAYING) failed"
464	                title, hint = explain_gst_error(text)
465	                return self._fail("error", title, (text, text), hint)
466	
467	            start = last = time.time()
468	            got_any = False
469	            n, t0 = 0, time.time()
470	            while not self.stop_event.is_set():
471	                sample = sink.emit("try-pull-sample", Gst.SECOND // 5)
472	                now = time.time()
473	                if sample is not None:
474	                    frame = self._to_array(sample)
475	                    if frame is not None:
476	                        got_any, last = True, now
477	                        n += 1
478	                        upd = dict(frame=frame, state="streaming")
479	                        if now - t0 >= 1.0:
480	                            upd["fps"] = n / (now - t0)
481	                            n, t0 = 0, now
482	                        self._set(**upd)
483	
484	                msg = bus.pop_filtered(Gst.MessageType.ERROR | Gst.MessageType.EOS)
485	                if msg is not None:
486	                    if msg.type == Gst.MessageType.EOS:
487	                        return self._fail("error", ("影像串流結束", "Stream ended"), None,
488	                                          ("將自動重新連線", "Reconnecting"))
489	                    err, dbg = msg.parse_error()
490	                    log.error("%s: %s (%s)", self.device, err.message, dbg)
491	                    title, hint = explain_gst_error(f"{err.message} {dbg}")
492	                    return self._fail("error", title, (err.message, err.message), hint)
493	
494	                if not got_any and now - start > self.START_TIMEOUT:
495	                    return self._fail("error", ("攝影機啟動逾時", "Camera start timeout"),
496	                                      (f"{self.START_TIMEOUT:.0f} 秒內未收到影像",
497	                                       f"No frame within {self.START_TIMEOUT:.0f}s"),
498	                                      ("檢查排線, 或執行 sudo systemctl restart nvargus-daemon",
499	                                       "Check cable or: sudo systemctl restart nvargus-daemon"))
500	                if got_any and now - last > self.STALL_TIMEOUT:
501	                    return self._fail("error", ("影像中斷", "Video stalled"),
502	                                      (f"超過 {self.STALL_TIMEOUT:.0f} 秒沒有新影像",
503	                                       f"No frame for {self.STALL_TIMEOUT:.0f}s"),
504	                                      ("將自動重新連線", "Reconnecting"))
505	        finally:
506	            pipeline.set_state(Gst.State.NULL)  # 一定要釋放, 否則 Argus 可能卡住攝影機
507	            pipeline.get_state(3 * Gst.SECOND)
508	            self.pipeline = None
509	
510	    @staticmethod
511	    def _to_array(sample):
512	        buf = sample.get_buffer()
513	        s = sample.get_caps().get_structure(0)
514	        w, h = s.get_value("width"), s.get_value("height")
515	        stride = None
516	        if GstVideo is not None:
517	            meta = GstVideo.buffer_get_video_meta(buf)
518	            if meta is not None:
519	                stride = meta.stride[0]
520	        ok, mi = buf.map(Gst.MapFlags.READ)
521	        if not ok:
522	            return None
523	        try:
524	            data = np.frombuffer(mi.data, np.uint8)
525	            stride = stride or len(data) // h
526	            if stride < w * 4 or len(data) < stride * (h - 1) + w * 4:
527	                return None
528	            data = np.lib.stride_tricks.as_strided(data, (h, w, 3), (stride, 4, 1))
529	            return data.copy()  # BGRx -> BGR (連續記憶體)
530	        finally:
531	            buf.unmap(mi)
532	
533	
534	# --------------------------------------------------------------------------
535	# 文字繪製 (中文用 PIL + CJK 字型, 找不到時退回 OpenCV 英文)
536	# --------------------------------------------------------------------------
537	def find_cjk_font():
538	    try:
539	        out = subprocess.run(["fc-list", ":lang=zh-tw", "file"], capture_output=True,
```

</details>

<details><summary>工具：Read — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
{
  "file_path": "/media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py",
  "offset": 740,
  "limit": 200
}
```

</details>

<details><summary>工具輸出</summary>

```
740	        cv2.rectangle(cell, (1, 1), (cw - 2, ch - 2), color, 2)
741	    text.draw(cell, f"CAM{index}  {dev}", pad, pad, mid)
742	
743	
744	def draw_global_banner(canvas, text, title, lines, color):
745	    h, w = canvas.shape[:2]
746	    big, mid = max(18, h // 18), max(13, h // 40)
747	    bw, bh = int(w * 0.7), int(big * 1.8 + len(lines) * mid * 1.7 + big)
748	    x0, y0 = (w - bw) // 2, (h - bh) // 2
749	    roi = canvas[y0:y0 + bh, x0:x0 + bw]
750	    roi[:] = (roi * 0.25).astype(np.uint8)
751	    cv2.rectangle(canvas, (x0, y0), (x0 + bw, y0 + bh), color, 3)
752	    y = y0 + big // 2
753	    y += text.draw(canvas, title, w // 2, y, big, color, "center") + big // 2
754	    for line in lines:
755	        y += text.draw(canvas, text.fit(line, mid, bw - 40), w // 2, y, mid, WHITE, "center") + mid // 2
756	
757	
758	def compose(canvas, workers, devices, text, t, started):
759	    h, w = canvas.shape[:2]
760	    cw, ch = w // 2, h // 2
761	    snaps = [wk.snapshot() for wk in workers]
762	    for i, snap in enumerate(snaps):
763	        r, c = divmod(i, 2)
764	        cell = canvas[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw]
765	        cell[:] = 0
766	        draw_cell(cell, i, devices[i], snap, text, t)
767	    cv2.line(canvas, (cw, 0), (cw, h), (90, 90, 90), 2)
768	    cv2.line(canvas, (0, ch), (w, ch), (90, 90, 90), 2)
769	
770	    states = [s["state"] for s in snaps]
771	    if all(s == "not_found" for s in states):
772	        draw_global_banner(canvas, text, ("偵測不到任何 CSI 攝影機", "No CSI camera detected"), [
773	            (f"{', '.join(devices)} 皆不存在", f"{', '.join(devices)} not found"),
774	            ("請確認攝影機排線方向/連接, 以及 jetson-io 的攝影機 overlay 設定",
775	             "Check ribbon cables and camera overlay (jetson-io)"),
776	            ("確認後程式會自動重新偵測, 按 ESC 離開", "Auto-retrying. Press ESC to quit"),
777	        ], RED)
778	    elif all(s == "no_permission" for s in states):
779	        draw_global_banner(canvas, text, ("沒有攝影機存取權限", "No permission to access cameras"), [
780	            ("請執行: sudo usermod -aG video $USER  然後重新登入", "Run: sudo usermod -aG video $USER and re-login"),
781	        ], ORANGE)
782	    elif all(s in ("error", "not_found", "no_permission") for s in states):
783	        draw_global_banner(canvas, text, ("所有攝影機預覽皆失敗", "All camera previews failed"), [
784	            ("請檢查各畫面的錯誤訊息, 或嘗試: sudo systemctl restart nvargus-daemon",
785	             "See each panel, or try: sudo systemctl restart nvargus-daemon"),
786	            (f"詳細記錄: {LOG_FILE}", f"Log: {LOG_FILE}"),
787	        ], RED)
788	
789	    if t - started < 6:
790	        hint = ("ESC / Q 離開    F 切換全螢幕", "ESC / Q: quit    F: toggle fullscreen")
791	        size = max(12, h // 45)
792	        text.draw(canvas, hint, w - text.width(hint, size) - 16, h - size * 2, size, (220, 220, 220))
793	
794	
795	# --------------------------------------------------------------------------
796	# 桌面解析度
797	# --------------------------------------------------------------------------
798	def detect_screen():
799	    try:
800	        out = subprocess.run(["xrandr", "--current"], capture_output=True, text=True, timeout=3).stdout
801	        m = re.search(r" connected primary (\d+)x(\d+)\+", out) or re.search(r" connected (\d+)x(\d+)\+", out)
802	        if m:
803	            return int(m.group(1)), int(m.group(2)), "xrandr"
804	    except Exception:
805	        pass
806	    try:
807	        import tkinter
808	        root = tkinter.Tk()
809	        root.withdraw()
810	        size = root.winfo_screenwidth(), root.winfo_screenheight()
811	        root.destroy()
812	        return size[0], size[1], "tkinter"
813	    except Exception:
814	        pass
815	    return 1920, 1080, "default"
816	
817	
818	def render_size(sw, sh, max_w):
819	    """超過 max_w (例如 4K) 時降低合成解析度, 由視窗放大顯示, 以免 CPU 負擔過重."""
820	    if sw > max_w:
821	        sh, sw = int(sh * max_w / sw), max_w
822	    return sw // 4 * 4, sh // 4 * 4
823	
824	
825	# --------------------------------------------------------------------------
826	# main
827	# --------------------------------------------------------------------------
828	def parse_args():
829	    ap = argparse.ArgumentParser(description="Jetson CSI 攝影機全螢幕四分割預覽")
830	    ap.add_argument("--devices", nargs=4, default=DEVICES, metavar="DEV")
831	    ap.add_argument("--sensor-ids", nargs=4, type=int, default=[0, 1, 2, 3], metavar="ID",
832	                    help="各節點對應的 nvarguscamerasrc sensor-id (預設 0 1 2 3)")
833	    ap.add_argument("--backend", choices=["auto", "argus", "v4l2"], default="auto",
834	                    help="auto: Bayer 感測器用 Argus, YUV 感測器用 v4l2src (預設)")
835	    ap.add_argument("--max-fps", type=int, default=30, help="預覽 fps 上限 (預設 30)")
836	    ap.add_argument("--max-render-width", type=int, default=1920,
837	                    help="合成畫面最大寬度, 超過時由視窗放大 (預設 1920)")
838	    ap.add_argument("--windowed", action="store_true", help="以視窗模式啟動")
839	    ap.add_argument("--no-nvvidconv", action="store_true", help="v4l2 模式改用 CPU 轉換")
840	    ap.add_argument("--test-pattern", action="store_true", help="不使用攝影機, 以測試圖樣驗證畫面")
841	    ap.add_argument("--probe", action="store_true", help="只列出偵測結果與將使用的 pipeline, 不開視窗")
842	    return ap.parse_args()
843	
844	
845	def main():
846	    args = parse_args()
847	    # 先取得單一實例鎖, 再開記錄檔 (避免第二個實例清空正在執行中的記錄)
848	    lock = None if args.probe else single_instance_lock()  # noqa: F841 保持鎖定直到結束
849	    setup_logging()
850	    log.info("start: %s", " ".join(sys.argv))
851	    load_dependencies()
852	
853	    sw, sh, src = detect_screen()
854	    rw, rh = render_size(sw, sh, args.max_render_width)
855	    cw, ch = rw // 2, rh // 2
856	    log.info("screen %dx%d (%s), render %dx%d, cell %dx%d", sw, sh, src, rw, rh, cw, ch)
857	
858	    if args.probe:
859	        print(f"桌面解析度 {sw}x{sh} ({src}), 每格 {cw}x{ch}")
860	        for i, dev in enumerate(args.devices):
861	            p = probe_device(dev)
862	            print(f"\n[{i}] {dev}  exists={p.exists} errno={p.errno} card={p.card!r} bayer={p.is_bayer}")
863	            if not p.exists:
864	                print("    -> 裝置不存在 (偵測不到攝影機)")
865	                continue
866	            for m in p.modes:
867	                print(f"      {m.fourcc} {m.width}x{m.height} fps={[float(r) for r in m.rates]}")
868	            try:
869	                desc, md = build_pipeline(i, p, args, cw, ch)
870	                print(f"    -> {md}\n    gst-launch-1.0 {desc.replace(APPSINK, 'fakesink')}")
871	            except RuntimeError as e:
872	                print(f"    -> 無法建立: {e.args[0][0]}")
873	        return
874	
875	    if not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
876	        fatal("launch4camerapreview", "找不到桌面顯示 (DISPLAY 未設定), 請在桌面環境中執行。")
877	    if not has_element("appsink"):
878	        fatal("launch4camerapreview", "GStreamer 缺少 appsink 元件, 請安裝 gstreamer1.0-plugins-base。")
879	
880	    text = TextRenderer()
881	    win = APP_NAME
882	    try:
883	        cv2.namedWindow(win, cv2.WINDOW_NORMAL)
884	        if not args.windowed:
885	            cv2.setWindowProperty(win, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
886	        else:
887	            cv2.resizeWindow(win, rw * 2 // 3, rh * 2 // 3)
888	    except cv2.error as e:
889	        fatal("launch4camerapreview", f"無法建立視窗 (OpenCV 可能未編入 GUI 支援):\n{e}")
890	
891	    workers = [CameraWorker(i, d, args, cw, ch) for i, d in enumerate(args.devices)]
892	    for wk in workers:
893	        wk.start()
894	
895	    quit_flag = threading.Event()
896	    signal.signal(signal.SIGINT, lambda *_: quit_flag.set())
897	    signal.signal(signal.SIGTERM, lambda *_: quit_flag.set())
898	
899	    canvas = np.zeros((rh, rw, 3), np.uint8)
900	    fullscreen = not args.windowed
901	    started = time.time()
902	    frames = 0
903	    try:
904	        while not quit_flag.is_set():
905	            t = time.time()
906	            compose(canvas, workers, args.devices, text, t, started)
907	            cv2.imshow(win, canvas)
908	            frames += 1
909	            key = cv2.waitKey(10) & 0xFF
910	            if key in (27, ord("q"), ord("Q")):
911	                break
912	            if key in (ord("f"), ord("F")):
913	                fullscreen = not fullscreen
914	                cv2.setWindowProperty(win, cv2.WND_PROP_FULLSCREEN,
915	                                      cv2.WINDOW_FULLSCREEN if fullscreen else cv2.WINDOW_NORMAL)
916	            # 使用者按了視窗的 X: 視窗被銷毀後屬性回傳 -1
917	            # (部分 GTK 版 OpenCV 的 WND_PROP_VISIBLE 永遠回傳 -1, 故以 AUTOSIZE 判斷)
918	            if frames > 5 and (cv2.getWindowProperty(win, cv2.WND_PROP_AUTOSIZE) < 0 or
919	                               cv2.getWindowProperty(win, cv2.WND_PROP_VISIBLE) == 0):
920	                break
921	    finally:
922	        log.info("shutting down")
923	        for wk in workers:
924	            wk.stop()
925	        for wk in workers:
926	            wk.join(timeout=5)
927	        cv2.destroyAllWindows()
928	
929	
930	if __name__ == "__main__":
931	    try:
932	        main()
933	    except SystemExit:
934	        raise
935	    except Exception as e:
936	        log.exception("fatal")
937	        fatal("launch4camerapreview - 發生錯誤", f"{type(e).__name__}: {e}")
938	
```

</details>

<details><summary>工具：Read — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
{
  "file_path": "/media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py",
  "offset": 560,
  "limit": 180
}
```

</details>

<details><summary>工具輸出</summary>

```
560	            f = subprocess.run(["fc-match", "-f", "%{file}", query], capture_output=True,
561	                               text=True, timeout=3).stdout.strip()
562	            if f and os.path.isfile(f) and f.lower().endswith((".ttf", ".otf", ".ttc")):
563	                return f
564	        except Exception:
565	            break
566	    hits = glob.glob("/usr/share/fonts/**/DejaVuSans.ttf", recursive=True)
567	    return hits[0] if hits else None
568	
569	
570	class TextRenderer:
571	    def __init__(self):
572	        self.font_path = None
573	        try:
574	            from PIL import Image, ImageDraw, ImageFont
575	            self.Image, self.ImageDraw, self.ImageFont = Image, ImageDraw, ImageFont
576	            self.font_path = find_cjk_font()
577	        except ImportError:
578	            pass
579	        self.latin_path = find_latin_font() if self.font_path else None
580	        self.cjk = self.font_path is not None
581	        self.fonts, self.cache = {}, {}
582	        log.info("text font: %s / %s", self.font_path or "OpenCV Hershey (English only)", self.latin_path)
583	
584	    def pick(self, t):
585	        if t is None:
586	            return ""
587	        if isinstance(t, str):
588	            return t
589	        return t[0] if self.cjk else t[1]
590	
591	    def _font(self, path, size):
592	        if (path, size) not in self.fonts:
593	            self.fonts[(path, size)] = self.ImageFont.truetype(path, size)
594	        return self.fonts[(path, size)]
595	
596	    @staticmethod
597	    def _text_w(font, s):
598	        try:
599	            return font.getlength(s)
600	        except AttributeError:  # Pillow < 8
601	            return font.getsize(s)[0]
602	
603	    def _masks(self, text, size):
604	        key = (text, size)
605	        if key in self.cache:
606	            return self.cache[key]
607	        if len(self.cache) > 400:
608	            self.cache.clear()
609	        stroke = max(1, size // 14)
610	        if self.cjk:
611	            # 依字元分段: 英數字用拉丁字型, 其他用 CJK 字型 (部分 CJK 字型沒有英數字形)
612	            runs = []
613	            for c in text:
614	                path = self.font_path if (ord(c) > 0x2000 or not self.latin_path) else self.latin_path
615	                if runs and runs[-1][0] == path:
616	                    runs[-1][1] += c
617	                else:
618	                    runs.append([path, c])
619	            fonts = [self._font(p, size) for p, _ in runs]
620	            asc = max(f.getmetrics()[0] for f in fonts)
621	            desc = max(f.getmetrics()[1] for f in fonts)
622	            widths = [self._text_w(f, s) for f, (_, s) in zip(fonts, runs)]
623	            w, h = int(sum(widths)) + 2 * stroke + 1, asc + desc + 2 * stroke
624	            outer, inner = self.Image.new("L", (w, h)), self.Image.new("L", (w, h))
625	            do, di = self.ImageDraw.Draw(outer), self.ImageDraw.Draw(inner)
626	            x = stroke
627	            for f, (_, s), rw in zip(fonts, runs, widths):
628	                pos = (x, stroke + asc - f.getmetrics()[0])
629	                do.text(pos, s, font=f, fill=255, stroke_width=stroke, stroke_fill=255)
630	                di.text(pos, s, font=f, fill=255)
631	                x += rw
632	            res = (np.asarray(outer, np.float32) / 255, np.asarray(inner, np.float32) / 255)
633	        else:
634	            scale = size / 30.0
635	            th = max(1, int(round(scale * 2)))
636	            (tw, tth), base = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, th + 2 * stroke)
637	            w, h = tw + 2 * stroke + 2, tth + base + 2 * stroke + 2
638	            outer, inner = np.zeros((h, w), np.uint8), np.zeros((h, w), np.uint8)
639	            org = (stroke + 1, tth + stroke + 1)
640	            cv2.putText(outer, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, 255, th + 2 * stroke, cv2.LINE_AA)
641	            cv2.putText(inner, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, 255, th, cv2.LINE_AA)
642	            res = (outer.astype(np.float32) / 255, inner.astype(np.float32) / 255)
643	        self.cache[key] = res
644	        return res
645	
646	    def width(self, text, size):
647	        return self._masks(self.pick(text), size)[0].shape[1]
648	
649	    def fit(self, text, size, max_w):
650	        """太長的文字截斷並加上省略號."""
651	        text = self.pick(text)
652	        if self.width(text, size) <= max_w:
653	            return text
654	        while len(text) > 1 and self.width(text + "…", size) > max_w:
655	            text = text[:-1]
656	        return text + "…"
657	
658	    def draw(self, img, text, x, y, size, color=(255, 255, 255), align="left", outline=(0, 0, 0)):
659	        text = self.pick(text)
660	        if not text:
661	            return 0
662	        outer, inner = self._masks(text, size)
663	        h, w = outer.shape
664	        if align == "center":
665	            x -= w // 2
666	        x0, y0 = max(0, x), max(0, y)
667	        x1, y1 = min(img.shape[1], x + w), min(img.shape[0], y + h)
668	        if x1 <= x0 or y1 <= y0:
669	            return h
670	        mo = outer[y0 - y:y1 - y, x0 - x:x1 - x, None]
671	        mi = inner[y0 - y:y1 - y, x0 - x:x1 - x, None]
672	        roi = img[y0:y1, x0:x1].astype(np.float32)
673	        roi = roi * (1 - mo) + np.array(outline, np.float32) * mo
674	        roi = roi * (1 - mi) + np.array(color, np.float32) * mi
675	        img[y0:y1, x0:x1] = roi.astype(np.uint8)
676	        return h
677	
678	
679	# --------------------------------------------------------------------------
680	# 畫面組合
681	# --------------------------------------------------------------------------
682	RED, ORANGE, GRAY, WHITE, GREEN = (60, 60, 230), (0, 150, 255), (150, 150, 150), (255, 255, 255), (80, 200, 80)
683	
684	
685	def draw_icon(cell, kind, cx, cy, r, t):
686	    if kind == "opening":  # 旋轉的讀取圈
687	        a = int(t * 360) % 360
688	        cv2.circle(cell, (cx, cy), r, (70, 70, 70), max(2, r // 8), cv2.LINE_AA)
689	        cv2.ellipse(cell, (cx, cy), (r, r), a, 0, 90, WHITE, max(2, r // 8), cv2.LINE_AA)
690	    elif kind == "not_found":  # 攝影機圖示 + 斜線
691	        bw, bh = int(r * 1.6), int(r * 1.1)
692	        cv2.rectangle(cell, (cx - bw // 2, cy - bh // 2), (cx + bw // 2, cy + bh // 2), GRAY, max(2, r // 10), cv2.LINE_AA)
693	        cv2.circle(cell, (cx, cy), int(r * 0.35), GRAY, max(2, r // 10), cv2.LINE_AA)
694	        cv2.line(cell, (cx - r, cy + r), (cx + r, cy - r), RED, max(3, r // 7), cv2.LINE_AA)
695	    else:  # 驚嘆號
696	        color = ORANGE if kind == "no_permission" else RED
697	        cv2.circle(cell, (cx, cy), r, color, max(2, r // 8), cv2.LINE_AA)
698	        cv2.line(cell, (cx, cy - r // 2), (cx, cy + r // 6), color, max(3, r // 6), cv2.LINE_AA)
699	        cv2.circle(cell, (cx, cy + r // 2), max(2, r // 10), color, -1, cv2.LINE_AA)
700	
701	
702	def draw_cell(cell, index, dev, snap, text, t):
703	    ch, cw = cell.shape[:2]
704	    big, mid, small = max(14, ch // 13), max(12, ch // 24), max(11, ch // 30)
705	    pad = max(8, cw // 60)
706	    frame = snap["frame"]
707	    if frame is not None:
708	        fh, fw = frame.shape[:2]
709	        if fw > cw or fh > ch:
710	            nw, nh = fit_size(fw, fh, cw, ch)
711	            frame = cv2.resize(frame, (nw, nh), interpolation=cv2.INTER_AREA)
712	            fh, fw = nh, nw
713	        x, y = (cw - fw) // 2, (ch - fh) // 2
714	        cell[y:y + fh, x:x + fw] = frame
715	        text.draw(cell, f"CAM{index}  {dev}", pad, pad, mid)
716	        text.draw(cell, f"{snap['mode']}   {snap['fps']:.1f} fps", pad, pad + int(mid * 1.5), small, (200, 230, 200))
717	        return
718	
719	    cell[:] = 32
720	    state = snap["state"]
721	    cx, cy, r = cw // 2, int(ch * 0.33), max(12, ch // 11)
722	    draw_icon(cell, state, cx, cy, r, t)
723	    y = cy + r + big // 2
724	    if state == "opening":
725	        attempt = snap["attempt"]
726	        msg = ("正在啟動攝影機…", "Starting camera...") if attempt <= 1 else \
727	              (f"正在重新連線… (第 {attempt} 次)", f"Reconnecting... (attempt {attempt})")
728	        text.draw(cell, msg, cx, y, big, WHITE, "center")
729	        if snap["mode"]:
730	            text.draw(cell, snap["mode"], cx, y + int(big * 1.6), small, GRAY, "center")
731	    else:
732	        color = ORANGE if state == "no_permission" else (GRAY if state == "not_found" else RED)
733	        y += text.draw(cell, snap["title"], cx, y, big, color, "center") + mid // 2
734	        if snap["detail"]:
735	            y += text.draw(cell, text.fit(snap["detail"], small, cw - 2 * pad), cx, y, small, (210, 210, 210), "center") + mid // 2
736	        if snap["hint"]:
737	            y += text.draw(cell, text.fit(snap["hint"], small, cw - 2 * pad), cx, y, small, (170, 170, 170), "center") + mid
738	        remain = max(0, int(math.ceil(snap["retry_at"] - time.time())))
739	        text.draw(cell, (f"{remain} 秒後自動重試", f"Retry in {remain}s"), cx, y, small, GRAY, "center")
```

</details>

<details><summary>工具：Bash — Check local display and OpenCV GUI backend for testing</summary>

```
echo "DISPLAY=$DISPLAY WAYLAND=$WAYLAND_DISPLAY"; command -v xdotool xwininfo; python3 -c "import cv2; print(cv2.__version__); import re; print(re.search(r'GUI:.*\n.*\n', cv2.getBuildInformation()).group(0))"
```

</details>

<details><summary>工具輸出</summary>

```
DISPLAY=:0 WAYLAND=wayland-0
/usr/bin/xdotool
/usr/bin/xwininfo
4.5.4
GUI:                           GTK3
    GTK+:                        YES (ver 3.24.30)
```

</details>

### Claude

這台開發機（WSLg）有 X 顯示和 `xdotool`，可以用 `--test-pattern` 模擬實際狀況。我先在**修改前**重現 ESC 沒反應的問題：

<details><summary>工具：Bash — Reproduce ESC behavior on current code with test pattern</summary>

```
mkdir -p /tmp/claude-1000/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/9450c959-9386-48c3-a66a-2e6eb631932b/scratchpad && cat > /tmp/claude-1000/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/9450c959-9386-48c3-a66a-2e6eb631932b/scratchpad/esc_test.py <<'EOF'
"""Launch app with test pattern, send keys/clicks via xdotool, measure exit."""
import subprocess, sys, time
APP = "/media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py"
mode = sys.argv[1]           # nofocus | focus | dblclick | click_exit | sigterm
extra = sys.argv[2:]
p = subprocess.Popen([sys.executable, APP, "--test-pattern", *extra],
                     stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
wid = None
for _ in range(60):
    time.sleep(0.25)
    r = subprocess.run(["xdotool", "search", "--name", "^launch4camerapreview$"], capture_output=True, text=True)
    if r.stdout.strip():
        wid = r.stdout.split()[-1]; break
time.sleep(3)
foc = subprocess.run(["xdotool", "getwindowfocus"], capture_output=True, text=True).stdout.strip()
print(f"app window={wid} focused window={foc} app_has_focus={foc == wid}")
t0 = time.time()
if mode == "nofocus":
    subprocess.run(["xdotool", "key", "Escape"])
elif mode == "focus":
    subprocess.run(["xdotool", "windowactivate", "--sync", wid]); t0 = time.time()
    subprocess.run(["xdotool", "key", "Escape"])
elif mode == "dblclick":
    subprocess.run(["xdotool", "mousemove", "400", "400", "click", "--repeat", "2", "--delay", "80", "1"])
elif mode == "click_exit":
    g = subprocess.run(["xdotool", "getdisplaygeometry"], capture_output=True, text=True).stdout.split()
    subprocess.run(["xdotool", "mousemove", str(int(g[0]) - 40), "30", "click", "1"])
elif mode == "sigterm":
    p.terminate()
try:
    p.wait(timeout=15)
    print(f"EXITED rc={p.returncode} after {time.time() - t0:.2f}s")
except subprocess.TimeoutExpired:
    print("STILL RUNNING after 15s -> killing"); p.kill(); p.wait()
err = p.stderr.read()
print("\n".join(l for l in err.splitlines() if any(k in l for k in ("key", "shutting", "release", "exit", "Error", "WARN", "quit")))[-2500:])
EOF
cd /tmp/claude-1000/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/9450c959-9386-48c3-a66a-2e6eb631932b/scratchpad && timeout 60 python3 esc_test.py nofocus; echo ======; timeout 60 python3 esc_test.py focus
```

</details>

<details><summary>工具輸出</summary>

```
Exit code 1
app window=None focused window= app_has_focus=False
STILL RUNNING after 15s -> killing

======
app window=None focused window= app_has_focus=False
Traceback (most recent call last):
  File "/tmp/claude-1000/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/9450c959-9386-48c3-a66a-2e6eb631932b/scratchpad/esc_test.py", line 21, in <module>
    subprocess.run(["xdotool", "windowactivate", "--sync", wid]); t0 = time.time()
  File "/usr/lib/python3.10/subprocess.py", line 503, in run
    with Popen(*popenargs, **kwargs) as process:
  File "/usr/lib/python3.10/subprocess.py", line 971, in __init__
    self._execute_child(args, executable, preexec_fn, close_fds,
  File "/usr/lib/python3.10/subprocess.py", line 1796, in _execute_child
    self.pid = _posixsubprocess.fork_exec(
TypeError: expected str, bytes or os.PathLike object, not NoneType
```

</details>

<details><summary>工具：Bash — Run app briefly to see why window not found</summary>

```
cd /tmp && (timeout 8 python3 /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py --test-pattern 2>&1 | tail -15) ; echo; xdotool search --name launch 2>&1 | head; xwininfo -root -tree 2>&1 | head -20
```

</details>

<details><summary>工具輸出</summary>

```
launch4camerapreview: 四分割預覽已經在執行中。


xwininfo: Window id: 0x438 (the root window) (has no name)

  Root window id: 0x438 (the root window) (has no name)
  Parent window id: 0x0 (none)
     4 children:
     0x600001 (has no name): ()  10x10+-20+-20  +-20+-20
     0x200027 "Weston WM": ()  10x10+0+0  +0+0
     0x200002 (has no name): ()  8192x8192+0+0  +0+0
     0x200001 (has no name): ()  10x10+0+0  +0+0
Shell cwd was reset to /media/jetsonorinnanohome/task-demo-chat/camera4previewinone
```

</details>

<details><summary>工具：Bash — Find lingering app or zenity processes</summary>

```
ps -eo pid,ppid,etime,args | grep -E 'launch4camera|zenity' | grep -v grep
```

</details>

<details><summary>工具輸出</summary>

```
 5066    15       00:33 /usr/bin/python3 /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py --test-pattern
```

</details>

<details><summary>工具：Bash — Retest with GTK forced to X11 (as on Jetson)</summary>

```
kill 5066; cd /tmp/claude-1000/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/9450c959-9386-48c3-a66a-2e6eb631932b/scratchpad && sed -i 's/^p = subprocess.Popen(/import os; os.environ["GDK_BACKEND"] = "x11"\np = subprocess.Popen(/' esc_test.py && sed -i 's/^    subprocess.run(\["xdotool", "windowactivate"/    if wid is None: print("no window"); p.kill(); sys.exit(1)\n    subprocess.run(["xdotool", "windowactivate"/' esc_test.py && timeout 60 python3 esc_test.py nofocus; echo ======; timeout 60 python3 esc_test.py focus; ps -eo pid,args | grep launch4camera | grep -v grep
```

</details>

<details><summary>工具輸出</summary>

```
app window=10485763 focused window=10485763 app_has_focus=True
EXITED rc=0 after 0.14s
2026-11-18 17:30:59,408 INFO [MainThread] shutting down
======
app window=10485763 focused window=10485763 app_has_focus=True
EXITED rc=0 after 0.08s
2026-11-18 17:31:03,114 INFO [MainThread] shutting down
```

</details>

<details><summary>工具：Edit — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
file_path: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py

--- old_string
按鍵: ESC / Q 離開, F 切換全螢幕/視窗
"""

+++ new_string
按鍵: ESC / Q 離開, F 切換全螢幕/視窗
滑鼠: 點右上角「離開」按鈕 (視窗沒有鍵盤焦點、按 ESC 無反應時也能離開)
"""
```

</details>

<details><summary>工具：Edit — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
file_path: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py

--- old_string
        finally:
            pipeline.set_state(Gst.State.NULL)  # 一定要釋放, 否則 Argus 可能卡住攝影機
            pipeline.get_state(3 * Gst.SECOND)
            self.pipeline = None

+++ new_string
        finally:
            t_rel = time.time()
            pipeline.set_state(Gst.State.NULL)  # 一定要釋放, 否則 Argus 可能卡住攝影機
            ret = pipeline.get_state(3 * Gst.SECOND)[0]
            self.pipeline = None
            log.info("%s: pipeline released in %.2fs (%s)", self.device, time.time() - t_rel, ret.value_nick)
```

</details>

<details><summary>工具：Edit — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
file_path: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py

--- old_string
    if t - started < 6:
        hint = ("ESC / Q 離開    F 切換全螢幕", "ESC / Q: quit    F: toggle fullscreen")
        size = max(12, h // 45)
        text.draw(canvas, hint, w - text.width(hint, size) - 16, h - size * 2, size, (220, 220, 220))

+++ new_string
    if t - started < 6:
        hint = ("ESC / Q 或點右上角「離開」    F 切換全螢幕",
                "ESC / Q or click EXIT (top-right)    F: toggle fullscreen")
        size = max(12, h // 45)
        text.draw(canvas, hint, w - text.width(hint, size) - 16, h - size * 2, size, (220, 220, 220))


def exit_button_rect(w, h):
    """右上角「離開」按鈕位置 (x0, y0, x1, y1), 以合成畫面座標表示."""
    bw, bh = max(130, w // 9), max(40, h // 16)
    m = max(8, h // 90)
    return w - bw - m, m, w - m, m + bh


def in_rect(rect, x, y):
    x0, y0, x1, y1 = rect
    return x0 <= x < x1 and y0 <= y < y1


def draw_exit_button(canvas, text, rect, hover):
    x0, y0, x1, y1 = rect
    cv2.rectangle(canvas, (x0, y0), (x1, y1), (60, 60, 235) if hover else (40, 40, 180), -1)
    cv2.rectangle(canvas, (x0, y0), (x1, y1), WHITE, 2)
    size = max(14, (y1 - y0) // 2)
    label = text.fit(("離開 (ESC)", "EXIT (ESC)"), size, x1 - x0 - 12)
    th = text._masks(label, size)[0].shape[0]
    text.draw(canvas, label, (x0 + x1) // 2, y0 + (y1 - y0 - th) // 2, size, WHITE, "center")


def request_focus(win):
    """從桌面圖示啟動時, 視窗有時拿不到鍵盤焦點 (按 ESC 沒反應).
    若系統有 xdotool 就主動要求焦點; 沒有也沒關係, 可點畫面或「離開」按鈕."""
    xdotool = shutil.which("xdotool")
    if not xdotool:
        return

    def run():
        try:
            subprocess.run([xdotool, "search", "--name", f"^{win}$", "windowactivate"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)
        except Exception:
            pass
    threading.Thread(target=run, name="focus", daemon=True).start()
```

</details>

<details><summary>工具：Edit — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
file_path: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py

--- old_string
import re
import signal

+++ new_string
import re
import shutil
import signal
```

</details>

<details><summary>工具輸出</summary>

```
The file /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py has been updated successfully.
```

</details>

<details><summary>工具輸出</summary>

```
The file /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py has been updated successfully.
```

</details>

<details><summary>工具輸出</summary>

```
The file /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py has been updated successfully.
```

</details>

<details><summary>工具輸出</summary>

```
The file /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py has been updated successfully.
```

</details>

### Claude

Now the main loop and shutdown sequence:

<details><summary>工具：Edit — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
file_path: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py

--- old_string
    text = TextRenderer()
    win = APP_NAME
    try:
        cv2.namedWindow(win, cv2.WINDOW_NORMAL)
        if not args.windowed:
            cv2.setWindowProperty(win, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
        else:
            cv2.resizeWindow(win, rw * 2 // 3, rh * 2 // 3)
    except cv2.error as e:
        fatal("launch4camerapreview", f"無法建立視窗 (OpenCV 可能未編入 GUI 支援):\n{e}")

    workers = [CameraWorker(i, d, args, cw, ch) for i, d in enumerate(args.devices)]
    for wk in workers:
        wk.start()

    quit_flag = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: quit_flag.set())
    signal.signal(signal.SIGTERM, lambda *_: quit_flag.set())

    canvas = np.zeros((rh, rw, 3), np.uint8)
    fullscreen = not args.windowed
    started = time.time()
    frames = 0
    try:
        while not quit_flag.is_set():
            t = time.time()
            compose(canvas, workers, args.devices, text, t, started)
            cv2.imshow(win, canvas)
            frames += 1
            key = cv2.waitKey(10) & 0xFF
            if key in (27, ord("q"), ord("Q")):
                break

+++ new_string
    text = TextRenderer()
    win = APP_NAME
    quit_flag = threading.Event()
    btn = exit_button_rect(rw, rh)
    mouse = {"pos": (-1, -1)}

    def on_mouse(event, x, y, flags, param):
        mouse["pos"] = (x, y)
        if event == cv2.EVENT_LBUTTONDOWN and in_rect(btn, x, y):
            log.info("quit: exit button clicked")
            quit_flag.set()

    try:
        cv2.namedWindow(win, cv2.WINDOW_NORMAL)
        if not args.windowed:
            cv2.setWindowProperty(win, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
        else:
            cv2.resizeWindow(win, rw * 2 // 3, rh * 2 // 3)
        cv2.setMouseCallback(win, on_mouse)
    except cv2.error as e:
        fatal("launch4camerapreview", f"無法建立視窗 (OpenCV 可能未編入 GUI 支援):\n{e}")

    workers = [CameraWorker(i, d, args, cw, ch) for i, d in enumerate(args.devices)]
    for wk in workers:
        wk.start()

    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, lambda signum, _f: (log.info("quit: signal %d", signum), quit_flag.set()))

    canvas = np.zeros((rh, rw, 3), np.uint8)
    fullscreen = not args.windowed
    started = time.time()
    frames = 0
    try:
        while not quit_flag.is_set():
            t = time.time()
            compose(canvas, workers, args.devices, text, t, started)
            draw_exit_button(canvas, text, btn, in_rect(btn, *mouse["pos"]))
            cv2.imshow(win, canvas)
            frames += 1
            if frames == 3:
                request_focus(win)
            raw = cv2.waitKey(10)
            if raw != -1:
                log.info("key pressed: code=%d", raw)  # 診斷用: 確認按鍵是否有送到視窗
            key = raw & 0xFF
            if key in (27, ord("q"), ord("Q")):
                log.info("quit: key %d", key)
                break
```

</details>

<details><summary>工具：Edit — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
file_path: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py

--- old_string
            if frames > 5 and (cv2.getWindowProperty(win, cv2.WND_PROP_AUTOSIZE) < 0 or
                               cv2.getWindowProperty(win, cv2.WND_PROP_VISIBLE) == 0):
                break
    finally:
        log.info("shutting down")
        for wk in workers:
            wk.stop()
        for wk in workers:
            wk.join(timeout=5)
        cv2.destroyAllWindows()

+++ new_string
            if frames > 5 and (cv2.getWindowProperty(win, cv2.WND_PROP_AUTOSIZE) < 0 or
                               cv2.getWindowProperty(win, cv2.WND_PROP_VISIBLE) == 0):
                log.info("quit: window closed")
                break
    finally:
        log.info("shutting down")
        # 1. 先通知所有攝影機執行緒停止 (各自在背景並行釋放 pipeline)
        for wk in workers:
            wk.stop()
        # 2. 立刻關閉視窗, 讓使用者馬上看到程式已退出; 需處理幾次事件視窗才會真的消失
        try:
            cv2.destroyAllWindows()
            for _ in range(5):
                cv2.waitKey(1)
        except cv2.error:
            pass
        # 3. 等待攝影機釋放 (全部共用 5 秒期限, 而不是每支各等 5 秒)
        deadline = time.time() + 5
        for wk in workers:
            wk.join(timeout=max(0.1, deadline - time.time()))
        alive = [wk.device for wk in workers if wk.is_alive()]
        if alive:
            log.warning("not released within 5s: %s (process exit will close the devices)", ", ".join(alive))
        else:
            log.info("all cameras released, exit")
```

</details>

<details><summary>工具輸出</summary>

```
The file /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py has been updated successfully.
```

</details>

<details><summary>工具輸出</summary>

```
The file /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py has been updated successfully.
```

</details>

<details><summary>工具：Edit — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/install.sh</summary>

```
file_path: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/install.sh

--- old_string
StartupNotify=false

+++ new_string
StartupNotify=true
```

</details>

<details><summary>工具：Bash — Test ESC, EXIT button click, and SIGTERM exit paths</summary>

```
cd /tmp/claude-1000/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/9450c959-9386-48c3-a66a-2e6eb631932b/scratchpad && python3 -m py_compile /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py && bash -n /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/install.sh && echo COMPILE_OK
for m in focus click_exit sigterm; do echo "===== $m"; timeout 60 python3 esc_test.py $m; done
echo "===== leftover processes:"; ps -eo pid,args | grep -E 'launch4camera|xdotool' | grep -v grep || echo none
```

</details>

<details><summary>工具輸出</summary>

```
The file /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/install.sh has been updated successfully. (file state is current in your context — no need to Read it back)
```

</details>

<details><summary>工具輸出</summary>

```
COMPILE_OK
===== focus
app window=10485763 focused window=10485763 app_has_focus=True
EXITED rc=0 after 0.09s
2026-11-18 17:32:34,008 INFO [MainThread] key pressed: code=27
2026-11-18 17:32:34,008 INFO [MainThread] quit: key 27
2026-11-18 17:32:34,008 INFO [MainThread] shutting down
2026-11-18 17:32:34,035 INFO [cam1] /dev/video1: pipeline released in 0.00s (success)
2026-11-18 17:32:34,035 INFO [cam0] /dev/video0: pipeline released in 0.00s (success)
2026-11-18 17:32:34,036 INFO [cam2] /dev/video2: pipeline released in 0.00s (success)
2026-11-18 17:32:34,036 INFO [cam3] /dev/video3: pipeline released in 0.00s (success)
2026-11-18 17:32:34,036 INFO [MainThread] all cameras released, exit
===== click_exit
app window=10485763 focused window=10485763 app_has_focus=True
EXITED rc=0 after 0.12s
2026-11-18 17:32:37,631 INFO [MainThread] quit: exit button clicked
2026-11-18 17:32:37,631 INFO [MainThread] shutting down
2026-11-18 17:32:37,646 INFO [cam0] /dev/video0: pipeline released in 0.00s (success)
2026-11-18 17:32:37,647 INFO [cam1] /dev/video1: pipeline released in 0.00s (success)
2026-11-18 17:32:37,647 INFO [cam2] /dev/video2: pipeline released in 0.00s (success)
2026-11-18 17:32:37,647 INFO [cam3] /dev/video3: pipeline released in 0.00s (success)
2026-11-18 17:32:37,648 INFO [MainThread] all cameras released, exit
===== sigterm
app window=10485763 focused window=10485763 app_has_focus=True
EXITED rc=0 after 0.06s
2026-11-18 17:32:41,363 INFO [MainThread] quit: signal 15
2026-11-18 17:32:41,363 INFO [MainThread] shutting down
2026-11-18 17:32:41,391 INFO [cam0] /dev/video0: pipeline released in 0.00s (success)
2026-11-18 17:32:41,391 INFO [cam3] /dev/video3: pipeline released in 0.00s (success)
2026-11-18 17:32:41,391 INFO [cam1] /dev/video1: pipeline released in 0.00s (success)
2026-11-18 17:32:41,392 INFO [cam2] /dev/video2: pipeline released in 0.00s (success)
2026-11-18 17:32:41,392 INFO [MainThread] all cameras released, exit
===== leftover processes:
none
Shell cwd was reset to /media/jetsonorinnanohome/task-demo-chat/camera4previewinone
```

</details>

### Claude

I'm also testing the "window has no focus" case: open another window to take focus, press ESC (should do nothing), then click the EXIT button:

<details><summary>工具：Bash — Test exit when the app window lacks keyboard focus</summary>

```
cd /tmp/claude-1000/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/9450c959-9386-48c3-a66a-2e6eb631932b/scratchpad && cat > nofocus_test.py <<'EOF'
import os, subprocess, sys, time
os.environ["GDK_BACKEND"] = "x11"
APP = "/media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py"
p = subprocess.Popen([sys.executable, APP, "--test-pattern"], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
time.sleep(5)
tk = subprocess.Popen([sys.executable, "-c", "import tkinter as t; r=t.Tk(); r.title('stealer'); r.geometry('200x100+50+300'); r.mainloop()"])
time.sleep(2)
sw = subprocess.run(["xdotool", "search", "--name", "^stealer$"], capture_output=True, text=True).stdout.split()[-1]
subprocess.run(["xdotool", "windowactivate", "--sync", sw])
app = subprocess.run(["xdotool", "search", "--name", "^launch4camerapreview$"], capture_output=True, text=True).stdout.split()[-1]
foc = subprocess.run(["xdotool", "getwindowfocus"], capture_output=True, text=True).stdout.strip()
print("app has focus:", foc == app)
subprocess.run(["xdotool", "key", "Escape"]); time.sleep(2)
print("after ESC without focus, app running:", p.poll() is None)
g = subprocess.run(["xdotool", "getdisplaygeometry"], capture_output=True, text=True).stdout.split()
t0 = time.time()
subprocess.run(["xdotool", "mousemove", str(int(g[0]) - 40), "30", "click", "1"])
try:
    p.wait(timeout=10); print(f"after clicking EXIT: exited rc={p.returncode} in {time.time()-t0:.2f}s")
except subprocess.TimeoutExpired:
    print("still running!"); p.kill()
tk.kill()
print("\n".join(l for l in p.stderr.read().splitlines() if "quit" in l or "released" in l))
EOF
timeout 60 python3 nofocus_test.py; ps -eo pid,args | grep -E 'launch4camera|stealer' | grep -v grep || echo "no leftover processes"
```

</details>

<details><summary>工具輸出</summary>

```
app has focus: False
after ESC without focus, app running: True
after clicking EXIT: exited rc=0 in 0.10s
2026-11-18 17:33:01,561 INFO [MainThread] quit: exit button clicked
2026-11-18 17:33:01,597 INFO [cam1] /dev/video1: pipeline released in 0.00s (success)
2026-11-18 17:33:01,598 INFO [cam2] /dev/video2: pipeline released in 0.00s (success)
2026-11-18 17:33:01,598 INFO [cam0] /dev/video0: pipeline released in 0.00s (success)
2026-11-18 17:33:01,599 INFO [cam3] /dev/video3: pipeline released in 0.00s (success)
2026-11-18 17:33:01,599 INFO [MainThread] all cameras released, exit
no leftover processes
Shell cwd was reset to /media/jetsonorinnanohome/task-demo-chat/camera4previewinone
```

</details>

### Claude

ESC 原本就能退出，Q 也可以。程式裡沒有設定「4」這個按鍵，按 4 不會退出。

ESC 沒反應，應該是因為**預覽視窗沒有拿到鍵盤焦點**，按鍵送到別的地方去了。我在開發機上重現了這個情況：視窗有焦點時，按 ESC 0.1 秒內就退出；故意讓另一個視窗搶走焦點後，按 ESC 就完全沒反應。從桌面圖示啟動時，桌面環境有時不會把焦點交給新開的全螢幕視窗，所以您在 Jetson 上才會遇到。

## 這次的修改

新增的內容：
- **右上角加了常駐的紅色「離開 (ESC)」按鈕**，點一下就退出，不需要鍵盤焦點。底部的操作提示也改成「ESC / Q 或點右上角「離開」」。
- **啟動後會主動要求鍵盤焦點**，但只在系統有裝 `xdotool` 時才有作用；Jetson 預設通常沒裝，所以主要還是靠上面的按鈕。
- **`install.sh` 產生的捷徑改成 `StartupNotify=true`**，讓桌面在啟動時把焦點交給視窗，提高 ESC 直接可用的機會。這一項我沒有辦法在開發機上驗證，請以 Jetson 上的實測為準。
- **記錄檔會寫下每次按鍵的代碼**，以及退出原因（按鍵、按鈕、關閉視窗或系統訊號）。如果 ESC 還是沒反應，看記錄檔有沒有 `key pressed` 就能知道按鍵有沒有送到視窗。
- 關機或登出時（SIGHUP）也會正常釋放攝影機。

退出流程的改善：
- **先關視窗，再在背景釋放攝影機。** 原本是 4 支攝影機都釋放完才關視窗，這段時間畫面會停住，看起來像沒反應。
- **等待時間改成共用 5 秒。** 原本是每支各等最多 5 秒，最壞要 20 秒；現在 4 支一起等，最多 5 秒。
- 每支攝影機釋放完都會記錄耗時，全部完成時記錄 `all cameras released`；超過 5 秒還沒釋放完的會被列出來。

## 被移除或改寫的程式碼（請特別留意）

| 位置 | 原本 | 改成 |
|---|---|---|
| 主迴圈 | `key = cv2.waitKey(10) & 0xFF` | 先取得原始按鍵代碼並寫入記錄，再做 `& 0xFF`，判斷方式不變 |
| 退出流程 | `for wk in workers: wk.join(timeout=5)` | **移除**，改成 4 支共用 5 秒期限 |
| 退出流程 | `cv2.destroyAllWindows()` 放在最後 | 移到前面，並多處理幾次視窗事件，讓視窗確實消失 |
| 攝影機執行緒 | `pipeline.get_state(3 * Gst.SECOND)` | 保留同一個呼叫，另外記錄結果和耗時 |
| 訊號處理 | 分別寫的 SIGINT、SIGTERM 兩行 | 改成一個迴圈，並多加 SIGHUP |
| `quit_flag` | 在攝影機啟動之後才建立 | 移到建立視窗之前（滑鼠按鈕要用到） |
| `install.sh` | `StartupNotify=false` | `StartupNotify=true` |

除了上表，沒有刪除其他程式碼。`CameraTool.desktop` 和 `msi_camera_tool.py` 都沒有動到，這次的修改也不會影響它們。

## 已經驗證的項目（開發機，用測試圖樣代替攝影機）

| 情境 | 結果 |
|---|---|
| 視窗有焦點，按 ESC | 0.09 秒退出，4 支全部釋放 |
| 點「離開」按鈕 | 0.12 秒退出，4 支全部釋放 |
| 視窗被搶走焦點，按 ESC | 不會退出（重現了您遇到的情況） |
| 同上，改點「離開」按鈕 | 0.10 秒退出，4 支全部釋放 |
| 系統送出 SIGTERM | 0.06 秒退出，4 支全部釋放 |

每次測試後都沒有殘留的程序。

## 請在 Jetson 上確認

1. 重新安裝，讓捷徑套用新設定。建議先試跑，確認 CameraTool 那一段全部是 ✔：
   ```bash
   ./install.sh --dry-run && ./install.sh
   ```
2. 從桌面圖示啟動，試試按 ESC 和點「離開」按鈕。
3. 退出後確認攝影機已經釋放。下面的指令應該沒有任何輸出，而且記錄檔最後一行應該是 `all cameras released, exit`：
   ```bash
   fuser -v /dev/video0 /dev/video1 /dev/video2 /dev/video3
   tail -n 8 ~/.cache/launch4camerapreview/launch4camerapreview.log
   ```
4. 接著打開 CameraTool，確認它還能正常使用攝影機。

如果 ESC 還是沒反應，請把記錄檔傳給我，我可以從裡面判斷按鍵有沒有送到視窗。

---

## 對話 9

**整理要加入 git 的檔案 (只說明)**

### 使用者

我要 git 專案

請整理一下哪些檔案需要加入 git

請先跟我說明就好

先不要實際跑 git

<details><summary>工具：Bash — List project files including hidden and generated ones</summary>

```
ls -laR; ls -la .. | head -30
```

</details>

<details><summary>工具輸出</summary>

```
.:
total 84
drwxr-xr-x 1 ting ting  4096 Nov 18 17:32 .
drwx------ 1 ting ting  4096 Nov 18 16:06 ..
drwxr-xr-x 1 ting ting  4096 Nov 18 17:32 __pycache__
-rwxr-xr-x 1 ting ting 13976 Nov 18 17:32 install.sh
-rwxrwxr-x 1 ting ting   526 Nov 18 17:46 launch4camerapreview.desktop
-rw-rw-r-- 1 ting ting  7792 Nov 18 17:46 launch4camerapreview.png
-rwxr-xr-x 1 ting ting 44714 Nov 18 17:32 launch4camerapreview.py

./__pycache__:
total 48
drwxr-xr-x 1 ting ting  4096 Nov 18 17:32 .
drwxr-xr-x 1 ting ting  4096 Nov 18 17:32 ..
-rw-r--r-- 1 ting ting 40948 Nov 18 17:32 launch4camerapreview.cpython-310.pyc
total 4256
drwx------ 1 ting ting    4096 Nov 18 16:06 .
drwxr-x--- 1 ting ting    4096 Nov 18 15:14 ..
-rw-rw-r-- 1 ting ting 4248968 Nov 17 11:02 IMG_20261117_110237.jpg
-rw-rw-r-- 1 ting ting   58904 Nov 12 17:37 agy_conversation_history.md
drwxr-xr-x 1 ting ting    4096 Nov 18 17:32 camera4previewinone
lrwxrwxrwx 1 ting ting      31 Nov 18 11:23 msi-cab-demo -> msi-cab-demo-2026-11-12-f17a051
drwxrwxr-x 1 ting ting    4096 Nov 18 11:23 msi-cab-demo-2026-11-10-39e0e54
drwxrwxr-x 1 ting ting    4096 Nov 18 16:45 msi-cab-demo-2026-11-12-f17a051
-r-xr-xr-x 1 ting ting     904 Nov 18 16:04 wsl-claude-demo-launcher-keyboard-1-2-3-4.sh
-r-xr-xr-x 1 ting ting     857 Nov 18 11:33 wsl-claude-headliner-q-and-a.sh
-r-xr-xr-x 1 ting ting     849 Nov 18 11:42 wsl-claude-set-usb-audio-cm102.sh
-r-xr-xr-x 1 ting ting     854 Nov 17 16:33 wsl-claude-wrap-headliner-as-desktop.sh
-rw-rw-r-- 1 ting ting    1209 Nov 12 17:37 your_env_file.txt
```

</details>

### Claude

先不跑任何 git 指令，以下是我建議的整理方式。

## 建議的 git 專案範圍

建議**只把 `camera4previewinone/` 這個目錄**建成 git 專案。上一層的 `task-demo-chat/` 裡還有其他不相關的東西（照片、`msi-cab-demo-*`、`wsl-claude-*.sh`、`your_env_file.txt`、對話紀錄等），不應該一起放進來。

## 目前目錄裡的檔案

| 檔案 | 是否加入 | 原因 |
|---|---|---|
| `launch4camerapreview.py` | ✅ 加入 | 主程式 |
| `install.sh` | ✅ 加入 | 安裝腳本，含試跑和 CameraTool 相容性檢查 |
| `launch4camerapreview.desktop` | ❌ 不加入 | 由 `install.sh` 產生，裡面寫死了這台機器的絕對路徑（`Exec=`、`Path=`、`Icon=`），換台機器或換目錄就不能用 |
| `launch4camerapreview.png` | ❌ 不加入 | 由 `install.sh` 每次重新產生的圖示 |
| `__pycache__/` | ❌ 不加入 | Python 編譯快取，是我先前做語法檢查時產生的 |

`.desktop` 和 `.png` 是 17:46 新產生的，應該是您在 Jetson 上執行 `install.sh` 時產生的，符合預期。

## 建議另外新增的檔案

| 檔案 | 用途 |
|---|---|
| `.gitignore`（建議） | 排除上面三項，以後就不會不小心加進去 |
| `README.md`（可選） | 用途說明、安裝方式（`./install.sh --dry-run`、`./install.sh`）、操作方式（ESC/Q/「離開」按鈕/F）、記錄檔位置、「不可影響 CameraTool」的注意事項 |

`.gitignore` 的內容大致如下：

```gitignore
__pycache__/
*.pyc
# 由 install.sh 產生 (含本機絕對路徑)
launch4camerapreview.desktop
launch4camerapreview.png
```

## 不會放進這個專案的東西

- **CameraTool**（`~/Desktop/CameraTool.desktop`、`~/msi_camera_tool.py`）：它是獨立的既有工具，依照準則不會碰它，也不會納入這個專案。
- **執行記錄** `~/.cache/launch4camerapreview/`：本來就在專案目錄外面。

## 其他需要確認的事項

1. **執行權限**：`launch4camerapreview.py` 和 `install.sh` 都有執行權限（`+x`），git 會記錄下來，clone 下來的檔案也能直接執行。
2. **commit 作者**：要用什麼名稱和 email？還是沿用 Jetson 或這台機器上現有的 `git config`？
3. **遠端倉庫**：只要本機 git 就好，還是之後要推到 GitHub 或 GitLab？

您確認後，我會照這個清單建立 `.gitignore`（README 由您決定要不要），再執行 `git init` 並做第一次 commit。

---

## 對話 20

**4K 螢幕只顯示左上角：改為原生解析度全螢幕與自動挑選攝影機模式**

### 使用者

我發現一個重大 issue 
我在 4K resoulution 螢幕上
並沒有全螢幕展示
畫面只在左上角部分

請修改為能偵測目前螢幕解析度
然後自動判斷每個 camera 最佳的輸出大小與影像格式
然後做全螢幕下的四分割 camera預覽

<details><summary>工具：Read — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
{
  "file_path": "/media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py",
  "offset": 127,
  "limit": 235
}
```

</details>

<details><summary>工具輸出</summary>

```
127	
128	# --------------------------------------------------------------------------
129	# V4L2 裝置探測 (直接 ioctl, 不依賴 v4l2-ctl)
130	# --------------------------------------------------------------------------
131	def _ioc(direction, nr, size):
132	    return (direction << 30) | (size << 16) | (ord("V") << 8) | nr
133	
134	
135	VIDIOC_QUERYCAP = _ioc(2, 0, 104)
136	VIDIOC_ENUM_FMT = _ioc(3, 2, 64)
137	VIDIOC_ENUM_FRAMESIZES = _ioc(3, 74, 44)
138	VIDIOC_ENUM_FRAMEINTERVALS = _ioc(3, 75, 52)
139	BUF_TYPE_CAPTURE, BUF_TYPE_CAPTURE_MPLANE = 1, 9
140	
141	BAYER_RE = re.compile(r"^(RG|BG|GB|GR|BA|pR|pB|pG|pg)[A-Z0-9]{2}$|^(RGGB|BGGR|GBRG|GRBG|BYR2)$")
142	# V4L2 fourcc -> GStreamer format, 依偏好排序
143	YUV_FORMATS = {"UYVY": "UYVY", "YUYV": "YUY2", "VYUY": "VYUY", "YVYU": "YVYU",
144	               "NV16": "NV16", "NV12": "NV12", "GREY": "GRAY8"}
145	
146	
147	class Mode:
148	    def __init__(self, fourcc, width, height, rates):
149	        self.fourcc, self.width, self.height = fourcc, width, height
150	        self.rates = sorted(set(rates)) or [Fraction(30)]  # 可用 fps (Fraction)
151	
152	    @property
153	    def max_fps(self):
154	        return self.rates[-1]
155	
156	    def __repr__(self):
157	        return f"{self.fourcc} {self.width}x{self.height}@{float(self.max_fps):.0f}"
158	
159	
160	class ProbeResult:
161	    def __init__(self, device):
162	        self.device = device
163	        self.exists = os.path.exists(device)
164	        self.errno = None
165	        self.card = ""
166	        self.driver = ""
167	        self.modes = []  # [Mode]
168	
169	    @property
170	    def is_bayer(self):
171	        return any(BAYER_RE.match(m.fourcc) for m in self.modes)
172	
173	
174	def _fourcc_str(v):
175	    return struct.pack("<I", v).decode("ascii", "replace")
176	
177	
178	def probe_device(device):
179	    res = ProbeResult(device)
180	    if not res.exists:
181	        return res
182	    try:
183	        fd = os.open(device, os.O_RDWR | os.O_NONBLOCK)
184	    except OSError as e:
185	        res.errno = e.errno
186	        return res
187	    try:
188	        try:
189	            buf = bytearray(104)
190	            fcntl.ioctl(fd, VIDIOC_QUERYCAP, buf, True)
191	            res.driver = buf[0:16].split(b"\0")[0].decode(errors="replace")
192	            res.card = buf[16:48].split(b"\0")[0].decode(errors="replace")
193	        except OSError:
194	            pass
195	        for buf_type in (BUF_TYPE_CAPTURE, BUF_TYPE_CAPTURE_MPLANE):
196	            for fi in range(64):
197	                buf = bytearray(struct.pack("<III32sII3I", fi, buf_type, 0, b"", 0, 0, 0, 0, 0))
198	                try:
199	                    fcntl.ioctl(fd, VIDIOC_ENUM_FMT, buf, True)
200	                except OSError:
201	                    break
202	                pix = struct.unpack_from("<I", buf, 44)[0]
203	                res.modes.extend(_enum_sizes(fd, pix))
204	            if res.modes:
205	                break
206	    finally:
207	        os.close(fd)
208	    return res
209	
210	
211	def _enum_sizes(fd, pix):
212	    modes = []
213	    for si in range(64):
214	        buf = bytearray(struct.pack("<III6I2I", si, pix, 0, *([0] * 8)))
215	        try:
216	            fcntl.ioctl(fd, VIDIOC_ENUM_FRAMESIZES, buf, True)
217	        except OSError:
218	            break
219	        ftype = struct.unpack_from("<I", buf, 8)[0]
220	        u = struct.unpack_from("<6I", buf, 12)
221	        sizes = [(u[0], u[1])] if ftype == 1 else [(u[1], u[4]), (u[0], u[3])]  # stepwise: max & min
222	        for w, h in sizes:
223	            if w and h:
224	                modes.append(Mode(_fourcc_str(pix), w, h, _enum_rates(fd, pix, w, h)))
225	        if ftype != 1:
226	            break
227	    return modes
228	
229	
230	def _enum_rates(fd, pix, w, h):
231	    rates = []
232	    for ii in range(32):
233	        buf = bytearray(struct.pack("<IIIII6I2I", ii, pix, w, h, 0, *([0] * 8)))
234	        try:
235	            fcntl.ioctl(fd, VIDIOC_ENUM_FRAMEINTERVALS, buf, True)
236	        except OSError:
237	            break
238	        ftype = struct.unpack_from("<I", buf, 16)[0]
239	        u = struct.unpack_from("<6I", buf, 20)
240	        pairs = [(u[0], u[1])] if ftype == 1 else [(u[0], u[1]), (u[2], u[3])]  # stepwise: min/max interval
241	        for num, den in pairs:
242	            if num and den:
243	                rates.append(Fraction(den, num))
244	        if ftype != 1:
245	            break
246	    return rates
247	
248	
249	# --------------------------------------------------------------------------
250	# 模式挑選
251	# --------------------------------------------------------------------------
252	def nice_fps(fps):
253	    """29.9997 -> 30/1, 保留真正的分數如 30000/1001."""
254	    if abs(fps - round(fps)) < Fraction(1, 20):
255	        return Fraction(round(fps))
256	    return Fraction(fps).limit_denominator(1001)
257	
258	
259	def choose_mode(modes, cell_w, cell_h, max_fps):
260	    """挑最適合 cell_w x cell_h 格子的模式:
261	    1. fps 足夠 (>= 24 或該裝置能給的最高值)
262	    2. 解析度能完整覆蓋格子 (避免放大失真) 中面積最小者 (省頻寬/ISP 負載), 並偏好長寬比接近者
263	    3. 都無法覆蓋時, 取最大解析度
264	    """
265	    if not modes:
266	        return None
267	    eff = lambda m: min(m.max_fps, max_fps)
268	    best = max(eff(m) for m in modes)
269	    pool = [m for m in modes if eff(m) >= min(24, best)]
270	    cell_ar = cell_w / cell_h
271	    ar_pen = lambda m: abs(math.log((m.width / m.height) / cell_ar))
272	    covering = [m for m in pool if m.width >= cell_w and m.height >= cell_h]
273	    if covering:
274	        return min(covering, key=lambda m: (m.width * m.height * (1 + ar_pen(m)), -eff(m)))
275	    return max(pool, key=lambda m: (m.width * m.height, eff(m)))
276	
277	
278	def fit_size(src_w, src_h, cell_w, cell_h):
279	    s = min(cell_w / src_w, cell_h / src_h)
280	    return max(2, int(src_w * s) // 2 * 2), max(2, int(src_h * s) // 2 * 2)
281	
282	
283	def has_element(name):
284	    return Gst.ElementFactory.find(name) is not None
285	
286	
287	APPSINK = "appsink name=sink max-buffers=1 drop=true sync=false enable-last-sample=false"
288	
289	
290	def build_pipeline(index, probe, args, cell_w, cell_h):
291	    """回傳 (pipeline 字串, 說明文字). 失敗時 raise RuntimeError((zh, en))."""
292	    if args.test_pattern:
293	        ow, oh = fit_size(1280, 720, cell_w, cell_h)
294	        return (f"videotestsrc is-live=true pattern={[0, 18, 24, 1][index % 4]} ! "
295	                "video/x-raw,width=1280,height=720,framerate=30/1 ! videoconvert ! videoscale ! "
296	                f"video/x-raw,format=BGRx,width={ow},height={oh} ! {APPSINK}",
297	                f"test 1280x720@30 -> {ow}x{oh}")
298	
299	    scaler = "nvvidconv" if has_element("nvvidconv") and not args.no_nvvidconv else "videoconvert ! videoscale"
300	    backend = args.backend
301	    if backend == "auto":
302	        if probe.is_bayer or not probe.modes:
303	            backend = "argus"   # Jetson CSI Bayer 感測器 (或無法列舉時的預設)
304	        else:
305	            backend = "v4l2"
306	
307	    if backend == "argus":
308	        if not has_element("nvarguscamerasrc"):
309	            raise RuntimeError(("缺少 nvarguscamerasrc 元件",
310	                                "nvarguscamerasrc element not found"))
311	        modes = probe.modes or [Mode("RG10", 1920, 1080, [Fraction(30)])]
312	        mode = choose_mode(modes, cell_w, cell_h, args.max_fps)
313	        fps = nice_fps(min(mode.max_fps, Fraction(args.max_fps)))
314	        ow, oh = fit_size(mode.width, mode.height, cell_w, cell_h)
315	        sensor_id = args.sensor_ids[index]
316	        desc = (f"nvarguscamerasrc sensor-id={sensor_id} ! "
317	                f"video/x-raw(memory:NVMM),width={mode.width},height={mode.height},"
318	                f"framerate={fps.numerator}/{fps.denominator},format=NV12 ! "
319	                f"nvvidconv ! video/x-raw,format=BGRx,width={ow},height={oh} ! {APPSINK}")
320	        return desc, f"Argus sensor-id={sensor_id} {mode.width}x{mode.height}@{float(fps):.0f} -> {ow}x{oh}"
321	
322	    # v4l2 (YUV 輸出的 CSI 感測器 / 解串器)
323	    yuv = [m for m in probe.modes if m.fourcc in YUV_FORMATS]
324	    if not yuv:
325	        fmts = ", ".join(sorted({m.fourcc for m in probe.modes})) or "?"
326	        raise RuntimeError((f"不支援的影像格式: {fmts}", f"Unsupported pixel format: {fmts}"))
327	    order = list(YUV_FORMATS)
328	    best_fmt = min({m.fourcc for m in yuv}, key=order.index)
329	    mode = choose_mode([m for m in yuv if m.fourcc == best_fmt], cell_w, cell_h, args.max_fps)
330	    ok_rates = [r for r in mode.rates if r <= args.max_fps]
331	    fps = max(ok_rates) if ok_rates else min(mode.rates)
332	    ow, oh = fit_size(mode.width, mode.height, cell_w, cell_h)
333	    desc = (f"v4l2src device={probe.device} ! "
334	            f"video/x-raw,format={YUV_FORMATS[best_fmt]},width={mode.width},height={mode.height},"
335	            f"framerate={fps.numerator}/{fps.denominator} ! "
336	            f"{scaler} ! video/x-raw,format=BGRx,width={ow},height={oh} ! {APPSINK}")
337	    return desc, f"V4L2 {best_fmt} {mode.width}x{mode.height}@{float(fps):.0f} -> {ow}x{oh}"
338	
339	
340	# --------------------------------------------------------------------------
341	# 攝影機工作執行緒
342	# --------------------------------------------------------------------------
343	def explain_gst_error(text):
344	    t = text.lower()
345	    if "no element" in t:
346	        return (("缺少 GStreamer 元件", "Missing GStreamer element"),
347	                ("請確認已安裝 JetPack 多媒體套件 (nvidia-l4t-gstreamer)",
348	                 "Install JetPack multimedia (nvidia-l4t-gstreamer)"))
349	    if "busy" in t:
350	        return (("攝影機被其他程式佔用", "Camera is busy"),
351	                ("請關閉其他正在使用攝影機的程式", "Close other apps using the camera"))
352	    if any(k in t for k in ("capturesession", "no cameras available", "argus", "nvargus", "timeout")):
353	        return (("Argus 無法開啟攝影機", "Argus failed to open camera"),
354	                ("檢查排線, 或執行 sudo systemctl restart nvargus-daemon",
355	                 "Check cable or: sudo systemctl restart nvargus-daemon"))
356	    if "not-negotiated" in t or "negotiat" in t or "caps" in t:
357	        return (("影像格式協商失敗", "Format negotiation failed"),
358	                ("感測器不支援所選的模式", "Sensor does not support selected mode"))
359	    return (("攝影機預覽失敗", "Camera preview failed"),
360	            ("請檢查攝影機連接與驅動", "Check camera connection and driver"))
361	
```

</details>

<details><summary>工具：Bash — Locate code touching render size and cell size</summary>

```
grep -n "render_size\|max_render_width\|max-render-width\|cell_w, cell_h\|self.cell_w\|cw, ch\|rw, rh\|cell\[:\] = 0\|stop_event.is_set\|self.attempt += 1" launch4camerapreview.py
```

</details>

<details><summary>工具輸出</summary>

```
259:def choose_mode(modes, cell_w, cell_h, max_fps):
278:def fit_size(src_w, src_h, cell_w, cell_h):
290:def build_pipeline(index, probe, args, cell_w, cell_h):
293:        ow, oh = fit_size(1280, 720, cell_w, cell_h)
312:        mode = choose_mode(modes, cell_w, cell_h, args.max_fps)
314:        ow, oh = fit_size(mode.width, mode.height, cell_w, cell_h)
329:    mode = choose_mode([m for m in yuv if m.fourcc == best_fmt], cell_w, cell_h, args.max_fps)
332:    ow, oh = fit_size(mode.width, mode.height, cell_w, cell_h)
367:    def __init__(self, index, device, args, cell_w, cell_h):
370:        self.cell_w, self.cell_h = cell_w, cell_h
409:        while not self.stop_event.is_set():
410:            self.attempt += 1
446:            desc, mode_desc = build_pipeline(self.index, probe, args, self.cell_w, self.cell_h)
472:            while not self.stop_event.is_set():
714:            nw, nh = fit_size(fw, fh, cw, ch)
764:    cw, ch = w // 2, h // 2
769:        cell[:] = 0
861:def render_size(sw, sh, max_w):
879:    ap.add_argument("--max-render-width", type=int, default=1920,
897:    rw, rh = render_size(sw, sh, args.max_render_width)
898:    cw, ch = rw // 2, rh // 2
899:    log.info("screen %dx%d (%s), render %dx%d, cell %dx%d", sw, sh, src, rw, rh, cw, ch)
912:                desc, md = build_pipeline(i, p, args, cw, ch)
926:    btn = exit_button_rect(rw, rh)
945:    workers = [CameraWorker(i, d, args, cw, ch) for i, d in enumerate(args.devices)]
```

</details>

<details><summary>工具：Edit — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
file_path: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py

--- old_string
        self.lock = threading.Lock()
        self.stop_event = threading.Event()

+++ new_string
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.restart_event = threading.Event()  # 格子大小改變 -> 以新大小重建 pipeline
```

</details>

<details><summary>工具：Edit — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
file_path: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py

--- old_string
    def stop(self):
        self.stop_event.set()

+++ new_string
    def stop(self):
        self.stop_event.set()

    def set_cell(self, cell_w, cell_h):
        """顯示區域改變時呼叫: 依新格子大小重新挑選感測器模式與輸出大小."""
        with self.lock:
            if (cell_w, cell_h) == (self.cell_w, self.cell_h):
                return
            self.cell_w, self.cell_h = cell_w, cell_h
        self.restart_event.set()
```

</details>

<details><summary>工具：Edit — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
file_path: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py

--- old_string
        while not self.stop_event.is_set():
            self.attempt += 1

+++ new_string
        while not self.stop_event.is_set():
            if self.restart_event.is_set():  # 格子大小改變造成的重建, 不算重試
                self.restart_event.clear()
                self.attempt = 0
            self.attempt += 1
```

</details>

<details><summary>工具：Edit — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
file_path: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py

--- old_string
            desc, mode_desc = build_pipeline(self.index, probe, args, self.cell_w, self.cell_h)

+++ new_string
            with self.lock:
                cell_w, cell_h = self.cell_w, self.cell_h
            desc, mode_desc = build_pipeline(self.index, probe, args, cell_w, cell_h)
```

</details>

<details><summary>工具：Edit — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
file_path: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py

--- old_string
            while not self.stop_event.is_set():
                sample = sink.emit("try-pull-sample", Gst.SECOND // 5)

+++ new_string
            while not self.stop_event.is_set():
                if self.restart_event.is_set():
                    log.info("%s: display size changed, rebuilding pipeline", self.device)
                    return
                sample = sink.emit("try-pull-sample", Gst.SECOND // 5)
```

</details>

<details><summary>工具輸出</summary>

```
The file /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py has been updated successfully.
```

</details>

<details><summary>工具輸出</summary>

```
The file /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py has been updated successfully.
```

</details>

<details><summary>工具輸出</summary>

```
The file /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py has been updated successfully.
```

</details>

<details><summary>工具輸出</summary>

```
The file /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py has been updated successfully.
```

</details>

<details><summary>工具輸出</summary>

```
The file /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py has been updated successfully.
```

</details>

### Claude

Next, I'm updating the frame composition (clear a cell only when the frame doesn't fill it, which saves CPU at 4K) and the render-size function:

<details><summary>工具：Edit — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
file_path: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py

--- old_string
            frame = cv2.resize(frame, (nw, nh), interpolation=cv2.INTER_AREA)
            fh, fw = nh, nw
        x, y = (cw - fw) // 2, (ch - fh) // 2

+++ new_string
            frame = cv2.resize(frame, (nw, nh), interpolation=cv2.INTER_AREA)
            fh, fw = nh, nw
        if (fw, fh) != (cw, ch):  # 影像沒填滿格子才需清黑邊 (4K 時省下大量 CPU)
            cell[:] = 0
        x, y = (cw - fw) // 2, (ch - fh) // 2
```

</details>

<details><summary>工具：Edit — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
file_path: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py

--- old_string
        cell = canvas[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw]
        cell[:] = 0
        draw_cell(

+++ new_string
        cell = canvas[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw]
        draw_cell(
```

</details>

<details><summary>工具：Edit — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
file_path: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py

--- old_string
def render_size(sw, sh, max_w):
    """超過 max_w (例如 4K) 時降低合成解析度, 由視窗放大顯示, 以免 CPU 負擔過重."""
    if sw > max_w:
        sh, sw = int(sh * max_w / sw), max_w
    return sw // 4 * 4, sh // 4 * 4

+++ new_string
def render_size(dw, dh, max_w):
    """合成畫面大小. 預設與顯示區域 1:1 (dw x dh).
    不可依賴 OpenCV 視窗自動放大: 部分 OpenCV/GTK 版本全螢幕時不會放大影像, 只畫在左上角
    (4K 螢幕只顯示 1/4 的原因). 指定 --max-render-width 時以較小解析度合成以省 CPU,
    但顯示前由程式自行放大到 dw x dh, 一樣填滿全螢幕."""
    if max_w and dw > max_w:
        return max_w // 2 * 2, int(dh * max_w / dw) // 2 * 2
    return dw, dh


def window_size(win):
    """視窗實際可顯示的大小 (全螢幕時即螢幕解析度); 取不到時回傳 None."""
    try:
        _, _, w, h = cv2.getWindowImageRect(win)
        if w >= 160 and h >= 120:
            return w, h
    except (cv2.error, AttributeError):
        pass
    return None
```

</details>

<details><summary>工具：Edit — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
file_path: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py

--- old_string
    ap.add_argument("--max-render-width", type=int, default=1920,
                    help="合成畫面最大寬度, 超過時由視窗放大 (預設 1920)")

+++ new_string
    ap.add_argument("--max-render-width", type=int, default=0,
                    help="合成畫面最大寬度, 超過時以較低解析度合成再放大顯示以省 CPU (預設 0 = 不限制, 1:1 原生解析度)")
```

</details>

<details><summary>工具輸出</summary>

```
The file /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py has been updated successfully.
```

</details>

<details><summary>工具輸出</summary>

```
The file /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py has been updated successfully.
```

</details>

<details><summary>工具輸出</summary>

```
The file /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py has been updated successfully.
```

</details>

<details><summary>工具輸出</summary>

```
The file /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py has been updated successfully.
```

</details>

<details><summary>工具：Read — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
{
  "file_path": "/media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py",
  "offset": 912,
  "limit": 80
}
```

</details>

<details><summary>工具輸出</summary>

```
912	                    help="合成畫面最大寬度, 超過時以較低解析度合成再放大顯示以省 CPU (預設 0 = 不限制, 1:1 原生解析度)")
913	    ap.add_argument("--windowed", action="store_true", help="以視窗模式啟動")
914	    ap.add_argument("--no-nvvidconv", action="store_true", help="v4l2 模式改用 CPU 轉換")
915	    ap.add_argument("--test-pattern", action="store_true", help="不使用攝影機, 以測試圖樣驗證畫面")
916	    ap.add_argument("--probe", action="store_true", help="只列出偵測結果與將使用的 pipeline, 不開視窗")
917	    return ap.parse_args()
918	
919	
920	def main():
921	    args = parse_args()
922	    # 先取得單一實例鎖, 再開記錄檔 (避免第二個實例清空正在執行中的記錄)
923	    lock = None if args.probe else single_instance_lock()  # noqa: F841 保持鎖定直到結束
924	    setup_logging()
925	    log.info("start: %s", " ".join(sys.argv))
926	    load_dependencies()
927	
928	    sw, sh, src = detect_screen()
929	    rw, rh = render_size(sw, sh, args.max_render_width)
930	    cw, ch = rw // 2, rh // 2
931	    log.info("screen %dx%d (%s), render %dx%d, cell %dx%d", sw, sh, src, rw, rh, cw, ch)
932	
933	    if args.probe:
934	        print(f"桌面解析度 {sw}x{sh} ({src}), 每格 {cw}x{ch}")
935	        for i, dev in enumerate(args.devices):
936	            p = probe_device(dev)
937	            print(f"\n[{i}] {dev}  exists={p.exists} errno={p.errno} card={p.card!r} bayer={p.is_bayer}")
938	            if not p.exists:
939	                print("    -> 裝置不存在 (偵測不到攝影機)")
940	                continue
941	            for m in p.modes:
942	                print(f"      {m.fourcc} {m.width}x{m.height} fps={[float(r) for r in m.rates]}")
943	            try:
944	                desc, md = build_pipeline(i, p, args, cw, ch)
945	                print(f"    -> {md}\n    gst-launch-1.0 {desc.replace(APPSINK, 'fakesink')}")
946	            except RuntimeError as e:
947	                print(f"    -> 無法建立: {e.args[0][0]}")
948	        return
949	
950	    if not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
951	        fatal("launch4camerapreview", "找不到桌面顯示 (DISPLAY 未設定), 請在桌面環境中執行。")
952	    if not has_element("appsink"):
953	        fatal("launch4camerapreview", "GStreamer 缺少 appsink 元件, 請安裝 gstreamer1.0-plugins-base。")
954	
955	    text = TextRenderer()
956	    win = APP_NAME
957	    quit_flag = threading.Event()
958	    btn = exit_button_rect(rw, rh)
959	    mouse = {"pos": (-1, -1)}
960	
961	    def on_mouse(event, x, y, flags, param):
962	        mouse["pos"] = (x, y)
963	        if event == cv2.EVENT_LBUTTONDOWN and in_rect(btn, x, y):
964	            log.info("quit: exit button clicked")
965	            quit_flag.set()
966	
967	    try:
968	        cv2.namedWindow(win, cv2.WINDOW_NORMAL)
969	        if not args.windowed:
970	            cv2.setWindowProperty(win, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
971	        else:
972	            cv2.resizeWindow(win, rw * 2 // 3, rh * 2 // 3)
973	        cv2.setMouseCallback(win, on_mouse)
974	    except cv2.error as e:
975	        fatal("launch4camerapreview", f"無法建立視窗 (OpenCV 可能未編入 GUI 支援):\n{e}")
976	
977	    workers = [CameraWorker(i, d, args, cw, ch) for i, d in enumerate(args.devices)]
978	    for wk in workers:
979	        wk.start()
980	
981	    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
982	        signal.signal(sig, lambda signum, _f: (log.info("quit: signal %d", signum), quit_flag.set()))
983	
984	    canvas = np.zeros((rh, rw, 3), np.uint8)
985	    fullscreen = not args.windowed
986	    started = time.time()
987	    frames = 0
988	    try:
989	        while not quit_flag.is_set():
990	            t = time.time()
991	            compose(canvas, workers, args.devices, text, t, started)
```

</details>

<details><summary>工具：Read — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
{
  "file_path": "/media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py",
  "offset": 991,
  "limit": 25
}
```

</details>

<details><summary>工具輸出</summary>

```
991	            compose(canvas, workers, args.devices, text, t, started)
992	            draw_exit_button(canvas, text, btn, in_rect(btn, *mouse["pos"]))
993	            cv2.imshow(win, canvas)
994	            frames += 1
995	            if frames == 3:
996	                request_focus(win)
997	            raw = cv2.waitKey(10)
998	            if raw != -1:
999	                log.info("key pressed: code=%d", raw)  # 診斷用: 確認按鍵是否有送到視窗
1000	            key = raw & 0xFF
1001	            if key in (27, ord("q"), ord("Q")):
1002	                log.info("quit: key %d", key)
1003	                break
1004	            if key in (ord("f"), ord("F")):
1005	                fullscreen = not fullscreen
1006	                cv2.setWindowProperty(win, cv2.WND_PROP_FULLSCREEN,
1007	                                      cv2.WINDOW_FULLSCREEN if fullscreen else cv2.WINDOW_NORMAL)
1008	            # 使用者按了視窗的 X: 視窗被銷毀後屬性回傳 -1
1009	            # (部分 GTK 版 OpenCV 的 WND_PROP_VISIBLE 永遠回傳 -1, 故以 AUTOSIZE 判斷)
1010	            if frames > 5 and (cv2.getWindowProperty(win, cv2.WND_PROP_AUTOSIZE) < 0 or
1011	                               cv2.getWindowProperty(win, cv2.WND_PROP_VISIBLE) == 0):
1012	                log.info("quit: window closed")
1013	                break
1014	    finally:
1015	        log.info("shutting down")
```

</details>

<details><summary>工具：Edit — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
file_path: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py

--- old_string
    log.info("start: %s", " ".join(sys.argv))
    load_dependencies()

    sw, sh, src = detect_screen()
    rw, rh = render_size(sw, sh, args.max_render_width)
    cw, ch = rw // 2, rh // 2
    log.info("screen %dx%d (%s), render %dx%d, cell %dx%d", sw, sh, src, rw, rh, cw, ch)

    if args.probe:
        print(f"桌面解析度 {sw}x{sh} ({src}), 每格 {cw}x{ch}")

+++ new_string
    log.info("start: %s", " ".join(sys.argv))
    # HiDPI (例如 4K 螢幕開了 200% 縮放): 強制 GTK/Qt 以實體像素繪圖, 讓合成畫面與螢幕像素 1:1
    os.environ["GDK_SCALE"] = "1"
    os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "0"
    os.environ["QT_SCALE_FACTOR"] = "1"
    load_dependencies()

    sw, sh, src = detect_screen()
    fullscreen = not args.windowed
    disp_w, disp_h = (sw, sh) if fullscreen else (sw * 2 // 3, sh * 2 // 3)  # 視窗實際顯示大小
    rw, rh = render_size(disp_w, disp_h, args.max_render_width)               # 合成畫面大小
    cw, ch = rw // 2, rh // 2                                                 # 每格大小
    log.info("screen %dx%d (%s), display %dx%d, render %dx%d, cell %dx%d",
             sw, sh, src, disp_w, disp_h, rw, rh, cw, ch)

    if args.probe:
        print(f"螢幕解析度 {sw}x{sh} ({src}), 合成畫面 {rw}x{rh}, 每格 {cw}x{ch}")
```

</details>

<details><summary>工具：Edit — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
file_path: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py

--- old_string
    quit_flag = threading.Event()
    btn = exit_button_rect(rw, rh)
    mouse = {"pos": (-1, -1)}

    def on_mouse(event, x, y, flags, param):
        mouse["pos"] = (x, y)
        if event == cv2.EVENT_LBUTTONDOWN and in_rect(btn, x, y):
            log.info("quit: exit button clicked")
            quit_flag.set()

    try:
        cv2.namedWindow(win, cv2.WINDOW_NORMAL)
        if not args.windowed:
            cv2.setWindowProperty(win, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
        else:
            cv2.resizeWindow(win, rw * 2 // 3, rh * 2 // 3)
        cv2.setMouseCallback(win, on_mouse)

+++ new_string
    quit_flag = threading.Event()
    # btn: 「離開」按鈕 (合成畫面座標); sx/sy: 顯示座標 -> 合成畫面座標 (有 --max-render-width 時 != 1)
    view = dict(btn=exit_button_rect(rw, rh), sx=rw / disp_w, sy=rh / disp_h)
    mouse = {"pos": (-1, -1)}

    def on_mouse(event, x, y, flags, param):
        x, y = int(x * view["sx"]), int(y * view["sy"])
        mouse["pos"] = (x, y)
        if event == cv2.EVENT_LBUTTONDOWN and in_rect(view["btn"], x, y):
            log.info("quit: exit button clicked")
            quit_flag.set()

    try:
        cv2.namedWindow(win, cv2.WINDOW_NORMAL)
        if fullscreen:
            cv2.setWindowProperty(win, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
        else:
            cv2.resizeWindow(win, disp_w, disp_h)
        cv2.setMouseCallback(win, on_mouse)
```

</details>

<details><summary>工具：Edit — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
file_path: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py

--- old_string
    canvas = np.zeros((rh, rw, 3), np.uint8)
    fullscreen = not args.windowed
    started = time.time()
    frames = 0
    try:
        while not quit_flag.is_set():
            t = time.time()
            compose(canvas, workers, args.devices, text, t, started)
            draw_exit_button(canvas, text, btn, in_rect(btn, *mouse["pos"]))
            cv2.imshow(win, canvas)

+++ new_string
    canvas = np.zeros((rh, rw, 3), np.uint8)
    started = time.time()
    frames = 0
    pending, next_check = None, started + 0.5
    try:
        while not quit_flag.is_set():
            t = time.time()
            # 每 0.5 秒確認視窗實際大小 (全螢幕生效、F 切換、換螢幕);
            # 新大小穩定 1 秒後才套用, 並通知各攝影機依新格子大小重選模式
            if t >= next_check:
                next_check = t + 0.5
                ws = window_size(win)
                if ws and (abs(ws[0] - disp_w) > 8 or abs(ws[1] - disp_h) > 8):
                    if pending and pending[0] == ws and t - pending[1] >= 1.0:
                        disp_w, disp_h = ws
                        rw, rh = render_size(disp_w, disp_h, args.max_render_width)
                        cw, ch = rw // 2, rh // 2
                        canvas = np.zeros((rh, rw, 3), np.uint8)
                        view.update(btn=exit_button_rect(rw, rh), sx=rw / disp_w, sy=rh / disp_h)
                        log.info("display size changed: display %dx%d, render %dx%d, cell %dx%d",
                                 disp_w, disp_h, rw, rh, cw, ch)
                        for wk in workers:
                            wk.set_cell(cw, ch)
                        pending = None
                    elif not pending or pending[0] != ws:
                        pending = (ws, t)
                else:
                    pending = None

            compose(canvas, workers, args.devices, text, t, started)
            draw_exit_button(canvas, text, view["btn"], in_rect(view["btn"], *mouse["pos"]))
            if (rw, rh) == (disp_w, disp_h):
                cv2.imshow(win, canvas)
            else:  # --max-render-width: 自行放大到顯示大小, 不依賴視窗縮放
                cv2.imshow(win, cv2.resize(canvas, (disp_w, disp_h), interpolation=cv2.INTER_LINEAR))
```

</details>

<details><summary>工具輸出</summary>

```
The file /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py has been updated successfully.
```

</details>

<details><summary>工具輸出</summary>

```
The file /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py has been updated successfully.
```

</details>

<details><summary>工具輸出</summary>

```
The file /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py has been updated successfully.
```

</details>

<details><summary>工具：Edit — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
file_path: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py

--- old_string
* 自動抓取桌面解析度, 依每格大小自動挑選最適合的感測器模式 (解析度/fps)

+++ new_string
* 自動抓取桌面解析度, 以螢幕原生解析度 1:1 合成全螢幕畫面 (4K 亦同, 不依賴視窗放大)
* 依每格大小自動挑選最適合的感測器模式 (解析度/fps/影像格式); 視窗大小改變時自動重選
```

</details>

<details><summary>工具：Bash — Compile and check display and screenshot tools</summary>

```
python3 -m py_compile launch4camerapreview.py && echo COMPILE_OK; xrandr --current 2>/dev/null | grep -w connected; command -v import xwd convert
```

</details>

<details><summary>工具輸出</summary>

```
The file /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py has been updated successfully.
```

</details>

<details><summary>工具輸出</summary>

```
COMPILE_OK
rdp-0 connected 2560x1440+0+0 (normal left inverted right x axis y axis) 0mm x 0mm
/usr/bin/xwd
```

</details>

### Claude

這台開發機的螢幕是 2560x1440，比 1920 大，正好能重現同一種情況。我先確認 OpenCV 全螢幕時到底會不會放大較小的影像，再測新版：

<details><summary>工具：Bash — Test whether OpenCV fullscreen upscales a smaller image</summary>

```
cd /tmp/claude-1000/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/9450c959-9386-48c3-a66a-2e6eb631932b/scratchpad && cat > shot.py <<'EOF'
"""Grab the X root window via xwd and return an HxWx3 numpy BGR array."""
import struct, subprocess, numpy as np
def grab():
    d = subprocess.run(["xwd", "-root", "-silent"], capture_output=True).stdout
    f = struct.unpack(">25I", d[:100])
    hsize, w, h, bpl, ncol = f[0], f[4], f[5], f[12], f[19]
    off = hsize + ncol * 12
    a = np.frombuffer(d[off:off + bpl * h], np.uint8).reshape(h, bpl)[:, :w * 4].reshape(h, w, 4)
    return a[:, :, :3]
def coverage(img):
    h, w = img.shape[:2]
    nonblack = img.max(axis=2) > 40
    return dict(size=f"{w}x{h}",
                right_edge=round(nonblack[:, w - 20:w - 4].mean(), 2),
                bottom_edge=round(nonblack[h - 20:h - 4, :].mean(), 2),
                quadrants=[round(nonblack[r*h//2:(r+1)*h//2, c*w//2:(c+1)*w//2].mean(), 2) for r in (0, 1) for c in (0, 1)])
EOF
cat > scale_probe.py <<'EOF'
# Does this OpenCV build upscale a 1920x1080 image in a fullscreen WINDOW_NORMAL window?
import os, time, cv2, numpy as np
os.environ["GDK_BACKEND"] = "x11"
from shot import grab, coverage
img = np.full((1080, 1920, 3), 255, np.uint8)
cv2.namedWindow("probe", cv2.WINDOW_NORMAL)
cv2.setWindowProperty("probe", cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
t = time.time()
while time.time() - t < 3:
    cv2.imshow("probe", img); cv2.waitKey(30)
print("window rect:", cv2.getWindowImageRect("probe"))
s = grab(); w = s.shape[1]; h = s.shape[0]
print("old behaviour (1920x1080 image, fullscreen):", coverage(s))
print("  white at (1900,1060):", s[1060,1900].tolist(), " white at (w-10,h-10):", s[h-10,w-10].tolist())
cv2.destroyAllWindows(); cv2.waitKey(1)
EOF
GDK_BACKEND=x11 timeout 30 python3 scale_probe.py
```

</details>

<details><summary>工具輸出</summary>

```
Exit code 1
window rect: (0, 0, 2560, 1440)
Traceback (most recent call last):
  File "/tmp/claude-1000/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/9450c959-9386-48c3-a66a-2e6eb631932b/scratchpad/scale_probe.py", line 12, in <module>
    s = grab(); w = s.shape[1]; h = s.shape[0]
  File "/tmp/claude-1000/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/9450c959-9386-48c3-a66a-2e6eb631932b/scratchpad/shot.py", line 5, in grab
    f = struct.unpack(">25I", d[:100])
struct.error: unpack requires a buffer of 100 bytes
```

</details>

<details><summary>工具：Bash — Retry fullscreen scaling probe capturing the window directly</summary>

```
cd /tmp/claude-1000/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/9450c959-9386-48c3-a66a-2e6eb631932b/scratchpad && python3 - <<'EOF'
import re
s = open("shot.py").read()
s = s.replace('def grab():\n    d = subprocess.run(["xwd", "-root", "-silent"], capture_output=True).stdout',
 'def grab(name):\n    wid = subprocess.run(["xdotool", "search", "--name", f"^{name}$"], capture_output=True, text=True).stdout.split()[-1]\n    d = subprocess.run(["xwd", "-id", wid, "-silent"], capture_output=True).stdout')
open("shot.py", "w").write(s)
p = open("scale_probe.py").read().replace("s = grab()", 's = grab("probe")')
open("scale_probe.py", "w").write(p)
EOF
GDK_BACKEND=x11 timeout 30 python3 scale_probe.py
```

</details>

<details><summary>工具輸出</summary>

```
window rect: (0, 0, 2560, 1440)
old behaviour (1920x1080 image, fullscreen): {'size': '2560x1440', 'right_edge': 1.0, 'bottom_edge': 1.0, 'quadrants': [1.0, 1.0, 1.0, 1.0]}
  white at (1900,1060): [255, 255, 255]  white at (w-10,h-10): [255, 255, 255]
Shell cwd was reset to /media/jetsonorinnanohome/task-demo-chat/camera4previewinone
```

</details>

<details><summary>工具：Bash — Verify full-screen fill, render cap, and windowed-to-fullscreen resize</summary>

```
cd /tmp/claude-1000/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/9450c959-9386-48c3-a66a-2e6eb631932b/scratchpad && cat > fill_test.py <<'EOF'
import os, subprocess, sys, time
os.environ["GDK_BACKEND"] = "x11"
from shot import grab, coverage
APP = "/media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py"
args = sys.argv[1:]
p = subprocess.Popen([sys.executable, APP, "--test-pattern", *args], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
time.sleep(7)
print("args:", args or "(default fullscreen)")
print("  screen capture:", coverage(grab("launch4camerapreview")))
if "--windowed" in args:
    wid = subprocess.run(["xdotool", "search", "--name", "^launch4camerapreview$"], capture_output=True, text=True).stdout.split()[-1]
    subprocess.run(["xdotool", "windowactivate", "--sync", wid]); subprocess.run(["xdotool", "key", "f"])
    time.sleep(5)
    print("  after F -> fullscreen:", coverage(grab("launch4camerapreview")))
p.terminate(); p.wait(timeout=10)
for l in p.stderr.read().splitlines():
    if any(k in l for k in ("screen ", "display size", "rebuilding", "pipeline:", "all cameras", "Traceback", "Error")):
        print("  ", l.split(" INFO ")[-1][:170])
EOF
timeout 60 python3 fill_test.py; echo; timeout 60 python3 fill_test.py --max-render-width 1280; echo; timeout 80 python3 fill_test.py --windowed
```

</details>

<details><summary>工具輸出</summary>

```
args: (default fullscreen)
  screen capture: {'size': '2560x1440', 'right_edge': 0.45, 'bottom_edge': 0.92, 'quadrants': [0.89, 0.04, 0.99, 0.83]}
   [MainThread] screen 2560x1440 (xrandr), display 2560x1440, render 2560x1440, cell 1280x720
   [cam0] /dev/video0: pipeline: videotestsrc is-live=true pattern=0 ! video/x-raw,width=1280,height=720,framerate=30/1 ! videoconvert ! videoscale ! video/x-raw,format=BGRx
   [cam1] /dev/video1: pipeline: videotestsrc is-live=true pattern=18 ! video/x-raw,width=1280,height=720,framerate=30/1 ! videoconvert ! videoscale ! video/x-raw,format=BGR
   [cam2] /dev/video2: pipeline: videotestsrc is-live=true pattern=24 ! video/x-raw,width=1280,height=720,framerate=30/1 ! videoconvert ! videoscale ! video/x-raw,format=BGR
   [cam3] /dev/video3: pipeline: videotestsrc is-live=true pattern=1 ! video/x-raw,width=1280,height=720,framerate=30/1 ! videoconvert ! videoscale ! video/x-raw,format=BGRx
   [MainThread] all cameras released, exit

args: ['--max-render-width', '1280']
  screen capture: {'size': '2560x1440', 'right_edge': 0.54, 'bottom_edge': 1.0, 'quadrants': [0.9, 0.05, 1.0, 1.0]}
   [MainThread] screen 2560x1440 (xrandr), display 2560x1440, render 1280x720, cell 640x360
   [cam0] /dev/video0: pipeline: videotestsrc is-live=true pattern=0 ! video/x-raw,width=1280,height=720,framerate=30/1 ! videoconvert ! videoscale ! video/x-raw,format=BGRx
   [cam1] /dev/video1: pipeline: videotestsrc is-live=true pattern=18 ! video/x-raw,width=1280,height=720,framerate=30/1 ! videoconvert ! videoscale ! video/x-raw,format=BGR
   [cam2] /dev/video2: pipeline: videotestsrc is-live=true pattern=24 ! video/x-raw,width=1280,height=720,framerate=30/1 ! videoconvert ! videoscale ! video/x-raw,format=BGR
   [cam3] /dev/video3: pipeline: videotestsrc is-live=true pattern=1 ! video/x-raw,width=1280,height=720,framerate=30/1 ! videoconvert ! videoscale ! video/x-raw,format=BGRx
   [MainThread] all cameras released, exit

args: ['--windowed']
  screen capture: {'size': '1706x960', 'right_edge': 0.53, 'bottom_edge': 0.98, 'quadrants': [0.9, 0.04, 0.99, 0.96]}
  after F -> fullscreen: {'size': '1706x960', 'right_edge': 0.53, 'bottom_edge': 0.98, 'quadrants': [0.9, 0.04, 0.99, 0.96]}
   [MainThread] screen 2560x1440 (xrandr), display 1706x960, render 1706x960, cell 853x480
   [cam0] /dev/video0: pipeline: videotestsrc is-live=true pattern=0 ! video/x-raw,width=1280,height=720,framerate=30/1 ! videoconvert ! videoscale ! video/x-raw,format=BGRx
   [cam1] /dev/video1: pipeline: videotestsrc is-live=true pattern=18 ! video/x-raw,width=1280,height=720,framerate=30/1 ! videoconvert ! videoscale ! video/x-raw,format=BGR
   [cam2] /dev/video2: pipeline: videotestsrc is-live=true pattern=24 ! video/x-raw,width=1280,height=720,framerate=30/1 ! videoconvert ! videoscale ! video/x-raw,format=BGR
   [cam3] /dev/video3: pipeline: videotestsrc is-live=true pattern=1 ! video/x-raw,width=1280,height=720,framerate=30/1 ! videoconvert ! videoscale ! video/x-raw,format=BGRx
   [MainThread] all cameras released, exit
Shell cwd was reset to /media/jetsonorinnanohome/task-demo-chat/camera4previewinone
```

</details>

### Claude

Default fullscreen and `--max-render-width` both render at the expected size. But in windowed mode, pressing F didn't trigger a resize, so I'm checking why:

<details><summary>工具：Bash — Debug F-key fullscreen toggle in windowed mode</summary>

```
cd /tmp/claude-1000/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/9450c959-9386-48c3-a66a-2e6eb631932b/scratchpad && sed -i 's/("screen ", "display size"/("key pressed", "screen ", "display size"/' fill_test.py && sed -i 's/subprocess.run(\["xdotool", "key", "f"\])/subprocess.run(["xdotool", "key", "f"]); time.sleep(1); print("  xwininfo:", [l.strip() for l in subprocess.run(["xwininfo", "-id", wid], capture_output=True, text=True).stdout.splitlines() if "Width" in l or "Height" in l])/' fill_test.py && timeout 80 python3 fill_test.py --windowed 2>&1 | grep -v pipeline:
```

</details>

<details><summary>工具輸出</summary>

```
args: ['--windowed']
  screen capture: {'size': '1706x960', 'right_edge': 0.53, 'bottom_edge': 0.98, 'quadrants': [0.9, 0.04, 0.99, 0.96]}
  xwininfo: ['Width: 2560', 'Height: 1440']
  after F -> fullscreen: {'size': '2560x1440', 'right_edge': 0.48, 'bottom_edge': 0.96, 'quadrants': [0.9, 0.04, 0.99, 0.96]}
   [MainThread] screen 2560x1440 (xrandr), display 1706x960, render 1706x960, cell 853x480
   [MainThread] key pressed: code=102
   [MainThread] display size changed: display 2559x1440, render 2559x1440, cell 1279x720
   [cam1] /dev/video1: display size changed, rebuilding pipeline
   [cam2] /dev/video2: display size changed, rebuilding pipeline
   [cam0] /dev/video0: display size changed, rebuilding pipeline
   [cam3] /dev/video3: display size changed, rebuilding pipeline
   [MainThread] all cameras released, exit
Shell cwd was reset to /media/jetsonorinnanohome/task-demo-chat/camera4previewinone
```

</details>

<details><summary>工具：Edit — /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py</summary>

```
file_path: /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py

--- old_string
                ws = window_size(win)
                if ws and (abs(ws[0] - disp_w) > 8 or abs(ws[1] - disp_h) > 8):

+++ new_string
                ws = window_size(win)
                if ws and abs(ws[0] - sw) <= 8 and abs(ws[1] - sh) <= 8:
                    ws = (sw, sh)  # 與螢幕解析度只差幾個像素 (全螢幕) -> 對齊螢幕, 避免邊緣留縫
                if ws and (abs(ws[0] - disp_w) > 8 or abs(ws[1] - disp_h) > 8):
```

</details>

<details><summary>工具：Bash — Retest F toggle snap and --probe output</summary>

```
cd /tmp/claude-1000/-media-jetsonorinnanohome-task-demo-chat-camera4previewinone/9450c959-9386-48c3-a66a-2e6eb631932b/scratchpad && python3 -m py_compile /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py && timeout 80 python3 fill_test.py --windowed 2>&1 | grep -E 'after F|display size|all cameras'; echo; cd /media/jetsonorinnanohome/task-demo-chat/camera4previewinone && timeout 30 python3 launch4camerapreview.py --probe --test-pattern 2>/dev/null | head -12; ps -eo pid,args | grep launch4camera | grep -v grep || echo "no leftover processes"
```

</details>

<details><summary>工具輸出</summary>

```
The file /media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py has been updated successfully.
```

</details>

<details><summary>工具輸出</summary>

```
  after F -> fullscreen: {'size': '2560x1440', 'right_edge': 0.44, 'bottom_edge': 0.92, 'quadrants': [0.89, 0.04, 0.99, 0.84]}
   [MainThread] display size changed: display 2560x1440, render 2560x1440, cell 1280x720
   [cam1] /dev/video1: display size changed, rebuilding pipeline
   [cam0] /dev/video0: display size changed, rebuilding pipeline
   [cam3] /dev/video3: display size changed, rebuilding pipeline
   [cam2] /dev/video2: display size changed, rebuilding pipeline
   [MainThread] all cameras released, exit

螢幕解析度 2560x1440 (xrandr), 合成畫面 2560x1440, 每格 1280x720

[0] /dev/video0  exists=False errno=None card='' bayer=False
    -> 裝置不存在 (偵測不到攝影機)

[1] /dev/video1  exists=False errno=None card='' bayer=False
    -> 裝置不存在 (偵測不到攝影機)

[2] /dev/video2  exists=False errno=None card='' bayer=False
    -> 裝置不存在 (偵測不到攝影機)

[3] /dev/video3  exists=False errno=None card='' bayer=False
no leftover processes
```

</details>

### Claude

I'm also simulating how a 4K screen would pick each camera's mode (cell size 1920x1080). This calls the program's own functions with a few typical sets of camera modes:

<details><summary>工具：Bash — Simulate per-camera mode choice for 4K and 1080p screens</summary>

```
cd /tmp && python3 -I - <<'EOF'
import importlib.util, types
from fractions import Fraction as F
spec = importlib.util.spec_from_file_location("app", "/media/jetsonorinnanohome/task-demo-chat/camera4previewinone/launch4camerapreview.py")
app = importlib.util.module_from_spec(spec); spec.loader.exec_module(app)
app.has_element = lambda n: True
args = types.SimpleNamespace(test_pattern=False, backend="auto", max_fps=30, no_nvvidconv=False, sensor_ids=[0,1,2,3])
def probe(modes):
    p = app.ProbeResult("/dev/null"); p.device = "/dev/video0"; p.modes = modes; return p
M = app.Mode
cases = {
  "YUV 只有 1280x720 (CameraTool 那種相機)": [M("UYVY", 1280, 720, [F(30)])],
  "YUV 720p/1080p/4K@15": [M("UYVY", 1280, 720, [F(60)]), M("UYVY", 1920, 1080, [F(30)]), M("UYVY", 3840, 2160, [F(15)])],
  "Bayer IMX477 類": [M("RG10", 4032, 3040, [F(21)]), M("RG10", 3840, 2160, [F(30)]), M("RG10", 1920, 1080, [F(60)])],
  "YUYV 與 UYVY 都有": [M("YUYV", 1920, 1080, [F(30)]), M("UYVY", 1920, 1080, [F(30)])],
}
for screen in ((3840, 2160), (1920, 1080)):
    rw, rh = app.render_size(*screen, 0); cw, ch = rw // 2, rh // 2
    print(f"== 螢幕 {screen[0]}x{screen[1]} -> 合成 {rw}x{rh}, 每格 {cw}x{ch}")
    for name, modes in cases.items():
        print(f"   {name}: {app.build_pipeline(0, probe(modes), args, cw, ch)[1]}")
EOF
```

</details>

<details><summary>工具輸出</summary>

```
== 螢幕 3840x2160 -> 合成 3840x2160, 每格 1920x1080
   YUV 只有 1280x720 (CameraTool 那種相機): V4L2 UYVY 1280x720@30 -> 1920x1080
   YUV 720p/1080p/4K@15: V4L2 UYVY 1920x1080@30 -> 1920x1080
   Bayer IMX477 類: Argus sensor-id=0 1920x1080@30 -> 1920x1080
   YUYV 與 UYVY 都有: V4L2 UYVY 1920x1080@30 -> 1920x1080
== 螢幕 1920x1080 -> 合成 1920x1080, 每格 960x540
   YUV 只有 1280x720 (CameraTool 那種相機): V4L2 UYVY 1280x720@30 -> 960x540
   YUV 720p/1080p/4K@15: V4L2 UYVY 1280x720@60 -> 960x540
   Bayer IMX477 類: Argus sensor-id=0 1920x1080@30 -> 960x540
   YUYV 與 UYVY 都有: V4L2 UYVY 1920x1080@30 -> 960x540
Shell cwd was reset to /media/jetsonorinnanohome/task-demo-chat/camera4previewinone
```

</details>

### Claude

我已經把程式改成直接用螢幕原生解析度合成全螢幕畫面，不再依賴 OpenCV 視窗放大。不過這台開發機沒有 4K 螢幕，請以 Jetson 上的實測為準。

## 原因

`--max-render-width` 的預設值是 1920。在 4K 螢幕上，程式只合成 1920x1080 的畫面，原本打算讓 OpenCV 視窗放大到全螢幕。開發機（2560x1440）上的 OpenCV 會自動放大，但 Jetson 上的 OpenCV 全螢幕時不會放大，所以畫面只畫在左上角，剛好佔 1/4。

## 修改內容（只改 `launch4camerapreview.py`）

1. **以原生解析度 1:1 合成**：用 xrandr 偵測螢幕解析度，合成畫面大小等於螢幕大小。4K 螢幕就合成 3840x2160，每格 1920x1080，不需要任何放大。
2. **確認視窗實際大小並自動調整**：每 0.5 秒檢查一次視窗實際大小，例如全螢幕生效後、按 F 切換後、換螢幕後。新大小維持 1 秒不變才套用，套用時重建畫面並通知 4 支攝影機重新選模式。
3. **每支攝影機自動挑選最佳格式和輸出大小**：這是原本就有的邏輯，現在會依新的格子大小重新挑。
   - 影像格式：YUV 相機優先用 UYVY，Bayer 相機走 Argus（NV12）。
   - 解析度：在 fps 至少 24 的模式裡，挑能填滿格子的最小解析度；長寬比越接近格子越優先。
   - 縮放：由 nvvidconv 硬體縮放到格子大小。
4. **HiDPI 保護**：如果 4K 螢幕開了 200% 縮放，程式會強制以實體像素繪圖，避免畫面再被放大 2 倍。
5. **4K 效能**：影像剛好填滿格子時，不再每張先把格子清成黑色，可以省下大量 CPU。
6. `--max-render-width` 改成預設不限制。如果 4K 太吃 CPU，可以加 `--max-render-width 1920`：程式會以較低解析度合成，再自己放大到全螢幕，一樣填滿整個螢幕。

### 4K 螢幕上預計的選擇（用程式本身的函式模擬，每格 1920x1080）

| 相機提供的模式 | 會選擇 |
|---|---|
| 只有 UYVY 1280x720（CameraTool 用的那種相機） | 1280x720@30，硬體放大到 1920x1080 |
| UYVY 720p / 1080p / 4K@15 | 1080p@30 |
| Bayer（類似 IMX477） | Argus 1920x1080@30 |
| YUYV 和 UYVY 都有 | UYVY 1080p@30 |

## 移除或改寫的程式碼（請留意）

| 位置 | 原本 | 改成 |
|---|---|---|
| `render_size()` | 寬度超過 1920 就縮小合成，交給視窗放大 | **改寫**：預設與顯示大小 1:1；有設上限時由程式自己放大 |
| `--max-render-width` | 預設 `1920` | 預設 `0`（不限制） |
| `compose()` | 每格每次都先 `cell[:] = 0` 清黑 | **移除**，改在 `draw_cell()` 裡，影像沒填滿格子時才清 |
| `main()` | `fullscreen = not args.windowed` 寫在後面 | 移到前面，用來決定顯示大小 |
| `main()` | 視窗模式用 `cv2.resizeWindow(win, rw*2//3, rh*2//3)` | 改成 `cv2.resizeWindow(win, disp_w, disp_h)`，效果相同 |
| `main()` | `btn = exit_button_rect(rw, rh)` | 改放在 `view` 字典裡，畫面大小改變時一起更新 |
| `main()` | `cv2.imshow(win, canvas)` | 大小相同時直接顯示；有設合成上限時先 `cv2.resize` 再顯示 |
| `main()` | 記錄檔只寫 screen、render、cell | 多寫 display 大小 |
| `main()` | `--probe` 的輸出文字 | 改成也印出合成畫面大小 |
| `CameraWorker._run_once` | `build_pipeline(..., self.cell_w, self.cell_h)` | 先在鎖內讀取格子大小，因為現在格子大小可能在執行中改變 |

另外新增了 `window_size()`、`CameraWorker.set_cell()`，以及重建 pipeline 用的 `restart_event`。`install.sh` 這次沒有動，不需要重新安裝，直接重開程式就會生效。CameraTool 的檔案沒有修改，這次也只改了我們自己的程式，不會影響它。

## 開發機上的測試結果（用測試圖樣代替攝影機）

| 情境 | 結果 |
|---|---|
| 預設全螢幕 | 2560x1440 原生合成，每格 1280x720，填滿整個螢幕 |
| 加 `--max-render-width 1280` | 以 1280x720 合成後自己放大，同樣填滿全螢幕 |
| 視窗模式按 F 切到全螢幕 | 自動偵測到 2560x1440，4 支都用新大小重建 pipeline |
| 退出 | 每次都釋放全部攝影機，沒有殘留程序 |

## 請在 Jetson 的 4K 螢幕上確認

1. 先看偵測結果和每支攝影機的選擇：
   ```bash
   ./launch4camerapreview.py --probe
   ```
   第一行應該是 `螢幕解析度 3840x2160 ... 每格 1920x1080`。
2. 從桌面圖示啟動，確認 4 個畫面填滿全螢幕。
3. 如果畫面卡頓，改用 `--max-render-width 1920` 試試。
4. 如果還是只顯示一部分，請把記錄檔前幾行傳給我，看 `screen ... display ... render ...` 那一行就能判斷是哪裡偵測錯：
   ```bash
   head -n 5 ~/.cache/launch4camerapreview/launch4camerapreview.log
   ```
