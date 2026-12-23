"""Claude trust merge; every test runs against a temporary HOME."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = str(ROOT / 'scripts/claude_trust.py')


class ClaudeTrustTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name).resolve()
        self.list = self.home / 'trusted-paths'
        self.list.write_text('# comment\n\n~/dev/one\n/opt/two\n')
        self.config = self.home / '.claude.json'
        self.env = dict(os.environ, HOME=str(self.home), ME_TRUSTED_PATHS=str(self.list),
                        PYTHONPYCACHEPREFIX=str(self.home / 'pycache'))
        self.env.pop('ME_CALLER_PWD', None)

    def tearDown(self):
        self.tmp.cleanup()

    def run_script(self, *args, ok=True, cwd=None):
        result = subprocess.run([sys.executable, SCRIPT, *args], env=self.env, text=True, cwd=cwd,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if ok:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def projects(self):
        return json.loads(self.config.read_text())['projects']

    def test_apply_adds_only_missing_entries_and_keeps_everything_else(self):
        self.config.write_text(json.dumps({'oauth': 'secret', 'projects': {
            '/opt/two': {'allowedTools': ['x']}, '/other': {'hasTrustDialogAccepted': True}}}, indent=2))
        self.config.chmod(0o600)
        self.run_script('apply')
        data = json.loads(self.config.read_text())
        self.assertEqual(data['oauth'], 'secret')
        self.assertTrue(data['projects'][str(self.home / 'dev/one')]['hasTrustDialogAccepted'])
        self.assertEqual(data['projects']['/opt/two'], {'allowedTools': ['x'], 'hasTrustDialogAccepted': True})
        self.assertTrue(data['projects']['/other']['hasTrustDialogAccepted'])
        self.assertEqual(self.config.stat().st_mode & 0o777, 0o600)

    def test_apply_is_idempotent_and_keeps_the_trailing_newline_choice(self):
        self.config.write_text('{"projects": {}}')
        self.run_script('apply')
        first = self.config.read_text()
        self.assertFalse(first.endswith('\n'))
        self.run_script('apply')
        self.assertEqual(self.config.read_text(), first)

    def test_a_declined_repo_is_left_alone_and_reported(self):
        path = str(self.home / 'dev/one')
        self.config.write_text(json.dumps({'projects': {path: {'hasTrustDialogAccepted': False}}}))
        result = self.run_script('apply')
        self.assertFalse(self.projects()[path]['hasTrustDialogAccepted'])
        self.assertIn('declined', result.stderr)

    def test_missing_config_is_skipped_not_created(self):
        result = self.run_script('apply')
        self.assertFalse(self.config.exists())
        self.assertIn('run claude once', result.stderr)

    def test_invalid_json_is_left_untouched(self):
        self.config.write_text('{broken')
        result = self.run_script('apply', ok=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.config.read_text(), '{broken')

    def test_dry_run_changes_nothing(self):
        self.config.write_text('{"projects": {}}')
        result = self.run_script('apply', '--dry-run')
        self.assertEqual(self.config.read_text(), '{"projects": {}}')
        self.assertIn('would trust', result.stdout)

    def test_relative_list_entry_is_rejected(self):
        self.list.write_text('dev/one\n')
        self.config.write_text('{"projects": {}}')
        self.assertNotEqual(self.run_script('apply', ok=False).returncode, 0)

    def test_add_resolves_a_worktree_to_its_main_checkout_and_applies(self):
        repo = self.home / 'dev/repo'
        repo.mkdir(parents=True)
        git = ['git', '-c', 'user.name=t', '-c', 'user.email=t@t', '-C', str(repo)]
        subprocess.run(git + ['init', '-q'], check=True)
        subprocess.run(git + ['commit', '-q', '--allow-empty', '-m', 'init'], check=True)
        tree = self.home / 'worktrees/repo/feat'
        subprocess.run(git + ['worktree', 'add', '-q', '-b', 'feat', str(tree)], check=True)
        self.config.write_text('{"projects": {}}')
        self.run_script('add', str(tree))
        self.assertIn('~/dev/repo\n', self.list.read_text())
        self.assertTrue(self.projects()[str(repo)]['hasTrustDialogAccepted'])
        self.run_script('add', str(repo))
        self.assertEqual(self.list.read_text().count('~/dev/repo\n'), 1)

    def test_add_defaults_to_the_callers_directory(self):
        repo = self.home / 'dev/repo'
        repo.mkdir(parents=True)
        subprocess.run(['git', '-C', str(repo), 'init', '-q'], check=True)
        self.config.write_text('{"projects": {}}')
        self.env['ME_CALLER_PWD'] = str(repo)
        self.run_script('add')
        self.assertIn('~/dev/repo\n', self.list.read_text())

    def test_add_refuses_the_home_directory(self):
        result = self.run_script('add', str(self.home), ok=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('\n~\n', self.list.read_text())


if __name__ == '__main__':
    unittest.main()
