"""Generic scope and fail-closed delivery contract; no editor or build required."""
import json
import os
import shutil
import subprocess
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import playtest as pt
import verify


class ScopeTest(unittest.TestCase):
    def test_default_and_invalid_scopes(self):
        for level in verify.LEVELS:
            self.assertEqual(verify.resolve(level, 'auto', False), 'lab')
            with self.assertRaises(ValueError):
                verify.resolve(level, 'game', False)
        self.assertEqual(verify.resolve('full', 'auto', True), 'game')
        self.assertEqual(verify.resolve('full', 'lab', True), 'lab')
        self.assertEqual(verify.resolve('release', 'auto', True), 'all')
        for scope in ('lab', 'game', 'invalid'):
            with self.assertRaises(ValueError):
                verify.resolve('release', scope, True)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / 'tools').mkdir()
        (root / 'tools/game_verify.py').touch()
        (root / 'tools/project.json').write_text('{"project_type": "game"}')
        self.game = Mock(return_value={'passed': True, 'detail': 'fixture'})
        self.check = Mock(return_value='base')
        patches = [patch.multiple(pt, ROOT=root, REPORTS=root / 'reports'),
                   patch.dict(sys.modules, game_verify=types.SimpleNamespace(verify_game=self.game),
                              regression=None, golden=None)]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def test_scopes_are_isolated(self):
        verify.verify('full', None, None, None, self.check)
        self.check.assert_called_once_with(False)
        self.game.assert_called_once()
        summary = json.loads((pt.REPORTS / 'verification_game.json').read_text())
        self.assertEqual([s['key'] for s in summary['checks']], ['base', 'game'])
        verify.verify('quick', None, None, None, self.check, 'lab')
        self.check.assert_called_with(True)
        self.game.assert_called_once()
        self.assertEqual(json.loads((pt.REPORTS / 'verification_game.json').read_text()), summary)

    def test_missing_adapter_never_downgrades(self) -> None:
        verify.verify('quick', None, None, None, self.check)
        previous = (pt.REPORTS / 'verification_game.json').read_text()
        (pt.ROOT / 'tools/game_verify.py').unlink()
        self.check.reset_mock()
        for level in verify.LEVELS:
            with self.assertRaisesRegex(RuntimeError, '缺少 tools/game_verify.py'):
                verify.verify(level, None, None, None, self.check)
            report = json.loads((pt.REPORTS / 'verification.json').read_text())
            self.assertEqual(report['requested_scope'], 'auto')
            self.assertIsNone(report['scope'])
            self.assertEqual(report['status'], '失败')
            self.assertTrue(all(c['status'] == '跳过' for c in report['checks'][1:]))
            self.assertEqual(json.loads((pt.REPORTS / report['id'] / 'summary.json').read_text()), report)
        self.check.assert_not_called()
        self.assertEqual((pt.REPORTS / 'verification_game.json').read_text(), previous)
        self.assertIn('实际：未执行', (pt.REPORTS / 'verification.md').read_text())
        verify.verify('quick', None, None, None, self.check, 'lab')
        self.check.assert_called_once_with(True)

    def test_bad_identity_and_request_fail_before_execution(self) -> None:
        config = pt.ROOT / 'tools/project.json'
        for role in ('template', 'typo'):
            config.write_text(json.dumps({'project_type': role}))
            with self.assertRaises(RuntimeError):
                verify.verify('release', None, None, None, self.check)
        config.unlink()
        with self.assertRaisesRegex(RuntimeError, '缺少 tools/project.json'):
            verify.verify('quick', None, None, None, self.check)
        config.write_text('{"project_type":"template"}')
        (pt.ROOT / 'tools/game_verify.py').unlink()
        for scope in ('game', 'all', 'bad'):
            with self.assertRaises(RuntimeError):
                verify.verify('full', None, None, None, self.check, scope)
            report = json.loads((pt.REPORTS / 'verification.json').read_text())
            self.assertEqual(report['requested_scope'], scope)
            self.assertEqual(report['checks'][0]['status'], '失败')
        self.check.assert_not_called()

    def test_game_failure_prevents_delivery(self):
        self.game.return_value = {'passed': False}
        with patch('verify.subprocess.run') as build, self.assertRaises(RuntimeError):
            verify.verify('release', None, None, None, self.check)
        build.assert_not_called()
        report = json.loads((pt.REPORTS / 'verification_all.json').read_text())
        self.assertEqual(report['status'], '失败')
        self.assertEqual([s['status'] for s in report['checks']], ['通过', '失败'] + ['跳过'] * 4)
        self.assertEqual(report['evidence'], [])


