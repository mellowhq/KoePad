"""設定をファイルに覚えておく"""
import copy
import json
import os
from pathlib import Path

DEFAULTS = {
    "mic": "", "out": "", "call": True, "kind": "normal",
    "pitch": 0, "pitch_on": False,
    "mix": 45, "delay": 180, "feedback": 35, "echo_on": True,
    "reverb": 40, "reverb_on": False,
    "noise": 30, "noise_on": False,
    "gain": 100, "gain_on": False,
    "clip_volume": 80, "monitor": True,
    "sounds": [], "key_bypass": None, "key_stop": None,
    "theme": "system", "accent": "#f06a9b", "lang": "auto", "tray": False, "tray_told": False,
    "auto_start": False, "on_top": False, "check_updates": True, "latency": "low",
}
RANGES = {"pitch": (-12, 12), "delay": (50, 1000), "feedback": (0, 85), "mix": (0, 100),
          "reverb": (0, 100), "noise": (0, 100), "gain": (50, 300), "clip_volume": (0, 100)}
CHOICES = {"kind": ("normal", "phone", "radio", "robot"), "theme": ("system", "dark", "light"),
           "lang": ("auto", "ja", "en"), "latency": ("low", "stable")}


def default_path():
    root = Path(os.environ.get("APPDATA") or Path.home())
    path, old = root / "KoePad" / "settings.json", root / "Yamabiko" / "settings.json"
    if not path.exists() and old.exists():  # 名前を変える前の設定を引き継ぐ
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(old.read_bytes())
        except OSError:
            return old
    return path


def valid_key(key):
    return key is None or (isinstance(key, dict) and type(key.get("mod")) is int
                           and type(key.get("vk")) is int and isinstance(key.get("name"), str))


def valid(name, value):
    if name.startswith("key_"):
        return valid_key(value)
    if type(value) is not type(DEFAULTS[name]):
        return False
    if name in CHOICES:
        return value in CHOICES[name]
    if name == "accent":
        return len(value) == 7 and value[0] == "#" and all(c in "0123456789abcdefABCDEF" for c in value[1:])
    if name == "sounds":
        return all(isinstance(s, dict) and isinstance(s.get("path"), str)
                   and isinstance(s.get("name"), str) and valid_key(s.get("key")) for s in value)
    low, high = RANGES.get(name, (None, None))
    return low is None or low <= value <= high


class Store:
    def __init__(self, path=None):
        self.path = Path(path or default_path())
        self.data = copy.deepcopy(DEFAULTS)
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
            self.data.update({k: v for k, v in saved.items() if k in DEFAULTS and valid(k, v)})
        except (OSError, ValueError, AttributeError):
            pass  # ファイルがない・壊れているときは初期設定で始める

    def save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp = self.path.with_suffix(".tmp")
            temp.write_text(json.dumps(self.data, ensure_ascii=False), encoding="utf-8")
            temp.replace(self.path)
        except OSError:
            pass
