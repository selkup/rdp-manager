from __future__ import annotations

from dataclasses import replace
import os
from pathlib import Path

from PySide6.QtCore import QProcess, QProcessEnvironment, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QCloseEvent, QDesktopServices, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication, QDialog, QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QMainWindow, QMenu, QMessageBox, QPlainTextEdit, QPushButton, QSizePolicy,
    QSplitter, QStackedWidget, QStatusBar, QTabWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
    QWidget,
)

from .dialogs import ConnectDialog, ProfileDialog
from .certificates import certificate_fingerprint, reset_certificate
from .freerdp import build_command, find_freerdp
from .models import Profile, ValidationError
from .session_tab import SessionTab
from .storage import Database, Vault


def server_icon() -> QIcon:
    pixmap = QPixmap(48, 48)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#e5efff"))
    painter.drawRoundedRect(2, 2, 44, 44, 12, 12)
    painter.setBrush(QColor("#3978d4"))
    painter.drawRoundedRect(10, 12, 28, 17, 4, 4)
    painter.setBrush(QColor("#ffffff"))
    painter.drawRoundedRect(13, 15, 22, 11, 2, 2)
    painter.setBrush(QColor("#3978d4"))
    painter.drawRoundedRect(17, 32, 14, 3, 1, 1)
    painter.drawRoundedRect(13, 36, 22, 3, 1, 1)
    painter.end()
    return QIcon(pixmap)


