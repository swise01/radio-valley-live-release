# Start here

[Install the app](INSTALL.md) · [Build the release](BUILD.md) · [Download individual components](components/README.md)

For Home Assistant OS use the local add-on ZIP in the install guide. For a Python project on macOS, use the [DIY starter](starter-kit/README.md).

## Archived developer preview

The following instructions cover only the older Ingress simulator.

On Mac, open **Preview HAOS Ingress.command** or run it with Bash. Open
**http://127.0.0.1:8791/** in a browser. This launches the shared app behind
a local simulation of Supervisor ingress. The local preview comes with fictional cards and readings. Select **Open TV view** in the app to see the read-only layout.
No Home Assistant login, token, or real data is required for this local preview.
Stop with Control-C. The launcher discards its temporary settings on exit. Real Home Assistant authentication and Supervisor upgrades are not simulated by this preview.

For installation on a disposable HAOS instance, use the versioned
**radio_valley_live** local app folder and its README. The preview launcher
is separate from that package and does not run under Supervisor.
