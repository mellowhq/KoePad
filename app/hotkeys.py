"""ゲーム中でも効くショートカットキー（Windows標準の RegisterHotKey を使う）"""
import ctypes
import sys
import threading


class Hotkeys:
    def __init__(self, pressed):
        self.pressed = pressed
        self.thread = self.thread_id = None

    def start(self, keys):
        """keys は {名札: {"mod", "vk"}}。登録できなかった名札の集まりを返す"""
        self.stop()
        if not keys or sys.platform != "win32":
            return set()
        ready, failed = threading.Event(), set()

        def run():
            from ctypes import wintypes
            user32 = ctypes.windll.user32
            msg = wintypes.MSG()
            user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)
            self.thread_id = ctypes.windll.kernel32.GetCurrentThreadId()
            tags = {}
            for number, (tag, key) in enumerate(keys.items(), 1):
                # 0x4000 = 押しっぱなしで何度も反応させない
                if user32.RegisterHotKey(None, number, key["mod"] | 0x4000, key["vk"]):
                    tags[number] = tag
                else:
                    failed.add(tag)
            ready.set()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == 0x0312 and msg.wParam in tags:  # WM_HOTKEY
                    self.pressed(tags[msg.wParam])
            for number in tags:
                user32.UnregisterHotKey(None, number)

        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()
        ready.wait(2)
        return failed

    def stop(self):
        if self.thread and self.thread.is_alive():
            ctypes.windll.user32.PostThreadMessageW(self.thread_id, 0x0012, 0, 0)  # WM_QUIT
            self.thread.join(2)
        self.thread = None
