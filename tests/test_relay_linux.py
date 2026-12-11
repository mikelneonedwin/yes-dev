"""Defaults and status file tests for the standalone Linux relay entry point.

No browser, profile, or network needed: argument defaults are the whole
Helium-specific surface, and Status is a plain atomic JSON writer. Runs
under the documented unittest discover runner in tests/README.md.
"""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from relay_linux import HELIUM_PROFILE, STATE_DIR, Status, build_parser


class LinuxRelayDefaults(unittest.TestCase):
    def test_defaults_target_helium_on_9333(self):
        args = build_parser().parse_args([])
        self.assertEqual(args.profile, HELIUM_PROFILE)
        self.assertEqual(args.profile, Path.home() / ".config" / "net.imput.helium")
        self.assertEqual(args.port, 9333)
        # A human, not a tray auto-approver, clicks Allow on Linux.
        self.assertEqual(args.open_timeout, 120)
        self.assertEqual(args.status_path, STATE_DIR / "relay-status.json")
        self.assertEqual(args.log_path, STATE_DIR / "relay.log")

    def test_explicit_profile_and_port_win(self):
        args = build_parser().parse_args(
            ["--profile", "~/snap/chromium/common/chromium", "--port", "9444"])
        # The parser expands the tilde; main() then resolves it absolute.
        self.assertEqual(args.profile,
                         Path.home() / "snap" / "chromium" / "common" / "chromium")
        self.assertEqual(args.port, 9444)


class LinuxRelayStatus(unittest.TestCase):
    def test_status_writes_atomic_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "relay-status.json"
            status = Status(path)
            status(state="listening", connections=2)
            value = json.loads(path.read_text())
            self.assertEqual(value["state"], "listening")
            self.assertEqual(value["connections"], 2)
            self.assertGreater(value["pid"], 0)
            self.assertEqual(list(Path(tmp).glob("*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
