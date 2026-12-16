from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path

from .models import Profile


def certificate_path(profile: Profile) -> Path:
    """Путь, который FreeRDP использует для TOFU-сертификата сервера."""
    base = os.environ.get("XDG_CONFIG_HOME")
    config = Path(base) if base else Path.home() / ".config"
    return config / "freerdp" / "server" / f"{profile.host}_{profile.port}.pem"


def certificate_fingerprint(profile: Profile) -> str | None:
    """Возвращает SHA-256 сохранённого сертификата без изменения файлов."""
    path = certificate_path(profile)
    if not path.exists():
        return None
    import subprocess

    result = subprocess.run(        ["openssl", "x509", "-in", str(path), "-noout", "-fingerprint", "-sha256"],
        capture_output=True, text=True, timeout=5, check=False,
    )
    if result.returncode != 0:
        return None
    return result.stdout.strip().partition("=")[2] or None


def reset_certificate(profile: Profile) -> Path:
    """Сохраняет старый сертификат рядом и убирает его из доверенных."""
    path = certificate_path(profile)
    if not path.exists():
        raise FileNotFoundError("Для этого сервера ещё нет сохранённого сертификата.")
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = path.with_name(f"{path.name}.backup-{timestamp}")
    counter = 1
    while backup.exists():
        backup = path.with_name(f"{path.name}.backup-{timestamp}-{counter}")
        counter += 1
    path.rename(backup)
    return backup
