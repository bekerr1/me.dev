"""Selection and installation safety checks; no real downloads or home changes."""
import hashlib
import io
import json
import platform
import tarfile
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent


class ToolsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.config = self.home / 'tools.yaml'
        self.bin = self.home / 'bin'
        self.bin.mkdir()
        self.log = self.home / 'calls'
        self.env = dict(os.environ, HOME=str(self.home), ME_STATE=str(self.home / '.config/me'),
                        ME_TOOLS_FILE=str(self.config), PATH=str(self.bin) + ':/usr/bin:/bin:/usr/sbin:/sbin',
                        PYTHONPYCACHEPREFIX=str(self.home / 'pycache'))
        # Downloads and package manager operations are always stubs.
        self.stub('curl', 'if [ "$1" = --version ]; then echo "curl 8.0.0"; exit; fi\necho download >> "$HOME/calls"\nexit 99')
        self.stub('brew', 'if [ "$1" = list ]; then exit 0; fi\necho brew >> "$HOME/calls"\nexit 99')
        self.stub('npx', 'echo npx >> "$HOME/calls"\nexit 99')

    def tearDown(self):
        self.tmp.cleanup()

    def stub(self, name, body):
        file = self.bin / name
        file.write_text('#!/bin/sh\n' + body + '\n')
        file.chmod(0o755)

    def spec(self, text):
        self.config.write_text(text)

    def run_cmd(self, *args, ok=True):
        result = subprocess.run(args, cwd=str(ROOT), env=self.env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if ok:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def test_invalid_spec_stops_before_any_changes(self):
        for text in ['tools:\n  - name: typo\n', 'tools:\n  - name: git\n  - name: git\n',
                     'tools:\n  - name: git\n    version: "2.0.0"\n',
                     'tools: []\n  - name: git\n',
                     'tools:\n  - name: rust\n',
                     'tools:\n  - name: pi\n    version: "--help"\n']:
            self.spec(text)
            result = self.run_cmd('/bin/bash', 'install.sh', ok=False)
            self.assertNotEqual(result.returncode, 0, text)
            self.assertFalse((self.home / '.config/me/root').exists())
            self.assertFalse(self.log.exists())

    def test_existing_tool_is_reused_and_recorded_without_claiming_ownership(self):
        self.stub('kubectl', 'echo "Client Version: v1.20.0"')
        self.spec('tools:\n  - name: kubectl\n')
        self.run_cmd('/bin/bash', 'install.sh')
        state = json.loads((self.home / '.config/me/state/tools.json').read_text())
        item = state['tools']['kubectl']
        self.assertEqual(item['version'], '1.20.0')
        self.assertEqual(item['origin'], 'pre-existing')
        self.assertEqual(item['phase'], 'Present')
        self.assertFalse(self.log.exists())
        self.assertFalse((self.home / '.bashrc').exists())
        self.assertFalse((self.home / '.config/nvim').exists())
        self.assertFalse((self.home / '.codex').exists())

    def test_empty_selection_preserves_previous_installations_and_config(self):
        state = self.home / '.config/me/state'
        state.mkdir(parents=True)
        binary = self.home / '.local/bin/pi'
        binary.parent.mkdir(parents=True)
        binary.write_text('precious existing installation')
        (state / 'managed.tsv').write_text('agents/tools\t' + str(binary) + '\n')
        self.spec('tools: []\n')
        self.run_cmd('/bin/bash', 'install.sh')
        self.assertEqual(binary.read_text(), 'precious existing installation')
        self.assertIn(str(binary), (state / 'managed.tsv').read_text())
        self.assertFalse(self.log.exists())
        self.run_cmd('/bin/bash', 'scripts/doctor.sh')

    def test_configure_never_installs_and_does_not_configure_other_harnesses(self):
        self.spec('tools:\n  - name: codex\n    mode: configure\n')
        self.run_cmd('/bin/bash', 'install.sh')
        self.assertTrue((self.home / '.codex/AGENTS.md').is_symlink())
        self.assertFalse((self.home / '.claude').exists())
        self.assertFalse((self.home / '.pi').exists())
        self.assertFalse(self.log.exists())

    def test_claude_configure_merges_trusted_paths_into_claude_json(self):
        self.spec('tools:\n  - name: claude\n    mode: configure\n')
        config = self.home / '.claude.json'
        config.write_text('{"projects": {}}')
        self.run_cmd('/bin/bash', 'install.sh', '--dry-run')
        self.assertEqual(config.read_text(), '{"projects": {}}')
        self.run_cmd('/bin/bash', 'install.sh')
        trusted = json.loads(config.read_text())['projects']
        self.assertTrue(trusted[str(self.home / 'dev/me.dev')]['hasTrustDialogAccepted'])

    def test_claude_configure_without_claude_json_still_succeeds(self):
        self.spec('tools:\n  - name: claude\n    mode: configure\n')
        result = self.run_cmd('/bin/bash', 'install.sh')
        self.assertFalse((self.home / '.claude.json').exists())
        self.assertIn('run claude once', result.stderr)

    def test_rex_configure_links_config_and_checks_but_never_reloads(self):
        self.env.pop('XDG_CONFIG_HOME', None)
        self.stub('rex', 'echo "rex $*" >> "$HOME/calls"')
        self.spec('tools:\n  - name: rex\n    mode: configure\n')
        self.run_cmd('/bin/bash', 'install.sh', '--dry-run')
        self.assertFalse((self.home / '.config/rex').exists())
        self.assertNotIn('config', self.log.read_text() if self.log.exists() else '')
        self.run_cmd('/bin/bash', 'install.sh')
        for name in ('init.lua', 'README.md'):
            self.assertEqual((self.home / '.config/rex' / name).resolve(), (ROOT / 'rex' / name).resolve())
        calls = self.log.read_text()
        self.assertIn('config check', calls)
        self.assertNotIn('reload', calls)

    def test_rex_configure_without_rex_warns_but_still_links(self):
        self.env.pop('XDG_CONFIG_HOME', None)
        self.spec('tools:\n  - name: rex\n    mode: configure\n')
        result = self.run_cmd('/bin/bash', 'install.sh')
        self.assertIn('Rex is not installed', result.stderr)
        self.assertTrue((self.home / '.config/rex/init.lua').is_symlink())

    def test_rex_cli_is_found_in_local_bin_when_not_on_path(self):
        self.env.pop('XDG_CONFIG_HOME', None)
        cli = self.home / '.local/bin/rex'
        cli.parent.mkdir(parents=True)
        cli.write_text('#!/bin/sh\necho "rex $*" >> "$HOME/calls"\n')
        cli.chmod(0o755)
        self.spec('tools:\n  - name: rex\n    mode: configure\n')
        result = self.run_cmd('/bin/bash', 'install.sh')
        self.assertNotIn('Rex is not installed', result.stderr)
        self.assertIn('config check', self.log.read_text())

    def shell_install(self, *args):
        self.spec('tools:\n  - name: shell\n    mode: configure\n')
        return self.run_cmd('/bin/bash', 'install.sh', '--only', 'shell', *args)

    def test_shell_block_is_appended_after_an_existing_bashrc(self):
        rc = self.home / '.bashrc'
        rc.write_text('# system default\nexport SYSTEM=1')  # no trailing newline
        rc.chmod(0o640)
        self.shell_install()
        text = rc.read_text()
        self.assertTrue(text.startswith('# system default\nexport SYSTEM=1\n'))
        self.assertTrue(text.rstrip().endswith('# <<< me.dev <<<'))
        self.assertIn('. "$HOME/.config/me/root/shell/bashrc"', text)
        self.assertEqual(rc.stat().st_mode & 0o777, 0o640)
        self.assertFalse(rc.is_symlink())

    def test_shell_block_is_idempotent_and_keeps_edits_outside_it(self):
        rc = self.home / '.bashrc'
        rc.write_text('first\n')
        self.shell_install()
        once = rc.read_text()
        self.shell_install()
        self.assertEqual(rc.read_text(), once)
        # Edits above the block survive, and a stale body is rewritten in place.
        stale = once.replace('first', 'first\nadded by someone').replace('shell/bashrc"', 'shell/old"')
        rc.write_text(stale + 'trailing\n')
        self.shell_install()
        fixed = rc.read_text()
        self.assertEqual(fixed.count('>>> me.dev'), 1)
        self.assertIn('added by someone', fixed)
        self.assertIn('shell/bashrc"', fixed)
        self.assertNotIn('shell/old', fixed)
        self.assertTrue(fixed.endswith('trailing\n'))

    def test_fresh_home_gets_a_file_holding_only_the_block(self):
        self.shell_install()
        for name in ('.bashrc', '.bash_profile', '.profile'):
            lines = (self.home / name).read_text().splitlines()
            self.assertEqual(lines[0], '# >>> me.dev (managed, do not edit) >>>', name)
            self.assertEqual(lines[-1], '# <<< me.dev <<<', name)
            self.assertFalse((self.home / name).is_symlink())

    def test_distro_profile_is_left_alone_and_no_bash_profile_is_created(self):
        # A bash_profile would stop bash reading the distro's ~/.profile.
        profile = self.home / '.profile'
        profile.write_text('# distro profile\n[ -f ~/.bashrc ] && . ~/.bashrc\n')
        self.shell_install()
        self.assertEqual(profile.read_text(), '# distro profile\n[ -f ~/.bashrc ] && . ~/.bashrc\n')
        self.assertFalse((self.home / '.bash_profile').exists())
        self.assertIn('>>> me.dev', (self.home / '.bashrc').read_text())

    def test_older_symlink_install_is_not_written_through_or_pruned(self):
        legacy = self.home / '.bashrc'
        repo_file = ROOT / 'shell/bashrc'
        before = repo_file.read_text()
        legacy.symlink_to(repo_file)
        manifest = self.home / '.config/me/state/managed.tsv'
        manifest.parent.mkdir(parents=True)
        manifest.write_text('shell\t%s\n' % legacy)
        self.shell_install()
        self.assertTrue(legacy.is_symlink())
        self.assertEqual(repo_file.read_text(), before)
        self.assertNotIn('>>> me.dev', before)

    def test_damaged_block_markers_are_not_touched(self):
        rc = self.home / '.bashrc'
        broken = 'keep\n# >>> me.dev (managed, do not edit) >>>\nno end marker\n'
        rc.write_text(broken)
        result = self.shell_install()
        self.assertEqual(rc.read_text(), broken)
        self.assertIn('damaged', result.stderr)

    def test_module_filter_keeps_other_selected_configuration_untouched(self):
        self.spec('tools:\n  - name: shell\n    mode: configure\n  - name: codex\n    mode: configure\n')
        self.run_cmd('/bin/bash', 'install.sh', '--only', 'shell')
        self.assertIn('>>> me.dev', (self.home / '.bashrc').read_text())
        self.assertFalse((self.home / '.codex').exists())
        self.assertFalse(self.log.exists())

    def test_dry_run_pin_requests_change_but_writes_no_state(self):
        self.stub('kubectl', 'echo "Client Version: v1.20.0"')
        self.spec('tools:\n  - name: kubectl\n    version: "v1.37.0"\n')
        result = self.run_cmd('/bin/bash', 'install.sh', '--dry-run')
        self.assertIn('would install kubectl v1.37.0', result.stdout)
        self.assertFalse((self.home / '.config/me').exists())
        self.assertFalse(self.log.exists())

    def test_awscli_installs_through_aws_script_and_reuses_existing_binary(self):
        self.stub('gpg', 'exit 0')
        self.stub('unzip', 'exit 0')
        self.stub('curl', '''[ "$2" = https://awscli.amazonaws.com/v2/install.sh ] || exit 99
[ "$3" = -o ] || exit 99
cat > "$4" <<'INSTALLER'
set -eu
[ "$1 $2" = "--version 2.34.1" ]
[ "$XDG_DATA_HOME" = "$HOME/.local/share/me/awscli" ]
[ "$XDG_BIN_HOME" = "$XDG_DATA_HOME/bin" ]
echo aws-install >> "$HOME/calls"
mkdir -p "$XDG_BIN_HOME"
printf '#!/bin/sh\\necho aws-cli/2.34.1\\n' > "$XDG_BIN_HOME/aws"
printf '#!/bin/sh\\nexit 0\\n' > "$XDG_BIN_HOME/aws_completer"
chmod +x "$XDG_BIN_HOME/aws" "$XDG_BIN_HOME/aws_completer"
INSTALLER''')
        self.spec('tools:\n  - name: awscli\n    version: "2.34.1"\n')
        args = ('/bin/bash', 'install.sh', '--only', 'cloud-tools')
        result = self.run_cmd(*args, '--dry-run')
        self.assertIn('would install AWS CLI 2.34.1', result.stdout)
        self.assertFalse(self.log.exists())

        self.run_cmd(*args)
        for name in ('aws', 'aws_completer'):
            self.assertEqual((self.home / '.local/bin' / name).resolve(),
                             (self.home / '.local/share/me/awscli/bin' / name).resolve())
        state = json.loads((self.home / '.config/me/state/tools.json').read_text())
        self.assertEqual(state['tools']['awscli']['version'], '2.34.1')
        self.assertEqual(state['tools']['awscli']['origin'], 'installed-by-me')

        self.spec('tools:\n  - name: awscli\n')
        self.run_cmd(*args)
        self.assertEqual(self.log.read_text().splitlines(), ['aws-install'])

    def test_no_net_preserves_pin_and_reports_actual_version(self):
        self.stub('kubectl', 'echo "Client Version: v1.20.0"')
        self.spec('tools:\n  - name: kubectl\n    version: "v1.37.0"\n')
        self.run_cmd('/bin/bash', 'install.sh', '--no-net')
        item = json.loads((self.home / '.config/me/state/tools.json').read_text())['tools']['kubectl']
        self.assertEqual(item['version'], '1.20.0')
        self.assertEqual(item['phase'], 'VersionMismatch')
        self.assertFalse(self.log.exists())
        self.assertNotEqual(self.run_cmd(sys.executable, 'scripts/tools.py', 'check', ok=False).returncode, 0)

    @unittest.skipIf(sys.platform == "darwin", "Mac build tools use Homebrew")
    def test_pixi_installs_only_selected_package_and_detaches_old_manifest(self):
        self.stub('pixi', '''if [ "$1" = --version ]; then echo "pixi 0.83.0"; exit; fi
printf '%s\\n' "$*" >> "$HOME/calls"
mkdir -p "$HOME/.pixi/bin"
printf '#!/bin/sh\\necho 1.13.2\\n' > "$HOME/.pixi/bin/ninja"
chmod +x "$HOME/.pixi/bin/ninja"''')
        self.spec('tools:\n  - name: pixi\n    mode: configure\n  - name: ninja\n    version: "1.13.2"\n')
        manifest = self.home / '.pixi/manifests/pixi-global.toml'
        manifest.parent.mkdir(parents=True)
        original = self.home / 'old-manifest'
        original.write_text('version = 1\n# keep me\n')
        manifest.symlink_to(original)
        self.run_cmd('/bin/bash', 'install.sh')
        calls = self.log.read_text()
        self.assertIn('global install --environment me-ninja', calls)
        self.assertIn('ninja==1.13.2', calls)
        self.assertNotIn('global sync', calls)
        self.assertNotIn('go==', calls)
        self.assertFalse(manifest.is_symlink())
        self.assertEqual(manifest.read_text(), original.read_text())

    def test_failed_update_preserves_observed_version_and_fails(self):
        self.stub('kubectl', 'echo "Client Version: v1.20.0"')
        self.spec('tools:\n  - name: kubectl\n    version: "v1.37.0"\n')
        result = self.run_cmd('/bin/bash', 'install.sh', ok=False)
        self.assertNotEqual(result.returncode, 0)
        item = json.loads((self.home / '.config/me/state/tools.json').read_text())['tools']['kubectl']
        self.assertEqual(item['version'], '1.20.0')
        self.assertEqual(item['phase'], 'VersionMismatch')

    def test_failed_latest_update_is_not_reported_as_success(self):
        self.stub('kubectl', 'echo "Client Version: v1.20.0"')
        self.spec('tools:\n  - name: kubectl\n    version: latest\n')
        result = self.run_cmd('/bin/bash', 'install.sh', ok=False)
        self.assertNotEqual(result.returncode, 0)
        item = json.loads((self.home / '.config/me/state/tools.json').read_text())['tools']['kubectl']
        self.assertEqual(item['version'], '1.20.0')

    @unittest.skipUnless(sys.platform == 'darwin', 'macOS provider selection')
    def test_mac_build_tools_do_not_require_pixi(self):
        self.spec('tools:\n  - name: cmake\n  - name: ninja\n  - name: clang-tools\n  - name: gcc\n')
        self.run_cmd(sys.executable, 'scripts/tools.py', 'selection')
        result = self.run_cmd('/bin/bash', 'install.sh', '--dry-run')
        self.assertIn('brew install cmake', result.stdout)
        self.assertIn('brew install ninja', result.stdout)
        self.assertNotIn('via pixi', result.stdout)
        self.assertFalse((self.home / '.pixi').exists())
        self.assertFalse(self.log.exists())

    def test_existing_language_tool_does_not_require_pixi(self):
        self.stub('go', 'echo "go version go1.27.3 darwin/arm64"')
        self.spec('tools:\n  - name: go\n')
        self.run_cmd('/bin/bash', 'install.sh')
        self.assertFalse((self.home / '.pixi').exists())
        self.assertFalse(self.log.exists())

    def fake_go_downloads(self, bad_checksum=False):
        go_script = b'''#!/bin/sh
if [ "$1" = version ]; then
  echo 'go version go1.27.3 test/arch'
elif [ "$1" = install ]; then
  printf 'go install %s GOTOOLCHAIN=%s\n' "$2" "$GOTOOLCHAIN" >> "$HOME/calls"
  mkdir -p "$GOBIN"
  printf '#!/bin/sh\necho "golang.org/x/tools/gopls v0.23.0"\n' > "$GOBIN/gopls"
  chmod +x "$GOBIN/gopls"
else
  exit 1
fi
'''
        archive = self.home / 'go-fixture.tar.gz'
        with tarfile.open(str(archive), 'w:gz') as tar:
            for name, content in [('go/bin/go', go_script), ('go/bin/gofmt', b'#!/bin/sh\nexit 0\n')]:
                info = tarfile.TarInfo(name)
                info.mode = 0o755
                info.size = len(content)
                tar.addfile(info, io.BytesIO(content))
        arch = 'arm64' if platform.machine() in ('arm64', 'aarch64') else 'amd64'
        os_name = 'darwin' if sys.platform == 'darwin' else 'linux'
        filename = f'go1.27.3.{os_name}-{arch}.tar.gz'
        checksum = '0' * 64 if bad_checksum else hashlib.sha256(archive.read_bytes()).hexdigest()
        metadata = [{'version': 'go1.27.3', 'files': [{'filename': filename, 'kind': 'archive', 'sha256': checksum}]}]
        (self.home / 'go-fixture.json').write_text(json.dumps(metadata))
        # Replace curl entirely; fixture tests cannot access the network.
        script = self.bin / 'curl'
        script.write_text('#!' + sys.executable + '\n' + r'''
import os, pathlib, shutil, sys
if '--version' in sys.argv:
    print('curl 8.0.0')
    sys.exit(0)
home = pathlib.Path(os.environ['HOME'])
url = next(arg for arg in sys.argv if arg.startswith('https://'))
with (home / 'calls').open('a') as f:
    f.write('curl ' + url + '\n')
dest = sys.argv[sys.argv.index('-o') + 1]
shutil.copyfile(home / ('go-fixture.json' if '?mode=json' in url else 'go-fixture.tar.gz'), dest)
''')
        script.chmod(0o755)

    def test_native_go_and_gopls_install_without_pixi_and_reuse_on_rerun(self):
        self.fake_go_downloads()
        self.spec('tools:\n  - name: go\n  - name: gopls\n')
        self.run_cmd('/bin/bash', 'install.sh')
        records = json.loads((self.home / '.config/me/state/tools.json').read_text())['tools']
        self.assertEqual(records['go']['version'], '1.27.3')
        self.assertEqual(records['gopls']['version'], '0.23.0')
        self.assertEqual(records['go']['origin'], 'installed-by-me')
        self.assertEqual(records['gopls']['origin'], 'installed-by-me')
        self.assertTrue((self.home / '.local/bin/gofmt').is_symlink())
        calls = self.log.read_text()
        self.assertIn('https://go.dev/dl/go1.27.3.', calls)
        self.assertIn('go install golang.org/x/tools/gopls@v0.23.0 GOTOOLCHAIN=local', calls)
        self.assertFalse((self.home / '.pixi').exists())
        self.run_cmd('/bin/bash', 'install.sh')
        self.assertEqual(self.log.read_text(), calls)

    def test_go_checksum_failure_preserves_existing_toolchain(self):
        self.fake_go_downloads(bad_checksum=True)
        self.stub('go', 'echo "go version go1.20.0 test/arch"')
        self.spec('tools:\n  - name: go\n    version: "1.27.3"\n')
        result = self.run_cmd('/bin/bash', 'install.sh', ok=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('invalid archive or checksum', result.stderr)
        self.assertFalse((self.home / '.local/bin/go').exists())
        records = json.loads((self.home / '.config/me/state/tools.json').read_text())['tools']
        self.assertEqual(records['go']['version'], '1.20.0')
        self.assertEqual(records['go']['phase'], 'VersionMismatch')

    def test_missing_go_and_gopls_can_be_previewed_without_pixi(self):
        self.spec('tools:\n  - name: go\n  - name: gopls\n')
        result = self.run_cmd('/bin/bash', 'install.sh', '--dry-run')
        self.assertIn('would install Go 1.27.3 from go.dev', result.stdout)
        self.assertIn('would install gopls v0.23.0 with go install', result.stdout)
        self.assertFalse(self.log.exists())
        self.assertFalse((self.home / '.pixi').exists())

    def test_shared_skills_directory_is_not_mistaken_for_selected_skill_bundle(self):
        directory = self.home / '.agents/skills/unrelated'
        directory.mkdir(parents=True)
        self.spec('tools:\n  - name: skills\n')
        result = self.run_cmd(sys.executable, 'scripts/tools.py')
        row = next(line for line in result.stdout.splitlines() if line.startswith('skills '))
        self.assertIn('missing', row)

    def test_full_template_validates_and_init_does_not_overwrite(self):
        self.run_cmd(str(ROOT / 'bin/me'), 'tools', 'init')
        self.run_cmd(sys.executable, 'scripts/tools.py', 'selection')
        self.assertNotEqual(self.run_cmd(str(ROOT / 'bin/me'), 'tools', 'init', ok=False).returncode, 0)

    def test_extensions_already_installed_are_reused(self):
        self.stub('cursor', 'if [ "$1" = --list-extensions ]; then echo "golang.go@0.1.0"; else echo cursor-install >> "$HOME/calls"; fi')
        self.spec('tools:\n  - name: cursor\n    mode: configure\n  - name: cursor-go\n')
        self.run_cmd('/bin/bash', 'install.sh')
        self.assertFalse(self.log.exists())


if __name__ == '__main__':
    unittest.main()
