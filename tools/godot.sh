#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
godot=${GODOT_BIN:-/Applications/Godot.app/Contents/MacOS/Godot}
if [ ! -x "$godot" ]; then godot=${GODOT_BIN:-godot}; fi
exec "$godot" --path "$PWD" "$@"
