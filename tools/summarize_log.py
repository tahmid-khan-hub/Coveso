import csv
from collections import Counter

counts = Counter()
with open("results/voice_log.csv") as f:
    for row in csv.reader(f):
        counts[(row[1], row[2])] += 1

for (text, matched), n in sorted(counts.items(), key=lambda x: -x[1]):
    print(f"{n:3d}  {'MATCH ' if matched == 'True' else 'ignore'}  {text}")