# Developer preview: try HAOS ingress without installing it

For the public release, start with the [install guide](INSTALL.md). The preview below is for development only.

On Mac, open **Preview HAOS Ingress.command** or run it with Bash. Open
**http://127.0.0.1:8791/** in a browser. This launches the shared app behind
a local simulation of Supervisor ingress. The local preview comes with fictional cards and readings. Select **Open TV view** in the app to see the read-only layout.
No Home Assistant login, token, or real data is required for this local preview.
Stop with Control-C. The launcher discards its temporary settings on exit. Real Home Assistant authentication and Supervisor upgrades are not simulated by this preview.

For installation on a disposable HAOS instance, use the versioned
**radio_valley_live** local app folder and its README. The preview launcher
is separate from that package and does not run under Supervisor.
