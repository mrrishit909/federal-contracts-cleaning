"""The project's check: the headline numbers again, in plain Python (csv module, Python's re), from the raw file.

    ./venv/bin/python check.py

Recomputes the FY2025 total, the take-backs, the naive totals, and every parent's total under the same name
normalisation (re-implemented with Python's regex engine), then compares with what DuckDB wrote to results/.
"""
import csv
import glob
import re
from collections import defaultdict
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
R = HERE / "results"
SUFFIX = re.compile(r"\b(INCORPORATED|INC|LLC|L L C|CORPORATION|CORP|CO|COMPANY|LTD|LP|LLP|PLC|HOLDINGS|HOLDING|THE)\b")


def norm(s):
    s = re.sub(r"[.,&/'()-]", " ", (s or "").upper())
    return re.sub(r"\s+", " ", SUFFIX.sub(" ", s)).strip()


def main():
    total = neg = naive_rows = 0.0
    n_neg = 0
    award_max, parent = {}, defaultdict(float)
    with open(glob.glob(str(HERE / "data" / "raw" / "Contracts_PrimeTransactions_*.csv"))[0], newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            ob = float(row["federal_action_obligation"])
            total += ob
            if ob < 0:
                neg += ob
                n_neg += 1
            v = float(row["current_total_value_of_award"] or 0)
            naive_rows += v
            k = row["contract_award_unique_key"]
            award_max[k] = max(award_max.get(k, v), v)
            parent[norm(row["recipient_parent_name"]) or norm(row["recipient_name"])] += ob
    t = pd.read_csv(R / "totals.csv").set_index("method")["dollars"]
    assert abs(total - t["FY2025 obligations (all transactions)"]) < 1
    assert abs(naive_rows - t["naive: add up award value on every row"]) < 1
    assert abs(sum(award_max.values()) - t["naive: award value once per award"]) < 1
    log = pd.read_csv(R / "cleaning_log.csv").set_index("item")
    assert n_neg == log.loc["modifications that take money back (negative)", "rows"]
    assert abs(neg - log.loc["modifications that take money back (negative)", "dollars"]) < 1
    assert len(parent) == log.loc["parents after name normalisation", "rows"]
    top = pd.read_csv(R / "top_parents.csv").query("method == 'by normalised parent name'")
    for _, r in top.iterrows():
        assert abs(parent[r["id"]] - r["dollars"]) < 1, (r["id"], parent[r["id"]], r["dollars"])
    mine = sorted(parent, key=parent.get, reverse=True)[:15]
    assert mine == list(top["id"]), (mine, list(top["id"]))
    print(f"OK: FY2025 total ${total / 1e9:.2f}B, {n_neg:,} take-backs (${neg / 1e9:.2f}B), both naive totals, "
          f"{len(parent):,} normalised parents and the top-15 ranking recompute in plain Python")


if __name__ == "__main__":
    main()
