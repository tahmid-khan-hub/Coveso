import json, os, time

SETTINGS_PATH = "config/settings.json"

DEFAULTS = {
    "min_cutoff": 0.7, # pointer smoothing when the hand is slow
    "beta": 5.0, # pointer smoothing when the hand is fast
    "dead_px": 2, # ignore pointer moves smaller than this
    "min_conf": 0.8, # gesture confidence limit
    "pinch_votes": 2, # click- pinch in this many of the last 5 frames
    "votes": 3, # other gestures- this many of the last 5 frames
    "click_wait": 0.4, # seconds between two clicks
    "drag_time": 0.35, # hold pinch longer than this = drag
    "drag_release": 0.45, # while dragging, fingers more open than this = drop
    "scroll_gain": 1500, # bigger = faster scroll
    "sleep_enabled": True, # sleep mode on or off
    "sleep_after": 3.0, # seconds without a hand before sleep
    "disabled_commands": [], # voice commands turned off by the user
    "camera": 0, #camera number (0 = first camera)
    "mic_name": "", 
}


def load_settings():
    #Return the settings, missing or broken file = defaults.
    s = dict(DEFAULTS)
    try:
        with open(SETTINGS_PATH) as f:
            s.update(json.load(f))
    except (FileNotFoundError, json.JSONDecodeError, PermissionError):
        pass
    return s


def save_settings(s):
    # write the settings safely (write a temp file, then swap it in)
    os.makedirs(os.path.dirname(SETTINGS_PATH), exist_ok=True)
    tmp = SETTINGS_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(s, f, indent=2)
    for _ in range(5): # Windows: the file may be open in app.py for a moment
        try:
            os.replace(tmp, SETTINGS_PATH)
            return True
        except PermissionError:
            time.sleep(0.05)
    return False


def settings_time():
    # last time the settings file changed (0 if there is no file)
    try:
        return os.path.getmtime(SETTINGS_PATH)
    except OSError:
        return 0