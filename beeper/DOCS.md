# Set up Beeper Headless

You'll need Home Assistant OS with Supervisor on an amd64 machine, an existing
Beeper account and a device you've already verified in Beeper.

The Docker build and setup with a real account haven't been tested on HAOS.
On October 15, 2026, the official download for Beeper Server 4.3.176 returned
HTTP 403 (Cloudflare 1010) on the test machine. If the download fails, stop
there. Don't bypass the access check or use an unverified mirror.

On a test machine, add `https://github.com/achuille/beeper-haos` to the
[Home Assistant app store](https://developers.home-assistant.io/docs/apps/repository/).
HACS doesn't install apps. You won't need a Home Assistant access token.
Leave automatic startup off until you've completed the [HAOS checks](../TESTING.md).

## Sign in by email

The app has one setting, `onboarding`. It's off by default. Turning it on
starts a controller that reads commands from standard input and runs the
Beeper CLI as needed.

1. Set `onboarding: true` and start the app. Wait for `onboarding_enabled`
   in the app log and give Beeper Server time to start.
2. As a Home Assistant administrator, open **Developer Tools > Actions**.
3. Find the installed app's full slug in its URL or in Supervisor. Replace
   `YOUR_PREFIX_beeper_headless` in both examples with that exact slug.
4. Run this action once to check the server state. Keep `input` as a YAML
   object. A quoted JSON string won't work.

```yaml
action: hassio.app_stdin
data:
  app: YOUR_PREFIX_beeper_headless
  input:
    command: status
```

If your version only lists `hassio.addon_stdin`, use that action and change
the `app` field to `addon`. Check the field names in Developer Tools.

Run each action by hand. Home Assistant may keep your email address and code
in the editor, history or traces. Don't save the actions as scripts or
automations. Keep credentials and codes out of app settings, issue reports
and public chats. The only secret the controller accepts is the one-time
code for `login_finish`.

When the log shows `needs-login`, request a code using the email address
on your Beeper account.

```yaml
action: hassio.app_stdin
data:
  app: YOUR_PREFIX_beeper_headless
  input:
    command: login_start
    email: you@example.invalid
```

Wait for `email_code_sent` in the app log. Replace just the `input` section
of the action with the following lines, indented under `data`. Quote the
code so it keeps any leading zeros.

```yaml
input:
  command: login_finish
  code: "YOUR_EMAIL_CODE"
```

Run the action and look for the `status` event in the log. If you see
`command_failed`, run `status` to check the current state. The controller
omits your input and the original error from that message. It doesn't
filter Beeper's own logs.

### If the code doesn't work

- **Typo.** Correct the code and run `login_finish` again. The controller
  keeps the request in memory if Beeper rejects the code.
- **Expired code or app restart.** Run the email action again with
  `command: login_restart` and your `email`. Use only the new code. A restart
  clears the pending request, and `login_restart` discards any old request
  even if the new one fails.
- **Lost connection.** Check `status` before retrying. Beeper may have
  accepted the code before the connection dropped.

The controller rejects a second `login_start` while a request is pending
and a second `login_finish` after success. It only accepts `login_restart`
in `needs-login` or `login-in-progress`. Renewing a code still needs testing
with the live service.

## Verify the device

Run `status` and look for `verification_id` and `available_actions` in the
app log. Set `input.command` to the command you need. For commands that take
an `id`, copy the current `verification_id` exactly. The word `active` won't work.

| Command | Other fields under `input` | When to use it |
| --- | --- | --- |
| `status` | None | Check the state or display the current challenge. |
| `verify_start` | None | Beeper needs verification and there's no active challenge. |
| `verify_accept` | `id` | Beeper lists `accept`. |
| `verify_sas` | `id` | Beeper lists `sas.start`. |
| `verify_confirm` | `id`, `matches: true` | Beeper lists `sas.confirm` and you've checked that both devices show the same sequence. |
| `verify_cancel` | `id` | Beeper lists `cancel`. |

Compare the emojis or numbers in the log with the sequence on your trusted
device. This sequence is the short authentication string (SAS).
**Only send `matches: true` if every item matches in order.** Never automate
this step. If anything differs, use `verify_cancel` when available and start
verification again.

The controller rejects a stale ID, a changed challenge or the string
`"true"`. Use the YAML boolean `true`. After a restart, run `status` to
display the challenge again before comparing it. If Beeper asks for a
recovery key or another unsupported secret, stop and use Beeper's own
recovery process. Don't send the key to this app.

Once the state is `ready`, set `onboarding: false` and restart the app.
Check that you're still signed in and that messages sync. A `ready` state
or a response from `/v1/info` alone can't tell you whether messages sync.

## Normal operation

With onboarding off, Beeper Server replaces the Python launcher. It runs
at `nice +10`, which lowers its priority when other processes need the CPU.
It can start its own workers and has no fixed CPU or memory limit.

The API listens on `127.0.0.1:23373` inside the container. The app publishes
no ports and uses neither Ingress nor host networking. It requests no extra
mounts or privileges and has no access to the Home Assistant, Supervisor or
Docker APIs. It doesn't create Home Assistant entities.

## Backups and storage

Supervisor stops the app for a cold backup so the databases aren't being
written while it copies them. **Backups include your Beeper session.**
Keep them private.

| Path | Contents |
| --- | --- |
| `/data/server` | Beeper databases, server state and credentials |
| `/data/cli` | CLI credentials and target settings. The app keeps an existing valid target. |
| `/data/home` | Private home directory |
| `/data/beeper_runtime_cache` | Temporary files and unpacked server files, cached by version across restarts |
| `/opt/beeper/cli-cache` | Read-only CLI files that the Dockerfile unpacks during the build |

The backup exclusion `*_beeper_headless/beeper_runtime_cache` skips only
this app's top-level runtime cache. The server should unpack it again on
the first start after a restore. Older cache versions may remain after an
upgrade. Don't delete databases, sessions or every directory named `cache`.
Backup and restore still need testing on HAOS.

The launcher sets private directories to `0700`, uses a `077` umask and
removes Home Assistant credentials from the environment before starting
Beeper. The controller doesn't save email codes. Beeper stores its own
sign-in data.

### Disk space

With `tmpfs: false`, large temporary files go to disk. Allow space for both
the downloads and the unpacked files. The server bundles Node. The CLI
starts with Bun and unpacks its own copy of Node. You don't need to install
either runtime on the host.

| File or directory | Apparent size in bytes |
| --- | ---: |
| Server 4.3.176 archive | 190,861,662 |
| Server executable | 274,730,176 |
| Unpacked server files | 385,168,613 |
| CLI 0.6.2 archive | 95,226,985 |
| CLI executable | 154,019,968 |
| Unpacked CLI files | 254,832,670 |

Excluding the archives and following symbolic links, the executables and
unpacked files total 1,068,751,427 bytes (1.07 GB). That leaves out Debian,
account data, media and temporary files.

Small files can take up more disk space than their contents suggest. The CLI
cache had 46,214 regular files totaling 254,687,871 bytes and 56 symbolic
links. On the cloud test machine, `du -s -B1` reported 423,718,912 bytes
allocated. The HAOS filesystem may give a different result. We haven't
measured the server's allocated disk space, Docker image size or RAM use.

## Telemetry

Beeper may send analytics to `es.beeper-tools.com` and error reports to
`o248881.ingest.us.sentry.io`. Observed events included an anonymous ID,
operating system, version and technical details about the event. After
sign-in, reports may also include account data.

We haven't found a supported way to disable all telemetry in headless mode.
Disabling Sentry alone may leave analytics on.

Read [Beeper's terms](https://www.beeper.com/terms) before using the app.
The CLI's MIT license doesn't cover Beeper Server. This project publishes
source only. See [NOTICE.md](../NOTICE.md) for license details.

## References

- [Home Assistant app configuration](https://developers.home-assistant.io/docs/apps/configuration/)
- [Communicating with Home Assistant apps](https://developers.home-assistant.io/docs/apps/communication/)
- [Beeper CLI sign-in instructions](https://github.com/beeper/cli/blob/v0.6.2/packages/cli/docs/setup.md)
- [Beeper CLI 0.6.2 release](https://github.com/beeper/cli/releases/tag/v0.6.2)
