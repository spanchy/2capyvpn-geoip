"""Regression tests for the preparation/compilation filesystem contract."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from prepare import ROOT, SOURCES, EXPECTED_CATEGORIES, source_path
from compile_geoip import preflight, compile_geoip
from verify_dat import verify
from ipset_ops import read_nets, normalize, op_difference, op_intersection
from ipaddress import ip_network


class TestBuildPaths(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='geoip path test ')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'project'
        self.root.mkdir()
        for name in ('prepare.py', 'ipset_ops.py', 'verify_dat.py', 'compile_geoip.py', 'config.json', 'sources.json'):
            shutil.copyfile(ROOT / name, self.root / name)
        local = self.root / 'changes'
        local.mkdir()
        inputs = self.root / 'build/sources'
        inputs.mkdir(parents=True)
        fixtures = {name: '192.0.2.0/24' for name in SOURCES}
        fixtures.update(antifilter='192.0.2.1/32', blocked='192.0.2.2/32', cdn='192.0.2.3/32\n198.51.100.0/24', discord4='192.0.2.4/32', discord6='2001:db8::1/128', telegram='192.0.2.5/32', cloudflare4='192.0.2.6/32', cloudflare6='2001:db8::2/128', meta='192.0.2.11/32\n2001:db8::3/128', roblox4='192.0.2.12/32')
        fixtures['cloudflare_asn'] = '104.28.0.0/14\n2001:db8:ffff::/48'
        for name, value in fixtures.items():
            path = source_path(name, inputs)
            if name == 'openai_voice':
                value = json.dumps({'prefixes': [{'ipv4Prefix': '192.0.2.13/32'}]})
            path.write_text(value + '\n')
        for name, value in {'direct':'192.0.2.0/24', 'list-del':'192.0.2.7/32', 'custom':'192.0.2.8/32', 'threema':'192.0.2.9/32', 'roblox':'192.0.2.10/32', 'private':'10.0.0.0/8'}.items():
            (local / f'{name}.txt').write_text(value + '\n')
        self.foreign = Path(self.temp.name)
        self.run_prepare()

    def run_prepare(self):
        subprocess.run([sys.executable, str(self.root / 'prepare.py'), '--offline'], cwd=self.foreign, check=True, capture_output=True)

    def test_all_paths(self):
        runtime, dat, text = preflight(self.root)
        cfg = json.loads(runtime.read_text())
        manifest = json.loads((self.root / 'build/manifest.json').read_text())
        self.assertEqual(manifest['cloudflare_coverage']['added_by_asn']['ipv4_addresses'], 262144)
        self.assertEqual(manifest['cloudflare_coverage']['added_by_asn']['ipv6_cidr'], 1)
        self.assertIn('104.28.0.0/14', (text / 'cloudflare.txt').read_text())
        self.assertNotIn('104.28.0.0/14', (text / 'custom.txt').read_text())
        self.assertEqual(manifest['cdn_filter']['removed_local_total']['ipv4_addresses'], 1)
        self.assertEqual(manifest['cdn_filter']['restored_to_direct']['ipv4_addresses'], 1)
        self.assertEqual(manifest['cdn_filter']['after_local_filter']['ipv4_addresses'], 256)
        self.assertEqual({p.stem for p in text.glob('*.txt')}, EXPECTED_CATEGORIES)
        for entry in cfg['input']:
            args = entry['args']
            path = Path(args['uri'])
            self.assertTrue(path.is_absolute() and path.is_file())
            self.assertEqual(path, text / f"{args['name']}.txt")
        args = cfg['output'][0]['args']
        self.assertEqual(Path(args['outputDir']) / args['outputName'], dat)
        self.assertTrue(dat.parent.is_dir())
        subprocess.run([sys.executable, str(self.root / 'compile_geoip.py'), '--check-only'], cwd=self.foreign, check=True, capture_output=True)

    def test_missing_or_invalid_expanded_cloudflare(self):
        path = self.root / 'build/sources/cloudflare_asn.txt'
        original = path.read_text()
        for invalid in (None, '', '<html>error</html>', '104.28.0.0/14', '0.0.0.0/0\n2001:db8::/32'):
            with self.subTest(invalid=invalid):
                if invalid is None:
                    path.unlink()
                else:
                    path.write_text(invalid)
                with self.assertRaises(subprocess.CalledProcessError):
                    self.run_prepare()
                self.assertFalse((self.root / 'build/manifest.json').exists())
                path.write_text(original)
                self.run_prepare()

    def test_dat_uses_official_not_expanded_cloudflare(self):
        text = self.root / 'build/text'
        manifest = self.root / 'build/manifest.json'
        actual = {p.stem: normalize(read_nets(p)) for p in text.glob('*.txt')}
        dat = self.root / 'build/dist/geoip.dat'
        # Exercise the verifier independently of the external Go compiler.
        with patch('verify_dat.decode', return_value=actual):
            verify(dat, text)
            manifest_data = manifest.read_bytes()
            manifest.unlink()
            with self.assertRaises(FileNotFoundError):
                verify(dat, text)
            manifest.write_bytes(manifest_data)
            for key in ('discord', 'custom', 'ban-ru'):
                actual[key] = normalize(actual[key] + [ip_network('104.28.0.0/14')])
                (text / f'{key}.txt').write_text('\n'.join(map(str, actual[key])) + '\n')
            with self.assertRaisesRegex(ValueError, 'Discord exceeds official Cloudflare'):
                verify(dat, text)

    def test_manual_cloudflare_subnets_survive_prepare_and_verify(self):
        custom = self.root / 'changes/custom.txt'
        manual = [ip_network(s) for s in ('104.28.0.0/16', '104.29.128.0/18',
                  '104.29.192.0/20', '104.29.224.0/19', '104.30.0.0/19')]
        with custom.open('a') as f:
            f.write('104.16.0.0/12\n' + '\n'.join(map(str, manual)) + '\n')
        self.run_prepare()
        _, dat, text = preflight(self.root)
        actual = {p.stem: normalize(read_nets(p)) for p in text.glob('*.txt')}
        for key in ('custom', 'ban-ru'):
            self.assertFalse(op_difference(manual, actual[key]), key)
            self.assertEqual(op_intersection([ip_network('104.28.0.0/14')], actual[key]), normalize(manual), key)
        self.assertFalse(op_intersection(manual, actual['discord']))
        with patch('verify_dat.decode', return_value=actual):
            verify(dat, text)

    def test_every_missing_or_empty_input(self):
        for name in sorted(EXPECTED_CATEGORIES):
            path = self.root / 'build/text' / f'{name}.txt'
            data = path.read_bytes()
            for empty in (False, True):
                with self.subTest(name=name, empty=empty):
                    if empty:
                        path.write_bytes(b'')
                    else:
                        path.unlink()
                    with self.assertRaisesRegex(ValueError, f'{name}\\.txt'):
                        preflight(self.root)
                    path.write_bytes(data)

    def test_wrong_config_paths(self):
        path = self.root / 'config.json'
        original = path.read_text()
        for i in range(len(EXPECTED_CATEGORIES)):
            cfg = json.loads(original)
            cfg['input'][i]['args']['uri'] = './wrong.txt'
            path.write_text(json.dumps(cfg))
            with self.assertRaisesRegex(ValueError, 'incorrect input path'):
                preflight(self.root)
        cfg = json.loads(original)
        cfg['output'][0]['args']['outputDir'] = './wrong'
        path.write_text(json.dumps(cfg))
        with self.assertRaisesRegex(ValueError, 'Incorrect DAT output'):
            preflight(self.root)

    def test_stale_or_extra_input(self):
        path = self.root / 'build/text/ban-ru.txt'
        path.write_text('192.0.2.1/32\n')
        with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
            preflight(self.root)
        self.run_prepare()
        extra = path.with_name('old.txt')
        extra.write_text('192.0.2.1/32\n')
        with self.assertRaisesRegex(ValueError, 'Unexpected text'):
            preflight(self.root)
        self.run_prepare()
        self.assertFalse(extra.exists())
        preflight(self.root)

    def test_missing_manifest_after_failed_prepare(self):
        (self.root / 'build/sources/antifilter.txt').unlink()
        with self.assertRaises(subprocess.CalledProcessError):
            self.run_prepare()
        with self.assertRaisesRegex(ValueError, 'Missing manifest'):
            preflight(self.root)

    def test_no_stale_dat_on_compiler_failure(self):
        _, dat, _ = preflight(self.root)
        dat.write_bytes(b'old')
        with patch('compile_geoip.subprocess.run'):
            with self.assertRaisesRegex(FileNotFoundError, 'did not produce'):
                compile_geoip(self.root, sys.executable)
        self.assertFalse(dat.exists())
        dat.write_bytes(b'old')
        with patch('compile_geoip.subprocess.run', side_effect=subprocess.CalledProcessError(1, 'geoip')):
            with self.assertRaises(subprocess.CalledProcessError):
                compile_geoip(self.root, sys.executable)
        self.assertFalse(dat.exists())

    def test_real_compiler(self):
        compiler = os.environ.get('GEOIP_TEST_COMPILER')
        if not compiler:
            self.skipTest('Set GEOIP_TEST_COMPILER to run the real V2Fly compiler')
        subprocess.run([sys.executable, str(self.root / 'compile_geoip.py'), '--compiler', compiler], cwd=self.foreign, check=True)
        self.assertTrue((self.root / 'build/dist/geoip.dat').is_file())


if __name__ == '__main__':
    unittest.main()
