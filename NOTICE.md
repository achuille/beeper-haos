# Third-party software

This repository contains source for an independent Home Assistant app wrapper.
The repository MIT license does not relicense upstream software downloaded at build time.

- Beeper CLI 0.6.2: MIT, Copyright 2026 beeperdesktop.
  The complete pinned notice is retained in `beeper/artifacts.json` and written to
  `/opt/beeper/CLI-LICENSE.txt` during the candidate image build.
  Source: https://github.com/beeper/cli/blob/v0.6.2/packages/cli/LICENSE
- Beeper Server 4.3.176: no separate Server redistribution permission was established
  from the official outer archive or package metadata. Component licenses do not
  establish a license for the complete Server. No executable, extracted payload or
  prebuilt image is redistributed by this repository. Terms: https://www.beeper.com/terms
- Debian trixie-slim and Debian packages retain their individual licenses and notices.
  The base image digest and package list are recorded in the Dockerfile/manifest.
- PyYAML is a development-only YAML parser under MIT; it is not an app dependency.
- GitHub Actions checkout is used only by source CI, pinned to an official commit.

Beeper and Home Assistant names identify the software targeted by this project.
No affiliation, endorsement or trademark ownership is claimed.
