import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "launcher",
    Path(__file__).parents[1] / "launcher.py",
)
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)


class LauncherTests(unittest.TestCase):
    def test_output_projection_drops_secrets(self):
        value = launcher.public_status("ready", {
            "id": "verification-1",
            "accessToken": "SECRET",
            "availableActions": ["sas.confirm", "delete-all"],
            "sas": {
                "emojis": "A B C",
                "decimals": "123 456",
                "recoveryKey": "SECRET",
            },
        })
        self.assertNotIn("SECRET", str(value))
        self.assertEqual(
            value["available_actions"], ["sas.confirm"]
        )

    def test_challenge_changes_with_sas(self):
        a = {"id": "1", "sas": {"emojis": "A"}}
        b = {"id": "1", "sas": {"emojis": "B"}}
        self.assertNotEqual(
            launcher.challenge(a), launcher.challenge(b)
        )

    def test_cli_success_envelope(self):
        with patch.object(launcher, "CLI", sys.executable):
            value = launcher.cli(
                "-c",
                'print(\'{"success":true,"data":{"state":"ready"}}\')',
            )
        self.assertEqual(value, {"state": "ready"})
        self.assertIsNone(launcher.active_cli)

    def test_cli_failure_is_not_replayed(self):
        with patch.object(launcher, "CLI", sys.executable):
            with self.assertRaises(launcher.Rejected) as error:
                launcher.cli(
                    "-c",
                    'print(\'{"success":false,"error":"SECRET"}\')',
                )
        self.assertNotIn("SECRET", str(error.exception))

    def test_output_is_capped(self):
        with (
            patch.object(launcher, "CLI", sys.executable),
            patch.object(launcher, "MAX_OUTPUT", 100),
        ):
            with self.assertRaises(launcher.Rejected):
                launcher.cli("-c", 'print("x"*101)')
        self.assertIsNone(launcher.active_cli)

    def test_cli_timeout(self):
        with (
            patch.object(launcher, "CLI", sys.executable),
            patch.object(launcher, "CLI_TIMEOUT", 0.1),
        ):
            with self.assertRaises(launcher.Rejected):
                launcher.cli(
                    "-c",
                    "import time; time.sleep(10)",
                )
        self.assertIsNone(launcher.active_cli)



# Independent safety review and lifecycle regression tests.
import contextlib
import copy
import io
import json
import os
import signal
import subprocess
import tempfile
import time
import types

mod = launcher
BASE = {'id': 'v-1', 'availableActions': ['sas.confirm'], 'sas': {'emojis': 'A B C', 'decimals': '123 456'}}

