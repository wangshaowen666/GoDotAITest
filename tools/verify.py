"""One run, one evidence set. Never infer success from a previous report."""
from datetime import datetime, timezone
import json
import os
import shutil
import subprocess
import time
from typing import Callable, Optional

import playtest as pt

LEVELS = ('quick', 'full', 'release')
SCOPES = ('auto', 'game', 'lab', 'all')


def resolve(level: str, scope: str, is_game: bool) -> str:
    if level not in LEVELS or scope not in SCOPES:
        raise ValueError('未知验收级别或范围')
    if scope == 'auto':
        scope = ('all' if level == 'release' else 'game') if is_game else 'lab'
    if not is_game and scope != 'lab':
        raise ValueError('母工程只支持 lab，不能用样例代替游戏验收')
    if is_game and level == 'release' and scope != 'all':
        raise ValueError('交付验收须覆盖两套测试，请使用 --scope all 或省略 --scope')
    return scope


def project_type() -> str:
    path = pt.ROOT / 'tools/project.json'
    if not path.is_file():
        raise ValueError('缺少 tools/project.json，不能推断项目身份')
    config = json.loads(path.read_text())
    role = config.get('project_type') if isinstance(config, dict) else None
    if role not in ('template', 'game'):
        raise ValueError('tools/project.json 的 project_type 必须是 template 或 game')
    return role


def revision() -> str:
    if not (pt.ROOT / '.git').exists():
        return '无 Git 元数据的工作副本'
    head = subprocess.check_output(['git', 'rev-parse', '--short', 'HEAD'], cwd=pt.ROOT, text=True)
    dirty = subprocess.check_output(['git', 'status', '--porcelain'], cwd=pt.ROOT)
    return head.strip() + (' + 未提交改动' if dirty else '')


def save(summary: dict) -> str:
    lines = ['# GameplayLab 验收 · ' + summary['level'], '',
             f"{summary['status']} · {summary['started_utc']} UTC · {summary['revision']}", '',
             f"项目：{summary['project_type']} · 请求：{summary['requested_scope']} · 实际：{summary['scope'] or '未执行'}", '',
             'LAB 样例不代表正式玩法；桌面验收不代表真机通过。', '',
             '| 检查 | 状态 | 耗时（秒） |', '| --- | --- | ---: |']
    for item in summary['checks']:
        lines.append(f"| {item['name']} | {item['status']} | {item.get('seconds', '—')} |")
    lines.extend(['', '种子配置：' + summary['seeds'], ''])
    if 'regression' in summary:
        reg = summary['regression']
        lines.extend([reg['replay'], '', f"[连续截图]({reg['capture']['sheet']})", '',
                      '| Bot | 完成 | 胜 | 负 | 卡死 | 节点残留 | 违规 | P50 / P95 模拟秒 |',
                      '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |'])
        for row in reg['strategies']:
            lines.append(f"| {row['strategy']} | {row['completed']} | {row['wins']} | {row['losses']} | "
                         f"{row['stalls']} | {row['leaks']} | {row['violations']} | "
                         f"{row['p50_elapsed']} / {row['p95_elapsed']} |")
    lines.append('')
    for item in summary['checks']:
        if 'detail' in item:
            lines.append(f"- {item['name']}：{item['detail']}")
    if summary['evidence']:
        links = [f'[{name}]({summary["id"]}/{name})' for name in summary['evidence']]
        lines.extend(['', '本轮明细：' + ' · '.join(links), ''])
    text = '\n'.join(lines)
    data = json.dumps(summary, indent=2, ensure_ascii=False)
    bases = ['verification']
    if summary['scope']:
        bases.append('verification_' + summary['scope'])
    for base in bases:
        (pt.REPORTS / (base + '.json')).write_text(data)
        (pt.REPORTS / (base + '.md')).write_text(text)
    (pt.REPORTS / summary['id'] / 'summary.json').write_text(data)
    return text


def stages_for(level: str, scope: str) -> list:
    include_lab = scope in ('lab', 'all')
    stages = [('base', '基础检查' + (' + LAB 短测' if include_lab else ''))]
    if scope in ('game', 'all'):
        stages.append(('game', '正式游戏 · ' + level))
    if include_lab and level != 'quick':
        stages.extend([('golden', 'LAB Golden'), ('regress', 'LAB 交互、视觉、回放与四策略')])
    if level == 'release':
        stages.extend([('mutation', 'LAB 隔离故障注入'), ('apk', 'Debug APK 构建、验签与资源排除')])
    return [dict(key=k, name=n, status='跳过') for k, n in stages]


