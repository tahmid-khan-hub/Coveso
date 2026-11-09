import cv2, csv, os, sys, time
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

PERSON = sys.argv[1] if len(sys.argv) > 1 else "p01"
SESSION = sys.argv[2] if len(sys.argv) > 2 else "s01"

LABELS = {"1": "point", "2": "pinch", "3": "two_fingers", "4": "fist", "5": "no_action"}
USE_MJPG = True

def get_features(L):
    pts = np.array([[p.x, p.y] for p in L]) # 21x2
    pts = pts - pts[0] # wrist = origin
    size = np.linalg.norm(pts[9]) or 1e-6 # hand size
    return (pts / size).flatten() # 42 numbers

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
if USE_MJPG:
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))

os.makedirs("data", exist_ok=True)
path = f"data/{PERSON}_{SESSION}.csv"
f = open(path, "a", newline="")
writer = csv.writer(f)

counts = {name: 0 for name in LABELS.values()}
current = None
start = time.time()

while True:
    ok, frame = cap.read()
    if not ok:
        break
    frame = cv2.flip(frame, 1) 
    h, w = frame.shape[:2]
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    result = detector.detect_for_video(img, int((time.time() - start) * 1000))

    has_hand = bool(result.hand_landmarks)
    if has_hand:
        L = result.hand_landmarks[0]
        for p in L:
            cv2.circle(frame, (int(p.x * w), int(p.y * h)), 3, (0, 0, 255), -1)
        if current:
            writer.writerow([PERSON, SESSION, current, *get_features(L)])
            counts[current] += 1

    color = (0, 0, 255) if current else (0, 255, 0)
    status = f"RECORDING: {current}" if current else "not recording"
    cv2.putText(frame, f"{PERSON} {SESSION}   {status}", (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
    if not has_hand:
        cv2.putText(frame, "no hand", (10, 55), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)

    y = 85
    for key, name in LABELS.items():
        cv2.putText(frame, f"{key} {name}: {counts[name]}", (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 0), 2)
        y += 25
    cv2.putText(frame, "0 = stop   q = quit", (10, y + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    cv2.imshow("record", frame)

    key = cv2.waitKey(1) & 0xFF
    if key == ord("q"):
        break
    elif key == ord("0"):
        current = None
    elif key != 255 and chr(key) in LABELS:
        current = LABELS[chr(key)]

f.close()
cap.release()
cv2.destroyAllWindows()
print("saved to", path)
print(counts)