from __future__ import annotations

from dataclasses import dataclass
import ipaddress


class ValidationError(ValueError):
    """Ошибка в данных профиля, которую можно показать пользователю."""


@dataclass(slots=True)
class Profile:
    id: int | None = None
    name: str = ""
    host: str = ""
    port: int = 3389
    username: str = ""
    domain: str = ""
    group: str = ""
    notes: str = ""
    password: str = ""
    fullscreen: bool = False
    width: int = 1280
    height: int = 720
    clipboard: bool = True
    auto_reconnect: bool = True
    file_clipboard: bool = True
    shared_folder: str = ""
    share_name: str = "RDP-Обмен"

    def normalized(self) -> "Profile":
        """Возвращает независимую, проверенную копию профиля."""
        name = self.name.strip()
        host = self.host.strip()
        if not name:
            raise ValidationError("Укажите название подключения.")
        if not host:
            raise ValidationError("Укажите адрес сервера.")
        if any(char.isspace() for char in host) or any(char in host for char in "/\\"):
            raise ValidationError("Адрес сервера содержит недопустимые символы.")
        try:
            ipaddress.IPv6Address(host)
        except ValueError:
            if ":" in host:
                raise ValidationError("Порт указывается отдельно, а IPv6 — без скобок.")
        if not 1 <= self.port <= 65535:
            raise ValidationError("Порт должен быть от 1 до 65535.")
        if self.fullscreen:
            width, height = 1920, 1080
        else:
            width, height = self.width, self.height
            if not 640 <= width <= 7680 or not 480 <= height <= 4320:
                raise ValidationError("Размер окна: ширина 640–7680, высота 480–4320.")
        if any(char in self.username for char in "\r\n") or any(char in self.domain for char in "\r\n"):
            raise ValidationError("Имя пользователя и домен не должны содержать перевод строки.")
        from pathlib import Path
        shared_folder = self.shared_folder.strip()
        share_name = self.share_name.strip()
        if shared_folder:
            folder = Path(shared_folder).expanduser()
            if not folder.is_dir():
                raise ValidationError("Выбранная общая папка не существует.")
            shared_folder = str(folder.resolve())
        if shared_folder and not share_name:
            raise ValidationError("Укажите имя общей папки для Windows.")
        if any(char in share_name for char in '\r\n/\\:*?"<>|'):
            raise ValidationError("Имя общей папки содержит недопустимые символы.")

        return Profile(
            id=self.id,
            name=name,
            host=host,
            port=self.port,
            username=self.username.strip(),
            domain=self.domain.strip(),
            group=self.group.strip(),
            notes=self.notes,
            password=self.password,
            fullscreen=self.fullscreen,
            width=width,
            height=height,
            clipboard=self.clipboard,
            auto_reconnect=self.auto_reconnect,
            file_clipboard=self.file_clipboard,
            shared_folder=shared_folder,
            share_name=share_name or "RDP-Обмен",
        )

    @property
    def address(self) -> str:
        if ":" in self.host:
            return f"[{self.host}]:{self.port}"
        return f"{self.host}:{self.port}"
