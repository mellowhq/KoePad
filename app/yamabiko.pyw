"""やまびこ: マイクの声をリアルタイムで加工して、効果音も流せる。"""
import getpass
import queue
import subprocess
import sys
import threading
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QFont, QIcon, QKeySequence
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (QApplication, QButtonGroup, QDialog, QFileDialog,
                               QFrame, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QMenu,
                               QMessageBox, QPushButton, QScrollArea, QSlider, QVBoxLayout, QWidget)

import audio
import settings
import sounds
import updater
from effects import Chain
from hotkeys import Hotkeys
from version import VERSION
from widgets import (ACCENT, BASE, FIELD, HOVER, PANEL, SUB, TEXT, TRACK, Combo, Knob, Meter,
                     Switch)

APP_TITLE = "やまびこ"
APP_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
CABLE_URL = "https://vb-audio.com/Cable/"
PRESETS = {"カラオケ": (180, 35, 45), "ホール": (90, 60, 40), "やまびこ": (550, 45, 60), "トンネル": (260, 70, 55)}
KIND_NAMES = (("normal", "ふつう"), ("phone", "電話"), ("radio", "トランシーバー"), ("robot", "ロボット"))

STYLE = f"""
QWidget {{ color: {TEXT}; font-family: "Yu Gothic UI", "Meiryo", "Noto Sans CJK JP"; font-size: 13px; }}
QWidget#window, QDialog, QMessageBox, QInputDialog {{ background: {BASE}; }}
QFrame#panel {{ background: {PANEL}; border: 0; border-radius: 16px; }}
QLabel#head {{ font-weight: bold; font-size: 14px; }}
QLabel#sub {{ color: {SUB}; font-size: 12px; }}
QLabel#value {{ font-size: 12px; font-weight: bold; }}
QLabel#status {{ color: {ACCENT}; }}
QPushButton, QComboBox, QLineEdit {{ background: {FIELD}; border: 1px solid transparent; border-radius: 10px; padding: 7px 12px; }}
QComboBox {{ padding-right: 30px; }}
QComboBox::drop-down {{ border: 0; width: 0; }}
QPushButton:hover, QComboBox:hover {{ background: {HOVER}; }}
QPushButton:focus, QComboBox:focus {{ border-color: {SUB}; }}
QPushButton:checked {{ background: {TEXT}; color: {BASE}; font-weight: bold; }}
QPushButton:disabled {{ color: #6b6e78; }}
QPushButton#power {{ background: {ACCENT}; color: #2a1009; font-size: 18px; font-weight: bold; border: 4px solid {ACCENT}; border-radius: 56px; padding: 0; }}
QPushButton#power[running="true"] {{ background: {BASE}; color: {ACCENT}; }}
QPushButton#power:disabled {{ background: {FIELD}; border-color: {FIELD}; color: #6b6e78; }}
QPushButton#pad {{ border-radius: 14px; min-height: 52px; font-weight: bold; }}
QPushButton#pad:pressed {{ background: {ACCENT}; color: #2a1009; }}
QPushButton#mini {{ font-size: 12px; padding: 4px 10px; border-radius: 9px; }}
QPushButton#plain {{ background: transparent; color: {SUB}; font-size: 12px; padding: 3px 8px; }}
QPushButton#plain:hover {{ background: {FIELD}; color: {TEXT}; }}
QSlider::groove:horizontal {{ height: 6px; background: {TRACK}; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 3px; }}
QSlider::handle:horizontal {{ width: 16px; height: 16px; margin: -5px 0; background: white; border-radius: 8px; }}
QScrollArea, QWidget#pads {{ background: transparent; border: 0; }}
QScrollBar:vertical {{ background: transparent; width: 6px; }}
QScrollBar::handle:vertical {{ background: {TRACK}; border-radius: 3px; min-height: 24px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QMenu, QComboBox QAbstractItemView {{ background: {FIELD}; border: 0; padding: 4px; selection-background-color: {HOVER}; }}
QMenu::item {{ padding: 6px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {HOVER}; }}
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
            title = QLabel(name, objectName="sub")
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
        return "F12はWindowsが使うので選べません"
    if not function and not mod & 3:
        return "CtrlかAltと一緒に押すか、F1〜F11を押してください"
    label = QKeySequence(code).toString()
    if not label or not e.nativeVirtualKey():
        return "このキーは使えません"
    return {"mod": mod, "vk": e.nativeVirtualKey(), "name": "+".join(names + [label])}


class KeyDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.key = None
        self.setWindowTitle("キーを割り当てる")
        col = QVBoxLayout(self)
        col.setContentsMargins(24, 20, 24, 16)
        self.note = QLabel("使いたいキーを押してください（Escでやめる）")
        col.addWidget(self.note)
        clear = QPushButton("割り当てを外す")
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
        col.addWidget(QLabel(title, objectName="head"))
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
        self.setWindowTitle(APP_TITLE)
        self.setMinimumSize(980, 650)
        self.setAcceptDrops(True)

        page = QVBoxLayout(self)
        page.setContentsMargins(16, 16, 16, 10)
        page.setSpacing(10)
        page.addLayout(self.build_top())
        middle = QHBoxLayout()
        middle.setSpacing(10)
        middle.addWidget(self.build_voice(), 3)
        middle.addWidget(self.build_pads(), 2)
        page.addLayout(middle, 1)
        page.addLayout(self.build_foot())

        self.fill_devices()
        self.apply()
        self.build_pad_grid()
        self.show_running()
        self.register_keys()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(40)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFocus()  # 起動直後に、どれかのボタンへ枠が付かないように
        threading.Thread(target=self.check_update, daemon=True).start()

    # 画面
    def build_top(self):
        row = QHBoxLayout()
        row.setSpacing(10)
        frame, col = panel()
        head = QHBoxLayout()
        head.addWidget(QLabel("マイク", objectName="head"))
        head.addStretch()
        reload = QPushButton("機器を調べ直す", objectName="plain")
        reload.clicked.connect(self.reload)
        head.addWidget(reload)
        col.addLayout(head)
        self.mic = self.combo("マイク")
        col.addWidget(self.mic)
        self.meter = Meter()
        col.addWidget(self.meter)
        col.addStretch()
        row.addWidget(frame, 2)

        frame, col = panel()
        head = QHBoxLayout()
        head.addWidget(QLabel("行き先", objectName="head"))
        head.addStretch()
        self.call = QPushButton("通話・ゲーム", objectName="mini")
        self.listen = QPushButton("自分で試聴", objectName="mini")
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
        self.out = self.combo("イヤホン")
        line.addWidget(self.out_label)
        line.addWidget(self.out, 1)
        col.addLayout(line)
        self.note = QLabel(objectName="sub")
        self.note.setWordWrap(True)
        self.note.setMinimumHeight(34)
        col.addWidget(self.note)
        self.get_cable = QPushButton("VB-CABLE の配布ページを開く", objectName="mini")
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
            button = QPushButton(name)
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
            line.addWidget(QLabel(name, objectName="head"))
            line.addStretch()
            switch = Switch(f"{name}を使う", data[key])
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
            button = QPushButton(name, objectName="mini")
            button.setCheckable(True)
            button.clicked.connect(lambda _=False, v=values: self.use_preset(v))
            chips.addWidget(button, index // 2, index % 2)
            self.presets[name] = button
        row.addLayout(chips)
        row.addSpacing(8)
        knob(row, "mix", "大きさ", lambda v: f"{v}%")
        knob(row, "delay", "間隔", lambda v: f"{v / 1000:.2f}秒")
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
        head.addWidget(QLabel("効果音", objectName="head"))
        head.addStretch()
        add = QPushButton("音声ファイルを追加")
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
        row.addWidget(QLabel("音量", objectName="sub"))
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(self.store.data["clip_volume"])
        self.volume.setAccessibleName("効果音の音量")
        self.volume.valueChanged.connect(self.apply)
        row.addWidget(self.volume, 1)
        stop = QPushButton("全部止める")
        stop.clicked.connect(self.stop_sounds)
        row.addWidget(stop)
        col.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(QLabel("通話に流すとき、自分のイヤホンでも聞く", objectName="sub"), 1)
        self.monitor = Switch("自分のイヤホンでも聞く", self.store.data["monitor"])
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
        self.bypass = QPushButton("声の加工を一時停止")
        self.bypass.setCheckable(True)
        self.bypass.toggled.connect(self.apply)
        foot.addWidget(self.bypass)
        self.key_buttons = {}
        for name, title in (("key_bypass", "一時停止のキー"), ("key_stop", "効果音を止めるキー")):
            button = QPushButton(objectName="plain")
            button.clicked.connect(lambda _=False, n=name: self.assign(n))
            button.setProperty("title", title)
            foot.addWidget(button)
            self.key_buttons[name] = button
        foot.addStretch()
        foot.addWidget(QLabel(f"バージョン {VERSION}", objectName="sub"))
        self.check_button = QPushButton("更新を確認", objectName="plain")
        self.check_button.clicked.connect(self.manual_check)
        foot.addWidget(self.check_button)
        self.update_button = QPushButton()
        self.update_button.clicked.connect(self.start_update)
        self.update_button.hide()
        foot.addWidget(self.update_button)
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
            self.status.setText(f"音の機器を調べられませんでした: {error}")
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
        self.out_label.setText("自分用" if call else "聞く機器")
        self.get_cable.setVisible(call and self.cable is None)
        if not call:
            text = "イヤホンかヘッドホンで聞いてください。スピーカーだとハウリングします。"
        elif self.cable is None:
            text = "通話に流すには無料の「VB-CABLE」が必要です。入れて再起動してから、機器を調べ直してください。"
        else:
            text = f"Discordやゲームのマイクは「{audio.CABLE_OUT}」にします。停止中は声が届きません。"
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
            self.status.setText(f"調べ直せませんでした: {error}")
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
        chain.bypass = self.bypass.isChecked()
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
            self.stream = audio.Stream(self.chain, self.player, mic, out, monitor, self.ear)
            self.status.setText("")
        except Exception as error:
            self.status.setText("始められませんでした。別の機器を選ぶか、Windowsの設定でマイクを許可してください。"
                                f"（{error}）")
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
        self.main.setText("停止" if running else "開始")
        self.main.setProperty("running", "true" if running else "false")
        self.main.style().unpolish(self.main)
        self.main.style().polish(self.main)

    def tick(self):
        if self.stream and not self.stream.alive():
            self.stop()
            self.status.setText("機器との接続が切れました。「機器を調べ直す」を押してください。")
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
            empty = QLabel("mp3やmp4をここにドラッグするか、\n「音声ファイルを追加」で選びます。", objectName="sub")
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
            menu = QPushButton(item["key"]["name"] if item["key"] else "設定", objectName="plain")
            menu.clicked.connect(lambda _=False, i=item, b=menu: self.pad_menu(i, b))
            col.addWidget(pad)
            col.addWidget(menu)
            self.pads.addWidget(cell, index // 3, index % 3)
        for column in range(3):
            self.pads.setColumnStretch(column, 1)
        self.pads.setRowStretch((len(items) + 2) // 3, 1)

    def pad_menu(self, item, button):
        menu = QMenu(self)
        key = menu.addAction("キーを割り当てる")
        rename = menu.addAction("名前を変える")
        remove = menu.addAction("一覧から外す（ファイルは残る）")
        picked = menu.exec(button.mapToGlobal(button.rect().bottomLeft()))
        if picked == key:
            self.assign(item)
        elif picked == rename:
            text, ok = QInputDialog.getText(self, "名前を変える", "ボタンの名前", text=item["name"])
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
        paths, _ = QFileDialog.getOpenFileNames(self, "音声ファイルを選ぶ", "", f"音声・動画 ({pattern})")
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
        self.add_files([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])

    def play(self, item):
        if not self.stream:
            self.status.setText("効果音は「開始」を押してから流せます。")
            return
        path = item["path"]
        if path in self.cache:
            self.send(path, self.cache[path])
        elif not Path(path).is_file():
            self.status.setText(f"ファイルが見つかりません: {path}")
        elif path not in self.loading:
            self.loading.add(path)
            self.status.setText(f"読み込み中: {item['name']}")
            sounds.Loader(path, lambda data, reason: self.loaded(path, data, reason), self)

    def loaded(self, path, data, reason):
        self.loading.discard(path)
        if data is None:
            self.status.setText(f"読み込めませんでした: {reason}")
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
            self.status.setText("他のアプリが使っているため、効かないキーがあります。別のキーにしてください。")
        for name, button in self.key_buttons.items():
            key = self.store.data[name]
            button.setText(f"{button.property('title')}: {key['name'] if key else 'なし'}")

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
        self.check_button.setText("確認中")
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

    def start_update(self):
        if self.updating or not self.found:
            return
        self.updating = True
        self.update_button.setEnabled(False)
        self.update_button.setText("ダウンロード中")
        threading.Thread(target=self.fetch_update, daemon=True).start()

    def fetch_update(self):
        try:
            path = updater.download(self.found[1], self.found[2],
                                    lambda p: self.events.put(("progress", p)))
            self.events.put(("ready", path))
        except Exception as error:
            self.events.put(("failed", str(error)))

    def watch_update(self):
        while not self.events.empty():
            kind, value = self.events.get()
            if kind == "found":
                self.found = value
                self.update_button.setText(f"{value[0]} に更新する")
                self.update_button.show()
                self.check_button.hide()
            elif kind == "checked":
                self.check_button.setText(value)
                self.check_button.setEnabled(True)
            elif kind == "hotkey":
                self.hotkey(value)
            elif kind == "progress":
                self.update_button.setText(f"ダウンロード中 {value}%")
            elif kind == "ready":
                try:
                    subprocess.Popen([str(value), "/SILENT"])
                except OSError as error:
                    self.update_failed(str(error))
                else:
                    self.close()
                    return
            else:
                self.update_failed(value)

    def update_failed(self, reason):
        self.updating = False
        self.update_button.setEnabled(True)
        self.update_button.setText("もう一度更新する")
        QMessageBox.warning(self, APP_TITLE, f"更新できませんでした。\n{reason}")

    def closeEvent(self, event):
        self.timer.stop()
        self.hotkeys.stop()
        self.stop()
        self.store.save()
        event.accept()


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
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("mellowhq.Yamabiko")
    app = QApplication(sys.argv)
    server = claim_instance(f"mellowhq.Yamabiko.{getpass.getuser()}")
    if server is None:
        return
    app.setStyle("Fusion")
    font = QFont()
    font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)  # 文字の縁をなめらかに
    app.setFont(font)
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    app.setStyleSheet(STYLE)
    app.setWindowIcon(QIcon(str(APP_DIR / "icon.ico")))
    window = App(settings.Store())

    def show_again():
        while server.nextPendingConnection():
            window.showNormal()
            window.raise_()
            window.activateWindow()

    server.newConnection.connect(show_again)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
