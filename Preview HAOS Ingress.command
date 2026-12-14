#!/bin/bash
set -e
cd -- "$(dirname -- "$0")"
printf '%s\n' 'Open http://127.0.0.1:8791/ to review the local ingress simulation.'
printf '%s\n' 'This uses fictional data and has no connection to Home Assistant OS.'
printf '%s\n' 'Press Control-C to stop.'
exec python3 preview_gateway.py
