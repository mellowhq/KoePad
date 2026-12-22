"""マイクと出力先をつなぐ部分"""
import sys

import numpy as np
import sounddevice as sd

from echo import RATE, limit

CABLE_IN = "CABLE Input"    # 仮想ケーブルの入口（こちらが音を流す先）
CABLE_OUT = "CABLE Output"  # 仮想ケーブルの出口（Discordがマイクとして使う）


def devices():
    """(マイク一覧, 出力一覧, 既定のマイク, 既定の出力)。一覧は (番号, 名前)"""
    apis = sd.query_hostapis()
    wasapi = next((i for i, a in enumerate(apis) if "WASAPI" in a["name"]), None)
    api = wasapi if wasapi is not None else sd.default.hostapi
    found = [(i, d) for i, d in enumerate(sd.query_devices()) if d["hostapi"] == api]
    inputs = [(i, d["name"]) for i, d in found if d["max_input_channels"] > 0]
    outputs = [(i, d["name"]) for i, d in found if d["max_output_channels"] > 0]
    name = lambda i: sd.query_devices(i)["name"] if i >= 0 else ""
    return inputs, outputs, name(apis[api]["default_input_device"]), name(apis[api]["default_output_device"])


def rescan():
    """後から挿した機器を見つけるために、調べ直す（音を止めてから呼ぶ）"""
    sd._terminate()
    sd._initialize()


def wasapi(device):
    """Windowsでは、機器ごとの音の細かさの違いを自動で合わせる設定にする"""
    api = sd.query_hostapis(sd.query_devices(device)["hostapi"])["name"]
    return sd.WasapiSettings(auto_convert=True) if sys.platform == "win32" and "WASAPI" in api else None


class Stream:
    def __init__(self, chain, player, mic, out, monitor=None, monitor_player=None, stable=False):
        self.chain, self.player, self.level = chain, player, 0.0
        self.monitor, self.monitor_player = None, monitor_player
        channels = (min(2, sd.query_devices(mic)["max_input_channels"]),
                    min(2, sd.query_devices(out)["max_output_channels"]))
        extra = (wasapi(mic), wasapi(out))
        error = None
        for latency in (("high",) if stable else ("low", "high")):  # 速い設定がだめな機器では、安定する設定にする
            try:
                self.stream = sd.Stream(samplerate=RATE, device=(mic, out), channels=channels,
                                        dtype="float32", latency=latency,
                                        extra_settings=extra if any(extra) else None,
                                        callback=self.callback)
                self.stream.start()
                break
            except sd.PortAudioError as e:
                error = e
        else:
            raise error
        if monitor is not None:  # 効果音を自分のイヤホンにも流す
            try:
                self.monitor = sd.OutputStream(
                    samplerate=RATE, device=monitor, dtype="float32",
                    channels=min(2, sd.query_devices(monitor)["max_output_channels"]),
                    extra_settings=wasapi(monitor), callback=self.monitor_callback)
                self.monitor.start()
            except sd.PortAudioError:
                self.monitor = None  # 自分用が開けなくても、通話には流す

    def callback(self, indata, outdata, frames, time, status):
        voice = np.ascontiguousarray(indata.mean(axis=1), dtype=np.float32)
        self.level = max(self.level, float(np.abs(voice).max(initial=0)))
        outdata[:] = limit(self.chain.process(voice) + self.player.mix(frames))[:, None]

    def monitor_callback(self, outdata, frames, time, status):
        outdata[:] = limit(self.monitor_player.mix(frames))[:, None]

    def take_level(self):
        level, self.level = self.level, 0.0
        return level

    def alive(self):
        return self.stream.active

    def close(self):
        for stream in (self.stream, self.monitor):
            if stream:
                stream.abort()
                stream.close()
