"""効果音（mp3・mp4など）の読み込みと再生"""
import threading

import numpy as np
from PySide6.QtCore import QObject, QUrl
from PySide6.QtMultimedia import QAudioDecoder, QAudioFormat

from echo import RATE

LIMIT = RATE * 60 * 5  # 1つにつき5分まで
TYPES = (".mp3", ".mp4", ".wav", ".m4a", ".ogg", ".flac", ".aac", ".webm", ".mov")


class Loader(QObject):
    """ファイルの音を取り出して、done(データ, 失敗の理由) を呼ぶ"""

    def __init__(self, path, done, parent=None):
        super().__init__(parent)
        self.done, self.parts, self.size = done, [], 0
        fmt = QAudioFormat()
        fmt.setSampleRate(RATE)
        fmt.setChannelCount(1)
        fmt.setSampleFormat(QAudioFormat.SampleFormat.Float)
        self.decoder = QAudioDecoder(self)
        self.decoder.setAudioFormat(fmt)
        self.decoder.bufferReady.connect(self.read)
        self.decoder.finished.connect(self.finish)
        self.decoder.error.connect(lambda *_: self.fail(self.decoder.errorString()))
        self.decoder.setSource(QUrl.fromLocalFile(path))
        self.decoder.start()

    def read(self):
        buffer = self.decoder.read()
        if not buffer.isValid() or self.done is None:
            return
        data = np.frombuffer(bytes(buffer.constData()), dtype=np.float32).copy()
        self.parts.append(data)
        self.size += len(data)
        if self.size >= LIMIT:
            self.decoder.stop()
            self.finish()

    def finish(self):
        if not self.parts:
            self.fail("音が入っていないファイルです")
        else:
            self.report(np.concatenate(self.parts)[:LIMIT], "")

    def fail(self, reason):
        self.report(None, reason or "読み込めない形式です")

    def report(self, data, reason):
        done, self.done = self.done, None
        if done:
            done(data, reason)
            self.deleteLater()


class Player:
    def __init__(self):
        self.playing = {}  # 名札 → [音, 今の位置]
        self.volume = 0.8
        self.lock = threading.Lock()

    def play(self, tag, data):
        with self.lock:
            self.playing[tag] = [data, 0]  # 同じボタンをもう一度押すと最初から

    def stop(self):
        with self.lock:
            self.playing.clear()

    def mix(self, n):
        out = np.zeros(n, np.float32)
        with self.lock:
            for tag, item in list(self.playing.items()):
                part = item[0][item[1]:item[1] + n]
                out[:len(part)] += part
                item[1] += n
                if item[1] >= len(item[0]):
                    del self.playing[tag]
        return out * self.volume
