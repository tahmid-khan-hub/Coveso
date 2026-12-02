# Shared state. Both the voice part and the gesture part read and write this.
state = {
    "mode": "browser",
    "listening": False,
    "sleeping": False,
    "last_command": "",
    "control_on": False,    # gesture control, starts OFF, F10 turns it on (gesture part)
    "last_gesture": "",     # last gesture seen (gesture part)
    "voice_count": 0, 
}