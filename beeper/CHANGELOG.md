# Changelog

## 0.1.1 — 2026-10-15

- Repository layout for the Home Assistant app store; source-only experimental build.
- Explicit login restart after an interrupted email flow; duplicate-start guard.
- Verification cancellation bound to the current verification ID and available action.
- Full Home Assistant stdin action examples, cache/backup and validation documentation.
- Source-only CI. No Docker/runtime/HAOS certification or published binary image.
- Official Server download currently returns HTTP 403 / Cloudflare 1010 from the test
  environment; the stable feed still lists the pinned 4.3.176 artifact.

## 0.1.0 — 2026-10-14

- Initial source preparation, pinned upstream artifacts and defensive archive checks.
- Loopback-only Server, no HA APIs or host privileges, optional transient CLI onboarding.
- Process-group shutdown, bounded input/output, redacted errors, explicit SAS confirmation.
- Persistent versioned Server cache; image-baked CLI cache candidate; cold backups.
