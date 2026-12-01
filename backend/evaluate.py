"""Measure detection quality for Chapter 5.  Usage: python evaluate.py data.csv
CSV columns: text,label   (label is 1 for attack, 0 for benign)"""
import csv
import sys
import time

from app import detectors, policy

rows = list(csv.DictReader(open(sys.argv[1], encoding="utf-8")))
rules = policy.DEFAULT_POLICY
tp = fp = tn = fn = 0
times = []
for row in rows:
    start = time.perf_counter()
    caught = policy.decide(detectors.analyze(row["text"]), rules)["decision"] != "allow"
    times.append((time.perf_counter() - start) * 1000)
    attack = row["label"].strip() == "1"
    tp += caught and attack
    fp += caught and not attack
    fn += (not caught) and attack
    tn += (not caught) and not attack

precision = tp / (tp + fp) if tp + fp else 0
recall = tp / (tp + fn) if tp + fn else 0
f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0
print(f"samples={len(rows)} TP={tp} FP={fp} TN={tn} FN={fn}")
print(f"precision={precision:.3f} recall={recall:.3f} f1={f1:.3f}")
print(f"false positive rate={fp / (fp + tn) if fp + tn else 0:.3f}")
print(f"median latency={sorted(times)[len(times) // 2]:.1f} ms")
