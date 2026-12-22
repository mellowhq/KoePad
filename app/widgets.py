"""丸みのある自前の部品。どれも縁がギザつかないように描く"""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QComboBox, QDial, QWidget

THEMES = {
    "dark": {"base": "#17181c", "panel": "#212329", "field": "#2c2f37", "hover": "#373b45",
             "text": "#f1efea", "sub": "#9b9da6", "track": "#3a3d47", "off": "#6b6e78"},
    "light": {"base": "#f6f4f5", "panel": "#ffffff", "field": "#efebed", "hover": "#e5e0e3",
              "text": "#24202a", "sub": "#716b75", "track": "#ddd7db", "off": "#aaa3ac"},
}
C = dict(THEMES["dark"], accent="#f06a9b", on_accent="#1c1216")  # いま使っている色


def set_colors(theme, accent):
    C.update(THEMES[theme], accent=accent)
    color = QColor(accent)
    # アクセントの上の文字は、明るい色なら黒、暗い色なら白
    bright = 0.299 * color.red() + 0.587 * color.green() + 0.114 * color.blue()
    C["on_accent"] = "#1c1216" if bright > 140 else "#ffffff"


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
        pen = QPen(QColor(C["track"]), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawArc(ring, 225 * 16, -270 * 16)
        pen.setColor(QColor(C["accent"]))
        p.setPen(pen)
        # 上げ下げどちらもあるつまみは、真ん中から色を付ける
        origin = 0.5 if self.minimum() < 0 else 0.0
        if ratio != origin:
            p.drawArc(ring, round((225 - 270 * origin) * 16), round(-270 * (ratio - origin) * 16))
        body = ring.adjusted(8, 8, -8, -8)
        p.setPen(QPen(QColor(C["text"]), 1.5) if self.hasFocus() else Qt.PenStyle.NoPen)
        p.setBrush(QColor(C["hover" if self.underMouse() else "field"]))
        p.drawEllipse(body)
        p.translate(body.center())
        p.rotate(-135 + 270 * ratio)
        p.setPen(QPen(QColor(C["text"]), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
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
        p.setPen(QPen(QColor(C["text"]), 1.5) if self.hasFocus() else Qt.PenStyle.NoPen)
        p.setBrush(QColor(C["accent" if self.isChecked() else "track"]))
        p.drawRoundedRect(QRectF(1, 1, 40, 22), 11, 11)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QRectF(22 if self.isChecked() else 4, 4, 16, 16))


class Combo(QComboBox):
    """右端の矢印を自分で描く"""

    def paintEvent(self, e):
        super().paintEvent(e)
        p = painter(self)
        p.setPen(QPen(QColor(C["sub"]), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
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
        p.setBrush(QColor(C["track"]))
        p.drawRoundedRect(QRectF(self.rect()), 3, 3)
        if self.value > 0.01:
            p.setBrush(QColor(C["accent"]))
            p.drawRoundedRect(QRectF(0, 0, max(6, self.width() * self.value), self.height()), 3, 3)


class Swatch(QAbstractButton):
    """色を選ぶ丸"""

    def __init__(self, color):
        super().__init__()
        self.color = color
        self.setCheckable(True)
        self.setFixedSize(34, 34)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(color)

    def paintEvent(self, _):
        p = painter(self)
        if self.isChecked() or self.hasFocus():
            p.setPen(QPen(QColor(C["text"]), 2))
            p.drawEllipse(QRectF(2, 2, 30, 30))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(self.color))
        p.drawEllipse(QRectF(6, 6, 22, 22))


class Overlay(QWidget):
    """更新中に画面全体を暗くして、下の部品を触れなくする"""

    def __init__(self, parent):
        super().__init__(parent)
        self.title, self.detail, self.note, self.percent = "", "", "", 0
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.hide()

    def open(self, title):
        self.title, self.detail, self.note, self.percent = title, "", "", 0
        self.setGeometry(self.parentWidget().rect())
        self.show()
        self.raise_()
        self.setFocus()

    def set(self, percent, detail, note):
        self.percent, self.detail, self.note = percent, detail, note
        self.update()

    def mousePressEvent(self, e):
        e.accept()

    def wheelEvent(self, e):
        e.accept()

    def keyPressEvent(self, e):
        e.accept()

    def paintEvent(self, _):
        p = painter(self)
        p.fillRect(self.rect(), QColor(0, 0, 0, 240))
        x, y = self.width() / 2, self.height() / 2
        font = p.font()
        for text, size, color, top in ((self.title, 22, "#ffffff", -70), (self.detail, 15, "#ffffff", -26),
                                       (self.note, 13, "#b9b6bc", 30)):
            font.setPixelSize(size)
            p.setFont(font)
            p.setPen(QColor(color))
            p.drawText(QRectF(20, y + top, self.width() - 40, 32), Qt.AlignmentFlag.AlignCenter, text)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#3a3a3f"))
        p.drawRoundedRect(QRectF(x - 160, y + 14, 320, 8), 4, 4)
        if self.percent:
            p.setBrush(QColor(C["accent"]))
            p.drawRoundedRect(QRectF(x - 160, y + 14, max(8, 3.2 * self.percent), 8), 4, 4)
