from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QGraphicsView, QGraphicsScene


class CNCGraphicsView(QGraphicsView):

    def __init__(self, scene: QGraphicsScene):
        super().__init__(scene)

        self.setRenderHint(QPainter.Antialiasing)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)

        # Инвертируем ось Y, чтобы координаты шли снизу вверх, как в классических станках
        self.scale(1, -1)

    def wheelEvent(self, event):
        zoom_factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        self.scale(zoom_factor, zoom_factor)