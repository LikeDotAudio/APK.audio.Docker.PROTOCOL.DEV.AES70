#!/usr/bin/env python3
# Part of the APK.audio project — http://APK.audio — made by Anthony Kuzub
# MIT Licence. Free, for everyone, for ever. Full text in LICENSE at the root.
"""The one-question probe for AES70: is a device there, and what is it?

Runs inside AES70-Dev or on a host that has aes70py importable. Three
subcommands, and each answers exactly one question so that a failure names the
layer it happened at:

    reach <host> [port]   is a TCP socket accepted?          (no AES70 at all)
    probe <host> [port]   does it speak OCP.1, and what is it?
    discover [seconds]    what advertises AES70 on this link? (mDNS)

WHY THE FIRST ONE EXISTS. An OCP.1 controller pointed at nothing gives you a
timeout, and so does one pointed at a closed port, a firewall, or a device that
is powered off. `reach` separates "the address is wrong" from "the address is
right and the protocol is not there", which is the distinction the sibling NMOS
bench's nmos_tester.py exists to make for a registry.

TWO PORT NUMBERS ARE IN PLAY AND NEITHER IS REGISTERED. AES70 assigns no port
and IANA has not either, so a device answers wherever it was told to:

    65000   upstream's own examples/demo.py and main.py, and the fallback here
    50014   THIS REPOSITORY'S OWN NUMBER -- `APK:DOCKERS/APK:BareMetal/
            Audio:AES70/config.ini`, the bare-metal AES70 agent's target, which
            the orchestrator publishes retained at
            APK.audio/System/Protocols/aes70

The default below is `AES70_DEVICE_PORT` when it is set, and 65000 when it is
not. docker-compose.yml sets it to 50014, so inside AES70-Dev the default is the
bench's number and at a checkout it is the library's. Both are stated because
the failure they produce is identical -- a timeout -- and picking the wrong one
looks exactly like a device that is not there.

`discover` IS OURS AND NOT THE LIBRARY'S, AND THAT IS THE FINDING. aes70py
declares `zeroconf` as a runtime dependency in pyproject.toml and then imports
it nowhere -- `grep -rn zeroconf src/` over the vendored tree matches nothing.
So the dependency is installed and unused, and mDNS discovery is not something
the library does. This function is a few lines of the zeroconf API against the
service types AES70-3 registers, kept here rather than filed as a patch
upstream, because aes70py/ is a verbatim copy and a file of ours inside it is
what makes the next re-extraction lose work.

MULTICAST DOES NOT CROSS A BRIDGE, so `discover` finds nothing under the
default compose networking and it will say so rather than print an empty list.
docker-compose.host.yml is the overlay that gives it a link to listen on; its
header carries the reason at length.

A LINE YOU WILL SEE AND SHOULD IGNORE. On close, aes70py prints

    ERROR when calling <bound method Connection.onClose ...>: CANCELLED: <Future ...>

to stdout from its own teardown when a command was still outstanding -- which is
exactly the case `probe` is in when it times out. It is upstream's, it follows
this tool's own verdict rather than replacing it, and it is not suppressed here
because the same handler is what would report a real fault.
"""

import argparse
import asyncio
import os
import socket
import sys

# AES70-3 registers these with IANA for OCP.1 over TCP; `_oca._tcp` is the
# insecure control channel and `_ocasec._tcp` the TLS one. `_ocp01-ws._tcp` is
# the WebSocket binding, listed because a device that advertises only it is a
# device this library cannot currently talk to -- aes70py is TCP-only -- and
# that is worth seeing rather than filtering out.
SERVICE_TYPES = ["_oca._tcp.local.", "_ocasec._tcp.local.", "_ocp01-ws._tcp.local."]

# See the header. The environment wins so that the container and a checkout can
# disagree about the default without either of them being wrong.
DEFAULT_PORT = int(os.environ.get("AES70_DEVICE_PORT") or 65000)
DEFAULT_HOST = os.environ.get("AES70_DEVICE_HOST") or None


def reach(host: str, port: int, timeout: float) -> int:
    """Is a TCP socket accepted? Nothing above the transport is touched."""
    try:
        with socket.create_connection((host, port), timeout=timeout) as s:
            print(f"reachable: {host}:{port} accepted a connection from {s.getsockname()[0]}")
        return 0
    except OSError as exc:
        # errno is the whole point of this subcommand: ECONNREFUSED is a host
        # that is up with nothing listening, ETIMEDOUT is a host that is not
        # answering at all, EHOSTUNREACH is no route. All three read as "the
        # device did not respond" if you only look at the exception class.
        print(f"unreachable: {host}:{port} -- {exc.__class__.__name__}: {exc}", file=sys.stderr)
        return 1


