#!/usr/bin/env python3
"""Local selection and observed inventory. Python 3 standard library only."""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
STATE = Path(os.environ.get('ME_STATE', str(Path.home() / '.config/me')))
CATALOG = json.loads((ROOT / 'tools/catalog.json').read_text())
for tool in CATALOG:
    tool.update(tool.get('platforms', {}).get('macos' if sys.platform == 'darwin' else 'linux', {}))
BY_NAME = {t['name']: t for t in CATALOG}
EXTENSIONS = None
CONFIG = Path(os.environ.get('ME_TOOLS_FILE', str(ROOT / 'tools.local.yaml'))).expanduser()
for directory in ['/usr/local/bin', '/opt/homebrew/bin', str(Path.home() / '.cargo/bin'), str(Path.home() / '.pixi/bin'), str(Path.home() / '.local/bin')]:
    if Path(directory).is_dir():
        os.environ['PATH'] = directory + os.pathsep + os.environ.get('PATH', '')


def capture(args):
    try:
        p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           text=True, timeout=10)
        return p.stdout.strip() if p.returncode == 0 else ''
    except (OSError, subprocess.TimeoutExpired):
        return ''


def scalar(raw):
    # Deliberately accept only the documented flat YAML subset. No YAML runtime
    # dependency, implicit booleans, tags, anchors, or executable shell content.
    raw = raw.strip()
    if raw.startswith('"'):
        value, end = json.JSONDecoder().raw_decode(raw)
        if raw[end:].strip() and not raw[end:].lstrip().startswith('#'):
            raise ValueError('unexpected text after quoted value')
    elif raw.startswith("'"):
        match = re.fullmatch(r"'((?:[^']|'')*)'\s*(?:#.*)?", raw)
        if not match:
            raise ValueError('invalid single-quoted value')
        value = match[1].replace("''", "'")
    else:
        value = re.split(r'\s+#', raw, maxsplit=1)[0].strip()
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_.+/@-]+', value):
        raise ValueError('expected a name, mode, or version scalar')
    return value


def selection(required=False):
    if not CONFIG.exists():
        if required:
            raise ValueError(f'{CONFIG} is missing; run: ./bin/me tools init')
        return {}
    entries, current, header, empty = [], None, False, False
    for number, line in enumerate(CONFIG.read_text().splitlines(), 1):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        if not header:
            if not re.fullmatch(r'tools:\s*(?:\[\])?\s*(?:#.*)?', line):
                raise ValueError(f'{CONFIG}:{number}: expected tools:')
            header = True
            if re.match(r'tools:\s*\[\]', line):
                empty = True
            continue
        if empty:
            raise ValueError(f'{CONFIG}:{number}: tools: [] cannot contain entries')
        match = re.fullmatch(r'  - name:\s*(.+)', line)
        if match:
            current = {'name': scalar(match[1])}
            entries.append(current)
            continue
        match = re.fullmatch(r'    (mode|version):\s*(.+)', line)
        if not match or current is None or match[1] in current:
            raise ValueError(f'{CONFIG}:{number}: use two-space list indentation and name/mode/version fields only')
        current[match[1]] = scalar(match[2])
    if not header:
        raise ValueError(f'{CONFIG}: expected tools: or tools: []')
    result = {}
    for entry in entries:
        name = entry['name']
        if name not in BY_NAME or name in result:
            raise ValueError(f'unknown or duplicate tool: {name}')
        entry.setdefault('mode', 'manage')
        if entry['mode'] not in ('manage', 'configure'):
            raise ValueError(f'{name}: mode must be manage or configure')
        if name in ('qlmarkdown', 'python@3.13') and sys.platform != 'darwin':
            raise ValueError(f'{name}: available only on macOS')
        tool = BY_NAME[name]
        if tool['provider'] in ('external', 'config') and entry['mode'] != 'configure':
            raise ValueError(f'{name}: only mode: configure is supported')
        if 'version' in entry:
            if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.+-]*', entry['version']):
                raise ValueError(f'{name}: invalid version or Git ref')
            if entry['mode'] != 'manage' or tool['provider'] in ('system', 'config', 'external', 'lazy') or (name == 'docker' and sys.platform == 'darwin'):
                raise ValueError(f'{name}: explicit versions are unsupported for this mode/provider')
            if entry['version'] == 'latest' and name not in ('docker', 'kubectl', 'helm', 'kind', 'awscli'):
                raise ValueError(f'{name}: latest is supported for Docker Engine, kubectl, helm, kind, and awscli')
        result[name] = entry
    # Dependencies must be visible in the file; never silently expand the list.
    for name, entry in result.items():
        if required and entry['mode'] == 'manage':
            for dep in BY_NAME[name].get('requires', []):
                if dep in ('pixi', 'rustup') and 'version' not in entry and command_path(BY_NAME[name]):
                    continue  # Existing tools need no new installation provider.
                if dep not in result:
                    raise ValueError(f'{name} requires {dep}; add it to tools (configure can reuse an existing installation)')
    return result


