#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
godot=${GODOT_BIN:-/Applications/Godot.app/Contents/MacOS/Godot}
if [ ! -x "$godot" ]; then godot=${GODOT_BIN:-godot}; fi
log=$(mktemp)
trap 'rm "$log"' EXIT
check() {
    # Godot 遇到部分脚本错误仍会返回 0，因此也检查运行日志。
    if ! "$godot" --headless --path . "$@" >"$log" 2>&1 || grep -Eq '(SCRIPT ERROR|ERROR):' "$log"; then
        cat "$log" >&2
        exit 1
    fi
}
check --check-only --script res://scripts/main.gd
check --quit-after 5
printf '%s\n' '通过：入口脚本语法、主场景启动及前 5 帧运行。'
