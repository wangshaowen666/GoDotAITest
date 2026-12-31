#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
sdk=${GODOT_ANDROID_SDK:-"$HOME/Library/Application Support/Godot/android-sdk"}
adb=${ADB_BIN:-"$sdk/platform-tools/adb"}
if [ ! -x "$adb" ]; then adb=adb; fi
apk="$PWD/builds/GameplayLab.apk"
log=builds/android.log

export_apk() {
    export JAVA_HOME=${GODOT_JAVA_HOME:-/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home}
    signer="$sdk/build-tools/36.1.0/apksigner"
    if [ ! -x "$signer" ] || [ ! -x "$JAVA_HOME/bin/java" ]; then
        echo '请检查 Godot Android SDK 36.1.0 和 JDK 路径，见 README.md。' >&2
        exit 1
    fi
    # 导出失败时不覆盖上一个可用包，也不把旧包误当作本次产物。
    temp=$(mktemp -d "$PWD/builds/android.XXXXXX")
    cleanup() {
        for f in "$temp/game.apk" "$temp/game.apk.idsig"; do
            if [ -f "$f" ]; then unlink "$f"; fi
        done
        rmdir "$temp"
    }
    trap cleanup EXIT
    if ! ./tools/godot.sh --headless --export-debug Android "$temp/game.apk" >"$log" 2>&1 ||
        grep -Eq 'ERROR:|FATAL:|Program crashed' "$log" ||
        ! "$signer" verify "$temp/game.apk" >>"$log" 2>&1; then
        cat "$log" >&2
        exit 1
    fi
    unzip -Z1 "$temp/game.apk" > builds/apk-files.txt
    if grep -Eq '^assets/(tools|tests|builds)/' builds/apk-files.txt; then
        echo '发现开发或测试文件进入 APK。' >&2
        exit 1
    fi
    mv "$temp/game.apk" "$apk"
    echo "Debug APK 已通过签名验证：$apk"
}

case ${1:-} in
    build) ./tools/check.sh; export_apk ;;
    _release)
        # 只复用父进程正在执行的本轮验收，不能拿旧报告跳过独立构建的检查。
        python3 - "$PPID" "${2:?缺少验收批次}" <<'PYTHON'
import json, sys
from pathlib import Path
run = json.loads(Path('builds/reports/verification.json').read_text())
stages = run['checks']
if not (run['id'] == sys.argv[2] and run['pid'] == int(sys.argv[1]) and
        run['level'] == 'release' and run['status'] == '运行中' and
        stages[0]['key'] == 'base' and stages[-1]['key'] == 'apk' and
        stages[-1]['status'] == '运行中' and all(s['status'] == '通过' for s in stages[:-1])):
    sys.exit('无有效的本轮验收，请使用 ./tools/android.sh build')
PYTHON
        export_apk
        ;;
    devices) "$adb" devices -l ;;
    deploy)
        serial=${2:?请先运行 ./tools/android.sh devices，再指定设备序列号}
        device() { "$adb" -s "$serial" "$@"; }
        [ "$(device get-state)" = device ] || exit 1
        package=$(sed -n 's|^package/unique_name="\([a-zA-Z0-9_.]*\)"$|\1|p' export_presets.cfg)
        [ -n "$package" ] || exit 1
        ./tools/check.sh
        export_apk
        device install -r "$apk"
        device shell am start -W -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -p "$package"
        sleep 3
        pid=$(device shell pidof -s "$package") || { echo '启动失败或进程已退出。' >&2; exit 1; }
        device logcat -d --pid="$pid" -t 200 > builds/device.log
        if grep -E 'FATAL EXCEPTION|SCRIPT ERROR:|godot.*ERROR:' builds/device.log; then exit 1; fi
        echo "$package 正在运行 (PID $pid)，详见 builds/device.log。"
        ;;
    *) echo '用法：./tools/android.sh build | devices | deploy <serial>' >&2; exit 2 ;;
esac
