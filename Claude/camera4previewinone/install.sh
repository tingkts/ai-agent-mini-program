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
StartupNotify=true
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
