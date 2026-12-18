#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
if [[ $# -gt 2 ]]; then
  echo 'Usage: bash "Start Radio Valley LAN.sh" [LAN_IP] [DATA_DIR]' >&2
  exit 2
fi
address=${1:-}
if [[ -z $address ]]; then
  command -v ip >/dev/null || { echo 'Pass your trusted LAN interface IPv4 address as the first argument.' >&2; exit 2; }
  address=$(ip -4 route get 192.0.2.1 | awk '{for(i=1;i<NF;i++)if($i=="src"){print $(i+1);exit}}')
  [[ -n $address ]] || { echo 'No IPv4 route found. Pass your trusted LAN interface IPv4 address.' >&2; exit 2; }
fi
exec python3 rvl_update.py --data "${2:-./private-data}" launch -- --lan-address "$address"
