import sys, os
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src"))

import cv2
import numpy as np
from voice import start_voice
from status import draw_status

start_voice(dry_run=True)
print("Press F9 to start/stop listening. Click the window and press q to quit.")

while True:
    frame = np.zeros((240, 360, 3), dtype=np.uint8)   # plain black picture
    draw_status(frame)
    cv2.imshow("status", frame)
    if cv2.waitKey(50) & 0xFF == ord("q"):
        break
cv2.destroyAllWindows()