def default_version(tool):
    if tool['name'] == 'docker' and sys.platform == 'darwin':
        return 'provider'
    if tool['provider'] == 'pixi':
        text = (ROOT / 'pixi/pixi-global.toml').read_text()
        block = text.split('[envs.' + tool['env'] + ']')[1].split('[envs.')[0]
        return re.search(r'\b' + re.escape(tool['package']) + r'\s*=\s*"==([^"]+)"', block)[1]
    key = tool.get('pin')
    if not key:
        return 'provider' if tool['provider'] in ('system', 'docker') else '-'
    text = (ROOT / 'tools.env').read_text()
    value = re.search(r'^' + key + r'="([^"]+)"', text, re.M)[1]
    return re.sub(r'^\$\{[^:]+:-([^}]+)\}$', r'\1', value)


def command_path(tool):
    global EXTENSIONS
    name, cmd = tool['name'], tool['command']
    if tool['provider'] == 'extension':
        if EXTENSIONS is None:
            cursor = command_path(BY_NAME['cursor'])
            output = capture([cursor, '--list-extensions', '--show-versions']) if cursor else ''
            EXTENSIONS = dict(line.rsplit('@', 1) for line in output.splitlines() if '@' in line)
        return tool['extension'] if tool['extension'] in EXTENSIONS else ''
    path = shutil.which(cmd) if cmd else None
    if path and '/codex-path/' in path:
        path = None  # App-injected helpers are not persistent host installations.
    if path:
        if name == 'node' and not all(shutil.which(c) for c in ('npm', 'npx')):
            return ''
        if name == 'rust' and Path(os.path.realpath(path)).name == 'rustup':
            rustup = shutil.which('rustup')
            if not rustup or not capture([rustup, 'show', 'active-toolchain']):
                return ''
        return path
    home = Path.home()
    candidates = {
        'clang-tools': ['/opt/homebrew/opt/llvm/bin/clangd', '/usr/local/opt/llvm/bin/clangd'],
        'ghostty': ['/Applications/Ghostty.app/Contents/MacOS/ghostty', str(home / 'Applications/Ghostty.app/Contents/MacOS/ghostty')],
        'qlmarkdown': ['/Applications/QLMarkdown.app', str(home / 'Applications/QLMarkdown.app')],
        # On macOS the CLI is on PATH only inside Rex panes; on Linux it is in ~/.local/bin.
        'rex': [str(home / '.local/bin/rex'), str(home / 'Library/Application Support/com.superlogical.rex/RexServer/Versions/Current/Rex Server.app/Contents/MacOS/rex')],
        'cursor': ['/Applications/Grok Build.app/Contents/Resources/app/bin/grok-build', str(home / 'Applications/Grok Build.app/Contents/Resources/app/bin/grok-build'), '/Applications/Cursor.app/Contents/Resources/app/bin/cursor', str(home / 'Applications/Cursor.app/Contents/Resources/app/bin/cursor')],
        'docker': ['/Applications/Docker.app/Contents/Resources/bin/docker'],
        'firstmate': [os.environ.get('FIRSTMATE_HOME', str(home / '.local/share/firstmate'))],
        'skills': [str(home / '.agents/skills')],
        'neovim-plugins': [str(home / '.local/share/nvim/lazy')],
        'tmux-resurrect': [os.environ.get('TMUX_PLUGIN_DIR', str(home / '.local/share/tmux/plugins')) + '/tmux-resurrect'],
        'tmux-continuum': [os.environ.get('TMUX_PLUGIN_DIR', str(home / '.local/share/tmux/plugins')) + '/tmux-continuum'],
    }
    for candidate in candidates.get(name, []):
        exists = Path(candidate).is_dir() if not cmd else os.access(candidate, os.X_OK)
        if exists and name == 'skills':
            # A shared skills directory can belong to unrelated providers.
            stamp = STATE / 'state/skills'
            lock = home / 'skills-lock.json'
            exists = stamp.is_file()
            if not exists and lock.is_file():
                try:
                    exists = 'mattpocock/skills' in lock.read_text()
                except OSError:
                    pass
        elif exists and name == 'firstmate':
            exists = (Path(candidate) / '.git').is_dir()
        elif exists and name in ('tmux-resurrect', 'tmux-continuum'):
            exists = (Path(candidate) / (name + '.tmux')).is_file()
        if exists:
            return candidate
    return ''


