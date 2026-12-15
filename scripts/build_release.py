"""Build standalone, HAOS and static packages from explicit source inputs."""
from argparse import ArgumentParser
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
import re
from shutil import copy2
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
ART = tuple('art/'+name for name in ('now.webp','weather.webp','power.webp','climate.webp','systems.webp','family.webp','water.svg','safety.svg','thunderstorm.svg'))
SHARED = (
    'server.py', 'settings.py', 'sources.py', 'weather.py', 'cards.py', 'val.py', 'val-bank.json',
    'relay_client.py', 'ha_signin.py', 'device_profiles.py', 'device_fixtures.py', 'lan_setup.py', 'geocode.py', 'family_month.py', 'daylight.py', 'calendar-requirements.txt',
    'LICENSE',
    'admin/admin.js', 'admin/index.html', 'admin/style.css', 'admin/world.svg',
    'viewer/index.html', 'viewer/demo.html', 'viewer/demo-alerts.js', 'viewer/demo-alerts.css', 'viewer/style.css', 'viewer/viewer.js', 'viewer/val-visit.js',
    'viewer/fixtures.js', 'viewer/example-cards.js', 'viewer/family-month.js',
    'viewer/family-month.css', 'viewer/identity.css', 'viewer/identity.js', 'viewer/installed-warning.js', 'viewer/installed-alerts.css', 'viewer/possible.css', 'viewer/possible.js', *(f'viewer/{name}' for name in ART), *(f'viewer/home-build/{name}' for name in ('index.html','original.css','review.css','review.js')),
)
HOME_BUILD = ('home-build/index.html','home-build/original.css','home-build/review.css','home-build/review.js')
DEMO = (*ART,*HOME_BUILD, 'identity.css', 'identity.js', 'possible.css', 'possible.js', 'demo-alerts.css', 'demo-alerts.js', 'style.css', 'viewer.js', 'val-visit.js', 'fixtures.js', 'example-cards.js', 'family-month.js', 'family-month.css')
GALLERY = ('gallery.html', 'gallery.css', 'showcase.html', 'showcase.js', 'showcase.css')
GUIDES = ('CONNECTED_SETUP.md', 'CUSTOMIZE_WITH_CODEX.md', 'HOME_ASSISTANT.md', 'RELEASE.md', 'DEMO_UPDATE.md', 'IDENTITY.md', 'WEATHER_LAYOUT.md', 'DEVICE_ONBOARDING_PREVIEW.md')
COMPANIONS = (
    'examples/home-assistant-dashboard.yaml', 'relay/LICENSE-go2rtc', 'relay/NOTICE.md',
    'relay/README.md', 'relay/compose.yaml', 'relay/go2rtc.example.yaml',
)
HAOS = ('Dockerfile', 'README.md', 'config.yaml', 'run_app.py')
CAPTURE = re.compile(r'screenshots/[A-Za-z0-9][A-Za-z0-9_-]*\.(jpg|png|webp)')


class GalleryImages(HTMLParser):
    def __init__(self):
        super().__init__()
        self.files = set()

    def handle_starttag(self, tag, attrs):
        if tag != 'img':
            return
        image = dict(attrs).get('src', '')
        if not CAPTURE.fullmatch(image):
            raise ValueError('Gallery images must be local, explicit screenshot paths')
        self.files.add(PurePosixPath(image).as_posix())


def approved_copy(source, target):
    if not source.is_file() or source.is_symlink() or not source.resolve().is_relative_to(ROOT):
        raise ValueError(f'Missing or unsafe release input: {source.name}')
    target.parent.mkdir(parents=True, exist_ok=True)
    copy2(source, target)


def copy_list(files, target, source=ROOT):
    for name in files:
        approved_copy(source/name, target/name)


def publish_preview(source, output, *, exact=False):
    """Keep local profiles in preview directories out of independently built ZIPs."""
    files = [file.relative_to(source) for file in source.rglob('*') if file.is_file()]
    if output.is_symlink() or (output.exists() and not output.is_dir()):
        raise ValueError('Preview output must be an ordinary directory')
    if exact and output.exists():
        existing = {file.relative_to(output) for file in output.rglob('*') if file.is_file() or file.is_symlink()}
        if existing-set(files):
            raise ValueError('Use a fresh output directory to avoid mixing old files into the static demo')
    for rel in files:
        target = output/rel
        if any(path.is_symlink() for path in (target, *target.parents) if path.is_relative_to(output)):
            raise ValueError('Preview output contains a symlink')
        target.parent.mkdir(parents=True, exist_ok=True)
        copy2(source/rel, target)


def build(output):
    output.mkdir(parents=True, exist_ok=True)
    gallery = (ROOT/'docs'/'gallery.html').read_text(encoding='utf-8')
    parser = GalleryImages()
    parser.feed(gallery)
    captures = sorted(parser.files)
    documents = [f'docs/{file}' for file in (*GUIDES, *GALLERY, *captures)]
    with TemporaryDirectory(prefix='.release-build-', dir=output) as directory:
        scratch = Path(directory)
        static = scratch/'pages-demo'
        approved_copy(ROOT/'viewer'/'demo.html', static/'index.html')
        page=static/'index.html'
        page.write_text(page.read_text(encoding='utf-8').replace('../docs/gallery.html','gallery.html'),encoding='utf-8')
        copy_list(DEMO, static, ROOT/'viewer')
        copy_list([*GALLERY, *captures], static, ROOT/'docs')
        (static/'gallery.html').write_text(gallery.replace('../viewer/demo.html', 'index.html'), encoding='utf-8')
        (static/'.nojekyll').touch()
        approved_copy(ROOT/'LICENSE', static/'LICENSE')
        standalone = scratch/'standalone'/'Radio Valley Live'
        app = scratch/'haos'/'radio_valley_live'
        copy_list(('README.md', 'docs/badges/home-assistant-optional.svg', 'Start Radio Valley.command', 'Start Radio Valley LAN.sh', 'Install Radio Valley LAN Service.sh', *SHARED, *documents, *COMPANIONS), standalone)
        copy_list(HAOS, app, ROOT/'haos-app')
        copy_list(SHARED, app/'app')
        copy_list(('Preview HAOS Ingress.command', 'preview_gateway.py', 'START HERE.md', *documents, *COMPANIONS), app.parent)
        advanced = scratch/'advanced-val'
        copy_list(('README.md','bank.json','config.example.json','selector.py','test_selector.py','fixture.example.json'), advanced, ROOT/'advanced-val')
        archives = []
        for label, folder in (('Radio Valley Live 1.0 - Standalone', standalone.parent),
                              ('Radio Valley Live 1.0 - HAOS', app.parent),
                              ('Radio Valley Live 1.0 - Offline Demo', static),
                              ('Radio Valley Live 1.0 - Advanced Val', advanced)):
            archive = scratch/(label+'.zip')
            with ZipFile(archive, 'w', compression=ZIP_DEFLATED) as bundle:
                for file in sorted(folder.rglob('*')):
                    if file.is_file():
                        bundle.write(file, file.relative_to(folder))
            with ZipFile(archive) as bundle:
                if bundle.testzip() is not None:
                    raise ValueError('Invalid release ZIP')
            archives.append(archive)
        for folder in ('pages-demo', 'standalone', 'haos'):
            publish_preview(scratch/folder, output/folder, exact=folder=='pages-demo')
        for archive in archives:
            destination = output/archive.name
            archive.replace(destination)
            print(f'{sha256(destination.read_bytes()).hexdigest()}  {destination.name}')


if __name__ == '__main__':
    args = ArgumentParser()
    args.add_argument('output', type=Path)
    build(args.parse_args().output)
