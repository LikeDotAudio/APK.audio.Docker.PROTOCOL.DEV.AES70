#!/usr/bin/env python3
# Part of the APK.audio project — http://APK.audio — made by Anthony Kuzub
# MIT Licence. Free, for everyone, for ever. Full text in LICENSE at the root.
"""Grade an AES70 controller against a device that actually answers.

    python3 'APK:PODS/POD.protocols/PROTOCOL.DEV.AES70/SRC/aes70_rig.py'
    python3 'APK:PODS/POD.protocols/PROTOCOL.DEV.AES70/SRC/aes70_rig.py' --no-container
    python3 'APK:PODS/POD.protocols/PROTOCOL.DEV.AES70/SRC/aes70_rig.py' --port 50014

WHAT THIS OWNS. Seven steps, each one asserting rather than printing, over the
fixture in `aes70_device.py`. Before that file existed this repository had three
AES70 clients and no address on the bench that answers OCP.1, so not one of them
was graded by anything (PLAN-578.01). This is the grader.

THE RIG STARTS ITS OWN FIXTURE, AND THAT IS THE EXCEPTION NOT THE RULE. The
sibling `Server:Discovery:NMOS/nmos_rig.py` refuses to start the stack it
measures, because a verifier that launches daemons behind somebody's back
changes the machine it is measuring. The difference here is that the fixture is
one stdlib process with no state, no port claim worth colliding with -- step 2
takes an ephemeral port by default -- and no reason to outlive the run. It is an
argument, not a daemon. `--port` pins it when you want to watch it from outside.

WHY STEP 7 GOES THROUGH THE CONTAINER. Steps 3-6 speak OCP.1 at the raw socket
with `struct`, deliberately: the fixture must not be graded by the library it
exists to grade, or a shared codec bug cancels out on both ends and the rig goes
green on it. But a hand-rolled client agreeing with a hand-rolled server proves
only that one person was consistent. Step 7 is the independent witness -- the
real, vendored aes70py driving the same fixture. Where aes70py imports in
THIS interpreter -- the image carries the rig, the fixture and the probe since
the 2026-10-30 audit -- step 7 runs in-process against step 2's fixture:
    docker run --rm aes70py-dev:local aes70_rig.py
Run from the host, it still goes through `docker exec` into the running
AES70-Dev (`AES70_CONTAINER` names another). `SRC/test.sh` runs both.

A CONTAINER THAT IS NOT UP IS A FAILURE, NOT A SKIP. `--no-container` is how you
say you meant it, and it says so in the output. CLAUDE.md section 5: a missing
path is a hard failure, and three production outages here came from the other
habit.

THE EXIT CODE IS THE VERDICT. 0 is all seven steps. 2 is the six wire steps
holding with the seventh DECLINED because AES70-Dev is not up -- a person gets
a non-zero and no false green. 1 is a step that actually FAILED, under either
invocation. It is the `aes70-rig` lane of `./.apk.scripts/check.sh` (PLAN-664.01),
a default lane, which takes 2 as a pass and says the seventh was not graded.
"""

import argparse
import importlib.util
import os
import struct
import subprocess
import socket
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEVICE = HERE / "aes70_device.py"

# The container that carries the vendored library, and the paths the Dockerfile
# puts the probe and the fixture at. The name is the compose `container_name`;
# AES70_CONTAINER overrides it for a bench that runs the image under another.
CONTAINER = os.environ.get("AES70_CONTAINER", "AES70-Dev")
CONTAINER_PROBE = "/opt/aes70/aes70_probe.py"
CONTAINER_DEVICE = "/opt/aes70/aes70_device.py"
PROBE = HERE / "aes70_probe.py"


def aes70py_importable():
    """True when THIS interpreter can import the vendored library -- i.e. the
    rig is running inside the image (`docker run --rm aes70py-dev:local
    aes70_rig.py`), where fixture, probe and library sit side by side."""
    return importlib.util.find_spec("aes70") is not None

SYNC = 0x3B
PDU_COMMAND_RESPONSE_REQUIRED = 1
PDU_RESPONSE = 3
PDU_KEEPALIVE = 4

