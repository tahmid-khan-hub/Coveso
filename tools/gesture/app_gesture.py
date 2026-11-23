import cv2, time, joblib, sys, os, signal
import numpy as np
import mediapipe as mp
import pyautogui
from collections import deque, Counter
from pynput import keyboard
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision
from features import full_features, get_features

RUN_NAME = sys.argv[1] if len(sys.argv) > 1 else "run1"

MIN_CONF = 0.8 # click and scroll need this
MOVE_CONF = 0.5 # moving the cursor is harmless, so lower
VOTES = 3 # scroll: 3 of last 5 frames
PINCH_VOTES = 2 # click: 2 of last 5 frames
CLICK_WAIT = 0.4
MARGIN_X, MARGIN_TOP, MARGIN_BOTTOM = 0.15, 0.20, 0.37
SCROLL_GAIN, DEAD_ZONE = 1500, 0.003
PINCH_BACK = 0.35 # on click, go back to where the pointer was this long ago
PINCH_LOCK = 0.5 # pointer stops when thumb-index ratio is below this
DEAD_PX = 2 # ignore pointer moves smaller than this (pixels)
DRAG_TIME = 0.35 # hold pinch longer than this = drag
DRAG_RELEASE = 0.45 # while dragging, fingers more open than this = drop

pyautogui.PAUSE = 0
pyautogui.FAILSAFE = True
SW, SH = pyautogui.size()

control_on = False # starts OFF. Press F10 to turn on.
running = True
reset_counts = False

def toggle_control():
    global control_on
    control_on = not control_on

def reset():
    global reset_counts
    reset_counts = True

def quit_app():
    global running
    running = False

# Ctrl+C in the terminal also quits safely (results are still saved)
signal.signal(signal.SIGINT, lambda sig, frame: quit_app())

keyboard.GlobalHotKeys({
    "<f10>": toggle_control,
    "<f8>": reset,
    "<ctrl>+<shift>+q": quit_app,
}).start()

class OneEuro:
    def __init__(self, mincutoff=0.7, beta=5.0, dcutoff=1.0):
        self.mc, self.beta, self.dc = mincutoff, beta, dcutoff
        self.x = self.dx = self.t = None
    @staticmethod
    def alpha(cutoff, dt):
        tau = 1 / (2 * np.pi * cutoff)
        return 1 / (1 + tau / dt)
    def __call__(self, x, t):
        if self.t is None:
            self.x, self.dx, self.t = x, 0.0, t
            return x
        dt = max(t - self.t, 1e-3)
        a = self.alpha(self.dc, dt)
        self.dx = a * ((x - self.x) / dt) + (1 - a) * self.dx
        a = self.alpha(self.mc + self.beta * abs(self.dx), dt)
        self.x = a * x + (1 - a) * self.x
        self.t = t
        return self.x

fx, fy = OneEuro(), OneEuro()

history = deque(maxlen=60) # (time, x, y) of the pointer

cur_x, cur_y = SW / 2, SH / 2

def move_cursor(ix, iy, t):
    global cur_x, cur_y
    sx, sy = fx(ix, t), fy(iy, t)
    nx = min(max((sx - MARGIN_X) / (1 - 2 * MARGIN_X), 0), 1)
    ny = min(max((sy - MARGIN_TOP) / (1 - MARGIN_TOP - MARGIN_BOTTOM), 0), 1)
    tx = min(max(nx * SW, 5), SW - 5)
    ty = min(max(ny * SH, 5), SH - 5)
    if np.hypot(tx - cur_x, ty - cur_y) >= DEAD_PX:
        cur_x, cur_y = tx, ty
        pyautogui.moveTo(tx, ty)
    history.append((t, cur_x, cur_y))

def restore_old_position(now):
    # the pointer slides while the fingers close, so go back a little
    for t, x, y in history:
        if now - t <= PINCH_BACK:
            pyautogui.moveTo(x, y)
            return

model = joblib.load("models/gesture_model.joblib")
model.set_params(n_jobs=1) # fast single-row prediction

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
cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))

recent = deque(maxlen=5)
final, prev_final = "no_action", "no_action"
last_click, last_scroll_y = 0, None
pinch_start, dragging, drag_count = None, False, 0
click_count, scroll_count, delays = 0, 0, []
count_start = time.time()
proc_ms = 0.0
start, last = time.time(), time.time()

