# Radio Valley Live 1.1.0 Windows x64 Offline Setup source

This archive contains the installer and uninstaller source for the Windows x64 Offline Setup. The installer embeds the released 1.1.0 Windows app ZIP; it does not download the app. Optional network integrations and update checking are separate.

- Windows app ZIP: **Radio-Valley-Live-1.1.0-Windows-x64.zip**, SHA-256 **b5dc2cb1a3f81235731386f33c3e752bc323f392fe4ccb654be71f3625958107**.
- Offline Setup EXE: **Radio-Valley-Live-1.1.0-Windows-x64-Offline-Setup.exe**, SHA-256 **d6b42111e77c1e67fc63907c0655edce21d25b7327320c654a5a1d61e1de4092**.
- The corresponding app source and build instructions are available alongside these files in the [v1.1.0 release](https://github.com/swise01/radio-valley-live-release/releases/tag/v1.1.0).

## Rebuild the installer

1. Download the current app ZIP from the v1.1.0 release, confirm the SHA-256 above, and place it at **installer/payload.zip**. The rebuild does not require any earlier app download.
2. Set **RVL_DOTNET** to the dotnet executable and **RVL_CSC** to Roslyn's csc.dll. The release was compiled with .NET SDK **8.0.428**. Set **RVL_NET48_REF** to the .NET Framework 4.8 reference assemblies directory from **Microsoft.NETFramework.ReferenceAssemblies.net48 1.0.3**.
3. Run **bash work/compile.sh**. It builds the per-user uninstaller, then embeds it and the exact app ZIP in the installer.
4. Run **python3 work/verify.py deliverables/Radio-Valley-Live-1.1.0-Windows-x64-Offline-Setup.exe installer/payload.zip**. It checks the Windows executable type, the embedded app ZIP, and all 969 app manifest hashes without running the installer.

Keep antivirus and SmartScreen enabled. If you build a different binary, verify and scan that file separately.
