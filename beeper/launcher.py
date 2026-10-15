#!/usr/bin/env python3
"""Experimental HAOS launcher. No network server; stdin onboarding is opt-in."""
import json
import os
from pathlib import Path
import re
import signal
import selectors
import time
import subprocess
import sys
import threading

CLI = "/opt/beeper/beeper"
SERVER = "/opt/beeper/beeper-server"
TARGET = "haos"
URL = "http://127.0.0.1:23373"
SERVER_ARGV = [
    "/usr/bin/nice", "-n", "10", SERVER,
    "--host=127.0.0.1", "--port=23373",
    "--data-dir=/data/server", "--server-env=production",
]
STATES = {
    "needs-login", "login-in-progress", "initializing",
    "needs-cross-signing-setup", "needs-verification",
    "verification-in-progress", "needs-recovery-key", "needs-secrets",
    "needs-first-sync", "ready", "error", "target-unreachable",
}
ACTIONS = {"accept", "sas.start", "sas.confirm", "cancel", "qr.confirmScanned"}
MAX_INPUT = 4096
MAX_OUTPUT = 1048576
CLI_TIMEOUT = 45
active_cli = None
server = None


class StopRequested(BaseException):
    pass


class ServerExited(BaseException):
    pass


class Rejected(Exception):
    pass


class CleanupFailed(BaseException):
    """Abort safely without retaining secret-bearing subprocess argv."""
    pass


def emit(event, **fields):
    print(json.dumps({"event": event, **fields}, ensure_ascii=True), flush=True)


def fail():
    raise Rejected("request_rejected")


def safe_string(value, limit=512):
    return isinstance(value, str) and 0 < len(value) <= limit and "\x00" not in value


def stop_group(process, seconds=10):
    try:
        _stop_group(process, seconds)
    except (subprocess.TimeoutExpired, OSError):
        raise CleanupFailed() from None


def _stop_group(process, seconds=10):
    # All callers create a new session, so the original PID is also its PGID.
    # An exited leader may leave descendants holding stdout or ignoring TERM.
    if process is None:
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        process.wait(timeout=5)
        return
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        process.poll()  # Reap the group leader if it has exited.
        try:
            os.killpg(process.pid, 0)
        except ProcessLookupError:
            break
        time.sleep(0.05)
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.wait(timeout=5)


def cli(*args):
    global active_cli
    active_cli = subprocess.Popen(
        [CLI, *args, "--json", "--target", TARGET],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, start_new_session=True,
    )
    try:
        deadline = time.monotonic() + CLI_TIMEOUT
        raw = bytearray()
        with selectors.DefaultSelector() as selector:
            selector.register(active_cli.stdout, selectors.EVENT_READ)
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not selector.select(remaining):
                    fail()
                chunk = os.read(active_cli.stdout.fileno(), 4096)
                if not chunk:
                    break
                if len(raw) + len(chunk) > MAX_OUTPUT:
                    fail()
                raw.extend(chunk)
        active_cli.wait(timeout=max(0.01, deadline - time.monotonic()))
        if active_cli.returncode != 0:
            fail()
        result = json.loads(raw)
        if not isinstance(result, dict) or result.get("success") is not True:
            fail()
        return result.get("data")
    except (subprocess.TimeoutExpired, ValueError, UnicodeError):
        fail()
    finally:
        try:
            stop_group(active_cli)
        finally:
            if active_cli.stdout is not None:
                active_cli.stdout.close()
            active_cli = None


def readiness():
    value = cli("verify", "status")
    if not isinstance(value, dict):
        fail()
    state = value.get("state")
    if state not in STATES:
        fail()
    app = value.get("app")
    verification = app.get("verification") if isinstance(app, dict) else None
    if not isinstance(verification, dict):
        verification = {}
    return state, verification