def observe():
    result = {}
    cursor = command_path(BY_NAME['cursor'])
    extensions = capture([cursor, '--list-extensions', '--show-versions']) if cursor else ''
    ext_versions = dict(line.rsplit('@', 1) for line in extensions.splitlines() if '@' in line)
    for tool in CATALOG:
        name = tool['name']
        path, version = command_path(tool), ''
        if tool['provider'] == 'extension':
            version = ext_versions.get(tool['extension'], '')
            path = tool['extension'] if version else ''
        elif path:
            if tool['provider'] == 'git':
                version = capture(['git', '-C', path, 'describe', '--tags', '--exact-match']) or capture(['git', '-C', path, 'rev-parse', '--short=12', 'HEAD'])
            elif name == 'skills':
                try:
                    version = (STATE / 'state/skills').read_text().strip()
                except OSError:
                    pass
            elif tool['command'] and name not in ('cursor', 'claude', 'codex', 'rust'):
                args = {'go': ['version'], 'gopls': ['version'], 'kubectl': ['version', '--client'],
                        'helm': ['version', '--short'], 'kind': ['version'],
                        'tmux': ['-V'], 'ghostty': ['+version']}.get(name, ['--version'])
                out = capture([path] + args)
                match = re.search(r'(?<![\d.])v?(\d+\.\d+(?:\.\d+)?[A-Za-z0-9.+-]*)', out)
                version = match[1] if match else ''
            elif name == 'rust':
                # Query metadata rather than invoking a rustup proxy, which can download.
                rustup = shutil.which('rustup')
                active = capture([rustup, 'show', 'active-toolchain']) if rustup else ''
                if active:
                    # rustup run does not install missing toolchains without --install.
                    out = capture([rustup, 'run', active.split()[0], 'rustc', '--version'])
                else:
                    out = capture([path, '--version']) if Path(os.path.realpath(path)).name != 'rustup' else ''
                match = re.search(r'rustc ([^ ]+)', out)
                version = match[1] if match else ''
        result[name] = dict(path=path, version=version or ('unknown' if path else ''), present=bool(path))
        if tool['provider'] == 'git' and path:
            result[name]['revision'] = capture(['git', '-C', path, 'rev-parse', '--short=12', 'HEAD'])
    return result


def version_matches(requested, observed):
    requested, observed = requested.lstrip('v'), observed.lstrip('v')
    return (requested == observed or observed.startswith(requested + '-')
            or ('skills@' + requested) in observed
            or (re.fullmatch(r'[0-9a-f]{7,40}', requested) is not None and observed.startswith(requested)))


