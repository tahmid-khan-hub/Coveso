import subprocess
import pyautogui
from state import state

pyautogui.PAUSE = 0


def stop_listening():
    state["listening"] = False
    print("LISTENING: OFF")


ACTIONS = {
    "scroll down":    lambda: pyautogui.scroll(-600),
    "scroll up":      lambda: pyautogui.scroll(600),
    "next slide":     lambda: pyautogui.press("right"),
    "previous slide": lambda: pyautogui.press("left"),
    "play video":     lambda: pyautogui.press("playpause"),
    "pause video":    lambda: pyautogui.press("playpause"),
    "volume up":      lambda: pyautogui.press("volumeup"),
    "volume down":    lambda: pyautogui.press("volumedown"),
    "open chrome":    lambda: subprocess.Popen("start chrome", shell=True),
    "stop listening": stop_listening,
}

COMMANDS = list(ACTIONS.keys())


def run_command(text):
    """The one function your friend will call."""
    if text in ACTIONS:
        ACTIONS[text]()
        return True
    return False