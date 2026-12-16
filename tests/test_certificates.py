import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rdp_shelf.certificates import certificate_fingerprint, certificate_path, reset_certificate
from rdp_shelf.models import Profile


class CertificateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.profile = Profile(name="Test", host="192.168.1.10", port=3389)
        self.old_env = os.environ.get("XDG_CONFIG_HOME")
        os.environ["XDG_CONFIG_HOME"] = self.temp.name

    def tearDown(self):
        if self.old_env is None:
            os.environ.pop("XDG_CONFIG_HOME", None)
        else:
            os.environ["XDG_CONFIG_HOME"] = self.old_env
        self.temp.cleanup()

    def test_certificate_path(self):
        self.assertEqual(
            certificate_path(self.profile),
            Path(self.temp.name) / "freerdp/server/192.168.1.10_3389.pem",
        )

    @patch("rdp_shelf.certificates.subprocess.run")
    def test_fingerprint(self, run):
        path = certificate_path(self.profile)
        path.parent.mkdir(parents=True)
        path.write_text("certificate")
        run.return_value.returncode = 0
        run.return_value.stdout = "sha256 Fingerprint=AA:BB:CC\n"
        self.assertEqual(certificate_fingerprint(self.profile), "AA:BB:CC")

    def test_reset_preserves_backup(self):
        path = certificate_path(self.profile)
        path.parent.mkdir(parents=True)
        path.write_text("old certificate")
        backup = reset_certificate(self.profile)
        self.assertFalse(path.exists())
        self.assertEqual(backup.read_text(), "old certificate")
        self.assertIn(".backup-", backup.name)


if __name__ == "__main__":
    unittest.main()
