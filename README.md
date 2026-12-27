# Beeper Headless for Home Assistant OS

Run the official Beeper Server on an amd64 Home Assistant OS machine without
installing Beeper Desktop. The app uses your existing Beeper account. It
doesn't add Home Assistant entities or need a Home Assistant access token.

**Installation on Home Assistant OS hasn't been tested.** The source tests
pass, but the Docker build and full server startup still need testing.
On October 15, 2026, Beeper's download server blocked the test machine
(HTTP 403, Cloudflare 1010). The stable feed still listed version 4.3.176
that day. Keep the app off production systems for now.

## Trying it on a test machine

Add `https://github.com/achuille/beeper-haos` to the Home Assistant app store.
Home Assistant used to call apps *add-ons*. [HACS doesn't install them](https://hacs.dev/docs/faq/addons/).

You'll need a Home Assistant administrator account and a trusted Beeper
device. Turn on `onboarding` and follow the [sign-in guide](beeper/DOCS.md).
After verification, turn it off and restart the app.

## What runs on your machine

With onboarding off, Beeper Server replaces the Python launcher. The CLI
only runs during setup. The app doesn't run a browser, a separate web server or a local
language model.

The Beeper API listens on `127.0.0.1:23373` inside the container. The app
publishes no ports and requests no host networking, host mounts, extra
privileges or access to the Home Assistant, Supervisor or Docker APIs.
Beeper can still [send telemetry](beeper/DOCS.md#telemetry).

Beeper bundles its own runtimes and can start worker processes. The server
runs at `nice +10`, which lowers its priority when the CPU is busy. We haven't
measured CPU or memory use on HAOS yet. Neither has a hard limit.

## Disk space and backups

The executables and unpacked files total about 1.07 GB before Debian and
account data. Allow extra space for small files. On the test machine, the
CLI cache alone used 424 MB of disk space for 255 MB of files. The Docker
image size is still unknown.

The Dockerfile unpacks the CLI cache at build time. The server keeps a
separate cache for each version across restarts. Cold backups skip that
cache but include your session. [Keep backups private](SECURITY.md).

## Project files

- [Pinned versions, download URLs and checksums for archives and executables](beeper/artifacts.json)
- [Test results and remaining checks](TESTING.md)
- [Release notes](beeper/CHANGELOG.md)

This project is independent of Beeper and Home Assistant. The [MIT license](LICENSE)
covers the wrapper. Beeper's software has [its own terms](NOTICE.md).
The repository contains source only. It includes no Beeper binaries, caches,
accounts or prebuilt server images.
