#!/usr/bin/env python3
"""Local Godot game controls. No TCP listener or OS-wide input injection."""
from __future__ import annotations

import argparse
import fcntl
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'builds'
STATE = OUT / '.session'
LOG = OUT / 'game.log'
SHOT = OUT / 'screenshot.png'
ACTIONS = ('start', 'stop', 'restart', 'status', 'tree', 'click', 'key', 'touch',
           'screenshot', 'logs', 'check', 'test')


def analyze(path: Path) -> str:
    lines = path.read_text(errors='replace').splitlines()
    errors = [i for i, line in enumerate(lines) if re.search(
        r'\b(?:ERROR:|FATAL:|Assertion failed|Program crashed|CrashHandler)', line)]
    if errors:
        details = [f'{path.name}:{i+1}: ' + '\n'.join(lines[i:i+4]) for i in errors[:10]]
        raise RuntimeError('\n'.join(details))
    return '\n'.join(lines[-40:])


def running() -> Path | None:
    if not STATE.exists():
        return None
    pid, token = STATE.read_text().split()
    if not pid.isdigit() or not re.fullmatch('[0-9a-f]{32}', token):
        raise RuntimeError('无效会话文件')
    folder = OUT / ('.run-' + token)
    cmd = subprocess.run(['ps', '-ww', '-p', pid, '-o', 'command='], capture_output=True, text=True)
    if f'--script res://tools/driver.gd -- {token}' in cmd.stdout:
        return folder
    STATE.unlink()
    shutil.rmtree(folder, ignore_errors=True)
    return None


def send(action: str, **params) -> str:
    folder = running()
    if not folder:
        if action in ('stop', 'status'):
            return '已停止'
        raise RuntimeError('请先 start')
    rid = uuid.uuid4().hex
    response = folder / rid
    tmp = folder / 'next'
    tmp.write_text(json.dumps(dict(action=action, id=rid, **params)))
    tmp.replace(folder / 'request')
    deadline = time.monotonic() + 12
    while not response.exists():
        if time.monotonic() >= deadline or not running():
            raise RuntimeError(f'{action} 无响应\n{analyze(LOG)}')
        time.sleep(0.05)
    result = response.read_text()
    response.unlink()
    if result.startswith('ERROR:'):
        raise RuntimeError(result)
    if action == 'stop':
        while running():
            if time.monotonic() >= deadline:
                raise RuntimeError('退出超时，请查看 game.log')
            time.sleep(0.05)
        return '已停止'
    if action == 'screenshot':
        return str(SHOT)
    return result


def start(probe: bool) -> str:
    if running():
        raise RuntimeError('游戏已在运行，请使用 restart')
    token = uuid.uuid4().hex
    folder = OUT / ('.run-' + token)
    folder.mkdir(mode=0o700)
    args = [ROOT / 'tools/godot.sh', '--script', 'res://tools/driver.gd', '--', token]
    if probe:
        args.append('probe')
    with LOG.open('w') as log:
        child = subprocess.Popen(args, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log,
                                 stderr=subprocess.STDOUT, start_new_session=True)
    STATE.write_text(f'{child.pid} {token}')
    try:
        status = send('status')
        analyze(LOG)
        if status == '已停止':
            raise RuntimeError('启动失败')
        return status
    except Exception:
        if child.poll() is None:
            child.terminate()
            child.wait(timeout=5)
        running()
        raise


def test() -> str:
    if running():
        raise RuntimeError('请先停止正在调试的游戏，再运行图形回归')
    start(True)
    try:
        send('click', x=160, y=250)
        send('key', key='Space')
        send('touch', x=960, y=510)
        send('screenshot')
    finally:
        send('stop')
    log = analyze(LOG)
    for record in ('Mouse (160, 250)', 'Keyboard Space', 'Touch (960, 510)'):
        if f'PROBE {record}' not in log:
            raise RuntimeError(f'未收到 {record}\n{log}')
    if not SHOT.read_bytes().startswith(b'\x89PNG\r\n\x1a\n'):
        raise RuntimeError('截图格式错误')
    return f'通过：真实窗口、鼠标、键盘、触控、截图、退出。\n{SHOT}'


def run(action: str, **params) -> str:
    OUT.mkdir(exist_ok=True)
    (OUT / '.gdignore').touch()
    with (OUT / '.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if action not in ACTIONS:
            raise ValueError('未知操作')
        if action == 'test':
            return test()
        if action == 'check':
            result = subprocess.run([ROOT / 'tools/check.sh'], cwd=ROOT, text=True,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=100)
            if result.returncode:
                raise RuntimeError(result.stdout[-5000:])
            return result.stdout
        if action == 'logs':
            return analyze(LOG)
        if action in ('start', 'restart'):
            if not isinstance(params.get('probe', False), bool):
                raise ValueError('probe 需要布尔值')
            if action == 'restart':
                send('stop')
            return start(params.get('probe', False))
        if action in ('click', 'touch'):
            if not all(type(params.get(k)) is int for k in ('x', 'y')):
                raise ValueError('需要整数坐标 x, y')
            return send(action, x=params['x'], y=params['y'])
        if action == 'key':
            if not isinstance(params.get('key'), str):
                raise ValueError('需要按键名称 key')
            return send(action, key=params['key'])
        return send(action)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    for name in ACTIONS:
        cmd = commands.add_parser(name)
        if name in ('start', 'restart'):
            cmd.add_argument('--probe', action='store_true')
        if name in ('click', 'touch'):
            cmd.add_argument('x', type=int)
            cmd.add_argument('y', type=int)
        if name == 'key':
            cmd.add_argument('key')
    try:
        print(run(**vars(parser.parse_args())))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
