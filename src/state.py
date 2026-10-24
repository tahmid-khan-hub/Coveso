# Shared state. Both the voice part and the gesture part read and write this.
state = {
    "mode": "browser",
    "listening": False,
    "sleeping": False,
    "last_command": "",
}