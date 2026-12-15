from __future__ import annotations

import json
import os
import stat
from pathlib import Path
from typing import Iterable

from .models import Profile


COLUMNS = (
    "id", "name", "host", "port", "username", "domain", "group_name",
    "notes", "password_encrypted", "fullscreen", "width", "height",
    "clipboard", "auto_reconnect", "file_clipboard", "shared_folder", "share_name",
)


def prepare_config_dir(path: Path) -> None:
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    current_mode = stat.S_IMODE(path.stat().st_mode)
    if current_mode != 0o700:
        path.chmod(0o700)


def profile_from_row(row: Iterable[object]) -> Profile:
    values = dict(zip(COLUMNS, row))
    return Profile(
        id=values["id"],
        name=values["name"],
        host=values["host"],
        port=values["port"],
        username=values["username"],
        domain=values["domain"],
        group=values["group_name"],
        notes=values["notes"],
        password=values["password_encrypted"],
        fullscreen=bool(values["fullscreen"]),
        width=values["width"],
        height=values["height"],
        clipboard=bool(values["clipboard"]),
        auto_reconnect=bool(values["auto_reconnect"]),
        file_clipboard=bool(values["file_clipboard"]),
        shared_folder=values["shared_folder"],
        share_name=values["share_name"],
    )


