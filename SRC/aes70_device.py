#!/usr/bin/env python3
# Part of the APK.audio project — http://APK.audio — made by Anthony Kuzub
# MIT Licence. Free, for everyone, for ever. Full text in LICENSE at the root.
"""The smallest thing on this bench that ANSWERS OCP.1 rather than asking it.

    python3 'APK:PODS/POD.protocols/PROTOCOL.DEV.AES70/SRC/aes70_device.py'
    python3 'APK:PODS/POD.protocols/PROTOCOL.DEV.AES70/SRC/aes70_device.py' --port 50014
    python3 'APK:PODS/POD.protocols/PROTOCOL.DEV.AES70/SRC/aes70_device.py' --self-test

WHAT THIS OWNS, AND WHY IT HAD TO BE WRITTEN. This repository had three AES70
implementations before this file and all three were CONTROLLERS -- the
bare-metal agent under `APK:BareMetal/AUDIO/Audio:AES70/`, the connectivity
probe `230_📐📡🤝 Standards and Protocols/Protocols/aes70/aes70_tester.py`, and
`aes70_probe.py` next door. Every one of them opens a socket and asks a
question, and on 2026-09-06 a full sweep of this bench found no address
anywhere that answers one (PLAN-578.01). A controller graded against nothing is
a controller nobody has ever seen work. This is the other end of the wire.

WHAT IT MUST NOT DO. It must not import aes70py. The fixture that grades a
controller library cannot be built out of that library -- a codec bug shared by
both ends cancels out and the rig goes green on it. Standard library only, and
the OCP.1 field widths below are written out from AES70-3 rather than borrowed.

IT IS NOT A DEVICE EMULATOR AND DOES NOT WANT TO BECOME ONE. It answers the
handful of methods that make a controller's happy path testable: the
DeviceManager's identity, the root block's membership, and the role of each
member. Every unknown method gets OCASTATUS_NOT_IMPLEMENTED rather than a
guess, so a controller asking for something real gets a truthful "no" instead of
an invented answer -- a fixture that lies is worse than no fixture.

THREE FRAMES IN A RUST CRATE ARE A RECORDING OF THIS FILE'S OUTPUT, AND
NOTHING SELECTS THAT CRATE WHEN THIS ONE CHANGES. `apkaudio-aes70`'s
`mod tests` -- `APK:BareMetal/AUDIO/Audio:AES70/src/lib.rs` -- holds
`RSP_MODEL_DESCRIPTION`, `RSP_GET_ROLE` and `RSP_NOT_IMPLEMENTED` as byte
arrays captured off a TCP socket at 127.0.0.1:50014 answered by THIS PROGRAM,
and its provenance block says so. The point of capturing them was the paragraph
above: a codec bug shared by both ends cancels out, so the frames a parser is
graded on must come from somewhere that does not use that parser.

So the identity strings here are load-bearing in a second repository position,
and the FIELD WIDTHS are more load-bearing still. Change `DEVICE_NAME`, the
role strings or the object numbers below and that crate's tests fail loudly,
which is the easy case. Change how a width is written on the wire -- an
OcaString's length prefix, a status byte's position -- and this fixture still
answers, this file still self-tests, and three byte arrays over there quietly
become a recording of a device that no longer exists.

**Nothing catches that automatically.** The lane that would have selected the
crate when this path changed was `check.sh comprotocols`, and `check.sh` was
deleted with the rest of `.apk.scripts/` on 2026-09-10; there is no watch list
left to add a row to. The coupling is held by this paragraph and by the
provenance block in `lib.rs`, each naming the other. **If you change a field
width here, re-capture those three frames** -- run this program, drive it with
the crate's `CMD_*` requests, and paste what comes back -- and do not hand-edit
the byte arrays to match, because a frame edited to agree with a parser is the
shared-codec bug wearing a different hat. PLAN-904.01.

WHERE IT LIVES AND WHY NOT NEXT DOOR. Beside the Dockerfile, never inside
`aes70py/`. That tree is a verbatim upstream copy pinned by `upstream.json`, and
a file of ours in it is what makes the next re-extraction lose work. Upstream's
own pyproject.toml excludes a directory called `aes70-device-emulator` from its
sdist and that directory is in no public tree -- the exclusion names something
that cannot be fetched, which is exactly why this file exists.

THE PORT IS 50014 AND THAT IS NOW A DECISION. Two numbers were in play and
neither is IANA-registered: 65000 is upstream's own examples' number and
aes70_probe.py's fallback, 50014 is this repository's -- the bare-metal agent's
`config.ini` target, published retained at APK.audio/System/Protocols/aes70, and
what docker-compose.yml sets AES70_DEVICE_PORT to. A fixture is what makes one
of them the bench's answer rather than two numbers to remember, so this device
defaults to 50014. `--port` overrides for anyone testing the other one.
"""

