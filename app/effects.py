"""声の加工。マイクの音は ノイズカット→高さ→声の種類→音量→エコー→響き の順に通る"""
import numpy as np

from echo import RATE, Echo


class Gate:
    """しゃべっていない間の「サー」という音を小さくする"""

    def __init__(self):
        self.gain, self.hold = 1.0, 0

    def process(self, x, strength):
        threshold = strength / 100 * 0.05
        out = np.empty_like(x)
        for start in range(0, len(x), 240):
            part = x[start:start + 240]
            if np.sqrt(np.mean(part * part)) > threshold:
                self.hold = int(RATE * 0.2)
            else:
                self.hold = max(0, self.hold - len(part))
            target = 1.0 if self.hold else 0.05
            # 開くのは速く、閉じるのはゆっくり（言葉の頭と終わりが切れないように）
            new = self.gain + (target - self.gain) * (0.8 if target > self.gain else 0.06)
            out[start:start + 240] = part * np.linspace(self.gain, new, len(part), dtype=np.float32)
            self.gain = new
        return out


class Pitch:
    """読み出す速さを変えて、声の高さを上げ下げする"""
    WINDOW = 1440  # 30ミリ秒

    def __init__(self):
        self.buf = np.zeros(RATE, np.float32)
        self.pos, self.phase = 0, 0.0

    def process(self, x, semitones):
        n, size = len(x), len(self.buf)
        self.buf[(self.pos + np.arange(n)) % size] = x
        step = (1 - 2 ** (semitones / 12)) / self.WINDOW
        phase = self.phase + step * np.arange(n)
        out = np.zeros(n, np.float32)
        for offset in (0.0, 0.5):  # 2か所から読んで重ね、つなぎ目を目立たなくする
            p = (phase + offset) % 1.0
            at = self.pos + np.arange(n) - p * self.WINDOW - 2
            low = np.floor(at).astype(np.int64)
            frac = at - low
            value = self.buf[low % size] * (1 - frac) + self.buf[(low + 1) % size] * frac
            out += (value * np.sin(np.pi * p) ** 2).astype(np.float32)
        self.phase = (self.phase + step * n) % 1.0
        self.pos = (self.pos + n) % size
        return out


def bandpass(low, high, taps=401):
    t = np.arange(taps) - taps // 2
    lowpass = lambda f: 2 * f / RATE * np.sinc(2 * f / RATE * t)
    return ((lowpass(high) - lowpass(low)) * np.hamming(taps)).astype(np.float32)


class Kind:
    """電話・トランシーバー・ロボット"""
    FILTERS = {"phone": bandpass(300, 3400), "radio": bandpass(500, 2500)}

    def __init__(self):
        self.tail = np.zeros(400, np.float32)
        self.clock = 0

    def process(self, x, kind):
        joined = np.concatenate([self.tail, x])
        self.tail = joined[-400:]
        if kind in self.FILTERS:
            y = np.convolve(joined, self.FILTERS[kind], "valid")[-len(x):].astype(np.float32)
            return y if kind == "phone" else np.tanh(y * 5) * 0.45
        if kind == "robot":
            t = (self.clock + np.arange(len(x))) / RATE
            self.clock = (self.clock + len(x)) % RATE
            return (x * np.sin(2 * np.pi * 70 * t) * 1.4).astype(np.float32)
        return x


class Line:
    """少し前の音を取り出せる入れ物"""

    def __init__(self, delay):
        self.buf, self.pos = np.zeros(delay + 8, np.float32), 0
        self.delay = delay

    def read(self, n, extra=0):
        return self.buf[(self.pos - self.delay - extra + np.arange(n)) % len(self.buf)]

    def write(self, x):
        self.buf[(self.pos + np.arange(len(x))) % len(self.buf)] = x
        self.pos = (self.pos + len(x)) % len(self.buf)


class Reverb:
    """短い反射をたくさん重ねて、部屋で響いているようにする"""

    def __init__(self):
        self.combs = [Line(d) for d in (1557, 1617, 1801, 2053)]
        self.passes = [Line(d) for d in (556, 441)]

    def process(self, x, amount):
        out = np.empty_like(x)
        for start in range(0, len(x), 400):  # いちばん短い遅れより小さく区切る
            part = x[start:start + 400]
            n = len(part)
            wet = np.zeros(n, np.float32)
            for line in self.combs:
                delayed = (line.read(n) + line.read(n, 1) + line.read(n, 2) + line.read(n, 3)) / 4
                line.write(part + delayed * 0.82)
                wet += delayed
            wet *= 0.25
            for line in self.passes:
                delayed = line.read(n)
                middle = wet + delayed * 0.5
                line.write(middle)
                wet = delayed - middle * 0.5
            out[start:start + 400] = part + wet * (amount / 100)
        return out


class Chain:
    def __init__(self):
        self.echo, self.gate, self.pitch = Echo(), Gate(), Pitch()
        self.voice_kind, self.reverb = Kind(), Reverb()
        self.noise = 0        # 0 は切
        self.semitones = 0
        self.kind = "normal"
        self.gain = 100       # %
        self.room = 0         # 響き。0 は切
        self.bypass = False   # まとめて切る

    def process(self, x):
        if self.bypass:
            return x
        if self.noise:
            x = self.gate.process(x, self.noise)
        if self.semitones:
            x = self.pitch.process(x, self.semitones)
        x = self.voice_kind.process(x, self.kind)
        x = x * (self.gain / 100)
        x = self.echo.process(x)
        if self.room:
            x = self.reverb.process(x, self.room)
        return x

    def reset(self):
        """前に溜まった音が残らないようにする"""
        self.echo.buf[:] = 0
        self.reverb = Reverb()
        self.pitch = Pitch()
