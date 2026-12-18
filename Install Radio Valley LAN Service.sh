#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
if [[ ( $# -ne 1 && $# -ne 3 ) || $1 != [0-9]* || $1 == *[!0-9.]* ]]; then
  echo 'Usage: bash "Install Radio Valley LAN Service.sh" TRUSTED_LAN_IPV4 [--stable-update-key VERIFIED_RELEASE_PUBLIC_KEY]' >&2
  exit 2
fi
if [[ $# -eq 3 && $2 != --stable-update-key ]]; then echo 'Expected --stable-update-key.' >&2; exit 2; fi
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
update_service=$config/radio-valley-live-update-check.service
update_timer=$config/radio-valley-live-update-check.timer
if [[ -e $unit || -L $unit ]]; then echo 'Service already exists; refusing to replace it.' >&2; exit 2; fi
(set -o noclobber; cat > "$unit" <<EOF
[Unit]
Description=Radio Valley Live LAN wallboard
[Service]
ExecStart="$python" "$root/rvl_update.py" --data "$data" launch -- --lan-address $1
Restart=on-failure
RestartSec=15
UMask=0077
[Install]
WantedBy=default.target
EOF
)
if [[ $# -eq 3 ]]; then
  (set -o noclobber; cat > "$update_service" <<EOF
[Unit]
Description=Stage a signed stable update for Radio Valley Live
[Service]
Type=oneshot
ExecStart="$python" "$root/rvl_update.py" --data "$data" stage
UMask=0077
EOF
)
  (set -o noclobber; cat > "$update_timer" <<'EOF'
[Unit]
Description=Periodically check for a signed stable Radio Valley Live update
[Timer]
OnCalendar=daily
RandomizedDelaySec=30m
Persistent=true
[Install]
WantedBy=timers.target
EOF
)
fi
systemctl --user daemon-reload
systemctl --user enable --now radio-valley-live.service
if [[ $# -eq 3 ]]; then systemctl --user enable --now radio-valley-live-update-check.timer; fi
printf 'TV: http://%s:8780/\nSetup: http://%s:8781/\n' "$1" "$1"
printf 'Open browser setup within 30 minutes to create your admin password.\n'
printf 'For boot without a login, enable user lingering: sudo loginctl enable-linger %s\n' "$(id -un)"
