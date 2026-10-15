# Experimental build candidate: image build and HAOS runtime are unvalidated.
# Source-only delivery: fetch exact official artifacts; do not redistribute an
# image containing Beeper Server until its applicable license/terms are resolved.
FROM debian:trixie-slim@sha256:918311b7b6c4c6f68b232ba516584925f6c78ad82b6fd534b98979df6438e483

ARG BUILD_VERSION=0.1.1
LABEL io.hass.version="${BUILD_VERSION}" \
      io.hass.type="app" \
      io.hass.arch="amd64" \
      org.opencontainers.image.source="https://github.com/achuille/beeper-haos"

# Outer Server ELF needs libstdc++; both official bootstraps invoke tar/gzip.
# No browser, Electron app, extra Node/npm installation, or GUI services.
# Apt security packages are intentionally not frozen: this is not a bit-for-bit
# reproducible image despite pinned base and application artifacts.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates python3 libstdc++6 libgcc-s1 coreutils tar gzip \
    && rm -rf /var/lib/apt/lists/*

COPY artifacts.json validate_binaries.py /opt/beeper/
RUN python3 /opt/beeper/validate_binaries.py --download \
    && mkdir -p /tmp/beeper-build /opt/beeper/cli-cache \
    && HOME=/tmp/beeper-build TMPDIR=/tmp/beeper-build \
       BEEPER_CLI_BINARY_CACHE_DIR=/opt/beeper/cli-cache \
       BEEPER_SKIP_NEW_VERSION_CHECK=true BEEPER_NO_LOGO=1 \
       timeout 180 /opt/beeper/beeper --version \
    && chmod -R a-w /opt/beeper/cli-cache \
    && rm -rf /tmp/beeper-build
# CLI payload is fully extracted at image build time. A failed
# extraction fails the build layer. Cache files are read-only in the image.
# Server extraction remains version-keyed,
# persistent, and excluded from backups; no Server startup occurs during build.
COPY launcher.py /opt/beeper/
CMD ["python3", "/opt/beeper/launcher.py"]
