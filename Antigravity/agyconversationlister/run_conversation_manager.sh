#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Ensure ~/.local/bin is in PATH (GUI desktop launchers on Ubuntu may not source ~/.profile)
if [ -d "$HOME/.local/bin" ] && [[ ":$PATH:" != *":$HOME/.local/bin:"* ]]; then
    export PATH="$HOME/.local/bin:$PATH"
fi

if ! command -v python3 >/dev/null 2>&1; then
    echo "找不到 python3，請先安裝：sudo apt update && sudo apt install -y python3 python3-tk" >&2
    exit 1
fi

if ! python3 -c "import tkinter" >/dev/null 2>&1; then
    MSG="找不到 tkinter（python3-tk）。請在終端機執行：sudo apt update && sudo apt install -y python3-tk"
    echo "$MSG" >&2
    if command -v zenity >/dev/null 2>&1; then
        zenity --error --title="Antigravity Conversation Manager" --text="$MSG" >/dev/null 2>&1 || true
    fi
    exit 1
fi

exec python3 "$SCRIPT_DIR/agy_conversation_manager.py" "$@"
