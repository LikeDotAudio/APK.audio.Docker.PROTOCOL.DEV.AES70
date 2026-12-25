# Architecture — PROTOCOL.DEV.AES70

How to use the AES70 workbench and how it works inside. Commands and measured results are also in the
repo [README](../../README.md).

← [Wiki home](../README.md) · [Contracts](../%F0%9F%A4%9DStandards%20and%20Protocols/CONTRACTS.md)

## What it is

One container, `AES70-Dev`, in the `protocols` compose project: Python 3.12 with the vendored AES70py
controller installed editable, its test suite, an nginx mirror of aes70py.org, our probe, a stdlib-only OCP.1 device
fixture and the seven-step rig that grades the controller against it. The vendored aes70py is the bench's
reference OCP.1 controller (`SRC/upstream.json` `reference_controller`). `SRC/test.sh` is every check
this repo owns as one command.

## Use

```bash
docker exec -it AES70-Dev python3 -m pytest /opt/aes70/aes70py/tests -q    # upstream tests
docker exec -it AES70-Dev python3 /opt/aes70/aes70_probe.py probe 10.0.0.42
python3 SRC/aes70_device.py [--port 50014] | --self-test                    # the fixture
python3 SRC/aes70_rig.py [--no-container]                                    # the grader
docker run --rm aes70py-dev:local python3 /opt/aes70/aes70_rig.py            # all seven, no AES70-Dev
SRC/test.sh [--no-docker]                                                    # every check, one command
xdg-open http://127.0.0.1:3220/                                              # the mirror
```

mDNS `discover` needs host networking:
`docker compose -f Docker/docker-compose.yml -f Docker/docker-compose.host.yml up -d --build`.

## Inside

| Piece | How it works |
|---|---|
| `SRC/aes70_probe.py` | `reach` opens a TCP socket; `probe` connects aes70py's `TCPConnection`, reads DeviceManager identity and the root block's members; `discover` browses `_oca._tcp.local.` with zeroconf. Target from args, else `AES70_DEVICE_HOST`/`AES70_DEVICE_PORT` |
| `SRC/aes70_device.py` | `socketserver.ThreadingTCPServer`; `Ocp1Connection` reads OCP.1 frames, `handle_frame()` → `parse_commands()` → `dispatch(ono, level, index)` → `build_response()`. Objects: DeviceManager ONo 1, root block 100, Gain 101, Mute 102. Unknown method → `NotImplemented`, unknown object → `BadONo`. Keepalives echoed |
| `SRC/aes70_rig.py` | Starts the fixture on a free port, then: 1 codec self-test, 2 listening, 3 keepalive, 4 identity, 5 enumerate members, 6 refusals — all on a raw socket — and 7 drive the fixture with the real aes70py — in-process when aes70py imports (inside the image), else `docker cp` into the running `AES70-Dev` (`AES70_CONTAINER` overrides the name) |
| `SRC/aes70py/` | upstream controller (`src/aes70/`), examples, tests; pin in `SRC/upstream.json` |
| `SRC/site/` | wget mirror of aes70py.org, served by nginx on 3220 |

## Container

`Docker/Dockerfile` (context `SRC/`): `python:3.12-slim-bookworm` + git, iproute2, ping, netcat, nginx;
`pip install promise zeroconf pytest pytest-cov`, then `pip install -e aes70py`; non-root uid
`APKAUDIO_UID`. At start `CMD` writes nginx's listen address from `AES70_SITE_LISTEN` (default `0.0.0.0`
inside the bridge), starts nginx and idles. Healthcheck imports `aes70.controller.tcp_connection`.

`Docker/docker-compose.yml`: service `aes70py-dev`, project `protocols`, network `protocols`, publishes
`127.0.0.1:3220`, env `AES70_DEVICE_HOST`, `AES70_DEVICE_PORT=50014`, `APKAUDIO_LOG_DIR`, external volume
`apk-audio-logs` at `/logs`. Included by `PODS/POD.protocols/Docker/docker-compose.yml`.

## Ports

3220 (mirror, loopback), 50014 (this repo's AES70 port: fixture default and `AES70_DEVICE_PORT`), 65000
(upstream's examples; the probe's fallback outside the container).
