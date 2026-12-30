"""Project-local MCP stdio adapter. The game itself never loads Python or MCP."""
import base64
import json
import subprocess
import sys

import lab

TOOL = {
    'name': 'godot_control',
    'description': ('Control this Godot project only. start/restart default to the main scene; '
                    'probe=true opens an isolated input test. click/touch take viewport x,y; '
                    'key takes a Godot key name, e.g. Space. tree inspects live nodes. '
                    'screenshot returns PNG. logs highlights errors. check runs headless, '
                    'test opens and closes the input probe. stop affects only this session.'),
    'inputSchema': {
        'type': 'object', 'required': ['action'], 'additionalProperties': False,
        'properties': {
            'action': {'type': 'string', 'enum': lab.ACTIONS},
            'probe': {'type': 'boolean'}, 'key': {'type': 'string'},
            'x': {'type': 'integer'}, 'y': {'type': 'integer'},
        },
    },
}


def call(params: dict) -> dict:
    args = params.get('arguments', {})
    if params.get('name') != TOOL['name'] or not isinstance(args, dict):
        raise ValueError('Unknown tool or invalid arguments')
    if 'action' not in args or args.keys() - TOOL['inputSchema']['properties'].keys():
        raise ValueError('Invalid arguments')
    try:
        result = lab.run(**args)
        content = [{'type': 'text', 'text': result}]
        if args['action'] in ('screenshot', 'test'):
            data = base64.b64encode(lab.SHOT.read_bytes()).decode('ascii')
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
