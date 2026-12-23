#!/usr/bin/env python3
"""Pre-trust repos for Claude Code. Python 3 standard library only.

Claude keeps workspace trust in ~/.claude.json, an app-owned file that cannot
be linked from this repo, and has no setting for it. agents/claude/trusted-paths
lists the repo roots to trust; `apply` merges them in. A worktree resolves to
its main checkout, so listing the repo covers its worktrees too.

  claude_trust.py apply [--dry-run]   merge the list into ~/.claude.json
  claude_trust.py add [PATH]          add PATH's repo root to the list, then apply
  claude_trust.py list                show the list and each path's state
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
LIST = Path(os.environ.get('ME_TRUSTED_PATHS', str(ROOT / 'agents/claude/trusted-paths')))
KEY = 'hasTrustDialogAccepted'


def home():
    return Path.home()


def expand(text):
    if text == '~' or text.startswith('~/'):
        text = str(home()) + text[1:]
    path = Path(text)
    if not path.is_absolute():
        raise ValueError(f'trusted path must be absolute or start with ~: {text}')
    return str(path)


def short(path):
    h = str(home())
    return '~' + path[len(h):] if path == h or path.startswith(h + '/') else path


def listed():
    if not LIST.exists():
        return []
    lines = (line.strip() for line in LIST.read_text().splitlines())
    return [expand(line) for line in lines if line and not line.startswith('#')]


def repo_root(path):
    """The main checkout for a repo or worktree, else the directory itself."""
    path = Path(path).expanduser().resolve()
    if path.is_file():
        path = path.parent
    if not path.is_dir():
        raise ValueError(f'not a directory: {path}')
    result = subprocess.run(['git', '-C', str(path), 'rev-parse', '--path-format=absolute', '--git-common-dir'],
                            text=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    if result.returncode == 0:
        common = Path(result.stdout.strip())
        if common.name == '.git':
            return str(common.parent)
    return str(path)


def config_path():
    return home() / '.claude.json'


def merge(dry_run):
    """Returns (exit code, paths added)."""
    target = config_path()
    if not target.exists():
        print('  ! ~/.claude.json does not exist yet; run claude once, then `me sync`', file=sys.stderr)
        return 0, []
    paths = listed()
    for attempt in range(2):
        raw = target.read_text()
        try:
            data = json.loads(raw)
        except ValueError as e:
            print(f'  ! ~/.claude.json is not valid JSON ({e}); left alone', file=sys.stderr)
            return 1, []
        projects = data.setdefault('projects', {})
        added = []
        for path in paths:
            entry = projects.get(path)
            if entry is not None and entry.get(KEY) is True:
                continue
            if entry is not None and entry.get(KEY) is False:
                print(f'  ! {short(path)}: trust was declined in Claude; left alone', file=sys.stderr)
                continue
            projects.setdefault(path, {})[KEY] = True
            added.append(path)
        if not added:
            print(f'  ✓ Claude trust is up to date ({len(paths)} listed)')
            return 0, []
        if dry_run:
            for path in added:
                print(f'  ✓ dry run: would trust {short(path)} in Claude')
            return 0, added
        text = json.dumps(data, indent=2, ensure_ascii=False) + ('\n' if raw.endswith('\n') else '')
        fd, tmp = tempfile.mkstemp(dir=str(target.parent), prefix='.claude.json.')
        with os.fdopen(fd, 'w') as handle:
            handle.write(text)
        os.chmod(tmp, target.stat().st_mode & 0o777)
        os.replace(tmp, target)
        # Running sessions rewrite this file; confirm our entries survived.
        check = json.loads(target.read_text()).get('projects', {})
        if all(check.get(p, {}).get(KEY) is True for p in added):
            for path in added:
                print(f'  ✓ trusted {short(path)} in Claude')
            return 0, added
    print('  ! a running Claude kept overwriting ~/.claude.json; run again with Claude idle', file=sys.stderr)
    return 1, []


def add(path):
    root = repo_root(path)
    if root == str(home()):
        raise ValueError('refusing to trust the whole home directory')
    entry = short(root)
    if root in listed():
        print(f'  ✓ {entry} is already listed')
    else:
        LIST.parent.mkdir(parents=True, exist_ok=True)
        text = LIST.read_text() if LIST.exists() else ''
        if text and not text.endswith('\n'):
            text += '\n'
        LIST.write_text(text + entry + '\n')
        print(f'  ✓ added {entry} to {LIST.relative_to(ROOT) if LIST.is_relative_to(ROOT) else LIST}')
    return merge(False)[0]


def show():
    target = config_path()
    projects = {}
    if target.exists():
        try:
            projects = json.loads(target.read_text()).get('projects', {})
        except ValueError:
            pass
    for path in listed():
        state = projects.get(path, {}).get(KEY)
        label = {True: 'trusted', False: 'declined'}.get(state, 'not applied yet')
        print(f'  {short(path):<40} {label}')
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('apply')
    p.add_argument('--dry-run', action='store_true')
    p = sub.add_parser('add')
    p.add_argument('path', nargs='?', default=os.environ.get('ME_CALLER_PWD', '.'))
    sub.add_parser('list')
    args = parser.parse_args()
    try:
        if args.command == 'apply':
            return merge(args.dry_run)[0]
        if args.command == 'add':
            return add(args.path)
        return show()
    except ValueError as e:
        print(f'me trust: {e}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
