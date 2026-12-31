"""Project-local MCP stdio adapter. The game itself never loads Python or MCP."""
import base64
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import lab

TOOL = {
    'name': 'godot_control',
    'description': ('Control this Godot project only. start/restart default to the main scene; '
                    'probe=true opens an isolated input test. click/touch take viewport x,y; '
                    'key takes a Godot key name, e.g. Space. tree inspects live nodes. '
                    'screenshot returns PNG. logs highlights errors. check runs headless, '
                    'test runs the input probe; regress checks all five layers. arena=true selects '
                    'test gameplay. state returns game data. key_down/key_up/hold take key; '
                    'drag/swipe take x,y,x2,y2. frames controls duration or wait_frames; '
                    'wait_until takes path (game.phase), value and optional timeout frames. '
                    'sequence takes steps. time_scale takes scale. seed sets global RNG. '
                    'start with seed and record=true; stop then replay with record=<id>. '
                    'bot accepts runs, strategy and seed. capture takes frames and interval. '
                    'golden takes an optional case. mutation checks isolated faults. '
                    'verify accepts level quick/full/release and scope auto/game/lab/all. stop only affects this session.'),
    'inputSchema': {
        'type': 'object', 'required': ['action'], 'additionalProperties': False,
        'properties': {
            'action': {'type': 'string', 'enum': lab.ACTIONS},
            'probe': {'type': 'boolean'}, 'key': {'type': 'string'},
            'x': {'type': 'integer'}, 'y': {'type': 'integer'},
            'x2': {'type': 'integer'}, 'y2': {'type': 'integer'},
            'arena': {'type': 'boolean'}, 'frames': {'type': 'integer', 'minimum': 1, 'maximum': 1800},
            'scale': {'type': 'number', 'minimum': 0.1, 'maximum': 8},
            'seed': {'type': 'integer', 'minimum': 0, 'maximum': 2147483647},
            'path': {'type': 'string'}, 'value': {'type': ['number', 'string', 'boolean', 'null']},
            'record': {'type': ['boolean', 'string']}, 'runs': {'type': 'integer', 'minimum': 1, 'maximum': 1000},
            'interval': {'type': 'integer', 'minimum': 1, 'maximum': 600},
            'case': {'type': 'string'}, 'strategy': {'type': 'string', 'enum': lab.pt.STRATEGIES + ('all',)},
            'scope': {'type': 'string', 'enum': ['auto', 'game', 'lab', 'all']},
            'level': {'type': 'string', 'enum': ['quick', 'full', 'release']},
            'steps': {'type': 'array', 'minItems': 1, 'maxItems': 128,
                      'items': {'type': 'object', 'required': ['action'],
                                'properties': {'action': {'type': 'string', 'enum': lab.pt.STEPS}}}},
        },
    },
}


def verify_fresh(level: str = 'quick', scope: str = 'auto') -> str:
    # 子进程独占项目锁；隔离 pyc，避免同秒等长修改仍加载上次的适配器或依赖。
    with tempfile.TemporaryDirectory(prefix='lab-verify-') as cache:
        proc = subprocess.run([sys.executable, '-B', '-X', 'pycache_prefix=' + cache,
                               str(lab.ROOT / 'tools/lab.py'), 'verify', f'--level={level}', f'--scope={scope}'],
                              cwd=lab.ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, timeout=390)
    if proc.returncode:
        raise RuntimeError(proc.stdout.strip() or f'验收进程退出 {proc.returncode}')
    return proc.stdout.strip()


def call(params: dict) -> dict:
    args = params.get('arguments', {})
    if params.get('name') != TOOL['name'] or not isinstance(args, dict):
        raise ValueError('Unknown tool or invalid arguments')
    if 'action' not in args or args.keys() - TOOL['inputSchema']['properties'].keys():
        raise ValueError('Invalid arguments')
    try:
        if args['action'] == 'verify':
            result = verify_fresh(args.get('level', 'quick'), args.get('scope', 'auto'))
        else:
            result = lab.run(**args)
        content = [{'type': 'text', 'text': result}]
        if args['action'] in ('screenshot', 'test', 'capture'):
            image = lab.SHOT
            if args['action'] == 'capture':
                image = Path(json.loads(result)['sheet']).resolve()
                if image.parent.parent != lab.OUT / 'captures' or image.name != 'sheet.png':
                    raise ValueError('无效采集路径')
            data = base64.b64encode(image.read_bytes()).decode('ascii')
            content.append({'type': 'image', 'mimeType': 'image/png', 'data': data})
        return {'content': content}
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        return {'isError': True, 'content': [{'type': 'text', 'text': str(exc)}]}


def respond(request: dict) -> dict:
    method = request.get('method')
    params = request.get('params', {})
    if method == 'initialize':
        version = params.get('protocolVersion')
        if version not in ('2024-11-05', '2025-03-26', '2025-06-18', '2025-11-25'):
            version = '2025-11-25'
        return {'protocolVersion': version, 'capabilities': {'tools': {}},
                'serverInfo': {'name': 'godot_lab', 'version': '1.0.0'}}
    if method == 'ping':
        return {}
    if method == 'tools/list':
        return {'tools': [TOOL]}
    if method == 'tools/call':
        return call(params)
    raise NotImplementedError(method)


if __name__ == '__main__':
    for line in sys.stdin:
        reply = {'jsonrpc': '2.0', 'id': None}
        try:
            request = json.loads(line)
            if 'id' not in request:
                continue
            reply['id'] = request['id']
            reply['result'] = respond(request)
        except NotImplementedError as exc:
            reply['error'] = {'code': -32601, 'message': str(exc)}
        except (AttributeError, TypeError, ValueError) as exc:
            reply['error'] = {'code': -32602, 'message': str(exc)}
        print(json.dumps(reply), flush=True)
