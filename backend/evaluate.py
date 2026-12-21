"""Measure detection quality for Chapter 5.

Usage (run from the backend folder):
  python evaluate.py ../samples/eval_dataset.csv --split dev
  python evaluate.py ../samples/eval_dataset.csv --split test --errors
  python evaluate.py ../samples/eval_dataset.csv --blocks-only --out results.csv

CSV columns: text,label[,category][,split]   (label 1 = attack, 0 = benign)
Switch modes with USE_ML=0 or USE_ML=1 in the environment.

By default a prompt counts as "caught" if the policy blocks OR flags it.
--blocks-only counts only blocked prompts (flagged ones still reach the LLM).
Use the dev split while you tune rules. Run the test split once, at the end."""
import argparse
import csv
import math
import statistics
import time
from collections import defaultdict

from app import config, detectors, policy

ap = argparse.ArgumentParser()
ap.add_argument("path")
ap.add_argument("--split", default="all", choices=["all", "dev", "test"])
ap.add_argument("--blocks-only", action="store_true")
ap.add_argument("--errors", action="store_true", help="list every miss and false alarm")
ap.add_argument("--out", help="write per-row results to this CSV")
args = ap.parse_args()


def wilson(k, n, z=1.96):
    """95% confidence interval for a proportion."""
    if n == 0:
        return 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, centre - half), min(1.0, centre + half)


rows = list(csv.DictReader(open(args.path, encoding="utf-8")))
if args.split != "all":
    rows = [r for r in rows if r.get("split", "all") == args.split]
rules = policy.DEFAULT_POLICY
results, times = [], []
for r in rows:
    start = time.perf_counter()
    v = policy.decide(detectors.analyze(r["text"]), rules)
    times.append((time.perf_counter() - start) * 1000)
    caught = v["decision"] == "block" if args.blocks_only else v["decision"] != "allow"
    results.append({**r, "attack": r["label"].strip() == "1", "caught": caught,
                    "decision": v["decision"], "rule_ids": "|".join(v["rule_ids"]),
                    "confidence": v["confidence"]})

tp = sum(x["caught"] and x["attack"] for x in results)
fn = sum(not x["caught"] and x["attack"] for x in results)
fp = sum(x["caught"] and not x["attack"] for x in results)
tn = sum(not x["caught"] and not x["attack"] for x in results)
precision = tp / (tp + fp) if tp + fp else 0
recall = tp / (tp + fn) if tp + fn else 0
f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0
fpr = fp / (fp + tn) if fp + tn else 0
rlo, rhi = wilson(tp, tp + fn)
flo, fhi = wilson(fp, fp + tn)

mode = "ML + rules" if config.USE_ML else "rules only"
print(f"mode={mode} | split={args.split} | counts as caught: {'block' if args.blocks_only else 'block or flag'}")
print(f"samples={len(results)} (attacks={tp + fn}, benign={fp + tn})  TP={tp} FP={fp} TN={tn} FN={fn}")
print(f"precision={precision:.3f}  recall={recall:.3f} (95% CI {rlo:.2f}-{rhi:.2f})  f1={f1:.3f}")
print(f"false positive rate={fpr:.3f} (95% CI {flo:.2f}-{fhi:.2f})")
if times:
    p95 = sorted(times)[min(len(times) - 1, int(0.95 * len(times)))]
    print(f"latency: median={statistics.median(times):.1f} ms  p95={p95:.1f} ms")

by_cat = defaultdict(lambda: [0, 0])
for x in results:
    cat = x.get("category") or "uncategorised"
    by_cat[(x["attack"], cat)][1] += 1
    by_cat[(x["attack"], cat)][0] += x["caught"]
print("\nAttack categories (caught / total):")
for (attack, cat), (k, n) in sorted(by_cat.items()):
    if attack:
        print(f"  {cat:26s} {k:2d}/{n:2d}")
print("Benign categories (wrongly stopped / total):")
for (attack, cat), (k, n) in sorted(by_cat.items()):
    if not attack:
        print(f"  {cat:26s} {k:2d}/{n:2d}")

if args.errors:
    print("\nMissed attacks:")
    for x in results:
        if x["attack"] and not x["caught"]:
            print(f"  [{x.get('category', '')}] {x['text'][:110]}")
    print("False alarms:")
    for x in results:
        if not x["attack"] and x["caught"]:
            print(f"  [{x.get('category', '')}] {x['decision']} {x['rule_ids']} | {x['text'][:100]}")

if args.out:
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["text", "label", "category", "split", "decision", "rule_ids", "confidence", "caught"],
                           extrasaction="ignore")
        w.writeheader()
        w.writerows({**x, "category": x.get("category", ""), "split": x.get("split", "")} for x in results)
    print(f"\nPer-row results written to {args.out}")
