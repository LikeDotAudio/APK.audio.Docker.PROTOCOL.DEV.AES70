# 🔍 Architecture audit — PROTOCOL.DEV.AES70 (2026-10-30)

Audited against the APK.audio multi-repo architecture standard: coupling, boundaries, duplication, contracts.
← [Audits](INDEX.md) · Improvements: [🛣Roadmap/IMPROVEMENTS.md](../%F0%9F%9B%A3Roadmap/IMPROVEMENTS.md)

## Bounded context
The AES70 / OCA development workbench: a Python 3.12 container (`AES70-Dev`) carrying a vendored, pinned and patched copy of the third-party `aes70py` controller library, an offline mirror of aes70py.org on nginx :3220, a stdlib OCP.1 fixture device and a seven-step rig. ~1,000 lines of own Python (`SRC/aes70_*.py`) plus ~450 vendored files. Not on the MQTT bus.

Sampled: `Docker/` (all three files), `SRC/aes70_probe.py`, `SRC/aes70_device.py`, `SRC/aes70_rig.py` (headers and imports), `SRC/upstream.json`, the vendored tree's layout and `tests/`, `Documentation/CONTRACTS.md`, SMOKE.md. The vendored control classes were not read line by line.

## Context map
| Talks to | How (topic / endpoint / file / import) | Relationship |
|---|---|---|
| AES70py upstream (github.com/AES70py) | vendored source tree `SRC/aes70py/`, pinned by commit in `SRC/upstream.json` with a listed patch-set | Conformist (with a documented fork) |
| AES70 devices on the LAN | OCP.1 over TCP :50014 (`AES70_DEVICE_HOST/PORT`), mDNS `_oca._tcp.local.` under the host overlay | Published Language (AES70-3) |
| POD.protocols aggregator | `Docker/docker-compose.yml` is `include:`d by the pod root; `name: protocols`, network `protocols` | Shared Kernel (pod compose) |
| DATABASE `apk-audio-logs` volume | external named volume mounted at `/logs` | Customer–Supplier (log storage) |
| Root `.apk.scripts/check.sh` | runs `aes70_rig.py` as the `aes70-rig` lane | Customer (of this repo's rig) |
| Bare-metal AES70 agent | none in code; CONTRACTS.md points at `APK.audio/System/Protocols/aes70` as the live bus presence | — (documentation only) |

## Scorecard
| Category | Score (0–3) | Finding |
|---|---|---|
| Coupling & Cohesion | 3 | Build context is `../SRC` and every COPY is from inside it; no sibling paths, no sys.path hacks. Only external dependency is the documented `apk-audio-logs` volume. |
| Boundary Integrity | 3 | The vendor library is quarantined in `SRC/aes70py/` with provenance; own code imports it lazily in one place (probe); the fixture is deliberately stdlib-only so it cannot share a codec bug with the library. |
| Duplication Control | 3 | One reference controller (vendored aes70py, `upstream.json` `reference_controller`); the plugin crate is graded by recordings of this fixture. |
| Testing & Contracts | 3 | 84 vendored + fork tests and the seven-step rig, all from one command (`SRC/test.sh`), runnable from this repo alone. |
| Change management | 3 | `upstream.json` pins a commit, records three divergent upstream heads, the re-extraction procedure and every fork patch with its test. Patches not yet offered upstream (needs owner). |
Score key: 3 meets the standard · 2 minor gaps · 1 significant gaps · 0 absent / violated.

## Findings
1. **Good — self-contained image.** [Docker/docker-compose.yml](../../Docker/docker-compose.yml) builds with `context: ../SRC`; [Docker/Dockerfile](../../Docker/Dockerfile) COPYs only `site`, `aes70py/*` and the three own scripts (probe, fixture, rig) from that context. Configuration is baked in, no bind mounts (documented reason: colon in folder names).
2. **Good — vendor provenance is exemplary.** [SRC/upstream.json](../../SRC/upstream.json) pins `aes70py` at commit `b01eee8`, explains why a commit and not a version, lists four `APK fork:` patches each covered by `SRC/aes70py/tests/test_apk_fork.py`, and gives an exact re-extraction recipe. `upstream_reported: false` — the patches have not been offered upstream.
3. **Good — independent witness.** [SRC/aes70_device.py](../../SRC/aes70_device.py) is stdlib-only by rule (header, "It must not import aes70py"); [SRC/aes70_rig.py](../../SRC/aes70_rig.py) grades steps 3–6 with raw `struct` and step 7 through the real library inside `AES70-Dev`. That is a genuine boundary test of the wire contract.
4. **Needs owner — fork patches not offered upstream.** `SRC/upstream.json` `fork.upstream_reported: false`: the four `APK fork:` patches have not been posted to github.com/AES70py. Posting to an external project is the owner's call; flip the flag when done.
5. **Contracts doc is aspirational.** [CONTRACTS.md](../CONTRACTS.md) states truthfully that nothing here is on the bus and sketches an `incoming/`/`outgoing/` mailbox for later. Fine as is; no plugin self-description at `incoming/api` because there is no plugin.
6. **Exposure documented.** [Docker/docker-compose.host.yml](../../Docker/docker-compose.host.yml) keeps the site mirror on 127.0.0.1 under host networking and warns that OCP.1 has no authentication.
