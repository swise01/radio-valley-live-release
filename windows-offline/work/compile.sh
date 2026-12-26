#!/bin/bash
set -eu
: "${RVL_DOTNET:?Path to dotnet executable}" "${RVL_CSC:?Path to Roslyn csc.dll}" "${RVL_NET48_REF:?Path to .NET Framework 4.8 reference assemblies}"
cd "$(dirname "$0")/../installer"
mkdir -p ../deliverables
compile() {
 "$RVL_DOTNET" "$RVL_CSC" -nologo -noconfig -nostdlib+ -codepage:65001 -langversion:latest -deterministic+ -target:winexe -optimize+ -platform:x64 -win32icon:RadioValleyLive.ico "-r:$RVL_NET48_REF/mscorlib.dll" "-r:$RVL_NET48_REF/System.dll" "-r:$RVL_NET48_REF/System.Core.dll" "-r:$RVL_NET48_REF/System.Drawing.dll" "-r:$RVL_NET48_REF/System.Windows.Forms.dll" "-r:$RVL_NET48_REF/System.Web.Extensions.dll" "-r:$RVL_NET48_REF/Microsoft.CSharp.dll" "-r:$RVL_NET48_REF/System.IO.Compression.dll" "-r:$RVL_NET48_REF/System.IO.Compression.FileSystem.dll" "$@"
}
compile -define:RVL_UNINSTALL -out:RadioValleyUninstall.exe WindowsInstalledProduct.cs
compile -win32manifest:setup.manifest -resource:emblem.png,RadioValleyLive.emblem -resource:installer-banner.png,RadioValleyLive.banner -resource:payload.zip,RadioValleyLive.payload.zip -resource:RadioValleyUninstall.exe,RadioValleyLive.uninstall.exe -out:../deliverables/Radio-Valley-Live-1.3.0-RC1-Windows-x64-Offline-Setup.exe RadioValleySetup.cs SetupLayout.cs WindowsInstalledProduct.cs ProgressWindow.cs
