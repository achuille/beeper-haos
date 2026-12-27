# Testing Beeper Headless

## Results as of October 15, 2026

The Python tests passed. The test machine had no Docker, Podman or Buildah,
and Beeper blocked a repeat download of the server archive. We haven't
built the image or verified a full server startup.

| Check | Result |
| --- | --- |
| Python compilation | Passed |
| Controller, file integrity and process handling | 36 tests passed without a Beeper account or connection to Beeper |
| Repository files and app settings | 10 tests passed with PyYAML. The full Supervisor schema hasn't been checked. |
| Beeper CLI 0.6.2 | Verified the archive and executable, unpacked the CLI and ran `--version` successfully. |
| Read-only CLI cache | `--version` succeeded without changing or unpacking files again. This ran outside Docker. |
| Beeper Server 4.3.176 | Inspected the archive and ELF executable on October 14. The October 15 download returned HTTP 403 (Cloudflare 1010), so the server wasn't run again that day. |
| Beeper stable feed | On October 15, the URL, version, size and SHA-512 still matched the pinned archive. |
| Debian base image | Verified the registry digest on October 14. |

### What the tests cover

The lifecycle tests run small Python processes in place of Beeper. They
stop the app during a command, exit the server while the controller waits
for input and leave a child running after its parent exits. They also check
that normal startup leaves no controller or CLI running, file descriptors
close and cleanup errors don't reveal command arguments.

The protocol tests simulate replies from the pinned CLI. Sign-in, device
verification and sync still need a real account.

## Run the source tests

Use Linux with Python 3.10 or later.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements-dev.txt
python3 -m compileall -q beeper tests
python3 -m unittest discover -s beeper/tests -v
python3 -m unittest discover -s tests -v
```

GitHub Actions runs these checks without secrets. The workflow pins the
official checkout action by commit and discards its temporary credentials.
It doesn't download or run Beeper Server, build images or publish anything.

## Before running the app full time

1. Download the pinned server archive from the authorized official source.
   Check its size, SHA-256 and the publisher's SHA-512. If the download
   fails, keep the version and integrity checks in place.
2. On an amd64 machine, try the build from the repository root.

   ```sh
   docker build --pull -t beeper-haos:experimental ./beeper
   ```

   The Dockerfile pins the base image and Beeper releases. Debian packages
   still receive security updates, so successive builds can differ. The
   official packages include their runtimes and require no compilation on
   HAOS. Check redistribution rights before sharing an image that contains
   Beeper Server.
3. Check CPU compatibility and the native libraries the server loads at
   runtime. Running `ldd` on the outer executables misses some bundled
   modules. The package includes optional GUI dependencies. Identify the
   actual failure before adding services, privileges or host networking.
4. On a test HAOS instance, install the app and check startup, shutdown and
   logs. Try the stdin action, request a replacement email code, cancel a
   verification and compare the short authentication string (SAS).
   Reboot HAOS and check whether it reuses the cache. Make a cold backup,
   restore it and check the session.
5. Get the account owner's permission before signing in to an existing
   account. Measure the first sync separately from steady use.

## Measure resource use

Start without an account. Use a fresh data directory, the pinned executables
and a loopback-only API. Review Beeper's terms and telemetry settings first.

Run one cold start and two warm restarts in the same environment. For each
run, wait for the API to respond and activity to settle. Sample at least
one minute of idle time. Record startup peaks, shutdown time and whether
the server reused its cache.

- Capture the process tree and thread count. Count each process once,
  even if it has several threads.
- Read RSS and PSS from `/proc`. Adding RSS across processes can count
  shared pages more than once. Compare PSS with the container's cgroup
  memory statistics. Report anonymous memory separately from the OS file cache.
- Record CPU ticks and express CPU use as a percentage of one core.
- Record apparent file sizes and allocated disk blocks separately.

Repeat the measurements on the target HAOS mini PC. Record its CPU and
software versions, cgroup memory use and limits, any out-of-memory events,
Home Assistant load, disk growth and responsiveness. A signed-out cloud
test misses peaks from sync, media, encryption and multiple connected
networks. Leave the memory limit unset until those measurements are available.
