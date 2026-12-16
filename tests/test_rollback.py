import json
from pathlib import Path
import sys
import unittest

import test_tools


class RollbackTest(unittest.TestCase):
    setUp = test_tools.ToolsTest.setUp
    tearDown = test_tools.ToolsTest.tearDown
    stub = test_tools.ToolsTest.stub
    spec = test_tools.ToolsTest.spec
    run_cmd = test_tools.ToolsTest.run_cmd
    def test_snapshot_restores_files_links_and_preserves_later_edits(self):
        self.spec('tools:\n  - name: shell\n    mode: configure\n')
        rc = self.home / '.bashrc'
        rc.write_text('original shell configuration\n')
        rc.chmod(0o640)
        profile = self.home / '.bash_profile'
        profile.symlink_to('old-profile')
        before = self.run_cmd(sys.executable, 'scripts/rollback.py', 'create').stdout.strip()
        rc.write_text('installer modification\n')
        profile.unlink()
        profile.write_text('new profile')
        new = self.home / '.profile'
        new.write_text('added by installer')
        self.run_cmd(sys.executable, 'scripts/rollback.py', 'finish', before)
        rc.write_text('user changed this after installing\n')
        self.run_cmd(sys.executable, 'scripts/rollback.py', 'restore', before)
        self.assertEqual(rc.read_text(), 'user changed this after installing\n')
        self.run_cmd(sys.executable, 'scripts/rollback.py', 'restore', before, '--apply')
        self.assertEqual(rc.read_text(), 'original shell configuration\n')
        self.assertEqual(rc.stat().st_mode & 0o777, 0o640)
        self.assertTrue(profile.is_symlink())
        self.assertEqual(str(profile.readlink()), 'old-profile')
        self.assertFalse(new.exists())
        folder = self.home / '.config/me/rollbacks' / before
        saved = [p for d in folder.glob('later-edits-*') for p in d.iterdir()]
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0].read_text(), 'user changed this after installing\n')
        # Excluded configurations are not part of the snapshot.
        data = json.loads((folder / 'snapshot.json').read_text())
        self.assertNotIn(str(self.home / '.gitconfig'), [p['path'] for p in data['paths']])
        self.assertNotIn(str(self.home / '.claude/settings.json'), [p['path'] for p in data['paths']])
        self.run_cmd(sys.executable, 'scripts/rollback.py', 'restore', before, '--apply')
        self.assertEqual(rc.read_text(), 'original shell configuration\n')


if __name__ == '__main__':
    unittest.main()
