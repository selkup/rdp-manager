from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QLineEdit, QVBoxLayout


class UnlockDialog(QDialog):
    def __init__(self, initialized: bool):
        super().__init__()
        self.setWindowTitle("Менеджер RDP — мастер-пароль")
        self.setFixedWidth(430)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 26)
        layout.setSpacing(16)
        icon = QLabel()
        icon.setPixmap(QIcon.fromTheme("dialog-password").pixmap(48, 48))
        icon.setAlignment(Qt.AlignCenter)
        layout.addWidget(icon)
        title = QLabel("Разблокируйте хранилище" if initialized else "Защитите свои подключения")
        title.setObjectName("dialogTitle")
        title.setAlignment(Qt.AlignCenter)
        title.setWordWrap(True)
        layout.addWidget(title)
        text = QLabel(
            "Введите мастер-пароль. Он не сохраняется и нужен для расшифровки паролей серверов."
            if initialized else
            "Придумайте мастер-пароль (не менее 8 символов). Без него восстановить сохранённые пароли будет невозможно."
        )
        text.setWordWrap(True)
        text.setObjectName("muted")
        layout.addWidget(text)
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.Password)
        self.password_edit.setPlaceholderText("Мастер-пароль")
        self.password_edit.setMinimumHeight(38)
        layout.addWidget(self.password_edit)
        self.confirm_edit = QLineEdit()
        self.confirm_edit.setEchoMode(QLineEdit.Password)
        self.confirm_edit.setPlaceholderText("Повторите мастер-пароль")
        self.confirm_edit.setMinimumHeight(38)
        self.confirm_edit.setVisible(not initialized)
        layout.addWidget(self.confirm_edit)
        self.error_label = QLabel()
        self.error_label.setStyleSheet("color: #bf3e4b;")
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        layout.addWidget(self.error_label)
        self.confirm_edit.returnPressed.connect(self._accept)
        self.password_edit.returnPressed.connect(self._accept)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Разблокировать" if initialized else "Создать хранилище")
        buttons.button(QDialogButtonBox.Cancel).setText("Отмена")
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _accept(self) -> None:
        if len(self.password_edit.text()) < 8:
            self.error_label.setText("Мастер-пароль должен содержать не менее 8 символов.")
            self.error_label.show()
            return
        if self.confirm_edit.isVisible() and self.password_edit.text() != self.confirm_edit.text():
            self.error_label.setText("Пароли не совпадают.")
            self.error_label.show()
            return
        self.accept()

    @property
    def password(self) -> str:
        return self.password_edit.text()
