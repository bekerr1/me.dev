#!/usr/bin/env python3
"""Save affected user paths and Homebrew receipts; restore without losing later edits."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import uuid

import tools

BASE = tools.STATE / 'rollbacks'


def fingerprint(path):
    path = Path(path)
    if not path.exists() and not path.is_symlink():
        return None
    digest = hashlib.sha256()
    def visit(p):
        info = p.lstat()
        digest.update(str(stat.S_IMODE(info.st_mode)).encode())
        if p.is_symlink():
            digest.update(b'link' + os.fsencode(os.readlink(p)))
        elif p.is_dir():
            digest.update(b'dir')
            for child in sorted(p.iterdir()):
                digest.update(os.fsencode(child.name))
                visit(child)
        elif p.is_file():
            digest.update(b'file')
            with p.open('rb') as f:
                for chunk in iter(lambda: f.read(1024 * 1024), b''):
                    digest.update(chunk)
        else:
            raise ValueError(f'unsupported path type: {p}')
    visit(path)
    return digest.hexdigest()


def brew_inventory():
    brew = shutil.which('brew')
    if not brew:
        for candidate in ['/opt/homebrew/bin/brew', '/usr/local/bin/brew']:
            if os.access(candidate, os.X_OK):
                brew = candidate
                break
    result = dict(executable=brew, formula=[], cask=[])
    if brew:
        for kind in ('formula', 'cask'):
            p = subprocess.run([brew, 'list', '--' + kind, '-1'], text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if p.returncode:
                raise ValueError('cannot record Homebrew inventory: ' + p.stderr.strip())
            result[kind] = p.stdout.splitlines()
    return result


def targets(wanted):
    home, state = Path.home(), tools.STATE
    paths = [state / 'root', state / 'state', state / 'AGENTS.md']
    mapping = {
        'shell': ['.bashrc', '.bash_profile', '.profile'],
        'git': ['.gitconfig'],
        'tmux': ['.tmux.conf', '.config/tmux/tmux.conf'],
        'neovim': ['.config/nvim', '.local/share/nvim', '.local/state/nvim', '.cache/nvim'],
        'ghostty': ['.config/ghostty/config.ghostty'],
        'cursor': ['Library/Application Support/Cursor/User/settings.json', '.cursor/rules', '.cursor/extensions'],
        'codex': ['.codex/AGENTS.md', '.codex/brendank.config.toml'],
        'claude': ['.claude/CLAUDE.md', '.claude/brendank.settings.json', '.claude.json'],
        'pi': ['.pi/agent/AGENTS.md', '.local/share/pi'],
        'rex': ['.config/rex'],
        'pixi': ['.pixi'],
        'go': ['.local/share/me/go', '.local/bin/gofmt'],
        'awscli': ['.local/share/me/awscli', '.local/bin/aws_completer'],
        'firstmate': ['.local/share/firstmate'],
        'no-mistakes': ['.no-mistakes'],
        'treehouse': ['.treehouse'],
        'skills': ['.agents/skills', 'skills-lock.json'],
    }
    for name in wanted:
        paths.extend(home / p for p in mapping.get(name, []))
        command = tools.BY_NAME[name]['command']
        if command:
            paths.append(home / '.local/bin' / command)
        if name in ('shell', 'git', 'neovim'):
            paths.extend(state / p for p in {'shell': ['secrets.env', 'local.sh'], 'git': ['gitconfig.local'], 'neovim': ['neovim-plugins']}[name])
    if 'neovim' in wanted:
        paths.append(tools.ROOT / 'nvim/lazy-lock.json')
    if 'skills' in wanted:
        for harness, directory in [('cursor', '.cursor/skills'), ('codex', '.codex/skills'), ('pi', '.pi/agent/skills'), ('claude', '.claude/skills')]:
            if harness in wanted:
                paths.append(home / directory)
    # Parent snapshots subsume their children. Never snapshot the backup store.
    result = []
    for path in sorted(set(paths), key=lambda p: (len(p.parts), str(p))):
        if not any(parent == path or parent in path.parents for parent in result):
            result.append(path)
    return result


def save(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def load(identifier):
    if Path(identifier).name != identifier:
        raise ValueError('expected a rollback ID, not a path')
    folder = BASE / identifier
    return folder, json.loads((folder / 'snapshot.json').read_text())


def create():
    wanted = tools.selection(required=True)
    identifier = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ-') + uuid.uuid4().hex[:6]
    folder = BASE / identifier
    folder.mkdir(parents=True, mode=0o700)
    folder.chmod(0o700)
    data = dict(id=identifier, home=str(Path.home()), createdAt=datetime.datetime.now(datetime.timezone.utc).isoformat(), beforeBrew=brew_inventory(), paths=[])
    for index, path in enumerate(targets(wanted)):
        item = dict(path=str(path), before=fingerprint(path), backup=str(index))
        if item['before'] is not None:
            dest = folder / str(index)
            if path.is_symlink():
                dest.symlink_to(os.readlink(path))
            elif path.is_dir():
                shutil.copytree(path, dest, symlinks=True)
            else:
                shutil.copy2(path, dest)
        data['paths'].append(item)
    # Keep a runnable recovery copy independent of later edits to the checkout.
    for relative in ['scripts/rollback.py', 'scripts/tools.py', 'tools/catalog.json']:
        destination = folder / 'recovery' / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(tools.ROOT / relative, destination)
    save(folder / 'snapshot.json', data)
    print(identifier)


def finish(identifier):
    folder, data = load(identifier)
    for item in data['paths']:
        item['after'] = fingerprint(item['path'])
    data['afterBrew'] = brew_inventory()
    data['completedAt'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    save(folder / 'snapshot.json', data)


def restore(identifier, apply, packages):
    folder, data = load(identifier)
    if data['home'] != str(Path.home()):
        raise ValueError('snapshot belongs to a different home directory')
    if 'completedAt' not in data:
        raise ValueError('snapshot is unfinished; run rollback.py finish ID after the installer stops')
    changes = [p for p in data['paths'] if p['before'] != p['after']]
    for item in changes:
        print(('Restore ' if item['before'] is not None else 'Remove new ') + item['path'])
    additions = {kind: sorted(set(data.get('afterBrew', {}).get(kind, [])) - set(data['beforeBrew'][kind])) for kind in ('formula', 'cask')}
    for kind, names in additions.items():
        if names:
            print('New Homebrew ' + kind + ': ' + ', '.join(names))
    if not data['beforeBrew']['executable'] and data.get('afterBrew', {}).get('executable'):
        print('Homebrew itself was added; its bootstrap and download caches are retained.')
    if not apply:
        print('Preview only. Add --apply to restore files; add --packages to uninstall new Homebrew packages too.')
        return
    # Preserve later user changes by moving them into a recovery directory.
    # Restoring the pre-install state never destroys those newer contents.
    recovery = folder / ('later-edits-' + uuid.uuid4().hex[:6])
    for item in reversed(changes):
        path = Path(item['path'])
        current = fingerprint(path)
        if current == item['before']:
            continue  # already restored
        if current is not None:
            if current != item['after']:
                recovery.mkdir(mode=0o700, exist_ok=True)
                shutil.move(str(path), str(recovery / item['backup']))
                print('Preserved later edits to ' + str(path) + ' in ' + str(recovery))
            elif path.is_dir() and not path.is_symlink():
                shutil.rmtree(path)
            else:
                path.unlink()
        if item['before'] is not None:
            backup = folder / item['backup']
            path.parent.mkdir(parents=True, exist_ok=True)
            if backup.is_symlink():
                path.symlink_to(os.readlink(backup))
            elif backup.is_dir():
                shutil.copytree(backup, path, symlinks=True)
            else:
                shutil.copy2(backup, path)
    if packages:
        brew = data.get('afterBrew', {}).get('executable')
        for kind in ('cask', 'formula'):
            names = additions[kind]
            if names and brew:
                subprocess.run([brew, 'uninstall', '--' + kind] + names, check=True,
                               env=dict(os.environ, HOMEBREW_NO_AUTO_UPDATE='1', HOMEBREW_NO_INSTALL_CLEANUP='1'))
    elif any(additions.values()):
        print('New Homebrew packages remain installed; rerun with --packages to remove them.')
    print('Restored. Open a new shell. Backups remain at ' + str(folder))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['create', 'finish', 'restore', 'list'])
    parser.add_argument('id', nargs='?')
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--packages', action='store_true')
    args = parser.parse_args()
    if args.command == 'create':
        create()
    elif args.command == 'list':
        if BASE.exists():
            for folder in sorted(BASE.iterdir()):
                if (folder / 'snapshot.json').exists():
                    print(folder.name)
    elif args.command == 'finish':
        finish(args.id)
    else:
        restore(args.id, args.apply, args.packages)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print('me rollback: ' + str(error), file=sys.stderr)
        sys.exit(1)
