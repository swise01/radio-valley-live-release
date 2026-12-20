"""Explicit Windows tray update. Download the official offline Setup, then hand off to its upgrade UI."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import sysconfig
import tempfile
from time import monotonic
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT)]
from check_windows_updates import ASSET_DIGEST, RELEASE_ROOT, classify, fetch_latest, version
from private_permissions import owner_private

MAX_BYTES = 512_000_000
HOSTS = {'github.com', 'release-assets.githubusercontent.com', 'objects.githubusercontent.com'}
OWNER = 'WiseHQ.RadioValleyLive.Install.v1'
REGISTRY = r'Software\Microsoft\Windows\CurrentVersion\Uninstall\WiseHQ.RadioValleyLive'


def select_setup(current, release):
    result = classify(current, release)
    if result['state'] != 'newer':
        return result['state'], None
    tag = result['tag']
    name = f'Radio-Valley-Live-{tag[1:]}-Windows-x64-Offline-Setup.exe'
    matches = [a for a in release['assets'] if isinstance(a, dict) and a.get('name') == name]
    url = f'{RELEASE_ROOT}/download/{tag}/{name}'
    if len(matches) != 1:
        return 'no_matching_asset', None
    a = matches[0]
    if (a.get('state') != 'uploaded' or a.get('browser_download_url') != url
            or type(a.get('size')) is not int or not 0 < a['size'] <= MAX_BYTES
            or not isinstance(a.get('digest'), str) or not ASSET_DIGEST.fullmatch(a['digest'])):
        return 'no_matching_asset', None
    return 'newer', (name, url, a['size'], a['digest'][7:])


def safe_url(url):
    try:
        p = urlsplit(url)
        return (p.scheme == 'https' and p.hostname in HOSTS and p.port in (None,443)
                and p.username is None and p.password is None and not p.fragment)
    except ValueError:
        return False


class AssetRedirect(HTTPRedirectHandler):
    max_repeats = 2
    max_redirections = 3

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not safe_url(newurl):
            raise ValueError('Unexpected release asset location.')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download_setup(asset, target, opener=None):
    name, url, size, expected = asset
    if not safe_url(url) or target.name != name:
        raise ValueError('Unexpected setup path.')
    digest = hashlib.sha256()
    count = 0
    created = False
    deadline = monotonic() + 240
    req = Request(url, headers={'Accept':'application/octet-stream','User-Agent':'Radio-Valley-Live-Explicit-Update'})
    try:
        with (opener or build_opener(AssetRedirect)).open(req, timeout=15) as source:
            if source.status != 200 or not safe_url(source.geturl()):
                raise ValueError('Unexpected download response.')
            declared = source.headers.get('Content-Length')
            if declared is not None and declared != str(size):
                raise ValueError('Release size did not match.')
            with target.open('xb') as stream:
                created = True
                while True:
                    if monotonic() > deadline:
                        raise TimeoutError('Download timed out.')
                    chunk = source.read(65536)
                    if not chunk:
                        break
                    count += len(chunk)
                    if count > size:
                        raise ValueError('Release size did not match.')
                    digest.update(chunk)
                    stream.write(chunk)
                stream.flush()
                os.fsync(stream.fileno())
        if count != size or digest.hexdigest() != expected:
            raise ValueError('Release checksum did not match.')
    except BaseException:
        if created:
            target.unlink(missing_ok=True)
        raise


def installed_directory(current):
    if sys.platform != 'win32' or sysconfig.get_platform() != 'win-amd64':
        raise ValueError('This update requires an installed Windows x64 station.')
    import winreg
    local = Path(os.environ['LOCALAPPDATA']).absolute()
    program = local/'Programs'/'Radio Valley Live'
    data = local/'Radio Valley Live'
    if ROOT != program.resolve() or any(p.is_symlink() or p.is_junction() for p in (program,program.parent,data,local)):
        raise ValueError('Use the installed app, not a portable copy.')
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REGISTRY) as key:
        def value(name):return winreg.QueryValueEx(key,name)[0]
        if (value('WiseHQOwner') != OWNER or Path(value('InstallLocation')).resolve() != ROOT
                or version(value('DisplayVersion')) != version(current['version'])):
            raise ValueError('Installed registration does not match.')
    marker = program/'.rvl-program-owner'
    if marker.is_symlink() or marker.read_text(encoding='ascii') != OWNER or not owner_private(data):
        raise ValueError('Installed program or update storage cannot be verified.')
    return data


def main():
    stage = target = None
    handed_off = False
    try:
        current = json.loads((ROOT/'WINDOWS-BUILD.json').read_text(encoding='utf-8'))
        data = installed_directory(current)
        state, asset = select_setup(current, fetch_latest())
        if state != 'newer':
            print(json.dumps({'state':state})); return 0
        stage = Path(tempfile.mkdtemp(prefix='verified-update-', dir=data))
        if not owner_private(stage):
            raise ValueError('Update directory is not private.')
        target = stage/asset[0]
        download_setup(asset,target)
        if not owner_private(target) or installed_directory(current) != data:
            raise ValueError('Install or permissions changed during download.')
        # Setup validates its embedded payload and the installed version independently,
        # prompts before changing programs, and retains the existing settings folder.
        subprocess.Popen([str(target)],cwd=str(stage),stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,close_fds=True)
        handed_off = True
        print(json.dumps({'state':'setup_opened'})); return 0
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        print(json.dumps({'state':'update_failed'})); return 1
    finally:
        if not handed_off and stage is not None:
            try:
                if target is not None:
                    target.unlink(missing_ok=True)
                stage.rmdir()
            except OSError:
                pass


if __name__ == '__main__':
    raise SystemExit(main())
