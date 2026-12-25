# Development ideas: PROTOCOL.DEV.AES70

Directions that the code and history show. Roadmap items live only in the APK.audio root `roadmap.htm`.

- **One reference controller.** The vendored AES70py grades the other controllers (`SRC/upstream.json` `reference_controller`).
- **Fixes that can go back.** Each fork fix has a mark and a test. The patch was offered upstream (AES70py/aes70py pull request 3).
- **Discovery is ours.** AES70py declares zeroconf and does not use it, so the probe does mDNS itself.
- **A bus mailbox is possible.** The old contract page reserved `incoming/` and `outgoing/` topics for this module. Nothing uses them.
