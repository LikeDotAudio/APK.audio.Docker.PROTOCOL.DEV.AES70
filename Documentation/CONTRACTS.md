# Contract Bindings Specification — `PROTOCOL.DEV.AES70`

Part of the **APK.audio** system-wide contracts enforcer framework (`APK:PODS/POD.THICK/NODE.BareMetal/contracts`).

---

## ⚠️ What is true today

Nothing in this repository connects to the bus. `AES70-Dev` is a development
shell (aes70py, the probe, the site mirror) and the fixture and rig are
command-line tools; none of them imports an MQTT client or publishes a topic
(`grep -rniE "mqtt|paho|incoming/|outgoing/" SRC/*.py Docker` finds nothing,
2026-10-30). The bench's live AES70 presence is the bare-metal agent, which
publishes retained at `APK.audio/System/Protocols/aes70`. The mailbox below is
the shape this module must take if it ever joins the bus.

## 📜 Contract Binding Philosophy

All messages, heartbeats, state announcements, and control commands in `PROTOCOL.DEV.AES70` MUST conform strictly to the global contract rules defined in `APK:PODS/POD.THICK/NODE.BareMetal/contracts`.

### 1. Mailbox Topic Structure
- **`incoming/{leaf}`** (*Module -> Bus*): Reports item state, telemetry, discoveries, and test results.
- **`outgoing/{leaf}`** (*Bus -> Module*): Subscribes to commands, setpoints, and test executions.

```text
APK.audio/System/Protocols/PROTOCOL.DEV.AES70/incoming/{state,detail,interface,telemetry,discovered,selftest_result}
APK.audio/System/Protocols/PROTOCOL.DEV.AES70/outgoing/{command,enable,selftest_run}
```

### 2. Retain Policy Rules
- **Conclusions & Positions (`retain = True`)**: `state`, `detail`, `interface`, `selftest`, `selftest_result`, `enable`.
- **Samples & Gestures (`retain = False`)**: `telemetry`, `discovered`, `command`, `selftest_run`.

---

## 🔌 Language Binding Integrations

- **Rust**: Link `apkaudio-contracts` crate (`APK:PODS/POD.THICK/NODE.BareMetal/contracts/rust`)
- **TypeScript / Node**: Import `@apkaudio/contracts` package (`APK:PODS/POD.THICK/NODE.BareMetal/contracts`)
- **Python**: Import `apkaudio_contracts` module (`APK:PODS/POD.THICK/NODE.BareMetal/contracts/python`)

---

## 🛡️ Enforced Verification
The `check.sh comprotocols` lane this section used to name was deleted with
`.apk.scripts/` on 2026-09-10. The contracts package carries its own checks:
```bash
cd 'APK:PODS/POD.THICK/NODE.BareMetal/contracts'
npm run validate        # cli/validate.ts
npm run check:roles     # scripts/check_topic_roles.mjs
```
