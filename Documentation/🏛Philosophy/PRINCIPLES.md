# Principles — PROTOCOL.DEV.AES70

The principles this workbench keeps, each pointed at the code that keeps it. Ecosystem container rules
(one stack per repo, loopback publishes, logs on `apk-audio-logs`) are the root
`Documentation/🏛Philosophy/Dockers/readme.Dockers.md` in APK.audio — cited, not copied.

← [Wiki home](../README.md)

## The vendored tree is a copy, not a fork

`SRC/aes70py/` is upstream git `main` at the commit pinned in `SRC/upstream.json` (`vendored.commit`),
verbatim, with the 1.0.3 sdist tests beside it. Nothing of ours goes inside it; the probe is copied into
the image separately (`COPY ["aes70_probe.py", …]` in `Docker/Dockerfile`).

**Where this costs us:** known defects in the vendored controller stay unfixed here by design —
`tcp_connection.py:17` exits the receive thread on `OSError` without `cleanup()` (a command in flight never
settles), `tcp_connection.py:42` concatenates a string and an exception (`TypeError`), and `string16.py`
packs each character as `!H`. Whether to fork or report upstream is the owner's call.

## The fixture must not share a codec with what it grades

`SRC/aes70_device.py` is standard-library only and writes the OCP.1 field widths out by hand
(`oca_text()`, `build_pdu()`, `parse_commands()`, lines 108–261), so a codec bug in aes70py cannot cancel
out on both ends. `--self-test` (`self_test()`, line 354) checks the codec offline.

## A failure names its layer

`SRC/aes70_probe.py` asks one question per subcommand — `reach()` (TCP, line 54), `probe` (OCP.1
identity), `discover()` (mDNS, line 111) — because a wrong address, a closed port and a device that is off
all look like a timeout.

## A partial run is never a pass

`SRC/aes70_rig.py` `main()` (line 332) exits 0 only when all seven steps hold, 2 when the six wire steps
hold and step 7 (the real aes70py, `step_7_real_controller()` line 289) was declined, 1 on any failure.

## Loopback by default, even on host networking

The base compose publishes `127.0.0.1:3220`; the host overlay sets `AES70_SITE_LISTEN=127.0.0.1`, which
the image's `CMD` writes into nginx's `listen` (`Docker/Dockerfile`, `Docker/docker-compose.host.yml`).
OCP.1 itself carries no authentication — the overlay is for discovery runs only.

## The image is the configuration

Every file is baked in; there is no bind mount (compose cannot bind a path with a colon). An edit reaches
the container only through `up -d --build` — `Docker/Dockerfile` header.