def public_status(state, verification):
    result = {"state": state}
    vid = verification.get("id")
    if safe_string(vid):
        result["verification_id"] = vid
    actions = verification.get("availableActions", [])
    if isinstance(actions, list):
        result["available_actions"] = [
            a for a in actions if isinstance(a, str) and a in ACTIONS
        ]
    sas = verification.get("sas")
    if isinstance(sas, dict):
        for key in ("emojis", "decimals"):
            if safe_string(sas.get(key)):
                result[key] = sas[key]
    return result


def challenge(verification):
    sas = verification.get("sas")
    if not isinstance(sas, dict):
        return None
    vid = verification.get("id")
    emojis = sas.get("emojis")
    decimals = sas.get("decimals")
    if not safe_string(vid) or not (
        safe_string(emojis) or safe_string(decimals)
    ):
        return None
    return vid, emojis, decimals


def ensure_target():
    path = Path("/data/cli/targets/haos.json")
    if path.exists():
        value = json.loads(path.read_text())
        if (
            not isinstance(value, dict)
            or value.get("id") != TARGET
            or value.get("baseURL") != URL
            or value.get("managed") is not False
            or value.get("type") != "remote"
        ):
            fail()
        return
    cli("targets", "add", "remote", TARGET, URL)


def serve_onboarding():
    global server
    pending_request = None
    shown_challenge = None
    server = subprocess.Popen(
        SERVER_ARGV,
        stdin=subprocess.DEVNULL,
        start_new_session=True,
    )

    def server_watcher():
        server.wait()
        os.kill(os.getpid(), signal.SIGUSR1)

    def server_exited(signum, frame):
        raise ServerExited()

    signal.signal(signal.SIGUSR1, server_exited)
    threading.Thread(target=server_watcher, daemon=True).start()
    emit("onboarding_enabled")

    while True:
        line = sys.stdin.buffer.readline(MAX_INPUT + 1)
        if not line:
            raise Rejected("stdin_closed")
        if len(line) > MAX_INPUT or not line.endswith(b"\n"):
            raise Rejected("invalid_framing")

        try:
            request = json.loads(line)
            if not isinstance(request, dict):
                fail()
            command = request.get("command")
            expected = {
                "status": {"command"},
                "login_start": {"command", "email"},
                "login_restart": {"command", "email"},
                "login_finish": {"command", "code"},
                "verify_start": {"command"},
                "verify_accept": {"command", "id"},
                "verify_sas": {"command", "id"},
                "verify_cancel": {"command", "id"},
                "verify_confirm": {"command", "id", "matches"},
            }
            if (
                not isinstance(command, str)
                or command not in expected
                or set(request) != expected[command]
            ):
                fail()

            ensure_target()

            if command in {"login_start", "login_restart"}:
                email = request["email"]
                if (
                    not safe_string(email, 254)
                    or "@" not in email
                    or any(c.isspace() for c in email)
                ):
                    fail()
                state, _ = readiness()
                allowed_states = {"needs-login"}
                if command == "login_restart":
                    allowed_states.add("login-in-progress")
                if state not in allowed_states or (
                    command == "login_start" and pending_request is not None
                ):
                    fail()

                # Restart is deliberate: the old in-memory request is discarded
                # even if the new request fails. Never store an OTP or session ID.
                pending_request = None
                shown_challenge = None
                value = cli("auth", "email", "start", "--email=" + email)
                pending_request = (
                    value.get("setupRequestID")
                    if isinstance(value, dict)
                    else None
                )
                if not safe_string(pending_request):
                    pending_request = None
                    fail()
                shown_challenge = None
                emit("email_code_sent")
                continue

            if command == "login_finish":
                code = request["code"]
                if (
                    pending_request is None
                    or not safe_string(code, 128)
                    or not re.fullmatch(r"[A-Za-z0-9-]+", code)
                ):
                    fail()
                cli(
                    "auth", "email", "response",
                    "--setup-request-id=" + pending_request,
                    "--code=" + code,
                )
                pending_request = None

            elif command == "verify_start":
                state, verification = readiness()
                if (
                    state not in {
                        "needs-verification",
                        "verification-in-progress",
                    }
                    or verification.get("id")
                ):
                    fail()
                cli("verify", "start")

            elif command in {
                "verify_accept", "verify_sas", "verify_confirm", "verify_cancel"
            }:
                state, verification = readiness()
                vid = request["id"]
                if not safe_string(vid) or vid != verification.get("id"):
                    fail()

                mapping = {
                    "verify_accept": ("accept", "approve"),
                    "verify_sas": ("sas.start", "sas"),
                    "verify_cancel": ("cancel", "cancel"),
                    "verify_confirm": ("sas.confirm", "sas-confirm"),
                }
                action, subcommand = mapping[command]
                available = verification.get("availableActions")
                if (
                    not isinstance(available, list)
                    or action not in available
                ):
                    fail()

                if command == "verify_confirm":
                    if (
                        request["matches"] is not True
                        or shown_challenge is None
                        or challenge(verification) != shown_challenge
                    ):
                        fail()

                cli("verify", subcommand, "--id=" + vid)
                shown_challenge = None

            state, verification = readiness()
            shown_challenge = challenge(verification)
            emit("status", **public_status(state, verification))
            if state == "ready":
                emit(
                    "setup_complete",
                    next_step="Set onboarding to false, then restart the app.",
                )

        except (
            Rejected, ValueError, UnicodeError,
            TypeError, OSError, RecursionError,
        ):
            emit(
                "command_failed",
                hint=(
                    "Check the command and current state. "
                    "No raw error or submitted input is logged."
                ),
            )


