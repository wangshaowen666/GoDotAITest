"""Create a blank, independent Godot game from a committed GameplayLab tag."""
import argparse
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import Optional
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TAG = 'lab/v1.0.1'


def git(cwd: Path, *args: str) -> str:
    return subprocess.check_output(['git', *args], cwd=cwd, text=True).strip()


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog='./tools/new_game.sh', allow_abbrev=False,
        description='从本地发布标签创建独立 Godot 工程，不复制工作区改动。')
    parser.add_argument('name', help='英文项目标识，例如 Demo02-Orbit（同时作为目录名、仓库名）')
    parser.add_argument('--tag', '--version', default=DEFAULT_TAG, help=f'母工程标签，默认 {DEFAULT_TAG}')
    parser.add_argument('--root', type=Path, default=Path.home() / 'GameDemos', help='父目录，默认 ~/GameDemos')
    parser.add_argument('--title', help='Godot 和 Android 显示名，支持中文，默认使用项目标识')
    parser.add_argument('--package', help='自定义 Android 包名，例如 com.example.orbit')
    parser.add_argument('--github', metavar='OWNER', help='在本人 GitHub 账号下创建同名私有仓库，并首次推送 main')
    parser.add_argument('--codex', action='store_true', help='成功后使用 codex app 打开独立项目')
    parser.add_argument('--dry-run', action='store_true', help='仅检查参数并预览，不创建目录、不访问网络')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)*', args.name) or len(args.name) > 64:
        parser.error('项目标识须以英文字母开头，仅含英文、数字及分隔用的短横线，最多 64 位')
    if args.tag.startswith('v'):
        args.tag = 'lab/' + args.tag
    if not re.fullmatch(r'lab/v[0-9][A-Za-z0-9_.-]*', args.tag):
        parser.error(f'只接受已发布的 lab/v… 标签，如 {DEFAULT_TAG} 或 {DEFAULT_TAG[4:]}')
    if args.title is None:
        args.title = args.name
    if not args.title.strip() or not args.title.isprintable() or len(args.title) > 64 or re.search(r'["\\/]', args.title):
        parser.error('显示名须为 1–64 个可打印字符，不含双引号或路径分隔符')
    if args.package is None:
        args.package = 'com.wangshaowen.game.' + args.name.lower().replace('-', '_')
    if (not re.fullmatch(r'[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+', args.package)
            or args.package == 'com.wangshaowen.gameplaylab' or len(args.package) > 223):
        parser.error('Android 包名须分段、以小写字母开头，且不能与母工程相同')
    if args.github is not None and not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}', args.github):
        parser.error('请指定个人 GitHub 用户名')
    return args


def replace_once(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding='utf-8')
    if text.count(old) != 1:
        raise ValueError(f'模板不兼容：{path.name} 中未找到唯一的 {old}')
    path.write_text(text.replace(old, new), encoding='utf-8')


def session_guide(name: str, tag: str) -> str:
    # 只复制可共享的常驻规则，不拼接旧标签的启动流程或母工程专用内容。
    source = (ROOT / 'AGENTS.md').read_text(encoding='utf-8')
    sections = re.findall(r'<!-- shared:start -->(.*?)<!-- shared:end -->', source, re.S)
    if len(sections) != 1 or not sections[0].strip():
        raise ValueError('AGENTS.md 缺少共享规则区段')
    return (f'# {name}\n\n母版：GameplayLab `{tag}`。仅在本游戏仓库工作，'
            '`origin`（若有）为本作，`upstream` 仅供拉取。未确认玩法时不自行选题。\n\n'
            f'{sections[0].strip()}\n')


def session_intro() -> str:
    return (ROOT / 'tools/templates/game_session.md').read_text(encoding='utf-8')


def progress_snapshot(name: str, title: str, tag: str) -> str:
    return (f'# {title} · 当前快照\n\n'
            f'- 项目：`{name}`，基于 GameplayLab `{tag}`。\n'
            '- 阶段：空白主场景，玩法待确认；示例关卡不是产品需求。\n'
            '- 决策与阻塞：暂无已确认的玩法规则，待制作人提出方向。\n'
            '- 验证：初始化时仅执行基础检查，未验证正式玩法或真机。\n'
            '- 下一步：讨论核心体验，确认后再写设计与验收条件。\n')


