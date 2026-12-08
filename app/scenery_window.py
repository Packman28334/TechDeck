
from PySide6.QtWidgets import QMainWindow, QWidget
from PySide6.QtGui import QIcon, QPalette, QColor

from . import tools
from .widgets.scenery_display_widget import SceneryDisplayWidget

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from ..main import MainController
    from ..show import Show

class SceneryWindow:
    def __init__(self, controller: "MainController", show: "Show"):
        self.controller: "MainController" = controller
        self.show: "Show" = show

        self.widget: QMainWindow = tools.load_form("scenery_window")
        self.widget.setWindowTitle("Scenery View | Tech Deck 2")
        self.widget.setWindowIcon(QIcon("app/resources/icon.png"))

        palette: QPalette = QPalette()
        palette.setColor(QPalette.ColorRole.Window, QColor().black())
        self.widget.setPalette(palette)

        self.scenery_display_widget: SceneryDisplayWidget = SceneryDisplayWidget()
        self.widget.findChild(QWidget, "centralwidget").layout().setContentsMargins(0, 0, 0, 0)
        self.widget.findChild(QWidget, "centralwidget").layout().addWidget(self.scenery_display_widget)

        self.show.scenery_subsystem.callbacks.append(self.on_scenery_update) # TODO: cleanup on close

    def show_window(self):
        self.widget.showFullScreen()

    def close_window(self):
        self.widget.close()

    def on_scenery_update(self):
        if self.show.scenery_subsystem.scenery_blackout:
            self.scenery_display_widget.blackout(1250)
        else:
            self.scenery_display_widget.add_element(self.show.scenery_subsystem.media_filename, self.show.scenery_subsystem.is_video, 1250)