class SafetyReviewTests(unittest.TestCase):
    def run_requests(self, requests, states=None, responses=None):
        payload = b''.join(json.dumps(x).encode() + b'\n' for x in requests)
        output = io.StringIO()
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(mod.subprocess, 'Popen'))
            stack.enter_context(patch.object(mod.threading, 'Thread'))
            stack.enter_context(patch.object(mod.signal, 'signal'))
            stack.enter_context(patch.object(mod.sys, 'stdin', types.SimpleNamespace(buffer=io.BytesIO(payload))))
            stack.enter_context(patch.object(mod, 'ensure_target'))
            stack.enter_context(patch.object(mod, 'readiness', side_effect=states or [('verification-in-progress', copy.deepcopy(BASE))] * 10))
            cli = stack.enter_context(patch.object(mod, 'cli', return_value={}, side_effect=responses))
            stack.enter_context(contextlib.redirect_stdout(output))
            with self.assertRaises(mod.Rejected):
                mod.serve_onboarding()
            calls = list(cli.call_args_list)
        events = [json.loads(x) for x in output.getvalue().splitlines()]
        return events, calls

    def test_unshown_sas_is_rejected(self):
        events, calls = self.run_requests([{'command': 'verify_confirm', 'id': 'v-1', 'matches': True}])
        self.assertEqual(calls, [])
        self.assertEqual(events[-1]['event'], 'command_failed')

    def test_wrong_sas_id_is_rejected(self):
        events, calls = self.run_requests([{'command': 'status'}, {'command': 'verify_confirm', 'id': 'wrong', 'matches': True}])
        self.assertEqual(calls, [])
        self.assertEqual(events[-1]['event'], 'command_failed')

    def test_sas_match_requires_exact_boolean(self):
        for value in ('true', 1, False, None):
            with self.subTest(value=value):
                events, calls = self.run_requests([{'command': 'status'}, {'command': 'verify_confirm', 'id': 'v-1', 'matches': value}])
                self.assertEqual(calls, [])
                self.assertEqual(events[-1]['event'], 'command_failed')

    def test_changed_sas_is_rejected(self):
        changed = copy.deepcopy(BASE)
        changed['sas']['emojis'] = 'D E F'
        events, calls = self.run_requests([{'command': 'status'}, {'command': 'verify_confirm', 'id': 'v-1', 'matches': True}], [('verification-in-progress', BASE), ('verification-in-progress', changed)])
        self.assertEqual(calls, [])
        self.assertEqual(events[-1]['event'], 'command_failed')

    def test_matching_shown_sas_is_accepted(self):
        _, calls = self.run_requests([{'command': 'status'}, {'command': 'verify_confirm', 'id': 'v-1', 'matches': True}])
        self.assertEqual([x.args for x in calls], [('verify', 'sas-confirm', '--id=v-1')])

    def test_extra_fields_and_unknown_commands_are_rejected(self):
        events, calls = self.run_requests([{'command': 'status', 'shell': 'id'}, {'command': 'send'}, {'command': ['status']}, ['status']])
        self.assertEqual(calls, [])
        self.assertEqual(sum(x['event'] == 'command_failed' for x in events), 4)

    def test_code_without_pending_login_is_rejected(self):
        events, calls = self.run_requests([{'command': 'login_finish', 'code': '123456'}])
        self.assertEqual(calls, [])
        self.assertEqual(events[-1]['event'], 'command_failed')

    def test_existing_target_auth_is_untouched(self):
        target = {'id': mod.TARGET, 'baseURL': mod.URL, 'managed': False, 'type': 'remote', 'auth': {'accessToken': 'SECRET_SENTINEL'}}
        with patch.object(mod, 'Path') as path, patch.object(mod, 'cli') as cli:
            path.return_value.exists.return_value = True
            path.return_value.read_text.return_value = json.dumps(target)
            mod.ensure_target()
            cli.assert_not_called()
            path.return_value.write_text.assert_not_called()

    def test_existing_target_mismatch_is_rejected(self):
        base = {'id': mod.TARGET, 'baseURL': mod.URL, 'managed': False, 'type': 'remote'}
        for key, value in [('baseURL', 'http://elsewhere.invalid'), ('type', 'desktop'), ('managed', True)]:
            with self.subTest(key=key), patch.object(mod, 'Path') as path, patch.object(mod, 'cli') as cli:
                path.return_value.exists.return_value = True
                path.return_value.read_text.return_value = json.dumps({**base, key: value})
                with self.assertRaises(mod.Rejected):
                    mod.ensure_target()
                cli.assert_not_called()

    def test_cli_failure_output_is_silent(self):
        scripts = [
            "import sys; print('SECRET_SENTINEL', file=sys.stderr); print('SECRET_SENTINEL')",
            "import json; print(json.dumps({'success':False,'error':'SECRET_SENTINEL'}))",
            "import sys; print('SECRET_SENTINEL'); sys.exit(7)",
        ]
        for script in scripts:
            with self.subTest(script=script), patch.object(mod, 'CLI', sys.executable):
                out, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    with self.assertRaises(mod.Rejected) as exc:
                        mod.cli('-c', script)
                self.assertNotIn('SECRET_SENTINEL', out.getvalue() + err.getvalue() + str(exc.exception))
                self.assertIsNone(mod.active_cli)

    @unittest.skipUnless(Path('/proc/self/fd').exists(), 'Linux FD count required')
    def test_repeated_cli_calls_do_not_leak_fds(self):
        before = len(os.listdir('/proc/self/fd'))
        with patch.object(mod, 'CLI', sys.executable):
            for _ in range(20):
                self.assertEqual(mod.cli('-c', 'print(\'{"success":true,"data":{}}\')'), {})
        after = len(os.listdir('/proc/self/fd'))
        self.assertLessEqual(after, before)

    def test_oversized_or_unterminated_stdin_fails_closed(self):
        for payload in (b'x' * (mod.MAX_INPUT+1), b'{"command":"status"}'):
            with self.subTest(length=len(payload)), patch.object(mod.subprocess, 'Popen'), patch.object(mod.threading, 'Thread'), patch.object(mod.signal, 'signal'), patch.object(mod.sys, 'stdin', types.SimpleNamespace(buffer=io.BytesIO(payload))), patch.object(mod, 'cli') as cli, contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(mod.Rejected):
                    mod.serve_onboarding()
                cli.assert_not_called()


    def test_cancel_is_bound_to_current_id_and_action(self):
        current = {'id': 'v-1', 'availableActions': ['cancel']}
        _, calls = self.run_requests(
            [{'command': 'verify_cancel', 'id': 'v-1'}],
            [('verification-in-progress', current)] * 2)
        self.assertEqual([x.args for x in calls], [('verify', 'cancel', '--id=v-1')])
        for request, state in [
            ({'command': 'verify_cancel', 'id': 'wrong'}, current),
            ({'command': 'verify_cancel', 'id': 'v-1'}, BASE),
        ]:
            events, calls = self.run_requests([request], [('verification-in-progress', state)])
            self.assertEqual(calls, [])
            self.assertEqual(events[-1]['event'], 'command_failed')

    def test_duplicate_login_start_does_not_send_second_email(self):
        requests = [{'command': 'login_start', 'email': 'test@example.invalid'}] * 2
        events, calls = self.run_requests(requests, [('needs-login', {})] * 2,
                                          [{'setupRequestID': 'request-1'}])
        self.assertEqual(len(calls), 1)
        self.assertEqual(events[-1]['event'], 'command_failed')
        self.assertNotIn('test@example.invalid', str(events))
        self.assertNotIn('request-1', str(events))

    def test_restart_recovers_lost_request_after_controller_restart(self):
        requests = [
            {'command': 'login_finish', 'code': '111111'},
            {'command': 'login_start', 'email': 'test@example.invalid'},
            {'command': 'login_restart', 'email': 'test@example.invalid'},
            {'command': 'login_finish', 'code': '222222'},
        ]
        events, calls = self.run_requests(requests,
            [('login-in-progress', {}), ('login-in-progress', {}), ('needs-verification', {})],
            [{'setupRequestID': 'new-request'}, {}])
        self.assertEqual([c.args for c in calls], [
            ('auth', 'email', 'start', '--email=test@example.invalid'),
            ('auth', 'email', 'response', '--setup-request-id=new-request', '--code=222222'),
        ])
        self.assertEqual(sum(e['event'] == 'command_failed' for e in events), 2)

    def test_bad_code_retry_and_duplicate_finish(self):
        requests = [
            {'command': 'login_start', 'email': 'test@example.invalid'},
            {'command': 'login_finish', 'code': 'bad code'},
            {'command': 'login_finish', 'code': '111111'},
            {'command': 'login_finish', 'code': '222222'},
            {'command': 'login_finish', 'code': '222222'},
        ]
        events, calls = self.run_requests(requests,
            [('needs-login', {}), ('needs-verification', {})],
            [{'setupRequestID': 'request-1'}, mod.Rejected('request_rejected'), {}])
        self.assertEqual(len(calls), 3)
        self.assertEqual(sum(e['event'] == 'command_failed' for e in events), 3)
        self.assertNotIn('222222', str(events))

    def test_restart_failure_invalidates_previous_request(self):
        requests = [
            {'command': 'login_start', 'email': 'test@example.invalid'},
            {'command': 'login_restart', 'email': 'test@example.invalid'},
            {'command': 'login_finish', 'code': '111111'},
        ]
        events, calls = self.run_requests(requests,
            [('needs-login', {}), ('login-in-progress', {})],
            [{'setupRequestID': 'old-request'}, mod.Rejected('request_rejected')])
        self.assertEqual(len(calls), 2)
        self.assertEqual(sum(e['event'] == 'command_failed' for e in events), 2)

    def test_restart_never_reauthenticates_ready_account(self):
        events, calls = self.run_requests(
            [{'command': 'login_restart', 'email': 'test@example.invalid'}],
            [('ready', {})])
        self.assertEqual(calls, [])
        self.assertEqual(events[-1]['event'], 'command_failed')

