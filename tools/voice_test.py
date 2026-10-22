import sys, os
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src"))
SAFE_COMMANDS = {"stop listening", "browser mode", "slides mode", "video mode"}   # these run even in dry run
import json, queue, csv, time
import sounddevice as sd
from pynput import keyboard
from vosk import Model, KaldiRecognizer, SetLogLevel
from commands import COMMANDS, run_command
from state import state

SetLogLevel(-1)
DRY_RUN = False     # True = only print, False = really run the actions
DEVICE = 1          # your microphone number

os.makedirs("results", exist_ok=True)
log = open("results/voice_log.csv", "a", newline="")
writer = csv.writer(log)

model = Model("models/vosk-model-small-en-us-0.15")
rec = KaldiRecognizer(model, 16000, json.dumps(COMMANDS + ["[unk]"]))
q = queue.Queue()


def on_press(key):
    if key == keyboard.Key.f9:
        state["listening"] = not state["listening"]
        print("LISTENING:", "ON" if state["listening"] else "OFF")

keyboard.Listener(on_press=on_press).start()


def callback(indata, frames, t, status):
    q.put(bytes(indata))


print("Press F9 to start/stop listening. Ctrl+C to quit.")
print(COMMANDS)
was_listening = False
with sd.RawInputStream(samplerate=16000, blocksize=8000, dtype="int16",
                       channels=1, device=DEVICE, callback=callback):
    try:
        while True:
            data = q.get()
            if not state["listening"]:
                was_listening = False
                continue                      # throw the audio away
            if not was_listening:             # just turned on: start fresh
                rec.Reset()
                while not q.empty():
                    q.get()
                was_listening = True
                continue
            if rec.AcceptWaveform(data):
                text = json.loads(rec.Result())["text"]
                if not text:
                    continue
                matched = text in COMMANDS
                print("heard:", text, "->", "MATCH" if matched else "ignored")
                writer.writerow([time.time(), text, matched])
                log.flush()
                if matched and (not DRY_RUN or text in SAFE_COMMANDS):
                 run_command(text)
    except KeyboardInterrupt:
        print("bye")