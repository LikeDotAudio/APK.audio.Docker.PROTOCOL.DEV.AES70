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
python3 SRC/aes70_device.py --self-test          # codec + dispatch, offline
python3 SRC/aes70_rig.py --no-container          # exit 2: steps 1–6 hold, step 7 declined
python3 SRC/aes70_rig.py                         # needs AES70-Dev up; exit 0 = all seven
docker exec -it AES70-Dev python3 -m pytest /opt/aes70/aes70py/tests -q
```

Smoke (`.apk.scripts/smoke.py`): see [SMOKE.md](../%F0%9F%A7%A9Manual%20and%20Artifacts/SMOKE.md).

## Not automated

- No CI workflow in this repository; the rig and upstream tests are run by hand.
- The site mirror is a one-off `wget` (command in `SRC/upstream.json`); nothing refreshes it.
- Upstream drift is not watched; re-pinning is manual.
