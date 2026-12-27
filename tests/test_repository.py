"""Repository-specific invariants, not a full Supervisor schema validator."""
import hashlib
import json
from pathlib import Path
import re
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'beeper'


class RepositoryTests(unittest.TestCase):
    def setUp(self):
        self.config = yaml.safe_load((APP / 'config.yaml').read_text())
        self.manifest = json.loads((APP / 'artifacts.json').read_text())

    def test_repository_and_app_layout(self):
        repo = yaml.safe_load((ROOT / 'repository.yaml').read_text())
        self.assertEqual(repo['url'], 'https://github.com/achuille/beeper-haos')
        self.assertTrue(repo['name'])
        for name in ('Dockerfile', 'config.yaml', 'README.md', 'DOCS.md', 'CHANGELOG.md'):
            self.assertTrue((APP / name).is_file(), name)
        self.assertFalse((APP / 'Dockerfile.in').exists())
        self.assertFalse((APP / 'build.yaml').exists())
        self.assertFalse((ROOT / 'hacs.json').exists())
        self.assertFalse((ROOT / 'custom_components').exists())

    def test_minimal_privileges(self):
        c = self.config
        for key in ('host_network', 'hassio_api', 'homeassistant_api', 'docker_api', 'ingress'):
            self.assertIs(c[key], False)
        for key in ('privileged', 'full_access', 'map', 'devices', 'ports', 'auth_api',
                    'host_pid', 'host_ipc', 'host_dbus', 'host_uts', 'usb', 'uart', 'gpio'):
            self.assertNotIn(key, c)
        self.assertIs(c['apparmor'], True)
        self.assertIs(c['init'], True)
        self.assertIs(c['tmpfs'], False)

    def test_options_are_not_credentials(self):
        self.assertEqual(self.config['options'], {'onboarding': False})
        self.assertEqual(self.config['schema'], {'onboarding': 'bool'})
        self.assertIs(self.config['stdin'], True)
        for path in (APP / 'translations').glob('*.yaml'):
            content = yaml.safe_load(path.read_text())
            self.assertEqual(set(content['configuration']), {'onboarding'})
            self.assertTrue(content['configuration']['onboarding']['description'])

    def test_experimental_manual_start_and_supported_arch(self):
        self.assertEqual(self.config['stage'], 'experimental')
        self.assertEqual(self.config['boot'], 'manual')
        self.assertEqual(self.config['arch'], ['amd64'])
        self.assertEqual(self.config['timeout'], 90)
        self.assertNotIn('image', self.config)  # No unlicensed prebuilt Server image.

    def test_cold_backup_excludes_only_regenerable_cache(self):
        self.assertEqual(self.config['backup'], 'cold')
        self.assertEqual(self.config['backup_exclude'], ['*_beeper_headless/beeper_runtime_cache'])
        self.assertEqual(self.config['slug'], 'beeper_headless')

    def test_dockerfile_matches_pins_and_version(self):
        docker = (APP / 'Dockerfile').read_text()
        base = self.manifest['base']
        self.assertIn('FROM ' + base['image'] + '@' + base['digest'], docker)
        self.assertIn('ARG BUILD_VERSION=' + self.config['version'], docker)
        self.assertIn('io.hass.type="app"', docker)
        self.assertIn('BEEPER_SKIP_NEW_VERSION_CHECK=true', docker)
        self.assertNotIn('EXPOSE ', docker)
        self.assertNotIn('ADD http', docker)
        self.assertNotRegex(docker, r'(?m)^RUN .*beeper-server')
        self.assertNotIn('curl |', docker)

    def test_docker_context_is_allowlisted(self):
        actual = (APP / '.dockerignore').read_text().splitlines()
        self.assertEqual(actual, ['**', '!Dockerfile', '!artifacts.json',
                                  '!validate_binaries.py', '!launcher.py'])

    def test_source_ci_only_read_access(self):
        workflow = yaml.load((ROOT / '.github/workflows/check.yaml').read_text(), Loader=yaml.BaseLoader)
        self.assertEqual(workflow['permissions'], {'contents': 'read'})
        self.assertEqual(set(workflow['on']), {'push', 'pull_request', 'workflow_dispatch'})
        job = workflow['jobs']['source']
        self.assertEqual(job['runs-on'], 'ubuntu-24.04')
        self.assertLessEqual(int(job['timeout-minutes']), 10)
        steps = job['steps']
        uses = [s['uses'] for s in steps if 'uses' in s]
        self.assertEqual(len(uses), 1)
        self.assertRegex(uses[0], r'^actions/checkout@[0-9a-f]{40}$')
        self.assertEqual(steps[0]['with']['persist-credentials'], 'false')
        runs = '\n'.join(s.get('run', '') for s in steps)
        for forbidden in ('docker ', 'podman ', 'beeper-server', '--download', 'curl ', 'ghcr.io', 'secrets.'):
            self.assertNotIn(forbidden, runs)

    def test_artifact_manifest_has_exact_integrity_pins(self):
        for key in ('server', 'cli'):
            item = self.manifest[key]
            self.assertTrue(item['url'].startswith('https://'))
            self.assertRegex(item['archive_sha256'], r'^[0-9a-f]{64}$')
            self.assertRegex(item['binary_sha256'], r'^[0-9a-f]{64}$')
            self.assertNotEqual(item['archive_sha256'], item['binary_sha256'])
            self.assertGreater(item['archive_bytes'], 0)
        cli = self.manifest['cli']
        self.assertEqual(hashlib.sha256(cli['license_notice'].encode()).hexdigest(), cli['license_notice_sha256'])
        self.assertIs(self.manifest['server']['license_verified'], False)

    def test_docs_do_not_imply_verified_installation(self):
        root_readme = (ROOT / 'README.md').read_text()
        self.assertIn("Installation on Home Assistant OS hasn't been tested", root_readme)
        self.assertIn('403', root_readme)
        docs = (APP / 'DOCS.md').read_text()
        self.assertIn('action: hassio.app_stdin', docs)
        self.assertIn('input:\n    command: status', docs)
        self.assertIn('login_restart', docs)
        self.assertIn('verify_cancel', docs)


if __name__ == '__main__':
    unittest.main()