def personalize(folder: Path, args: argparse.Namespace) -> None:
    name, title = args.name, args.title
    # 身份独立于验收适配器；旧母版创建的空白游戏也为将来升级保留声明。
    (folder / 'tools/project.json').write_text('{"project_type": "game"}\n', encoding='utf-8')
    replace_once(folder / 'project.godot', 'config/name="GameplayLab"',
                 f'config/name="{title}"\nconfig/use_custom_user_dir=true\n'
                 f'config/custom_user_dir_name="GameDemos/{name}"')
    preset = folder / 'export_presets.cfg'
    replace_once(preset, 'package/unique_name="com.wangshaowen.gameplaylab"', f'package/unique_name="{args.package}"')
    replace_once(preset, 'package/name="GameplayLab"', f'package/name="{title}"')
    for rel in ('export_presets.cfg', 'tools/android.sh', 'README.md'):
        replace_once(folder / rel, 'builds/GameplayLab.apk', f'builds/{name}.apk')
    (folder / 'AGENTS.md').write_text(session_guide(name, args.tag), encoding='utf-8')
    readme = folder / 'README.md'
    # 跳过只适用于母工程的创建说明，也避免新标签重复嵌入协作速查。
    intro, section, manual = readme.read_text(encoding='utf-8').partition('## 从零验证\n')
    paragraphs = intro.split('\n\n', 2)
    if not section or len(paragraphs) < 2:
        raise ValueError('模板不兼容：README.md 缺少环境说明或从零验证章节')
    environment = paragraphs[1].replace('2D 母工程', '2D 游戏工程')
    readme.write_text(f'# {title}\n\n基于 GameplayLab `{args.tag}`，Android 包名 `{args.package}`。'
                      ' `upstream` 指向母工程，仅用于拉取。\n\n'
                      f'{environment}\n\n' + session_intro() + '\n' + section + manual, encoding='utf-8')
    (folder / 'docs/PROGRESS.md').write_text(progress_snapshot(name, title, args.tag), encoding='utf-8')
    for rel in ('GAME_DESIGN', 'ACCEPTANCE', 'ART_DIRECTION'):
        path = folder / 'docs' / (rel + '.md')
        text = path.read_text(encoding='utf-8')
        heading, body = text.split('\n', 1)
        path.write_text(f'{heading} · {title}\n\n项目 `{name}`，母版 `{args.tag}`。\n{body}', encoding='utf-8')


def create_local(dest: Path, args: argparse.Namespace, upstream: str, commit: str) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    # 只在检查和提交都成功后交付；失败时由 TemporaryDirectory 清理自己创建的文件。
    with tempfile.TemporaryDirectory(prefix='.new-game-', dir=dest.parent) as scratch:
        folder = Path(scratch) / args.name
        folder.mkdir()
        git(folder, 'init', '-q', '-b', 'main')
        ref = 'refs/tags/' + args.tag
        git(folder, 'fetch', '-q', '--no-tags', str(ROOT), f'{ref}:{ref}')
        if git(folder, 'rev-parse', ref + '^{commit}') != commit:
            raise RuntimeError('母版标签发生变化，请重新运行')
        git(folder, 'switch', '-q', '-C', 'main', commit)
        git(folder, 'remote', 'add', 'upstream', upstream)
        git(folder, 'remote', 'set-url', '--push', 'upstream', 'DISABLED')
        git(folder, 'config', 'remote.pushDefault', 'origin')
        personalize(folder, args)
        git(folder, 'add', '-u')
        git(folder, 'add', '--', 'tools/project.json')
        git(folder, 'diff', '--cached', '--check')
        subprocess.run(['./tools/check.sh'], cwd=folder, check=True)
        if git(folder, 'diff', '--name-only') or git(folder, 'ls-files', '--others', '--exclude-standard'):
            raise RuntimeError('导入产生意外的未暂存改动，请先检查母版')
        git(folder, 'commit', '-qm', f'从 GameplayLab {args.tag} 初始化 {args.name} 空白工程')
        # 排他创建，防止检查期间另一个进程也创建了同名工程。
        dest.mkdir()
        folder.replace(dest)


