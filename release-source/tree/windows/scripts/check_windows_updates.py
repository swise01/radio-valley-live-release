"""User-invoked official release notes check. Never downloads or installs updates."""
from collections.abc import Mapping
from pathlib import Path
import argparse
from datetime import date
from html.parser import HTMLParser
from urllib.parse import urljoin
import json
import re
import sys
import sysconfig
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
REPO = 'swise01/radio-valley-live-release'
API = f'https://api.github.com/repos/{REPO}/releases/latest'
RELEASE_ROOT = f'https://github.com/{REPO}/releases'
ASSET_PATTERN = 'Radio-Valley-Live-{version}-Windows-x64.zip'
ASSET_DIGEST = re.compile(r'sha256:[0-9a-f]{64}\Z')
ARCH = 'x64'
MAX_RESPONSE = 1_000_000
NUMBER = r'(?:0|[1-9][0-9]{0,5})'
PATTERN = re.compile(rf'({NUMBER})\.({NUMBER})(?:\.({NUMBER}))?\Z')
CANDIDATE_PATTERN = re.compile(rf'({NUMBER})\.({NUMBER})\.({NUMBER})-rc\.([1-9][0-9]{{0,5}})\Z')
CHANNEL = 'stable'
PY_WINDOWS = 'https://www.python.org/downloads/windows/'
PY_SOURCE = 'https://www.python.org/downloads/source/'
PY_SCHEDULE = 'https://peps.python.org/pep-0745/#lifespan'
PY_SERIES = (3,14)
PY_HTML_LIMIT = 4_000_000
PY_VERSION_RE = r'3\.14\.(?:0|[1-9][0-9]{0,3})'
PY_EMBED = re.compile(rf'https://www\.python\.org/ftp/python/({PY_VERSION_RE})/python-\1-embed-amd64\.zip\Z')
PY_TAR = re.compile(rf'https://www\.python\.org/ftp/python/({PY_VERSION_RE})/Python-\1(?:\.tgz|\.tar\.xz)\Z')


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def version(value, tagged=False):
    if not isinstance(value, str) or (tagged and not value.startswith('v')):
        raise ValueError('Expected a stable numeric version.')
    raw=value[1:] if tagged else value
    match = PATTERN.fullmatch(raw)
    if match is not None:
        return tuple(int(n or 0) for n in match.groups())+(1_000_000,)
    # Only an installed version may be a candidate. Official fetches remain stable-only.
    match=CANDIDATE_PATTERN.fullmatch(raw) if not tagged else None
    if match is None:raise ValueError('Expected a valid release version.')
    return tuple(int(n) for n in match.groups())


def fetch_latest(opener=None):
    req = Request(API, headers={'Accept':'application/vnd.github+json',
                                'User-Agent':'Radio-Valley-Live-Manual-Update-Check'})
    with (opener or build_opener(NoRedirect)).open(req, timeout=8) as f:
        if f.status != 200 or f.geturl() != API or f.headers.get_content_type() != 'application/json':
            raise ValueError('The official release check returned an unexpected response.')
        body = f.read(MAX_RESPONSE + 1)
    if len(body) > MAX_RESPONSE:
        raise ValueError('The official release response exceeded the size limit.')
    return json.loads(body)


def app_failure(exc):
    """Classify failures without exposing URLs, proxy details, or untrusted error text."""
    reason = 'invalid_official_metadata'
    result = {'state':'check_failed'}
    if isinstance(exc, HTTPError):
        code = exc.code
        result['httpStatus'] = code
        headers = exc.headers or {}
        retry = headers.get('Retry-After', '')
        reset = headers.get('X-RateLimit-Reset', '')
        if code == 429 or (code == 403 and (
                headers.get('X-RateLimit-Remaining') == '0' or retry)):
            reason = 'github_rate_limited'
            for field, value in (('retryAfterSeconds', retry), ('rateLimitResetUtc', reset)):
                if re.fullmatch(r'[0-9]{1,10}', value):
                    result[field] = int(value)
        elif code == 404:
            reason = 'github_release_not_found'
        elif code in (301, 302, 303, 307, 308):
            reason = 'unexpected_redirect'
        else:
            reason = 'github_http_error'
    elif isinstance(exc, (OSError, URLError)):
        reason = 'github_network_error'
    return {**result, 'reason':reason}


class PythonListing(HTMLParser):
    """Collect exact packaged archive versions from an official listing, never fetch an archive."""
    def __init__(self, index, pattern):
        super().__init__(convert_charrefs=True)
        self.index,self.pattern=index,pattern
        self.versions=set()

    def handle_starttag(self, tag, attrs):
        if tag!='a':return
        href=next((v for n,v in attrs if n=='href'),None)
        if not isinstance(href,str) or len(href)>240:return
        try:link=urljoin(self.index,href)
        except ValueError:return
        match=self.pattern.fullmatch(link)
        if match:self.versions.add(match.group(1))


