# Public demo update

The hosted demo now has two clearly labeled bottom mode buttons. **Starter** shows eight installed page types and explains that sources/custom cards need setup. **What’s Possible** shows twelve fictional page categories, including Water, Laundry, House Watch and Systems. The same navigation, Hold, scene selector and fictional alert examples work in either mode. Expanded scenes are examples, not a claim that the current stable installation includes those integrations.

## Presentation review

Compared the equivalent existing renderer, layout templates, styles and timers. The installed public baseline uses a single rendered scene, local 250 ms tick/deadline, initial .25-second fade, static header and landscape, and the caption inside the scene heading. An expanded reference design instead uses scene opacity/scale transitions, a shared rotation timeline, a 150 ms progress timer, a separate header caption rail, and slow decorative header/background movement held during priority notifications. The demo adopts the low-risk parts: a 600-second stepped shift of at most two pixels in normal header elements, optional slow background drift, reduced logo glow, visit-only short title fade and a complete pause of decorative motion during alerts. The option is off by default and respects reduced motion. This is not a burn-in prevention guarantee. Shared cross-device rotation, private source integrations, camera media, custom household details and decorative ticker sweeps are deferred.

## Alert examples

- The advisory/watch header remains visible while ordinary pages rotate. All notices are visibly TEST ONLY, with fictional text and no real alert sources.
- Weather warnings, life-safety samples, blue civil alerts and a silent dedicated NWS test are full-viewport presentations. Full alerts hold rotation, and Stop/Escape ends the sample and releases the player.
- Weather warning examples alone can embed the independent live Alabama Weather Network YouTube channel (`ejbYGCblQWY`). The example and video are unrelated; audio defaults to muted, and the bottom audio opt-in and warning-screen switch share state. Browser playback restrictions may require pressing Play or Unmute directly. The external YouTube link is available as a fallback. Ending or changing a warning clears the audio request and removes the player. Civil/system examples load no video.
- No external NWS alert source, device action, Home Assistant service or TV trigger is connected to the demo. The original 1.2.0 assets remain unchanged. Version 1.3 includes installed alert presentation in the standalone package and a manual HAOS preview; the automatic HAOS channel stays at 1.2.0 pending real Supervisor upgrade verification.

## Verification

Local static build, JavaScript syntax, six Val Python tests and visit pin tests passed. Headless Chrome exercised Starter and What’s Possible categories at desktop/phone width, bottom mode/audio controls, all alert types, rotation pause/resume, reduced motion and optional shift. The player fixture simulated mute/unmute, user opt-in, and teardown; real audio was not played during testing. YouTube oEmbed confirmed the public Alabama Weather Network channel; actual playback remains subject to availability and browser policies.

The 1.3 installed alert changes were separately verified using offline CAP fixtures and both packaged viewer/admin paths, including Actual-only filtering, cancel/update/dedup, unknown/urgent civil handling, stale labels, real priority above rehearsals and silent test. 1.2-to-1.3 same-profile upgrade/save/restart passed for the extracted standalone and simulated HAOS shared app. Installed warning video is deferred; it is not silently enabled.
