"""Interactive command-line Espresso Tuner.

Usage (from the project_3 folder, virtual environment active):
    python src/tuner.py index           # once, builds the knowledge base index
    python src/cli.py                   # advice from condition C (RAG + computed facts)
    python src/cli.py --condition B_rag
    python src/cli.py --trial           # cup-trial mode: hidden random condition, logged

In --trial mode the condition is chosen at random and NOT shown, and every shot and its
advice is appended to eval/trials.csv. Fill in the outcome columns after the next shot.
"""

import argparse
import csv
import random
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tuner                                        # noqa: E402
from tuner import CONDITIONS, TASTES, recommend     # noqa: E402

TRIALS_PATH = tuner.ROOT / "eval" / "trials.csv"
ROAST_LEVELS = ["light", "medium", "medium-dark", "dark", "unknown"]

ACTION_TEXT = {
    "grind_finer": "Grind finer (smallest step), then re-pull.",
    "grind_coarser": "Grind coarser (smallest step), then re-pull.",
    "change_nothing": "Change nothing and pull the next shot the same way.",
    "check_prep_freshness_warmup": "Check prep, bean freshness, or machine warm-up, "
                                   "then re-pull at the same grind.",
}

TRIAL_FIELDS = [
    "trial_id", "timestamp", "condition", "model",
    "coffee", "roast_level", "roast_date", "brew_date", "dose_g", "time_s", "shot_count",
    "taste", "score_before", "notes",
    "action", "diagnosis", "reasoning", "sources",
    # fill these in by hand after the next shot:
    "followed_advice", "next_time_s", "next_taste", "next_score", "outcome",
]


# ---------------------------------------------------------------- input helpers
def ask_text(prompt, default=None):
    suffix = f" [{default}]" if default not in (None, "") else ""
    while True:
        value = input(f"{prompt}{suffix}: ").strip()
        if value:
            return value
        if default is not None:
            return default
        print("  Please enter a value.")


def ask_choice(prompt, options, default=None):
    """Accept an option by its full name or any unique prefix."""
    suffix = f" [{default}]" if default else ""
    while True:
        value = input(f"{prompt} ({'/'.join(options)}){suffix}: ").strip().lower()
        if not value and default:
            return default
        matches = [o for o in options if o == value] or [o for o in options if o.startswith(value) and value]
        if len(matches) == 1:
            return matches[0]
        print(f"  Please choose one of: {', '.join(options)}")


def ask_number(prompt, low, high, default=None, integer=False):
    suffix = f" [{default}]" if default is not None else ""
    while True:
        value = input(f"{prompt} ({low}-{high}){suffix}: ").strip()
        if not value and default is not None:
            return default
        try:
            number = float(value)
        except ValueError:
            print("  Please enter a number.")
            continue
        if not low <= number <= high:
            print(f"  Please enter a value between {low} and {high}.")
            continue
        if integer:
            if not number.is_integer():
                print("  Please enter a whole number.")
                continue
            return int(number)
        return int(number) if number.is_integer() else number


def ask_date(prompt, default=None):
    """YYYY-MM-DD, or press Enter to skip (unknown)."""
    suffix = f" [{default.isoformat()}]" if default else " [Enter to skip]"
    while True:
        value = input(f"{prompt} (YYYY-MM-DD){suffix}: ").strip()
        if not value:
            return default
        try:
            parsed = datetime.strptime(value, "%Y-%m-%d").date()
        except ValueError:
            print("  Please use the format YYYY-MM-DD, for example 2026-11-26.")
            continue
        if parsed > date.today():
            print("  That date is in the future.")
            continue
        return parsed


