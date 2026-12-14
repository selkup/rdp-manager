import stat
import tempfile
import unittest
from pathlib import Path

from rdp_manager.models import Profile
from rdp_manager.storage import Database, Vault


try:
    import cryptography  # noqa: F401
    CRYPTOGRAPHY_AVAILABLE = True
except ImportError:
    CRYPTOGRAPHY_AVAILABLE = False


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Database(Path(self.temp.name) / "config" / "profiles.sqlite3")

    def tearDown(self):
        self.database.close()
        self.temp.cleanup()

    def test_crud(self):
        profile = Profile(name="Work", host="server", group="Office", notes="Test")
        saved = self.database.save_profile(profile, b"encrypted")
        self.assertIsNotNone(saved.id)
        self.assertTrue(self.database.get_profile(saved.id).file_clipboard)
        self.assertEqual(self.database.get_profile(saved.id).name, "Work")
        self.assertEqual(self.database.encrypted_password(saved.id), b"encrypted")
        saved.name = "Renamed"
        self.database.save_profile(saved, b"new")
        self.assertEqual(self.database.get_profile(saved.id).name, "Renamed")
        saved.shared_folder = self.temp.name
        saved.share_name = "Exchange"
        self.database.save_profile(saved, b"new")
        self.assertEqual(self.database.get_profile(saved.id).shared_folder, self.temp.name)
        self.assertEqual(self.database.get_profile(saved.id).share_name, "Exchange")
        self.database.delete_profile(saved.id)
        self.assertIsNone(self.database.get_profile(saved.id))

    def test_private_permissions(self):
        path = Path(self.temp.name) / "config" / "profiles.sqlite3"
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(path.parent.stat().st_mode), 0o700)


@unittest.skipUnless(CRYPTOGRAPHY_AVAILABLE, "Требуется пакет python-cryptography")
class VaultTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "config" / "vault.json"

    def tearDown(self):
        self.temp.cleanup()

    def test_encrypt_decrypt_lock(self):
        vault = Vault(self.path)
        vault.unlock("correct horse")
        encrypted = vault.encrypt("server password")
        self.assertNotIn(b"server password", encrypted)
        self.assertEqual(vault.decrypt(encrypted), "server password")
        vault.lock()
        with self.assertRaises(RuntimeError):
            vault.decrypt(encrypted)
        vault.unlock("correct horse")
        self.assertEqual(vault.decrypt(encrypted), "server password")

    def test_wrong_master_password(self):
        Vault(self.path).unlock("correct horse")
        with self.assertRaisesRegex(ValueError, "Неверный мастер-пароль"):
            Vault(self.path).unlock("wrong password")


if __name__ == "__main__":
    unittest.main()
