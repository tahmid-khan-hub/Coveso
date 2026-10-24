import cv2, time, os, sys, math
from collections import deque, Counter
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision
import pyautogui
from pynput import keyboard
from gestures_rules import rule_gesture

RUN_NAME = sys.argv[1] if len(sys.argv) > 1 else "run1"

## settings ##
MARGIN_X, MARGIN_TOP, MARGIN_BOTTOM = 0.15, 0.08, 0.37
MIN_CUTOFF = 1.0 # smaller = steadier when slow (more lag)
BETA = 15.0 # bigger = less lag when fast (more shake)
DEAD_ZONE = 2 # pixels. Ignore smaller moves
CLICK_WAIT = 0.4 # seconds between clicks
PINCH_FRAMES = 2 # pinch must hold this many frames before a click
PINCH_BACK = 0.35 # on click, go back to where the pointer was this long ago
PINCH_LOCK = 0.5 # pointer stops when thumb-index ratio is below this
SCROLL_GAIN = 1500 # bigger = faster scroll
SCROLL_DEAD = 0.004 # ignore tiny finger movement (0-1 units)
VOTE_SIZE, VOTE_NEED = 5, 3 # a gesture counts if 3 of the last 5 frames agree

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

## One Euro filter: smooth when slow, quick when fast ##
class OneEuro:
    def __init__(self, min_cutoff, beta, d_cutoff=1.0):
        self.min_cutoff, self.beta, self.d_cutoff = min_cutoff, beta, d_cutoff
        self.reset()
    def reset(self):
        self.x_prev, self.dx_prev, self.t_prev = None, 0.0, None
    def _alpha(self, cutoff, dt):
        tau = 1.0 / (2 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)
    def __call__(self, x, t):
        if self.x_prev is None:
            self.x_prev, self.t_prev = x, t
            return x
        dt = max(t - self.t_prev, 1e-3)
        dx = (x - self.x_prev) / dt
        a_d = self._alpha(self.d_cutoff, dt)
        dx_hat = a_d * dx + (1 - a_d) * self.dx_prev
        cutoff = self.min_cutoff + self.beta * abs(dx_hat)
        a = self._alpha(cutoff, dt)
        x_hat = a * x + (1 - a) * self.x_prev
        self.x_prev, self.dx_prev, self.t_prev = x_hat, dx_hat, t
        return x_hat

fx = OneEuro(MIN_CUTOFF, BETA)
fy = OneEuro(MIN_CUTOFF, BETA)

cur_x, cur_y = SW / 2, SH / 2
history = deque(maxlen=60) # (time, x, y) of the pointer

def move_cursor(ix, iy, now):
    global cur_x, cur_y
    # filter the finger position first (this removes most of the shake)
    sx, sy = fx(ix, now), fy(iy, now)
    # position inside the usable camera area (0-1)
    nx = clamp((sx - MARGIN_X) / (1 - 2 * MARGIN_X), 0, 1)
    ny = clamp((sy - MARGIN_TOP) / (1 - MARGIN_TOP - MARGIN_BOTTOM), 0, 1)
    # screen pixels, kept 5 pixels away from the edges
    tx = clamp(nx * SW, 5, SW - 5)
    ty = clamp(ny * SH, 5, SH - 5)
    if ((tx - cur_x) ** 2 + (ty - cur_y) ** 2) ** 0.5 >= DEAD_ZONE:
        cur_x, cur_y = tx, ty
        pyautogui.moveTo(cur_x, cur_y)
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

last_click = 0
pinch_frames = 0
last_scroll_y = None
last_scroll_time = 0
clicks = 0
scroll_bursts = 0 # one burst = one scroll movement (not every frame)
last_action = "-"
recent = deque(maxlen=VOTE_SIZE)
fps, fps_time = 0, time.time()
start = time.time()

try:
    while running:
        ok, frame = cap.read()
        if not ok:
            break
        frame = cv2.flip(frame, 1)
        h, w = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = detector.detect_for_video(img, int(time.time() * 1000))
        now = time.time()

        g = "no hand"
        pinch = 0.0
        if result.hand_landmarks:
            L = result.hand_landmarks[0]
            raw, pinch, up, ext = rule_gesture(L)
            recent.append(raw)
            top, count = Counter(recent).most_common(1)[0]
            g = top if count >= VOTE_NEED else "no_action"
            for p in L:
                cv2.circle(frame, (int(p.x * w), int(p.y * h)), 3, (0, 0, 255), -1)
            tip = L[8]

            if control_on:
                # move only if the voted AND the current frame say point and the thumb is not close to the index tip
                if g == "point":
                    if raw == "point" and pinch > PINCH_LOCK:
                        move_cursor(tip.x, tip.y, now)
                        last_action = "move"
                else:
                    fx.reset()
                    fy.reset()

                if g == "pinch":
                    pinch_frames += 1
                    if pinch_frames == PINCH_FRAMES and now - last_click > CLICK_WAIT:
                        restore_old_position(now)
                        pyautogui.click()
                        last_click = now
                        clicks += 1
                        last_action = "CLICK"
                else:
                    pinch_frames = 0

                # only while the current frame is also two_fingers
                if g == "two_fingers" and raw == "two_fingers":
                    if last_scroll_y is not None:
                        dy = last_scroll_y - tip.y
                        if abs(dy) > SCROLL_DEAD:
                            pyautogui.scroll(int(dy * SCROLL_GAIN))
                            if now - last_scroll_time > 0.5:
                                scroll_bursts += 1
                            last_scroll_time = now
                            last_action = "scroll"
                    last_scroll_y = tip.y
                else:
                    last_scroll_y = None
                if g == "fist":
                    last_action = "freeze"
            else:
                pinch_frames = 0
                last_scroll_y = None
        else:
            recent.clear()
            fx.reset()
            fy.reset()
            pinch_frames = 0
            last_scroll_y = None

        # FPS
        fps = 0.9 * fps + 0.1 / max(time.time() - fps_time, 1e-6)
        fps_time = time.time()

        color = (0, 255, 0) if control_on else (0, 0, 255)
        cv2.putText(frame, "CONTROL ON" if control_on else "CONTROL OFF (F10)", (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
        cv2.putText(frame, f"gesture: {g}   action: {last_action}", (10, 55), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)
        cv2.putText(frame, f"clicks={clicks}  scrolls={scroll_bursts}", (10, 85), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)
        cv2.putText(frame, f"FPS {fps:.0f}   pinch={pinch:.2f}", (10, 115), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)
        cv2.imshow("mouse", frame)

        if cv2.waitKey(1) & 0xFF == ord("q"):
            break
except pyautogui.FailSafeException:
    print("Stopped: pointer touched a screen corner (fail-safe).")

cap.release()
cv2.destroyAllWindows()

secs = time.time() - start
mins = secs / 60
lines = [f"Mouse test, run: {RUN_NAME}",
        f"duration={secs:.0f}s  clicks={clicks} ({clicks/mins:.2f}/min)  "
        f"scroll_bursts={scroll_bursts} ({scroll_bursts/mins:.2f}/min)"]
os.makedirs("results", exist_ok=True)
with open(f"results/mouse_{RUN_NAME}.txt", "w") as f:
    f.write("\n".join(lines))
print("\n".join(lines))