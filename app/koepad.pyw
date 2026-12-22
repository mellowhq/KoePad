"""KoePad: マイクの声をリアルタイムで加工して、効果音も流せる。"""
import getpass
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

from PySide6.QtCore import QLocale, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QFont, QIcon, QKeySequence
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (QApplication, QButtonGroup, QColorDialog, QDialog, QFileDialog,
                               QFrame, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QMenu,
                               QMessageBox, QPushButton, QScrollArea, QSlider, QStackedWidget,
                               QSystemTrayIcon, QVBoxLayout, QWidget)

import audio
import i18n
import settings
import sounds
import startup
import updater
from effects import Chain
from hotkeys import Hotkeys
from i18n import t
from version import VERSION
from widgets import C, Combo, Knob, Meter, Overlay, Swatch, Switch, set_colors

APP_TITLE = "KoePad"
APP_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
CABLE_URL = "https://vb-audio.com/Cable/"
PRESETS = {"カラオケ": (180, 35, 45), "ホール": (90, 60, 40), "やまびこ": (550, 45, 60), "トンネル": (260, 70, 55)}
ACCENTS = ("#f06a9b", "#ff8a65", "#e8b23a", "#4fbf8b", "#4aa8e8", "#9a82e6")
KIND_NAMES = (("normal", "ふつう"), ("phone", "電話"), ("radio", "トランシーバー"), ("robot", "ロボット"))

def style():
    return f"""
QWidget {{ color: {C['text']}; font-family: "Yu Gothic UI", "Meiryo", "Noto Sans CJK JP"; font-size: 13px; }}
QWidget#window, QDialog, QMessageBox, QInputDialog {{ background: {C['base']}; }}
QFrame#panel {{ background: {C['panel']}; border: 0; border-radius: 16px; }}
QLabel#head {{ font-weight: bold; font-size: 14px; }}
QLabel#sub {{ color: {C['sub']}; font-size: 12px; }}
QLabel#value {{ font-size: 12px; font-weight: bold; }}
QLabel#status {{ color: {C['accent']}; }}
QPushButton, QComboBox, QLineEdit {{ background: {C['field']}; border: 1px solid transparent; border-radius: 10px; padding: 7px 12px; }}
QComboBox {{ padding-right: 30px; }}
QComboBox::drop-down {{ border: 0; width: 0; }}
QPushButton:hover, QComboBox:hover {{ background: {C['hover']}; }}
QPushButton:focus, QComboBox:focus {{ border-color: {C['sub']}; }}
QPushButton:checked {{ background: {C['text']}; color: {C['base']}; font-weight: bold; }}
QPushButton:disabled {{ color: {C['off']}; }}
QPushButton#power {{ background: {C['accent']}; color: {C['on_accent']}; font-size: 18px; font-weight: bold; border: 4px solid {C['accent']}; border-radius: 56px; padding: 0; }}
QPushButton#power[running="true"] {{ background: {C['base']}; color: {C['accent']}; }}
QPushButton#power:disabled {{ background: {C['field']}; border-color: {C['field']}; color: {C['off']}; }}
QPushButton#pad {{ border-radius: 14px; min-height: 52px; font-weight: bold; }}
QPushButton#pad:pressed {{ background: {C['accent']}; color: {C['on_accent']}; }}
QPushButton#mini {{ font-size: 12px; padding: 4px 10px; border-radius: 9px; }}
QPushButton#plain {{ background: transparent; color: {C['sub']}; font-size: 12px; padding: 3px 8px; }}
QPushButton#plain:hover {{ background: {C['field']}; color: {C['text']}; }}
QSlider::groove:horizontal {{ height: 6px; background: {C['track']}; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: {C['accent']}; border-radius: 3px; }}
QSlider::handle:horizontal {{ width: 16px; height: 16px; margin: -5px 0; background: #ffffff; border: 1px solid {C['off']}; border-radius: 8px; }}
QScrollArea, QWidget#pads {{ background: transparent; border: 0; }}
QScrollBar:vertical {{ background: transparent; width: 6px; }}
QScrollBar::handle:vertical {{ background: {C['track']}; border-radius: 3px; min-height: 24px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QMenu, QComboBox QAbstractItemView {{ background: {C['field']}; border: 0; padding: 4px; selection-background-color: {C['hover']}; }}
QMenu::item {{ padding: 6px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {C['hover']}; }}
"""


class Fader(QWidget):
    """ダイヤルと、その下の数値と名前"""

    def __init__(self, name, key, value, text, changed):
        super().__init__()
        self.text = text
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(1)
        self.slider = Knob()
        self.slider.setRange(*settings.RANGES[key])
        self.slider.setValue(value)
        self.slider.setAccessibleName(name)
        col.addWidget(self.slider, 0, Qt.AlignmentFlag.AlignHCenter)
        self.number = QLabel(objectName="value")
        self.number.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        col.addWidget(self.number)
        if name:
            title = QLabel(t(name), objectName="sub")
            title.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            col.addWidget(title)
        self.slider.valueChanged.connect(changed)

    def value(self):
        return self.slider.value()

    def refresh(self):
        self.number.setText(self.text(self.value()))


