"""Run from the mother repository with `python3 tests/test_new_game.py`."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import new_game


class NewGameTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix='GameDemos test ')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def invoke(self, *args: str, fail: bool = False, **env: str) -> None:
        result = subprocess.run([ROOT / 'tools/new_game.sh', *args, '--root', self.root],
                                text=True, capture_output=True, cwd=self.root, env={**os.environ, **env})
        self.assertEqual(result.returncode != 0, fail, result.stdout + result.stderr)

    def assert_light_context(self, guide: str, progress: str) -> None:
        # 用字符预算防止规则和快照再次膨胀，不依赖某个模型的分词器。
        self.assertLessEqual(len(guide), 1000)
        self.assertLessEqual(len(progress), 600)
        self.assertLessEqual(len(progress.splitlines()), 12)
        for phrase in ('接手项目', '全面了解项目', '交接项目'):
            self.assertEqual(guide.count(phrase), 1)
        for phrase in ('默认不巡检', '严格只读', 'docs/PROGRESS.md', 'LAB-*', '提交、推送分别需授权'):
            self.assertIn(phrase, guide)
        self.assertNotIn('开始任务先读', guide)
        self.assertNotIn('首次处理项目任务时先自行恢复上下文', guide)

    def test_mother_context(self) -> None:
        self.assert_light_context((ROOT / 'AGENTS.md').read_text(), (ROOT / 'docs/PROGRESS.md').read_text())

    def test_no_overwrite_or_partial_game(self) -> None:
        self.invoke('Preview', '--dry-run', '--codex', '--github', 'demo')
        self.invoke('../escape', fail=True)
        self.invoke('Missing', '--tag', 'v9999.0.0', fail=True)
        self.invoke('Invalid', '--package', 'com.wangshaowen.gameplaylab', fail=True)
        self.invoke('Broken', fail=True, GODOT_BIN='/usr/bin/false')
        self.assertEqual(list(self.root.iterdir()), [])
        guard = self.root / 'Existing'
        guard.mkdir()
        (guard / 'data').write_text('keep')
        self.invoke('Existing', fail=True)
        self.assertEqual((guard / 'data').read_text(), 'keep')

    def test_default_template(self) -> None:
        name = 'Sample-Default'
        self.invoke(name)
        game = self.root / name
        git = new_game.git
        self.assertEqual(git(game, 'rev-parse', 'HEAD^'), git(ROOT, 'rev-parse', new_game.DEFAULT_TAG + '^{commit}'))
        self.assertEqual(git(game, 'status', '--porcelain'), '')
        self.assertEqual(json.loads(git(game, 'show', 'HEAD:tools/project.json')), {'project_type': 'game'})
        self.assertEqual(git(game, 'diff', 'HEAD^', '--', 'scenes', 'scripts', 'tests', '.codex'), '')
        guide = git(game, 'show', 'HEAD:AGENTS.md')
        self.assertIn(new_game.DEFAULT_TAG, guide)
        self.assert_light_context(guide, git(game, 'show', 'HEAD:docs/PROGRESS.md'))
        self.assertEqual(git(game, 'show', 'HEAD:README.md').count('## Codex 协作速查'), 1)

    def test_template_and_first_push(self) -> None:
        name = 'Sample-Blank'
        self.invoke(name, '--tag', 'v1.0.0', '--title', '空白样本')
        game = self.root / name
        git = new_game.git
        self.assertEqual(git(game, 'rev-parse', 'HEAD^'), git(ROOT, 'rev-parse', 'lab/v1.0.0^{commit}'))
        self.assertEqual(git(game, 'branch', '--show-current'), 'main')
        self.assertEqual(git(game, 'status', '--porcelain'), '')
        self.assertEqual(json.loads(git(game, 'show', 'HEAD:tools/project.json')), {'project_type': 'game'})
        self.assertEqual(git(game, 'remote'), 'upstream')
        self.assertEqual(git(game, 'remote', 'get-url', '--push', 'upstream'), 'DISABLED')
        config = (game / 'project.godot').read_text()
        self.assertIn('config/name="空白样本"', config)
        self.assertIn('config/custom_user_dir_name="GameDemos/Sample-Blank"', config)
        self.assertIn('com.wangshaowen.game.sample_blank', (game / 'export_presets.cfg').read_text())
        self.assertIn('builds/Sample-Blank.apk', (game / 'tools/android.sh').read_text())
        self.assertEqual(git(game, 'diff', 'HEAD^', '--', 'scenes', 'scripts', 'tests', '.codex'), '')
        guide = git(game, 'show', 'HEAD:AGENTS.md')
        self.assertTrue(guide.startswith('# Sample-Blank\n'))
        self.assertIn('GameplayLab `lab/v1.0.0`', guide)
        progress = git(game, 'show', 'HEAD:docs/PROGRESS.md')
        self.assert_light_context(guide, progress)
        self.assertIn('玩法待确认', progress)
        self.assertNotIn('母工程只维护', guide)
        self.assertNotIn('创建器', progress)
        self.assertNotIn('## Codex 协作速查', guide)
        manual = git(game, 'show', 'HEAD:README.md')
        self.assertEqual(manual.count('## Codex 协作速查'), 1)
        self.assertIn('全面了解项目', manual)
        self.assertIn('## Android 调试包', manual)
        for path in (game / 'docs').glob('*.md'):
            self.assertIn(name, path.read_text())
        remote = self.root / 'origin.git'
        git(self.root, 'init', '-q', '--bare', str(remote))
        with patch.object(new_game, 'create_private_repo', return_value=str(remote)):
            new_game.publish(game, 'demo')
        self.assertEqual(git(game, 'rev-parse', '--abbrev-ref', '@{u}'), 'origin/main')
        self.assertEqual(git(remote, 'rev-parse', 'refs/heads/main'), git(game, 'rev-parse', 'HEAD'))

    def test_github_private_only(self) -> None:
        with patch('subprocess.run') as auth, patch('http.client.HTTPSConnection') as connection:
            auth.return_value.returncode = 0
            auth.return_value.stdout = 'password=TEST_ONLY'
            client = connection.return_value
            response = client.getresponse.return_value
            response.status = 200
            response.read.return_value = b'{"login":"someone-else"}'
            with self.assertRaises(RuntimeError):
                new_game.create_private_repo('demo', 'Blank')
            self.assertEqual(client.request.call_count, 1)
            response.read.return_value = b'{"login":"demo"}'
            created = Mock(status=201)
            created.read.return_value = b'{"private":true,"full_name":"demo/Blank"}'
            client.getresponse.side_effect = [response, created]
            self.assertEqual(new_game.create_private_repo('demo', 'Blank'), 'https://github.com/demo/Blank.git')
            method, path, body = client.request.call_args.args[:3]
            self.assertEqual((method, path), ('POST', '/user/repos'))
            self.assertEqual(json.loads(body), {'name': 'Blank', 'private': True, 'auto_init': False})
            created.read.return_value = b'{"private":false,"full_name":"demo/Blank"}'
            client.getresponse.side_effect = [response, created]
            with self.assertRaises(RuntimeError):
                new_game.create_private_repo('demo', 'Blank')


if __name__ == '__main__':
    unittest.main()
