import cv2, time
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

PINCH_LIMIT = 0.3 # thumb-index distance / hand size. Smaller = pinch
FIST_EXT = 1.0  # was 1.2 # index tip to wrist / hand size. Smaller = curled

def dist(a, b):
    dx = a.x - b.x
    dy = a.y - b.y
    return (dx**2 + dy**2)**0.5

def finger_up(L, tip, joint):
    return L[tip].y < L[joint].y # smaller y = higher on screen

def rule_gesture(L):
    # L = list of 21 landmarks. returns (gesture, pinch_ration, up_list)
    hand = max(dist(L[0], L[9]), 1e-6) # wrist to middle finger base
    pinch = dist(L[4], L[8]) / hand
    idx_ext = dist(L[0], L[8]) / hand # how far the index tip is from the wrist
    up = [finger_up(L, 8, 6), finger_up(L, 12, 10), finger_up(L, 16, 14), finger_up(L, 20, 18)] # index, middle, ring, pinky

    if pinch < PINCH_LIMIT:
        others_open = any(up[1:]) # middle, ring, pinky
        g = "pinch" if (others_open or idx_ext >= FIST_EXT) else "fist"
    elif up == [True, True, False, False]:
        g = "two_fingers"
    elif not any(up):
        g = "fist"
    elif up == [True, False, False, False]:
        g = "point"
    else:
        g = "no_action"
    return g, pinch, up, idx_ext

if __name__ == "__main__":
    options = vision.HandLandmarkerOptions(base_options=mp_python.BaseOptions(model_asset_path="models/hand_landmarker.task"), running_mode=vision.RunningMode.VIDEO, num_hands=1, 
    min_hand_detection_confidence=0.7, min_hand_presence_confidence=0.7, min_tracking_confidence=0.6)
    detector = vision.HandLandmarker.create_from_options(options)

    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frame = cv2.flip(frame, 1)
        h, w = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = detector.detect_for_video(img, int(time.time() * 1000))

        if result.hand_landmarks:
            L = result.hand_landmarks[0]
            for p in L:
                cv2.circle(frame, (int(p.x * w), int(p.y * h)), 3, (0, 0, 255), -1)
            g, pinch, up, ext = rule_gesture(L)
            cv2.putText(frame, g, (10, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (0, 255, 0), 3)
            cv2.putText(frame, f"pinch={pinch:.2f} ext={ext:.2f} up={[int(u) for u in up]}", (10, 75), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)
        else:
            cv2.putText(frame, "no hand", (10, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (128, 128, 128), 3)

        cv2.imshow("rules", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    cap.release()
    cv2.destroyAllWindows()