while running:
    ok, frame = cap.read()
    if not ok:
        break
    t_frame = time.time()
    frame = cv2.flip(frame, 1)
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    t0 = time.time()
    result = detector.detect_for_video(img, int((t0 - start) * 1000))

    L = result.hand_landmarks[0] if result.hand_landmarks else None
    text, color, label, raw, conf = "no hand", (0, 255, 255), "no_action", None, 0.0
    if L:
        probs = model.predict_proba([full_features(get_features(L))])[0]
        best = probs.argmax()
        raw, conf = model.classes_[best], probs[best]
        text = f"{raw}  {conf:.2f}"
        if conf >= MIN_CONF:
            color, label = (0, 255, 0), raw
        else:
            color = (0, 0, 255)
    proc_ms = proc_ms * 0.9 + (time.time() - t0) * 1000 * 0.1

    # voting
    recent.append(label)
    c = Counter(recent)
    if c["pinch"] >= PINCH_VOTES and label == "pinch":
        final = "pinch"
    else:
        top, n = c.most_common(1)[0]
        final = top if n >= VOTES else "no_action"

    now = time.time()
    if reset_counts:
        click_count, scroll_count, drag_count, delays = 0, 0, 0, []
        count_start = now
        reset_counts = False

    # actions
    if control_on and L:
        hand = np.hypot(L[0].x - L[9].x, L[0].y - L[9].y) or 1e-6
        pinch_ratio = np.hypot(L[4].x - L[8].x, L[4].y - L[8].y) / hand

        # pinch: short = click, long = drag
        if dragging:
            # while dragging, trust the finger distance, not the model.
            # the model may say fist or no_action while the hand moves.
            move_cursor(L[5].x, L[5].y, now)
            if pinch_ratio > DRAG_RELEASE: # fingers clearly open = drop
                pyautogui.mouseUp()
                dragging = False
                pinch_start = None
        elif final == "pinch":
            if pinch_start is None: # pinch just started
                pinch_start = now
                restore_old_position(now)
            if now - pinch_start >= DRAG_TIME:
                pyautogui.mouseDown()
                dragging = True
                drag_count += 1
        elif pinch_start is not None: # pinch just ended (short) = click
            if now - last_click > CLICK_WAIT:
                pyautogui.click()
                last_click = now
                click_count += 1
                delays.append(time.time() - t_frame)
            pinch_start = None

        # move the cursor
        moving = final == "point" or (final == "no_action" and raw == "point" and conf >= MOVE_CONF)
        if moving and not dragging and pinch_ratio > PINCH_LOCK:
            move_cursor(L[5].x, L[5].y, now)

        # scroll
        if final == "two_fingers" and raw == "two_fingers":
            if prev_final != "two_fingers":
                scroll_count += 1
            y = L[9].y # palm, steadier than the fingertip
            if last_scroll_y is not None:
                dy = last_scroll_y - y
                if abs(dy) > DEAD_ZONE:
                    pyautogui.scroll(int(dy * SCROLL_GAIN))
            last_scroll_y = y
        else:
            last_scroll_y = None
    else:
        # hand lost or control off: never leave the button stuck
        if dragging:
            pyautogui.mouseUp()
            dragging = False
        pinch_start = None
        last_scroll_y = None
    prev_final = final

    # status window (bigger)
    fps = 1 / max(now - last, 1e-6)
    last = now
    mins = max((now - count_start) / 60, 1e-6)
    show = cv2.resize(frame, (800, 600))
    ctl = "CONTROL ON" if control_on else "CONTROL OFF (F10)"
    cv2.putText(show, text, (10, 35), cv2.FONT_HERSHEY_SIMPLEX, 1, color, 2)
    cv2.putText(show, f"final: {final}" + ("   DRAGGING" if dragging else ""), (10, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)
    cv2.putText(show, ctl, (10, 100), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0) if control_on else (0, 0, 255), 2)
    cv2.putText(show, f"clicks {click_count}  drags {drag_count}  scrolls {scroll_count}  ({(click_count + scroll_count) / mins:.1f}/min)", (10, 130), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)
    cv2.putText(show, f"FPS {fps:.0f}  proc {proc_ms:.0f} ms   F10 on/off  F8 reset  Ctrl+Shift+Q quit", (10, 160), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    if int(now) % 2 == 0 and int(now) != int(now - 1 / max(fps, 1)):
        print(f"FPS {fps:.0f}")
    cv2.imshow("gesture control", show)
    cv2.setWindowProperty("gesture control", cv2.WND_PROP_TOPMOST, 1)
    cv2.waitKey(1)

if dragging:
    pyautogui.mouseUp()
cap.release()
cv2.destroyAllWindows()

secs = time.time() - count_start
mins = max(secs / 60, 1e-6)
lines = [
    f"Model app test, run: {RUN_NAME}",
    f"duration={secs:.0f}s  clicks={click_count} ({click_count / mins:.2f}/min)  "
    f"scrolls={scroll_count} ({scroll_count / mins:.2f}/min)  drags={drag_count}",
    f"settings: MIN_CONF={MIN_CONF} PINCH_VOTES={PINCH_VOTES} VOTES={VOTES} DEAD_PX={DEAD_PX} DRAG_TIME={DRAG_TIME} DRAG_RELEASE={DRAG_RELEASE}",
]
if delays:
    lines.append(f"click delay avg={np.mean(delays) * 1000:.0f} ms  " f"p95={np.percentile(delays, 95) * 1000:.0f} ms")
os.makedirs("results", exist_ok=True)
with open(f"results/model_{RUN_NAME}.txt", "w") as f:
    f.write("\n".join(lines))
print("\n".join(lines))