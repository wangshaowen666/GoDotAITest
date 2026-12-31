#!/usr/bin/env python3
"""Local Godot game controls. No TCP listener or OS-wide input injection."""
from __future__ import annotations

import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import uuid
from typing import Union

import playtest as pt

ROOT = pt.ROOT
OUT = pt.OUT
STATE = OUT / '.session'
LOG = OUT / 'game.log'
SHOT = OUT / 'screenshot.png'
ACTIONS = ('start', 'stop', 'restart', 'status', 'tree', 'logs', 'check', 'test',
           'sequence', 'replay', 'bot', 'regress', 'golden', 'mutation', 'verify') + pt.STEPS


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
    tmp.write_text(json.dumps(dict(action=action, id=rid, **params), allow_nan=False))
    tmp.replace(folder / 'request')
    frames = sum(item.get('frames', 1) + 1 for item in params.get('steps', [params]))
    deadline = time.monotonic() + 12 + frames / 24
    while not response.exists():
        if time.monotonic() >= deadline or (not running() and action != 'stop'):
            raise RuntimeError(f'{action} 无响应\n{analyze(LOG)}')
        if not STATE.exists() and action == 'stop':
            analyze(LOG)
            return '已停止'
        time.sleep(0.025)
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


def start(probe: bool = False, arena: bool = False, seed: int | None = None,
          record: bool = False, resolution: str | None = None) -> str:
    if not all(isinstance(v, bool) for v in (probe, arena, record)) or (probe and arena):
        raise ValueError('只能选择一个测试场景')
    config = dict(mode='probe' if probe else 'arena' if arena else 'main', seed=pt.seed_value(seed))
    if running():
        raise RuntimeError('游戏已在运行，请使用 restart')
    token = uuid.uuid4().hex
    folder = OUT / ('.run-' + token)
    folder.mkdir(mode=0o700)
    args = [ROOT / 'tools/godot.sh']
    if resolution:
        args.extend(['--resolution', resolution])
    if record:
        args.extend(['--fixed-fps', '60'])
        config['record'] = token
        dest = pt.REPLAYS / token
        dest.mkdir(parents=True)
        (dest / 'config.json').write_text(json.dumps(config))
    (folder / 'config.json').write_text(json.dumps(config))
    args.extend(['--script', 'res://tools/driver.gd', '--', token])
    # 保留录制进程的原始日志，即使崩溃或下次启动也不会丢失。
    LOG.unlink(missing_ok=True)
    with LOG.open('w') as log:
        if record:
            os.link(LOG, dest / 'game.log')
        child = subprocess.Popen(args, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log,
                                 stderr=subprocess.STDOUT, start_new_session=True)
    STATE.write_text(f'{child.pid} {token}')
    try:
        status = send('status')
        analyze(LOG)
        if status == '已停止':
            raise RuntimeError('启动失败')
        return status + (f' | record={token}' if record else '')
    except Exception:
        if child.poll() is None:
            child.terminate()
            child.wait(timeout=5)
        running()
        raise


def test() -> str:
    if running():
        raise RuntimeError('请先停止正在调试的游戏，再运行图形回归')
    start(probe=True)
    try:
        send('click', x=160, y=250, frames=2)
        send('key', key='Space', frames=2)
        send('touch', x=960, y=510, frames=2)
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


def check(include_lab: bool = False) -> str:
    result = subprocess.run([ROOT / 'tools/check.sh'] + (['--lab'] if include_lab else []), cwd=ROOT, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=100)
    if result.returncode:
        raise RuntimeError(result.stdout[-5000:])
    return result.stdout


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
            return check()
        if action == 'logs':
            return analyze(LOG)
        if action in ('start', 'restart'):
            flags = [params.get(k, False) for k in ('probe', 'arena', 'record')]
            if not all(isinstance(v, bool) for v in flags) or (flags[0] and flags[1]):
                raise ValueError('probe、arena、record 必须为布尔值且场景互斥')
            seed = pt.seed_value(params.get('seed'))
            if action == 'restart':
                send('stop')
            return start(flags[0], flags[1], seed, flags[2])
        if action == 'verify':
            from verify import verify
            return verify(params.get('level', 'quick'), start, send, analyze, check,
                          params.get('scope', 'auto'), running=running)
        if action in ('bot', 'replay', 'regress', 'golden', 'mutation'):
            if running():
                raise RuntimeError('请先停止当前调试会话')
            if action in ('golden', 'mutation'):
                import golden
                if action == 'golden':
                    return golden.run(analyze, params.get('case', ''))
                return golden.mutation(analyze)
            if action == 'replay':
                return pt.replay(params.get('record'), analyze)
            if action == 'bot':
                return pt.bot(params.get('runs', 20), params.get('seed', 1), analyze, params.get('strategy', 'perfect'))
            from regression import regress
            result = regress(start, send, analyze, lambda: check(True))
            return json.dumps(result, indent=2, ensure_ascii=False) + '\n' + str(pt.REPORTS / 'regression.json')
        if action == 'sequence':
            return send('sequence', steps=pt.sequence(params.get('steps')))
        if action in pt.STEPS:
            return send(**pt.step(action, **params))
        return send(action)


def scalar(text: str) -> Union[str, float, bool, None]:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    for name in ACTIONS:
        cmd = commands.add_parser(name)
        if name in ('start', 'restart'):
            scenes = cmd.add_mutually_exclusive_group()
            scenes.add_argument('--probe', action='store_true')
            scenes.add_argument('--arena', action='store_true')
            cmd.add_argument('--seed', type=int)
            cmd.add_argument('--record', action='store_true')
        if name in pt.POINTERS:
            cmd.add_argument('x', type=int)
            cmd.add_argument('y', type=int)
        if name in ('drag', 'swipe'):
            cmd.add_argument('x2', type=int)
            cmd.add_argument('y2', type=int)
        if name in pt.KEYS:
            cmd.add_argument('key')
        if name == 'wait_until':
            cmd.add_argument('path')
            cmd.add_argument('value', type=scalar)
        if name in ('hold', 'wait_frames'):
            cmd.add_argument('frames', type=int)
        if name in ('drag', 'swipe', 'click', 'touch', 'key', 'wait_until'):
            cmd.add_argument('--frames', type=int, default=argparse.SUPPRESS)
        if name == 'sequence':
            cmd.add_argument('steps', type=json.loads)
        if name == 'seed':
            cmd.add_argument('seed', type=int)
        if name == 'time_scale':
            cmd.add_argument('scale', type=float)
        if name == 'replay':
            cmd.add_argument('record')
        if name == 'golden':
            cmd.add_argument('--case', default='')
        if name == 'capture':
            cmd.add_argument('--frames', type=int, default=60)
            cmd.add_argument('--interval', type=int, default=5)
        if name == 'verify':
            from verify import LEVELS, SCOPES
            cmd.add_argument('--level', metavar='|'.join(LEVELS), default='quick')
            cmd.add_argument('--scope', metavar='|'.join(SCOPES), default='auto')
        if name == 'bot':
            cmd.add_argument('--strategy', choices=pt.STRATEGIES + ('all',), default='perfect')
            cmd.add_argument('--runs', type=int, default=20)
            cmd.add_argument('--seed', type=int, default=1)
    try:
        print(run(**vars(parser.parse_args())))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
