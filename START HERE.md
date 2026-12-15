# Try the HAOS app without installing it

On Mac, open **Preview HAOS Ingress.command** or run it with Bash. Open
**http://127.0.0.1:8791/** in a browser. This launches the shared app behind
a local simulation of Supervisor ingress. The Cards tab comes with fictional
cards. Select **Open TV view** in the app to see the read-only layout.
No Home Assistant login, token, or real data is required for this local preview.
Stop with Control-C. This particular launcher discards its temporary settings on exit.

For installation on a disposable HAOS instance, use the versioned
**radio_valley_live_rc** local app folder and its README. The preview launcher
is separate from that package and does not run under Supervisor.
