# PROTOCOL.DEV.AES70 — the AES70 development workbench

One container in the protocols pod (`AES70-Dev`), built from a vendored copy of
[AES70py](https://aes70py.org/) — a pure-Python AES70 / OCA controller speaking
OCP.1 over TCP — plus three tools of our own that let that controller be graded
against something that actually answers.

**Wiki:** [Documentation/README.md](Documentation/README.md) — principles, architecture, delivery.

## Philosophy

- **The vendored tree is a copy, not a fork.** `SRC/aes70py/` is upstream git
  `main` at the commit pinned in `SRC/upstream.json`, verbatim, with the test
  suite from the 1.0.3 PyPI sdist added beside it. Nothing of ours goes inside
  it; a file or a fix of ours there is what the next re-extraction loses.
  Upstream's own `TODO` markers stay in it for the same reason (see below).
- **The fixture must not share a codec with what it grades.**
  `aes70_device.py` is standard-library only and writes the OCP.1 field widths
  out from AES70-3, so a codec bug in aes70py cannot cancel out on both ends.
- **A failure names its layer.** The probe asks one question per subcommand
  (TCP reach, OCP.1 identity, mDNS discovery), because a controller pointed at
  nothing, a closed port and a device that is off all look like a timeout.
- **A partial run is never a pass.** The rig exits 0 only when all seven steps
  hold, 2 when the six wire steps hold and the aes70py step was declined, 1 when
  a step failed.

## Layout

| Path | What it is |
| --- | --- |
| `SRC/aes70py/` | Vendored upstream AES70py (MIT) + its sdist tests. Provenance and re-extraction in `SRC/upstream.json`. |
| `SRC/site/` | Offline mirror of aes70py.org, served by nginx in the image on port 3220. |
| `SRC/aes70_probe.py` | `reach` / `probe` / `discover` — the one-question probe. Copied into the image at `/opt/aes70/`. |
| `SRC/aes70_device.py` | The bench fixture: a minimal OCP.1 *device* (DeviceManager at ONo 1, root block at 100, members Gain/Mute at 101/102). Unknown methods get `NotImplemented`, unknown objects `BadONo`. `--self-test` checks its codec offline. Default port 50014. |
| `SRC/aes70_rig.py` | Seven-step grader: starts the fixture on an ephemeral port, checks it at the raw socket (steps 1–6), then drives it with the real aes70py inside `AES70-Dev` (step 7). |
| `SRC/upstream.json` | The pin: commit, extraction commands, site-mirror provenance, and why three upstream versions disagree. |
| `Docker/Dockerfile` | Python 3.12 (upstream's floor), aes70py installed editable, `promise zeroconf pytest pytest-cov`, nginx for the mirror, non-root uid. |
| `Docker/docker-compose.yml` | The `aes70py-dev` service in project `protocols`; publishes `127.0.0.1:3220`; mounts the external `apk-audio-logs` volume at `/logs`. Included by `POD.protocols/Docker/docker-compose.yml`. |
| `Docker/docker-compose.host.yml` | Host-networking overlay for mDNS `discover` (multicast does not cross a bridge). Resets the 3220 publish and sets `AES70_SITE_LISTEN=127.0.0.1`, so the mirror stays on the host's loopback. |
| `Documentation/CONTRACTS.md` | Bus mailbox shape for this module (it publishes nothing today). |

The image carries `aes70_probe.py` only; the rig copies `aes70_device.py` in
with `docker cp` for step 7. Every file is baked in — there is no bind mount, so
an edit reaches a running container only through `up -d --build`.

## Running

```bash
# Upstream's tests, inside the container
docker exec -it AES70-Dev python3 -m pytest /opt/aes70/aes70py/tests -q

# The same at a checkout, with promise + zeroconf + pytest in a venv
cd SRC/aes70py && python -m pytest -q

# The fixture's own codec check, and the rig without the container
python3 SRC/aes70_device.py --self-test
python3 SRC/aes70_rig.py --no-container     # exit 2: wire steps hold, step 7 not run
python3 SRC/aes70_rig.py                    # needs AES70-Dev up; exit 0 is all seven

# Probe a device
docker exec -it AES70-Dev python3 /opt/aes70/aes70_probe.py probe 10.0.0.42
```

Measured 2026-10-30 on Python 3.12.3: upstream tests 80 passed (with `promise`,
`zeroconf`, `pytest` in a venv; without `promise` installed,
`test_import_remote_device` fails on the import); `aes70_device.py --self-test`
holds; `aes70_rig.py --no-container` exits 2 with steps 1–6 ok; and
`aes70_probe.py probe` run with the vendored aes70py against a local fixture
reads `APK.audio / Bench Fixture / 1.0.0` with members Gain and Mute — the
step-7 check, done outside the container.

## Ports

- **3220** — the aes70py.org mirror (127.0.0.1 only on the base file).
- **50014** — this repository's AES70 number: the fixture's default, the
  bare-metal agent's target, and `AES70_DEVICE_PORT` in the compose file.
- **65000** — upstream's examples, and the probe's fallback outside the
  container. Neither 50014 nor 65000 is IANA-registered.

## Upstream markers kept verbatim

`grep -rnE "\b(TODO|FIXME|XXX)\b" SRC` finds nine, all inside the vendored
`SRC/aes70py/src/aes70/`. They are upstream's, and they are left unedited here
because the tree is a copy; a fix belongs upstream and arrives with a re-pin.
The three with behaviour measured here:

- `controller/tcp_connection.py:18` — on `OSError` or EOF the receive thread
  `break`s without calling `cleanup()`, so a command in flight when the peer
  closes stays in `_pending_commands` and its future never settles (measured:
  one pending, `done() == False`, 1.5 s after the peer closed a socketpair).
- `ocp1/command.py:43` — `param_count` is written as one byte with
  `dst[pos] = ...`; above 255 that raises `ValueError: byte must be in
  range(0, 256)` rather than encoding.
- `ocp1/string16.py:6` — each character is packed as one `!H`, so a
  character above U+FFFF (an emoji in a role name) raises `struct.error`
  instead of encoding as a surrogate pair.

The other six (`client_connection.py:122` stack passing,
`make_control_class.py:175` `__repr__`, `property_event.py:11` callback
signature, `command.py:31` slicing, `command.py:46`, `ocamultimap.py:36`) are
notes on style or efficiency; no wrong output from them was found.

<!-- wiki:smoke -->
**Smoke test** — ✅ PASS 2/2 since 2026-10-30 12:51 EDT — [results](Documentation/%F0%9F%A7%A9Manual%20and%20Artifacts/SMOKE.md)
<!-- /wiki:smoke -->
