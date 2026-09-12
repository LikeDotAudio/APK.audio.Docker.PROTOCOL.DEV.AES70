# APK:DOCKERS/PROTOCOL:DEV:AES70 — the AES70 development workbench.
# One target, one image: the AES70py source tree beside this file, installed
# editable into a Python 3.12 runtime with its test suite and examples. What you
# get is a shell you can develop an AES70 controller in, on a machine that does
# not have Python 3.12 on it.
# `>=3.12` IS UPSTREAM FLOOR AND IT IS LOAD-BEARING: pip enforces it, so on a
# 3.11 base the install fails at resolution with "Package 'aes70py' requires a
# different Python" — a message that names the package and not the base image.
# That is most of why this container exists.
# THE CONTEXT IS THIS FOLDER, NOT THE REPO ROOT: everything the image needs is
# beside this file, so `context: .` uploads about two megabytes and no
# .dockerignore is involved. A build context is a CLIENT-side path packed into a
# tar and never reaches the daemon as a colon-separated field, so the two colons
# in this folder name cost nothing.
# ⚠️ EVERY CONFIGURATION FILE IS *IN* THE IMAGE AND THERE IS NO BIND MOUNT:
#    compose re-serialises even the long `type: bind` form back into
#    source:target:mode, and the daemon refuses any source crossing a colon. The
#    consequence to remember: an edit to aes70py/ does not reach a running
#    container. `up -d --build` is the verb.
# EVERY COPY IS THE JSON ARRAY FORM: the shell form splits on whitespace.

FROM python:3.12-slim-bookworm AS aes70py

# WHY ANY apt AT ALL, ON A PURE-PYTHON LIBRARY. Three reasons and no others:
#   git              pip install -e records a source tree, and a developer here
#                    will want to diff it against upstream.
#   iproute2         zeroconf binds to an interface, and the first question when
#                    discovery finds nothing is which one it bound to.
#   iputils / netcat an OCP.1 controller that connects to nothing gives you a
#                    timeout — the same symptom for a wrong address, a closed
#                    port and a device that is off.
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      git iproute2 iputils-ping netcat-openbsd ca-certificates \
 && rm -rf /var/lib/apt/lists/*

# NOT ROOT, and the uid is the caller: everything written here goes into a copy
# of a tracked tree, and a root-owned artefact copied back out is a file the
# checkout cannot rewrite.
ARG APKAUDIO_UID=1000
ARG APKAUDIO_GID=1000
RUN groupadd -g "${APKAUDIO_GID}" aes70 2>/dev/null || true \
 && useradd -u "${APKAUDIO_UID}" -g "${APKAUDIO_GID}" -m -s /bin/bash aes70 2>/dev/null || true

WORKDIR /opt/aes70

# pyproject FIRST, so the dependency layer survives a source edit. `promise` and
# `zeroconf` are the whole of upstream runtime dependency list; pytest and
# pytest-cov are its `dev` extra, declared in the 1.0.3 sdist pyproject and not
# in the vendored git one — which is why they are named here rather than
# installed as `.[dev]`. The tests and the source come from two upstream heads.
COPY ["aes70py/pyproject.toml", "aes70py/README.md", "aes70py/LICENSE", "/opt/aes70/aes70py/"]
RUN python3 -m pip install --no-cache-dir --upgrade pip \
 && python3 -m pip install --no-cache-dir promise zeroconf pytest pytest-cov

# Then the tree. `-e` and not a plain install: this is the development
# container, and an editable install is what makes an edit over `docker exec`
# take effect on the next run rather than the next build.
# ⚠️ `pip show` DOES NOT SAY SO: it reports Location: …/site-packages — the
#    finder shim home, not the code — and only the separate "Editable project
#    location" line names /opt/aes70/aes70py. The read that answers "which copy
#    ran" is `python3 -c "import aes70; print(aes70.__file__)"`.
COPY ["aes70py", "/opt/aes70/aes70py"]
RUN python3 -m pip install --no-cache-dir --no-deps -e /opt/aes70/aes70py

# The probe. Kept OUT of the vendored tree deliberately: aes70py/ is a verbatim
# copy of somebody else repository, and a file of ours inside it is what makes
# the next re-extraction lose work.
COPY ["aes70_probe.py", "/opt/aes70/aes70_probe.py"]

RUN chown -R "${APKAUDIO_UID}:${APKAUDIO_GID}" /opt/aes70
USER aes70
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/opt/aes70:${PATH}"

# THE HEALTHCHECK IMPORTS THE LIBRARY; IT DOES NOT TOUCH THE NETWORK. A
# controller with no device to control is healthy — it is a client. What can
# actually be wrong is that the editable install did not take.
HEALTHCHECK --interval=60s --timeout=10s --start-period=5s --retries=3 \
  CMD ["python3", "-c", "import aes70, aes70.controller.tcp_connection"]

# IDLE IS THE CORRECT DEFAULT AND NOT A PLACEHOLDER: AES70py is a controller
# LIBRARY — no daemon, no port, nothing to serve. A development container
# process is the developer, arriving over `docker exec`. `tail -f /dev/null`
# rather than `sleep infinity` because it reaps correctly as PID 1 under a plain
# `docker stop`.
#   docker exec -it AES70-Dev bash
#   docker exec -it AES70-Dev python3 -m pytest /opt/aes70/aes70py/tests -q
#   docker exec -it AES70-Dev python3 /opt/aes70/aes70_probe.py discover
#   docker exec -it AES70-Dev python3 /opt/aes70/aes70_probe.py probe <host>
CMD ["tail", "-f", "/dev/null"]

# ---------------------------------------------------------------------------
# 2. The project website, served locally.
# `site/` is a mirror of aes70py.org taken with
# `wget --mirror --page-requisites --convert-links` — 8 pages, 32 files, 2.4 MB,
# pinned in upstream.json the way the source tree is. Served so the workbench
# has a page to open on a bench with no route to the internet, at a stable
# address the container manager can list.
# WHY A MIRROR AND NOT A LINK: the terminal machines are not browsing the web, so
# documentation that is a hyperlink is useless on the bench this runs on.
# WHAT THE MIRROR DOES NOT CONTAIN, and it is the first thing a reader looks for:
# documentation/index.html is a landing page whose actual class reference is on
# docs.deuso.de — a different host, off a --no-parent mirror by definition. So
# this serves the project SITE offline; the vendored source in aes70py/ is the
# offline answer to the class list (src/aes70/controller/control_classes/).
# THE FAVICON 404s, FAITHFULLY: every page declares one and aes70py.org serves
# 404 for it, as this does. A mirror that behaves differently from the thing it
# mirrors is worse than one that reproduces a harmless fault.
# nginx:alpine AND NOT THE PYTHON IMAGE: two lifetimes, and the documentation
# should not go away while you are reading it.
# ---------------------------------------------------------------------------
FROM nginx:1.29-alpine AS site
COPY ["site", "/usr/share/nginx/html"]
