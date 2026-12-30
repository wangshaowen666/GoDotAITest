"""One run, one evidence set. Never infer success from a previous report."""
from datetime import datetime, timezone
import json
import shutil
import subprocess
import time
from typing import Callable

import golden
import playtest as pt
from regression import regress

LEVELS = ('quick', 'full', 'release')


def revision() -> str:
    if not (pt.ROOT / '.git').exists():
        return '无 Git 元数据的工作副本'
    head = subprocess.check_output(['git', 'rev-parse', '--short', 'HEAD'], cwd=pt.ROOT, text=True)
    dirty = subprocess.check_output(['git', 'status', '--porcelain'], cwd=pt.ROOT)
    return head.strip() + (' + 未提交改动' if dirty else '')


def save(summary: dict) -> str:
    lines = ['# GameplayLab 验收 · ' + summary['level'], '',
             f"{summary['status']} · {summary['started_utc']} UTC · {summary['revision']}", '',
             '范围：母工程工具及独立测试关卡，不代表正式玩法或真机验收。', '',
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
    (pt.REPORTS / 'verification.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    (pt.REPORTS / 'verification.md').write_text(text)
    return text


def verify(level: str, start: Callable, send: Callable, analyze: Callable, check: Callable) -> str:
    if level not in LEVELS:
        raise ValueError('验收等级应为 quick、full 或 release')
    now = datetime.now(timezone.utc)
    directory = pt.REPORTS / now.strftime('verify-%Y%m%dT%H%M%S%fZ')
    directory.mkdir(parents=True)
    stages = [('无界面检查', 'quick'), ('Golden', 'full'), ('交互、视觉、回放与四策略', 'full'),
              ('隔离故障注入', 'release'), ('Debug APK 构建、验签与资源排除', 'release')]
    summary = dict(id=directory.name, revision=revision(), level=level, started_utc=now.strftime('%Y-%m-%d %H:%M:%S'),
                   seeds='短测 42–44' + ('，基准按用例，图形 42，批量 Bot 42–141' if level != 'quick' else ''),
                   status='运行中', evidence=[], checks=[dict(name=name, status='跳过') for name, _ in stages])
    for index, (_, scope) in enumerate(stages):
        if LEVELS.index(scope) > LEVELS.index(level):
            break
        item = summary['checks'][index]
        item['status'] = '运行中'
        save(summary)
        began = time.monotonic()
        files = []
        try:
            if index == 0:
                item['detail'] = check().strip()
            elif index == 1:
                item['detail'] = golden.run(analyze).split('，')[0]
                files = ['golden.json']
            elif index == 2:
                reg = regress(start, send, analyze, None)
                summary['regression'] = reg
                files = ['regression.json', 'bot_summary.json']
            elif index == 3:
                item['detail'] = golden.mutation(analyze).split('，')[0]
                files = ['mutation.json']
            else:
                proc = subprocess.run([pt.ROOT / 'tools/android.sh', 'build'], cwd=pt.ROOT,
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=150)
                if proc.returncode:
                    raise RuntimeError(proc.stdout[-1800:])
                item['detail'] = proc.stdout.strip().splitlines()[-1]
            for name in files:
                shutil.copyfile(pt.REPORTS / name, directory / name)
                summary['evidence'].append(name)
            item['status'] = '通过'
        except Exception as exc:
            item.update(status='失败', detail=str(exc))
            summary['status'] = '失败'
        item['seconds'] = round(time.monotonic() - began, 2)
        if summary['status'] == '失败':
            raise RuntimeError(save(summary))
    summary['status'] = '通过'
    return save(summary)
