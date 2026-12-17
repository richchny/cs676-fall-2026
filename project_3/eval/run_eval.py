"""Run every scenario through every condition and save the results to a CSV.

Usage (run from the project_3 folder, with the virtual environment active):
    python eval/run_eval.py --runs 1 --limit 2          # quick test: 2 scenarios x 3 conditions
    python eval/run_eval.py --runs 3                    # full run with the development model
    python eval/run_eval.py --runs 3 --model claude-sonnet-5-5 --out eval/results_sonnet.csv

Results are written one row at a time. If the run stops (network error, Ctrl+C),
run the same command again and it picks up where it left off.
"""

import argparse
import csv
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import tuner                                        # noqa: E402
from tuner import CONDITIONS, recommend             # noqa: E402

SCENARIOS_PATH = ROOT / "eval" / "scenarios.csv"
BREW_DATE = date(2026, 12, 16)                      # fixed, so days off roast is reproducible

FIELDS = [
    "scenario_id", "category", "condition", "run", "model",
    "action", "expected_action", "acceptable_alt", "action_correct", "action_acceptable",
    "expected_sections", "retrieved_titles", "retrieval_hit",
    "sources", "cites_expected", "retries",
    "diagnosis", "reasoning",
    "invented_claims",                              # fill in by hand: Y or N
]


def scenario_to_shot(row):
    """Turn one scenario row into the shot dict that tuner.recommend() expects."""
    days = row["days_off_roast"]
    dose = float(row["dose_g"])
    return {
        "coffee": row["coffee"],
        "roast_level": row["roast_level"],
        "roast_date": BREW_DATE - timedelta(days=int(days)) if pd.notna(days) else None,
        "brew_date": BREW_DATE,
        "dose_g": int(dose) if dose.is_integer() else dose,
        "time_s": float(row["time_s"]),
        "shot_count": int(row["shot_count"]),
        "taste": row["taste"],
        "notes": row["notes"] if pd.notna(row["notes"]) else "",
    }


def split_titles(text):
    return [t.strip() for t in str(text).split("|") if t.strip() and str(text) != "nan"]


def any_match(expected, found):
    """True if any expected section title appears among the found titles (case-insensitive)."""
    found = [f.lower().strip() for f in found]
    for e in (x.lower().strip() for x in expected):
        if any(e in f or f in e for f in found if f):
            return True
    return False


def build_row(scenario, condition, run, model, result):
    expected = split_titles(scenario["expected_sections"])
    retrieved = result.get("retrieved_titles", [])
    sources = [str(s) for s in result.get("sources", [])]
    alt = scenario["acceptable_alt"] if pd.notna(scenario["acceptable_alt"]) else ""
    acceptable = {scenario["expected_action"], alt} - {""}
    uses_rag = CONDITIONS[condition]["use_rag"]
    return {
        "scenario_id": scenario["id"],
        "category": scenario["category"],
        "condition": condition,
        "run": run,
        "model": model,
        "action": result["action"],
        "expected_action": scenario["expected_action"],
        "acceptable_alt": alt,
        "action_correct": int(result["action"] == scenario["expected_action"]),
        "action_acceptable": int(result["action"] in acceptable),
        "expected_sections": "|".join(expected),
        "retrieved_titles": "|".join(retrieved),
        "retrieval_hit": int(any_match(expected, retrieved)) if uses_rag else "",
        "sources": "|".join(sources),
        "cites_expected": int(any_match(expected, sources)) if uses_rag else "",
        "retries": result.get("retries", 0),
        "diagnosis": result.get("diagnosis", ""),
        "reasoning": result.get("reasoning", ""),
        "invented_claims": "",
    }


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=tuner.MODEL_DEV)
    parser.add_argument("--runs", type=int, default=3, help="repeats per scenario and condition")
    parser.add_argument("--limit", type=int, default=None, help="only the first N scenarios")
    parser.add_argument("--out", default=str(ROOT / "eval" / "results.csv"))
    args = parser.parse_args(argv)

    scenarios = pd.read_csv(SCENARIOS_PATH)
    if args.limit:
        scenarios = scenarios.head(args.limit)

    out_path = Path(args.out)
    done = set()
    if out_path.exists():
        old = pd.read_csv(out_path)
        done = set(zip(old.scenario_id, old.condition, old.run))
    write_header = not out_path.exists()

    total = len(scenarios) * len(CONDITIONS) * args.runs
    count = 0
    with open(out_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if write_header:
            writer.writeheader()
        for _, scenario in scenarios.iterrows():
            shot = scenario_to_shot(scenario)
            for condition in CONDITIONS:
                for run in range(1, args.runs + 1):
                    count += 1
                    if (scenario["id"], condition, run) in done:
                        continue
                    try:
                        result = recommend(shot, condition, model=args.model)
                    except Exception as error:          # keep going; rerun to fill gaps
                        print(f"[{count}/{total}] {scenario['id']} {condition} run{run} "
                              f"FAILED: {type(error).__name__}: {error}")
                        continue
                    row = build_row(scenario, condition, run, args.model, result)
                    writer.writerow(row)
                    f.flush()
                    print(f"[{count}/{total}] {scenario['id']} {condition} run{run}: "
                          f"{row['action']} (expected {row['expected_action']})")
    print(f"Done. Results in {out_path}")


if __name__ == "__main__":
    main()
