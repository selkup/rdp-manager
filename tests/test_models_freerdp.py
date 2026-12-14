import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rdp_manager.freerdp import build_command
from rdp_manager.models import Profile, ValidationError


class ProfileTests(unittest.TestCase):
    def test_normalizes_and_formats_address(self):
        profile = Profile(name="  Main  ", host=" server.example.com ", port=3390).normalized()
        self.assertEqual(profile.name, "Main")
        self.assertEqual(profile.address, "server.example.com:3390")

    def test_ipv6_address(self):
        self.assertEqual(Profile(name="Local", host="::1").normalized().address, "[::1]:3389")

    def test_rejects_invalid_host_port_and_size(self):
        for profile in (
            Profile(host="host/path"),
            Profile(host="host", port=0),
            Profile(host="host", width=100),
        ):
            with self.subTest(profile=profile), self.assertRaises(ValidationError):
                profile.normalized()


class CommandTests(unittest.TestCase):
    @patch("rdp_manager.freerdp.find_freerdp", return_value="/usr/bin/xfreerdp3")
    def test_window_command(self, _):
        command = build_command(Profile(name="Work", host="server", username="user", password="secret"), "secret")
        self.assertIn("/clipboard:direction-to:all,files-to:all", command)
        self.assertEqual(command[0], "/usr/bin/xfreerdp3")
        self.assertIn("/v:server:3389", command)
        self.assertIn("/size:1280x720", command)
        self.assertIn("+dynamic-resolution", command)
        self.assertIn("/from-stdin:force", command)
        self.assertNotIn("secret", command)
        self.assertFalse(any(arg.startswith("/p:") for arg in command))

    @patch("rdp_manager.freerdp.find_freerdp", return_value="/usr/bin/xfreerdp3")
    def test_fullscreen_and_disabled_clipboard(self, _):
        command = build_command(Profile(name="Server", host="server", fullscreen=True, clipboard=False, auto_reconnect=False))
        self.assertIn("/f", command)
        self.assertIn("-clipboard", command)
        self.assertNotIn("+auto-reconnect", command)
        self.assertNotIn("/from-stdin:force", command)
    @patch("rdp_manager.freerdp.find_freerdp", return_value="/usr/bin/xfreerdp3")
    def test_embedded_command(self, _):
        command = build_command(Profile(name="Work", host="server", fullscreen=True), parent_window=12345)
        self.assertIn("/parent-window:12345", command)
        self.assertNotIn("/f", command)
        self.assertNotIn("+dynamic-resolution", command)
        sized = build_command(Profile(name="Work", host="server"), parent_window=12345, embedded_size=(1440, 900))
        self.assertIn("/size:1440x900", sized)
    @patch("rdp_manager.freerdp.find_freerdp", return_value="/usr/bin/xfreerdp3")
    def test_shared_folder(self, _):
        with tempfile.TemporaryDirectory() as directory:
            command = build_command(Profile(name="Work", host="server", shared_folder=directory, share_name="Exchange"))
            self.assertIn(f"/drive:Exchange,{Path(directory).resolve()}", command)


if __name__ == "__main__":
    unittest.main()
