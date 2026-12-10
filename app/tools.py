
import sys

from PySide6.QtCore import QObject, QFile, QIODevice, QEvent
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import QWidget, QApplication
from shiboken6 import isValid

from typing import Callable

app: QApplication | None = None

def load_form(form_name: str) -> QWidget:
    file: QFile = QFile(f"app/forms/{form_name}.ui")
    if not file.open(QIODevice.OpenModeFlag.ReadOnly):
        raise Exception(f"Failed to open form '{form_name}': {file.errorString()}")
    loader: QUiLoader = QUiLoader()
    form: QWidget = loader.load(file)
    file.close()
    if not form:
        raise Exception(f"Failed to load form '{form_name}: {loader.errorString()}")
    return form

def begin_app_load():
    global app
    app = QApplication(sys.argv)
    return app

def run_app():
    global app
    if app:
        sys.exit(app.exec())

class CloseEventFilter(QObject):
    def __init__(self, callback: Callable, parent: QObject | None = None):
        super().__init__(parent=parent)
        self.callback: Callable = callback

    def eventFilter(self, watched: QObject, event: QEvent):
        if not isValid(watched):
            return True
        
        if event.type() == QEvent.Type.Close:
            if self.callback():
                event.ignore()
                return True
            else:
                event.accept()
                return False
            
        return super().eventFilter(watched, event)