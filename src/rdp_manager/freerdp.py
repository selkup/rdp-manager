from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass

from .models import Profile


def find_freerdp() -> str:
    executable = shutil.which("xfreerdp3") or shutil.which("xfreerdp")
    if not executable:
        raise FileNotFoundError("Не найден xfreerdp3. Установите пакет freerdp.")
    return executable


def build_command(profile: Profile, password: str = "", parent_window: int | None = None,
                  embedded_size: tuple[int, int] | None = None) -> list[str]:
    """Формирует команду без пароля: секрет передаётся отдельно через stdin."""
    p = profile.normalized()
    command = [find_freerdp(), f"/v:{p.address}", "/cert:tofu", f"/title:{p.name}"]
    if parent_window is not None:
        command.append(f"/parent-window:{parent_window}")
    if p.username:
        command.append(f"/u:{p.username}")
    if p.domain:
        command.append(f"/d:{p.domain}")
    if parent_window is not None:
        width, height = embedded_size or (p.width, p.height)
        command.append(f"/size:{max(640, width)}x{max(480, height)}")
    elif p.fullscreen:
        command.append("/f")
    else:
        command.extend((f"/size:{p.width}x{p.height}", "+dynamic-resolution"))
    command.append("+clipboard" if p.clipboard else "-clipboard")
    if p.clipboard and p.file_clipboard:
        command.append("/clipboard:direction-to:all,files-to:all")
    if p.shared_folder:
        command.append(f"/drive:{p.share_name},{p.shared_folder}")
    if p.auto_reconnect:
        command.extend(("+auto-reconnect", "/auto-reconnect-max-retries:10"))
    if password:
        command.append("/from-stdin:force")
    return command


@dataclass
class Session:
    profile_id: int
    process: subprocess.Popen

    @property
    def running(self) -> bool:
        return self.process.poll() is None
