"""Standalone Linux entry point for the concurrent CDP relay.

Linux counterpart of relay_windows.py and relay_mac.py, minus the
platform focus machinery: there is no Linux focus guard, so the relay
uses NoFocus and leaves Helium's consent prompt exactly where it is.
One manual Allow per browser launch still happens, for the relay's own
upstream connection. Every MCP or CDP client that connects to this
relay's port afterwards shares that one approved connection instead
of prompting again.

Defaults target Helium on Linux (profile under ~/.config), since that
is the browser whose DevToolsActivePort this relay reads. Point
--profile at a Chrome or Chromium User Data directory to relay a
different browser the same way.
"""
from __future__ import annotations

import argparse
import asyncio
from contextlib import suppress
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import signal
import sys
import time

from cdp_multiplex import MultiplexRelay
from cdp_relay import NoFocus

LOGGER = logging.getLogger("yesdev.relay")

STATE_DIR = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "yesdev-helium"
HELIUM_PROFILE = Path.home() / ".config" / "net.imput.helium"


class Status:
    def __init__(self, path):
        self.path = Path(path)
        self.value = {"pid": os.getpid()}

    def __call__(self, **values):
        self.value.update(values, updated=time.time())
        temp = self.path.with_suffix(".tmp")
        try:
            with open(temp, "w", opener=lambda path, flags: os.open(path, flags, 0o600)) as f:
                json.dump(self.value, f)
            temp.replace(self.path)
        except OSError:
            LOGGER.exception("Cannot write relay status")


async def run(args):
    status = Status(args.status_path)
    relay = MultiplexRelay(args.profile, NoFocus(), args.port, status,
                           open_timeout=args.open_timeout)
    stopping = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        loop.add_signal_handler(sig, stopping.set)
    failure = None
    try:
        await relay.start()
        LOGGER.info("Listening at %s", relay.address)
        while not stopping.is_set():
            with suppress(asyncio.TimeoutError):
                await asyncio.wait_for(stopping.wait(), 1)
    except Exception as exc:
        failure = exc
        status(state="error", last_error=str(exc))
        LOGGER.exception("Relay stopped")
    finally:
        try:
            await asyncio.wait_for(relay.close(), 4)
        except Exception:
            LOGGER.exception("Relay close failed")
            failure = failure or RuntimeError("relay close failed")
    if failure is None:
        status(state="stopped", last_error="", connections=0, held=False, held_state="stopped")
        return 0
    return 1


def _user_path(value):
    return Path(value).expanduser()


def build_parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--profile", type=_user_path, default=HELIUM_PROFILE,
                   help="Browser USER DATA directory containing DevToolsActivePort "
                        "(default: %(default)s)")
    p.add_argument("--port", type=int, default=9333)
    p.add_argument("--open-timeout", type=int, default=120,
                   help="seconds to wait for the browser Allow click on a new "
                        "upstream connection (default: %(default)s; the upstream "
                        "20s default assumes an auto-approver, and a human "
                        "clicking needs longer)")
    p.add_argument("--status-path", type=Path, default=STATE_DIR / "relay-status.json")
    p.add_argument("--log-path", type=Path, default=STATE_DIR / "relay.log")
    return p


def main(argv=None):
    p = build_parser()
    a = p.parse_args(argv)
    if not 1024 <= a.port <= 65535:
        p.error("port must be between 1024 and 65535")
    a.profile = a.profile.expanduser().resolve()
    for path in (a.log_path, a.status_path):
        path.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(a.log_path, maxBytes=1_000_000, backupCount=1, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    stderr_handler = logging.StreamHandler(sys.stderr)
    stderr_handler.setLevel(logging.ERROR)
    LOGGER.setLevel(logging.INFO)
    LOGGER.addHandler(handler)
    LOGGER.addHandler(stderr_handler)
    try:
        return asyncio.run(run(a))
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
