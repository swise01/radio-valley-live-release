set -eu
export DOTNET_CLI_HOME=$J/work/dotnet DOTNET_NOLOGO=1 DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1
sdk="$P/sdk"
dir=$(mktemp -d "$J/work/check.XXXXXX")
for file in "$sdk"/packs/Microsoft.NETCore.App.Ref/8.0.34/ref/net8.0/*.dll;do echo "-r:$file";done > "$dir/ref"
"$sdk/dotnet" "$sdk/sdk/8.0.428/Roslyn/bincore/csc.dll" -nologo -noconfig -nostdlib+ -langversion:latest -target:exe -out:"$dir/mock.dll" "@$dir/ref" installer/StableDownload.cs checks/DownloadTests.cs
echo '{"runtimeOptions":{"tfm":"net8.0","framework":{"name":"Microsoft.NETCore.App","version":"8.0.34"}}}' > "$dir/mock.runtimeconfig.json"
"$sdk/dotnet" "$dir/mock.dll" "$dir" "$@"