class OutputDialog(QDialog):
    def __init__(self, title: str, text: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(700, 420)
        layout = QVBoxLayout(self)
        label = QLabel("Сообщение FreeRDP:")
        layout.addWidget(label)
        output = QPlainTextEdit(text)
        output.setReadOnly(True)
        output.setFont(QFont("monospace", 9))
        layout.addWidget(output)
        close = QPushButton("Закрыть")
        close.clicked.connect(self.accept)
        layout.addWidget(close, alignment=Qt.AlignRight)


class MainWindow(QMainWindow):
    def __init__(self, database: Database, vault: Vault):
        super().__init__()
        self.database = database
        self.vault = vault
        self.profiles: list[Profile] = []
        self.sessions: dict[int, QProcess] = {}
        self.session_tabs: dict[int, SessionTab] = {}
        self.setWindowTitle("RDP Shelf")
        self.setWindowIcon(server_icon())
        self.resize(1100, 700)
        self.setMinimumSize(900, 570)
        self._build_ui()
        self.refresh_profiles()

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(8, 6, 8, 4)
        root.setSpacing(5)

        header = QHBoxLayout()
        self.toggle_sidebar_button = QPushButton("Серверы")
        self.toggle_sidebar_button.setIcon(QIcon.fromTheme("view-list-tree"))
        self.toggle_sidebar_button.clicked.connect(self.toggle_sidebar)
        header.addWidget(self.toggle_sidebar_button)
        header.addStretch()
        self.lock_button = QPushButton()
        self.lock_button.setIcon(QIcon.fromTheme("system-lock-screen"))
        self.lock_button.setToolTip("Заблокировать хранилище")
        self.lock_button.clicked.connect(self.lock_requested)
        header.addWidget(self.lock_button)
        self.add_button = QPushButton("Новое")
        self.add_button.setObjectName("primaryButton")
        self.add_button.setIcon(QIcon.fromTheme("list-add"))
        self.add_button.clicked.connect(self.add_profile)
        header.addWidget(self.add_button)
        root.addLayout(header)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self.tab_changed)
        root.addWidget(self.tabs, 1)
        manager = QWidget()
        manager_layout = QVBoxLayout(manager)
        manager_layout.setContentsMargins(0, 4, 0, 0)
        splitter = QSplitter()
        splitter.setChildrenCollapsible(False)
        manager_layout.addWidget(splitter)
        self.tabs.addTab(manager, "Серверы")
        self.tabs.tabBar().setTabButton(0, self.tabs.tabBar().ButtonPosition.RightSide, None)

        left = QFrame()
        left.setObjectName("panel")
        left.setMinimumWidth(280)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(16, 16, 16, 16)
        left_layout.setSpacing(12)
        list_header = QHBoxLayout()
        list_title = QLabel("Подключения")
        list_title.setObjectName("sectionTitle")
        self.count_label = QLabel("0")
        self.count_label.setObjectName("muted")
        list_header.addWidget(list_title)
        list_header.addWidget(self.count_label)
        list_header.addStretch()
        left_layout.addLayout(list_header)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Поиск по имени, адресу или группе")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.addAction(QIcon.fromTheme("system-search"), QLineEdit.LeadingPosition)
        self.search_edit.textChanged.connect(self.populate_tree)
        left_layout.addWidget(self.search_edit)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setColumnCount(2)
        self.tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tree.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.tree.setIconSize(QPixmap(32, 32).size())
        self.tree.setIndentation(16)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.show_context_menu)
        self.tree.currentItemChanged.connect(self.selection_changed)
        self.tree.itemDoubleClicked.connect(lambda item, _: self.connect_selected() if self.item_profile_id(item) else None)
        left_layout.addWidget(self.tree, 1)
        self.sidebar = left
        splitter.addWidget(left)

        right = QFrame()
        right.setObjectName("panel")
        right.setMinimumWidth(390)
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        self.details_stack = QStackedWidget()
        right_layout.addWidget(self.details_stack)
        empty = QWidget()
        empty_layout = QVBoxLayout(empty)
        empty_layout.addStretch()
        empty_icon = QLabel()
        empty_icon.setPixmap(server_icon().pixmap(72, 72))
        empty_icon.setAlignment(Qt.AlignCenter)
        empty_layout.addWidget(empty_icon)
        empty_title = QLabel("Выберите подключение")
        empty_title.setObjectName("emptyTitle")
        empty_title.setAlignment(Qt.AlignCenter)
        empty_layout.addWidget(empty_title)
        empty_text = QLabel("или создайте новое, чтобы начать работу")
        empty_text.setObjectName("muted")
        empty_text.setAlignment(Qt.AlignCenter)
        empty_layout.addWidget(empty_text)
        empty_layout.addStretch()
        self.details_stack.addWidget(empty)

        details = QWidget()
        details_layout = QVBoxLayout(details)
        details_layout.setContentsMargins(30, 30, 30, 26)
        details_layout.setSpacing(18)
        name_row = QHBoxLayout()
        icon = QLabel()
        icon.setPixmap(server_icon().pixmap(52, 52))
        name_row.addWidget(icon)
        self.detail_name = QLabel()
        self.detail_name.setObjectName("detailTitle")
        self.detail_name.setWordWrap(True)
        name_row.addWidget(self.detail_name, 1)
        name_row.addStretch()
        details_layout.addLayout(name_row)
        self.detail_group = QLabel()
        self.detail_group.setObjectName("groupBadge")
        details_layout.addWidget(self.detail_group, alignment=Qt.AlignLeft)
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setObjectName("separator")
        details_layout.addWidget(line)
        self.detail_address = self._detail_field(details_layout, "АДРЕС СЕРВЕРА")
        self.detail_username = self._detail_field(details_layout, "УЧЁТНАЯ ЗАПИСЬ")
        self.detail_display = self._detail_field(details_layout, "РЕЖИМ ОТОБРАЖЕНИЯ")
        self.detail_password = self._detail_field(details_layout, "ПАРОЛЬ")
        certificate_row = QHBoxLayout()
        self.certificate_label = QLabel("Сертификат не сохранён")
        self.certificate_label.setObjectName("muted")
        self.certificate_label.setWordWrap(True)
        certificate_row.addWidget(self.certificate_label, 1)
        self.reset_certificate_button = QPushButton("Сбросить сертификат")
        self.reset_certificate_button.clicked.connect(self.reset_server_certificate)
        certificate_row.addWidget(self.reset_certificate_button)
        details_layout.addLayout(certificate_row)
        self.open_folder_button = QPushButton("Открыть общую папку")
        self.open_folder_button.setIcon(QIcon.fromTheme("folder-open"))
        self.open_folder_button.clicked.connect(self.open_shared_folder)
        details_layout.addWidget(self.open_folder_button)
        self.detail_notes = QLabel()
        self.detail_notes.setObjectName("notes")
        self.detail_notes.setWordWrap(True)
        self.detail_notes.setTextInteractionFlags(Qt.TextSelectableByMouse)
        details_layout.addWidget(self.detail_notes)
        details_layout.addStretch()
        self.connect_button = QPushButton("Подключиться")
        self.connect_button.setObjectName("connectButton")
        self.connect_button.setMinimumHeight(46)
        self.connect_button.setIcon(QIcon.fromTheme("network-connect"))
        self.connect_button.clicked.connect(self.connect_selected)
        details_layout.addWidget(self.connect_button)
        actions = QHBoxLayout()
        self.edit_button = QPushButton("Изменить")
        self.edit_button.clicked.connect(self.edit_profile)
        self.duplicate_button = QPushButton("Копировать")
        self.duplicate_button.clicked.connect(self.duplicate_profile)
        self.delete_button = QPushButton("Удалить")
        self.delete_button.setObjectName("dangerButton")
        self.delete_button.clicked.connect(self.delete_profile)
        actions.addWidget(self.edit_button)
        actions.addWidget(self.duplicate_button)
        actions.addWidget(self.delete_button)
        details_layout.addLayout(actions)
        self.details_stack.addWidget(details)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 4)
        splitter.setStretchFactor(1, 5)
        splitter.setSizes([450, 550])

        status = QStatusBar()
        status.setSizeGripEnabled(False)
        self.setStatusBar(status)
        self.statusBar().showMessage("Готов к работе")

    def toggle_sidebar(self) -> None:
        self.sidebar.setVisible(not self.sidebar.isVisible())

    def _detail_field(self, layout: QVBoxLayout, caption: str) -> QLabel:
        label = QLabel(caption)
        label.setObjectName("fieldCaption")
        value = QLabel("—")
        value.setObjectName("fieldValue")
        value.setTextInteractionFlags(Qt.TextSelectableByMouse)
        value.setWordWrap(True)
        layout.addWidget(label)
        layout.addWidget(value)
        return value

    def selected_profile(self) -> Profile | None:
        profile_id = self.item_profile_id(self.tree.currentItem())
        return next((p for p in self.profiles if p.id == profile_id), None)

    @staticmethod
    def item_profile_id(item: QTreeWidgetItem | None) -> int | None:
        return item.data(0, Qt.UserRole) if item else None

    def refresh_profiles(self, selected_id: int | None = None) -> None:
        if selected_id is None and (profile := self.selected_profile()):
            selected_id = profile.id
        self.profiles = self.database.list_profiles()
        self.count_label.setText(str(len(self.profiles)))
        self.populate_tree(selected_id)

    def populate_tree(self, selected_id: int | None = None) -> None:
        selected_id = selected_id or self.item_profile_id(self.tree.currentItem())
        query = self.search_edit.text().strip().casefold()
        self.tree.blockSignals(True)
        self.tree.clear()
        groups: dict[str, QTreeWidgetItem] = {}
        selected_item = None
        for profile in self.profiles:
            if query and query not in " ".join((profile.name, profile.host, profile.group)).casefold():
                continue
            group_name = profile.group or "Без группы"
            if group_name not in groups:
                group = QTreeWidgetItem([group_name])
                group.setData(0, Qt.UserRole, None)
                group.setFirstColumnSpanned(True)
                group.setForeground(0, QColor("#63738a"))
                font = group.font(0)
                font.setBold(True)
                group.setFont(0, font)
                self.tree.addTopLevelItem(group)
                groups[group_name] = group
            item = QTreeWidgetItem([profile.name, "●" if profile.id in self.sessions else ""])
            item.setData(0, Qt.UserRole, profile.id)
            item.setIcon(0, server_icon())
            item.setToolTip(0, profile.address)
            item.setForeground(1, QColor("#39a274"))
            groups[group_name].addChild(item)
            if profile.id == selected_id:
                selected_item = item
        self.tree.expandAll()
        if selected_item:
            self.tree.setCurrentItem(selected_item)
        elif self.tree.topLevelItemCount():
            first_group = self.tree.topLevelItem(0)
            if first_group.childCount():
                self.tree.setCurrentItem(first_group.child(0))
        self.tree.blockSignals(False)
        self.selection_changed(self.tree.currentItem(), None)

    def selection_changed(self, current, previous) -> None:
        profile = self.selected_profile()
        self.details_stack.setCurrentIndex(1 if profile else 0)
        if not profile:
            return
        self.detail_name.setText(profile.name)
        self.detail_group.setText(profile.group or "Без группы")
        self.detail_group.setVisible(bool(profile.group))
        self.detail_address.setText(profile.address)
        account = profile.username or "Запрашивать при подключении"
        if profile.domain:
            account = f"{profile.domain}\\{account}"
        self.detail_username.setText(account)
        self.detail_display.setText("Полный экран" if profile.fullscreen else f"Окно · {profile.width} × {profile.height}")
        self.detail_password.setText("Сохранён в зашифрованном виде" if profile.password else "Вводится при подключении")
        fingerprint = certificate_fingerprint(profile)
        self.certificate_label.setText(f"SHA-256: {fingerprint}" if fingerprint else "Сертификат не сохранён")
        self.reset_certificate_button.setEnabled(bool(fingerprint))
        self.open_folder_button.setVisible(bool(profile.shared_folder))
        self.open_folder_button.setToolTip(f"В Windows: \\\\tsclient\\{profile.share_name}")
        self.detail_notes.setText(profile.notes)
        self.detail_notes.setVisible(bool(profile.notes.strip()))
        if profile.id in self.sessions:
            self.connect_button.setText("Показать активный сеанс")
        else:
            self.connect_button.setText("Подключиться")

    def reset_server_certificate(self) -> None:
        profile = self.selected_profile()
        if not profile:
            return
        if profile.id in self.sessions:
            QMessageBox.information(self, "Активный сеанс", "Сначала отключитесь от сервера, затем сбросьте сертификат.")
            return
        fingerprint = certificate_fingerprint(profile) or "неизвестен"
        answer = QMessageBox.warning(
            self, "Сбросить сертификат",
            f"Сбросить доверенный сертификат для {profile.address}?\n\n"
            f"SHA-256: {fingerprint}\n\n"
            "Выполняйте это только при подтверждённой смене сертификата сервером. "
            "Старый файл будет сохранён как резервная копия. При следующем подключении "
            "будет сохранён новый сертификат.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        try:
            backup = reset_certificate(profile)
            self.selection_changed(self.tree.currentItem(), None)
            self.statusBar().showMessage(f"Сертификат сброшен. Резервная копия: {backup.name}", 10000)
        except OSError as error:
            QMessageBox.critical(self, "Не удалось сбросить сертификат", str(error))

    def open_shared_folder(self) -> None:
        profile = self.selected_profile()
        if profile and profile.shared_folder:
            QDesktopServices.openUrl(QUrl.fromLocalFile(profile.shared_folder))

    def add_profile(self) -> None:
        dialog = ProfileDialog(parent=self)
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            profile = dialog.profile()
            encrypted = self.vault.encrypt(profile.password)
            saved = self.database.save_profile(profile, encrypted)
            self.refresh_profiles(saved.id)
            self.statusBar().showMessage("Подключение сохранено", 5000)
        except (ValidationError, ValueError, RuntimeError, OSError) as error:
            QMessageBox.warning(self, "Не удалось сохранить", str(error))

    def edit_profile(self) -> None:
        original = self.selected_profile()
        if not original:
            return
        dialog = ProfileDialog(replace(original), self)
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            profile = dialog.profile()
            profile.id = original.id
            encrypted = self.vault.encrypt(profile.password)
            self.database.save_profile(profile, encrypted)
            self.refresh_profiles(original.id)
            self.statusBar().showMessage("Изменения сохранены", 5000)
        except (ValidationError, ValueError, RuntimeError, OSError) as error:
            QMessageBox.warning(self, "Не удалось сохранить", str(error))

    def duplicate_profile(self) -> None:
        original = self.selected_profile()
        if not original:
            return
        copy = replace(original, id=None, name=f"{original.name} — копия")
        dialog = ProfileDialog(copy, self)
        dialog.setWindowTitle("Копия подключения")
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            profile = dialog.profile()
            saved = self.database.save_profile(profile, self.vault.encrypt(profile.password))
            self.refresh_profiles(saved.id)
        except (ValidationError, ValueError, RuntimeError, OSError) as error:
            QMessageBox.warning(self, "Не удалось сохранить", str(error))

    def delete_profile(self) -> None:
        profile = self.selected_profile()
        if not profile:
            return
        if profile.id in self.sessions:
            QMessageBox.information(self, "Активный сеанс", "Сначала отключитесь от этого сервера на его вкладке.")
            return
        answer = QMessageBox.question(
            self, "Удалить подключение", f"Удалить «{profile.name}»?\nПароль и настройки будут удалены без возможности восстановления.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if answer == QMessageBox.Yes:
            self.database.delete_profile(profile.id)
            self.refresh_profiles()
            self.statusBar().showMessage("Подключение удалено", 5000)

    def connect_selected(self) -> None:
        profile = self.selected_profile()
        if not profile:
            return
        if profile.id in self.sessions:
            self.tabs.setCurrentWidget(self.session_tabs[profile.id])
            return
        try:
            find_freerdp()
            saved_password = self.vault.decrypt(self.database.encrypted_password(profile.id))
        except (FileNotFoundError, ValueError, RuntimeError, OSError) as error:
            QMessageBox.critical(self, "Не удалось подключиться", str(error))
            return
        if saved_password and profile.username:
            self.start_session(profile, saved_password)
            return
        dialog = ConnectDialog(profile, not bool(saved_password), self)
        if dialog.exec() != QDialog.Accepted:
            return
        profile = replace(profile, username=dialog.username.strip())
        password = dialog.password or saved_password
        self.start_session(profile, password)

    def start_session(self, profile: Profile, password: str, detached: bool = False) -> None:
        if detached:
            self._start_process(profile, password, None)
            return
        tab = self.session_tabs.get(profile.id)
        if tab is None:
            tab = SessionTab(profile)
            tab.disconnect_requested.connect(lambda: self.disconnect_session(profile.id))
            tab.detach_requested.connect(lambda: self.detach_session(profile.id))
            tab.resize_finished.connect(lambda: self.resize_session(profile.id))
            self.session_tabs[profile.id] = tab
            self.tabs.addTab(tab, profile.name)
        self.tabs.setCurrentWidget(tab)
        tab.show_connected()
        tab.enable_resize_tracking()
        self._start_process(profile, password, tab.native_window_id())

    def _start_process(self, profile: Profile, password: str, parent_window: int | None) -> None:
        embedded_size = None
        if parent_window is not None and (tab := self.session_tabs.get(profile.id)):
            embedded_size = (tab.native_host.width(), tab.native_host.height())
        try:
            command = build_command(profile, password, parent_window, embedded_size)
        except (ValidationError, FileNotFoundError) as error:
            if parent_window is not None:
                self._remove_session_tab(profile.id)
            QMessageBox.critical(self, "Не удалось подключиться", str(error))
            return
        process = QProcess(self)
        process.setProgram(command[0])
        process.setArguments(command[1:])
        process.setProcessChannelMode(QProcess.SeparateChannels)
        environment = QProcessEnvironment.systemEnvironment()
        environment.insert("QT_QPA_PLATFORM", "xcb")
        environment.insert("HOME", os.environ.get("HOME", str(Path.home())))
        process.setProcessEnvironment(environment)
        process.setProperty("profileName", profile.name)
        process.setProperty("output", "")
        process.setProperty("sessionId", profile.id)
        process.started.connect(lambda: self._session_started(process, password))
        process.readyReadStandardError.connect(lambda: self._read_output(process))
        process.errorOccurred.connect(lambda error: self._session_error(process, error))
        process.finished.connect(lambda code, status: self._session_finished(process, profile.id, code))
        self.sessions[profile.id] = process
        self.connect_button.setEnabled(False)
        self.statusBar().showMessage(f"Подключение к {profile.name}…")
        process.start()

    def disconnect_session(self, profile_id: int) -> None:
        process = self.sessions.pop(profile_id, None)
        self._remove_session_tab(profile_id)
        if process:
            process.setProperty("userClosing", True)
            process.blockSignals(True)
            if process.state() != QProcess.NotRunning:
                process.terminate()
                self.statusBar().showMessage("Завершение RDP-сеанса…", 5000)
            process.deleteLater()

    def resize_session(self, profile_id: int) -> None:
        process = self.sessions.get(profile_id)
        tab = self.session_tabs.get(profile_id)
        if not process or not tab or process.state() == QProcess.NotRunning:
            return
        # Маленькая вкладка сама по себе не должна запускать цепочку
        # переподключений: увеличьте окно менеджера для удобного размера RDP.
        if tab.native_host.width() < 640 or tab.native_host.height() < 480:
            return
        if process.property("resizing"):
            return
        profile = tab.profile
        try:
            password = self.vault.decrypt(self.database.encrypted_password(profile_id))
        except (ValueError, RuntimeError, OSError) as error:
            self.statusBar().showMessage(str(error), 7000)
            return
        process.setProperty("resizing", True)
        process.setProperty("relaunch", (profile, password, False))
        process.terminate()
        self.statusBar().showMessage("Подстройка разрешения под новый размер окна…")

    def tab_changed(self, index: int) -> None:
        tab = self.tabs.widget(index)
        if isinstance(tab, SessionTab):
            tab.show_connected()

    def close_tab(self, index: int) -> None:
        tab = self.tabs.widget(index)
        profile_id = next((key for key, value in self.session_tabs.items() if value is tab), None)
        if profile_id is not None:
            self.disconnect_session(profile_id)

    def detach_session(self, profile_id: int) -> None:
        profile = next((p for p in self.profiles if p.id == profile_id), None)
        process = self.sessions.get(profile_id)
        if not profile or not process:
            return
        try:
            password = self.vault.decrypt(self.database.encrypted_password(profile_id))
        except (ValueError, RuntimeError, OSError) as error:
            QMessageBox.warning(self, "Не удалось открыть отдельно", str(error))
            return
        if not password or not profile.username:
            dialog = ConnectDialog(profile, not bool(password), self)
            if dialog.exec() != QDialog.Accepted:
                return
            profile = replace(profile, username=dialog.username.strip())
            password = dialog.password or password
        process.setProperty("relaunch", (profile, password, True))
        process.terminate()
        self.statusBar().showMessage("Переподключение в отдельном окне…")

    def _session_started(self, process: QProcess, password: str) -> None:
        if password:
            process.write(password.encode("utf-8") + b"\n")
        process.closeWriteChannel()

    def _read_output(self, process: QProcess) -> None:
        import shiboken6
        if not shiboken6.isValid(process):
            return
        text = bytes(process.readAllStandardError()).decode("utf-8", errors="replace")
        process.setProperty("output", (process.property("output") + text)[-20000:])

    def _session_error(self, process: QProcess, error: QProcess.ProcessError) -> None:
        if error == QProcess.FailedToStart:
            QMessageBox.critical(self, "Ошибка запуска", process.errorString())

    def _session_finished(self, process: QProcess, profile_id: int, code: int) -> None:
        import shiboken6
        if not shiboken6.isValid(process):
            return
        self._read_output(process)
        name = process.property("profileName")
        output = process.property("output") or process.errorString()
        relaunch = process.property("relaunch")
        user_closing = process.property("userClosing")
        self.sessions.pop(profile_id, None)
        process.blockSignals(True)
        if not relaunch:
            self._remove_session_tab(profile_id)
        process.deleteLater()
        self.connect_button.setEnabled(True)
        self.selection_changed(self.tree.currentItem(), None)
        if relaunch:
            profile, password, detached = relaunch
            self.start_session(profile, password, detached=detached)
        elif user_closing:
            self.statusBar().showMessage(f"Сеанс {name} завершён", 5000)
        elif code != 0:
            OutputDialog(f"Не удалось подключиться — {name}", output, self).exec()
            self.statusBar().showMessage("Подключение не выполнено", 7000)
        else:
            self.statusBar().showMessage(f"Сеанс {name} завершён", 7000)

    def _remove_session_tab(self, profile_id: int) -> None:
        tab = self.session_tabs.pop(profile_id, None)
        if tab:
            tab._closing_confirmed = True
            self.tabs.removeTab(self.tabs.indexOf(tab))
            tab.deleteLater()
        self.selection_changed(self.tree.currentItem(), None)

    def show_context_menu(self, position) -> None:
        if not self.selected_profile():
            return
        menu = QMenu(self)
        menu.addAction("Подключиться", self.connect_selected)
        menu.addSeparator()
        menu.addAction("Изменить", self.edit_profile)
        menu.addAction("Создать копию", self.duplicate_profile)
        menu.addSeparator()
        menu.addAction("Удалить", self.delete_profile)
        menu.exec(self.tree.viewport().mapToGlobal(position))

    def lock_requested(self) -> None:
        self.vault.lock()
        self.lock_button.setEnabled(False)
        self.statusBar().showMessage("Хранилище заблокировано. Перезапустите приложение, чтобы разблокировать его.")

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.sessions:
            answer = QMessageBox.question(
                self, "Активные сеансы", "При выходе из менеджера открытые RDP-сеансы будут закрыты. Выйти?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                event.ignore()
                return
        self.vault.lock()
        for process in list(self.sessions.values()):
            process.blockSignals(True)
            if process.state() != QProcess.NotRunning:
                process.terminate()
        for process in list(self.sessions.values()):
            if process.state() != QProcess.NotRunning and not process.waitForFinished(3000):
                process.kill()
                process.waitForFinished(1000)
        self.sessions.clear()
        self.database.close()
        event.accept()
