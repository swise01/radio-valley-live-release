# Optional private RTSP companion

This older Docker example is separate from the [managed relay in 1.1.0](../components/relay/README.md). Use the packaged relay for current installations.

Radio Valley Live is a web page. The server sends readings and calendar entries, and the browser draws and rotates the cards. The regular dashboard requires no server-side video composition or encoding.

The optional go2rtc companion repackages compatible H.264 RTSP into **fragmented MP4 over authenticated, same-origin HTTP**. The tested setup passed H.264 through without re-encoding. The relay still carries the video traffic, and the browser decodes it. For an incompatible codec, try a compatible H.264 substream or configure optional transcoding. WebRTC playback remains unverified for this starter.

Use a private relay alias or a browser-ready HTTPS MP4 link per slot. The offline demo uses placeholders without real feeds. If a browser blocks autoplay, the viewer can offer a muted Play control.

1. Make separate owner-only directories for the relay config and runtime socket, mode 0700. Copy **go2rtc.example.yaml** to **go2rtc.yaml** in the config directory, mode 0600. Add your own named RTSP source under streams in that private file.
2. Set RVL_RELAY_CONFIG and RVL_RELAY_RUN to the absolute paths, RVL_RELAY_UID to the starter process UID, and RVL_RELAY_GID to its GID. Run **docker compose -f relay/compose.yaml up -d** from the starter folder. The bridge can make outbound RTSP connections. No TCP or UDP ports are published. The private Unix socket has only the MP4 route enabled.
3. Start the viewer with **python3 server.py --relay-socket "$RVL_RELAY_RUN/go2rtc.sock"** and the local admin and household passwords. Enable Cameras and private content in admin, and enter the exact alias for each tile. The viewer payload uses slot IDs alone.
4. Open Household via the viewer’s sign-in. Switching to Guest revokes stream access. Stop the relay with **docker compose -f relay/compose.yaml down**.

The Compose socket-sharing example is for Linux with Docker and the Python viewer on the same host. Docker Desktop may not share the Unix socket across its VM and a macOS process. Use the same Linux environment for both processes or run the pinned upstream binary natively with a private socket. The ordinary Mac sample launcher needs no camera companion.

The upstream WebRTC path requires private, reachable ICE host candidates and separate authenticated signaling. This package leaves those paths off. Do not publish go2rtc’s management or media ports or enable public STUN/TURN. [Upstream WebRTC configuration](https://go2rtc.org/internal/webrtc/) · [Upstream MP4 output](https://go2rtc.org/internal/mp4/)