def fetch_python_listing(index, opener=None):
    if index not in (PY_WINDOWS,PY_SOURCE):raise ValueError('Unapproved Python listing.')
    req=Request(index,headers={'Accept':'text/html','User-Agent':'Radio-Valley-Live-Manual-Update-Check'})
    with (opener or build_opener(NoRedirect)).open(req,timeout=8) as f:
        if f.status!=200 or f.geturl()!=index or f.headers.get_content_type()!='text/html':
            raise ValueError('Unexpected official Python listing response.')
        body=f.read(PY_HTML_LIMIT+1)
    if len(body)>PY_HTML_LIMIT:raise ValueError('Python listing exceeded size limit.')
    return body.decode('utf-8')


def python_support(today=None):
    # PEP 745 gives a month, not an exact October cutoff.
    now=today or date.today()
    return {'scheduledEol':'2030-10','eolSchedulePassed':now>=date(2030,11,1),
            'source':PY_SCHEDULE}


def check_runtime(listing=fetch_python_listing, info=None, platform_name=None, arch_name=None, today=None):
    vi=sys.version_info if info is None else info
    plat=sys.platform if platform_name is None else platform_name
    arch=sysconfig.get_platform() if arch_name is None else arch_name
    installed='.'.join(str(n) for n in vi[:3])
    support=python_support(today)
    summary={'installed':installed,'series':'3.14','architecture':'x64','support':support}
    if plat!='win32' or arch!='win-amd64' or sys.implementation.name!='cpython' or tuple(vi[:2])!=PY_SERIES or vi[3]!='final':
        return {**summary,'state':'unsupported_runtime'}
    baseline=tuple(vi[:3])+(1_000_000,)
    try:
        windows=PythonListing(PY_WINDOWS,PY_EMBED)
        windows.feed(listing(PY_WINDOWS));windows.close()
    except (OSError,ValueError):
        return {**summary,'state':'check_failed','detailsUrl':PY_WINDOWS}
    latest_win=max(windows.versions,key=version,default=None)
    if latest_win and version(latest_win)>baseline:
        return {**summary,'state':'newer','latestWindows':latest_win,'detailsUrl':PY_WINDOWS}
    try:
        sources=PythonListing(PY_SOURCE,PY_TAR)
        sources.feed(listing(PY_SOURCE));sources.close()
    except (OSError,ValueError):
        return {**summary,'state':'source_check_failed','latestWindows':latest_win,'detailsUrl':PY_WINDOWS}
    latest_src=max(sources.versions,key=version,default=None)
    if not latest_src:
        return {**summary,'state':'source_check_failed','latestWindows':latest_win,'detailsUrl':PY_WINDOWS}
    if version(latest_src)>baseline:
        return {**summary,'state':'newer_without_windows_embed','latestWindows':latest_win,
                'latestSource':latest_src,'detailsUrl':PY_SOURCE}
    if latest_win is None:
        return {**summary,'state':'windows_package_not_listed','latestWindows':None,
                'latestSource':latest_src,'detailsUrl':PY_WINDOWS}
    return {**summary,'state':'not_newer','latestWindows':latest_win,'latestSource':latest_src,'detailsUrl':PY_WINDOWS}


def print_runtime(report):
    print(f"\nBundled CPython {report['installed']} (Windows x64):")
    state=report['state']
    if state=='newer':
        print(f"Official Windows x64 CPython {report['latestWindows']} embed is listed. "
              'Wait for an updated Radio Valley Live bundle; do not replace files by hand.')
    elif state=='newer_without_windows_embed':
        print(f"Python.org lists CPython {report['latestSource']} source but no corresponding newer Windows x64 embed. "
              'It may be source-only, or Windows binaries may not be listed yet.')
    elif state=='not_newer':
        print('No newer final Python 3.14 Windows x64 embed was reported.')
    elif state=='windows_package_not_listed':
        print('No Python 3.14 Windows x64 embed was listed; a Windows update cannot be confirmed.')
    elif state in ('check_failed','source_check_failed'):
        print('Could not complete the official Python release check. The app result is independent.')
    else:
        print('Runtime check is only for a final Windows x64 CPython 3.14 bundle.')
    if report.get('detailsUrl'):print(report['detailsUrl'])
    if report['support']['eolSchedulePassed']:
        print('The published Python 3.14 support schedule has passed; verify current Python.org guidance.')
    else:
        print('PEP 745 schedules 3.14 support to about October 2030; later security releases may be source only.')


def safe_notes(body):
    if not isinstance(body, str):
        return ''
    # Never emit terminal escape sequences, C0 controls, hidden direction switches or tabs.
    body = ''.join(ch for ch in body[:6000] if ch == '\n' or not unicodedata.category(ch).startswith('C'))
    return '\n'.join(line[:200] for line in body.splitlines()[:20]).strip()


