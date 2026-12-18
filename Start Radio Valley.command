#!/bin/bash
set -e
cd -- "$(dirname -- "$0")"
command -v python3 >/dev/null || { printf '%s\n' 'Install Python 3.11 or later, then reopen this launcher.'; exit 1; }
printf '%s\n' 'Viewer: http://127.0.0.1:8780/  |  Local admin: http://127.0.0.1:8781/'
printf '%s\n' 'Admin username is admin. The first launch uses a new review profile in this folder.'
read -r -s -p 'Choose a local admin password (14+ characters): ' RVL_ADMIN_PASSWORD
printf '\n'
export RVL_ADMIN_PASSWORD
if [ "${#RVL_ADMIN_PASSWORD}" -lt 14 ]; then
  printf '%s\n' 'Use at least 14 characters and start the launcher again.'
  exit 1
fi
printf '%s\n' 'Press Control-C in this window to stop both ports.'
exec python3 rvl_update.py --data ./private-review-data launch
