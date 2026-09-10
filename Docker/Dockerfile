# APK:DOCKERS/PROTOCOL:DEV:AES70 — the AES70 development workbench.
#
# One target, one image: the AES70py source tree beside this file, installed
# editable into a Python 3.12 runtime, with its test suite and its examples.
# What you get is a shell you can develop an AES70 controller in, on a machine
# that does not have to have Python 3.12 on it.
#
# `>=3.12` IS UPSTREAM'S FLOOR AND IT IS LOAD-BEARING. aes70py/pyproject.toml
# declares `requires-python = ">=3.12"`, and pip enforces it: on a 3.11 base the
# install fails at resolution with `Package 'aes70py' requires a different
# Python` — a message that names the package and not the base image, so the
# cause reads as a broken dependency rather than a wrong FROM. That is most of
# why this container exists: a bench running an older interpreter cannot pip
# install this library at all.
#
# THE CONTEXT IS THIS FOLDER, NOT THE REPO ROOT. Everything the image needs is
# beside this file, so `context: .` uploads about two megabytes and no
# `.dockerignore` is involved. `APK:DOCKERS/README.md` rule 3 lists the repo
# root's ignore file as belonging to the three images that build the repo root;
# this is not one of them. A build context is a CLIENT-side path packed into a
# tar and never reaches the daemon as a colon-separated field, so the two colons
# in this folder's name cost nothing — the sibling NMOS stack measured that.
#
# EVERY CONFIGURATION FILE IS *IN* THE IMAGE, AND THERE IS NO BIND MOUNT. Not a
# style choice: on Docker 29.1.3 `docker compose` re-serialises even the long
# `type: bind` form back into `source:target:mode` on its way to the daemon,
# which then refuses any source crossing a colon — and every path in this
# repository crosses two. README.md rule 2 carries the error text. The
# consequence is the one to remember here, because this is a DEVELOPMENT
# container and the expectation it breaks is the ordinary one: an edit to
# aes70py/ does not reach a running container. `up -d --build` is the verb.
#
# EVERY `COPY` IS THE JSON ARRAY FORM, for the same reason the NMOS Dockerfile
# gives: the shell form splits on whitespace, and paths in this tree contain it.

FROM python:3.12-slim-bookworm AS aes70py

