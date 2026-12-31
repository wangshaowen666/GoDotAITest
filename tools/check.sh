#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
case "${1:-}" in
    ''|--lab) ;;
    *) echo '用法：./tools/check.sh [--lab]' >&2; exit 2 ;;
esac
mkdir -p builds
touch builds/.gdignore
log=builds/check.log
: > "$log"
check() {
    printf '\n> godot %s\n' "$*" >> "$log"
    # Godot 遇到部分脚本错误仍会返回 0，因此也检查运行日志。
    if ! ./tools/godot.sh --headless "$@" >>"$log" 2>&1 || grep -Eq '(ERROR:|FATAL:|Assertion failed|Program crashed)' "$log"; then
        tail -n 60 "$log" >&2
        exit 1
    fi
}
check --import
find scripts -type f -name '*.gd' >builds/scripts.txt
if [ "${1:-}" = --lab ]; then
    find tools tests -type f -name '*.gd' >>builds/scripts.txt
fi
while IFS= read -r file; do
    check --check-only --script "res://$file"
done <builds/scripts.txt
check --script res://tests/smoke.gd
check --quit-after 5
if [ "${1:-}" != --lab ]; then
    echo '通过：资源导入、游戏脚本语法、场景与图标检查、主场景前 5 帧（无样例 Bot）。'
    exit 0
fi
check --fixed-fps 60 --quit-after 900 --script res://tests/bot.gd -- 42 3
if ! grep -q '^BOT END: 3 rounds, 0 failures' "$log"; then
    tail -n 20 "$log" >&2
    exit 1
fi
printf '%s\n' '通过：资源导入、脚本语法、场景与图标检查、主场景前 5 帧、测试关卡 3 局 Bot。'
