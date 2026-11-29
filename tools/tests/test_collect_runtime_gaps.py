#!/usr/bin/env python3
"""Exercise denial/root/ZIP handling without touching an Android device."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

spec = importlib.util.spec_from_file_location('capture', Path(__file__).parents[1] / 'collect-runtime-gaps.py')
capture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(capture)
BTF = struct.pack('<HBBIIIII', 0xeb9f, 1, 0, 24, 0, 0, 0, 1) + b'\0'


class CaptureTests(unittest.TestCase):
    def run_capture(self, args=(), denied=False, root_uid=b'0', bugreport_fail=False,
                    root_timeout=False, root_returncode=0):
        with tempfile.TemporaryDirectory() as tmp:
            calls = []

            def run(cmd, **kwargs):
                calls.append(cmd)
                if 'bugreport' in cmd:
                    if not bugreport_fail:
                        with zipfile.ZipFile(cmd[-1], 'w') as z:
                            z.writestr('bugreport.txt', 'synthetic')
                    return subprocess.CompletedProcess(cmd, int(bugreport_fail))
                if 'id -u' in cmd[-1]:
                    if root_timeout:
                        raise subprocess.TimeoutExpired(cmd, kwargs['timeout'])
                    return subprocess.CompletedProcess(cmd, root_returncode, root_uid, b'')
                if 'exec-out' in cmd and not denied:
                    return subprocess.CompletedProcess(cmd, 0, BTF, b'')
                if denied and ('shell' in cmd or 'exec-out' in cmd):
                    return subprocess.CompletedProcess(cmd, 1, b'', b'cat: Permission denied\n')
                return subprocess.CompletedProcess(cmd, 0, b'synthetic\n', b'')

            with patch.object(sys, 'argv', ['capture', '--output', tmp, *args]), \
                 patch.object(capture.subprocess, 'run', run), \
                 contextlib.redirect_stdout(io.StringIO()):
                try:
                    capture.main()
                except SystemExit:
                    self.assertFalse(list(Path(tmp).glob('*.zip')))
                    self.assertFalse(any('exec-out' in c for c in calls))
                    raise
            archives = list(Path(tmp).glob('myron-runtime-gaps-*.zip'))
            self.assertEqual(len(archives), 1)
            with zipfile.ZipFile(archives[0]) as z:
                entries = {n: z.read(n) for n in z.namelist()}
            return calls, entries, list(Path(tmp).glob('myron-bugreport-*.zip'))

    def test_unprivileged_denial_is_not_valid_btf(self):
        calls, entries, _ = self.run_capture(['--root', 'none'], denied=True)
        self.assertNotIn('vmlinux.btf', entries)
        self.assertIn('vmlinux.btf.error.txt', entries)
        report = json.loads(entries['capture-status.json'])
        self.assertTrue(report['checks']['kernel.txt']['permission_denied'])
        self.assertEqual(report['root_mode'], 'none')
        self.assertFalse(report['root_preflight_verified'])
        self.assertFalse(any('root' in c or 'su -c' in c[-1] for c in calls))

    def test_valid_btf_and_bugreport(self):
        _, entries, reports = self.run_capture(['--bugreport'])
        self.assertEqual(entries['vmlinux.btf'], BTF)
        self.assertEqual(len(reports), 1)

    def test_bugreport_failure_preserves_partial_capture(self):
        _, entries, reports = self.run_capture(['--bugreport'], denied=True, bugreport_fail=True)
        self.assertIn('capture-status.json', entries)
        self.assertFalse(reports)

    def test_missing_root_stops(self):
        with self.assertRaisesRegex(SystemExit, 'Root unavailable'):
            self.run_capture(root_uid=b'2000')

    def test_default_su_wraps_all_evidence_commands(self):
        calls, entries, _ = self.run_capture()
        evidence = [c for c in calls if 'shell' in c or 'exec-out' in c]
        self.assertTrue(evidence)
        self.assertTrue(all(c[-1].startswith('su -c ') for c in evidence))
        self.assertNotIn(['adb', 'root'], calls)
        report = json.loads(entries['capture-status.json'])
        self.assertEqual(report['root_mode'], 'su')
        self.assertTrue(report['root_preflight_verified'])
        self.assertEqual(entries['vmlinux.btf'], BTF)

    def test_root_authorization_timeout_stops(self):
        with self.assertRaisesRegex(SystemExit, 'Root authorization timed out'):
            self.run_capture(root_timeout=True)

    def test_failed_root_command_stops_even_with_zero_uid_output(self):
        with self.assertRaisesRegex(SystemExit, 'Root unavailable'):
            self.run_capture(root_returncode=1)

    def test_explicit_adb_root_is_checked(self):
        calls, _, _ = self.run_capture(['--root', 'adb'])
        self.assertIn(['adb', 'root'], calls)
        self.assertIn(['adb', 'wait-for-device'], calls)

    def test_btf_rejects_truncation_and_text(self):
        for data in (BTF[:-1], b'Permission denied\n', BTF + b'extra'):
            self.assertIsNotNone(capture.validate_btf(data))
        self.assertIsNone(capture.validate_btf(BTF))


if __name__ == '__main__':
    unittest.main()