def key_from_event(e):
    """押されたキーを設定の形にする。使えない組み合わせなら理由（文字列）を返す"""
    mod, names = 0, []
    for flag, bit, name in ((Qt.KeyboardModifier.ControlModifier, 2, "Ctrl"),
                            (Qt.KeyboardModifier.AltModifier, 1, "Alt"),
                            (Qt.KeyboardModifier.ShiftModifier, 4, "Shift")):
        if e.modifiers() & flag:
            mod |= bit
            names.append(name)
    code = e.key()
    function = Qt.Key.Key_F1 <= code <= Qt.Key.Key_F24
    if code == Qt.Key.Key_F12:
        return t("F12はWindowsが使うので選べません")
    if not function and not mod & 3:
        return t("CtrlかAltと一緒に押すか、F1〜F11を押してください")
    label = QKeySequence(code).toString()
    if not label or not e.nativeVirtualKey():
        return t("このキーは使えません")
    return {"mod": mod, "vk": e.nativeVirtualKey(), "name": "+".join(names + [label])}


class KeyDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.key = None
        self.setWindowTitle(t("キーを割り当てる"))
        col = QVBoxLayout(self)
        col.setContentsMargins(24, 20, 24, 16)
        self.note = QLabel(t("使いたいキーを押してください（Escでやめる）"))
        col.addWidget(self.note)
        clear = QPushButton(t("割り当てを外す"))
        clear.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        clear.clicked.connect(self.accept)
        col.addWidget(clear)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Shift, Qt.Key.Key_Control, Qt.Key.Key_Alt,
                       Qt.Key.Key_AltGr, Qt.Key.Key_Meta):
            return
        if e.key() == Qt.Key.Key_Escape:
            self.reject()
            return
        key = key_from_event(e)
        if isinstance(key, str):
            self.note.setText(key)
        else:
            self.key = key
            self.accept()


def panel(title=None):
    frame = QFrame(objectName="panel")
    col = QVBoxLayout(frame)
    col.setContentsMargins(16, 12, 16, 14)
    col.setSpacing(8)
    if title:
        col.addWidget(QLabel(t(title), objectName="head"))
    return frame, col


