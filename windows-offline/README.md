# Radio Valley Live 1.3.0 Windows x64 Offline Setup source

The stable release embeds the verified Windows app ZIP. It does not download the application. Keep Windows protections enabled; exact 1.3.0 native/AV test results are separate from packaging verification.

- App ZIP: `Radio-Valley-Live-1.3.0-Windows-x64.zip` SHA-256 `3ef4e98692d7065d5b20372f0899cca84ba763c87b8229ca9bed172593d2b5bb`
- Offline EXE: `Radio-Valley-Live-1.3.0-Windows-x64-Offline-Setup.exe` SHA-256 `cff69ecc6477ad0b9103e41e5eab5493a2aca237f64d6e66a1579ad30475452e`

## Rebuild
1. Obtain the exact 1.3.0 Windows app ZIP and verify the SHA-256. Place it at `installer/payload.zip`.
2. Set RVL_DOTNET to .NET SDK 8.0.428's dotnet executable, RVL_CSC to its Roslyn csc.dll, and RVL_NET48_REF to the .NET Framework 4.8 reference assemblies directory in Microsoft.NETFramework.ReferenceAssemblies.net48 1.0.3 from NuGet. Verify official SDK and NuGet checksums; do not disable trust validation.
3. Run `bash work/compile.sh`.
4. Run `python3 work/verify.py deliverables/Radio-Valley-Live-1.3.0-Windows-x64-Offline-Setup.exe installer/payload.zip` to validate PE x64 GUI, exact embedded ZIP and payload manifest. Different toolchains may produce different bytes.

1.3.0 keeps RC5's automatic verified process shutdown, bounded transient lock handling and rollback. RC5→RC6 native upgrade with the old tray active passed and retained configuration. This does not establish exact final 1.3.0 native testing or AV status. The stable updater continues to exclude prereleases.
