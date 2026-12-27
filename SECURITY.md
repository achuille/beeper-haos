# Security

Beeper Headless is experimental. Keep it off production systems. The tests
cover the launcher and its input checks. Beeper Server itself hasn't been
audited as part of this project.

## Who can sign in

Home Assistant administrators can send commands to the app through standard
input while `onboarding` is on. Those commands can sign in to a Beeper
account. Restrict administrator access and turn off `onboarding` after setup.

Always compare the verification emojis or numbers yourself with those on
a trusted Beeper device. Never automate confirmation.

## What the app can access

The Beeper API listens on port 23373 on the container's loopback interface.
The app doesn't publish ports, use the host network or request access to
the Home Assistant, Supervisor or Docker APIs.

The build checks the official Beeper downloads against pinned checksums.
This detects changes to the files. You still have to trust the software
you run. Beeper may [send telemetry](beeper/DOCS.md#telemetry).

Changes that expose the API, connect to Home Assistant with credentials
or grant extra privileges need a separate design review. If a test fails,
investigate the cause before changing permissions.

## Reporting a problem

For a sensitive vulnerability, use GitHub's private vulnerability reporting
option if the repository has it enabled. Otherwise, ask for a private way
to contact the maintainer and leave the details out of the public request.

For a public issue or pull request, include the versions, steps to reproduce
with dummy values and a redacted error message. Keep email addresses,
sign-in codes, tokens and recovery keys private. Don't upload backups,
`/data`, caches, raw logs or diagnostic dumps. They can contain credentials.