def verify(level: str, start: Callable, send: Callable, analyze: Callable, check: Callable,
           scope: str = 'auto', running: Optional[Callable] = None) -> str:
    now = datetime.now(timezone.utc)
    directory = pt.REPORTS / now.strftime('verify-%Y%m%dT%H%M%S%fZ')
    directory.mkdir(parents=True)
    summary = dict(id=directory.name, pid=os.getpid(), revision='未知', level=level,
                   requested_scope=scope, scope=None, project_type='未知',
                   started_utc=now.strftime('%Y-%m-%d %H:%M:%S'), seeds='未执行',
                   status='运行中', evidence=[], checks=[])
    try:
        summary['revision'] = revision()
        summary['project_type'] = project_type()
        is_game = summary['project_type'] == 'game'
        scope = resolve(level, scope, is_game)
        summary['checks'] = stages_for(level, scope)
        adapter = (pt.ROOT / 'tools/game_verify.py').is_file()
        if not is_game and adapter:
            raise ValueError('发现游戏适配器但工程身份是 template，请核对 tools/project.json')
        if scope in ('game', 'all') and not adapter:
            raise ValueError('缺少 tools/game_verify.py；空白工程请仅运行 ./tools/check.sh，不能用 LAB 代替游戏验收')
        if running and running():
            raise RuntimeError('请先停止当前调试会话')
    except Exception as exc:
        if not summary['checks']:
            summary['checks'] = stages_for(level, 'all')
        summary['checks'].insert(0, dict(key='preflight', name='验收前置条件', status='失败', detail=str(exc)))
        summary['status'] = '失败'
        raise RuntimeError(save(summary)) from exc
    summary['scope'] = scope
    include_lab = scope in ('lab', 'all')
    seeds = []
    if scope != 'lab':
        seeds.append('正式游戏见本轮适配器输出')
    if include_lab:
        seeds.append('LAB 短测 42–44' + ('，基准按用例，图形 42，批量 42–141' if level != 'quick' else ''))
    summary['seeds'] = '；'.join(seeds)
    for item in summary['checks']:
        item['status'] = '运行中'
        save(summary)
        began = time.monotonic()
        files = []
        key = item['key']
        try:
            if key == 'base':
                item['detail'] = check(include_lab).strip()
            elif key == 'game':
                # 已持有项目会话锁。适配器只能调用内部操作，不得再开 lab.run 或抢锁。
                from game_verify import verify_game
                result = verify_game(level, directory)
                if not isinstance(result, dict) or result.get('passed') is not True:
                    raise RuntimeError('正式游戏适配器未明确通过')
                if not isinstance(result.get('detail'), str) or not result['detail'].strip():
                    raise RuntimeError('正式游戏适配器未说明实际覆盖范围')
                (directory / 'game.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
                summary['evidence'].append('game.json')
                item['detail'] = result['detail']
            elif key == 'golden':
                import golden
                item['detail'] = golden.run(analyze).split('，')[0]
                files = ['golden.json']
            elif key == 'regress':
                from regression import regress
                summary['regression'] = regress(start, send, analyze, None)
                files = ['regression.json', 'bot_summary.json']
            elif key == 'mutation':
                import golden
                item['detail'] = golden.mutation(analyze).split('，')[0]
                files = ['mutation.json']
            elif key == 'apk':
                proc = subprocess.run([pt.ROOT / 'tools/android.sh', '_release', directory.name], cwd=pt.ROOT,
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=150)
                if proc.returncode:
                    raise RuntimeError(proc.stdout[-1800:])
                item['detail'] = proc.stdout.strip().splitlines()[-1]
            for name in files:
                shutil.copyfile(pt.REPORTS / name, directory / name)
                summary['evidence'].append(name)
            item['status'] = '通过'
        except (Exception, SystemExit) as exc:
            item.update(status='失败', detail=str(exc))
            summary['status'] = '失败'
        item['seconds'] = round(time.monotonic() - began, 2)
        if summary['status'] == '失败':
            raise RuntimeError(save(summary))
    summary['status'] = '通过'
    return save(summary)
