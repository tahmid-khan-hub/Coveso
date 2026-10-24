import cv2
from state import state

GREEN = (0, 200, 0)
GREY = (150, 150, 150)
RED = (0, 0, 220)
WHITE = (255, 255, 255)


def draw_status(frame):
    """Draw the system status on a camera frame. Returns the frame."""
    listening = state.get("listening", False)
    sleeping = state.get("sleeping", False)
    control_on = state.get("control_on", True)

    if not control_on:
        label, color = "CONTROL OFF", RED
    elif sleeping:
        label, color = "SLEEPING", GREY
    else:
        label, color = "ACTIVE", GREEN

    lines = [
        (label, color),
        (f"Mode: {state.get('mode', 'browser')}", WHITE),
        (f"Voice: {'LISTENING' if listening else 'OFF'}",
         GREEN if listening else GREY),
        (f"Last command: {state.get('last_command') or '-'}", WHITE),
    ]
    gesture = state.get("last_gesture")      # written by the gesture part
    if gesture:
        lines.append((f"Gesture: {gesture}", WHITE))

    cv2.rectangle(frame, (0, 0), (340, 15 + 30 * len(lines)), (0, 0, 0), -1)
    y = 28
    for text, c in lines:
        cv2.putText(frame, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.65, c, 2)
        y += 30
    return frame