
from PySide6.QtWidgets import QMainWindow
from PySide6.QtGui import QIcon, QPalette, QColor

from . import tools

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from ..main import MainController

class SceneryWindow:
    def __init__(self, controller: "MainController"):
        self.controller: "MainController" = controller

        self.widget: QMainWindow = tools.load_form("scenery_window")
        self.widget.setWindowTitle("Scenery View | Tech Deck 2")
        self.widget.setWindowIcon(QIcon("app/resources/icon.png"))

        palette: QPalette = QPalette()
        palette.setColor(QPalette.ColorRole.Window, QColor().black())
        self.widget.setPalette(palette)

    def show_window(self):
        self.widget.showFullScreen()

    def close_window(self):
        self.widget.close()