"""エコーの計算。声をいったん溜めて、少し遅らせて小さくしながら何度も返す"""
import numpy as np

RATE = 48000
SMOOTH = 8  # 返ってくる声の高い音を少し丸めて、耳に刺さらないようにする


class Echo:
    def __init__(self, rate=RATE):
        self.rate = rate
        self.buf = np.zeros(rate * 3, dtype=np.float32)
        self.pos = 0
        self.delay_ms, self.feedback, self.mix, self.on = 180, 0.35, 0.45, True
        self._delay = self._samples()
        self._mix, self._send = self.mix, 1.0

    def _samples(self):
        return int(self.rate * min(1000, max(50, self.delay_ms)) / 1000)

    def _read(self, delay, n):
        index = (self.pos - delay + np.arange(-(SMOOTH - 1), n)) % len(self.buf)
        return np.convolve(self.buf[index], np.full(SMOOTH, 1 / SMOOTH, np.float32), "valid")

    def process(self, voice):
        """1ch の音を受け取り、エコーを足した音を返す"""
        out = np.empty_like(voice)
        step = int(self.rate * 0.02)  # 最短の遅れより小さく区切る
        for start in range(0, len(voice), step):
            out[start:start + step] = self._chunk(voice[start:start + step])
        return out

    def _chunk(self, x):
        n = len(x)
        delay = self._samples()
        wet = self._read(self._delay, n)
        if delay != self._delay:  # つまみを動かしたときのプチッという音を防ぐ
            fade = np.linspace(0, 1, n, dtype=np.float32)
            wet = wet * (1 - fade) + self._read(delay, n) * fade
            self._delay = delay
        send_to, mix_to = (1.0 if self.on else 0.0), self.mix
        send = np.linspace(self._send, send_to, n, dtype=np.float32)
        mix = np.linspace(self._mix, mix_to, n, dtype=np.float32)
        self._send, self._mix = send_to, mix_to
        index = (self.pos + np.arange(n)) % len(self.buf)
        # 切っている間は新しい声を溜めない（残った響きは自然に消える）
        self.buf[index] = x * send + wet * min(0.85, self.feedback)
        self.pos = (self.pos + n) % len(self.buf)
        return limit(x + wet * mix)


def limit(y, knee=0.9):
    """大きすぎる音は、割れないようになだらかに抑える"""
    over = np.abs(y) > knee
    if over.any():
        y = y.copy()
        y[over] = np.sign(y[over]) * (knee + (1 - knee) * np.tanh((np.abs(y[over]) - knee) / (1 - knee)))
    return y
