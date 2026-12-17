#!/usr/bin/env bash
# Source from launchers at package root. Preserve platform native interpreter selection.
rvl_run_native() {
  local py="${PWD}/runtime/python/bin/python3"
  if [[ ! -x "$py" ]]; then
    if [[ -d "${PWD}/runtime" ]]; then
      echo 'The bundled runtime is incomplete. Extract the entire package before starting.' >&2
      return 2
    fi
    py=$(command -v python3) || { echo 'Python 3.11+ is required for this system-runtime package.' >&2; return 2; }
  fi
  "$py" -I -c 'import sys;raise SystemExit(0 if sys.version_info >= (3,11) else 1)' ||
    { echo 'The Python runtime cannot start here. Check this package matches your OS and CPU (or install Python 3.11+).' >&2; return 2; }
  exec "$py" -I -B scripts/launch_native.py "$@"
}
