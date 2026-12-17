"""Private Raspberry Pi host and optional, separate Chromium launcher."""
import fcntl
import os
from pathlib import Path
import platform
import sys

ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT),str(ROOT/'vendor')]


def require_pi():
    if (sys.platform!='linux' or platform.machine().lower() not in ('arm64','aarch64')
            or sys.maxsize<=2**32 or 'microsoft' in platform.release().lower()
            or not os.confstr('CS_GNU_LIBC_VERSION').startswith('glibc ')):
        raise ValueError('Requires native 64-bit ARM Linux with glibc.')
    if not (3,11)<=sys.version_info[:2]<=(3,13):
        raise ValueError('Use the distro Python 3.11 through 3.13.')
    if not os.geteuid():raise ValueError('Use your regular account.')


def check_runtime():
    import sqlite3,ssl,icalendar,recurring_ical_events,dateutil,tzdata,x_wr_timezone,six,click
    from zoneinfo import ZoneInfo
    ZoneInfo('America/Chicago')
    if not ssl.create_default_context().get_ca_certs():
        raise ValueError('The system certificate store is unavailable.')
    for module in (icalendar,recurring_ical_events,dateutil,tzdata,x_wr_timezone,six,click):
        if not Path(module.__file__).resolve().is_relative_to(ROOT/'vendor'):
            raise ValueError('Calendar dependencies are incomplete.')


def main():
    require_pi()
    os.umask(0o077)
    for key in ('RVL_ADMIN_PASSWORD','RVL_HOUSEHOLD_PASSWORD'):os.environ.pop(key,None)
    lock=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        fcntl.flock(lock,fcntl.LOCK_SH|fcntl.LOCK_NB)
        if sys.argv[1:] == ['kiosk']:
            from scripts.pi_kiosk import run
            return run()
        if sys.argv[1:2]!=['start']:raise ValueError('Use ./start or ./kiosk without a URL.')
        check_runtime()
        from scripts.launch_native import launch
        return launch(sys.argv[2:])
    finally:os.close(lock)


if __name__=='__main__':
    try:sys.exit(main())
    except KeyboardInterrupt:sys.exit(130)
    except (ImportError,OSError,ValueError,EOFError) as error:
        print('Radio Valley Live:',error,file=sys.stderr)
        sys.exit(2)
