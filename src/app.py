import cv2, time, joblib, sys, os, signal
import numpy as np
import mediapipe as mp
import pyautogui
from collections import deque, Counter
from pynput import keyboard
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools", "gesture"))
from features import full_features, get_features
from state import state
from voice import start_voice, toggle_listening
from status import draw_status
from settings import load_settings, settings_time
from live_status import write_status
from app_control import RequestReader
from history import add_session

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
# modes (say "browser mode", "slides mode", "video mode" or press F7)
MODES = ["browser", "slides", "video"]
SWIPE_DIST = 0.08 # slides - move two fingers this far up/down = one slide
SWIPE_WAIT = 0.6 # slides - wait between two slide changes
VOL_STEP = 0.04 # video - move this far = one volume step
VOL_WAIT = 0.25 # video- wait between two volume steps
FIST_WAIT = 1.0 # video- wait between two play/pause
OPEN_RATIO = 1.3 # fingertip far from wrist (x hand size) = finger open
OPEN_BEFORE = 1.0 # video- the hand must have been OPEN this recently before the fist

# sleep mode- no hand for a while = look for a hand only a few times a second
SLEEP_ENABLED = True
SLEEP_AFTER = 3.0 # seconds with no hand before sleeping
SLEEP_CHECK = 0.33 # while sleeping, look for a hand every this many seconds (about 3 times a second)

pyautogui.PAUSE = 0
pyautogui.FAILSAFE = True
SW, SH = pyautogui.size()

state["control_on"] = False # starts OFF. Press F10 to turn on.
running = True
reset_counts = False

def toggle_control():
    state["control_on"] = not state["control_on"]
    print("CONTROL:", "ON" if state["control_on"] else "OFF")

def next_mode():
    i = MODES.index(state["mode"]) if state["mode"] in MODES else 0
    state["mode"] = MODES[(i + 1) % len(MODES)]
    print("MODE:", state["mode"])

def reset():
    global reset_counts
    reset_counts = True

def quit_app():
    global running
    running = False

# Ctrl+C in the terminal also quits safely (results are still saved)
signal.signal(signal.SIGINT, lambda sig, frame: quit_app())

