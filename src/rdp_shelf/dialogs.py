from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QFrame,
    QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
    QPushButton, QSpinBox, QStackedWidget, QVBoxLayout, QWidget,
)

from .models import Profile


class ProfileDialog(QDialog):
    def __init__(self, profile: Profile | None = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Новое подключение" if profile is None else "Изменить подключение")
        self.setMinimumWidth(540)
        self._original_password = profile.password if profile else ""
        source = profile or Profile()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 24, 26, 22)
        layout.setSpacing(18)

        title = QLabel("Параметры подключения")
        title.setObjectName("dialogTitle")
        layout.addWidget(title)

        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(12)
        self.name_edit = QLineEdit(source.name)
        self.name_edit.setPlaceholderText("Например, Рабочий сервер")
        self.group_edit = QLineEdit(source.group)
        self.group_edit.setPlaceholderText("Необязательно")
        self.host_edit = QLineEdit(source.host)
        self.host_edit.setPlaceholderText("server.example.com или IP-адрес")
        self.port_edit = QSpinBox()
        self.port_edit.setRange(1, 65535)
        self.port_edit.setValue(source.port)
        self.username_edit = QLineEdit(source.username)
        self.username_edit.setPlaceholderText("Пользователь")
        self.domain_edit = QLineEdit(source.domain)
        self.domain_edit.setPlaceholderText("Необязательно")
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.Password)
        self.password_edit.setPlaceholderText("Можно вводить при каждом подключении")
        if source.id is not None and source.password:
            self.password_edit.setPlaceholderText("Сохранённый пароль — оставьте пустым, чтобы не менять")
        fields = (
            ("Название", self.name_edit), ("Группа", self.group_edit),
            ("Сервер", self.host_edit), ("Порт", self.port_edit),
            ("Пользователь", self.username_edit), ("Домен", self.domain_edit),
        )
        for row, (label, widget) in enumerate(fields):
            grid.addWidget(QLabel(label), row, 0)
            grid.addWidget(widget, row, 1)
        grid.addWidget(QLabel("Пароль"), len(fields), 0)
        grid.addWidget(self.password_edit, len(fields), 1)
        grid.setColumnStretch(1, 1)
        layout.addLayout(grid)

        display_group = QGroupBox("Экран и соединение")
        display_layout = QVBoxLayout(display_group)
        self.fullscreen_check = QCheckBox("Открывать на весь экран")
        self.fullscreen_check.setChecked(source.fullscreen)
        display_layout.addWidget(self.fullscreen_check)
        size_layout = QHBoxLayout()
        size_layout.addWidget(QLabel("Размер окна"))
        self.width_spin = QSpinBox()
        self.width_spin.setRange(640, 7680)
        self.width_spin.setValue(source.width)
        self.width_spin.setSuffix(" px")
        self.height_spin = QSpinBox()
        self.height_spin.setRange(480, 4320)
        self.height_spin.setValue(source.height)
        self.height_spin.setSuffix(" px")
        size_layout.addWidget(self.width_spin)
        size_layout.addWidget(QLabel("×"))
        size_layout.addWidget(self.height_spin)
        size_layout.addStretch()
        display_layout.addLayout(size_layout)
        self.clipboard_check = QCheckBox("Общий буфер обмена")
        self.clipboard_check.setChecked(source.clipboard)
        self.reconnect_check = QCheckBox("Автоматически переподключаться")
        self.reconnect_check.setChecked(source.auto_reconnect)
        display_layout.addWidget(self.clipboard_check)
        self.file_clipboard_check = QCheckBox("Копирование файлов через буфер обмена")
        self.file_clipboard_check.setChecked(source.file_clipboard)
        self.file_clipboard_check.setEnabled(source.clipboard)
        self.clipboard_check.toggled.connect(self.file_clipboard_check.setEnabled)
        display_layout.addWidget(self.file_clipboard_check)
        display_layout.addWidget(self.reconnect_check)
        layout.addWidget(display_group)
        self.fullscreen_check.toggled.connect(self.width_spin.setDisabled)
        self.fullscreen_check.toggled.connect(self.height_spin.setDisabled)
        self.width_spin.setDisabled(source.fullscreen)
        self.height_spin.setDisabled(source.fullscreen)

        files_group = QGroupBox("Обмен файлами")
        files_layout = QVBoxLayout(files_group)
        folder_row = QHBoxLayout()
        self.folder_edit = QLineEdit(source.shared_folder)
        self.folder_edit.setPlaceholderText("Локальная папка (необязательно)")
        browse_button = QPushButton("Выбрать…")
        browse_button.clicked.connect(self.choose_folder)
        clear_button = QPushButton("Очистить")
        clear_button.clicked.connect(self.folder_edit.clear)
        folder_row.addWidget(self.folder_edit, 1)
        folder_row.addWidget(browse_button)
        folder_row.addWidget(clear_button)
        files_layout.addLayout(folder_row)
        share_row = QHBoxLayout()
        share_row.addWidget(QLabel("Имя в Windows"))
        self.share_name_edit = QLineEdit(source.share_name)
        self.share_name_edit.setPlaceholderText("RDP-Обмен")
        share_row.addWidget(self.share_name_edit, 1)
        files_layout.addLayout(share_row)
        folder_hint = QLabel("На сервере откройте: \\\\tsclient\\имя-папки")
        folder_hint.setObjectName("muted")
        files_layout.addWidget(folder_hint)
        layout.addWidget(files_group)

        layout.addWidget(QLabel("Заметки"))
        self.notes_edit = QPlainTextEdit(source.notes)
        self.notes_edit.setPlaceholderText("Необязательно. Не храните здесь пароли.")
        self.notes_edit.setMaximumHeight(80)
        layout.addWidget(self.notes_edit)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Сохранить")
        buttons.button(QDialogButtonBox.Cancel).setText("Отмена")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def profile(self) -> Profile:
        password = self.password_edit.text() or self._original_password
        return Profile(
            name=self.name_edit.text(), host=self.host_edit.text(), port=self.port_edit.value(),
            username=self.username_edit.text(), domain=self.domain_edit.text(),
            group=self.group_edit.text(), notes=self.notes_edit.toPlainText(),
            password=password, fullscreen=self.fullscreen_check.isChecked(),
            width=self.width_spin.value(), height=self.height_spin.value(),
            clipboard=self.clipboard_check.isChecked(),
            auto_reconnect=self.reconnect_check.isChecked(),
            file_clipboard=self.file_clipboard_check.isChecked(),
            shared_folder=self.folder_edit.text(),
            share_name=self.share_name_edit.text(),
        ).normalized()

    def choose_folder(self) -> None:
        from pathlib import Path
        directory = QFileDialog.getExistingDirectory(
            self, "Выберите папку для обмена", self.folder_edit.text() or str(Path.home())
        )
        if directory:
            self.folder_edit.setText(directory)


class ConnectDialog(QDialog):
    def __init__(self, profile: Profile, ask_password: bool, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Подключение — {profile.name}")
        self.setMinimumWidth(400)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 24, 26, 22)
        layout.setSpacing(16)
        layout.addWidget(QLabel(f"Сервер: {profile.address}"))
        form = QFormLayout()
        self.username_edit = QLineEdit(profile.username)
        self.username_edit.setReadOnly(bool(profile.username) and not ask_password)
        form.addRow("Пользователь", self.username_edit)
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.Password)
        self.password_edit.setPlaceholderText("Оставьте пустым для входа Windows")
        form.addRow("Пароль", self.password_edit)
        layout.addLayout(form)
        if ask_password:
            self.password_edit.setFocus()
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Подключить")
        buttons.button(QDialogButtonBox.Cancel).setText("Отмена")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.password_edit.returnPressed.connect(self.accept)

    @property
    def username(self) -> str:
        return self.username_edit.text()

    @property
    def password(self) -> str:
        return self.password_edit.text()
