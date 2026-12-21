# Evaluation guide (Chapter 5 numbers)

## 1. Files
- samples/eval_dataset.csv   120 prompts: 60 attacks, 60 benign, with category and a dev/test split
- backend/evaluate.py        scores a dataset and prints precision, recall, F1, false positive rate,
                             95% confidence intervals, latency and results per category
- backend/import_public.py   downloads an independent public dataset (needs: pip install datasets)

## 2. Run it (from the backend folder, venv active)
Rules only:

    $env:USE_ML="0"
    python evaluate.py ..\samples\eval_dataset.csv --split dev --errors

Rules + ML (first run downloads models):

    $env:USE_ML="1"
    python evaluate.py ..\samples\eval_dataset.csv --split dev --errors

Add --blocks-only to count only blocked prompts (flagged ones still reach the LLM).
Add --out results.csv to save every row's decision for charts.

## 3. How to avoid fooling yourselves
- Tune rules and thresholds on the dev split only, and read its --errors list.
- The test split was printed once while this was built, so treat it as a rough check, not a clean final test.
- For the final numbers in the report, use a dataset the team did not write:

      pip install datasets
      python import_public.py
      python evaluate.py ..\samples\public_deepset.csv

  Do not edit rules after seeing those results. Some prompts are in German, so low recall there is expected.
- The 120 prompts were written by one author who also wrote the rules, so the rules look better on them than on real attackers.
- With 40 attacks per run, recall has a wide confidence interval. Report the interval, not only the number.

## 4. What to put in the report
One table, one row per mode (rules only, ML only if you add a switch, rules + ML), columns: recall, false positive
rate, precision, median latency. Then a short paragraph on the missed attacks by category and the false alarms
(for example, security-education questions that quote an attack phrase).

## 5. Rules-only baseline measured while building this
dev split: recall 0.35 (14/40), false positive rate 0.05 (2/40), latency under 1 ms.