# one keyboard listener for everything (voice uses own_hotkey=False)
keyboard.GlobalHotKeys({
    "<f7>": next_mode,
    "<f9>": toggle_listening,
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

def open_count(L):
    # how many of the 4 fingertips are far from the wrist (= finger open)
    hand = np.hypot(L[0].x - L[9].x, L[0].y - L[9].y) or 1e-6
    n = 0
    for tip in (8, 12, 16, 20):
        if np.hypot(L[0].x - L[tip].x, L[0].y - L[tip].y) / hand > OPEN_RATIO:
            n += 1
    return n

def apply_settings():
    # read config/settings.json and use the values
    global MIN_CONF, PINCH_VOTES, VOTES, CLICK_WAIT, DRAG_TIME, DRAG_RELEASE
    global SCROLL_GAIN, DEAD_PX, SLEEP_ENABLED, SLEEP_AFTER
    s = load_settings()
    MIN_CONF, PINCH_VOTES, VOTES = s["min_conf"], s["pinch_votes"], s["votes"]
    CLICK_WAIT, DRAG_TIME, DRAG_RELEASE = s["click_wait"], s["drag_time"], s["drag_release"]
    SCROLL_GAIN, DEAD_PX = s["scroll_gain"], s["dead_px"]
    SLEEP_ENABLED, SLEEP_AFTER = s["sleep_enabled"], s["sleep_after"]
    fx.mc = fy.mc = s["min_cutoff"]
    fx.beta = fy.beta = s["beta"]
    print("settings loaded")

def send_status():
    # what the dashboard Live tab shows
    write_status({
        "control_on": state["control_on"],
        "mode": state["mode"],
        "gesture": final if L else "no hand",
        "conf": round(float(conf), 2),
        "listening": state["listening"],
        "last_command": state["last_command"],
        "sleeping": state["sleeping"],
        "fps": round(fps),
        "clicks": click_count,
        "drags": drag_count,
        "scrolls": scroll_count,
    })

def handle_requests():
    for action in inbox.read():
        if action == "quit":
            print("QUIT: asked by the dashboard")
            quit_app()
        elif action in ("gesture on", "gesture off"):
            state["control_on"] = action == "gesture on"
            print("CONTROL:", "ON" if state["control_on"] else "OFF")
        elif action in ("voice on", "voice off"):
            state["listening"] = action == "voice on"
            print("LISTENING:", "ON" if state["listening"] else "OFF")

model = joblib.load("models/gesture_model.joblib")
model.set_params(n_jobs=1) # fast single-row prediction

options = vision.HandLandmarkerOptions(
    base_options=mp_python.BaseOptions(model_asset_path="models/hand_landmarker.task"),
    running_mode=vision.RunningMode.VIDEO, num_hands=1,
    min_hand_detection_confidence=0.7,
    min_hand_presence_confidence=0.7,
    min_tracking_confidence=0.6)
detector = vision.HandLandmarker.create_from_options(options)

CAMERA = load_settings()["camera"]
cap = cv2.VideoCapture(CAMERA)
if not cap.isOpened():
    print(f"Could not open camera {CAMERA + 1}. Pick another camera in the dashboard Settings tab.")
    sys.exit(1)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
cv2.namedWindow("Coveso", cv2.WINDOW_NORMAL)
cv2.resizeWindow("Coveso", 480, 360)
cv2.moveWindow("Coveso", SW - 490, 10) # top-right corner

# voice runs in a background thread and really runs the commands
start_voice(dry_run=False, own_hotkey=False)

recent = deque(maxlen=5)
final, prev_final = "no_action", "no_action"
last_click, last_scroll_y = 0, None
pinch_start, dragging, drag_count = None, False, 0
swipe_y, last_swipe, last_fist, mode_actions = None, 0, 0, 0
last_open, open_n = 0, 0 # last time the hand was clearly open
state["sleeping"] = False
last_hand, last_check = time.time(), 0
sleep_start, sleep_secs = None, 0.0 # how long the app slept (for the results)
click_count, scroll_count, delays = 0, 0, []
count_start = time.time()
proc_ms = 0.0
apply_settings()
settings_mtime, last_settings_check = settings_time(), 0
last_status, fps, conf, L = 0, 0.0, 0.0, None
start, last = time.time(), time.time()
n_frames = 0
inbox = RequestReader()

while running:
    ok, frame = cap.read()
    if not ok:
        break
    n_frames += 1
    t_frame = time.time()
    frame = cv2.flip(frame, 1)

    # sleep mode- skip the hand search on most frames, just keep the window alive
    if state["sleeping"] and t_frame - last_check < SLEEP_CHECK:
        show = cv2.resize(frame, (800, 600))
        draw_status(show)
        cv2.putText(show, "SLEEPING - show your hand to wake up", (10, 200), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (150, 150, 150), 2)
        cv2.imshow("Coveso", show)
        cv2.waitKey(1)
        # keep the dashboard updated while sleeping
        if t_frame - last_status >= 0.2: 
            send_status()
            handle_requests()
            last_status = t_frame
        continue
    last_check = t_frame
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
    open_n = open_count(L) if L else 0

    # sleep / wake
    if L:
        last_hand = t_frame
        if state["sleeping"]:
            state["sleeping"] = False
            sleep_secs += t_frame - sleep_start
            print("AWAKE")
    elif SLEEP_ENABLED and not state["sleeping"] and t_frame - last_hand > SLEEP_AFTER:
        state["sleeping"] = True
        sleep_start = t_frame
        print("SLEEPING")
    if open_n >= 3:
        last_open = t_frame

    # voting
    recent.append(label)
    c = Counter(recent)
    if c["pinch"] >= PINCH_VOTES and label == "pinch":
        final = "pinch"
    else:
        top, n = c.most_common(1)[0]
        final = top if n >= VOTES else "no_action"

    state["last_gesture"] = f"{final}  {conf:.2f}" if L else "no hand"

    now = time.time()
    if reset_counts:
        click_count, scroll_count, drag_count, delays = 0, 0, 0, []
        state["voice_count"] = 0
        mode_actions = 0
        count_start = now
        reset_counts = False

    # actions
    if state["control_on"] and L:
        hand = np.hypot(L[0].x - L[9].x, L[0].y - L[9].y) or 1e-6
        pinch_ratio = np.hypot(L[4].x - L[8].x, L[4].y - L[8].y) / hand

        # pinch: short = click, long = drag
        if dragging:
            # while dragging, trust the finger distance, not the model. the model may say fist or no_action while the hand moves.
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

        # two fingers: scroll / slides / volume, depending on the mode
        mode = state["mode"]
        if final == "two_fingers" and raw == "two_fingers":
            if prev_final != "two_fingers":
                scroll_count += 1
            y = L[9].y # palm, steadier than the fingertip
            if mode == "browser":
                if last_scroll_y is not None:
                    dy = last_scroll_y - y
                    if abs(dy) > DEAD_ZONE:
                        pyautogui.scroll(int(dy * SCROLL_GAIN))
                last_scroll_y = y
            else:
                if swipe_y is None: # two-finger move just started
                    swipe_y = y
                moved = swipe_y - y # + = hand went up
                step = SWIPE_DIST if mode == "slides" else VOL_STEP
                wait = SWIPE_WAIT if mode == "slides" else VOL_WAIT
                if abs(moved) >= step and now - last_swipe > wait:
                    up = moved > 0
                    if mode == "slides":
                        pyautogui.press("left" if up else "right") # up = previous, down = next
                    else:
                        pyautogui.press("volumeup" if up else "volumedown")
                    mode_actions += 1
                    last_swipe = now
                    swipe_y = y # measure the next move from here
        else:
            last_scroll_y = None
            swipe_y = None

        # fist in video mode: OPEN hand, then close it to a fist = play/pause.
        # resting the chin or cheek: the hand was not open just before, so nothing happens.
        # in other modes a fist just keeps the pointer still.
        if (mode == "video" and final == "fist" and prev_final != "fist"
                and now - last_open <= OPEN_BEFORE and now - last_fist > FIST_WAIT):
            pyautogui.press("playpause")
            mode_actions += 1
            last_fist = now
    else:
        # hand lost or control off: never leave the button stuck
        if dragging:
            pyautogui.mouseUp()
            dragging = False
        pinch_start = None
        last_scroll_y = None
        swipe_y = None
    prev_final = final

    # status window (bigger)
    fps = 1 / max(now - last, 1e-6)
    last = now
    # dashboard- send live status 5 times a second, reload settings when saved
    if now - last_status >= 0.2:
        send_status()
        handle_requests()
        last_status = now
    if now - last_settings_check >= 1.0:
        last_settings_check = now
        t = settings_time()
        if t != settings_mtime:
            settings_mtime = t
            apply_settings()
    mins = max((now - count_start) / 60, 1e-6)
    show = cv2.resize(frame, (800, 600))
    draw_status(show) # control, mode, voice, last command, gesture
    y = 200
    if state["sleeping"]: # same text as the skipped frames, so it does not blink
        rows = [("SLEEPING - show your hand to wake up", (150, 150, 150), 0.8)]
    else:
        rows = [
            (text, color, 0.8),
            ("DRAGGING" if dragging else "", (255, 255, 0), 0.7),
            (f"clicks {click_count}  drags {drag_count}  scrolls {scroll_count}  mode actions {mode_actions}", (255, 255, 0), 0.6),
            (f"FPS {fps:.0f}  proc {proc_ms:.0f} ms   open fingers {open_n}/4", (255, 255, 255), 0.5),
            ("F10 gesture  F9 voice  F7 mode  F8 reset  Ctrl+Shift+Q quit", (255, 255, 255), 0.5),
        ]
    for line, col, size in rows:
        if line:
            cv2.putText(show, line, (10, y), cv2.FONT_HERSHEY_SIMPLEX, size, col, 2 if size > 0.5 else 1)
            y += 30
    if int(now) % 2 == 0 and int(now) != int(now - 1 / max(fps, 1)):
        print(f"FPS {fps:.0f}")
    cv2.imshow("Coveso", show)
    cv2.setWindowProperty("Coveso", cv2.WND_PROP_TOPMOST, 1)
    cv2.waitKey(1)

if dragging:
    pyautogui.mouseUp()
if state["sleeping"] and sleep_start:
    sleep_secs += time.time() - sleep_start
cap.release()
cv2.destroyAllWindows()

secs = time.time() - count_start
mins = max(secs / 60, 1e-6)
lines = [
    f"Coveso app test, run: {RUN_NAME}",
    f"duration={secs:.0f}s  clicks={click_count} ({click_count / mins:.2f}/min)  "
    f"scrolls={scroll_count} ({scroll_count / mins:.2f}/min)  drags={drag_count}  mode_actions={mode_actions}  slept={sleep_secs:.0f}s",
    f"settings: MIN_CONF={MIN_CONF} PINCH_VOTES={PINCH_VOTES} VOTES={VOTES} DEAD_PX={DEAD_PX} DRAG_TIME={DRAG_TIME} DRAG_RELEASE={DRAG_RELEASE} OPEN_RATIO={OPEN_RATIO} OPEN_BEFORE={OPEN_BEFORE} SLEEP_AFTER={SLEEP_AFTER}",
]
if delays:
    lines.append(f"click delay avg={np.mean(delays) * 1000:.0f} ms  " f"p95={np.percentile(delays, 95) * 1000:.0f} ms")
os.makedirs("results", exist_ok=True)
with open(f"results/app_{RUN_NAME}.txt", "w") as f:
    f.write("\n".join(lines))
print("\n".join(lines))

# history
end = time.time()
if secs >= 5: # skip runs that stopped right away
    add_session({
        "start": round(count_start),
        "end": round(end),
        "secs": round(secs),
        "name": sys.argv[1] if len(sys.argv) > 1 else "",
        "clicks": click_count,
        "drags": drag_count,
        "scrolls": scroll_count,
        "mode_actions": mode_actions,
        "voice": state["voice_count"],
        "slept": round(sleep_secs),
        "avg_fps": round(n_frames / max(end - start, 1e-6), 1),
        "click_ms": round(float(np.mean(delays)) * 1000) if delays else None,
        "camera": CAMERA + 1,
        "mic": load_settings()["mic_name"] or "Windows default",
    })