import argparse
import socket
import socketserver
import struct
import sys
import threading

# ---------------------------------------------------------------- OCP.1 wire

# AES70-3 frames every PDU as a sync byte followed by a 9-byte header. PduSize
# counts from the version field to the end of the frame -- it EXCLUDES the sync
# byte and nothing else, so a whole frame is 1 + PduSize bytes. Getting this off
# by one is the classic OCP.1 bug and it presents as a controller that hangs
# rather than one that errors, so it is spelled out here.
SYNC = 0x3B
HEADER_LEN = 9
PROTOCOL_VERSION = 1

PDU_COMMAND = 0        # no response wanted
PDU_COMMAND_RESPONSE_REQUIRED = 1    # response required
PDU_NOTIFICATION = 2
PDU_RESPONSE = 3
PDU_KEEPALIVE = 4

# A command message is 17 bytes of header before its parameters, a response 10.
COMMAND_HEADER_LEN = 17
RESPONSE_HEADER_LEN = 10

# OcaStatus, AES70-1. Only the three this device can actually produce.
STATUS_OK = 0
STATUS_NOT_IMPLEMENTED = 2
STATUS_BAD_ONO = 6


def oca_text(value: str) -> bytes:
    """OcaString: u16 COUNT OF CODEPOINTS, then the UTF-8 bytes.

    The length is codepoints and the payload is bytes, and for anything outside
    ASCII those two numbers differ. That is upstream's reading of AES70-3 in
    `ocp1/ocastring.py` and this file has to agree with it byte for byte, so the
    asymmetry is deliberate rather than a bug to tidy."""
    encoded = value.encode("utf-8")
    return struct.pack("!H", len(value)) + encoded


def oca_class_id(fields) -> bytes:
    """OcaClassID travels as String16: u16 field count, then one u16 per field.

    So class 1.1.3 (OcaBlock) is `0003 0001 0001 0003`. It is a list of numbers
    that upstream models as a str of those code points; encoding it as text
    would put 1 byte where 2 belong and desynchronise everything after it."""
    return struct.pack("!H", len(fields)) + b"".join(
        struct.pack("!H", f) for f in fields)


def oca_class_identification(fields, version: int) -> bytes:
    """OcaClassIdentification = { ClassID: String16, ClassVersion: u16 }."""
    return oca_class_id(fields) + struct.pack("!H", version)


def oca_identification(ono: int, fields, version: int) -> bytes:
    """OcaObjectIdentification = { ONo: u32, ClassIdentification }."""
    return struct.pack("!I", ono) + oca_class_identification(fields, version)


def oca_sequence(items) -> bytes:
    """OcaList: u16 element count, then the elements already encoded."""
    return struct.pack("!H", len(items)) + b"".join(items)


# ------------------------------------------------------------- object model

# AES70 fixes the root block at object number 100 and requires the
# DeviceManager at 1. Everything else here is this fixture's invention, and the
# two workers exist only so that the root block has members worth enumerating.
ONO_DEVICE = 1
ONO_ROOT_BLOCK = 100
ONO_GAIN = 101
ONO_MUTE = 102

CLASS_BLOCK = ([1, 1, 3], 2)
CLASS_DEVICE = ([1, 3, 1], 2)
CLASS_GAIN = ([1, 1, 1, 5], 2)
CLASS_MUTE = ([1, 1, 1, 2], 2)

MANUFACTURER = "APK.audio"
MODEL_NAME = "Bench Fixture"
MODEL_VERSION = "1.0.0"
SERIAL_NUMBER = "APK-AES70-FIXTURE-0001"
DEVICE_NAME = "APK.audio AES70 bench fixture"

# Every object this device has, and the role each one answers with. The role is
# what `aes70_probe.py probe` prints as its object list.
OBJECTS = {
    ONO_DEVICE: ("DeviceManager", CLASS_DEVICE),
    ONO_ROOT_BLOCK: ("Root", CLASS_BLOCK),
    ONO_GAIN: ("Gain", CLASS_GAIN),
    ONO_MUTE: ("Mute", CLASS_MUTE),
}

# The root block's members. The DeviceManager is deliberately NOT among them:
# in AES70 the managers sit beside the root block rather than inside it, and a
# controller walking the tree must not meet it twice.
ROOT_MEMBERS = (ONO_GAIN, ONO_MUTE)


