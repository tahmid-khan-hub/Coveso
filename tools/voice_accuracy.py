# Voice accuracy test.
# Shows each command, you say it, and it saves what you meant (expected),
# what Vosk heard, and which command the app would run. No actions are run.
#
# Run from the project root:
#   python tools/voice_accuracy.py CONDITION SPEAKER
#   example: python tools/voice_accuracy.py quiet s1
#            python tools/voice_accuracy.py noise s1
# Retest only some commands (saved to a separate _retest file):
#   python tools/voice_accuracy.py quiet s1 "voice off,go back"
#
# Saves: results/voice_acc_CONDITION_SPEAKER.csv

import sys, os, json, queue, time, csv
from collections import defaultdict
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src"))

import sounddevice as sd
from vosk import Model, KaldiRecognizer, SetLogLevel
from commands import COMMANDS, find_command

SetLogLevel(-1)
CONDITION = sys.argv[1] if len(sys.argv) > 1 else "quiet"
SPEAKER = sys.argv[2] if len(sys.argv) > 2 else "s1"
REPEATS = 5   # times each command is said
DEVICE = 1    # microphone number (same as in src/voice.py)
TIMEOUT = 5   # seconds to wait for each try

# Optional: test only some commands (comma-separated)
if len(sys.argv) > 3:
    TO_TEST = [c.strip() for c in sys.argv[3].split(",")]
    unknown = [c for c in TO_TEST if c not in COMMANDS]
    if unknown:
        sys.exit(f"Not in the command list: {unknown}")
    SUFFIX = "_retest"
else:
    TO_TEST = COMMANDS
    SUFFIX = ""

model = Model("models/vosk-model-small-en-us-0.15")
# always the full list, so retests are comparable with the full test
rec = KaldiRecognizer(model, 16000, json.dumps(COMMANDS + ["[unk]"]))
q = queue.Queue()


def callback(indata, frames, t, status):
    q.put(bytes(indata))


def listen_once():
    # start fresh for every try
    rec.Reset()
    while not q.empty():
        q.get()
    end = time.time() + TIMEOUT
    while time.time() < end:
        try:
            data = q.get(timeout=0.5)
        except queue.Empty:
            continue
        if rec.AcceptWaveform(data):
            text = json.loads(rec.Result())["text"]
            if text and text != "[unk]":
                return text
    return json.loads(rec.FinalResult())["text"] or "-"


rows = []
with sd.RawInputStream(samplerate=16000, blocksize=4000, dtype="int16",
                       channels=1, device=DEVICE, callback=callback):
    input(f"Condition: {CONDITION}, speaker: {SPEAKER}, "
          f"{len(TO_TEST)} commands. Press Enter to start...")
    for cmd in TO_TEST:
        for i in range(REPEATS):
            print(f"Say: '{cmd}'  ({i + 1}/{REPEATS})")
            heard = listen_once()
            found = find_command(heard)   # same rule as the app
            if found == cmd:
                result = "correct"
            elif found:
                result = "wrong"          # another command would run
            else:
                result = "missed"         # nothing would run
            print("   heard:", heard, "->", result)
            rows.append([SPEAKER, CONDITION, cmd, heard, found or "", result])
            time.sleep(0.5)

os.makedirs("results", exist_ok=True)
path = f"results/voice_acc_{CONDITION}_{SPEAKER}{SUFFIX}.csv"
with open(path, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["speaker", "condition", "expected", "heard", "command", "result"])
    w.writerows(rows)

# summary
stats = defaultdict(lambda: [0, 0])
wrong = 0
for _, _, cmd, _, _, res in rows:
    stats[cmd][1] += 1
    if res == "correct":
        stats[cmd][0] += 1
    elif res == "wrong":
        wrong += 1
print()
for cmd, (ok, n) in stats.items():
    flag = "   <-- weak" if ok / n < 0.8 else ""
    print(f"{cmd:20s} {ok}/{n}{flag}")
total = sum(s[0] for s in stats.values())
print(f"overall: {total}/{len(rows)} = {total / len(rows):.1%}")
print(f"wrong (another command would run): {wrong}/{len(rows)}")
print("saved to", path)