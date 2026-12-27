# Beeper Headless

Run the official Beeper Server on an amd64 Home Assistant OS machine without
Beeper Desktop. You'll need an existing Beeper account.

**Experimental.** The source tests pass. The Docker build and installation on
Home Assistant OS are still untested. On October 15, 2026, the server download
returned HTTP 403 (Cloudflare 1010) on the test machine.

For the first sign-in, follow the [setup guide](DOCS.md). A Home Assistant
administrator can turn on `onboarding` and use `hassio.app_stdin` to sign in
and verify the device. Leave `onboarding` off after setup. That's the default,
and it lets the server run on its own.

Install through the Home Assistant app store. HACS doesn't support apps.
The Beeper API is only reachable inside the container. The app exposes no
ports, creates no Home Assistant entities and requests no access to the
host network, Docker or the Home Assistant API.

Protect the app data and backups. They can contain sign-in credentials.
Beeper may send telemetry, and we haven't found a supported way to turn
it off completely.
