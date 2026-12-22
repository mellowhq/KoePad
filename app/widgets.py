"""丸みのある自前の部品。どれも縁がギザつかないように描く"""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QComboBox, QDial, QWidget

BASE, PANEL, FIELD, HOVER = "#17181c", "#212329", "#2c2f37", "#373b45"
TEXT, SUB, TRACK, ACCENT = "#f1efea", "#9b9da6", "#3a3d47", "#ff8a65"


def painter(widget):
    p = QPainter(widget)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    return p


class Knob(QDial):
    """丸いダイヤル。上下か左右のドラッグ、ホイール、矢印キーで回す"""

    def __init__(self, size=68):
        super().__init__()
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.SizeVerCursor)
        self.start = None

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.start = (e.position(), self.value())

    def mouseMoveEvent(self, e):
        if self.start:
            move = e.position() - self.start[0]
            span = self.maximum() - self.minimum()
            self.setValue(round(self.start[1] + (move.x() - move.y()) / 160 * span))

    def mouseReleaseEvent(self, e):
        self.start = None

    def paintEvent(self, _):
        p = painter(self)
        ring = QRectF(self.rect()).adjusted(5, 5, -5, -5)
        ratio = (self.value() - self.minimum()) / (self.maximum() - self.minimum())
        pen = QPen(QColor(TRACK), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawArc(ring, 225 * 16, -270 * 16)
        pen.setColor(QColor(ACCENT))
        p.setPen(pen)
        # 上げ下げどちらもあるつまみは、真ん中から色を付ける
        origin = 0.5 if self.minimum() < 0 else 0.0
        if ratio != origin:
            p.drawArc(ring, round((225 - 270 * origin) * 16), round(-270 * (ratio - origin) * 16))
        body = ring.adjusted(8, 8, -8, -8)
        p.setPen(QPen(QColor(TEXT), 1.5) if self.hasFocus() else Qt.PenStyle.NoPen)
        p.setBrush(QColor(HOVER if self.underMouse() else FIELD))
        p.drawEllipse(body)
        p.translate(body.center())
        p.rotate(-135 + 270 * ratio)
        p.setPen(QPen(QColor(TEXT), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(0, -body.height() / 2 + 6), QPointF(0, -body.height() / 2 + 13))


class Switch(QAbstractButton):
    def __init__(self, name, on=False):
        super().__init__()
        self.setCheckable(True)
        self.setChecked(on)
        self.setFixedSize(42, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(name)

    def paintEvent(self, _):
        p = painter(self)
        p.setPen(QPen(QColor(TEXT), 1.5) if self.hasFocus() else Qt.PenStyle.NoPen)
        p.setBrush(QColor(ACCENT if self.isChecked() else TRACK))
        p.drawRoundedRect(QRectF(1, 1, 40, 22), 11, 11)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QRectF(22 if self.isChecked() else 4, 4, 16, 16))


class Combo(QComboBox):
    """右端の矢印を自分で描く"""

    def paintEvent(self, e):
        super().paintEvent(e)
        p = painter(self)
        p.setPen(QPen(QColor(SUB), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        x, y = self.width() - 18, self.height() / 2 - 2
        p.drawLine(QPointF(x - 4, y), QPointF(x, y + 4))
        p.drawLine(QPointF(x, y + 4), QPointF(x + 4, y))


class Meter(QWidget):
    """マイクに声が入っているかを見るためのバー"""

    def __init__(self):
        super().__init__()
        self.value = 0.0
        self.setFixedHeight(6)
        self.setAccessibleName("マイクの音量")

    def set(self, level):
        self.value = max(min(1.0, level ** 0.5), self.value * 0.8)
        self.update()

    def paintEvent(self, _):
        p = painter(self)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(TRACK))
        p.drawRoundedRect(QRectF(self.rect()), 3, 3)
        if self.value > 0.01:
            p.setBrush(QColor(ACCENT))
            p.drawRoundedRect(QRectF(0, 0, max(6, self.width() * self.value), self.height()), 3, 3)