def matches(requested, item):
    return version_matches(requested, item['version']) or version_matches(requested, item.get('revision', ''))


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix='.tools-')
    try:
        with os.fdopen(fd, 'w') as f:
            json.dump(value, f, indent=2)
            f.write('\n')
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', nargs='?', default='list', choices=['list', 'init', 'selection', 'snapshot', 'record', 'check', 'default-version', 'cursor-settings', 'preflight'])
    parser.add_argument('name', nargs='?')
    parser.add_argument('--modules', default='')
    parser.add_argument('--before')
    parser.add_argument('--attempts', default='')
    args = parser.parse_args()
    if args.command == 'init':
        if CONFIG.exists():
            raise ValueError(f'{CONFIG} already exists; edit it to select tools')
        CONFIG.parent.mkdir(parents=True, exist_ok=True)
        with CONFIG.open('x') as f:
            f.write((ROOT / 'tools/tools.example.yaml').read_text())
        print(f'Created {CONFIG}. Delete unwanted entries before running ./install.sh --dry-run.')
        return 0
    if args.command == 'default-version':
        print(default_version(BY_NAME[args.name]))
        return 0
    wanted = selection(required=args.command in ('selection', 'record', 'check', 'preflight'))
    if args.command == 'preflight':
        problems = []
        modules = set(args.modules.split(','))
        for name, entry in wanted.items():
            tool = BY_NAME[name]
            if entry['mode'] != 'manage' or tool['module'] not in modules:
                continue
            if 'version' not in entry and command_path(tool):
                continue
            if os.environ.get('ME_MINIMAL') == '1' and name not in ('curl', 'git', 'tmux'):
                continue
            if tool['provider'] == 'system' or (name == 'docker' and sys.platform == 'darwin'):
                manager = 'brew' if sys.platform == 'darwin' else 'apt-get'
                if not shutil.which(manager):
                    problems.append(f'{name}: install {manager} first (Homebrew: https://brew.sh)' if manager == 'brew' else f'{name}: apt-get is unavailable; install this tool separately')
            if name == 'skills' and not shutil.which('npx') and not ('node' in wanted and wanted['node']['mode'] == 'manage' and 'packages' in modules):
                problems.append('skills: install Node/npm/npx separately first')
            if tool['provider'] in ('release', 'docker') and not shutil.which('curl'):
                if 'curl' not in wanted or wanted['curl']['mode'] != 'manage' or 'packages' not in modules:
                    problems.append(f'{name}: curl is required; install it or select it')
            if name == 'awscli' and sys.platform.startswith('linux'):
                missing = [cmd for cmd in ('unzip', 'gpg') if not shutil.which(cmd)]
                if missing:
                    problems.append(f'{name}: install {", ".join(missing)} for the official Linux installer')
        if problems:
            raise ValueError('missing prerequisites:\n  ' + '\n  '.join(problems))
        return 0
    if args.command == 'selection':
        for name, entry in wanted.items():
            tool = BY_NAME[name]
            print('\t'.join([name, entry['mode'], entry.get('version', '-'), tool['command'] or '-', command_path(tool) or '-', tool.get('pin', '-')]))
        return 0
    if args.command == 'cursor-settings':
        merge = {}
        home = Path.home()
        if 'cursor-neovim' in wanted:
            merge['extensions.experimental.affinity'] = {'asvetliakov.vscode-neovim': 1}
            nvim = command_path(BY_NAME['neovim'])
            if nvim:
                merge['vscode-neovim.neovimExecutablePaths.' + ('darwin' if sys.platform == 'darwin' else 'linux')] = nvim
        if 'cursor-clangd' in wanted and 'clang-tools' in wanted:
            candidates = [home / '.pixi/envs/me-clang-tools/bin/clangd', home / '.pixi/envs/clang-tools/bin/clangd']
            path = next((str(p) for p in candidates if p.exists()), command_path(BY_NAME['clang-tools']))
            if path:
                merge['clangd.path'] = path
                merge['clangd.arguments'] = ['--query-driver=**/.pixi/envs/*/bin/*']
        if 'cursor-go' in wanted:
            paths = {n: command_path(BY_NAME[n]) for n in ('go', 'gopls') if n in wanted}
            if any(paths.values()):
                merge['go.alternateTools'] = {n: p for n, p in paths.items() if p}
        if 'cursor-rust' in wanted and 'rust' in wanted:
            server = shutil.which('rust-analyzer')
            if server:
                merge['rust-analyzer.server.path'] = server
        print(json.dumps(merge))
        return 0
    observed = observe()
    if args.command == 'snapshot':
        print(json.dumps(observed))
        return 0
    if args.command == 'record':
        before = json.loads(Path(args.before).read_text()) if args.before else {}
        previous_path = STATE / 'state/tools.json'
        previous = json.loads(previous_path.read_text()).get('tools', {}) if previous_path.exists() else {}
        attempts = set(args.attempts.split(','))
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        records = {}
        for tool in CATALOG:
            name = tool['name']
            item = dict(observed[name], selection=wanted.get(name, {}).get('mode', 'ignore'))
            item['provider'] = tool['provider']
            item['requestedVersion'] = wanted.get(name, {}).get('version')
            old = previous.get(name, {})
            owned = old.get('origin') == 'installed-by-me' and old.get('path') == item['path']
            newly_installed = name in attempts and item['present'] and before.get(name, {}).get('path') != item['path']
            item['phase'] = 'Unselected' if name not in wanted else ('Present' if item['present'] else 'Missing')
            requested = item['requestedVersion']
            if requested and requested != 'latest' and item['present'] and not matches(requested, item):
                item['phase'] = 'VersionMismatch'
            item['origin'] = 'installed-by-me' if owned or newly_installed else ('pre-existing' if item['present'] else 'absent')
            records[name] = item
        atomic_json(previous_path, dict(observedAt=now, tools=records))
        failed = [n for n in attempts if n in records and records[n]['phase'] in ('Missing', 'VersionMismatch')]
        if failed:
            print('me tools: installation verification failed: ' + ', '.join(sorted(failed)), file=sys.stderr)
        return int(bool(failed))
    print(f'Selection: {CONFIG}' + (' (not created yet)' if not CONFIG.exists() else ''))
    print(f'{"TOOL":<20} {"MODE":<10} {"REQUESTED":<15} {"INSTALL DEFAULT":<16} {"INSTALLED":<20} LOCATION')
    missing = False
    for tool in CATALOG:
        name = tool['name']
        entry, item = wanted.get(name, {}), observed[name]
        desired = entry.get('version', '-')
        print(f'{name:<20} {entry.get("mode", "ignore"):<10} {desired:<15} {default_version(tool):<16} {item["version"] or "missing":<20} {item["path"] or "-"}')
        if args.command == 'check' and name in wanted:
            if not item['present'] or (desired not in ('-', 'latest') and not matches(desired, item)):
                missing = True
    return int(missing)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, KeyError) as error:
        print(f'me tools: {error}', file=sys.stderr)
        sys.exit(1)
