"""Step 5: charts.   ./venv/bin/python charts.py -> charts/01_totals.png, 02_ranking.png, 03_spellings.png"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).parent
R = HERE / "results"
INK, DIM, GRID, BG, BLUE, ORANGE, GRAY = "#f2f2f0", "#8a8a87", "#1d1d1d", "#0b0b0b", "#3987e5", "#d95926", "#9a9a96"
plt.rcParams.update({"figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG, "text.color": INK,
                     "axes.edgecolor": "#3a3a3a", "axes.labelcolor": DIM, "xtick.color": DIM, "ytick.color": DIM,
                     "axes.grid": True, "axes.axisbelow": True, "grid.color": GRID, "grid.linewidth": 1,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "font.family": ["Helvetica Neue", "Arial", "DejaVu Sans"], "font.size": 11, "axes.titlesize": 13,
                     "axes.titlelocation": "left", "axes.titlepad": 12})


def save(fig, name):
    fig.tight_layout(); fig.savefig(HERE / "charts" / name, dpi=150); plt.close(fig)


def main():
    (HERE / "charts").mkdir(exist_ok=True)
    t = pd.read_csv(R / "totals.csv").iloc[::-1]
    fig, ax = plt.subplots(figsize=(10, 3.4))
    ax.barh(t["method"], t["dollars"] / 1e9, color=[BLUE] + [ORANGE] * 3, height=0.55)
    for i, (v, x) in enumerate(zip(t["dollars"], t["times_the_correct_total"])):
        ax.text(v / 1e9 * 1.15, i, f"${v / 1e9:,.1f}B" + ("" if x == 1 else f"  ({x:g}x)"), va="center", color=INK, fontsize=9.5)
    ax.set_xscale("log"); ax.set_xlim(30, 10000); ax.grid(axis="y", visible=False)
    ax.set_xlabel("federal IT-services contract dollars, FY2025 (log scale)")
    ax.set_title("How much did the government spend? It depends which column you add up")
    save(fig, "01_totals.png")

    tp = pd.read_csv(R / "top_parents.csv")
    norm = tp[tp["method"] == "by normalised parent name"].head(8)
    names = {"LEIDOS": "Leidos", "BOOZ ALLEN HAMILTON": "Booz Allen Hamilton", "GENERAL DYNAMICS": "General Dynamics",
             "ACCENTURE": "Accenture", "CACI INTERNATIONAL": "CACI", "SCIENCE APPLICATIONS INTERNATIONAL": "SAIC",
             "DELOITTE CONSULTING": "Deloitte", "PERATON": "Peraton", "ORACLE": "Oracle", "FCN": "FCN", "CGI FEDERAL": "CGI Federal"}
    methods = ["by parent UEI", "by parent name as written", "by normalised parent name"]
    fig, ax = plt.subplots(figsize=(10, 4.4))
    for _, r in norm.iterrows():
        key = r["id"]
        ranks = []
        for m in methods:
            sub = tp[tp["method"] == m].copy()
            sub["key"] = sub["example_name"].map(lambda s: s) if m != "by normalised parent name" else sub["id"]
            hit = sub[sub["example_name"].str.upper().str.replace(r"[^A-Z ]", "", regex=True).str.contains(key.split()[0])]
            ranks.append(hit["rank"].min() if len(hit) else np.nan)
        col = {"LEIDOS": ORANGE, "GENERAL DYNAMICS": BLUE}.get(key, GRAY)
        ax.plot(range(3), ranks, color=col, marker="o", linewidth=2 if col != GRAY else 1.2)
        ax.text(2.06, ranks[2], names.get(key, key.title()), va="center", color=INK, fontsize=9.5)
    ax.set_xticks(range(3), ["parent ID (UEI)", "parent name as written", "parent name, normalised"])
    ax.invert_yaxis(); ax.set_yticks(range(1, 16, 2)); ax.set_ylabel("rank by FY2025 obligations"); ax.set_xlim(-0.2, 2.6)
    ax.set_title("Who is the biggest federal IT contractor? Leidos goes from 3rd or 4th to 1st once names are cleaned")
    save(fig, "02_ranking.png")

    v = pd.read_csv(R / "name_variants.csv")
    fig, ax = plt.subplots(figsize=(10, 3.2))
    ax.bar(v["spellings"].astype(str), v["recipients"], color=[GRAY] + [BLUE] * (len(v) - 1), width=0.55)
    for i, n in enumerate(v["recipients"]):
        ax.text(i, n + 60, f"{n:,}", ha="center", color=INK, fontsize=10)
    ax.set_xlabel("different spellings of the same company (same UEI) in one year"); ax.set_ylabel("companies")
    ax.grid(axis="x", visible=False); ax.set_ylim(0, 6500)
    ax.set_title(f"{v.loc[v['spellings'] > 1, 'recipients'].sum():,} of {v['recipients'].sum():,} companies appear under more than one spelling")
    save(fig, "03_spellings.png")
    print("charts written")


if __name__ == "__main__":
    main()
