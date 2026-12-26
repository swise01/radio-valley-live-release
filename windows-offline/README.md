# Radio Valley Live 1.3.0 RC1 Windows x64 Offline Setup source
This opt-in prerelease embeds the verified Windows app ZIP. It does not download the application. Keep Windows protections enabled. Native Windows execution and AV scan of this exact EXE remain outstanding.

- App ZIP: `Radio-Valley-Live-1.3.0-RC1-Windows-x64.zip` SHA-256 `9a25786f7af49548be3b33abc598004e8f1aa5863299101e75e7da1761626269`
- Offline Setup EXE: `Radio-Valley-Live-1.3.0-RC1-Windows-x64-Offline-Setup.exe` SHA-256 `ad5593255454338a3ff1a2e5fa0d2b89e135f86f3b739b12ed23525eb005b5d2`

## Rebuild
1. Download the exact public app ZIP from the prerelease, verify SHA-256, and place it at `installer/payload.zip`.
2. Set RVL_DOTNET to .NET SDK 8.0.428's dotnet executable, RVL_CSC to its Roslyn csc.dll, and RVL_NET48_REF to the .NET Framework 4.8 reference assemblies directory in Microsoft.NETFramework.ReferenceAssemblies.net48 1.0.3 from NuGet. Verify the official SDK checksum and historical NuGet catalog SHA-512. Do not disable trust validation.
3. Run `bash work/compile.sh`.
4. Run `python3 work/verify.py deliverables/Radio-Valley-Live-1.3.0-RC1-Windows-x64-Offline-Setup.exe installer/payload.zip` to validate x64 PE and exact embedded payload. Different toolchains may produce different bytes. Only the published EXE hash above identifies the tested artifact. This is not a native runtime or AV test.
