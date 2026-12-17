"""Build source-only components from reviewed files at HEAD, outside the checkout."""
import hashlib
from pathlib import Path
import subprocess
import sys
import zipfile

root = Path(__file__).resolve().parents[1]
target = Path(sys.argv[1]).resolve()
target.mkdir(exist_ok=True, parents=True)
groups = {
    'Val': ['components/val', 'starter-kit/val.py', 'starter-kit/val-bank.json',
            'starter-kit/val-visit.js', 'starter-kit/test_val_visit.js', 'starter-kit/examples/val-standby'],
    'Managed-Relay': ['components/relay', 'release-source/relay'],
    'Cards-HA': ['components/cards', 'release-source/tree/linux/optional-cards',
                 'examples/home-assistant-dashboard.yaml'],
    'NWS': ['components/nws', 'starter-kit/examples/nws'],
}

def git(*args):
    return subprocess.check_output(['git', *args], cwd=root)

def manifest(files):
    return ''.join(f'{hashlib.sha256(data).hexdigest()}  {name}\n'
                   for name, data in sorted(files.items())).encode()

archives = {}
for label, paths in groups.items():
    files = {}
    for path in ['LICENSE', *paths]:
        names = git('ls-tree', '-r', '--name-only', 'HEAD', '--', path).decode().splitlines()
        if not names:
            raise SystemExit(f'Missing source at {path}')
        for name in names:
            files[name] = git('show', 'HEAD:' + name)
    files['README.md'] = ('# Radio Valley Live 1.1.0 | ' + label +
                          '\n\n[Run, test and licensing notes](' + paths[0] +
                          '/README.md)\n\nCheck the files from this directory with '
                          '**shasum -a 256 -c SHA256SUMS.txt**. See LICENSE for AGPL-3.0. '
                          'Bundled third-party works retain their own notices.\n').encode()
    files['SHA256SUMS.txt'] = manifest(files)
    stem = 'Radio-Valley-Live-1.1.0-' + label + '-Source'
    archive = target / (stem + '.zip')
    with zipfile.ZipFile(archive, 'x') as z:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(stem + '/' + name, (2026, 12, 16, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    archives[archive.name] = archive.read_bytes()
with (target / 'Components-1.1.0-SHA256SUMS.txt').open('xb') as out:
    out.write(manifest(archives))
