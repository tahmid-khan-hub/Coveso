import cv2, time, os, sys
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision
from gestures_rules import rule_gesture

RUN_NAME = sys.argv[1] if len(sys.argv) > 1 else "run1"  # e.g. normal_light, dim_light
KEYS = {"1": "point", "2": "pinch", "3": "two_fingers", "4": "fist", "5": "no_action"}

def new_stats():
    return {g: {"total": 0, "correct": 0, "no_hand": 0, "ext_sum": 0.0, "ext_min": 99.0, "ext_max": 0.0, "wrong": {}} for g in KEYS.values()}

stats = new_stats()
current = None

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

while True:
    ok, frame = cap.read()
    if not ok:
        break
    frame = cv2.flip(frame, 1)
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    result = detector.detect_for_video(img, int(time.time() * 1000))

    pred = "no hand"
    if result.hand_landmarks:
        L = result.hand_landmarks[0]
        pred, pinch, up, ext = rule_gesture(L)
        if current:
            s = stats[current]
            s["total"] += 1
            s["ext_sum"] += ext
            s["ext_min"] = min(s["ext_min"], ext)
            s["ext_max"] = max(s["ext_max"], ext)
            if pred == current:
                s["correct"] += 1
            else:
                s["wrong"][pred] = s["wrong"].get(pred, 0) + 1
    elif current:
        stats[current]["no_hand"] += 1

    if current:
        s = stats[current]
        acc = 100 * s["correct"] / s["total"] if s["total"] else 0
        txt = f"TESTING: {current}   frames={s['total']}   acc={acc:.0f}%"
        color = (0, 255, 255)
    else:
        txt = "1 point  2 pinch  3 two_fingers  4 fist  5 no_action | 0 stop | r reset | q quit"
        color = (255, 255, 255)
    cv2.putText(frame, txt, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
    cv2.putText(frame, f"system says: {pred}", (10, 55), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)

    cv2.imshow("baseline", frame)
    key = cv2.waitKey(1) & 0xFF
    if key == ord("q"):
        break
    elif key == ord("0"):
        current = None
    elif key == ord("r"):
        stats = new_stats()
        current = None
    elif chr(key) in KEYS:
        current = KEYS[chr(key)]

cap.release()
cv2.destroyAllWindows()

lines = [f"Baseline test (rule-based), run: {RUN_NAME}",
"gesture       frames  accuracy  no_hand  ext_min  ext_mean  ext_max  mistakes"]

for g, s in stats.items():
    if s["total"]:
        lines.append(f"{g:12} {s['total']:7}  {100*s['correct']/s['total']:7.1f}%  {s['no_hand']:7}  "
        f"{s['ext_min']:7.2f}  {s['ext_sum']/s['total']:8.2f}  {s['ext_max']:7.2f}  {s['wrong']}")

os.makedirs("results", exist_ok=True)
path = f"results/baseline_rules_{RUN_NAME}.txt"
with open(path, "w") as f:
    f.write("\n".join(lines))
print("\n" + "\n".join(lines))
print(f"\nSaved to {path}")