def classify(current, info):
    if not isinstance(current,Mapping) or current.get('architecture')!=ARCH:
        raise ValueError('This checker only supports packaged Windows x64.')
    installed = version(current.get('version'))
    expected_channel='candidate' if installed[3]!=1_000_000 else CHANNEL
    if current.get('channel')!=expected_channel:
        raise ValueError('The installed release channel does not match its version.')
    if not isinstance(info, Mapping) or info.get('draft') is not False or info.get('prerelease') is not False:
        raise ValueError('The release was not a verified stable release.')
    tag = info.get('tag_name')
    newest = version(tag, tagged=True)
    href = f'{RELEASE_ROOT}/tag/{tag}'
    if info.get('html_url') != href:
        raise ValueError('The release URL did not match the official repository.')
    if newest <= installed:
        return {'state':'not_newer', 'tag':tag}
    assets = info.get('assets')
    if not isinstance(assets, list) or len(assets) > 100:
        raise ValueError('The asset listing did not match the official release format.')
    name = ASSET_PATTERN.format(version=tag[1:])
    matching = [a for a in assets if isinstance(a, Mapping) and a.get('name') == name]
    url = f'{RELEASE_ROOT}/download/{tag}/{name}'
    if len(matching) != 1:
        return {'state':'no_matching_asset', 'tag':tag}
    asset = matching[0]
    digest = asset.get('digest')
    # Check GitHub's metadata assertion only; this checker never fetches ZIP bytes
    # and does not claim verification of the actual file or a publisher signature.
    if (asset.get('state') != 'uploaded' or asset.get('browser_download_url') != url
            or type(asset.get('size')) is not int or not 0 < asset['size'] <= 512_000_000
            or not isinstance(digest, str) or ASSET_DIGEST.fullmatch(digest) is None):
        return {'state':'no_matching_asset', 'tag':tag}
    return {'state':'newer', 'tag':tag, 'release':href, 'notes':safe_notes(info.get('body'))}


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--json', action='store_true', help='One machine-readable result; never opens a browser.')
    cli.add_argument('--no-browser', action='store_true', help='Never ask to open a browser.')
    args = cli.parse_args(argv)
    current = None
    try:
        metadata = json.loads((ROOT / 'WINDOWS-BUILD.json').read_text(encoding='utf-8'))
        if not isinstance(metadata, Mapping) or metadata.get('architecture') != ARCH or metadata.get('channel') not in (CHANNEL,'candidate'):
            raise ValueError('This checker is for the packaged Windows x64 stable build only.')
        parsed=version(metadata.get('version'))
        if metadata.get('channel')!=('candidate' if parsed[3]!=1_000_000 else CHANNEL):
            raise ValueError('Installed release channel does not match its version.')
        current = metadata
    except FileNotFoundError:
        update = {'state':'check_failed', 'reason':'build_metadata_missing'}
    except (OSError, ValueError):
        update = {'state':'check_failed', 'reason':'build_metadata_invalid'}
    if current is not None:
        try:
            update = classify(current, fetch_latest())
        except (OSError, ValueError) as exc:
            update = app_failure(exc)
    runtime=check_runtime()
    failed = update['state'] == 'check_failed'
    if args.json:
        installed={'installed':current['version']} if current else {}
        print(json.dumps({'schema':1,**installed,**update,'runtime':runtime},ensure_ascii=True,separators=(',',':')))
        return int(failed)
    if failed:
        reason = update['reason']
        messages = {
            'github_rate_limited': 'GitHub is temporarily limiting requests. Try again later.',
            'github_release_not_found': 'GitHub did not return a public stable release for this repository.',
            'github_network_error': 'Could not connect to the official GitHub update service.',
            'build_metadata_missing': 'This installation is missing its Windows build information.',
            'build_metadata_invalid': 'This installation has invalid Windows build information.',
        }
        print(messages.get(reason, 'Could not verify the official stable app release.'),file=sys.stderr)
        print('Nothing was downloaded or changed.',file=sys.stderr)
        print_runtime(runtime)
        return 1
    print_runtime(runtime)
    print(f"Installed Windows x64 release baseline: {current['version']}")
    if update['state'] == 'not_newer':
        print(f"No newer stable release was reported (latest: {update['tag']}).")
        return 0
    if update['state'] == 'no_matching_asset':
        print(f"{update['tag']} is newer, but no matching Windows x64 package with official SHA-256 metadata was listed. No update offered.")
        return 0
    print(f"Newer stable Windows x64 release: {update['tag']}\n{update['release']}")
    if update['notes']:
        print(f"\nRelease notes from GitHub (excerpt):\n{update['notes']}")
    print('\nRead-only check. No download, installation or automatic update is performed.')
    if not args.no_browser and sys.stdin.isatty():
        try:
            if input('Open the official release page? [y/N] ').strip().lower() in ('y','yes'):
                webbrowser.open(update['release'], new=2)
        except (EOFError, KeyboardInterrupt, webbrowser.Error):
            pass
    return 0


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(errors='backslashreplace')
    raise SystemExit(main())