# What the fixture is supposed to say about itself. Hard-coded here rather than
# imported from the device, so that a rename in the device is a rig failure
# instead of a silent agreement between two halves of the same file.
EXPECT_MANUFACTURER = "APK.audio"
EXPECT_NAME = "Bench Fixture"
EXPECT_MEMBER_ROLES = ["Gain", "Mute"]

_step = 0

# The exit code for "every wire step held and the seventh was DECLINED", which
# is what `--no-container` means. Non-zero, so a person running this by hand
# still cannot read a partial run as a pass and `&& echo ok` still stays quiet;
# distinguishable from 1, so a caller can tell a declined seventh step from a
# step that failed. A lane that could not tell them apart would be green on a
# broken fixture every time AES70-Dev happened to be down.
NOT_GRADED = 2


class RigError(Exception):
    """A step did not hold. The message is what the operator has to act on."""


def step(title):
    global _step
    _step += 1
    print(f"\nstep {_step} — {title}")


def ok(message):
    print(f"  ok  {message}")


# --------------------------------------------------------------- OCP.1 client

def frame(pdu_type, messages):
    body = b"".join(messages)
    return (struct.pack("!B", SYNC) + struct.pack("!H", 1)
            + struct.pack("!I", 9 + len(body))
            + struct.pack("!B", pdu_type) + struct.pack("!H", len(messages))
            + body)


def command(handle, ono, level, index):
    return (struct.pack("!I", 17) + struct.pack("!I", handle)
            + struct.pack("!I", ono) + struct.pack("!H", level)
            + struct.pack("!H", index) + struct.pack("!B", 0))


def read_frame(sock):
    """Read exactly one PDU. A read boundary is not a message boundary."""
    buffer = bytearray()
    while len(buffer) < 10:
        chunk = sock.recv(4096)
        if not chunk:
            raise RigError("the device closed the connection mid-header")
        buffer.extend(chunk)
    if buffer[0] != SYNC:
        raise RigError(f"first byte is 0x{buffer[0]:02x}, not the OCP.1 sync 0x3b")
    total = 1 + struct.unpack_from("!I", buffer, 3)[0]
    while len(buffer) < total:
        chunk = sock.recv(4096)
        if not chunk:
            raise RigError("the device closed the connection mid-frame")
        buffer.extend(chunk)
    return bytes(buffer[:total])


def call(sock, ono, level, index, handle=1):
    """One command, one response. Returns (status, parameter_bytes)."""
    sock.sendall(frame(PDU_COMMAND_RESPONSE_REQUIRED, [command(handle, ono, level, index)]))
    reply = read_frame(sock)
    if reply[7] != PDU_RESPONSE:
        raise RigError(f"expected an OcaRsp (3), got pdu type {reply[7]}")
    got_handle = struct.unpack_from("!I", reply, 14)[0]
    if got_handle != handle:
        raise RigError(f"response handle {got_handle} does not match {handle}; "
                       "the device is answering a different question")
    status = reply[18]
    return status, reply[20:]


def read_oca_text(data, position):
    """u16 codepoint count, then that many codepoints of UTF-8."""
    codepoints = struct.unpack_from("!H", data, position)[0]
    position += 2
    out = []
    for _ in range(codepoints):
        start = position
        first = data[position]
        length = 1 if first < 0x80 else 2 if first < 0xE0 else 3 if first < 0xF0 else 4
        position += length
        out.append(bytes(data[start:position]).decode("utf-8"))
    return position, "".join(out)


# ---------------------------------------------------------------- the fixture

