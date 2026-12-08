
from PySide6.QtCore import Qt, Slot, QSize, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QPixmap, QColor
from PySide6.QtWidgets import QWidget, QVBoxLayout, QGraphicsScene, QGraphicsView, QGraphicsPixmapItem, QGraphicsOpacityEffect
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtMultimediaWidgets import QGraphicsVideoItem

from typing import Callable

class MediaElement:
    def __init__(self, path: str, is_video: bool):
        self.path: str = path
        self.is_video: bool = is_video

        if self.is_video:
            self.item: QGraphicsVideoItem = QGraphicsVideoItem()
            self.player: QMediaPlayer = QMediaPlayer()
            self.player.setVideoOutput(self.item)
            self.player.setSource(f"_working_show/backdrop_library/{self.path}")
            self.player.play()
        else:
            self.pixmap: QPixmap = QPixmap(f"_working_show/backdrop_library/{self.path}")
            self.item: QGraphicsPixmapItem = QGraphicsPixmapItem(self.pixmap)
        
        self.item: QGraphicsPixmapItem | QGraphicsVideoItem # fix type checking because pylance is kinda dumb

        self.effect: QGraphicsOpacityEffect = QGraphicsOpacityEffect()
        self.effect.setOpacity(0.0)
        self.item.setGraphicsEffect(self.effect)

        self.animation: QPropertyAnimation | None = None

    def set_size(self, size: QSize):
        if isinstance(self.item, QGraphicsPixmapItem):
            self.item.setPixmap(self.pixmap.scaled(size))
        else:
            self.item.setSize(size)

    def fade(self, out: bool, duration: int, callback: Callable | None = None):
        self.animation: QPropertyAnimation = QPropertyAnimation(self.effect, b"opacity")
        self.animation.setDuration(duration)
        self.animation.setStartValue(1.0 if out else 0.0)
        self.animation.setEndValue(0.0 if out else 1.0)
        self.animation.setEasingCurve(QEasingCurve.Type.InOutSine)
        if callback:
            self.animation.finished.connect(callback)
        self.animation.start()

    def stop_animation(self):
        if self.animation:
            self.animation.stop()
            self.animation.targetObject().setProperty("opacity", self.animation.endValue())

class SceneryDisplayWidget(QWidget):
    def __init__(self, parent: QWidget = None):
        super().__init__(parent=parent)

        self.setPalette(QColor.fromRgb(0, 0, 0))

        self.scene: QGraphicsScene = QGraphicsScene(parent=self)
        self.view: QGraphicsView = QGraphicsView(self.scene, parent=self)
        self.view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        layout: QVBoxLayout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.view)

        self.current_element: MediaElement | None = None
        self.next_element: MediaElement | None = None

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.scene.setSceneRect(0, 0, self.view.width(), self.view.height())
        if self.current_element:
            self.current_element.set_size(self.view.size())
        if self.next_element:
            self.next_element.set_size(self.view.size())

    @Slot()
    def finish_transition(self):
        if self.current_element:
            self.scene.removeItem(self.current_element.item)
        self.current_element = self.next_element
        self.next_element = None

    def add_element(self, path: str, is_video: bool, fade_duration: int):
        if self.next_element: # if there's currently a transition, jump to the end
            self.next_element.stop_animation()
            self.current_element = self.next_element

        self.next_element = MediaElement(path, is_video)
        self.next_element.set_size(self.view.size())
        self.scene.addItem(self.next_element.item)

        if self.current_element:
            self.current_element.fade(True, fade_duration)
        
        self.next_element.fade(False, fade_duration, callback=self.finish_transition)

    @Slot()
    def finish_blackout_transition(self):
        if self.current_element:
            self.scene.removeItem(self.current_element.item)
        self.current_element = None

    def blackout(self, fade_duration: int):
        self.current_element.fade(True, fade_duration, callback=self.finish_blackout_transition)