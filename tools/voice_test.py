import sys, os, time
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src"))

from voice import start_voice

start_voice(dry_run=True)
print("Press F9 to start/stop listening. Ctrl+C to quit.")
try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    print("bye")