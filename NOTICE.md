# Third-party software

The MIT license in this repository covers the Home Assistant wrapper.
Each program downloaded during the build keeps its own license.

## Beeper CLI 0.6.2

Copyright 2026 beeperdesktop. The CLI uses the
[MIT license](https://github.com/beeper/cli/blob/v0.6.2/packages/cli/LICENSE).
The build copies the full notice from `beeper/artifacts.json` to
`/opt/beeper/CLI-LICENSE.txt`.

## Beeper Server 4.3.176

We couldn't confirm permission to redistribute Beeper Server from the
official archive or package metadata. The licenses for individual components
don't establish permission to distribute the whole server. This repository
includes no server executable, unpacked server files or prebuilt image.
See [Beeper's terms](https://www.beeper.com/terms).

## Build and test dependencies

Debian trixie-slim and its packages retain their own licenses and notices.
The Dockerfile lists the packages. Both the Dockerfile and the manifest
record the base image digest.

PyYAML is an MIT-licensed parser used only for development. The source
checks in GitHub Actions use the official checkout action pinned to a commit.

Beeper and Home Assistant are named here to identify the software this
project works with. The project claims no affiliation, endorsement or
ownership of either trademark.