def start_fixture(port):
    process = subprocess.Popen(
        [sys.executable, str(DEVICE), "--host", "127.0.0.1", "--port", str(port)],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    deadline = time.time() + 15
    while time.time() < deadline:
        if process.poll() is not None:
            raise RigError(f"the fixture exited immediately:\n{process.stdout.read()}")
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
            return process
        except OSError:
            time.sleep(0.1)
    process.kill()
    raise RigError(f"the fixture did not accept a connection on {port} in 15s")


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


# ------------------------------------------------------------------- the steps

def step_1_codec():
    step("the OCP.1 codec grades itself, with no socket open")
    result = subprocess.run([sys.executable, str(DEVICE), "--self-test"],
                            capture_output=True, text=True)
    if result.returncode != 0:
        raise RigError("the device's own codec self-test failed:\n"
                       + result.stdout + result.stderr)
    ok(result.stdout.strip())


def step_2_listening(port):
    step(f"the fixture accepts a TCP connection on {port}")
    process = start_fixture(port)
    ok(f"listening, pid {process.pid}")
    return process


def step_3_keepalive(sock):
    step("an OCP.1 KeepAlive round-trips")
    sock.sendall(frame(PDU_KEEPALIVE, [struct.pack("!H", 10)]))
    reply = read_frame(sock)
    if reply[7] != PDU_KEEPALIVE:
        raise RigError(f"a KeepAlive was answered with pdu type {reply[7]}")
    seconds = struct.unpack_from("!H", reply, 10)[0]
    if seconds != 10:
        raise RigError(f"KeepAlive came back with {seconds}s, sent 10s")
    ok("KeepAlive answered with the interval it was given")


def step_4_identity(sock):
    step("OcaDeviceManager at object number 1 answers GetModelDescription")
    status, parameters = call(sock, 1, 3, 6)
    if status != 0:
        raise RigError(f"GetModelDescription returned OcaStatus {status}, not 0")
    position, manufacturer = read_oca_text(parameters, 0)
    position, name = read_oca_text(parameters, position)
    position, version = read_oca_text(parameters, position)
    if manufacturer != EXPECT_MANUFACTURER:
        raise RigError(f"manufacturer is {manufacturer!r}, expected "
                       f"{EXPECT_MANUFACTURER!r}")
    if name != EXPECT_NAME:
        raise RigError(f"model name is {name!r}, expected {EXPECT_NAME!r}")
    if position != len(parameters):
        raise RigError(f"OcaModelDescription decoded {position} of {len(parameters)} "
                       "bytes -- the struct is misframed")
    ok(f"{manufacturer} / {name} / {version}, and the struct consumed exactly")


def step_5_enumerate(sock):
    step("the root block at object number 100 enumerates its members")
    status, parameters = call(sock, 100, 3, 5)
    if status != 0:
        raise RigError(f"GetMembers returned OcaStatus {status}, not 0")
    count = struct.unpack_from("!H", parameters, 0)[0]
    if count != len(EXPECT_MEMBER_ROLES):
        raise RigError(f"the root block has {count} members, expected "
                       f"{len(EXPECT_MEMBER_ROLES)}")
    # Each OcaObjectIdentification is ONo u32 + ClassID (u16 count + u16 each)
    # + ClassVersion u16, and the roles are asked for object by object.
    position, onos = 2, []
    for _ in range(count):
        ono = struct.unpack_from("!I", parameters, position)[0]
        position += 4
        fields = struct.unpack_from("!H", parameters, position)[0]
        position += 2 + 2 * fields + 2
        onos.append(ono)
    roles = []
    for ono in onos:
        status, role_parameters = call(sock, ono, 1, 5)
        if status != 0:
            raise RigError(f"object {ono} refused GetRole with status {status}")
        roles.append(read_oca_text(role_parameters, 0)[1])
    if roles != EXPECT_MEMBER_ROLES:
        raise RigError(f"member roles are {roles}, expected "
                       f"{EXPECT_MEMBER_ROLES}")
    ok(f"members {onos} answer roles {roles}")


def step_6_refusals(sock):
    step("unknown objects and methods are refused rather than guessed at")
    # A fixture that invents an answer is worse than no fixture: it would let a
    # controller pass against behaviour no real device has.
    status, _ = call(sock, 999, 1, 5)
    if status != 6:
        raise RigError(f"an unknown object number returned status {status}, "
                       "expected 6 (OcaStatus BadONo)")
    status, _ = call(sock, 101, 4, 99)
    if status != 2:
        raise RigError(f"an unimplemented method returned status {status}, "
                       "expected 2 (OcaStatus NotImplemented)")
    # The collision that a device dispatching on the method alone would fail:
    # DeviceManager's GetModelDescription and OcaBlock's GetMembersRecursive
    # are both (3, 6), and object 100 must not answer the former.
    status, _ = call(sock, 100, 3, 6)
    if status == 0:
        raise RigError("the root block answered (3,6) as if it were "
                       "GetModelDescription -- dispatch is not class-scoped")
    ok("BadONo, NotImplemented, and the two (3,6) methods stay apart")


def step_7_in_process(port):
    """Step 7 where aes70py imports here: the probe drives the fixture step 2
    already started, with no docker in between."""
    step("the vendored aes70py controller drives the same fixture, in this image")
    probe = subprocess.run(
        [sys.executable, str(PROBE), "probe", "127.0.0.1", str(port)],
        capture_output=True, text=True, timeout=120)
    grade_probe(probe)


def grade_probe(probe):
    output = probe.stdout + probe.stderr
    if probe.returncode != 0:
        raise RigError(f"aes70py could not read the fixture:\n{output}")
    for expected in (EXPECT_MANUFACTURER, EXPECT_NAME, *EXPECT_MEMBER_ROLES):
        if expected not in output:
            raise RigError(f"aes70py's output does not mention {expected!r}:\n"
                           f"{output}")
    ok("aes70py printed the manufacturer, the model and both object roles")
    for line in output.strip().splitlines():
        print(f"      {line}")


def step_7_real_controller(port):
    step(f"the vendored aes70py controller drives the same fixture, in {CONTAINER}")
    running = subprocess.run(
        ["docker", "ps", "--filter", f"name=^{CONTAINER}$", "--format", "{{.Names}}"],
        capture_output=True, text=True)
    if CONTAINER not in running.stdout:
        raise RigError(
            f"{CONTAINER} is not running, and it is the only place aes70py is\n"
            f"    importable. Start the workbench, or pass --no-container to\n"
            f"    grade the raw-socket steps alone:\n"
            f"      docker compose -f '{HERE}/docker-compose.yml' up -d")

    # docker cp reads ':' as its container separator and every path in this
    # repository has one, so the fixture is staged under /tmp first.
    # CLAUDE.md section 1.
    staged = "/tmp/aes70_device_rig.py"
    subprocess.run(["cp", str(DEVICE), staged], check=True)
    subprocess.run(["docker", "cp", staged, f"{CONTAINER}:{CONTAINER_DEVICE}"],
                   check=True, capture_output=True)

    inner = port
    subprocess.run(
        ["docker", "exec", "-d", CONTAINER, "sh", "-c",
         f"python3 {CONTAINER_DEVICE} --port {inner} > /tmp/aes70_rig_device.log 2>&1"],
        check=True, capture_output=True)
    time.sleep(2)

    probe = subprocess.run(
        ["docker", "exec", CONTAINER, "python3", CONTAINER_PROBE,
         "probe", "127.0.0.1", str(inner)],
        capture_output=True, text=True, timeout=120)
    grade_probe(probe)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=0,
                        help="pin the fixture's port (default: ephemeral)")
    parser.add_argument("--no-container", action="store_true",
                        help="grade the raw-socket steps only, and say so")
    args = parser.parse_args()

    if not DEVICE.exists():
        print(f"the fixture is missing: {DEVICE}", file=sys.stderr)
        return 1

    port = args.port or free_port()
    process = None
    sock = None
    try:
        step_1_codec()
        process = step_2_listening(port)
        sock = socket.create_connection(("127.0.0.1", port), timeout=10)
        step_3_keepalive(sock)
        step_4_identity(sock)
        step_5_enumerate(sock)
        step_6_refusals(sock)
        if args.no_container:
            print("\nstep 7 — NOT RUN: --no-container was passed, so the "
                  "vendored\n         aes70py controller did not grade this "
                  "fixture.")
        elif aes70py_importable():
            step_7_in_process(port)
        else:
            step_7_real_controller(free_port())
    except RigError as exc:
        print(f"\nFAILED: {exc}", file=sys.stderr)
        return 1
    except (OSError, struct.error) as exc:
        print(f"\nFAILED: {exc.__class__.__name__}: {exc}", file=sys.stderr)
        return 1
    finally:
        if sock is not None:
            sock.close()
        if process is not None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()

    if args.no_container:
        print("\nthe fixture holds at the wire, and was NOT graded by aes70py")
        return NOT_GRADED
    print("\nall steps held: this bench answers OCP.1, and the vendored "
          "controller agrees")
    return 0


if __name__ == "__main__":
    sys.exit(main())
