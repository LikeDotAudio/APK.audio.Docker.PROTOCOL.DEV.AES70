# APK:PODS/POD.protocols/PROTOCOL.DEV.AES70 — the AES70 development workbench.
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
      git iproute2 iputils-ping netcat-openbsd ca-certificates nginx \
 && rm -rf /var/lib/apt/lists/*

# COPY offline documentation for Nginx site server on port 3220
COPY ["site", "/var/www/html"]

# Configure Nginx to serve site on port 3220 and run under unprivileged user.
# THE LISTEN ADDRESS IS FILLED IN AT START, from AES70_SITE_LISTEN: on the
# bridge network nginx must listen on the container's own interface (0.0.0.0
# inside the container; the compose publish keeps it on the host's 127.0.0.1),
# but under docker-compose.host.yml the container IS the host stack, and a bare
# `listen 3220` put the mirror on the host's 0.0.0.0:3220. The host overlay
# sets 127.0.0.1. (LOOSE-protocol-dev-aes70-dockerfile)
RUN mkdir -p /var/www/html /etc/nginx/conf.d /etc/nginx/templates \
 && echo 'server { listen @LISTEN@:3220; server_name _; root /var/www/html; index index.html; location / { try_files $uri $uri/ =404; } }' > /etc/nginx/templates/aes70-site.conf \
 && rm -f /etc/nginx/sites-enabled/default \
 && sed -i 's#/run/nginx.pid#/tmp/nginx.pid#' /etc/nginx/nginx.conf \
 && sed -i 's#user www-data;# #g' /etc/nginx/nginx.conf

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
COPY ["aes70py", "/opt/aes70/aes70py"]
RUN python3 -m pip install --no-cache-dir --no-deps -e /opt/aes70/aes70py

# The probe, the stdlib fixture and the rig that grades them. Kept OUT of the
# vendored tree deliberately. With all three beside the library the whole
# seven-step rig runs in one throwaway container -- no running AES70-Dev, no
# docker exec, no hard-coded container name:
#     docker run --rm aes70py-dev:local python3 /opt/aes70/aes70_rig.py
COPY ["aes70_probe.py", "aes70_device.py", "aes70_rig.py", "/opt/aes70/"]

RUN mkdir -p /var/log/nginx /var/lib/nginx /run/nginx /var/www/html \
 && chown -R "${APKAUDIO_UID}:${APKAUDIO_GID}" /opt/aes70 /var/log/nginx /var/lib/nginx /run/nginx /var/www/html /etc/nginx/conf.d
USER aes70
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/opt/aes70:${PATH}"

EXPOSE 3220

# THE HEALTHCHECK IMPORTS THE LIBRARY; IT DOES NOT TOUCH THE NETWORK.
HEALTHCHECK --interval=60s --timeout=10s --start-period=5s --retries=3 \
  CMD ["python3", "-c", "import aes70, aes70.controller.tcp_connection"]

ENV AES70_SITE_LISTEN=0.0.0.0
CMD ["bash", "-c", "sed \"s/@LISTEN@/${AES70_SITE_LISTEN}/\" /etc/nginx/templates/aes70-site.conf > /etc/nginx/conf.d/aes70-site.conf; nginx 2>/dev/null || true; exec tail -f /dev/null"]
