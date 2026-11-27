import sys, os, time, random
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src"))
from live_status import write_status

GESTURES = ["point", "pinch", "two_fingers", "fist", "no_action"]
COMMANDS = ["scroll down", "next tab", "open chrome", "volume up", "double click"]
MODES = ["browser", "slides", "video"]

clicks = drags = scrolls = 0
print("Writing fake status. Ctrl+C to stop.")
try:
    while True:
        g = random.choice(GESTURES)
        if g == "pinch":
            clicks += 1
        if g == "two_fingers":
            scrolls += 1
        if random.random() < 0.02:
            drags += 1
        write_status({
            "control_on": random.random() > 0.1,
            "mode": random.choice(MODES) if random.random() < 0.05 else "browser",
            "gesture": g,
            "conf": round(random.uniform(0.5, 1.0), 2),
            "listening": random.random() > 0.5,
            "last_command": random.choice(COMMANDS),
            "sleeping": random.random() < 0.05,
            "fps": random.randint(18, 35),
            "clicks": clicks,
            "drags": drags,
            "scrolls": scrolls,
        })
        time.sleep(0.2)
except KeyboardInterrupt:
    print("stopped")