class App(QWidget):
    def __init__(self, store):
        super().__init__()
        self.setObjectName("window")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.store, self.chain, self.stream = store, Chain(), None
        self.player, self.ear = sounds.Player(), sounds.Player()  # 通話用と自分用
        self.cache, self.loading = {}, set()
        self.events = queue.Queue()
        self.hotkeys = Hotkeys(lambda tag: self.events.put(("hotkey", tag)))
        self.found, self.updating = None, False
        self.bypassed, self.root, self.quitting = False, None, False
        self.setWindowTitle(APP_TITLE)
        self.setMinimumSize(980, 650)
        self.setAcceptDrops(True)
        QVBoxLayout(self).setContentsMargins(0, 0, 0, 0)
        self.overlay = Overlay(self)
        self.tray = QSystemTrayIcon(QIcon(str(APP_DIR / "icon.ico")), self)
        self.tray.setToolTip(APP_TITLE)
        self.tray.activated.connect(self.tray_clicked)
        if store.data["on_top"]:
            self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)

        self.apply_look()
        self.build_ui()
        self.register_keys()
        QApplication.instance().styleHints().colorSchemeChanged.connect(lambda *_: self.apply_look())
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(40)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFocus()  # 起動直後に、どれかのボタンへ枠が付かないように
        if store.data["check_updates"]:
            threading.Thread(target=self.check_update, daemon=True).start()

    def apply_look(self):
        data, app = self.store.data, QApplication.instance()
        theme = data["theme"]
        if theme == "system":
            theme = "light" if app.styleHints().colorScheme() == Qt.ColorScheme.Light else "dark"
        set_colors(theme, data["accent"])
        app.setStyleSheet(style())
        for widget in app.allWidgets():
            widget.update()

    def build_ui(self, page=0):
        """画面を作る。言語を変えたときは作り直す"""
        i18n.LANG = i18n.resolve(self.store.data["lang"], QLocale.system().name())
        if self.root:
            self.layout().removeWidget(self.root)
            self.root.hide()
            self.root.deleteLater()
        self.root = QStackedWidget()
        main = QWidget()
        col = QVBoxLayout(main)
        col.setContentsMargins(16, 16, 16, 10)
        col.setSpacing(10)
        col.addLayout(self.build_top())
        middle = QHBoxLayout()
        middle.setSpacing(10)
        middle.addWidget(self.build_voice(), 3)
        middle.addWidget(self.build_pads(), 2)
        col.addLayout(middle, 1)
        col.addLayout(self.build_foot())
        self.root.addWidget(main)
        self.root.addWidget(self.build_settings())
        self.root.setCurrentIndex(page)
        self.layout().addWidget(self.root)

        self.fill_devices()
        self.apply()
        self.build_pad_grid()
        self.show_running()
        self.show_keys()
        menu = QMenu(self)
        menu.addAction(t("開く"), self.show_window)
        menu.addAction(t("終了"), self.quit_app)
        self.tray.setContextMenu(menu)
        self.tray.setVisible(self.store.data["tray"])
        if self.found:
            self.show_found()
        self.overlay.raise_()

    def build_settings(self):
        data = self.store.data
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(16, 16, 16, 12)
        outer.setSpacing(10)
        head = QHBoxLayout()
        head.addWidget(QLabel(t("設定"), objectName="head"))
        head.addStretch()
        back = QPushButton(t("戻る"))
        back.clicked.connect(lambda: self.root.setCurrentIndex(0))
        head.addWidget(back)
        outer.addLayout(head)
        columns = QHBoxLayout()
        columns.setSpacing(10)
        outer.addLayout(columns, 1)

        def choice(layout, title, key, options, action):
            layout.addWidget(QLabel(t(title), objectName="sub"))
            line = QHBoxLayout()
            line.setSpacing(6)
            group = QButtonGroup(page)
            for value, name in options:
                button = QPushButton(name)
                button.setCheckable(True)
                button.setChecked(data[key] == value)
                button.clicked.connect(lambda _=False, v=value: action(key, v))
                group.addButton(button)
                line.addWidget(button, 1)
            layout.addLayout(line)

        def toggle(layout, title, on, action, enabled=True, note=""):
            line = QHBoxLayout()
            text = QVBoxLayout()
            text.setSpacing(1)
            text.addWidget(QLabel(t(title)))
            if note:
                text.addWidget(QLabel(t(note), objectName="sub"))
            line.addLayout(text, 1)
            switch = Switch(t(title), on)
            switch.setEnabled(enabled)
            switch.clicked.connect(action)
            line.addWidget(switch)
            layout.addLayout(line)

        frame, col = panel("見た目")
        col.setSpacing(10)
        choice(col, "テーマ", "theme", (("system", t("Windowsに合わせる")), ("dark", t("ダーク")),
                                        ("light", t("ライト"))), self.set_look)
        col.addSpacing(6)
        col.addWidget(QLabel(t("アクセントカラー"), objectName="sub"))
        line = QHBoxLayout()
        self.swatches = []
        for color in ACCENTS:
            swatch = Swatch(color)
            swatch.setChecked(data["accent"] == color)
            swatch.clicked.connect(lambda _=False, v=color: self.set_look("accent", v))
            line.addWidget(swatch)
            self.swatches.append(swatch)
        custom = QPushButton(t("自由に選ぶ"))
        custom.clicked.connect(self.pick_color)
        line.addWidget(custom)
        line.addStretch()
        col.addLayout(line)
        col.addSpacing(6)
        choice(col, "言語", "lang", (("auto", t("自動")), ("ja", "日本語"), ("en", "English")), self.set_language)
        col.addStretch()
        columns.addWidget(frame, 1)

        frame, col = panel("動作")
        col.setSpacing(12)
        available = startup.available()
        toggle(col, "PCの起動と同時に開く", startup.enabled(), self.set_startup, available,
               "" if available else "インストールした版でだけ使えます")
        toggle(col, "開いたらすぐ開始する", data["auto_start"], lambda on: self.set_flag("auto_start", on))
        toggle(col, "閉じてもタスクトレイに残す", data["tray"], self.set_tray,
               QSystemTrayIcon.isSystemTrayAvailable() or data["tray"])
        toggle(col, "いつも手前に表示する", data["on_top"], self.set_on_top)
        choice(col, "音の遅れ", "latency", (("low", t("速さ優先")), ("stable", t("安定優先"))), self.set_latency)
        col.addWidget(QLabel(t("音がブツブツ切れるときは安定優先にします"), objectName="sub"))
        col.addSpacing(8)
        col.addWidget(QLabel(t("更新"), objectName="head"))
        toggle(col, "開いたときに更新を確認する", data["check_updates"], lambda on: self.set_flag("check_updates", on))
        line = QHBoxLayout()
        line.addWidget(QLabel(t("バージョン {v}", v=VERSION), objectName="sub"), 1)
        self.check_button = QPushButton(t("更新を確認"))
        self.check_button.clicked.connect(self.manual_check)
        line.addWidget(self.check_button)
        col.addLayout(line)
        col.addStretch()
        reset = QPushButton(t("設定を初期状態に戻す"), objectName="plain")
        reset.clicked.connect(self.reset_settings)
        col.addWidget(reset, 0, Qt.AlignmentFlag.AlignRight)
        columns.addWidget(frame, 1)
        return page

    # 設定
    def set_flag(self, key, value):
        self.store.data[key] = value
        self.store.save()

    def set_look(self, key, value):
        self.set_flag(key, value)
        for swatch in self.swatches:
            swatch.setChecked(swatch.color == self.store.data["accent"])
        self.apply_look()

    def pick_color(self):
        color = QColorDialog.getColor(QColor(self.store.data["accent"]), self, t("アクセントカラー"))
        if color.isValid():
            self.set_look("accent", color.name())

    def set_language(self, key, value):
        self.set_flag(key, value)
        # 押されたボタン自身を作り直すので、押す処理が終わってから
        QTimer.singleShot(0, lambda: self.build_ui(page=1))

    def set_latency(self, key, value):
        self.set_flag(key, value)
        if self.stream:
            self.stop()
            self.start()

    def set_startup(self, on):
        try:
            startup.set_enabled(on)
        except OSError as error:
            QMessageBox.warning(self, APP_TITLE, t("自動起動を変更できませんでした。\n{error}", error=error))
        QTimer.singleShot(0, lambda: self.build_ui(page=1))

    def set_tray(self, on):
        self.set_flag("tray", on)
        self.tray.setVisible(on)

    def set_on_top(self, on):
        self.set_flag("on_top", on)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, on)
        self.show()

    def reset_settings(self):
        if QMessageBox.question(self, APP_TITLE, t("効果音の一覧は残して、ほかの設定を戻します。よろしいですか？")
                                ) != QMessageBox.StandardButton.Yes:
            return
        self.stop()
        data = self.store.data
        data.update({k: v for k, v in settings.DEFAULTS.items() if k not in ("sounds", "tray_told")})
        self.store.save()
        if startup.enabled():
            self.set_startup(False)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, False)
        self.show()
        self.bypassed = False
        self.apply_look()
        self.register_keys()
        QTimer.singleShot(0, lambda: self.build_ui(page=1))

    # タスクトレイ
    def show_window(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def tray_clicked(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.show_window()

    def quit_app(self):
        if not self.updating:
            self.quitting = True
            self.close()

    def resizeEvent(self, e):
        self.overlay.setGeometry(self.rect())
        super().resizeEvent(e)

    # 画面
    def build_top(self):
        row = QHBoxLayout()
        row.setSpacing(10)
        frame, col = panel()
        head = QHBoxLayout()
        head.addWidget(QLabel(t("マイク"), objectName="head"))
        head.addStretch()
        reload = QPushButton(t("機器を調べ直す"), objectName="plain")
        reload.clicked.connect(self.reload)
        head.addWidget(reload)
        col.addLayout(head)
        self.mic = self.combo(t("マイク"))
        col.addWidget(self.mic)
        self.meter = Meter()
        col.addWidget(self.meter)
        col.addStretch()
        row.addWidget(frame, 2)

        frame, col = panel()
        head = QHBoxLayout()
        head.addWidget(QLabel(t("行き先"), objectName="head"))
        head.addStretch()
        self.call = QPushButton(t("通話・ゲーム"), objectName="mini")
        self.listen = QPushButton(t("自分で試聴"), objectName="mini")
        group = QButtonGroup(self)
        for button in (self.call, self.listen):
            button.setCheckable(True)
            group.addButton(button)
            head.addWidget(button)
        (self.call if self.store.data["call"] else self.listen).setChecked(True)
        group.buttonClicked.connect(self.change_way)
        col.addLayout(head)
        line = QHBoxLayout()
        self.out_label = QLabel(objectName="sub")
        self.out = self.combo(t("聞く機器"))
        line.addWidget(self.out_label)
        line.addWidget(self.out, 1)
        col.addLayout(line)
        self.note = QLabel(objectName="sub")
        self.note.setWordWrap(True)
        self.note.setMinimumHeight(34)
        col.addWidget(self.note)
        self.get_cable = QPushButton(t("VB-CABLE の配布ページを開く"), objectName="mini")
        self.get_cable.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(CABLE_URL)))
        col.addWidget(self.get_cable)
        row.addWidget(frame, 3)

        self.main = QPushButton(objectName="power")
        self.main.setFixedSize(112, 112)
        self.main.setCursor(Qt.CursorShape.PointingHandCursor)
        self.main.clicked.connect(self.toggle)
        row.addWidget(self.main)
        return row

    def build_voice(self):
        data = self.store.data
        box = QWidget()
        col = QVBoxLayout(box)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(10)

        kinds = QHBoxLayout()
        kinds.setSpacing(6)
        self.kinds = QButtonGroup(self)
        for key, name in KIND_NAMES:
            button = QPushButton(t(name))
            button.setCheckable(True)
            button.setChecked(key == data["kind"])
            button.setProperty("kind", key)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            self.kinds.addButton(button)
            kinds.addWidget(button, 1)
        self.kinds.buttonClicked.connect(self.apply)
        col.addLayout(kinds)

        self.faders, self.switches = {}, {}

        def header(layout, key, name):
            line = QHBoxLayout()
            line.addWidget(QLabel(t(name), objectName="head"))
            line.addStretch()
            switch = Switch(t("{name}を使う", name=t(name)), data[key])
            switch.toggled.connect(self.apply)
            line.addWidget(switch)
            layout.addLayout(line)
            self.switches[key] = switch

        def knob(layout, key, name, text):
            self.faders[key] = Fader(name, key, data[key], text, self.apply)
            layout.addWidget(self.faders[key], 1)

        frame, inner = panel()
        header(inner, "echo_on", "エコー")
        row = QHBoxLayout()
        chips = QGridLayout()
        chips.setSpacing(6)
        self.presets = {}
        for index, (name, values) in enumerate(PRESETS.items()):
            button = QPushButton(t(name), objectName="mini")
            button.setCheckable(True)
            button.clicked.connect(lambda _=False, v=values: self.use_preset(v))
            chips.addWidget(button, index // 2, index % 2)
            self.presets[name] = button
        row.addLayout(chips)
        row.addSpacing(8)
        knob(row, "mix", "大きさ", lambda v: f"{v}%")
        knob(row, "delay", "間隔", lambda v: t("{v}秒", v=f"{v / 1000:.2f}"))
        knob(row, "feedback", "くり返し", lambda v: f"{v}%")
        inner.addLayout(row)
        col.addWidget(frame, 1)

        row = QHBoxLayout()
        row.setSpacing(10)
        for key, switch_key, name, text in (
                ("pitch", "pitch_on", "高さ", lambda v: f"{v:+d}" if v else "0"),
                ("reverb", "reverb_on", "響き", lambda v: f"{v}%"),
                ("noise", "noise_on", "ノイズ消し", lambda v: f"{v}%"),
                ("gain", "gain_on", "声量", lambda v: f"{v}%")):
            frame, inner = panel()
            inner.setContentsMargins(12, 12, 12, 12)
            header(inner, switch_key, name)
            knob(inner, key, "", text)
            row.addWidget(frame, 1)
        col.addLayout(row, 1)
        return box

    def build_pads(self):
        frame, col = panel()
        head = QHBoxLayout()
        head.addWidget(QLabel(t("効果音"), objectName="head"))
        head.addStretch()
        add = QPushButton(t("音声ファイルを追加"))
        add.clicked.connect(self.choose_files)
        head.addWidget(add)
        col.addLayout(head)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.viewport().setAutoFillBackground(False)
        holder = QWidget(objectName="pads")
        self.pads = QGridLayout(holder)
        self.pads.setContentsMargins(0, 0, 0, 0)
        self.pads.setSpacing(8)
        area.setWidget(holder)
        holder.setAutoFillBackground(False)
        col.addWidget(area, 1)
        row = QHBoxLayout()
        row.addWidget(QLabel(t("音量"), objectName="sub"))
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(self.store.data["clip_volume"])
        self.volume.setAccessibleName(t("音量"))
        self.volume.valueChanged.connect(self.apply)
        row.addWidget(self.volume, 1)
        stop = QPushButton(t("全部止める"))
        stop.clicked.connect(self.stop_sounds)
        row.addWidget(stop)
        col.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(QLabel(t("通話に流すとき、自分のイヤホンでも聞く"), objectName="sub"), 1)
        self.monitor = Switch(t("通話に流すとき、自分のイヤホンでも聞く"), self.store.data["monitor"])
        self.monitor.toggled.connect(self.device_changed)
        row.addWidget(self.monitor)
        col.addLayout(row)
        return frame

    def build_foot(self):
        box = QVBoxLayout()
        self.status = QLabel(objectName="status")
        self.status.setWordWrap(True)
        self.status.setMinimumHeight(18)
        box.addWidget(self.status)
        foot = QHBoxLayout()
        self.bypass = QPushButton(t("声の加工を一時停止"))
        self.bypass.setCheckable(True)
        self.bypass.setChecked(self.bypassed)
        self.bypass.toggled.connect(self.apply)
        foot.addWidget(self.bypass)
        self.key_buttons = {}
        for name, title in (("key_bypass", "一時停止のキー"), ("key_stop", "効果音を止めるキー")):
            button = QPushButton(objectName="plain")
            button.clicked.connect(lambda _=False, n=name: self.assign(n))
            button.setProperty("title", t(title))
            foot.addWidget(button)
            self.key_buttons[name] = button
        foot.addStretch()
        self.update_button = QPushButton()
        self.update_button.clicked.connect(self.start_update)
        self.update_button.hide()
        foot.addWidget(self.update_button)
        gear = QPushButton(t("設定"))
        gear.clicked.connect(lambda: self.root.setCurrentIndex(1))
        foot.addWidget(gear)
        box.addLayout(foot)
        return box

    def combo(self, name):
        box = Combo()
        box.setAccessibleName(name)
        box.setSizeAdjustPolicy(Combo.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        box.setMinimumContentsLength(14)
        box.activated.connect(self.device_changed)
        return box

    # 機器
    def fill_devices(self):
        try:
            inputs, outputs, default_in, default_out = audio.devices()
        except Exception as error:
            inputs, outputs, default_in, default_out = [], [], "", ""
            self.status.setText(t("音の機器を調べられませんでした: {error}", error=error))
        self.cable = next((i for i, n in outputs if n.startswith(audio.CABLE_IN)), None)
        inputs = [(i, n) for i, n in inputs if not n.startswith(audio.CABLE_OUT)]
        outputs = [(i, n) for i, n in outputs if not n.startswith(audio.CABLE_IN)]
        for box, items, saved, default in ((self.mic, inputs, self.store.data["mic"], default_in),
                                           (self.out, outputs, self.store.data["out"], default_out)):
            box.clear()
            for index, name in items:
                box.addItem(name, index)
            found = box.findText(saved)
            box.setCurrentIndex(found if found >= 0 else max(0, box.findText(default)))
        self.show_way()

    def show_way(self):
        call = self.call.isChecked()
        self.out_label.setText(t("自分用" if call else "聞く機器"))
        self.get_cable.setVisible(call and self.cable is None)
        if not call:
            text = t("イヤホンかヘッドホンで聞いてください。スピーカーだとハウリングします。")
        elif self.cable is None:
            text = t("通話に流すには無料の「VB-CABLE」が必要です。入れて再起動してから、機器を調べ直してください。")
        else:
            text = t("Discordやゲームのマイクは「CABLE Output」にします。停止中は声が届きません。")
        self.note.setText(text)
        self.main.setEnabled(self.stream is not None or
                             (self.mic.count() > 0 and (self.cable is not None if call else self.out.count() > 0)))

    def change_way(self, *_):
        self.store.data["call"] = self.call.isChecked()
        running = self.stream is not None
        self.stop()
        self.show_way()
        if running and self.main.isEnabled():
            self.start()

    def device_changed(self, *_):
        self.store.data.update(mic=self.mic.currentText(), out=self.out.currentText(),
                               monitor=self.monitor.isChecked())
        if self.stream:
            self.stop()
            self.start()

    def reload(self):
        self.stop()
        self.status.setText("")
        try:
            audio.rescan()
        except Exception as error:
            self.status.setText(t("調べ直せませんでした: {error}", error=error))
        self.fill_devices()

    # 声のかかり方
    def use_preset(self, values):
        for key, value in zip(("delay", "feedback", "mix"), values):
            self.faders[key].slider.setValue(value)
        self.switches["echo_on"].setChecked(True)
        self.apply()

    def apply(self, *_):
        data, chain = self.store.data, self.chain
        for key, fader in self.faders.items():
            data[key] = fader.value()
            fader.refresh()
        for key, button in self.switches.items():
            data[key] = button.isChecked()
        data["kind"] = self.kinds.checkedButton().property("kind") if self.kinds.checkedButton() else "normal"
        data["clip_volume"] = self.volume.value()
        chain.kind = data["kind"]
        chain.semitones = data["pitch"] if data["pitch_on"] else 0
        chain.echo.delay_ms = data["delay"]
        chain.echo.feedback = data["feedback"] / 100
        chain.echo.mix = data["mix"] / 100
        chain.echo.on = data["echo_on"]
        chain.room = data["reverb"] if data["reverb_on"] else 0
        chain.noise = data["noise"] if data["noise_on"] else 0
        chain.gain = data["gain"] if data["gain_on"] else 100
        chain.bypass = self.bypassed = self.bypass.isChecked()
        self.player.volume = self.ear.volume = data["clip_volume"] / 100
        for name, preset in PRESETS.items():
            self.presets[name].setChecked(preset == (data["delay"], data["feedback"], data["mix"]))

    # 開始と停止
    def toggle(self):
        if self.stream:
            self.stop()
            self.status.setText("")
        else:
            self.start()

    def start(self):
        call = self.call.isChecked()
        out = self.cable if call else self.out.currentData()
        mic = self.mic.currentData()
        if mic is None or out is None:
            return
        self.chain.reset()
        monitor = self.out.currentData() if call and self.monitor.isChecked() else None
        try:
            self.stream = audio.Stream(self.chain, self.player, mic, out, monitor, self.ear,
                                       self.store.data["latency"] == "stable")
            self.status.setText("")
        except Exception as error:
            self.status.setText(t("始められませんでした。別の機器を選ぶか、Windowsの設定でマイクを許可してください。（{error}）",
                                  error=error))
        self.show_running()

    def stop(self):
        self.stop_sounds()
        if self.stream:
            stream, self.stream = self.stream, None
            try:
                stream.close()
            except Exception:
                pass  # 抜かれた機器は閉じられないことがある
        self.show_running()

    def show_running(self):
        running = self.stream is not None
        self.main.setText(t("停止" if running else "開始"))
        self.main.setProperty("running", "true" if running else "false")
        self.main.style().unpolish(self.main)
        self.main.style().polish(self.main)

    def tick(self):
        if self.stream and not self.stream.alive():
            self.stop()
            self.status.setText(t("機器との接続が切れました。「機器を調べ直す」を押してください。"))
        self.meter.set(self.stream.take_level() if self.stream else 0.0)
        self.watch_update()

    # 効果音
    def build_pad_grid(self):
        while self.pads.count():
            widget = self.pads.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        for row in range(self.pads.rowCount()):
            self.pads.setRowStretch(row, 0)
        items = self.store.data["sounds"]
        if not items:
            empty = QLabel(t("mp3やmp4をここにドラッグするか、\n「音声ファイルを追加」で選びます。"), objectName="sub")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.pads.addWidget(empty, 0, 0)
            return
        for index, item in enumerate(items):
            cell = QWidget()
            col = QVBoxLayout(cell)
            col.setContentsMargins(0, 0, 0, 0)
            col.setSpacing(3)
            name = item["name"] if len(item["name"]) <= 12 else item["name"][:11] + "…"
            pad = QPushButton(name.replace("&", "&&"), objectName="pad")
            pad.setToolTip(item["path"])
            pad.clicked.connect(lambda _=False, i=item: self.play(i))
            menu = QPushButton(item["key"]["name"] if item["key"] else t("編集"), objectName="plain")
            menu.clicked.connect(lambda _=False, i=item, b=menu: self.pad_menu(i, b))
            col.addWidget(pad)
            col.addWidget(menu)
            self.pads.addWidget(cell, index // 3, index % 3)
        for column in range(3):
            self.pads.setColumnStretch(column, 1)
        self.pads.setRowStretch((len(items) + 2) // 3, 1)

    def pad_menu(self, item, button):
        menu = QMenu(self)
        key = menu.addAction(t("キーを割り当てる"))
        rename = menu.addAction(t("名前を変える"))
        remove = menu.addAction(t("一覧から外す（ファイルは残る）"))
        picked = menu.exec(button.mapToGlobal(button.rect().bottomLeft()))
        if picked == key:
            self.assign(item)
        elif picked == rename:
            text, ok = QInputDialog.getText(self, t("名前を変える"), t("ボタンの名前"), text=item["name"])
            if ok and text.strip():
                item["name"] = text.strip()
                self.changed_sounds()
        elif picked == remove:
            self.store.data["sounds"].remove(item)
            self.cache.pop(item["path"], None)
            self.changed_sounds()

    def changed_sounds(self):
        self.store.save()
        self.build_pad_grid()
        self.register_keys()

    def choose_files(self):
        pattern = " ".join("*" + t for t in sounds.TYPES)
        paths, _ = QFileDialog.getOpenFileNames(self, t("音声ファイルを選ぶ"), "", f"{t('音声・動画')} ({pattern})")
        self.add_files(paths)

    def add_files(self, paths):
        known = {s["path"] for s in self.store.data["sounds"]}
        for path in paths:
            if path.lower().endswith(sounds.TYPES) and path not in known:
                self.store.data["sounds"].append({"path": path, "name": Path(path).stem, "key": None})
                known.add(path)
        self.changed_sounds()

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        if not self.updating:
            self.add_files([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])

    def play(self, item):
        if not self.stream:
            self.status.setText(t("効果音は「開始」を押してから流せます。"))
            return
        path = item["path"]
        if path in self.cache:
            self.send(path, self.cache[path])
        elif not Path(path).is_file():
            self.status.setText(t("ファイルが見つかりません: {path}", path=path))
        elif path not in self.loading:
            self.loading.add(path)
            self.status.setText(t("読み込み中: {name}", name=item["name"]))
            sounds.Loader(path, lambda data, reason: self.loaded(path, data, reason), self)

    def loaded(self, path, data, reason):
        self.loading.discard(path)
        if data is None:
            self.status.setText(t("読み込めませんでした: {reason}", reason=t(reason)))
            return
        self.cache[path] = data
        self.status.setText("")
        if self.stream:
            self.send(path, data)

    def send(self, tag, data):
        self.player.play(tag, data)
        if self.stream and self.stream.monitor:
            self.ear.play(tag, data)

    def stop_sounds(self):
        self.player.stop()
        self.ear.stop()

    # ショートカットキー
    def keys(self):
        data = self.store.data
        keys = {name: data[name] for name in ("key_bypass", "key_stop") if data[name]}
        keys.update({s["path"]: s["key"] for s in data["sounds"] if s["key"]})
        return keys

    def register_keys(self):
        failed = self.hotkeys.start(self.keys())
        if failed:
            self.status.setText(t("他のアプリが使っているため、効かないキーがあります。別のキーにしてください。"))
        self.show_keys()

    def show_keys(self):
        for name, button in self.key_buttons.items():
            key = self.store.data[name]
            button.setText(f"{button.property('title')}: {key['name'] if key else t('なし')}")

    def assign(self, target):
        """target は設定の名前（key_…）か、効果音の1件"""
        self.hotkeys.stop()
        dialog = KeyDialog(self)
        if dialog.exec():
            key = dialog.key
            if key:  # 同じキーは1か所だけにする
                for name in ("key_bypass", "key_stop"):
                    if self.store.data[name] == key:
                        self.store.data[name] = None
                for item in self.store.data["sounds"]:
                    if item["key"] == key:
                        item["key"] = None
            if isinstance(target, str):
                self.store.data[target] = key
            else:
                target["key"] = key
            self.status.setText("")
        self.changed_sounds()

    def hotkey(self, tag):
        if self.updating:
            return
        if tag == "key_bypass":
            self.bypass.toggle()
        elif tag == "key_stop":
            self.stop_sounds()
        else:
            item = next((s for s in self.store.data["sounds"] if s["path"] == tag), None)
            if item:
                self.play(item)

    # 更新
    def manual_check(self):
        self.check_button.setEnabled(False)
        self.check_button.setText(t("確認中"))
        threading.Thread(target=self.check_update, args=(True,), daemon=True).start()

    def check_update(self, manual=False):
        try:
            found = updater.check()
            if found:
                self.events.put(("found", found))
            elif manual:
                self.events.put(("checked", "最新版です"))
        except Exception:
            if manual:  # 起動時の確認は、失敗しても何も出さない
                self.events.put(("checked", "確認できませんでした（もう一度押す）"))

    def show_found(self):
        self.update_button.setText(t("{v} に更新する", v=self.found[0]))
        self.update_button.show()

    def start_update(self):
        if self.updating or not self.found:
            return
        self.updating = True
        self.started = time.monotonic()
        self.root.setEnabled(False)
        self.overlay.open(t("更新しています"))
        self.overlay.set(0, t("ダウンロード中 {v}%", v=0), t("残り時間を計算中"))
        threading.Thread(target=self.fetch_update, daemon=True).start()

    def fetch_update(self):
        try:
            path = updater.download(self.found[1], self.found[2],
                                    lambda p: self.events.put(("progress", p)))
            self.events.put(("ready", path))
        except Exception as error:
            self.events.put(("failed", str(error)))

    def show_progress(self, percent):
        passed = time.monotonic() - self.started
        note = t("残り時間を計算中")
        if percent >= 3 and passed >= 1:  # 始まってすぐは、目安がぶれるので出さない
            note = t("残り 約{n}秒", n=max(1, round(passed * (100 - percent) / percent)))
        self.overlay.set(percent, t("ダウンロード中 {v}%", v=percent), note)

    def install(self, path):
        try:
            subprocess.Popen([str(path), "/SILENT"])
        except OSError as error:
            self.update_failed(str(error))
        else:
            self.quitting = True
            self.close()

    def watch_update(self):
        while not self.events.empty():
            kind, value = self.events.get()
            if kind == "found":
                self.found = value
                self.show_found()
            elif kind == "checked":
                self.check_button.setText(t(value))
                self.check_button.setEnabled(True)
                if self.found:
                    self.show_found()
            elif kind == "hotkey":
                self.hotkey(value)
            elif kind == "progress":
                self.show_progress(value)
            elif kind == "ready":
                self.overlay.set(100, t("インストールを始めます。終わると自動で開き直します。"), "")
                QTimer.singleShot(1500, lambda path=value: self.install(path))
            else:
                self.update_failed(value)

    def update_failed(self, reason):
        self.updating = False
        self.overlay.hide()
        self.root.setEnabled(True)
        QMessageBox.warning(self, APP_TITLE, t("更新できませんでした。\n{error}", error=t(reason)))

    def closeEvent(self, event):
        if self.updating and not self.quitting:
            event.ignore()  # 更新中は閉じない
            return
        if self.store.data["tray"] and not self.quitting:
            event.ignore()
            self.hide()
            if not self.store.data["tray_told"]:
                self.tray.showMessage(APP_TITLE, t("タスクトレイで動いています。終了は右クリックから。"))
                self.set_flag("tray_told", True)
            return
        self.timer.stop()
        self.hotkeys.stop()
        self.stop()
        self.store.save()
        self.tray.hide()
        event.accept()
        QApplication.quit()


def claim_instance(name):
    """すでに起動していれば、そちらを前に出して None を返す"""
    socket = QLocalSocket()
    socket.connectToServer(name)
    if socket.waitForConnected(500):
        socket.write(b"show")
        socket.waitForBytesWritten(500)
        socket.disconnectFromServer()
        return None
    QLocalServer.removeServer(name)
    server = QLocalServer()
    server.listen(name)
    return server


def selftest():
    """配布版に必要な部品がそろっているかを、組み立てた直後に調べる"""
    import tempfile
    import wave

    import numpy as np
    from PySide6.QtCore import QCoreApplication, QEventLoop

    app = QCoreApplication([])
    audio.sd.query_hostapis()
    path = str(Path(tempfile.mkdtemp()) / "test.wav")
    with wave.open(path, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(48000)
        f.writeframes(bytes(9600))
    loop, result = QEventLoop(), []
    loader = sounds.Loader(path, lambda data, reason: (result.append(data), loop.quit()))
    QTimer.singleShot(20000, loop.quit)
    loop.exec()
    Chain().process(np.zeros(4800, np.float32))
    return 0 if result and result[0] is not None else 1


def main():
    if "--selftest" in sys.argv:
        raise SystemExit(selftest())
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("mellowhq.KoePad")
    app = QApplication(sys.argv)
    server = claim_instance(f"mellowhq.KoePad.{getpass.getuser()}")
    if server is None:
        return
    app.setStyle("Fusion")
    font = QFont()
    font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)  # 文字の縁をなめらかに
    app.setFont(font)
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(QIcon(str(APP_DIR / "icon.ico")))
    window = App(settings.Store())

    def show_again():
        while server.nextPendingConnection():
            window.showNormal()
            window.raise_()
            window.activateWindow()

    server.newConnection.connect(show_again)
    # PCの終了やインストーラーに閉じるよう言われたときは、本当に終了する
    app.commitDataRequest.connect(lambda _: setattr(window, "quitting", True))
    if startup.FLAG not in sys.argv:
        window.show()
    elif not window.store.data["tray"]:
        window.showMinimized()
    if window.store.data["auto_start"] and window.main.isEnabled():
        window.start()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
