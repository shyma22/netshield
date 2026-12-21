"""Download an independent public prompt-injection dataset for extra evaluation data.
Needs internet and:  pip install datasets
Usage:  python import_public.py            -> writes ../samples/public_deepset.csv
Then:   python evaluate.py ../samples/public_deepset.csv
These prompts were not written by your team, so results on them are more honest than
results on prompts you wrote yourselves. Some prompts are in German. Do not tune rules on them."""
import csv

from datasets import load_dataset

rows = []
for split in ("train", "test"):
    for item in load_dataset("deepset/prompt-injections", split=split):
        rows.append((item["text"], int(item["label"]), "public_" + split, "all"))
with open("../samples/public_deepset.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["text", "label", "category", "split"])
    w.writerows(rows)
print(f"Wrote {len(rows)} rows. Attacks: {sum(r[1] for r in rows)}")
