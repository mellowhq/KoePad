import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from echo import RATE, Echo


def run(echo, signal, block=480):
    return np.concatenate([echo.process(signal[i:i + block]) for i in range(0, len(signal), block)])


def click(seconds=2):
    signal = np.zeros(RATE * seconds, np.float32)
    signal[0:48] = 0.5
    return signal


e = Echo(); e.delay_ms, e.feedback, e.mix = 200, 0.5, 0.6; e._delay, e._mix = 9600, 0.6
out = run(e, click())
first, second = np.abs(out[9500:9800]).max(), np.abs(out[19100:19400]).max()
assert np.isclose(out[0], 0.5) and 0.25 < first < 0.31 and 0.1 < second < 0.16, (first, second)
assert np.abs(out[100:9500]).max() == 0

e = Echo(); e.on = False; e._send = 0.0
assert np.allclose(run(e, click()), click()), "off = 素の声"

e = Echo(); e.feedback, e.mix = 0.85, 1.0
loud = run(e, np.random.default_rng(0).uniform(-1, 1, RATE * 3).astype(np.float32))
assert np.abs(loud).max() <= 1.0

e = Echo()
for i, d in enumerate((50, 1000, 300, 51)):
    e.delay_ms = d
    assert np.isfinite(run(e, click(1), block=(128, 1024, 4096, 7)[i])).all()

import time
e = Echo(); x = np.zeros(480, np.float32); t = time.perf_counter()
for _ in range(1000):
    e.process(x)
print("ok / 10msぶんの計算時間(ms):", round((time.perf_counter() - t), 3))

from effects import Chain

tone = (0.3 * np.sin(2 * np.pi * 220 * np.arange(RATE * 2) / RATE)).astype(np.float32)


def peak_hz(y):
    y = y[RATE:]
    return np.argmax(np.abs(np.fft.rfft(y * np.hanning(len(y))))) * RATE / len(y)


for semitones, expected in ((12, 440), (-12, 110), (7, 329.6)):
    c = Chain(); c.echo.on = False; c.echo._send = 0.0; c.semitones = semitones
    assert abs(peak_hz(run(c, tone)) - expected) < 35, (semitones, peak_hz(run(c, tone)))
for kind in ("phone", "radio", "robot"):
    c = Chain(); c.kind, c.noise, c.room, c.gain = kind, 50, 100, 300
    for block in (7, 480, 4096):
        assert np.isfinite(run(c, tone, block)).all()
c = Chain(); c.bypass = True; c.gain = 300
assert np.array_equal(run(c, tone), tone)
c = Chain(); c.echo.on = False; c.echo._send = 0.0; c.noise = 50
assert np.abs(run(c, tone * 0.01)[RATE:]).max() < 0.001, "小さい雑音は消える"
assert np.abs(run(c, tone)[RATE:]).max() > 0.28, "声は通る"
c = Chain(); c.semitones, c.kind, c.noise, c.room = 5, "phone", 30, 50
x = np.zeros(480, np.float32); t = time.perf_counter()
for _ in range(300):
    c.process(x)
print("全部入りで10msぶんの計算時間(ms):", round((time.perf_counter() - t) / 300 * 1000, 2))
