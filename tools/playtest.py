"""Bounded action payloads shared by the CLI, MCP and regression scripts."""
from __future__ import annotations

import json
import math
from pathlib import Path
import secrets
import statistics
import subprocess
import uuid
from typing import Callable

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'builds'
REPLAYS = OUT / 'replays'
REPORTS = OUT / 'reports'
KEYS = ('key', 'key_down', 'key_up', 'hold')
POINTERS = ('click', 'touch', 'drag', 'swipe')
STEPS = KEYS + POINTERS + ('wait_frames', 'wait_until', 'state', 'time_scale', 'seed', 'screenshot', 'capture')


def require(ok: bool, message: str) -> None:
    if not ok:
        raise RuntimeError(message)


def check_capture(record: str, samples: list) -> None:
    # 相邻采样的间隔无法暴露整组偏移，须按绝对帧号比对两个独立产物。
    events = REPLAYS / record / 'events.jsonl'
    with events.open() as stream:
        checkpoints = {row['frame']: row['state'] for row in map(json.loads, stream) if 'state' in row}
    for sample in samples:
        snapshot = sample['state']
        frame = snapshot['frame']
        expected = {key: snapshot[key] for key in ('scene', 'game')}
        require(frame in checkpoints, f'采集帧 {frame} 缺少同帧录制检查点')
        require(checkpoints[frame] == expected,
                f'帧 {frame} 的录制与采集状态不同：{checkpoints[frame]} / {expected}')


def integer(value: int, name: str, low: int, high: int) -> int:
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f'{name} 须为 {low}..{high} 的整数')
    return value


def seed_value(value: int | None) -> int:
    return secrets.randbits(31) if value is None else integer(value, 'seed', 0, 2147483647)


def step(action: str, **args) -> dict:
    if action not in STEPS:
        raise ValueError(f'不能执行该步骤：{action}')
    if action in KEYS:
        key = args.get('key')
        if not isinstance(key, str) or not key or len(key) > 64:
            raise ValueError('需要有效按键名')
    if action in POINTERS:
        for name in (('x', 'y', 'x2', 'y2') if action in ('drag', 'swipe') else ('x', 'y')):
            integer(args.get(name), name, 0, 65535)
    if action == 'seed':
        integer(args.get('seed'), 'seed', 0, 2147483647)
    if action == 'time_scale':
        if type(args.get('scale')) not in (int, float) or not 0.1 <= args['scale'] <= 8:
            raise ValueError('scale 范围为 0.1..8')
    if action == 'wait_until':
        if not isinstance(args.get('path'), str) or not args['path'] or 'value' not in args:
            raise ValueError('wait_until 需要 path 和 value')
        if isinstance(args['value'], (list, dict)):
            raise ValueError('wait_until 比较 JSON 标量')
    if action in ('key', 'hold', 'wait_frames', 'wait_until') + POINTERS:
        default = {'drag': 12, 'swipe': 12, 'wait_until': 180, 'hold': 30, 'wait_frames': None}
        args['frames'] = integer(args.get('frames', default.get(action, 2)), 'frames', 1, 1800)
    fields = {'seed': {'seed'}, 'time_scale': {'scale'}, 'wait_frames': {'frames'},
              'wait_until': {'frames', 'path', 'value'}}
    if action == 'capture':
        frames = integer(args.setdefault('frames', 60), 'frames', 1, 600)
        interval = integer(args.setdefault('interval', 5), 'interval', 1, 600)
        if math.ceil(frames / interval) > 24:
            raise ValueError('一次采集最多 24 张，请增大 interval')
        fields['capture'] = {'frames', 'interval'}
    allowed = fields.get(action, set())
    if action in KEYS:
        allowed = {'key'} if action in ('key_down', 'key_up') else {'key', 'frames'}
    if action in POINTERS:
        allowed = {'x', 'y', 'frames'}
        if action in ('drag', 'swipe'):
            allowed.update(('x2', 'y2'))
    if args.keys() - allowed:
        raise ValueError(f'{action} 不支持参数 {args.keys() - allowed}')
    return dict(action=action, **args)


def sequence(steps: list) -> list:
    if not isinstance(steps, list) or not 1 <= len(steps) <= 128:
        raise ValueError('sequence 需要 1..128 个步骤')
    result = []
    for item in steps:
        if not isinstance(item, dict) or 'action' not in item:
            raise ValueError('每步都需要 action')
        result.append(step(**item))
    if sum(item['action'] == 'capture' for item in result) > 1:
        raise ValueError('序列中最多使用一次 capture')
    if sum(item.get('frames', 1) + 1 for item in result) > 2000:
        raise ValueError('sequence 最多 2000 帧')
    return result