def dispatch(ono: int, level: int, index: int):
    """Answer one command. Returns (status, parameter_count, parameter_bytes).

    Method IDs are scoped to a class, not to the device, so the object number is
    resolved FIRST and only then the (level, index) pair. OcaDeviceManager's
    GetModelDescription and OcaBlock's GetMembersRecursive are both (3, 6);
    dispatching on the method alone would confuse them."""
    if ono not in OBJECTS:
        return STATUS_BAD_ONO, 0, b""

    role, (class_fields, class_version) = OBJECTS[ono]

    # OcaRoot, level 1 -- every object answers these two.
    if level == 1 and index == 1:                      # GetClassIdentification
        return STATUS_OK, 1, oca_class_identification(class_fields, class_version)
    if level == 1 and index == 5:                      # GetRole
        return STATUS_OK, 1, oca_text(role)

    if ono == ONO_DEVICE:
        if level == 3 and index == 1:                  # GetOcaVersion
            return STATUS_OK, 1, struct.pack("!H", 2)
        if level == 3 and index == 3:                  # GetSerialNumber
            return STATUS_OK, 1, oca_text(SERIAL_NUMBER)
        if level == 3 and index == 4:                  # GetDeviceName
            return STATUS_OK, 1, oca_text(DEVICE_NAME)
        if level == 3 and index == 6:                  # GetModelDescription
            # OcaModelDescription is three OcaStrings back to back and is
            # returned as ONE parameter, not three -- the struct is the
            # parameter. A count of 3 here decodes as garbage upstream.
            return STATUS_OK, 1, (oca_text(MANUFACTURER)
                                  + oca_text(MODEL_NAME)
                                  + oca_text(MODEL_VERSION))

    if ono == ONO_ROOT_BLOCK:
        if level == 3 and index == 5:                  # GetMembers
            members = [oca_identification(m, *OBJECTS[m][1])
                       for m in ROOT_MEMBERS]
            return STATUS_OK, 1, oca_sequence(members)

    # Anything else is answered honestly rather than guessed at.
    return STATUS_NOT_IMPLEMENTED, 0, b""


def build_response(handle: int, status: int, parameter_count: int,
                   parameters: bytes) -> bytes:
    """One OcaRsp message wrapped in its own PDU."""
    message = (struct.pack("!I", RESPONSE_HEADER_LEN + len(parameters))
               + struct.pack("!I", handle)
               + struct.pack("!B", status)
               + struct.pack("!B", parameter_count)
               + parameters)
    return build_pdu(PDU_RESPONSE, [message])


def build_pdu(pdu_type: int, messages) -> bytes:
    """Sync byte, 9-byte header, then the messages. PduSize excludes the sync."""
    body = b"".join(messages)
    pdu_size = HEADER_LEN + len(body)
    return (struct.pack("!B", SYNC)
            + struct.pack("!H", PROTOCOL_VERSION)
            + struct.pack("!I", pdu_size)
            + struct.pack("!B", pdu_type)
            + struct.pack("!H", len(messages))
            + body)


def parse_commands(pdu_type: int, count: int, body: bytes):
    """Yield (handle, ono, level, index) for each command in a Cmd/CmdRrq PDU."""
    position = 0
    for _ in range(count):
        if len(body) - position < COMMAND_HEADER_LEN:
            return
        size, handle, ono, level, index = struct.unpack_from("!IIIHH", body, position)
        # size counts the whole command including its own length field, so the
        # next command starts `size` bytes on -- not COMMAND_HEADER_LEN on. A
        # command with parameters would otherwise resynchronise into its own
        # payload.
        yield handle, ono, level, index
        position += max(size, COMMAND_HEADER_LEN)


def handle_frame(frame: bytes):
    """Turn one complete received PDU into the bytes to send back (or b'')."""
    pdu_size, pdu_type, count = struct.unpack_from("!IBH", frame, 3)
    body = frame[1 + HEADER_LEN:]

    if pdu_type == PDU_KEEPALIVE:
        # Answered with an identical keepalive. A controller that sets an
        # interval expects the device to keep the channel warm; upstream's
        # aes70py sends these unprompted and drops the link without them.
        return build_pdu(PDU_KEEPALIVE, [body])

    if pdu_type not in (PDU_COMMAND, PDU_COMMAND_RESPONSE_REQUIRED):
        return b""

    out = []
    for handle, ono, level, index in parse_commands(pdu_type, count, body):
        status, parameter_count, parameters = dispatch(ono, level, index)
        if pdu_type == PDU_COMMAND_RESPONSE_REQUIRED:
            out.append(build_response(handle, status, parameter_count, parameters))
    return b"".join(out)