class Database:
    def __init__(self, path: Path):
        import sqlite3
        import stat

        prepare_config_dir(path.parent)
        self._connection = sqlite3.connect(path)
        self._connection.row_factory = sqlite3.Row
        path.chmod(0o600)
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._connection.execute("""
            CREATE TABLE IF NOT EXISTS profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                host TEXT NOT NULL,
                port INTEGER NOT NULL DEFAULT 3389,
                username TEXT NOT NULL DEFAULT '',
                domain TEXT NOT NULL DEFAULT '',
                group_name TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                password_encrypted BLOB NOT NULL DEFAULT X'',
                fullscreen INTEGER NOT NULL DEFAULT 0,
                width INTEGER NOT NULL DEFAULT 1280,
                height INTEGER NOT NULL DEFAULT 720,
                clipboard INTEGER NOT NULL DEFAULT 1,
                auto_reconnect INTEGER NOT NULL DEFAULT 1,
                file_clipboard INTEGER NOT NULL DEFAULT 1,
                shared_folder TEXT NOT NULL DEFAULT '',
                share_name TEXT NOT NULL DEFAULT 'RDP-Обмен'
            )
        """)
        existing = {row[1] for row in self._connection.execute("PRAGMA table_info(profiles)")}
        migrations = (
            ("file_clipboard", "INTEGER NOT NULL DEFAULT 1"),
            ("shared_folder", "TEXT NOT NULL DEFAULT ''"),
            ("share_name", "TEXT NOT NULL DEFAULT 'RDP-Обмен'"),
        )
        for column, definition in migrations:
            if column not in existing:
                self._connection.execute(f"ALTER TABLE profiles ADD COLUMN {column} {definition}")
        self._connection.commit()

    def list_profiles(self) -> list[Profile]:
        rows = self._connection.execute(
            f"SELECT {', '.join(COLUMNS)} FROM profiles ORDER BY group_name, name COLLATE NOCASE, id"
        )
        return [profile_from_row(row) for row in rows]

    def get_profile(self, profile_id: int) -> Profile | None:
        row = self._connection.execute(
            f"SELECT {', '.join(COLUMNS)} FROM profiles WHERE id = ?", (profile_id,)
        ).fetchone()
        return profile_from_row(row) if row else None

    def save_profile(self, profile: Profile, encrypted_password: bytes) -> Profile:
        p = profile.normalized()
        values = (
            p.name, p.host, p.port, p.username, p.domain, p.group, p.notes,
            encrypted_password, int(p.fullscreen), p.width, p.height,
            int(p.clipboard), int(p.auto_reconnect), int(p.file_clipboard),
            p.shared_folder, p.share_name,
        )
        if p.id is None:
            cursor = self._connection.execute("""
                INSERT INTO profiles (
                    name, host, port, username, domain, group_name, notes,
                    password_encrypted, fullscreen, width, height, clipboard, auto_reconnect,
                    file_clipboard, shared_folder, share_name
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, values)
            p.id = cursor.lastrowid
        else:
            cursor = self._connection.execute("""
                UPDATE profiles SET name=?, host=?, port=?, username=?, domain=?,
                    group_name=?, notes=?, password_encrypted=?, fullscreen=?, width=?,
                    height=?, clipboard=?, auto_reconnect=?, file_clipboard=?, shared_folder=?,
                    share_name=? WHERE id=?
            """, (*values, p.id))
            if cursor.rowcount != 1:
                raise KeyError(f"Профиль {p.id} не найден")
        self._connection.commit()
        return p

    def encrypted_password(self, profile_id: int) -> bytes:
        row = self._connection.execute(
            "SELECT password_encrypted FROM profiles WHERE id = ?", (profile_id,)
        ).fetchone()
        if row is None:
            raise KeyError(f"Профиль {profile_id} не найден")
        return row[0]

    def delete_profile(self, profile_id: int) -> None:
        self._connection.execute("DELETE FROM profiles WHERE id = ?", (profile_id,))
        self._connection.commit()

    def close(self) -> None:
        self._connection.close()


class Vault:
    def __init__(self, path: Path):
        self.path = path
        self._key: bytes | None = None
        self._salt: bytes | None = None

    @property
    def is_unlocked(self) -> bool:
        return self._key is not None

    @property
    def is_initialized(self) -> bool:
        return self.path.exists()

    def unlock(self, master_password: str) -> None:
        from cryptography.exceptions import InvalidTag
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

        if len(master_password) < 8:
            raise ValueError("Мастер-пароль должен содержать не менее 8 символов.")
        data = self._read_settings()
        if data is None:
            salt = os.urandom(16)
            key = Scrypt(salt=salt, length=32, n=2**15, r=8, p=1).derive(master_password.encode())
            nonce = os.urandom(12)
            verifier = nonce + AESGCM(key).encrypt(nonce, b"rdp-manager-v1", None)
            self._write_settings({"version": 1, "kdf": "scrypt", "salt": salt, "verifier": verifier})
        else:
            salt = data["salt"]
            key = Scrypt(salt=salt, length=32, n=2**15, r=8, p=1).derive(master_password.encode())
            try:
                verifier = data["verifier"]
                if AESGCM(key).decrypt(verifier[:12], verifier[12:], None) != b"rdp-manager-v1":
                    raise ValueError("Неверный мастер-пароль.")
            except InvalidTag as error:
                raise ValueError("Неверный мастер-пароль.") from error
        self._salt = salt
        self._key = key

    def lock(self) -> None:
        self._key = None
        self._salt = None

    def encrypt(self, value: str) -> bytes:
        if not value:
            return b""
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        nonce = os.urandom(12)
        return nonce + AESGCM(self._require_key()).encrypt(nonce, value.encode(), None)

    def decrypt(self, value: bytes) -> str:
        if not value:
            return ""
        from cryptography.exceptions import InvalidTag
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        try:
            return AESGCM(self._require_key()).decrypt(value[:12], value[12:], None).decode()
        except InvalidTag as error:
            raise ValueError("Не удалось расшифровать пароль. Проверьте мастер-пароль.") from error

    def _require_key(self) -> bytes:
        if self._key is None:
            raise RuntimeError("Хранилище заблокировано.")
        return self._key

    def _read_settings(self) -> dict | None:
        if not self.path.exists():
            return None
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if raw.get("version") != 1 or raw.get("kdf") != "scrypt":
                raise ValueError("Неподдерживаемая версия хранилища.")
            import base64
            return {"salt": base64.b64decode(raw["salt"], validate=True),
                    "verifier": base64.b64decode(raw["verifier"], validate=True)}
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise ValueError("Файл хранилища повреждён или имеет неверный формат.") from error

    def _write_settings(self, data: dict) -> None:
        import base64
        import tempfile

        prepare_config_dir(self.path.parent)
        serialized = {
            "version": data["version"], "kdf": data["kdf"],
            "salt": base64.b64encode(data["salt"]).decode(),
            "verifier": base64.b64encode(data["verifier"]).decode(),
        }
        fd, temp_name = tempfile.mkstemp(prefix=".vault-", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as file:
                os.fchmod(file.fileno(), 0o600)
                json.dump(serialized, file)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temp_name, self.path)
        finally:
            if os.path.exists(temp_name):
                os.unlink(temp_name)
