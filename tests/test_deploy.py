"""`me deploy` against a stub ssh that runs commands in a second temp home."""
import hashlib
import io
import json
from pathlib import Path
import platform
import shutil
import subprocess
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent

REX = '''#!/bin/sh
[ "$1" != --autostart=false ] || shift
case "$1 $2" in
  "version ") echo "rex @VERSION@" ;;
  "server status") [ -f "$HOME/running" ] || exit 1; echo "pid: 1"; echo "version: $(cat "$HOME/running")" ;;
  "server start") echo "@VERSION@" > "$HOME/running"; echo start >> "$HOME/calls" ;;
  "server stop") echo stop >> "$HOME/calls" ;;
esac
'''


class DeployTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name).resolve()
        self.local, self.remote, self.bin, self.www = (base / n for n in ('local', 'remote', 'bin', 'www'))
        for d in (self.local, self.remote, self.bin, self.www):
            d.mkdir()
        # A clone of the working tree, so tests see uncommitted scripts and can commit freely.
        self.repo = self.local / 'me.dev'
        shutil.copytree(ROOT, self.repo, symlinks=True,
                        ignore=shutil.ignore_patterns('.git', '__pycache__', 'tools.local.yaml'))
        self.git('init', '-q', '-b', 'main')
        self.commit('one')
        self.env = {'HOME': str(self.local), 'PATH': f'{self.bin}:/usr/bin:/bin:/usr/sbin:/sbin'}
        self.stub('ssh', f'''[ "$1" != -t ] || shift
echo "$1" >> "{base}/hosts"
[ "$1" = box ] || exit 255
shift
exec env -i HOME="{self.remote}" PATH="$PATH" sh -c "$*"''')
        self.stub('uname', f'''if [ "$HOME" = "{self.remote}" ] && [ "$1" = -sm ]; then echo "Linux x86_64"; else exec {shutil.which('uname')} "$@"; fi''')
        self.stub('curl', f'''echo "$2" >> "{base}/curl"
case "$2" in */api/releases/*) cp "{self.www}/list" "$4" ;; *) cp "{self.www}/archive" "$4" ;; esac''')

    def tearDown(self):
        self.tmp.cleanup()

    def stub(self, name, body):
        path = self.bin / name
        path.write_text('#!/bin/sh\n' + body + '\n')
        path.chmod(0o755)

    def git(self, *args, cwd=None):
        return subprocess.run(('git', '-c', 'user.name=t', '-c', 'user.email=t@example.com', '-c', 'core.hooksPath=/dev/null') + args,
                              cwd=str(cwd or self.repo), check=True, text=True, stdout=subprocess.PIPE).stdout.strip()

    def commit(self, text):
        (self.repo / 'marker').write_text(text)
        self.git('add', '-A')
        self.git('commit', '-q', '-m', text)

    def deploy(self, *args, ok=True):
        result = subprocess.run(('/bin/bash', 'bin/me', 'deploy') + args, cwd=str(self.repo), env=self.env,
                                text=True, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if ok:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def release(self, version, sha=None):
        data = REX.replace('@VERSION@', version).encode()
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode='w:gz') as tar:
            info = tarfile.TarInfo('rex')
            info.size, info.mode = len(data), 0o755
            tar.addfile(info, io.BytesIO(data))
        (self.www / 'archive').write_bytes(buf.getvalue())
        (self.www / 'list').write_text(json.dumps({'version': version, 'artifacts': [{
            'filename': 'rex-linux-amd64.tar.gz', 'downloadUrl': 'https://example.com/rex.tar.gz',
            'sha256': sha or hashlib.sha256(buf.getvalue()).hexdigest()}]}))

    def test_first_run_clones_and_only_shows_the_plan(self):
        result = self.deploy('box')
        checkout = self.remote / 'dev/me.dev'
        self.assertEqual(self.git('rev-parse', 'HEAD', cwd=checkout), self.git('rev-parse', 'HEAD'))
        self.assertEqual((checkout / 'tools.local.yaml').read_text(), (ROOT / 'tools/tools.remote.yaml').read_text())
        self.assertIn('nothing will be written', result.stdout)
        self.assertFalse((self.remote / '.bashrc').exists())
        self.assertFalse((self.remote / '.config/me').exists())

    def test_later_runs_fast_forward_and_keep_the_host_selection(self):
        self.deploy('box')
        checkout = self.remote / 'dev/me.dev'
        mine = 'tools:\n  - name: shell\n    mode: configure\n'
        (checkout / 'tools.local.yaml').write_text(mine)
        self.commit('two')
        (self.repo / 'marker').write_text('uncommitted')
        result = self.deploy('box')
        self.assertIn('uncommitted changes are not sent', result.stdout)
        self.assertEqual((checkout / 'marker').read_text(), 'two')
        self.assertEqual((checkout / 'tools.local.yaml').read_text(), mine)
        self.assertEqual(self.git('rev-parse', 'origin/main', cwd=checkout), self.git('rev-parse', 'HEAD'))

    def test_install_applies_and_a_moved_checkout_is_still_found(self):
        self.deploy('box', '--install')
        self.assertIn('>>> me.dev', (self.remote / '.bashrc').read_text())
        old, new = self.remote / 'dev/me.dev', self.remote / 'src'
        old.rename(new)
        link = self.remote / '.config/me/root'
        link.unlink()
        link.symlink_to(new)
        self.commit('two')
        self.deploy('box')
        self.assertEqual((new / 'marker').read_text(), 'two')
        self.assertFalse(old.exists())

    def test_diverged_or_switched_checkouts_are_left_alone(self):
        self.deploy('box')
        checkout = self.remote / 'dev/me.dev'
        (checkout / 'marker').write_text('made on the host')
        self.git('commit', '-qam', 'host work', cwd=checkout)
        head = self.git('rev-parse', 'HEAD', cwd=checkout)
        self.commit('two')
        self.assertIn('was not updated', self.deploy('box', ok=False).stderr)
        self.assertEqual(self.git('rev-parse', 'HEAD', cwd=checkout), head)
        self.git('switch', '-q', '-c', 'feature', cwd=checkout)
        self.assertIn('is on feature, not main', self.deploy('box', ok=False).stderr)

    def test_rex_is_verified_installed_started_and_not_restarted(self):
        self.release('1.0.1')
        self.deploy('box', '--rex')
        cli = self.remote / '.local/bin/rex'
        self.assertIn('1.0.1', cli.read_text())
        self.assertTrue((self.remote / '.local/bin/rex-open').is_symlink())
        self.assertEqual((self.remote / 'calls').read_text(), 'start\n')
        # Same version: nothing is downloaded again.
        downloads = Path(self.tmp.name) / 'curl'
        downloads.unlink()
        self.deploy('box', '--rex')
        self.assertNotIn('rex.tar.gz', downloads.read_text())
        # New version: the binary is replaced, the running server is not.
        self.release('1.0.2')
        result = self.deploy('box', '--rex')
        self.assertIn('1.0.2', cli.read_text())
        self.assertIn('still runs 1.0.1', result.stderr)
        self.assertEqual((self.remote / 'calls').read_text(), 'start\n')
        self.assertEqual(list(self.remote.glob('.rex-install.*')), [])

    def test_rex_checksum_mismatch_sends_nothing(self):
        self.release('1.0.1', sha='0' * 64)
        self.assertIn('does not match', self.deploy('box', '--rex', ok=False).stderr)
        self.assertFalse((self.remote / '.local').exists())
        self.assertFalse((self.remote / 'dev').exists())

    def test_bad_usage_and_unreachable_host_fail_clearly(self):
        for args in ((), ('-oProxyCommand=x',), ('box', 'other'), ('box', '--nope')):
            self.assertIn('me deploy <ssh-host>', self.deploy(*args, ok=False).stderr)
        self.assertFalse((Path(self.tmp.name) / 'hosts').exists())
        self.assertIn('cannot use nowhere', self.deploy('nowhere', ok=False).stderr)


if __name__ == '__main__':
    unittest.main()