class Ocp1Connection(socketserver.BaseRequestHandler):
    """One TCP connection. OCP.1 is a stream, so frames are reassembled here:
    a read boundary is not a message boundary and treating it as one is what
    makes a device work under a probe and fail under a real controller."""

    def handle(self):
        buffer = bytearray()
        self.request.settimeout(300)
        while True:
            try:
                chunk = self.request.recv(4096)
            except (socket.timeout, OSError):
                return
            if not chunk:
                return
            buffer.extend(chunk)

            while True:
                if len(buffer) < 1 + HEADER_LEN:
                    break
                if buffer[0] != SYNC:
                    # Resynchronise rather than close: a stray byte should not
                    # cost the controller its connection.
                    found = buffer.find(bytes([SYNC]), 1)
                    if found < 0:
                        buffer.clear()
                        break
                    del buffer[:found]
                    continue
                pdu_size = struct.unpack_from("!I", buffer, 3)[0]
                total = 1 + pdu_size
                if len(buffer) < total:
                    break
                frame = bytes(buffer[:total])
                del buffer[:total]
                try:
                    reply = handle_frame(frame)
                except (struct.error, IndexError):
                    # A malformed frame is the far end's fault. Dropping the
                    # frame and keeping the link is more useful to somebody
                    # debugging a controller than a reset connection.
                    continue
                if reply:
                    try:
                        self.request.sendall(reply)
                    except OSError:
                        return


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def serve(host: str, port: int, ready: threading.Event = None):
    server = Server((host, port), Ocp1Connection)
    actual = server.server_address[1]
    print(f"AES70 device fixture listening on {host}:{actual}", flush=True)
    print(f"  DeviceManager ONo {ONO_DEVICE} · root block ONo "
          f"{ONO_ROOT_BLOCK} · members {list(ROOT_MEMBERS)}", flush=True)
    if ready is not None:
        ready.actual_port = actual
        ready.set()
    try:
        server.serve_forever()
    finally:
        server.server_close()


# ------------------------------------------------------------------ self test

def self_test() -> int:
    """Grade the codec with no socket, so a framing regression is caught even
    where nothing can be started. Asserts, never prints-and-hopes."""
    failures = []

    def check(name, got, want):
        if got != want:
            failures.append(f"{name}: got {got!r}, want {want!r}")

    check("oca_text ascii", oca_text("AB"), b"\x00\x02AB")
    # Two codepoints, three UTF-8 bytes -- the asymmetry oca_text documents.
    check("oca_text non-ascii", oca_text("Aé"), b"\x00\x02A\xc3\xa9")
    check("class id 1.1.3", oca_class_id([1, 1, 3]),
          b"\x00\x03\x00\x01\x00\x01\x00\x03")

    pdu = build_pdu(PDU_KEEPALIVE, [struct.pack("!H", 10)])
    check("pdu sync", pdu[0], SYNC)
    check("pdu size excludes sync only", struct.unpack_from("!I", pdu, 3)[0],
          len(pdu) - 1)

    status, count, parameters = dispatch(ONO_DEVICE, 3, 6)
    check("GetModelDescription status", status, STATUS_OK)
    check("GetModelDescription is one parameter", count, 1)
    check("GetModelDescription payload", parameters,
          oca_text(MANUFACTURER) + oca_text(MODEL_NAME)
          + oca_text(MODEL_VERSION))

    status, count, parameters = dispatch(ONO_ROOT_BLOCK, 3, 5)
    check("GetMembers status", status, STATUS_OK)
    check("GetMembers count", struct.unpack_from("!H", parameters, 0)[0],
          len(ROOT_MEMBERS))

    # The two (3, 6)s must not collide: same method id, different class.
    block_36 = dispatch(ONO_ROOT_BLOCK, 3, 6)
    check("root block (3,6) is not GetModelDescription", block_36[0],
          STATUS_NOT_IMPLEMENTED)

    check("unknown object", dispatch(999, 1, 5)[0], STATUS_BAD_ONO)
    check("unknown method", dispatch(ONO_GAIN, 4, 99)[0], STATUS_NOT_IMPLEMENTED)

    # A command PDU in, a response PDU out.
    command = (struct.pack("!I", COMMAND_HEADER_LEN)
               + struct.pack("!I", 7)
               + struct.pack("!I", ONO_DEVICE)
               + struct.pack("!H", 3) + struct.pack("!H", 6)
               + struct.pack("!B", 0))
    reply = handle_frame(build_pdu(PDU_COMMAND_RESPONSE_REQUIRED, [command]))
    check("reply is a response pdu", reply[3 + 4], PDU_RESPONSE)
    check("reply echoes the handle", struct.unpack_from("!I", reply, 14)[0], 7)

    # A command with no response required must produce nothing at all.
    check("plain command is silent", handle_frame(build_pdu(PDU_COMMAND, [command])),
          b"")

    for line in failures:
        print(f"  FAIL {line}", file=sys.stderr)
    if failures:
        print(f"self-test: {len(failures)} failure(s)", file=sys.stderr)
        return 1
    print("self-test: OCP.1 codec and dispatch hold")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--host", default="0.0.0.0",
                        help="bind address (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=50014,
                        help="TCP port (default: 50014, this repository's "
                             "number -- see the header)")
    parser.add_argument("--self-test", action="store_true",
                        help="grade the codec and exit; opens no socket")
    args = parser.parse_args()

    if args.self_test:
        return self_test()

    try:
        serve(args.host, args.port)
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
