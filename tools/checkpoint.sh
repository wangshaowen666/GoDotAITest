#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
name=${1:?用法：./tools/checkpoint.sh v0.1.0}
git check-ref-format "refs/tags/lab/$name"
clean() {
    if [ -n "$(git status --porcelain)" ]; then
        echo '存在未提交的改动，先检查并提交；检查点只标记已提交版本。' >&2
        exit 1
    fi
}
clean
./tools/check.sh
clean
git tag -a "lab/$name" -m "GameplayLab: $name"
echo "本地检查点 lab/${name}。可用 git switch -c restore/$name lab/${name} 从此版本继续开发。"
