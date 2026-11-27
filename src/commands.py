import subprocess
import pyautogui
from state import state

pyautogui.PAUSE = 0


def stop_listening():
    state["listening"] = False
    print("LISTENING: OFF")


def set_mode(name):
    def _set():
        state["mode"] = name
        print("MODE:", name)
    return _set


def open_app(cmd):
    return lambda: subprocess.Popen(f"start {cmd}", shell=True)


ACTIONS = {
    # scrolling and slides
    "scroll down":        lambda: pyautogui.scroll(-600),
    "scroll up":          lambda: pyautogui.scroll(600),
    "next slide":         lambda: pyautogui.press("right"),
    "previous slide":     lambda: pyautogui.press("left"),
    # media
    "play video":         lambda: pyautogui.press("playpause"),
    "pause video":        lambda: pyautogui.press("playpause"),
    "volume up":          lambda: pyautogui.press("volumeup"),
    "volume down":        lambda: pyautogui.press("volumedown"),
    "mute":               lambda: pyautogui.press("volumemute"),
    # mouse
    "double click":       lambda: pyautogui.doubleClick(),
    # browser
    "go back":            lambda: pyautogui.hotkey("alt", "left"),
    "go forward":         lambda: pyautogui.hotkey("alt", "right"),
    "next tab":           lambda: pyautogui.hotkey("ctrl", "tab"),
    "previous tab":       lambda: pyautogui.hotkey("ctrl", "shift", "tab"),
    # browser extras
    "zoom in":            lambda: pyautogui.hotkey("ctrl", "="),
    "zoom out":           lambda: pyautogui.hotkey("ctrl", "-"),
    "full screen":        lambda: pyautogui.press("f11"),
    "refresh page":       lambda: pyautogui.press("f5"),
    # modes
    "browser mode":       set_mode("browser"),
    "slides mode":        set_mode("slides"),
    "video mode":         set_mode("video"),
    # slides
    "start presentation": lambda: pyautogui.press("f5"),
    "end presentation":   lambda: pyautogui.press("esc"),
    # apps
    "open chrome":        open_app("chrome"),
    "open notes":         open_app("notepad"),
    "open files":         open_app("explorer"),
    # system
    "take screenshot":    lambda: pyautogui.hotkey("win", "shift", "s"),
    # windows
    "switch window":      lambda: pyautogui.hotkey("alt", "tab"),
    "show desktop":       lambda: pyautogui.hotkey("win", "d"),
    "stop listening":     stop_listening,
}

COMMANDS = list(ACTIONS.keys())


def find_command(text):
    """Return the one command inside text (extra words allowed), else None.
    If two or more commands are found, it is unclear, so return None."""
    words = text.split()
    found = []
    for c in COMMANDS:
        cw = c.split()
        for i in range(len(words) - len(cw) + 1):
            if words[i:i + len(cw)] == cw:   # whole words only
                found.append(c)
                break
    return found[0] if len(found) == 1 else None


def run_command(text):
    """The one function your friend will call."""
    if text in ACTIONS:
        ACTIONS[text]()
        state["last_command"] = text
        return True
    return False