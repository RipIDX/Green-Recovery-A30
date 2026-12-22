"""Run from linux with python -m unittest live.test_start."""
import unittest
from unittest.mock import patch
from . import start


class LaunchChecks(unittest.TestCase):
    def setUp(self):
        patches = [patch.object(start, 'ADB', ['adb']),
                   patch.object(start, 'shell'),
                   patch.object(start.sp, 'check_output', side_effect=['serial', 'shell_v2\n']),
                   patch.object(start.sp, 'check_call'),
                   patch.object(start, 'verify_local', return_value='ok')]
        for p in patches:
            self.addCleanup(p.stop)
            p.start()

    def test_read_only_probe(self):
        start.shell.side_effect = ['probe', 'disk /data ext4 rw 0 0']
        with patch("builtins.print"):
            start.check()
        start.sp.check_call.assert_not_called()
        self.assertEqual(start.verify_local.call_count, 2)

    def test_wrong_device(self):
        start.shell.side_effect = ['0', '', 'recovery', 'A307FNXX']
        with self.assertRaisesRegex(SystemExit, 'SM-A305FN'):
            start.identify()
        start.sp.check_call.assert_not_called()

    def test_running_android(self):
        start.shell.side_effect = ['0', 'running']
        with self.assertRaisesRegex(SystemExit, 'Leave Android'):
            start.identify()

    def test_no_data(self):
        start.shell.return_value = 'tmpfs /data tmpfs rw 0 0'
        with self.assertRaisesRegex(SystemExit, 'decrypt'):
            start.upload()
        start.sp.check_call.assert_not_called()

    def test_existing_mismatch(self):
        start.shell.side_effect = ['disk /data f2fs rw,relatime 0 0', '', 'yes', '', 'bad img']
        with self.assertRaisesRegex(SystemExit, 'differs'):
            start.upload()
        start.sp.check_call.assert_not_called()

    def test_low_space(self):
        start.shell.side_effect = ['disk /data ext4 rw 0 0', '', 'no', 'disk 1000 2 998 1% /data']
        with self.assertRaisesRegex(SystemExit, 'free'):
            start.upload()
        start.sp.check_call.assert_not_called()

    def test_upload_and_verify(self):
        start.shell.side_effect = ['disk /data ext4 rw 0 0', '', 'no',
                                   'disk 4000000 1 3999999 1% /data', '', 'ok img',
                                   '', '', '', 'ok runner', '']
        start.upload()
        self.assertEqual(start.sp.check_call.call_count, 2)
        self.assertTrue(start.sp.check_call.call_args_list[0][0][0][-1].endswith('.img.part'))


class AdbSearch(unittest.TestCase):
    def setUp(self):
        from tempfile import TemporaryDirectory
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = start.Path(tmp.name)
        for p in (patch.object(start, 'HERE', self.root), patch.object(start.shutil, 'which', return_value=None)):
            p.start()
            self.addCleanup(p.stop)

    def test_windows_locations(self):
        for folder in [self.root / 'platform-tools', self.root / 'Android SDK' / 'platform-tools', self.root]:
            folder.mkdir(parents=True, exist_ok=True)
            for name in start.WIN_FILES:
                (folder / name).touch(mode=0o755)
            self.assertEqual(start.find_adb(True, {'ANDROID_HOME': str(self.root / 'Android SDK')}),
                             str(folder / 'adb.exe'))
            (folder / 'AdbWinApi.dll').unlink()
            self.assertIsNone(start.find_adb(True, {}))

    def test_no_overwrite(self):
        (self.root / 'platform-tools').mkdir()
        with self.assertRaisesRegex(SystemExit, "incomplete folder"):
            start.install_tools()
