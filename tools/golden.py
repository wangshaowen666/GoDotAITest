"""Read-only behavior fixtures and isolated, assertion-specific fault injection."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Callable

import playtest as pt

CASES = pt.ROOT / 'tests/golden/arena'
# 故障、应触发的基准与字段、唯一替换点。编译失败不算检测成功。
FAULTS = {
    'wrong_lane_hit': ('wrong_lane_miss', 'game.score', 'if lane == target:', 'if true:'),
    'damage_disabled': ('damage_loss', 'game.player.hp', 'hp -= 1', 'hp -= 0'),
    'pause_ignored': ('pause_freeze', 'game.player.lane', 'elif phase == "playing":',
                      'elif phase in ["playing", "paused"]:'),
    'early_victory': ('victory_condition', 'game.phase', 'const LIMIT := 5', 'const LIMIT := 4'),
    'restart_score_retained': ('restart_reset', 'game.score', '\n\tscore = 0\n', '\n'),
    'movement_out_of_bounds': ('movement_boundary', 'game.player.lane', 'maxi(0, lane - 1)', 'lane - 1'),
    'target_wrong_lane': ('wrong_lane_miss', 'visual.target_lanes', 'if target == i and phase != "won":',
                          'if (target + 1) % 3 == i and phase != "won":'),
    'incorrect_hud_score': ('correct_hit', 'ui.score', '"HITS  %02d / 05" % score', '"HITS  00 / 05"'),
}


def run_case(root: Path, name: str, analyze: Callable, log: Path, render: bool = False) -> dict:
    spec = json.loads((root / 'tests/golden/arena' / (name + '.json')).read_text())
    if spec.get('version') != 1 or not spec.get('steps') or not spec.get('requirement'):
        raise ValueError(f'{name}: 基准格式错误')
    pt.integer(spec.get('seed'), 'seed', 0, 2147483647)
    for step in spec['steps']:
        if not step.get('expect') or step.keys() - {'keys', 'wait', 'expect'}:
            raise ValueError(f'{name}: 每步都必须有明确的预期')
        pt.integer(step.get('wait', 0), 'wait', 0, 1800)
    args = [root / 'tools/godot.sh', '--fixed-fps', '60', '--script', 'res://tests/golden.gd', '--', name]
    if render:
        args.append(log.with_suffix('.png'))
    else:
        args.insert(1, '--headless')
    with log.open('w') as output:
        proc = subprocess.run(args, stdout=output, stderr=subprocess.STDOUT, timeout=10)
    analyze(log)
    rows = [json.loads(line[11:]) for line in log.read_text().splitlines() if line.startswith('CHECKPOINT ')]
    if proc.returncode or len(rows) != len(spec['steps']):
        raise RuntimeError(f'{name}: 基准执行不完整，见 {log}')
    failures = []
    for number, (row, step) in enumerate(zip(rows, spec['steps']), 1):
        expectations = step['expect'].copy()
        if render:
            expectations['visual.target_lanes'] = [row['game']['target']]
        for path, expected in expectations.items():
            value = row
            for key in path.split('.'):
                if not isinstance(value, dict) or key not in value:
                    raise ValueError(f'{name}: 快照缺少 {path}')
                value = value[key]
            if value != expected or isinstance(value, bool) != isinstance(expected, bool):
                failures.append(dict(step=number, path=path, expected=expected, actual=value))
    return dict(case=name, requirement=spec['requirement'], seed=spec['seed'], failures=failures)


def run(analyze: Callable, case: str = '') -> str:
    names = sorted(p.stem for p in CASES.glob('*.json'))
    missing = {entry[0] for entry in FAULTS.values()} - set(names)
    if not case and missing:
        raise ValueError(f'缺少基准：{sorted(missing)}')
    if not names or (case and case not in names):
        raise ValueError(f'基准不存在，已有：{names}')
    pt.REPORTS.mkdir(exist_ok=True)
    rows = [run_case(pt.ROOT, name, analyze, pt.REPORTS / f'golden_{name}.log')
            for name in ([case] if case else names)]
    passed = sum(not row['failures'] for row in rows)
    report = pt.REPORTS / 'golden.json'
    report.write_text(json.dumps(dict(passed=passed, cases=rows), ensure_ascii=False, indent=2))
    if passed != len(rows):
        raise RuntimeError(f'Golden {passed}/{len(rows)}：{[r for r in rows if r["failures"]]}')
    return f'Golden {passed}/{len(rows)}，{report}'


def mutation(analyze: Callable) -> str:
    pt.REPORTS.mkdir(exist_ok=True)
    rows = []
    with tempfile.TemporaryDirectory(prefix='lab-mutation-') as tmp:
        root = Path(tmp)
        for rel in ['project.godot', 'tools/godot.sh', 'tools/inputs.gd', 'tests/golden.gd',
                    'tests/arena.gd', 'tests/arena.tscn', 'tests/visual.gd']:
            (root / rel).parent.mkdir(exist_ok=True, parents=True)
            shutil.copy2(pt.ROOT / rel, root / rel)
        shutil.copytree(CASES, root / 'tests/golden/arena')
        path = root / 'tests/arena.gd'
        original = path.read_text()
        for fault, (case, field, before, after) in FAULTS.items():
            if original.count(before) != 1:
                raise RuntimeError(f'{fault}: 注入位置已变更，请审查样例')
            render = field == 'visual.target_lanes'
            path.write_text(original)
            control = pt.REPORTS / f'mutation_{fault}_control.log'
            if run_case(root, case, analyze, control, render)['failures']:
                raise RuntimeError(f'{case}: 隔离对照组已失败，不计入故障检出率')
            path.write_text(original.replace(before, after))
            row = run_case(root, case, analyze, pt.REPORTS / f'mutation_{fault}.log', render)
            detected = any(f['path'] == field for f in row['failures'])
            if render:
                # 空白图或逻辑状态变化不算正确检出这次纯渲染错位。
                detected = detected and all(f['path'] == field and f['actual'] == [(f['expected'][0] + 1) % 3]
                                            for f in row['failures'])
            row.update(fault=fault, detected=detected)
            rows.append(row)
    detected = sum(r['detected'] for r in rows)
    report = pt.REPORTS / 'mutation.json'
    report.write_text(json.dumps(dict(detected=detected, cases=rows), ensure_ascii=False, indent=2))
    if detected != len(rows):
        raise RuntimeError(f'漏检：{[r["fault"] for r in rows if not r["detected"]]}')
    return f'故障检出 {detected}/{len(rows)}，{report}'