class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.children = []
        self.addCleanup(self.cleanup)

    def cleanup(self):
        for p in self.children:
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait(timeout=4)
            for stream in (p.stdin, p.stdout, p.stderr):
                if stream:
                    stream.close()
        for pidfile in self.root.glob('*.pid'):
            try:
                os.kill(int(pidfile.read_text()), signal.SIGKILL)
            except (ProcessLookupError, ValueError):
                pass
        self.tmp.cleanup()

    def wait_file(self, name, timeout=4):
        p = self.root / name
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if p.exists():
                return p.read_text()
            time.sleep(.02)
        self.fail(f'{name} not produced')

    def assert_not_running(self, pid):
        p = Path(f'/proc/{pid}/stat')
        self.assertTrue(not p.exists() or p.read_text().split()[2] == 'Z', f'PID {pid} still running')

    def start_launcher(self, onboarding=True, crash=False):
        (self.root / 'data').mkdir()
        (self.root / 'data/options.json').write_text(json.dumps({'onboarding': onboarding}))
        server_script = self.root / 'server.py'
        server_script.write_text("import os,time,json\nfrom pathlib import Path\n" +
            f"Path({str(self.root / 'server.pid')!r}).write_text(str(os.getpid()))\n" +
            f"Path({str(self.root / 'environment.json')!r}).write_text(json.dumps(dict(os.environ)))\n" +
            ("time.sleep(.25)\nraise SystemExit(7)\n" if crash else "time.sleep(60)\n"))
        cli_script = self.root / 'cli.py'
        cli_script.write_text(f'#!{sys.executable}\nimport os,time\nfrom pathlib import Path\nPath({str(self.root / "cli.pid")!r}).write_text(str(os.getpid()))\ntime.sleep(60)\n')
        cli_script.chmod(0o700)
        driver = self.root / 'driver.py'
        source = str(Path(__file__).parents[1] / 'launcher.py')
        driver.write_text("import importlib.util, pathlib, sys, os\n" +
            f"spec=importlib.util.spec_from_file_location('tested_launcher',{source!r})\n" +
            "m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)\n" +
            f"m.Path=lambda value: pathlib.Path({str(self.root)!r}+value if value.startswith('/data') else value)\n" +
            "real_chmod=os.chmod\n" +
            f"m.os.chmod=lambda value, mode: real_chmod({str(self.root)!r}+value if str(value).startswith('/data') else value, mode)\n" +
            f"m.CLI={str(cli_script)!r}\n" +
            f"m.SERVER_ARGV=[sys.executable,{str(server_script)!r}]\n" +
            "m.ensure_target=lambda:None\nsys.exit(m.main())\n")
        env = dict(os.environ, SUPERVISOR_TOKEN='SECRET_SENTINEL', HASSIO_TOKEN='SECRET_SENTINEL', BEEPER_ACCESS_TOKEN='SECRET_SENTINEL')
        p = subprocess.Popen([sys.executable, str(driver)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True, env=env)
        self.children.append(p)
        self.wait_file('server.pid')
        return p

    def test_idle_stdin_server_crash_exits_launcher(self):
        p = self.start_launcher(crash=True)
        self.assertEqual(p.wait(timeout=5), 1)
        self.assertIn('server_exited', p.stdout.read())

    def test_term_during_cli_stops_server_and_cli(self):
        p = self.start_launcher()
        p.stdin.write('{"command":"status"}\n');p.stdin.flush()
        cli_pid = self.wait_file('cli.pid')
        server_pid = self.wait_file('server.pid')
        p.terminate()
        self.assertEqual(p.wait(timeout=5), 0)
        self.assert_not_running(cli_pid)
        self.assert_not_running(server_pid)
        self.assertNotIn('SECRET_SENTINEL', p.stdout.read()+p.stderr.read())

    def test_normal_mode_exec_no_cli_and_token_scrubbing(self):
        p = self.start_launcher(onboarding=False)
        self.assertEqual(int(self.wait_file('server.pid')), p.pid)
        self.assertFalse((self.root / 'cli.pid').exists())
        env = json.loads(self.wait_file('environment.json'))
        self.assertNotIn('SUPERVISOR_TOKEN', env)
        self.assertNotIn('HASSIO_TOKEN', env)
        self.assertNotIn('BEEPER_ACCESS_TOKEN', env)
        self.assertNotIn('launcher.py', Path(f'/proc/{p.pid}/cmdline').read_bytes().decode())
        p.terminate();p.wait(timeout=5)

    def test_exited_cli_leader_cannot_leave_live_descendant(self):
        pidpath = self.root / 'descendant.pid'
        script = "import os,time,signal\nfrom pathlib import Path\npid=os.fork()\nif pid:\n os._exit(0)\nsignal.signal(signal.SIGTERM,signal.SIG_IGN)\n" + f"Path({str(pidpath)!r}).write_text(str(os.getpid()))\ntime.sleep(60)\n"
        real_stop = mod.stop_group
        with patch.object(mod, 'CLI', sys.executable), patch.object(mod, 'CLI_TIMEOUT', 2), patch.object(mod, 'stop_group', side_effect=lambda p: real_stop(p, seconds=.2)):
            with self.assertRaises(mod.Rejected):
                mod.cli('-c', script)
        pid = self.wait_file('descendant.pid')
        time.sleep(.05)
        self.assert_not_running(pid)

artifact_spec = importlib.util.spec_from_file_location('validate_binaries', Path(__file__).parents[1] / 'validate_binaries.py')
artifact = importlib.util.module_from_spec(artifact_spec)
artifact_spec.loader.exec_module(artifact)

class ArtifactSafetyTests(unittest.TestCase):
    def test_twenty_byte_fake_elf_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'fake'
            h = bytearray(20);h[:6] = b'\x7fELF\x02\x01';h[18:20] = (62).to_bytes(2, 'little');p.write_bytes(h)
            with self.assertRaises(ValueError):artifact.check_elf(p)

    def test_checksum_mismatch_never_invokes_ldd(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(artifact.subprocess, 'run') as run:
            (Path(tmp) / 'beeper').write_bytes(b'invalid')
            with self.assertRaises(ValueError):artifact.validate(tmp, {'cli': {'binary_sha256': '0'*64}})
            run.assert_not_called()

    def test_archive_traversal_link_duplicate_are_rejected(self):
        import tarfile
        for mode in ('traversal', 'link', 'duplicate'):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                archive=Path(tmp)/'input.tar.gz';output=Path(tmp)/'out'
                with tarfile.open(archive, 'w:gz') as package:
                    name='../escape' if mode=='traversal' else 'binary'
                    entry=tarfile.TarInfo(name);entry.size=4
                    if mode=='link':entry.type=tarfile.SYMTYPE;entry.linkname='/etc/passwd';entry.size=0
                    package.addfile(entry, io.BytesIO(b'test') if entry.isfile() else None)
                    if mode=='duplicate':package.addfile(entry, io.BytesIO(b'test'))
                with self.assertRaises(ValueError):artifact.extract_checked(archive,'binary',output,'0'*64)
                self.assertFalse(output.exists())

    def test_backup_filter_excludes_only_runtime_cache(self):
        pattern='*_beeper_headless/beeper_runtime_cache'
        for root in ('/mnt/data/supervisor/apps/data/local_beeper_headless','/mnt/data/supervisor/apps/data/1234abcd_beeper_headless'):
            self.assertTrue(Path(root+'/beeper_runtime_cache').match(pattern))
            for path in ('server','server/cache','server/auth','cli/targets','home','.cache'):
                self.assertFalse(Path(root+'/'+path).match(pattern))

    def test_runtime_cache_on_disk_and_cli_cache_in_image(self):
        config=(Path(__file__).parents[1]/'config.yaml').read_text()
        source=(Path(__file__).parents[1]/'launcher.py').read_text()
        self.assertIn('tmpfs: false',config)
        self.assertIn('"BEEPER_CLI_BINARY_CACHE_DIR": "/opt/beeper/cli-cache"',source)
        self.assertIn('"XDG_CACHE_HOME": "/data/beeper_runtime_cache"',source)


class CleanupRedactionTests(unittest.TestCase):
    def test_wait_timeout_never_exposes_secret_argv(self):
        from unittest.mock import Mock
        child=Mock();child.pid=123456
        child.wait.side_effect=subprocess.TimeoutExpired(['fake-cli','--code=SECRET_SENTINEL'],5)
        output=io.StringIO()
        with patch.object(mod.os,'killpg',side_effect=ProcessLookupError), contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            try:
                mod.stop_group(child)
            except mod.CleanupFailed as exc:
                self.assertNotIn('SECRET_SENTINEL', str(exc))
                self.assertTrue(exc.__suppress_context__)
            else:self.fail('cleanup failure should abort controller')
        self.assertNotIn('SECRET_SENTINEL', output.getvalue())

    def test_server_cleanup_runs_after_cli_cleanup_failure(self):
        from unittest.mock import Mock
        active, server=Mock(),Mock()
        with patch.object(mod,'Path') as path, patch.object(mod.os,'chmod'), patch.object(mod.signal,'signal'), patch.object(mod,'serve_onboarding',side_effect=mod.StopRequested), patch.object(mod,'active_cli',active), patch.object(mod,'server',server), patch.object(mod,'stop_group',side_effect=[mod.CleanupFailed(),None]) as stop:
            path.return_value.read_text.return_value='{"onboarding":true}'
            with self.assertRaises(mod.CleanupFailed):mod.main()
            self.assertEqual(stop.call_args_list[0].args,(active,))
            self.assertEqual(stop.call_args_list[1].args,(server,))

    def test_download_size_and_digest_fail_closed(self):
        import hashlib
        class Response(io.BytesIO):
            url='https://github.com/beeper/cli/pinned'
        item={'url':'https://github.com/beeper/cli/pinned','archive_bytes':4,'archive_sha256':hashlib.sha256(b'test').hexdigest()}
        with tempfile.TemporaryDirectory() as tmp:
            for data,expected in [(b'test',False),(b'tests',True),(b'FAIL',True),(b'tes',True)]:
                with self.subTest(data=data),patch.object(artifact.urllib.request,'urlopen',return_value=Response(data)):
                    if expected:
                        with self.assertRaises(ValueError):artifact.download_checked(item,Path(tmp)/'archive')
                    else:artifact.download_checked(item,Path(tmp)/'archive')

if __name__ == '__main__':
    unittest.main()