# WHY ANY apt AT ALL, ON A PURE-PYTHON LIBRARY. Three reasons and no others:
#   git       — `pip install -e` records a source tree, and a developer in this
#               container will want to diff it against upstream.
#   iproute2  — zeroconf binds to an interface, and the first question when
#               discovery finds nothing is which interface it bound to.
#   iputils / netcat — an OCP.1 controller that connects to nothing gives you a
#               timeout, which is the same symptom for a wrong address, a
#               closed port and a device that is off. These separate the three.
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      git iproute2 iputils-ping netcat-openbsd ca-certificates \
 && rm -rf /var/lib/apt/lists/*

# NOT ROOT, and the uid is the caller's. Everything written in this container is
# written into a tree that is a copy of a tracked one; a root-owned artefact
# copied back out is a file the checkout cannot rewrite. The sibling stacks pass
# APKAUDIO_UID/GID for the same reason — see `_common.sh`.
ARG APKAUDIO_UID=1000
ARG APKAUDIO_GID=1000
RUN groupadd -g "${APKAUDIO_GID}" aes70 2>/dev/null || true \
 && useradd -u "${APKAUDIO_UID}" -g "${APKAUDIO_GID}" -m -s /bin/bash aes70 2>/dev/null || true

WORKDIR /opt/aes70

# pyproject FIRST, so the dependency layer survives a source edit. `promise` and
# `zeroconf` are the whole of upstream's runtime dependency list; `pytest` and
# `pytest-cov` are its `dev` extra, declared in the 1.0.3 sdist's pyproject and
# not in the vendored git one — which is why they are named here rather than
# installed as `.[dev]`. See upstream.json: the tests and the source come from
# two different upstream heads.
COPY ["aes70py/pyproject.toml", "aes70py/README.md", "aes70py/LICENSE", "/opt/aes70/aes70py/"]
RUN python3 -m pip install --no-cache-dir --upgrade pip \
 && python3 -m pip install --no-cache-dir promise zeroconf pytest pytest-cov

# Then the tree. `-e` and not a plain install: this is the development
# container, and an editable install is what makes an edit made over
# `docker exec` take effect on the next run rather than on the next build.
#
# `pip show` DOES NOT SAY SO, AND THAT IS THE THING TO KNOW. It reports
# `Location: /usr/local/lib/python3.12/site-packages` -- the finder shim's home,
# not the code's -- and only the separate `Editable project location` line names
# /opt/aes70/aes70py. The read that actually answers "which copy ran" is
#
#     python3 -c "import aes70; print(aes70.__file__)"
#
# which resolves to /opt/aes70/aes70py/src/aes70/__init__.py. Measured, because
# the comment that used to be here asserted the opposite about `pip show`.
COPY ["aes70py", "/opt/aes70/aes70py"]
RUN python3 -m pip install --no-cache-dir --no-deps -e /opt/aes70/aes70py

# The probe. Kept OUT of the vendored tree deliberately — aes70py/ is a verbatim
# copy of somebody else's repository, and a file of ours inside it is the thing
# that makes the next re-extraction lose work. It is ours, so it lives beside
# the Dockerfile and lands somewhere else in the image.
COPY ["aes70_probe.py", "/opt/aes70/aes70_probe.py"]

RUN chown -R "${APKAUDIO_UID}:${APKAUDIO_GID}" /opt/aes70
USER aes70
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/opt/aes70:${PATH}"

# THE HEALTHCHECK IMPORTS THE LIBRARY; IT DOES NOT TOUCH THE NETWORK. A
# controller with no device to control is healthy — it is a client, and there is
# nothing for it to serve. What can actually be wrong with this image is that
# the editable install did not take, and this is the read that says so.
HEALTHCHECK --interval=60s --timeout=10s --start-period=5s --retries=3 \
  CMD ["python3", "-c", "import aes70, aes70.controller.tcp_connection"]

# IDLE IS THE CORRECT DEFAULT AND IT IS NOT A PLACEHOLDER. AES70py is a
# controller LIBRARY: there is no daemon in it, no port it listens on, and
# nothing it would serve if it were started. A development container's process
# is the developer, arriving over `docker exec`. `tail -f /dev/null` is chosen
# over `sleep infinity` because it reaps correctly as PID 1 under a plain
# `docker stop`.
#
#   docker exec -it AES70-Dev bash
#   docker exec -it AES70-Dev python3 -m pytest /opt/aes70/aes70py/tests -q
#   docker exec -it AES70-Dev python3 /opt/aes70/aes70_probe.py discover
#   docker exec -it AES70-Dev python3 /opt/aes70/aes70_probe.py probe <host>
CMD ["tail", "-f", "/dev/null"]

# ---------------------------------------------------------------------------
# 2. The project's website, served locally.
#
# `site/` beside this file is a mirror of https://aes70py.org/ taken with
# `wget --mirror --page-requisites --convert-links` -- 8 pages, 32 files,
# 2.4 MB, pinned in upstream.json the same way the source tree is. It is served
# so that the workbench has a page to open: the library's own documentation,
# release notes and examples, reachable on a bench with no route to the
# internet, and reachable at a stable address the container manager can list.
#
# WHY A MIRROR AND NOT A LINK. A development container whose documentation is a
# hyperlink is a development container that is useless on the bench this
# ecosystem actually runs on -- the terminal machines are not browsing the web.
# The same reasoning put nmos-cpp's dashboard in an image next door rather than
# leaving it a page somebody had to already have.
#
# WHAT THE MIRROR DOES NOT CONTAIN, AND IT IS THE FIRST THING A READER WILL
# LOOK FOR. `documentation/index.html` is a landing page whose actual class
# reference is `https://docs.deuso.de/AES70-OCC/` -- a different host, not
# mirrored, and off a `--no-parent` mirror's path by definition. So this serves
# the project's SITE offline; the API reference behind it still needs a route.
# The vendored source in aes70py/ is the offline answer to that, and it is the
# better one: `src/aes70/controller/control_classes/` is the class list.
#
# THE FAVICON 404s, FAITHFULLY. Every page declares `<link rel="icon"
# href="/favicon.ico">` and aes70py.org serves 404 for it -- from nginx, as
# this does. The 153-byte error body wget saved was deleted rather than
# committed as an icon; the SVG icon declared beside it is present and works.
# A mirror that behaves differently from the thing it mirrors is worse than one
# that reproduces a harmless fault.
#
# nginx:alpine AND NOT THE PYTHON IMAGE. Two containers rather than one because
# they are two lifetimes: the workbench is restarted whenever a source edit is
# rebuilt, and the documentation should not go away while you are reading it.
# ---------------------------------------------------------------------------
FROM nginx:1.29-alpine AS site
COPY ["site", "/usr/share/nginx/html"]