class EntryPointTest(unittest.TestCase):
    def test_mcp_uses_fresh_cli_and_fresh_dependencies(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            tools = root / 'tools'
            tools.mkdir()
            for name in ('godot_mcp.py', 'lab.py', 'verify.py', 'playtest.py'):
                shutil.copy2(pt.ROOT / 'tools' / name, tools / name)
            (tools / 'project.json').write_text('{"project_type":"game"}')
            check = tools / 'check.sh'
            check.write_text('#!/bin/sh\necho base\n')
            check.chmod(0o755)
            adapter = tools / 'game_verify.py'
            dependency = tools / 'rules.py'
            dependency.write_text('ok = 1\n')
            adapter.write_text('from rules import ok\ndef verify_game(level, directory):\n'
                               '    return dict(passed=bool(ok), detail="first")\n')
            # 固定时间戳和长度，普通解释器可复用旧 pyc，验收必须以磁盘源码为准。
            stamp = (1700000000, 1700000000)
            os.utime(dependency, stamp)
            subprocess.run([sys.executable, '-m', 'py_compile', str(dependency)], check=True)
            with subprocess.Popen([sys.executable, tools / 'godot_mcp.py'], cwd=root,
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as proc:
                def call() -> dict:
                    request = dict(jsonrpc='2.0', id=1, method='tools/call',
                                   params=dict(name='godot_control', arguments=dict(action='verify', scope='game')))
                    proc.stdin.write(json.dumps(request) + '\n')
                    proc.stdin.flush()
                    return json.loads(proc.stdout.readline())['result']

                self.assertIn('first', call()['content'][0]['text'])
                dependency.write_text('ok = 0\n')
                os.utime(dependency, stamp)
                self.assertTrue(call()['isError'])
                adapter.write_text('def verify_game(level, directory):\n    return dict(passed=True, detail="updated")\n')
                self.assertIn('updated', call()['content'][0]['text'])
                proc.stdin.close()
                proc.wait(timeout=5)

    def test_android_standalone_and_release(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tools = root / 'tools'
            tools.mkdir()
            shutil.copy2(pt.ROOT / 'tools/android.sh', tools / 'android.sh')
            check = tools / 'check.sh'
            check.write_text('#!/bin/sh\necho check >> builds/calls\nexit 23\n')
            check.chmod(0o755)
            reports = root / 'builds/reports'
            reports.mkdir(parents=True)
            result = subprocess.run([tools / 'android.sh', 'build'], cwd=root)
            self.assertEqual(result.returncode, 23)
            summary = dict(pid=os.getpid(), id='test', level='release', status='运行中',
                           checks=[dict(key='base', status='通过'), dict(key='apk', status='运行中')])
            (reports / 'verification.json').write_text(json.dumps(summary))
            for run, message in [('stale', '无有效'), ('test', '请检查 Godot')]:
                result = subprocess.run([tools / 'android.sh', '_release', run], cwd=root, text=True,
                                        capture_output=True, env={**os.environ, 'GODOT_ANDROID_SDK': tmp})
                self.assertIn(message, result.stderr)
            self.assertEqual((root / 'builds/calls').read_text().splitlines(), ['check'])


if __name__ == '__main__':
    unittest.main()
