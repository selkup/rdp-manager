from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QStackedLayout,
    QVBoxLayout, QWidget,
)

from .models import Profile


class SessionTab(QWidget):
    disconnect_requested = Signal()
    detach_requested = Signal()
    resize_finished = Signal()

    def __init__(self, profile: Profile, parent=None):
        super().__init__(parent)
        self.profile = profile
        self.container: QWidget | None = None
        self.detached = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        toolbar = QFrame()
        toolbar.setObjectName("sessionToolbar")
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(8, 3, 8, 3)
        toolbar_layout.setSpacing(6)
        title = QLabel(profile.name)
        title.setObjectName("sessionTitle")
        toolbar_layout.addWidget(title)
        address = QLabel(profile.address)
        address.setObjectName("muted")
        toolbar_layout.addWidget(address)
        toolbar_layout.addStretch()
        self.detach_button = QPushButton("Отдельно")
        self.detach_button.setToolTip("Отключиться здесь и переподключиться в отдельном окне")
        self.detach_button.clicked.connect(self.detach_requested)
        toolbar_layout.addWidget(self.detach_button)
        disconnect = QPushButton("Отключиться")
        disconnect.setObjectName("dangerButton")
        disconnect.clicked.connect(self.disconnect_requested)
        toolbar_layout.addWidget(disconnect)
        layout.addWidget(toolbar)

        self.embed_stack = QStackedLayout()
        layout.addLayout(self.embed_stack, 1)
        self.status = QLabel("Подключение к серверу…")
        self.status.setAlignment(Qt.AlignCenter)
        self.status.setObjectName("sessionPlaceholder")
        self.embed_stack.addWidget(self.status)
        self.native_host = QWidget()
        self.native_host.setObjectName("rdpNativeHost")
        self.native_host.setAttribute(Qt.WA_NativeWindow)
        self.native_host.setAttribute(Qt.WA_PaintOnScreen)
        self.native_host.setAutoFillBackground(False)
        self.native_host.setStyleSheet("background: #111820;")
        self.native_host.setUpdatesEnabled(False)
        self.embed_stack.addWidget(self.native_host)
        # Предупреждение показываем до закрытия, а не внутри обработчика closeEvent.
        self._closing_confirmed = False
        self.native_host.show()
        self.embed_stack.setCurrentWidget(self.native_host)
        self._last_size = self.native_host.size()
        self._resize_enabled = False
        self._resize_timer = QTimer(self)
        self._resize_timer.setSingleShot(True)
        self._resize_timer.setInterval(900)
        self._resize_timer.timeout.connect(self._notify_resize)

    def native_window_id(self) -> int:
        return int(self.native_host.winId())

    def show_connected(self) -> None:
        self.embed_stack.setCurrentWidget(self.native_host)

    def show_error(self, message: str) -> None:
        self.status.setText(message)
        self.embed_stack.setCurrentWidget(self.status)

    def closeEvent(self, event) -> None:
        self._resize_timer.stop()
        if not self._closing_confirmed:
            event.ignore()
            return
        super().closeEvent(event)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._resize_enabled and self.native_host.size() != self._last_size:
            self._resize_timer.start()

    def _notify_resize(self) -> None:
        size = self.native_host.size()
        if self._resize_enabled and size.width() >= 640 and size.height() >= 480 and size != self._last_size:
            self._last_size = size
            self.resize_finished.emit()

    def enable_resize_tracking(self) -> None:
        self._last_size = self.native_host.size()
        self._resize_enabled = True