async def _probe(host: str, port: int, timeout: float) -> int:
    from aes70.controller import tcp_connection
    from aes70.controller.remote_device import RemoteDevice

    try:
        client = tcp_connection.connect(host=host, port=port)
    except OSError as exc:
        print(f"no OCP.1 at {host}:{port} -- the socket did not open: {exc}", file=sys.stderr)
        print("run `reach` first; this is a transport failure, not a protocol one", file=sys.stderr)
        return 1

    device = RemoteDevice(client)
    try:
        # GetModelDescription is the smallest question that proves the far end
        # is an OCA device rather than something else listening on the port: it
        # is a command to the DeviceManager, which every AES70 device is
        # required to have at object number 1.
        model = await asyncio.wait_for(device.DeviceManager.GetModelDescription(), timeout)
        print(f"AES70 device at {host}:{port}")
        print(f"  manufacturer : {model.Manufacturer.strip()}")
        print(f"  name         : {model.Name.strip()}")
        print(f"  version      : {model.Version.strip()}")

        try:
            objects_by_role = await asyncio.wait_for(device.get_role_map(), timeout)
            print(f"  objects      : {len(objects_by_role)}")
            for role in sorted(objects_by_role):
                print(f"    {role}")
        except (asyncio.TimeoutError, Exception) as exc:
            # A device that answers the DeviceManager but will not enumerate is
            # still a device, and saying so is more useful than one traceback
            # that hides the successful half above it.
            print(f"  objects      : not enumerable -- {exc.__class__.__name__}: {exc}")
        return 0
    except asyncio.TimeoutError:
        print(f"{host}:{port} accepted the connection and did not answer OCP.1 "
              f"within {timeout}s -- something is listening there, but not AES70",
              file=sys.stderr)
        return 1
    finally:
        device.close()


def discover(seconds: float) -> int:
    try:
        from zeroconf import ServiceBrowser, ServiceListener, Zeroconf
    except ImportError:
        print("zeroconf is not installed -- it is aes70py's own declared "
              "dependency, so this means the environment is not the container",
              file=sys.stderr)
        return 2

    found = {}

    class Listener(ServiceListener):
        def add_service(self, zc, type_, name):
            info = zc.get_service_info(type_, name)
            if info is None:
                return
            addresses = [socket.inet_ntoa(a) for a in info.addresses if len(a) == 4]
            found[name] = (type_, addresses, info.port)

        update_service = add_service

        def remove_service(self, zc, type_, name):
            found.pop(name, None)

    zc = Zeroconf()
    try:
        ServiceBrowser(zc, SERVICE_TYPES, Listener())
        # A settle window, not a poll. mDNS answers arrive when they arrive;
        # there is no request whose completion could be waited on instead.
        import time
        time.sleep(seconds)
    finally:
        zc.close()

    if not found:
        print(f"no AES70 service advertised on this link in {seconds:g}s")
        print(f"  looked for: {' '.join(SERVICE_TYPES)}")
        # THE MOST LIKELY CAUSE, AND IT IS NOT AN ABSENT DEVICE.
        print("  if this ran inside AES70-Dev on the default network, that is "
              "expected: multicast does not cross a docker bridge. Use the "
              "docker-compose.host.yml overlay.", file=sys.stderr)
        return 1

    for name, (type_, addresses, port) in sorted(found.items()):
        print(f"{name}")
        print(f"  type      : {type_}")
        print(f"  addresses : {', '.join(addresses) or '(none announced)'}")
        print(f"  port      : {port}")
        if not type_.startswith("_oca._tcp"):
            print("  note      : aes70py speaks OCP.1 over plain TCP only; this "
                  "advertises a binding it cannot connect to")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--timeout", type=float, default=10.0,
                        help="seconds to wait for an answer (default: 10)")
    sub = parser.add_subparsers(dest="command", required=True)

    for name, help_text in (("reach", "is a TCP socket accepted?"),
                            ("probe", "does it speak OCP.1, and what is it?")):
        parser_for_target = sub.add_parser(name, help=help_text)
        # Optional only when AES70_DEVICE_HOST names one. An argparse default of
        # None with no environment set would otherwise turn a forgotten argument
        # into `connect(None, 50014)`, whose error names a type rather than the
        # thing that is missing.
        parser_for_target.add_argument(
            "host", nargs="?" if DEFAULT_HOST else None, default=DEFAULT_HOST)
        parser_for_target.add_argument("port", nargs="?", type=int, default=DEFAULT_PORT)

    p_disc = sub.add_parser("discover", help="what advertises AES70 on this link?")
    p_disc.add_argument("seconds", nargs="?", type=float, default=5.0)

    args = parser.parse_args()

    if args.command == "reach":
        return reach(args.host, args.port, args.timeout)
    if args.command == "probe":
        return asyncio.run(_probe(args.host, args.port, args.timeout))
    return discover(args.seconds)


if __name__ == "__main__":
    sys.exit(main())
