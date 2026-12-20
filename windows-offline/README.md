# Radio Valley Live 1.2.0 Windows x64 Offline Setup source

This archive contains the installer and uninstaller source for the Windows x64 Offline Setup. The installer embeds the released 1.2.0 Windows app ZIP; it does not download the app. Optional network integrations and update checking are separate.

- Windows app ZIP: **Radio-Valley-Live-1.2.0-Windows-x64.zip**, SHA-256 **23a4be8f53851e1d2dac5066b803fcd740914e55f35405d178d3c4da745f7eee**.
- Offline Setup EXE: **Radio-Valley-Live-1.2.0-Windows-x64-Offline-Setup.exe**, SHA-256 **51499b599405f531205c7de102208f4ddf37d825cda08018e91f9ae673ef8fb2**.
- The corresponding app source and build instructions are available alongside these files in the [v1.2.0 release](https://github.com/swise01/radio-valley-live-release/releases/tag/v1.2.0).

## Rebuild the installer

1. Download the current app ZIP from the v1.2.0 release, confirm the SHA-256 above, and place it at **installer/payload.zip**. The rebuild does not require any earlier app download.
2. Set **RVL_DOTNET** to the dotnet executable and **RVL_CSC** to Roslyn's csc.dll. The release was compiled with .NET SDK **8.0.428**. Set **RVL_NET48_REF** to the .NET Framework 4.8 reference assemblies directory from **Microsoft.NETFramework.ReferenceAssemblies.net48 1.0.3**.
3. Run **bash work/compile.sh**. It builds the per-user uninstaller, then embeds it and the exact app ZIP in the installer.
4. Run **python3 work/verify.py deliverables/Radio-Valley-Live-1.2.0-Windows-x64-Offline-Setup.exe installer/payload.zip**. It checks the Windows executable type, the embedded app ZIP, and all 970 app manifest hashes without running the installer.

Keep antivirus and SmartScreen enabled. If you build a different binary, verify and scan that file separately.
