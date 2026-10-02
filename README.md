# Federal IT contracts, cleaned: who really won the most?

How much did the US government spend on IT services contracts in fiscal 2025, and which companies won the most? Both
questions have easy wrong answers in USAspending's transaction data. This project cleans one year of it (124,996 IT-
services contract transactions, NAICS 5415) and shows how far the easy answers are off.

Build log: https://mrrishit909.github.io/projects/federal-contracts-cleaning/

## Data

USAspending custom transaction download: contract awards (types A–D) with NAICS 5415xx and action dates from
1 October 2024 to 30 September 2025. `download.py` requests and fetches it. The 25 MB zip is not committed; the full
1.9 GB archive was too slow to download (about 430 KB/s).

## Steps

| Step | File | What it does |
|---|---|---|
| 1 | `download.py` | the filtered download |
| 2-4 | `clean.py` (DuckDB SQL) | quality checks; the right total; name variants; the parent roll-up three ways; competition |
| 5 | `check.py` | the headline numbers again in plain Python |
| 6 | `charts.py` | charts |

## The traps

**1. Adding up the wrong column.** Each row is a transaction: the base award, or a later modification. The column
`current_total_value_of_award` repeats the whole award, often a multi-year ceiling, on every row.

| Method | Total | vs correct |
|---|---|---|
| award value on every row | $1,855.3B | 26.4× |
| award value once per award | $340.0B | 4.84× |
| positive obligations only | $73.8B | 1.05× |
| **FY2025 obligations, all transactions** | **$70.3B** | 1× |

![totals](charts/01_totals.png)

**2. Money taken back.** 13,389 modifications de-obligate money, −$3.56B in all. Leaving them out overstates spend by 5%.

**3. One company, many spellings.** 830 of 6,511 companies (by UEI) appear under more than one spelling in the year,
for example "WORLD WIDE TECHNOLOGY, LLC" and "WORLD WIDE TECHNOLOGY INCORPORATED". The data also carries company
history: one UEI moves from HP Enterprise Services to Perspecta to Peraton.

**4. Parents split three ways.**
- **By parent ID:** General Dynamics has two parent UEIs, so it splits.
- **By parent name as written:** Leidos appears as "LEIDOS HOLDINGS, INC.", "LEIDOS, INC." and "LEIDOS INC".
- **By normalised parent name:** punctuation, legal suffixes and "holdings" removed. This merges 94 names into 46
  companies (`results/parent_merges.csv`, published for review because suffix-stripping can occasionally join two
  different firms).

| Rank by | #1 | Leidos | General Dynamics |
|---|---|---|---|
| parent UEI | Booz Allen ($3.34B) | 3rd | split, 7th |
| parent name as written | Booz Allen ($3.34B) | 4th | 2nd |
| normalised parent name | **Leidos ($3.73B)** | 1st | 3rd |

![ranking](charts/02_ranking.png)

## Also in the data

Among new awards (base actions only):
- 32.2% of dollars went to contracts that received a single offer;
- 39.2% went to contracts with two or more offers;
- for 28.7% the number of offers wasn't recorded.

## Quality checks

`results/quality_checks.csv`:
- every transaction key is unique;
- every date is inside FY2025, every obligation is a number, every NAICS code is 5415xx, and every recipient has a UEI;
- 12 rows have no parent name; those fall back to the recipient's own name.

## The check

`check.py` reads the raw CSV with Python's `csv` module and re-implements the name normalisation with Python's `re`.
It matches DuckDB on the total, the take-backs, both naive totals, the 6,147 normalised parents, and the top-15 ranking.

## Not done

- Name normalisation is rule-based; no fuzzy matching (for example "SIERRA 7" vs "SIERRA7" is caught only within one UEI).
- Subawards (also in the download) are not analysed.
- Inflation, and contract type (fixed-price vs cost-plus), are not considered.
