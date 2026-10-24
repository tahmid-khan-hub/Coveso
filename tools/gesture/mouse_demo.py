import cv2, time, os, sys
from collections import deque
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision
import pyautogui
from pynput import keyboard
from gestures_rules import rule_gesture

RUN_NAME = sys.argv[1] if len(sys.argv) > 1 else "run1"

## settings ##
MARGIN_X, MARGIN_TOP, MARGIN_BOTTOM = 0.15, 0.15, 0.30
SMOOTH_MIN, SMOOTH_MAX, FAST_DIST, DEAD_ZONE = 0.10, 0.60, 300, 3
CLICK_WAIT = 0.4 # seconds between clicks
PINCH_FRAMES = 3 # pinch must hold this many frames before a click
PINCH_BACK = 0.25 # on click, go back to where the pointer was this long ago
SCROLL_GAIN = 1500 # bigger = faster scroll
SCROLL_DEAD = 0.004 # ignore tiny finger movement (0-1 units)

pyautogui.PAUSE = 0
pyautogui.FAILSAFE = True
SW, SH = pyautogui.size()

## emergency stop: f10 = on/off, esc = quit ##
control_on, running = True, True
def on_press(key):
    global control_on, running
    if key == keyboard.Key.f10:
        control_on = not control_on
    elif key == keyboard.Key.esc:
        running = False
keyboard.Listener(on_press=on_press).start()

def clamp(v, lo, hi):
    return min(max(v, lo), hi)

cur_x, cur_y = SW/2, SH/2
history = deque(maxlen=60) # (time, x, y) of the pointer

def move_cursor(ix, iy, now):
    global cur_x, cur_y

    # convert the finger's X and Y positions into positions within the usable camera area (0 to 1)
    nx = clamp( (ix - MARGIN_X) / (1 - 2 * MARGIN_X), 0, 1 )
    ny = clamp( (iy - MARGIN_TOP) / (1 - MARGIN_TOP - MARGIN_BOTTOM), 0, 1 )

    # convert the normalized positions into screen pixels. tx, ty = where the cursor should go. keep the target 5 pixels away from the screen edges.
    tx = clamp(nx * SW, 5, SW - 5)
    ty = clamp(ny * SH, 5, SH - 5)

    # calculate the distance between the current cursor position and the target
    d = ((tx - cur_x) ** 2 + (ty - cur_y) ** 2) ** 0.5

    # ignore tiny movements to prevent cursor shaking.
    if d >= DEAD_ZONE:
        # calculate the smoothing factor.
        # If the target is nearby, move a smaller percentage, if the target is far away, move a larger percentage.
        s = SMOOTH_MIN + ( SMOOTH_MAX - SMOOTH_MIN ) * min(d / FAST_DIST, 1)
        # move the cursor partway toward the target.
        cur_x += (tx - cur_x) * s
        cur_y += (ty - cur_y) * s
        # move the actual computer mouse cursor
        pyautogui.moveTo(cur_x, cur_y)
    # save the current cursor position and time.
    history.append((now, cur_x, cur_y))

def restore_old_position(now):
    # the pointer slides while the fingers close, so go back a little
    global cur_x, cur_y
    for t, x, y in history:
        if now - t <= PINCH_BACK:
            cur_x, cur_y = x, y
            pyautogui.moveTo(x, y)
            return

options = vision.HandLandmarkerOptions(
    base_options=mp_python.BaseOptions(model_asset_path="models/hand_landmarker.task"),
    running_mode=vision.RunningMode.VIDEO, num_hands=1,
    min_hand_detection_confidence=0.7,
    min_hand_presence_confidence=0.7,
    min_tracking_confidence=0.6)
detector = vision.HandLandmarker.create_from_options(options)

cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

