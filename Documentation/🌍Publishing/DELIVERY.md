# Delivery — PROTOCOL.DEV.AES70

How the workbench is built, tested and shipped, and where it lands.

← [Wiki home](../README.md)

## Where it lands

The `AES70-Dev` container (image `aes70py-dev:local`) in the `protocols` compose project on the bench host,
mounted with the rest of the pod by `PODS/POD.protocols/Docker/docker-compose.yml` (`include:`). The only
URL is the local aes70py.org mirror at `http://127.0.0.1:3220/`. Nothing is published to a registry or to
PyPI; nothing of this repo is baked into another image.

## Build and ship

1. Commit here; push this submodule (by hand, or `.apk.scripts/deploy_all.py` at the APK.audio root) and
   bump the pointer in the root.
2. Rebuild on the bench: `PODS/POD.manager/MANAGER.Docktor/K8/up-stack.sh 'PROTOCOL.DEV.AES70'` (DockTor),
   or `docker compose -f Docker/docker-compose.yml up -d --build`. There is no bind mount, so a rebuild is
   the only way an edit reaches the container.
3. Re-pinning upstream: follow `extract` in `SRC/upstream.json` exactly.

## Test

```bash
SRC/test.sh                                      # all of the below that matter, one command (exit 0 = held)
SRC/test.sh --no-docker                          # host wire steps only
python3 SRC/aes70_device.py --self-test          # codec + dispatch, offline
python3 SRC/aes70_rig.py --no-container          # exit 2: steps 1–6 hold, step 7 declined
python3 SRC/aes70_rig.py                         # needs AES70-Dev up; exit 0 = all seven
docker exec -it AES70-Dev python3 -m pytest /opt/aes70/aes70py/tests -q
docker run --rm aes70py-dev:local python3 /opt/aes70/aes70_rig.py   # exit 0 = all seven, nothing left running
```

Smoke (`.apk.scripts/smoke.py`): see [SMOKE.md](../%F0%9F%A7%A9Manual%20and%20Artifacts/SMOKE.md).

## Not automated

- No CI workflow in this repository; `SRC/test.sh` is the one command, run by hand (and the root
  `check.sh aes70-rig` lane).
- The site mirror is a one-off `wget` (command in `SRC/upstream.json`); nothing refreshes it.
- Upstream drift is not watched; re-pinning is manual.

## Delivered from the 2026-10-30 audit
- **Fork patches offered upstream** — the four `APK fork:` fixes plus their 10 regression tests opened as https://github.com/AES70py/aes70py/pull/3 (2026-10-31, owner's go-ahead); `upstream.json` records `upstream_reported: true` and the PR. When it merges, re-extract and drop the carried patch-set.

- **Tests as one local command** — new `SRC/test.sh`: rig wire steps on the host, `docker build` of the
  workbench image, the vendored upstream tests + fork regressions inside it, then the full seven-step rig
  inside a throwaway container. No CI workflow added (house rule: checks run by hand). Verified: `SRC/test.sh`
  → 84 passed, all seven rig steps held, exit 0.
- **Rig and fixture in the image** — `Docker/Dockerfile` now copies `aes70_device.py` and `aes70_rig.py`
  beside the probe; `aes70_rig.py` step 7 runs in-process when aes70py imports (no `docker exec`, no
  hard-coded container), and from the host still uses `docker exec` with the name from `AES70_CONTAINER`
  (default `AES70-Dev`, the compose `container_name`). Verified by `docker run --rm … aes70_rig.py` (exit 0).
- **One reference OCP.1 controller** — decision recorded in `SRC/upstream.json` `reference_controller`:
  the vendored aes70py is the reference; `apkaudio-aes70` (PLUGIN.AES70) is graded by fixture recordings
  (root `check.sh aes70-frames`); the root's `aes70_tester.py` is a sniffer to be run against the fixture or
  retired (handoff to the root repo filed). `aes70_device.py` header no longer names the retired bare-metal path.

## Releases
- **Released `2.0.0`, tag `v2.0.0`** (2026-11-01, ROAD-3452, the owner's V2) — no SDK pin; every manifest says 2.0.0; GitHub release `v2.0.0`.
