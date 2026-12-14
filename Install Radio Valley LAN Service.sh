#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
if [[ $# -ne 1 || $1 != [0-9]* || $1 == *[!0-9.]* ]]; then
  echo 'Usage: bash "Install Radio Valley LAN Service.sh" TRUSTED_LAN_IPV4' >&2
  exit 2
fi
if [[ $(id -u) == 0 ]]; then echo 'Run as your regular Linux user, not root.' >&2; exit 2; fi
root=$PWD
python=$(command -v python3)
data=${XDG_STATE_HOME:-"$HOME/.local/state"}/radio-valley-live
config=${XDG_CONFIG_HOME:-"$HOME/.config"}/systemd/user
# Avoid interpreting unit-file metacharacters from a moved download or home directory.
for value in "$root" "$python" "$data"; do
  if [[ $value == *%* || $value == *\$* || $value == *\\* || $value == *\"* || $value == *$'\n'* || $value == *$'\r'* ]]; then
    echo 'Use paths without systemd metacharacters.' >&2; exit 2
  fi
done
"$python" -c 'from lan_setup import private_address; import sys; private_address(sys.argv[1])' "$1"
umask 077
mkdir -p -- "$config" "$data"
unit=$config/radio-valley-live.service
if [[ -e $unit || -L $unit ]]; then echo 'Service already exists; refusing to replace it.' >&2; exit 2; fi
(set -o noclobber; cat > "$unit" <<EOF
[Unit]
Description=Radio Valley Live LAN wallboard
[Service]
ExecStart="$python" "$root/server.py" --data "$data" --lan-address $1
Restart=on-failure
RestartSec=15
UMask=0077
[Install]
WantedBy=default.target
EOF
)
systemctl --user daemon-reload
systemctl --user enable --now radio-valley-live.service
printf 'TV: http://%s:8780/\nSetup: http://%s:8781/\n' "$1" "$1"
printf 'Open browser setup within 30 minutes to create your admin password.\n'
printf 'For boot without a login, enable user lingering: sudo loginctl enable-linger %s\n' "$(id -un)"
