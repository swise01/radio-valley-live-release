set -euo pipefail
umask 077
root=$(pwd)
export P=${P:-$(dirname "$root")}
export J=$(mktemp -d "$root/work/rebuild.XXXXXX")
export A="$J/tree/windows"
mkdir -p "$J"/{work,installer,deliverables}
cp -R tree "$J/"
cp installer/{*.cs,*.png,*.ico,*.manifest,TvPolicy.ps1} "$J/installer/"
cp work/{csc.sh,linux-head,pi-head,pack.py} "$J/work/"
cd "$J"
bash work/csc.sh cert
bash work/csc.sh app
bash work/csc.sh setup
python3.13 work/pack.py
cd deliverables
shasum -a 256 -c "$root/deliverables/SHA256SUMS.txt"
