# Optional cards and Home Assistant examples

The [four JSON recipes](../../release-source/tree/linux/optional-cards/) use fictional entity IDs. Read them as templates only. Choose a page and a compatible sensor, then follow the included optional-cards README. Use a private data directory outside the installation and review what your TV displays before sharing. The [dashboard YAML](../../examples/home-assistant-dashboard.yaml) is a separate optional companion. Its example links are placeholders. It is not an add-on installer.

From the repository or bundle root, check the data files with Python 3.11 or newer.

    python3 components/cards/check.py

This checks example structure and opt-in defaults offline. It cannot confirm device compatibility. Guided Home Assistant setup is experimental. Review each reading and choose missing entities manually.
