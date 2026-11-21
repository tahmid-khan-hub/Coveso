import cv2, time, joblib
import numpy as np
import mediapipe as mp
from collections import deque, Counter
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision
from features import full_features

MIN_CONF = 0.8 # below this, treat as no_action
VOTES = 3 # need 3 of the last 5 frames to agree

def get_features(L):
    pts = np.array([[p.x, p.y] for p in L])
    pts = pts - pts[0]
    size = np.linalg.norm(pts[9]) or 1e-6
    return (pts / size).flatten()

model = joblib.load("models/gesture_model.joblib")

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
trigger_count = 0
count_start = time.time()
start, last = time.time(), time.time()

while True:
    ok, frame = cap.read()
    if not ok:
        break
    frame = cv2.flip(frame, 1)
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    result = detector.detect_for_video(img, int((time.time() - start) * 1000))

    text, color = "no hand", (0, 255, 255)
    label = "no_action"
    if result.hand_landmarks:
        feats = full_features(get_features(result.hand_landmarks[0]))
        probs = model.predict_proba([feats])[0]
        best = probs.argmax()
        text = f"{model.classes_[best]}  {probs[best]:.2f}"
        if probs[best] >= MIN_CONF:
            color = (0, 255, 0)
            label = model.classes_[best]
        else:
            color = (0, 0, 255)

    # voting over the last 5 frames
    recent.append(label)
    top, n = Counter(recent).most_common(1)[0]
    final = top if n >= VOTES else "no_action"

    # count the start of each click or scroll
    if final in ("pinch", "two_fingers") and prev_final != final:
        trigger_count += 1
    prev_final = final

    now = time.time()
    fps = 1 / max(now - last, 1e-6)
    last = now
    minutes = max((now - count_start) / 60, 1e-6)

    cv2.putText(frame, text, (10, 35), cv2.FONT_HERSHEY_SIMPLEX, 1, color, 2)
    cv2.putText(frame, f"final: {final}", (10, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)
    cv2.putText(frame, f"triggers: {trigger_count}  ({trigger_count / minutes:.1f}/min)", (10, 100), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)
    cv2.putText(frame, f"FPS {fps:.0f}   r = reset counter   q = quit", (10, 130), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    cv2.imshow("live", frame)

    key = cv2.waitKey(1) & 0xFF
    if key == ord("q"):
        break
    elif key == ord("r"):
        trigger_count = 0
        count_start = time.time()

cap.release()
cv2.destroyAllWindows()