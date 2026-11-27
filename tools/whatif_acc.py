# What-if: accept a command when it appears inside extra words,
# but only if exactly ONE command is found. Reads an existing result file.
# Run: python tools/whatif_acc.py results/voice_acc_noise_s1.csv
import sys, os, csv
from collections import Counter
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src"))
from commands import COMMANDS


def find_command(text):
    words = text.split()
    found = []
    for c in COMMANDS:
        cw = c.split()
        for i in range(len(words) - len(cw) + 1):
            if words[i:i + len(cw)] == cw:   # whole words only
                found.append(c)
                break
    return found[0] if len(found) == 1 else None


rows = list(csv.DictReader(open(sys.argv[1])))
old, new = Counter(), Counter()
for r in rows:
    old[r["result"]] += 1
    cmd = find_command(r["heard"])
    if cmd == r["expected"]:
        new["correct"] += 1
    elif cmd is not None:
        new["wrong"] += 1
        print(f"NEW WRONG: said '{r['expected']}' -> would run '{cmd}' (heard '{r['heard']}')")
    else:
        new["missed"] += 1

n = len(rows)
print(f"\nexact match only : correct {old['correct']}/{n} = {old['correct']/n:.1%}, "
      f"wrong {old['wrong']}, missed {old['missed']}")
print(f"find one command : correct {new['correct']}/{n} = {new['correct']/n:.1%}, "
      f"wrong {new['wrong']}, missed {new['missed']}")