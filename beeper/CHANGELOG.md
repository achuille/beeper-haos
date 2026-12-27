# Changelog

## 0.1.1 (2026-10-15)

- Arranged the repository for the Home Assistant app store.
- Added `login_restart` to request a fresh email code after an interruption.
  A second `login_start` now fails while a request is pending.
- Required the current verification ID and an available `cancel` action
  to cancel verification.
- Added Home Assistant action examples and documented caching, backups
  and testing.
- Added source tests to GitHub Actions. The Docker build, server startup
  and HAOS installation were still unverified. No image was published.
- The test machine received HTTP 403 (Cloudflare 1010) when downloading
  Beeper Server 4.3.176. Beeper's stable feed still listed that version.

## 0.1.0 (2026-10-14)

- Added the launcher and pinned the Beeper downloads. The build checks
  the archives before unpacking them.
- Restricted the server API to the container's loopback interface. The app
  requests no Home Assistant API access or host privileges.
- Added optional CLI sign-in and manual confirmation of the verification
  emojis or numbers.
- Added process group shutdown, input and output limits, and error messages
  that omit submitted values.
- Kept a server cache for each version across restarts and configured cold
  backups. The Dockerfile prepares the CLI cache during the build.
