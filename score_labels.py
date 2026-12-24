"""Measure the classifier against hand labels.

python score_labels.py sample   writes data/label_sheet.csv: 100 random entries, without the classifier's answers
python score_labels.py          compares the filled-in sheet (pass / fail / unknown) with data/results.csv
python score_labels.py ai       does the same for data/ai_labels.csv, which Claude labeled by reading each entry
"""
import sys
from pathlib import Path

import pandas as pd

DATA = Path(__file__).parent / "data"
SHEET = DATA / "label_sheet.csv"
TESTS = ["seed_oil_free", "additive_free", "clean"]
results = pd.read_csv(DATA / "results.csv", keep_default_na=False)

if sys.argv[1:] == ["sample"]:
    if SHEET.exists():
        raise SystemExit(f"{SHEET} already exists; move it first so your labels are not overwritten.")
    sheet = results.sample(100, random_state=1)[["restaurant", "item", "ingredients"]]
    sheet.assign(**{t: "" for t in TESTS}).to_csv(SHEET, index=False, encoding="utf-8-sig")
    raise SystemExit(f"Wrote {SHEET}")

labels = pd.read_csv(DATA / "ai_labels.csv" if sys.argv[1:] == ["ai"] else SHEET, keep_default_na=False, encoding="utf-8-sig")
both = labels[["restaurant", "item", *TESTS]].merge(results, on=["restaurant", "item"], suffixes=("_true", "_pred"), validate="one_to_one")
for test in TESTS:
    true, pred = both[f"{test}_true"].str.strip().str.lower(), both[f"{test}_pred"]
    done = true.isin(["pass", "fail", "unknown"])
    if not done.any():
        print(f"{test}: no labels yet")
        continue
    true, pred = true[done], pred[done]
    hit = ((true == "fail") & (pred == "fail")).sum()
    print(f"{test}: {done.sum()} labels, agreement {(true == pred).mean():.0%}, "
          f"flagged correctly {hit}/{(pred == 'fail').sum()}, problems caught {hit}/{(true == 'fail').sum()}")
    for i in true.index[true != pred]:
        print(f"   check: {both.restaurant[i]} / {both.item[i]}: you said {true[i]}, classifier said {pred[i]}")
