# Manual: PROTOCOL.DEV.AES70

This manual is in Simplified Technical English (ASD-STE100).

## Purpose

This repository is a workbench for AES70 (OCA) controllers. It has the AES70py library, a probe, a small test device and a grading rig.

## Before you start

- You need Docker with Compose for the container.
- You need Python 3 to run the test device and the rig on the host.
- OCP.1 over plain TCP has no login. Use it on a trusted network only.

## Start the container

1. Start the protocols pod, or run `docker compose -f Docker/docker-compose.yml up -d --build`.
2. Open `http://127.0.0.1:3220/` to read the offline copy of the project site.

An edit to the source does not reach the container. Build the image again after an edit.

## Probe a device

![Help text of the probe](../%F0%9F%93%B8Shots/probe-help.png)

*Real output of `python3 aes70_probe.py --help`.*

1. Run `docker exec -it AES70-Dev python3 /opt/aes70/aes70_probe.py reach <host>`.
2. If the port answers, run the same command with `probe` and not `reach`.
3. Read the maker, the name, the version and the object roles.

The default port in the container is 50014. Outside the container it is 65000.

## Find devices by mDNS

CAUTION: Host networking gives the container all host interfaces. Use it for discovery only.

1. Start the container with `Docker/docker-compose.host.yml` also.
2. Run `aes70_probe.py discover`.

## Grade a controller

1. Run `python3 SRC/aes70_rig.py --no-container` on the host.
2. Run `SRC/test.sh` to do all the checks, with Docker.
3. Read the exit code.

| Exit code | Meaning |
|---|---|
| 0 | All seven steps are correct |
| 1 | A step failed |
| 2 | Steps 1 to 6 are correct and step 7 did not run |

![Rig output without the container](../%F0%9F%93%B8Shots/rig-wire-steps.png)

*Real output of `aes70_rig.py --no-container`. Step 7 did not run.*

## Run the test device

1. Run `python3 SRC/aes70_device.py`.
2. Point your controller to TCP port 50014.

The device has a Device Manager, a root block, a Gain member and a Mute member. It does not keep or change values.

## Troubleshooting

| Problem | Cause | Action |
|---|---|---|
| `unreachable` from `reach` | No route, closed port or device off | Read the error class in the message |
| The probe connects but gets no answer | The port is not OCP.1 | Check the port number |
| `discover` finds nothing | Multicast does not cross a Docker bridge | Use the host overlay |
| Rig exits 2 | The container is not available or you used `--no-container` | Start `AES70-Dev`, or run `SRC/test.sh` |
| `requires a different Python` | The base image is older than Python 3.12 | Use the supplied Dockerfile |

## Limits

- AES70py speaks OCP.1 over plain TCP only.
- The test device is not a device emulator. Unknown methods get `NotImplemented`.
- Nothing in this repository connects to the MQTT bus.
