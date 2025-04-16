#!/usr/bin/env bash
# Ubuntu / Linux 啟動檔：不加參數進入互動模式，或加參數（list / find / delete ...）
set -u
here="$(cd "$(dirname "$0")" && pwd)"
if ! command -v python3 >/dev/null 2>&1; then
    echo "找不到 python3，請先安裝：sudo apt install python3" >&2
    exit 127
fi
exec python3 -X utf8 -I "$here/delete_claude_session.py" "$@"