def replay(record: str, analyze: Callable[[Path], str]) -> str:
    if not isinstance(record, str) or len(record) != 32 or any(c not in '0123456789abcdef' for c in record):
        raise ValueError('请提供录制 ID')
    source = REPLAYS / record
    config = json.loads((source / 'config.json').read_text())
    if not isinstance(config, dict) or config.get('mode') not in ('arena', 'main', 'probe'):
        raise ValueError('录制场景无效')
    if config.get('record') != record:
        raise ValueError('录制配置无效')
    integer(config.get('seed'), 'seed', 0, 2147483647)
    log = source / 'replay.log'
    # 回放使用独立进程，不复用任何上一局的随机数或自动加载状态。
    token = uuid.uuid4().hex
    folder = OUT / ('.run-' + token)
    folder.mkdir(mode=0o700)
    try:
        (folder / 'config.json').write_text(json.dumps(dict(config, playback=True)))
        with log.open('w') as output:
            proc = subprocess.run([ROOT / 'tools/godot.sh', '--fixed-fps', '60', '--disable-vsync',
                                   '--script', 'res://tools/driver.gd', '--', token],
                                  stdout=output, stderr=subprocess.STDOUT, timeout=90)
        text = analyze(log)
        if proc.returncode or 'REPLAY OK:' not in text:
            raise RuntimeError(f'回放失败：{text}')
        return text
    finally:
        (folder / 'config.json').unlink(missing_ok=True)
        folder.rmdir()


STRATEGIES = ('perfect', 'random', 'human', 'stress')


def _strategy(runs: int, seed: int, analyze: Callable, strategy: str) -> dict:
    log = REPORTS / f'bot_{strategy}.log'
    failure = ''
    with log.open('w') as output:
        try:
            proc = subprocess.run([ROOT / 'tools/godot.sh', '--headless', '--fixed-fps', '60',
                                   '--script', 'res://tests/bot.gd', '--', str(seed), str(runs), strategy],
                                  stdout=output, stderr=subprocess.STDOUT, timeout=60)
            if proc.returncode:
                failure = f'退出码 {proc.returncode}'
        except subprocess.TimeoutExpired:
            failure = 'Bot 进程超时'
    lines = log.read_text(errors='replace').splitlines()
    rows = [json.loads(line[6:]) for line in lines if line.startswith('ROUND ')]
    params = next((json.loads(line[7:]) for line in lines if line.startswith('PARAMS ')), {})
    try:
        analyze(log)
    except RuntimeError as exc:
        failure = str(exc)
    bad = [row['seed'] for row in rows if row['failed']]
    summary = dict(strategy=strategy, parameters=params, requested=runs, completed=len(rows),
                   first_seed=seed, error=failure, failures=len(bad),
                   wins=sum(row['phase'] == 'won' for row in rows),
                   losses=sum(row['phase'] == 'lost' for row in rows),
                   stalls=sum(row['phase'] not in ('won', 'lost') for row in rows),
                   leaks=sum(bool(row['node_delta'] or row['orphan_delta']) for row in rows),
                   violations=sum(bool(row['violation']) for row in rows))
    if rows:
        for field in ('elapsed', 'frames', 'wall_us'):
            values = sorted(row[field] for row in rows)
            summary['mean_' + field] = round(statistics.mean(values), 3)
            summary['max_' + field] = values[-1]
            for pct in (50, 95):
                summary[f'p{pct}_{field}'] = values[math.ceil(len(values) * pct / 100) - 1]
    if failure or bad or len(rows) != runs:
        first = bad[0] if bad else seed + min(len(rows), runs - 1)
        summary['reproduce'] = f'./tools/lab.py bot --strategy {strategy} --seed {first} --runs 1'
    data = json.dumps(dict(summary=summary, rounds=rows), indent=2, ensure_ascii=False)
    (REPORTS / f'bot_{strategy}.json').write_text(data)
    if strategy == 'perfect':
        (REPORTS / 'bot.json').write_text(data)
    return summary


def bot(runs: int, seed: int, analyze: Callable, strategy: str = 'perfect') -> str:
    integer(runs, 'runs', 1, 1000)
    integer(seed, 'seed', 0, 2147483648 - runs)
    if strategy not in STRATEGIES + ('all',):
        raise ValueError('未知 Bot 策略')
    REPORTS.mkdir(exist_ok=True)
    names = STRATEGIES if strategy == 'all' else (strategy,)
    summaries = [_strategy(runs, seed, analyze, name) for name in names]
    path = REPORTS / 'bot_summary.json'
    path.write_text(json.dumps(summaries, indent=2, ensure_ascii=False))
    result = json.dumps(summaries if strategy == 'all' else summaries[0], ensure_ascii=False) + '\n' + str(path)
    if any('reproduce' in row for row in summaries):
        raise RuntimeError(result)
    return result
