# Optional go2rtc companion

go2rtc is a separate project by Alexey Khit, pinned to upstream v1.10.0 and the verified multi-architecture GHCR digest in `compose.yaml`. The upstream MIT text is in `LICENSE-go2rtc`. This package does not redistribute the container image, its dependencies, or go2rtc binaries. Docker downloads the pinned image from the upstream registry. The standalone connected starter remains under AGPLv3.

- [Pinned go2rtc source and release](https://github.com/AlexxIT/go2rtc/releases/tag/v1.10.0)
- [Container source and component list](https://github.com/AlexxIT/go2rtc/blob/v1.10.0/docker/Dockerfile)
- [Upstream MP4 transport](https://go2rtc.org/internal/mp4/)
- [Upstream private WebRTC configuration](https://go2rtc.org/internal/webrtc/)
