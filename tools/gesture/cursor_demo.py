import cv2, time, pyautogui
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision
from pynput import keyboard

## settings ##
MARGIN_X = 0.15 # left and right margin
MARGIN_TOP = 0.15 # top margin
MARGIN_BOTTOM = 0.30 # bigger, so you do not need to go low
SMOOTH_MIN = 0.10 # slow movement: very smooth
SMOOTH_MAX = 0.60 # fast movement: quick
FAST_DIST = 300 # pixels. At this distance, use SMOOTH_MAX
DEAD_ZONE = 3 # pixels. Ignore smaller moves
pyautogui.PAUSE = 0 # Removes PyAutoGUI's automatic delay after calls
pyautogui.FAILSAFE = True # Enables the top-left-corner emergency failsafe
SW, SH = pyautogui.size() # Gets screen's width and height in pixels
cur_x, cur_y = SW/2, SH/2 # Initializes the cursor's tracked position at the screen center

## emergency stop: f10 = on/off, esc = quit ##
control_on, running = True, True # Initializes mouse control and the program as active
def on_press(key):
    global control_on, running # Allows the function to modify the global variables
    if key == keyboard.Key.f10:
        control_on = not control_on # Reverses the mouse-control state
    elif key == keyboard.Key.esc:
        running = False # Signals the main loop to stop
keyboard.Listener(on_press=on_press).start() # Starts listening for keyboard input

def move_cursor(ix, iy):
    global cur_x, cur_y
    # nx, ny = Adjust coordinates for the margin and clamp them to 0–1
    nx = min(max((ix - MARGIN_X) / (1 - 2 * MARGIN_X), 0), 1)
    ny = min(max((iy - MARGIN_TOP) / (1 - MARGIN_TOP - MARGIN_BOTTOM), 0), 1)
    # Convert normalized coordinates into screen pixels and keep them five pixels inside the edges
    tx = min(max(nx * SW, 5), SW - 5)
    ty = min(max(ny * SH, 5), SH - 5)
    # Smooth the movement toward the target
    dx, dy = tx - cur_x, ty - cur_y
    dist = (dx**2 + dy**2) ** 0.5
    if dist < DEAD_ZONE:
        return # hand is still, do nothing

    # far target = less smoothing, near target = more smoothing
    t = min(dist / FAST_DIST, 1)
    smooth = SMOOTH_MIN + (SMOOTH_MAX - SMOOTH_MIN) * t

    cur_x += dx * smooth
    cur_y += dy * smooth
    pyautogui.moveTo(cur_x, cur_y) # Moves the actual mouse cursor

## hand landmarker (Tasks API) ##
options = vision.HandLandmarkerOptions(base_options=mp_python.BaseOptions(model_asset_path="models/hand_landmarker.task"), running_mode=vision.RunningMode.VIDEO, num_hands=1)
detector = vision.HandLandmarker.create_from_options(options)

cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
while running:
    ok, frame = cap.read()
    if not ok:
        break
    frame = cv2.flip(frame, 1)
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    result = detector.detect_for_video(img, int(time.time() * 1000))
    if result.hand_landmarks:
        lm = result.hand_landmarks[0]
        if control_on:
            move_cursor(lm[8].x, lm[8].y)
    cv2.putText(frame, "CONTROL ON" if control_on else "CONTROL OFF", (10, 30),
    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0) if control_on else (0, 0, 255), 2)
    cv2.imshow("cursor", frame)
    cv2.waitKey(1)
cap.release()
cv2.destroyAllWindows()