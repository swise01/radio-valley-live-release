#!/usr/bin/env bash
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
src=${1:?usage: build.sh PATCHED_SOURCE OUTPUT_DIR [all|native]}
out=${2:?usage: build.sh PATCHED_SOURCE OUTPUT_DIR [all|native]}
mode=${3:-all}
go=${GO:-"$here/toolchain/go/bin/go"}
export GOTOOLCHAIN=local CGO_ENABLED=0
export GOPROXY=https://proxy.golang.org GOSUMDB=sum.golang.org
export GOMODCACHE=${GOMODCACHE:-"$here/gomodcache"} GOCACHE=${GOCACHE:-"$here/gocache"}
export GOFLAGS=""
test "$("$go" env GOVERSION)" = go1.27.5
out=$(python3 -c 'from pathlib import Path;import sys; print(Path(sys.argv[1]).resolve())' "$out")
mkdir -m700 "$out"
cd "$src"
test "$(git rev-parse HEAD)" = e220416fd477324be6d4e85491b1b2903a8bf4ee
test -z "$(git status --short -- go.mod go.sum)"
if [[ $mode == native ]]; then targets=("$("$go" env GOHOSTOS)/$("$go" env GOHOSTARCH)")
elif [[ $mode == all ]]; then targets=(darwin/amd64 darwin/arm64 linux/amd64 linux/arm64 windows/amd64)
else echo 'unknown build mode' >&2; exit 2
fi
for target in "${targets[@]}"; do
  os=${target%/*}; arch=${target#*/}
  filename="go2rtc-managed-$os-$arch"
  if [[ $os == windows ]]; then filename="$filename.exe"; fi
  export GOOS=$os GOARCH=$arch
  "$go" build -p 2 -mod=readonly -trimpath -buildvcs=false -ldflags='-s -w -buildid=' -o "$out/$filename" .
  "$go" list -mod=readonly -deps -f '{{if .Module}}{{.Module.Path}}{{"\t"}}{{.Module.Version}}{{end}}' . |
    LC_ALL=C sort -u > "$out/$filename.deps"
  (cd "$out"; "$go" version -m "$filename") > "$out/$filename.buildinfo"
done
"$go" mod verify
cd "$out"
shasum -a 256 go2rtc-managed-* | grep -vE '\.(deps|buildinfo)$' > SHA256SUMS.txt
