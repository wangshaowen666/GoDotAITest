"""Sample-specific acceptance tests, separate from the runtime and generic driver."""
import json
from pathlib import Path
import shutil
import subprocess
from contextlib import contextmanager
from typing import Callable, Iterator, Optional

import playtest as pt


def require(ok: bool, message: str) -> None:
    if not ok:
        raise RuntimeError(message)


def check_capture(record: str, samples: list) -> None:
    # 相邻采样的间隔无法暴露整组偏移，须按绝对帧号比对两个独立产物。
    events = pt.REPLAYS / record / 'events.jsonl'
    with events.open() as stream:
        checkpoints = {row['frame']: row['state'] for row in map(json.loads, stream) if 'state' in row}
    for sample in samples:
        snapshot = sample['state']
        frame = snapshot['frame']
        expected = {key: snapshot[key] for key in ('scene', 'game')}
        require(frame in checkpoints, f'采集帧 {frame} 缺少同帧录制检查点')
        require(checkpoints[frame] == expected,
                f'帧 {frame} 的录制与采集状态不同：{checkpoints[frame]} / {expected}')


def regress(start: Callable, send: Callable, analyze: Callable, check: Optional[Callable]) -> dict:
    pt.REPORTS.mkdir(exist_ok=True)
    report = pt.REPORTS / 'regression.json'
    results = {'passed': [], 'ok': False}
    targets = {}

    @contextmanager
    def session(**params) -> Iterator[str]:
        status = start(**params)
        try:
            yield status
        finally:
            send('stop')
            analyze(pt.OUT / 'game.log')

    def batch(*steps: dict) -> list:
        return json.loads(send('sequence', steps=pt.sequence(list(steps))))

    def check_hud(snapshot: dict) -> None:
        ui = snapshot['ui']
        expected = "HITS  %02d / 05" % snapshot['game']['score']
        require(ui['visible'] and ui['inside'] and ui['score'] == expected, f'HUD 错误：{snapshot}')

    def paused_shot(size: str) -> None:
        snapshot = json.loads(send('state'))
        check_hud(snapshot)
        require(snapshot['game']['phase'] == 'paused', '截图前关卡未暂停')
        shot = pt.REPORTS / f'arena_{size}.png'
        shutil.copyfile(send('screenshot'), shot)
        targets[str(shot)] = snapshot['game']['target']

    def key(name: str) -> dict:
        return dict(action='key', key=name)

    state = dict(action='state')
    try:
        if check is not None:
            check()
        results['passed'].append('1. 资源、脚本与启动')
        with session(probe=True):
            rows = batch(dict(action='key_down', key='Left'), state,
                         dict(action='key_up', key='Left'), state,
                         dict(action='hold', key='Space', frames=8),
                         dict(action='drag', x=10, y=10, x2=300, y2=200, frames=6),
                         dict(action='swipe', x=10, y=300, x2=510, y2=444, frames=7), state)
            require(rows[1]['held'] == ['Left'] and not rows[3]['held'], '按键状态错误')
            require(rows[-1]['game'] == dict(key='Space', key_frames=8, mouse='(300, 200)',
                    touch='(510, 444)', mouse_moves=6, touch_moves=7), f'输入未生效：{rows[-1]}')
            for bad, reason in [(dict(action='click', x=65000, y=0), '视口外'),
                                (dict(action='wait_until', path='game.key', value='Z', frames=2), '超时')]:
                try:
                    batch(dict(action='key_down', key='Left'), bad)
                except RuntimeError as exc:
                    require(reason in str(exc), str(exc))
                else:
                    raise RuntimeError('异常输入未被拒绝')
                require(not json.loads(send('state'))['held'], '失败后有残留按键')
        with session(arena=True, seed=42, record=True) as status:
            record = status.split('record=')[1]
            results['record'] = record
            rows = batch(key('Enter'), key('P'), state, dict(action='wait_frames', frames=6), state)
            require(rows[4]['frame'] - rows[2]['frame'] == 6, '等待帧数不准确')
            game = rows[2]['game']
            require(game['phase'] == 'paused' and game == rows[4]['game'], '暂停期间状态变化')
            paused_shot('1280x720')
            target = game['target']
            moves = [key('Right' if target > 1 else 'Left')] * abs(target - 1)
            before, captured, snapshot = batch(key('P'), *moves, key('Space'), state,
                                               dict(action='capture', frames=24, interval=2), state)[-3:]
            results['capture'] = captured
            manifest = Path(captured['manifest'])
            samples = json.loads(manifest.read_text())['samples']
            frames = [item['state']['frame'] for item in samples]
            require(snapshot['frame'] == before['frame'] + 24 and
                    frames == list(range(before['frame'], snapshot['frame'], 2)), '采集帧号异常')
            for item in samples:
                check_hud(item['state'])
                targets[str(manifest.parent / item['file'])] = item['state']['game']['target']
            hit = snapshot['game']
            require(hit['score'] == 1 and hit['player']['lane'] == target, f'移动或命中失败：{hit}')
            results['passed'].append('2. 连续输入、移动与命中')
            rows = batch(dict(action='time_scale', scale=4),
                         dict(action='wait_until', path='game.player.hp', value=2, frames=45),
                         key('P'), state)
            require(rows[-1]['game']['player']['hp'] == 2, '未停在 2 点生命')
            paused_shot('damaged')
            rows = batch(key('P'), dict(action='wait_until', path='game.phase', value='lost', frames=90),
                         dict(action='time_scale', scale=1), key('R'), state)
            require(rows[1]['game']['player']['hp'] == 0, '失败时生命非零')
            new = rows[-1]['game']
            require(new['phase'] == 'playing' and new['player']['hp'] == 3 and new['score'] == 0,
                    '重新开始后状态未重置')
            for i in range(5):
                diff = new['target'] - new['player']['lane']
                moves = [key('Right' if diff > 0 else 'Left')] * abs(diff)
                new = batch(*moves, key('Space'), state)[-1]['game']
                require(new['score'] == i + 1, '未命中预期目标')
            require(new['phase'] == 'won', '未胜利')
            check_hud(json.loads(send('state')))
            send('screenshot')
        check_capture(record, samples)
        results['matched_frames'] = frames
        results['replay'] = pt.replay(record, analyze).splitlines()[-1]
        results['passed'].append('3. 开始、暂停恢复、伤害、失败、重开、胜利与回放')
        for size in ('960x600', '960x720', '1600x720'):
            with session(arena=True, seed=42, resolution=size):
                other = batch(key('Enter'), key('P'), state)[-1]['game']
                require(other['target'] == target, '相同种子首次目标不一致')
                paused_shot(size)
        (pt.REPORTS / 'targets.json').write_text(json.dumps(targets, indent=2))
        visual = pt.REPORTS / 'visual.log'
        with visual.open('w') as log:
            proc = subprocess.run([pt.ROOT / 'tools/godot.sh', '--headless', '--script', 'res://tests/visual.gd'],
                                  stdout=log, stderr=subprocess.STDOUT, timeout=10)
        analyze(visual)
        require(not proc.returncode, '视觉检查异常退出')
        results['target_checks'] = len(targets)
        results['passed'].append('4. 四种分辨率、HUD 显示、目标道路与同帧状态一致性')
        pt.bot(100, 42, analyze, 'all')
        results['bot'] = json.loads((pt.REPORTS / 'bot.json').read_text())['summary']
        results['strategies'] = json.loads((pt.REPORTS / 'bot_summary.json').read_text())
        results['passed'].append('5. 四策略各百局、残留节点、异常输入与耗时')
        results['ok'] = True
    except Exception as exc:
        results['error'] = str(exc)
        raise
    finally:
        report.write_text(json.dumps(results, ensure_ascii=False, indent=2))
    return results
