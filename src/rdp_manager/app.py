from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import QLockFile, Qt
from PySide6.QtGui import QPalette, QColor
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from .main_window import MainWindow
from .storage import Database, Vault


STYLE = """
QWidget { color: #26364a; font-size: 13px; }
QMainWindow, QDialog { background: #f5f7fb; }
#appTitle { font-size: 26px; font-weight: 700; color: #172d47; }
#dialogTitle { font-size: 20px; font-weight: 650; color: #172d47; }
#sectionTitle { font-size: 16px; font-weight: 650; }
#detailTitle { font-size: 23px; font-weight: 650; color: #172d47; }
#emptyTitle { font-size: 19px; font-weight: 600; margin-top: 10px; }
#muted { color: #718197; }
#panel { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 12px; }
#separator { color: #e7ecf2; max-height: 1px; }
QLineEdit, QPlainTextEdit, QSpinBox, QComboBox {
    background: #ffffff; border: 1px solid #d7e0eb; border-radius: 7px;
    padding: 8px 10px; selection-background-color: #3978d4;
}
QLineEdit { min-height: 20px; }
QLineEdit:focus, QPlainTextEdit:focus, QSpinBox:focus { border: 1px solid #548de0; }
QLineEdit:disabled, QSpinBox:disabled { background: #f0f3f7; color: #9aa6b4; }
QPushButton {
    background: #ffffff; border: 1px solid #d5dfeb; border-radius: 7px;
    padding: 5px 10px; min-height: 16px;
}
QPushButton:hover { background: #f0f5fc; border-color: #b7cbe3; }
QPushButton:pressed { background: #e5edf8; }
QPushButton:disabled { color: #a4afbc; background: #eef1f5; }
#primaryButton, #connectButton {
    background: #3978d4; color: #ffffff; border: none; font-weight: 600;
}
#primaryButton:hover, #connectButton:hover { background: #2f6bc1; }
#primaryButton:pressed, #connectButton:pressed { background: #285fae; }
#dangerButton { color: #c24650; }
#dangerButton:hover { background: #fff1f2; border-color: #efc5ca; }
QTreeWidget { background: transparent; border: none; outline: none; padding: 2px; }
QTreeWidget::item { min-height: 40px; border-radius: 6px; padding: 4px; }
QTreeWidget::item:hover { background: #f0f5fc; }
QTreeWidget::item:selected { background: #e5effd; color: #205b9e; }
QTreeWidget::branch { background: transparent; }
#fieldCaption { color: #8492a5; font-size: 11px; font-weight: 650; margin-top: 5px; }
#fieldValue { color: #26364a; font-size: 14px; }
#groupBadge { background: #eef4fd; color: #4274b6; border-radius: 6px; padding: 5px 9px; }
#sessionToolbar { background: #f8fafd; border-bottom: 1px solid #e0e7ef; }
#sessionTitle { font-weight: 650; color: #172d47; }
#sessionPlaceholder { background: #eef2f7; color: #60738a; font-size: 16px; }
QWidget#rdpNativeHost { background: transparent; border: none; }
#notes { color: #63738a; background: #f7f9fc; border-radius: 7px; padding: 10px; }
QGroupBox { border: 1px solid #e0e7ef; border-radius: 8px; margin-top: 10px; padding: 14px 10px 8px; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; color: #526780; }
QStatusBar { background: transparent; color: #748499; }
QMenu { background: #ffffff; border: 1px solid #dce4ed; padding: 5px; }
QMenu::item { padding: 8px 24px; border-radius: 4px; }
QMenu::item:selected { background: #eaf2fd; }
QScrollBar:vertical { background: transparent; width: 10px; }
QScrollBar::handle:vertical { background: #cbd6e3; border-radius: 5px; min-height: 25px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QToolTip { background: #ffffff; color: #26364a; border: 1px solid #d7e0eb; padding: 5px; }
QTabWidget::pane { border: 1px solid #c9d4e2; border-radius: 5px; background: #ffffff; }
QTabBar::tab { background: #cbd5e1; color: #34475e; padding: 4px 10px; min-height: 20px; margin-right: 2px; border: 1px solid #b7c4d3; border-bottom: none; border-top-left-radius: 5px; border-top-right-radius: 5px; }
QTabBar::tab:selected { background: #ffffff; color: #205b9e; border-color: #aebdcf; font-weight: 600; }
QTabBar::tab:hover:!selected { background: #b9c7d8; color: #20364e; }
"""


def config_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME")
    return (Path(base) if base else Path.home() / ".config") / "rdp-manager"


def main() -> int:
    # AppImage-окружение CatCode не должно влиять на системный Python/Qt.
    for variable in ("PYTHONHOME", "PYTHONPATH", "QT_PLUGIN_PATH", "LD_LIBRARY_PATH"):
        os.environ.pop(variable, None)
    # Qt и FreeRDP должны использовать один X11-дисплей для /parent-window.
    if os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland" and os.environ.get("DISPLAY"):
        os.environ["QT_QPA_PLATFORM"] = "xcb"
        os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "0"
        os.environ["QT_SCALE_FACTOR"] = "1"
        os.environ.pop("QT_SCREEN_SCALE_FACTORS", None)
    app = QApplication(sys.argv)
    app.setApplicationName("Менеджер RDP")
    app.setOrganizationName("RDP Manager")
    app.setStyle("Fusion")
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor("#f5f7fb"))
    palette.setColor(QPalette.WindowText, QColor("#26364a"))
    palette.setColor(QPalette.Base, QColor("#ffffff"))
    palette.setColor(QPalette.Text, QColor("#26364a"))
    palette.setColor(QPalette.Button, QColor("#ffffff"))
    palette.setColor(QPalette.ButtonText, QColor("#26364a"))
    palette.setColor(QPalette.Highlight, QColor("#3978d4"))
    palette.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    app.setPalette(palette)
    app.setStyleSheet(STYLE)

    lock = QLockFile(str(config_dir() / "app.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        QMessageBox.information(None, "Менеджер RDP", "Приложение уже запущено.")
        return 0
    from .unlock import UnlockDialog

    directory = config_dir()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    vault = Vault(directory / "vault.json")
    dialog = UnlockDialog(vault.is_initialized)
    if dialog.exec() != QDialog.Accepted:
        return 0
    try:
        vault.unlock(dialog.password)
        database = Database(directory / "profiles.sqlite3")
    except (ValueError, RuntimeError, OSError) as error:
        QMessageBox.critical(None, "Ошибка хранилища", str(error))
        return 1
    window = MainWindow(database, vault)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
