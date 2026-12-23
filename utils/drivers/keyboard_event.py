import time

import win32api
import win32con
from pynput.keyboard import Controller as KeyboardController
from pynput.keyboard import Key as KeyboardKey

# 特殊键名映射，避免 pynput 收到字符串时抛异常或行为异常
_KEY_MAP = {
    "space": KeyboardKey.space,
    "caps": KeyboardKey.caps_lock,
    "alt": KeyboardKey.alt,
    "alt_l": KeyboardKey.alt_l,
    "alt_r": KeyboardKey.alt_r,
    "shift": KeyboardKey.shift,
    "shift_l": KeyboardKey.shift_l,
    "shift_r": KeyboardKey.shift_r,
    "ctrl": KeyboardKey.ctrl,
    "ctrl_l": KeyboardKey.ctrl_l,
    "ctrl_r": KeyboardKey.ctrl_r,
    "esc": KeyboardKey.esc,
    "enter": KeyboardKey.enter,
    "tab": KeyboardKey.tab,
    "backspace": KeyboardKey.backspace,
}


class KeyboardEvent:
    def __init__(self):
        self.keyboard = KeyboardController()

    @staticmethod
    def translate_key(key_name: str):
        """
        转换key，支持特殊键名映射
        """
        return _KEY_MAP.get(key_name, key_name)

    @staticmethod
    def tap_escape(hold: float):
        """按一下 ESC（按下 hold 秒后抬起）。

        [Linux 云游戏适配] 原实现走 win32api.keybd_event，在 Linux 下被 shim 拦成
        xdotool，每次 fork 两个进程（30~80ms 进程启动抖动），会叠进 back_to_main
        的高频 ESC 循环节奏里。键盘 XTEST 可传进云游戏，这里统一改走 pynput，
        与 press_key/release_key 同一条注入路径，消除抖动。
        """
        KeyboardEvent.press_key("esc")
        try:
            time.sleep(hold)
        finally:
            KeyboardEvent.release_key("esc")

    @staticmethod
    def press_key(key_name: str):
        """按下不放。用于需要持续按住的方向键与 Shift。"""
        KeyboardController().press(KeyboardEvent.translate_key(key_name))

    @staticmethod
    def release_key(key_name: str):
        """释放按键。"""
        KeyboardController().release(KeyboardEvent.translate_key(key_name))

    @staticmethod
    def keyboard_press(key_name: str, delay: float = 0):
        """
        按下键盘后延迟抬起
        使用 try/finally 保证按键一定会被释放，避免异常导致按键卡住
        """
        key_name = KeyboardEvent.translate_key(key_name)
        controller = KeyboardController()
        try:
            controller.press(key_name)
            time.sleep(delay)
        finally:
            controller.release(key_name)
