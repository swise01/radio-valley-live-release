# Radio Valley Live 1.3.0 corresponding source

The four platform trees contain the server, Admin, browser viewer, and bundled local assets for the 1.3.0 release. The Windows offline installer includes the application ZIP and does not fetch the app from the network.

- The [1.3.0 release downloads](https://github.com/swise01/radio-valley-live-release/releases/tag/v1.3.0) contain the corresponding platform trees and bundled runtimes. Verify each download with the published SHA-256 manifest before using it as a dependency input. The Python server, Admin and viewer are available here for development; installer packaging adds platform-specific runtime files.
- The [offline Windows build](../windows-offline/README.md) compiles setup with the exact 1.3.0 app ZIP. Historical online installer and replay scripts are not the offline build.
- Regression fixtures in `checks/` exercise private module projection, source state, racing receiver gates, Windows update/Tempest behavior and browser setup.
- See the [build guide](../BUILD.md) for verifying the current publication, rebuilding Windows Offline Setup and working with the platform source; earlier packaging recipes are historical.
- No household configuration, access credentials or real household readings are required or included in these source trees.
