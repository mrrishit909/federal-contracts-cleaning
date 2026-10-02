"""Steps 2-4: profile, clean and roll up a year of federal IT-services contract transactions.

    ./venv/bin/python clean.py   -> results/totals.csv, cleaning_log.csv, quality_checks.csv, name_variants.csv,
                                     parent_merges.csv, top_parents.csv, competition.csv

Source rows are transactions: every award's base action and each later modification is its own row. The traps:
  1. current_total_value_of_award repeats the whole award (often a multi-year ceiling) on every row.
  2. Modifications can take money back (negative federal_action_obligation).
  3. One company appears under several spellings, and parents appear under several names and IDs.
The fiscal-year spend is the sum of federal_action_obligation over the year's transactions.
"""
import glob
from pathlib import Path

import duckdb
import pandas as pd

HERE = Path(__file__).parent
R = HERE / "results"
SUFFIXES = "INCORPORATED|INC|LLC|L L C|CORPORATION|CORP|CO|COMPANY|LTD|LP|LLP|PLC|HOLDINGS|HOLDING|THE"
# punctuation to spaces, legal suffixes and "holdings" out, spaces collapsed: "Leidos Holdings, Inc." -> "LEIDOS"
NORM = ("trim(regexp_replace(regexp_replace(regexp_replace(upper({c}), '[.,&/''()-]', ' ', 'g'), "
        "'\\b(" + SUFFIXES + ")\\b', ' ', 'g'), '\\s+', ' ', 'g'))")


def main():
    raw = glob.glob(str(HERE / "data" / "raw" / "Contracts_PrimeTransactions_*.csv"))[0]
    con = duckdb.connect()
    con.execute(f"CREATE TABLE raw AS SELECT * FROM read_csv('{raw}', all_varchar = true, header = true)")
    con.execute(f"""
        CREATE TABLE tx AS
        SELECT contract_transaction_unique_key AS tx_key, contract_award_unique_key AS award_key, modification_number,
               CAST(action_date AS DATE) AS action_date, TRY_CAST(federal_action_obligation AS DOUBLE) AS obligation,
               TRY_CAST(current_total_value_of_award AS DOUBLE) AS award_value_as_listed,
               awarding_agency_name AS agency, recipient_uei AS uei, recipient_name, recipient_name_raw,
               recipient_parent_uei AS parent_uei, recipient_parent_name AS parent_name,
               coalesce(nullif({NORM.format(c='recipient_parent_name')}, ''), {NORM.format(c='recipient_name')}) AS parent_key,
               naics_code, extent_competed_code, TRY_CAST(number_of_offers_received AS INTEGER) AS offers
          FROM raw""")

    q = lambda s: con.execute(s).df()
    checks = q("""
        SELECT 'one row per transaction key' AS check_, count(*) - count(DISTINCT tx_key) AS failing_rows FROM tx
        UNION ALL SELECT 'action date inside FY2025 (Oct 2024 - Sep 2025)', count(*) FILTER (WHERE action_date NOT BETWEEN DATE '2024-10-01' AND DATE '2025-09-30') FROM tx
        UNION ALL SELECT 'obligation is a number', count(*) FILTER (WHERE obligation IS NULL) FROM tx
        UNION ALL SELECT 'NAICS is IT services (5415xx)', count(*) FILTER (WHERE naics_code NOT LIKE '5415%') FROM tx
        UNION ALL SELECT 'recipient has a UEI', count(*) FILTER (WHERE uei IS NULL) FROM tx
        UNION ALL SELECT 'recipient has a parent name', count(*) FILTER (WHERE parent_name IS NULL) FROM tx""")
    checks["passed"] = checks["failing_rows"] == 0
    checks.to_csv(R / "quality_checks.csv", index=False)

    totals = q("""
        SELECT 'naive: add up award value on every row' AS method, sum(award_value_as_listed) AS dollars FROM tx
        UNION ALL SELECT 'naive: award value once per award', sum(v) FROM (SELECT max(award_value_as_listed) v FROM tx GROUP BY award_key)
        UNION ALL SELECT 'positive obligations only (ignore take-backs)', sum(obligation) FILTER (WHERE obligation > 0) FROM tx
        UNION ALL SELECT 'FY2025 obligations (all transactions)', sum(obligation) FROM tx""")
    totals["times_the_correct_total"] = (totals["dollars"] / totals["dollars"].iloc[-1]).round(2)
    totals.to_csv(R / "totals.csv", index=False)

    log = q("""
        SELECT 'transactions' AS item, count(*) AS rows, sum(obligation) AS dollars FROM tx
        UNION ALL SELECT 'modifications that take money back (negative)', count(*), sum(obligation) FROM tx WHERE obligation < 0
        UNION ALL SELECT 'zero-dollar modifications', count(*), 0 FROM tx WHERE obligation = 0
        UNION ALL SELECT 'distinct awards', count(DISTINCT award_key), NULL FROM tx
        UNION ALL SELECT 'recipients (UEI)', count(DISTINCT uei), NULL FROM tx
        UNION ALL SELECT 'recipient spellings (raw name)', count(DISTINCT recipient_name_raw), NULL FROM tx
        UNION ALL SELECT 'parent names', count(DISTINCT parent_name), NULL FROM tx
        UNION ALL SELECT 'parent UEIs', count(DISTINCT parent_uei), NULL FROM tx
        UNION ALL SELECT 'parents after name normalisation', count(DISTINCT parent_key), NULL FROM tx""")
    log.to_csv(R / "cleaning_log.csv", index=False)

    q("""SELECT spellings, count(*) AS recipients FROM (SELECT uei, count(DISTINCT recipient_name_raw) AS spellings FROM tx GROUP BY uei)
          GROUP BY 1 ORDER BY 1""").to_csv(R / "name_variants.csv", index=False)
    q("""SELECT parent_key, count(DISTINCT parent_name) AS names, count(DISTINCT parent_uei) AS parent_ueis,
                string_agg(DISTINCT parent_name, ' | ') AS merged_names, round(sum(obligation)) AS dollars
           FROM tx GROUP BY 1 HAVING count(DISTINCT parent_name) > 1 ORDER BY dollars DESC""").to_csv(R / "parent_merges.csv", index=False)

    ways = {"by parent UEI": "parent_uei", "by parent name as written": "parent_name", "by normalised parent name": "parent_key"}
    tops = []
    for label, col in ways.items():
        t = q(f"""SELECT {col} AS id, any_value(parent_name) AS example_name, sum(obligation) AS dollars FROM tx GROUP BY 1
                  ORDER BY dollars DESC LIMIT 15""")
        t.insert(0, "method", label)
        t["rank"] = range(1, len(t) + 1)
        tops.append(t)
    pd.concat(tops).to_csv(R / "top_parents.csv", index=False)

    q("""SELECT CASE WHEN offers = 1 THEN 'one offer' WHEN offers >= 2 THEN 'two or more offers' ELSE 'not recorded' END AS competition,
                count(*) AS transactions, round(sum(obligation)) AS dollars, round(100.0 * sum(obligation) / sum(sum(obligation)) OVER (), 1) AS pct_dollars
           FROM tx WHERE modification_number = '0' OR modification_number IS NULL GROUP BY 1 ORDER BY 2 DESC""").to_csv(R / "competition.csv", index=False)

    for f in ["quality_checks", "totals", "cleaning_log", "name_variants", "competition"]:
        print(f"== {f}\n", pd.read_csv(R / f"{f}.csv").to_string(index=False))
    print(pd.read_csv(R / "top_parents.csv").groupby("method").head(5).to_string(index=False))


if __name__ == "__main__":
    main()
