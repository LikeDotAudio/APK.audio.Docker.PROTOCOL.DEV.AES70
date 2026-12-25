# Contracts: PROTOCOL.DEV.AES70

## Bus

This repository publishes and subscribes to nothing. None of its tools imports an MQTT client. The bench AES70 presence on the bus is a different program (`PLUGIN.AES70`), at `APK.audio/System/Protocols/aes70`.

## Standard

AES70 (OCA), transport OCP.1 over TCP. Frame: sync byte `0x3B`, 9-byte header, `PduSize` counts from the version field (`SRC/aes70_device.py:79-80`). Object 1 is the Device Manager, object 100 the root block.

## Ports

| Port | Use | Kept at |
|---|---|---|
| 3220 | offline site mirror, `127.0.0.1` | `Docker/docker-compose.yml` `ports` |
| 50014 | test device default; `AES70_DEVICE_PORT` | `SRC/aes70_device.py:412`; `--host` `0.0.0.0` (`:410`) |
| 65000 | probe default when the variable is not set | `SRC/aes70_probe.py` `DEFAULT_PORT` |

## Environment

| Name | Default | Use |
|---|---|---|
| `AES70_DEVICE_HOST` | empty | probe target |
| `AES70_DEVICE_PORT` | 50014 in compose, else 65000 | probe target port |
| `AES70_CONTAINER` | `AES70-Dev` | container for rig step 7 |
| `AES70_SITE_LISTEN` | `0.0.0.0` (bridge), `127.0.0.1` (host overlay) | nginx listen address |
| `AES70_TEST_IMAGE` | `aes70py-dev:test` | image tag of `SRC/test.sh` |
| `APKAUDIO_UID`, `APKAUDIO_GID` | 1000 | user in the image |
| `APKAUDIO_LOG_DIR` | `/logs/AES70-Dev` | log folder on volume `apk-audio-logs` |

## Command line

| Command | Arguments | Kept at |
|---|---|---|
| `aes70_probe.py` | `[--timeout S] reach\|probe [host] [port]`, `discover [seconds]`; exit 0 ok, 1 fail, 2 no zeroconf | `SRC/aes70_probe.py` `main()` |
| `aes70_device.py` | `--host` (default `0.0.0.0`), `--port`, `--self-test` | `SRC/aes70_device.py:408` |
| `aes70_rig.py` | `--port` (default free port), `--no-container`; exit 0, 1, 2 | `SRC/aes70_rig.py` `main()` |
| `test.sh` | `[--no-docker]` | `SRC/test.sh` |

mDNS service types browsed: `_oca._tcp.local.`, `_ocasec._tcp.local.`, `_ocp01-ws._tcp.local.` (`SRC/aes70_probe.py`).

## Test device methods

| Object | Method (level, index) | Answer |
|---|---|---|
| any | (1,1) GetClassIdentification, (1,5) GetRole | class, role |
| 1 | (3,1), (3,3), (3,4), (3,6) | OCA version 2, serial, name, model description |
| 100 | (3,5) GetMembers | objects 101 (Gain), 102 (Mute) |
| unknown object | | `BadONo` (6) |
| unknown method | | `NotImplemented` (2) |

`dispatch()` in `SRC/aes70_device.py:171`. A read timeout is 300 s.

## OCP.1 values

PDU types: command 0, command with response 1, notification 2, response 3, keepalive 4. Protocol version 1; header 9 bytes; response header 10 bytes. Status: 0 OK, 2 `NotImplemented`, 6 `BadONo` (`SRC/aes70_device.py:79-92`). `OcaString` is a u16 count of code points, then UTF-8 bytes.

Fixture identity: manufacturer `APK.audio`, model `Bench Fixture` `1.0.0`, serial `APK-AES70-FIXTURE-0001`, device name `APK.audio AES70 bench fixture`. Class ids and versions: block `1.1.3` v2, device manager `1.3.1` v2, gain `1.1.1.5` v2, mute `1.1.1.2` v2.

## Container

| Item | Value | Kept at |
|---|---|---|
| Compose project and network | `protocols` | `Docker/docker-compose.yml` |
| Container | `AES70-Dev`, image `aes70py-dev:local` | the same |
| Site | nginx on 3220, address `AES70_SITE_LISTEN` | `Docker/Dockerfile` |
| Healthcheck | `import aes70, aes70.controller.tcp_connection`, every 60 s. It does not test a device | `Docker/Dockerfile` |
| Host overlay | `network_mode: host`, no published ports, listen `127.0.0.1` | `Docker/docker-compose.host.yml` |

`aes70_probe.py` has a default `--timeout` of 10 s; `discover` lasts 5 s. `reach` and `probe` need no `host` argument only when `AES70_DEVICE_HOST` is set (`SRC/aes70_probe.py:165-183`). With `--no-container` the rig returns 2, and `test.sh` requires that value.

## Recorded output

`PLUGIN.AES70` holds three reply frames captured from this device as byte arrays. A change to a field width makes them wrong (`SRC/aes70_device.py` docstring).

## Vendored code

`SRC/aes70py/` is AES70py (MIT) at the commit in `SRC/upstream.json`, plus the fixes listed under `fork`.

## Audit coverage

Line-by-line audit, 2026-12-24.

Files read: `Docker/Dockerfile`, both compose files, `SRC/test.sh`, `SRC/aes70_device.py` lines 75-240 (comments filtered), `SRC/aes70_rig.py` `main()`, the first part of `SRC/upstream.json`; `SRC/aes70_probe.py` and the rest of the rig only by search for arguments, variables and return values.

First-party files not read: the rest of `SRC/aes70_device.py`, `SRC/aes70_probe.py`, `SRC/aes70_rig.py`; `README.md`; `SRC/aes70py/` including our changes to it that `SRC/upstream.json` lists under `fork`, and `tests/test_apk_fork.py`; `SRC/site/` is a mirror of a third-party web site.
