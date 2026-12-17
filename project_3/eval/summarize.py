"""Summarize eval/results.csv into tables for the README.

Usage:
    python eval/summarize.py
    python eval/summarize.py eval/results_sonnet.csv
"""

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "eval" / "results.csv"
df = pd.read_csv(path)
order = ["A_plain", "B_rag", "C_rag_facts"]


def pct(series):
    series = pd.to_numeric(series, errors="coerce").dropna()
    return round(100 * series.mean(), 1) if len(series) else float("nan")


def modal_share(actions):
    """Share of runs that agree with the most common action (1.0 = fully consistent)."""
    return actions.value_counts().iloc[0] / len(actions)


# ---- overall, by condition
rows = []
for cond in order:
    d = df[df.condition == cond]
    if d.empty:
        continue
    consistency = d.groupby("scenario_id").action.apply(modal_share).mean()
    rows.append({
        "condition": cond,
        "outputs": len(d),
        "action correct %": pct(d.action_correct),
        "action acceptable %": pct(d.action_acceptable),
        "retrieval hit %": pct(d.retrieval_hit),
        "cites expected %": pct(d.cites_expected),
        "invalid action %": pct(d.action.isin(["INVALID_ACTION", "PARSE_ERROR"])),
        "avg retries": round(d.retries.mean(), 2),
        "consistency %": round(100 * consistency, 1),
    })
overall = pd.DataFrame(rows)
print("\n=== Overall, by condition ===")
print(overall.to_string(index=False))

# ---- by scenario category
by_cat = (df.groupby(["category", "condition"]).action_correct.apply(pct).unstack("condition"))
by_cat = by_cat[[c for c in order if c in by_cat.columns]]
print("\n=== Action correct %, by scenario category ===")
print(by_cat.to_string())

# ---- scenarios where the conditions disagree most (good error-analysis candidates)
per = df.groupby(["scenario_id", "condition"]).action_correct.mean().unstack("condition")
per = per[[c for c in order if c in per.columns]]
per["spread"] = per.max(axis=1) - per.min(axis=1)
print("\n=== Share of runs correct, per scenario (largest differences first) ===")
print(per.sort_values("spread", ascending=False).round(2).to_string())

# ---- optional: manual 'invented claims' review
if "invented_claims" in df.columns and df.invented_claims.notna().any():
    reviewed = df[df.invented_claims.isin(["Y", "N"])]
    if len(reviewed):
        print("\n=== Invented claims (hand-reviewed rows only) ===")
        print(reviewed.groupby("condition").invented_claims
              .apply(lambda s: f"{(s == 'Y').sum()} of {len(s)} flagged").to_string())

overall.to_csv(path.with_name(path.stem + "_summary.csv"), index=False)
print(f"\nSaved {path.stem}_summary.csv")