def main():
    global server
    os.umask(0o077)
    for key in (
        "SUPERVISOR_TOKEN", "HASSIO_TOKEN", "BEEPER_ACCESS_TOKEN",
        "BEEPER_TARGET", "BEEPER_DESKTOP_BASE_URL",
        "BEEPER_FORCE_VERSION_CACHE_UPDATE",
    ):
        os.environ.pop(key, None)

    os.environ.update({
        "HOME": "/data/home",
        "BEEPER_SERVER_DATA_DIR": "/data/server",
        "BEEPER_CLI_CONFIG_DIR": "/data/cli",
        "BEEPER_CLI_BINARY_CACHE_DIR": "/opt/beeper/cli-cache",
        "XDG_CACHE_HOME": "/data/beeper_runtime_cache",
        "TMPDIR": "/data/beeper_runtime_cache/tmp",
        "BEEPER_QUIET": "1",
        "BEEPER_NO_LOGO": "1",
        "BEEPER_SKIP_NEW_VERSION_CHECK": "true",
    })

    for directory in (
        "/data/home", "/data/server", "/data/cli",
        "/data/beeper_runtime_cache", "/data/beeper_runtime_cache/tmp",
    ):
        Path(directory).mkdir(
            parents=True, exist_ok=True, mode=0o700
        )
        os.chmod(directory, 0o700)

    options = json.loads(Path("/data/options.json").read_text())
    if (
        not isinstance(options, dict)
        or type(options.get("onboarding", False)) is not bool
    ):
        fail()

    if not options.get("onboarding", False):
        with open(os.devnull, "rb") as null:
            os.dup2(null.fileno(), 0)
        os.execv(SERVER_ARGV[0], SERVER_ARGV)

    def stop_requested(signum, frame):
        raise StopRequested()

    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, stop_requested)

    try:
        serve_onboarding()
    except StopRequested:
        return 0
    except ServerExited:
        emit("server_exited")
        return 1
    finally:
        signal.signal(signal.SIGUSR1, signal.SIG_IGN)
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        try:
            stop_group(active_cli)
        finally:
            stop_group(server, seconds=40)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (CleanupFailed, Exception):
        emit("startup_failed")
        sys.exit(1)
