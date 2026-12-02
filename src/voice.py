import json, queue, csv, os, time, threading
import sounddevice as sd
from pynput import keyboard
from vosk import Model, KaldiRecognizer, SetLogLevel
from commands import COMMANDS, run_command, find_command
from state import state
from settings import load_settings
from devices import find_mic

SetLogLevel(-1)
MODEL_PATH = "models/vosk-model-small-en-us-0.15"
LOG_PATH = "results/voice_log.csv"
SAFE_COMMANDS = {"stop listening", "browser mode", "slides mode", "video mode"}
ALWAYS_ON = {"stop listening"}   # can never be disabled, so the mic can always be stopped


def toggle_listening():
    state["listening"] = not state["listening"]
    print("LISTENING:", "ON" if state["listening"] else "OFF")


def voice_loop(dry_run):
    os.makedirs("results", exist_ok=True)
    log = open(LOG_PATH, "a", newline="")
    writer = csv.writer(log)

    model = Model(MODEL_PATH)
    rec = KaldiRecognizer(model, 16000, json.dumps(COMMANDS + ["[unk]"]))
    q = queue.Queue()

    def callback(indata, frames, t, status):
        q.put(bytes(indata))

    was_listening = False
    mic = find_mic(load_settings()["mic_name"])
    print("MIC:", sd.query_devices(mic)["name"] if mic is not None else "Windows default")
    with sd.RawInputStream(samplerate=16000, blocksize=8000, dtype="int16", channels=1, device=mic, callback=callback):
        while True:
            data = q.get()
            if not state["listening"]:
                was_listening = False
                continue                       # throw the audio away
            if not was_listening:              # just turned on: start fresh
                rec.Reset()
                while not q.empty():
                    q.get()
                was_listening = True
                continue
            if rec.AcceptWaveform(data):
                text = json.loads(rec.Result())["text"]
                if not text:
                    continue
                cmd = find_command(text)       # one command, extra words allowed
                # log every phrase heard, including disabled ones
                # columns: time, raw text, matched, command picked
                writer.writerow([time.time(), text, cmd is not None, cmd or ""])
                log.flush()
                # commands turned off in the dashboard are heard but not run
                if (cmd and cmd not in ALWAYS_ON
                        and cmd in load_settings()["disabled_commands"]):
                    print("heard:", text, "->", cmd, "(disabled)")
                    continue
                print("heard:", text, "->", cmd if cmd else "ignored")
                if cmd:
                    if not dry_run or cmd in SAFE_COMMANDS:
                        run_command(cmd)
                    else:
                        state["last_command"] = cmd + " (dry run)"


def start_voice(dry_run=True, own_hotkey=True):
    """Start voice listening in a background thread."""
    if own_hotkey:
        def on_press(key):
            if key == keyboard.Key.f9:
                toggle_listening()
        keyboard.Listener(on_press=on_press).start()
    t = threading.Thread(target=voice_loop, args=(dry_run,), daemon=True)
    t.start()
    return t