#!/usr/bin/env bash
# Part of the APK.audio project — http://APK.audio — made by Anthony Kuzub
# MIT Licence. Free, for everyone, for ever. Full text in LICENSE at the root.
# PROTOCOL.DEV.AES70 — every check this repo owns, as ONE local command:
#     PODS/POD.protocols/PROTOCOL.DEV.AES70/SRC/test.sh            # all of it
#     PODS/POD.protocols/PROTOCOL.DEV.AES70/SRC/test.sh --no-docker # host steps only
#   1. the rig's six wire steps on the host (stdlib only; exit 2 = step 7 declined)
#   2. docker build of the workbench image (never `compose up`: nothing is left running)
#   3. the vendored upstream tests + tests/test_apk_fork.py inside that image
#   4. the full seven-step rig inside a throwaway container of that image
# Exit 0 only when every step that ran held. --no-docker says it skipped 2-4.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
IMAGE="${AES70_TEST_IMAGE:-aes70py-dev:test}"
fail=0

echo "== 1/4 rig, wire steps (host)"
python3 "$HERE/aes70_rig.py" --no-container; rc=$?
[ "$rc" -eq 2 ] || { echo "   FAILED (exit $rc)"; fail=1; }

if [ "${1:-}" = "--no-docker" ]; then
  echo "== 2-4 NOT RUN: --no-docker"
  [ "$fail" -eq 0 ] && echo "host steps held; the image and aes70py were NOT graded"
  exit "$fail"
fi

echo "== 2/4 docker build ($IMAGE)"
docker build -q -f "$HERE/../Docker/Dockerfile" --target aes70py -t "$IMAGE" "$HERE" >/dev/null \
  || { echo "   FAILED: docker build"; exit 1; }

echo "== 3/4 vendored tests + fork regressions (in the image)"
docker run --rm "$IMAGE" python3 -m pytest -q /opt/aes70/aes70py/tests || fail=1

echo "== 4/4 rig, all seven steps (in the image)"
docker run --rm "$IMAGE" python3 /opt/aes70/aes70_rig.py || fail=1

[ "$fail" -eq 0 ] && echo "PROTOCOL.DEV.AES70: every check held"
exit "$fail"