def create_private_repo(owner: str, name: str) -> str:
    # 只向固定的 GitHub API 发送凭据，不写入新仓库、命令参数或日志。
    auth = subprocess.run(['git', 'credential', 'fill'], cwd=ROOT, text=True, capture_output=True,
                          input=f'protocol=https\nhost=github.com\nusername={owner}\n\n',
                          env={**os.environ, 'GIT_TERMINAL_PROMPT': '0'})
    token = dict(line.split('=', 1) for line in auth.stdout.splitlines() if '=' in line).get('password')
    if auth.returncode or not token:
        raise RuntimeError('Git 凭据助手中未找到指定 GitHub 账号的 HTTPS 凭据')

    def request(path: str, data: Optional[dict] = None) -> dict:
        conn = http.client.HTTPSConnection('api.github.com', timeout=30)
        try:
            conn.request('GET' if data is None else 'POST', path, json.dumps(data) if data else None,
                         {'Authorization': 'Bearer ' + token, 'User-Agent': 'GameplayLab',
                          'Content-Type': 'application/json', 'Accept': 'application/vnd.github+json'})
            response = conn.getresponse()
            if response.status != (200 if data is None else 201):
                raise RuntimeError(f'GitHub 返回 HTTP {response.status}，请检查账号权限和仓库是否重名')
            return json.load(response)
        finally:
            conn.close()

    if request('/user')['login'].lower() != owner.lower():
        raise RuntimeError('GitHub 当前账号与 --github 指定的账号不一致')
    repo = request('/user/repos', {'name': name, 'private': True, 'auto_init': False})
    if repo.get('private') is not True or repo.get('full_name', '').lower() != f'{owner}/{name}'.lower():
        raise RuntimeError('GitHub 仓库名或可见性与预期不符，已停止推送')
    return f'https://github.com/{owner}/{name}.git'


def publish(dest: Path, owner: str) -> None:
    url = create_private_repo(owner, dest.name)
    git(dest, 'remote', 'add', 'origin', url)
    git(dest, 'push', '-u', 'origin', 'main')
    remote = git(dest, 'ls-remote', '--exit-code', 'origin', 'refs/heads/main').split()[0]
    if remote != git(dest, 'rev-parse', 'HEAD'):
        raise RuntimeError('远端提交号与本地 HEAD 不一致')
    print('推送已核对：' + url)


def main() -> None:
    args = arguments()
    parent = args.root.expanduser().resolve()
    dest = parent / args.name
    if ROOT == parent or ROOT in parent.parents:
        raise ValueError('新工程不能放在母工程内部')
    if os.path.lexists(dest):
        raise FileExistsError(f'目录已存在，不会覆盖：{dest}')
    ref = 'refs/tags/' + args.tag
    if subprocess.run(['git', 'show-ref', '--verify', '--quiet', ref], cwd=ROOT).returncode:
        raise ValueError(f'本地没有 {args.tag}，请先核对 git tag -l "lab/*"')
    commit = git(ROOT, 'rev-parse', ref + '^{commit}')
    upstream = git(ROOT, 'remote', 'get-url', 'origin') if 'origin' in git(ROOT, 'remote').splitlines() else str(ROOT)
    if '://' in upstream:
        url = urlsplit(upstream)
        if url.password or url.query or (url.username and url.scheme != 'ssh'):
            raise ValueError('母工程远端可能包含凭据，请先改为无凭据的远端地址')
    elif not upstream.startswith('/') and ':' not in upstream:
        upstream = str((ROOT / upstream).resolve())
    publication = f'私有建仓并推送 {args.github}/{args.name}' if args.github else '不发布'
    print(f'母版：{args.tag} ({commit[:10]})\n新工程：{dest}\n显示名：{args.title}\n'
          f'包名：{args.package}\n存档：user:// → GameDemos/{args.name}\n'
          f'GitHub：{publication}\n'
          f'打开 Codex：{"是" if args.codex else "否"}', flush=True)
    if args.dry_run:
        return
    create_local(dest, args, upstream, commit)
    print(f'本地已完成：{dest}（main · {git(dest, "rev-parse", "--short", "HEAD")}）', flush=True)
    if args.github:
        publish(dest, args.github)
    if args.codex:
        subprocess.run(['codex', 'app', str(dest)], check=True)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError, http.client.HTTPException) as exc:
        sys.exit(f'创建中止：{exc}')