def collect_shot(shot_count, previous, trial):
    """Ask for the shot details. Coffee, roast and dose default to the previous shot."""
    prev = previous or {}
    print("\n--- Enter the shot details ---")
    shot = {
        "coffee": ask_text("Coffee name", prev.get("coffee")),
        "roast_level": ask_choice("Roast level", ROAST_LEVELS, prev.get("roast_level")),
        "roast_date": ask_date("Roast date", prev.get("roast_date")),
    }
    # Brew date drives "days off roast". Default is today; change it to enter an earlier shot.
    today = date.today()
    while True:
        brew = ask_date("Brew date", prev.get("brew_date", today))
        if shot["roast_date"] and brew < shot["roast_date"]:
            print("  Brew date cannot be before the roast date.")
            continue
        break
    shot["brew_date"] = brew
    if brew != today:
        shot["brew_label"] = "Brew date"          # do not label a past date as "today"
    shot["dose_g"] = ask_number("Dose in grams", 10, 25, prev.get("dose_g", 17))
    shot["shot_count"] = ask_number("Shot number in this session (1 = first shot after the machine was turned on)",
                                    1, 30, shot_count, integer=True)
    dose = shot["dose_g"]
    print(f"  Stop the shot at {2 * dose} g out (2:1) and note the time.")
    shot["time_s"] = ask_number("Time to reach 2:1, in seconds", 5, 90)
    shot["taste"] = ask_choice("Taste", TASTES)
    if trial:
        shot["score"] = ask_number("Score before advice (1-5)", 1, 5, integer=True)
    notes = input("Notes (optional, max 300 characters): ").strip()[:300]
    shot["notes"] = notes
    return shot


# ---------------------------------------------------------------- output / logging
def show(result, show_condition):
    print("\n" + "=" * 60)
    print("RECOMMENDATION:", ACTION_TEXT.get(result["action"], result["action"]))
    print("\nDiagnosis:", result["diagnosis"])
    print("Reasoning:", result["reasoning"])
    if result["sources"]:
        print("Based on:", "; ".join(result["sources"]))
    if show_condition:
        print(f"(condition: {result['condition']}, model: {result['model']})")
    print("=" * 60)


def log_trial(shot, result):
    new_file = not TRIALS_PATH.exists()
    trial_id = 1
    if not new_file:
        with open(TRIALS_PATH, newline="", encoding="utf-8") as f:
            trial_id = sum(1 for _ in csv.DictReader(f)) + 1
    row = {field: "" for field in TRIAL_FIELDS}
    row.update({
        "trial_id": trial_id,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "condition": result["condition"],
        "model": result["model"],
        "coffee": shot["coffee"],
        "roast_level": shot["roast_level"],
        "roast_date": shot["roast_date"].isoformat() if shot["roast_date"] else "",
        "brew_date": shot["brew_date"].isoformat(),
        "dose_g": shot["dose_g"],
        "time_s": shot["time_s"],
        "shot_count": shot["shot_count"],
        "taste": shot["taste"],
        "score_before": shot.get("score", ""),
        "notes": shot["notes"],
        "action": result["action"],
        "diagnosis": result["diagnosis"],
        "reasoning": result["reasoning"],
        "sources": "|".join(result["sources"]),
    })
    with open(TRIALS_PATH, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=TRIAL_FIELDS)
        if new_file:
            writer.writeheader()
        writer.writerow(row)
    print(f"(Trial {trial_id} logged to {TRIALS_PATH.name}. After your next shot, fill in "
          f"followed_advice, next_time_s, next_taste, next_score and outcome.)")


# ---------------------------------------------------------------- main loop
def main(argv=None):
    parser = argparse.ArgumentParser(description="Espresso Tuner (2:1 recipe)")
    parser.add_argument("--condition", default="C_rag_facts", choices=list(CONDITIONS))
    parser.add_argument("--model", default=tuner.MODEL_DEV)
    parser.add_argument("--trial", action="store_true",
                        help="hidden random condition, log each shot to eval/trials.csv")
    args = parser.parse_args(argv)

    print("Espresso Tuner: grind advice for a fixed 2:1 recipe. Press Ctrl+C to quit.")
    shot_count, previous = 1, None
    try:
        while True:
            shot = collect_shot(shot_count, previous, args.trial)
            condition = random.choice(list(CONDITIONS)) if args.trial else args.condition
            try:
                result = recommend(shot, condition, model=args.model)
            except Exception as error:
                print(f"\nCould not get a recommendation: {type(error).__name__}: {error}")
                if "collection" in str(error).lower():
                    print("Hint: build the index first with  python src/tuner.py index")
                break
            show(result, show_condition=not args.trial)
            if args.trial:
                log_trial(shot, result)
            again = input("\nPull another shot with the same coffee? (y/n) [y]: ").strip().lower()
            if again.startswith("n"):
                break
            previous, shot_count = shot, shot["shot_count"] + 1
    except (KeyboardInterrupt, EOFError):
        print("\nBye.")


if __name__ == "__main__":
    main()
