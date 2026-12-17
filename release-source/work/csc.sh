set -eu
cd "$J/installer"
export DOTNET_CLI_HOME=$J/work/dotnet DOTNET_NOLOGO=1 DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1
ref=$P/ref/build/.NETFramework/v4.8
compiler="$P/sdk/sdk/8.0.428/Roslyn/bincore/csc.dll"
compile_rvl(){
 "$P/sdk/dotnet" "$compiler" -nologo -noconfig -nostdlib+ -codepage:65001 -langversion:latest -deterministic+ -target:winexe -optimize+ -platform:x64 -win32icon:RadioValleyLive.ico -r:$ref/mscorlib.dll -r:$ref/System.dll -r:$ref/System.Core.dll -r:$ref/System.Drawing.dll -r:$ref/System.Windows.Forms.dll -r:$ref/System.Web.Extensions.dll -r:$ref/Microsoft.CSharp.dll -r:$ref/System.IO.Compression.dll -r:$ref/System.IO.Compression.FileSystem.dll "$@"
}
if [[ $1 == tray ]]; then
 compile_rvl -out:"$A/RadioValleyTray.exe" RadioValleyTray.cs ProgressWindow.cs
elif [[ $1 == cert ]]; then
 compile_rvl -target:exe -out:"$A/RadioValleyAdminCertificate.exe" AdminCertificate.cs
elif [[ $1 == app ]]; then
 compile_rvl -define:RVL_UNINSTALL -out:RadioValleyUninstall.exe WindowsInstalledProduct.cs
 compile_rvl -target:exe -resource:TvPolicy.ps1,RadioValleyLive.TvPolicy -out:"$A/RadioValleyTvPolicy.exe" RadioValleyTvPolicy.cs PolicyDecision.cs
 compile_rvl -out:"$A/RadioValleyTray.exe" RadioValleyTray.cs ProgressWindow.cs
else
 compile_rvl -win32manifest:setup.manifest -resource:emblem.png,RadioValleyLive.emblem -resource:installer-banner.png,RadioValleyLive.banner -r:$ref/System.Runtime.Serialization.dll -r:$ref/System.Xml.dll StableDownload.cs -resource:RadioValleyUninstall.exe,RadioValleyLive.uninstall.exe -out:"$J/deliverables/Radio-Valley-Live-Windows-x64-Setup.exe" RadioValleySetup.cs SetupLayout.cs WindowsInstalledProduct.cs ProgressWindow.cs
fi
