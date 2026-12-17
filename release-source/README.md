# Radio Valley Live 1.1.0 corresponding source

This directory contains the four platform source trees, Windows Setup sources, the managed go2rtc patch and build recipe, and release packaging scripts. It does not contain your individual configuration or demo data.

The matching release packages and checksums are on GitHub Releases. For the packaging verification workflow, place the verified release assets and SHA256SUMS.txt under deliverables/ beside this README. Run python3 work/restore.py from this directory to recover bundled runtime inputs, then use the build and replay scripts in work/ with the appropriate build toolchain. The relay recipe and its patch are in relay/. Each source tree includes the project license; bundled runtime notices are in the associated packages.
