#!/usr/bin/env python3
"""Validate prepared files and compile with absolute paths from any working directory."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

from prepare import ROOT, EXPECTED_CATEGORIES, sha
from verify_dat import verify


def preflight(root):
    root = root.resolve()
    text = root / 'build/text'
    output = root / 'build/dist'
    config = json.loads((root / 'config.json').read_text(encoding='utf-8'))
    errors = []
    names = []
    for entry in config['input']:
        args = entry['args']
        name = args['name']
        names.append(name)
        expected = text / f'{name}.txt'
        if (entry['type'], entry['action']) != ('text', 'add') or name not in EXPECTED_CATEGORIES:
            errors.append(f'Unexpected input: {entry}')
            continue
        actual = (root / args['uri']).resolve()
        if actual != expected:
            errors.append(f'{name}: incorrect input path {actual}; expected {expected}')
        args['uri'] = str(expected)
    if len(names) != len(EXPECTED_CATEGORIES) or set(names) != EXPECTED_CATEGORIES:
        errors.append(f'Config categories mismatch: {names}')
    if len(config['output']) != 1:
        errors.append('Expected exactly one DAT output')
    else:
        entry = config['output'][0]
        args = entry['args']
        if (entry['type'], entry['action']) != ('v2rayGeoIPDat', 'output') or (root / args['outputDir']).resolve() != output or args['outputName'] != 'geoip.dat':
            errors.append(f'Incorrect DAT output: {entry}; expected {output / "geoip.dat"}')
        args['outputDir'] = str(output)
    manifest_path = root / 'build/manifest.json'
    manifest = {}
    if not manifest_path.is_file():
        errors.append(f'Missing manifest: {manifest_path}; run prepare.py first')
    else:
        manifest = json.loads(manifest_path.read_text(encoding='utf-8')).get('categories', {})
        if set(manifest) != EXPECTED_CATEGORIES:
            errors.append('Manifest categories mismatch')
    for name in sorted(EXPECTED_CATEGORIES):
        path = text / f'{name}.txt'
        if not path.is_file() or path.stat().st_size == 0:
            errors.append(f'Missing or empty input: {path}')
        elif name in manifest and sha(path) != manifest[name].get('sha256'):
            errors.append(f'Input checksum mismatch: {path}; rerun prepare.py')
    extra = {p.stem for p in text.glob('*.txt')} - EXPECTED_CATEGORIES
    if extra:
        errors.append(f'Unexpected text categories: {sorted(extra)}')
    if errors:
        raise ValueError('Preflight failed:\n  ' + '\n  '.join(errors))
    output.mkdir(parents=True, exist_ok=True)
    runtime = root / 'build/config.runtime.json'
    runtime.write_text(json.dumps(config, indent=2) + '\n', encoding='utf-8')
    print(f'Preflight OK: {len(names)} inputs; output {output / "geoip.dat"}', flush=True)
    return runtime, output / 'geoip.dat', text


def compile_geoip(root, compiler='geoip'):
    root = root.resolve()
    runtime, dat, text = preflight(root)
    executable = shutil.which(compiler)
    if executable is None:
        raise FileNotFoundError(f'GeoIP compiler not found: {compiler}')
    executable = str(Path(executable).resolve())
    # Never accept a stale DAT if the compiler produces no output.
    dat.unlink(missing_ok=True)
    try:
        subprocess.run([executable, '-c', str(runtime)], cwd=root, check=True)
        if not dat.is_file() or dat.stat().st_size == 0:
            raise FileNotFoundError(f'Compiler did not produce {dat}')
        verify(dat, text)
    except BaseException:
        dat.unlink(missing_ok=True)
        raise
    return dat


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', default='geoip', help='Path or executable name of V2Fly geoip')
    parser.add_argument('--check-only', action='store_true', help='Validate inputs without compiling')
    args = parser.parse_args()
    try:
        if args.check_only:
            preflight(ROOT)
        else:
            compile_geoip(ROOT, args.compiler)
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        sys.exit(f'GeoIP build failed: {exc}')
