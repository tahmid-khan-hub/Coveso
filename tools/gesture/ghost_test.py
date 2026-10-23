import cv2, time, os, sys
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

RUN_NAME = sys.argv[1] if len(sys.argv) > 1 else "ghost1"
CONF = float(sys.argv[2]) if len(sys.argv) > 2 else 0.7   # detection confidence
SECONDS = 60

options = vision.HandLandmarkerOptions(
    base_options=mp_python.BaseOptions(model_asset_path="models/hand_landmarker.task"),
    running_mode=vision.RunningMode.VIDEO, num_hands=1,
    min_hand_detection_confidence=CONF,
    min_hand_presence_confidence=CONF,
    min_tracking_confidence=0.6)
detector = vision.HandLandmarker.create_from_options(options)

cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

started = None
frames = ghost_frames = events = 0
had_hand = False

while True:
    ok, frame = cap.read()
    if not ok:
        break
    frame = cv2.flip(frame, 1)
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    result = detector.detect_for_video(img, int(time.time() * 1000))
    hand = bool(result.hand_landmarks)

    if started:
        frames += 1
        if hand: 
            ghost_frames += 1
            if not had_hand:
                events += 1 # a new ghost has appeared
        had_hand = hand
        left = SECONDS - (time.time() - started)
        txt = f"TESTING  time left={left:.0f}s  ghost frames={ghost_frames}  events={events}"
        if left <= 0:
            break
    else:
        txt = "Keep your hand OUT of view. Press s to start, q to quit"
    cv2.putText(frame, txt, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 2)
    if hand:
        cv2.putText(frame, "HAND SEEN", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
    cv2.imshow("ghost test", frame)
    key = cv2.waitKey(1) & 0xFF
    if key == ord("q"):
        break
    if key == ord("s") and not started:
        started = time.time()

cap.release()
cv2.destroyAllWindows()

if frames:
    pct = 100 * ghost_frames / frames
    lines = [f"Ghost hand test, run: {RUN_NAME}, confidence: {CONF}", f"frames={frames}  ghost_frames={ghost_frames} ({pct:.1f}%)  ghost_events_in_{SECONDS}s={events}"]
    os.makedirs("results", exist_ok=True)
    with open(f"results/ghost_{RUN_NAME}.txt", "w") as f:
        f.write("\n".join(lines))
    print("\n".join(lines))