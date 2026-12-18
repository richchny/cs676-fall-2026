# Espresso Tuner: A Grounded Grind-Adjustment Assistant for Dialing In Espresso

**Author:** Richard Chen
**Status:** Final submission. The original proposal is kept unchanged in [project3_proposal.md](project3_proposal.md).

---

## 1. What this project does

Dialing in espresso means adjusting variables (mostly grind size) until a shot tastes balanced. Beginners often chase the wrong variable: they grind finer when the real problem is a cold machine, unusual bean age, or channeling. General-purpose chatbots can give grind advice, but the answers are not tied to any checkable source.

**Espresso Tuner** is a command-line assistant for a fixed **2:1 output-to-input recipe** (for example, 17 g in, 34 g out). The user enters the shot they just pulled (coffee, roast level, roast date, dose, time to reach 2:1, taste, notes). The tuner then:

1. calculates facts in plain Python (flow rate, where the time sits relative to the 25-30 s window, days off roast, early-session flag),
2. retrieves the most relevant sections from a small knowledge base of dial-in principles (RAG), and
3. asks Claude for one recommended action, with a diagnosis, reasoning, and the knowledge base sections it used.

The action is always one of four labels: **grind finer**, **grind coarser**, **change nothing**, or **check prep / freshness / warm-up** (then re-pull).

The project is also an experiment. It compares three versions of the same assistant on 20 written test scenarios:

| Condition | What the model receives |
|---|---|
| **A. Plain LLM** | shot data only |
| **B. RAG** | shot data + retrieved knowledge base sections |
| **C. RAG + facts** | B + facts calculated in Python |

## 2. Why I chose this project

I am interested in espresso and have been dialing in shots at home for two years. Dial-in is a good fit for an AI project: it has measurable inputs (dose, time, yield), observable outcomes (taste), and a real risk of plausible-sounding but wrong advice, which makes it possible to evaluate a system instead of just demoing it.

## 3. Technologies and tools

| Component | Tool |
|---|---|
| Language | Python 3 |
| LLM | Claude via the Anthropic API (`claude-haiku-5-5` for all reported results) |
| Structured output | Claude tool use with a fixed schema (the action is restricted to four labels) |
| Retrieval | ChromaDB (local vector store, default embedding model) |
| Knowledge base | One Markdown file, `knowledge_base.md`, 11 sections; each section is one retrieval chunk |
| Data handling | pandas |
| Config | `python-dotenv` (`.env` holds the API key and is not committed) |

## 4. Repository structure

```
project_3/
├── README.md
├── project3_proposal.md      # original proposal, unchanged
├── knowledge_base.md         # 11 sections of dial-in knowledge
├── requirements.txt
├── .env.example              # copy to .env and add your key
├── src/
│   ├── tuner.py              # core pipeline: index, retrieve, facts, prompt, LLM call
│   └── cli.py                # interactive command-line tuner (+ --trial logging mode)
└── eval/
    ├── scenarios.csv         # 20 scenarios with answer keys
    ├── run_eval.py           # runs every scenario through A, B and C
    ├── summarize.py          # builds the summary tables
    ├── results.csv           # v1 results
    ├── results_v2.csv        # v2 results
    └── invented_claims_review.csv  # 30 sampled v2 outputs with the invented-claims judgments
```

## 5. How the pipeline works

1. **Index (once).** `knowledge_base.md` is split at each `##` heading and stored in ChromaDB.
2. **Retrieve.** The shot is turned into a search query (taste, time, shot number, bean age if known, notes) and the 4 closest sections are returned.
3. **Facts.** `compute_facts()` calculates yield, flow rate (g/s), whether the time is inside the 25-30 s window, whether the shot is early in the session (shots 1-3), and days off roast. These are given to the model in condition C only.
4. **Prompt.** `build_prompt()` assembles one fixed template. Conditions A, B and C differ only in which blocks are included. Shot notes are wrapped in tags and the model is told to treat them as data, not instructions.
5. **Answer.** Claude must answer by calling a `submit_recommendation` tool whose schema limits `action` to the four labels. If the model returns an invalid action, the call is retried up to twice. The first attempt uses temperature 0.

Inputs are validated in code (dose 10-25 g, time 5-90 s, taste from a fixed list), so the model never sees free-form form fields.

## 6. How to run

All commands run from the `project_3` folder.

**Set up**

```
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # then edit .env and paste your Anthropic API key
```

**Build the knowledge base index (once, and again if `knowledge_base.md` changes).** The first run downloads a small embedding model, so it needs an internet connection.

```
python src/tuner.py index
```

**Use the tuner**

```
python src/cli.py                  # asks for a shot, prints a recommendation
python src/cli.py --condition B_rag
python src/cli.py --model claude-sonnet-5-5
python src/tuner.py demo           # runs one sample shot through A, B and C
```

The tool asks for a roast date and a brew date (default: today), and days off roast is calculated from those two dates, so an earlier shot can be entered with the correct bean age. After each recommendation you can pull another shot; the shot number defaults to the previous number plus one (and can be changed, for example if you start by entering your third shot of the day), and coffee, roast, brew date and dose are pre-filled. The tool does not remember earlier shots or advice. It uses `claude-haiku-5-5` unless you pass `--model`.

**Trial-logging mode.** `python src/cli.py --trial` picks a condition at random without showing it, asks for a score before showing advice, and appends each shot and its advice to `eval/trials.csv`, with empty columns to fill in after the next shot.

**Reproduce the evaluation**

```
python eval/run_eval.py --runs 3 --out eval/results_v2.csv
python eval/summarize.py eval/results_v2.csv
```

This makes 180 calls (20 scenarios x 3 conditions x 3 runs). Results are saved one row at a time, so an interrupted run resumes when the same command is repeated. With the Haiku model the cost was a few cents.

## 7. Knowledge base

`knowledge_base.md` has 11 short sections: the standard 2:1 recipe, reading time and taste together, sour shots, bitter shots, when sour and bitter are confusing, channeling, machine warm-up, bean freshness, dose/puck prep/measurement, day-to-day variability, and when to change nothing. Each section follows a pattern of symptom, likely cause, what to try, caveat, and a recommended action.

It is written from general dial-in practice (sour means finer, bitter means coarser, 2:1 in about 25-30 s). Several sections also include statistics computed from my own shot log (about 1,050 timed shots over two years, a Breville machine, two grinders), for example:

- median time to reach 2:1 was 29 s, and shots noted "good" had a middle half of 25-35 s;
- on repeat shots with the same recipe, the second shot ran about 2-3 s longer than the first (warm-up drift), levelling off after about the third shot;
- the first shot of a session at the same coffee, grinder and setting varied with a standard deviation of about 4-5 s from day to day.

These are one person's data, labelled as such in the file. The log itself is not included in this repository.

## 8. Evaluation

**Scenarios.** `eval/scenarios.csv` holds 20 scenarios I wrote from my own experience, each with an expected action, an optional acceptable alternative, the sections that should be retrieved, and a rationale:

- 6 classic cases (fast and sour, slow and bitter),
- 5 change-nothing cases (balanced taste, or in-window shots where the roast explains the taste),
- 9 trap cases, where the obvious answer from taste or time alone is wrong (first shot of the day, channeling, very fresh or stale beans, an underfilled basket, slow-but-sour, in-window-but-sour).

The expected actions are 3 grind finer, 3 grind coarser, 5 change nothing and 9 check prep/freshness/warm-up. The answer key was finished before any results were seen and was not changed afterwards.

**Runs.** Each scenario was run 3 times per condition (60 outputs per condition) on `claude-haiku-5-5`. In the evaluation every scenario uses a fixed brew date (2026-12-16), with the roast date set so that days off roast equals the value in `scenarios.csv`, so results do not depend on the day the script is run.

**Metrics**

- *Action correct*: the chosen action equals the expected action. (Direction is encoded in the label, so it is not scored separately.)
- *Action acceptable*: the action equals the expected action or the listed alternative.
- *Retrieval hit*: at least one expected section was retrieved (B and C only). This is lenient, so I also report full recall (all expected sections retrieved).
- *Cites expected*: the answer cites at least one expected section (B and C only).
- *Consistency*: how often the 3 runs of a scenario agree with their most common action.
- *Invented claims*: reviewed on a random sample of 10 v2 outputs per condition (Section 9).

**Two versions of the system were run.**

- **v1** was the planned first run.
- Error analysis found a flaw in the prompt: it gave the roast date but never said today's date, so conditions A and B could not judge bean age (in 33 of 60 plain-LLM outputs the model claimed the roast date was "in the future"). **v2** fixes this by adding the brew date to the prompt and the bean age to the retrieval query. The scenarios and answer key were not changed. v2 is a post-hoc fix made after seeing v1 results, so it is less clean than a pre-planned test, and both are reported.

## 9. Results

### Overall, by condition

| | v1 exact | v1 acceptable | v2 exact | v2 acceptable |
|---|---|---|---|---|
| **A. Plain LLM** | 73.3% | 83.3% | 68.3% | 75.0% |
| **B. RAG** | 83.3% | 100.0% | 83.3% | 91.7% |
| **C. RAG + facts** | 76.7% | 95.0% | 81.7% | 96.7% |

| | v1 retrieval hit | v1 cites expected | v1 consistency | v2 retrieval hit | v2 cites expected | v2 consistency | v2 invalid action |
|---|---|---|---|---|---|---|---|
| A | n/a | n/a | 98.3% | n/a | n/a | 86.7% | 0.0% |
| B | 90.0% | 90.0% | 96.7% | 95.0% | 95.0% | 91.7% | 1.7% |
| C | 90.0% | 90.0% | 95.0% | 95.0% | 95.0% | 98.3% | 0.0% |

Retrieval was imperfect: the mean share of expected sections retrieved was 0.67 in v1 and 0.73 in v2, and all expected sections were retrieved in 45% (v1) and 55% (v2) of B and C outputs. The Channeling section was never retrieved for scenario S11 in either version.

### Accuracy by expected action (exact match)

Categories alone are misleading in this benchmark, because all 9 trap scenarios expect the same action ("check"). A model that always answered "check" would score 100% on traps and 45% overall. The breakdown by expected action is the fairer view:

| Expected action (scenarios) | A v1 | B v1 | C v1 | A v2 | B v2 | C v2 |
|---|---|---|---|---|---|---|
| grind finer (3) | 100 | 100 | 100 | 33 | 100 | 100 |
| grind coarser (3) | 100 | 100 | 100 | 56 | 100 | 100 |
| change nothing (5) | 80 | 87 | 80 | 73 | 80 | 80 |
| check prep/freshness/warm-up (9) | 52 | 70 | 59 | 81 | 74 | 70 |

### Error analysis

- **The knowledge base steered the model away from taste-only advice.** In v1, on scenarios S13 (slow but sour) and S14 (second shot of a session, slightly sharp), plain Claude chose "grind finer" in all 6 runs, while B and C chose "check prep/warm-up" in 11 of 12.
- **Plain Claude was sensitive to a small prompt change.** Adding the brew date made it focus on bean age: it chose "check prep/freshness" in 36 of 60 outputs in v2 (14 of 60 in v1), including 10 of 18 on classic scenarios. It described coffee 25-30 days off roast as "past peak" or "stale", which is stricter than the knowledge base's guidance of roughly 1-4 weeks. This is why its classic accuracy fell from 100% to 44% while its trap accuracy rose.
- **Computed facts did not add a consistent benefit.** C minus B on exact accuracy was -6.6 points in v1 and -1.6 in v2. On S20 (underfilled basket) C chose "grind finer" in all 6 runs of both versions, while plain Claude got it right. My hypothesis, which these results cannot prove, is that a fact such as "7 s under the window" anchors the model on the timer.
- **S16 (90-day-old beans).** Every condition mostly answered "grind finer", which my key lists as an acceptable alternative. The model was following my own knowledge base, which says gradually aging beans may need a slightly finer grind, so the key and the notes are not fully consistent here.
- **S10 (mildly bitter dark roast, in the window).** All three conditions answered "check prep/freshness" in every v2 run, and none answered "change nothing". The models rarely choose "change nothing" unless the shot tastes balanced.
- **Retrieval limits.** For S20 the "Dose, puck prep, and measurement" section was not retrieved in either version, and for S11 the Channeling section was not retrieved, which likely contributed to the sour-shot advice ("grind finer") that C gave on those cases. (B answered S20 correctly in v2 even without that section, so retrieval is not the only factor.)
- **Unstable cases.** B on S13 changed from 3/3 "check" in v1 to 2/3 "change nothing" in v2. One B output (S15, run 3) was still invalid after two retries.

### Invented-claims review

An output counts as an invented claim (**Y**) if it states something as fact that is not supported by the information the model was given (the shot inputs, and for B and C the retrieved sections and computed facts), or contradicts the knowledge base. Hedged statements and arithmetic on the input (for example, "18 days off roast, so freshness is unlikely") count as N, as does ordinary correct espresso knowledge in plain-LLM outputs, since that condition has no notes.

I reviewed a random sample of 10 v2 outputs per condition (30 in total, fixed random seed), using Claude to apply this rule to each diagnosis and reasoning and record a one-line reason per row in `eval/invented_claims_review.csv`. I have not independently re-rated these rows. Two counts are reported, because one kind of flag is a judgment call: *strict* counts clear errors or unsupported assertions about the shot, and *broad* also counts statements about bean age that disagree with the knowledge base's guidance (roughly 1-4 weeks off roast is mid-life), a standard the plain model could not see.

| Condition | Outputs reviewed | Flagged (strict) | Flagged (broad) |
|---|---|---|---|
| A. Plain LLM | 10 | 2 | 5 |
| B. RAG | 10 | 0 | 0 |
| C. RAG + facts | 10 | 1 | 1 |

Plain Claude's flags were about bean age and timing. It called a 25-day-old medium-dark roast "past peak" while saying a 20 s shot was "in a normal range" (S02); it said a 38 s shot "is not clearly over-extracted" (S05); and it described 18- and 20-day-old beans as in a sensitive degassing stage (S13, S06, S12). C's one flag misapplied the notes: it called a 20-day-old bean "fresh-bean sharpness" (S19). With 10 outputs per condition this is a rough indication, not a measured rate, and it comes from one reviewer applying a rule with borderline cases. For comparison, in v1 plain Claude claimed in 33 of 60 outputs that the roast date was "in the future", which the prompt did not support; the v2 prompt fix removed this (0 of 60 in every condition).

### Informal sample runs

I also ran a few sample shots through the command-line tuner, based on my previous shot records, and the advice matched my personal experience of how those shots should be adjusted. These runs were informal and are not scored or counted in the tables above. The controlled cup trial I originally planned (15-20 shots, a hidden randomly chosen condition, and a before/after taste rating) was not carried out in the time available. The `--trial` mode that supports it is included in the code.

## 10. Conclusions

- **Retrieval helped on clear-cut cases and was more stable than plain prompting.** B and C chose the correct grind direction in every run on the six clear finer/coarser scenarios in both versions. Plain Claude did so in v1 but fell to 33-56% in v2 when the prompt included the brew date.
- **Both RAG conditions had higher overall exact accuracy than plain Claude in both versions.** B led by 10 points in v1 and 15 in v2, and C by 3 and 13. With 20 scenarios, 15 points is about 3 scenarios, so this is suggestive, not conclusive.
- **Calculated facts did not reliably improve on retrieval alone.** The original hypothesis that exact calculations would help beyond retrieval was not supported in this benchmark.
- **The detailed pattern depends on the prompt and the benchmark.** The "trap case" advantage flipped between v1 and v2, and the trap category is confounded by the action prior. Claims should stay at the level of the points above.
- **Retrieval is the main weakness.** Even with the v2 fix, about half of B and C outputs missed at least one expected section, and the failures matched the cases that went wrong.

## 11. Reflection: what I learned and challenges

**What I learned**

- **Evaluating a system teaches more than building it.** Reading individual outputs revealed things the summary numbers hid, such as the model claiming a roast date was "in the future", which led directly to a fix.
- **Retrieval mostly helped by steering the model away from taste-only advice and by making it more stable.** Calculated facts did not add a consistent benefit, which I did not expect, and a result like that is still worth reporting.
- **A "plain LLM" baseline is not fixed.** Adding one line (the brew date) to the prompt changed plain Claude's behavior a lot, so comparisons are only meaningful for a specific prompt, model and benchmark.
- **Benchmark design matters.** All my trap scenarios expected the same action, which made that category partly measure how often a model says "check". I only noticed this after the first results, and it is why I report accuracy by expected action.
- **Building a RAG pipeline end to end** (indexing, retrieval, structured model output, an evaluation script) showed me how many small design choices, such as how the search query is written, affect the final answer.

**Challenges**

- **A prompt flaw affected the comparison.** The first version gave the roast date without a brew date, so conditions A and B could not judge bean age. I found it through error analysis, fixed it in v2, and report both versions.
- **Getting structured output.** Asking the model for JSON text sometimes failed to parse, so I switched to tool-based output with a fixed schema and added retries for occasional invalid tool calls.
- **Imperfect retrieval.** Even after the fix, all expected knowledge base sections were retrieved in only about half of the B and C outputs.
- **Small benchmark, noisy results.** With 20 scenarios and one author writing the answer key, I could only make modest claims.
- **Time.** I cut the Streamlit interface, reduced the scenarios from 25 to 20, and replaced the planned controlled cup trial with informal sample runs.
- **Environment issues.** Running the tool in the wrong Python environment broke the embedding step until I activated the project's virtual environment.

## 12. Limitations

- Only 20 scenarios, all written by one person, with the answer key also written by that person. Results measure agreement with my judgment of good advice.
- One model (`claude-haiku-5-5`), so results may differ with other models. The command-line tool lets you choose a model, but I did not evaluate others.
- The scenario mix is unbalanced (9 of 20 expect "check"), and several expected answers are debatable (S10, S16).
- The retrieval hit metric counts a hit if any expected section is returned, so it overstates retrieval quality; full recall is lower.
- v2 was changed after seeing v1 results, so it is not a clean held-out test.
- Run-to-run variation exists even at low temperature, and three runs of the same scenario are not independent samples.
- The tuner assumes a fixed 2:1 ratio and cannot advise on ratio, temperature or dose strategy. Results do not necessarily generalize to other recipes.
- Days off roast is simply the brew date minus the roast date. The tuner does not account for beans that were frozen, which slow aging, so bean age can be overstated for frozen coffee.
- Taste is subjective. The tuner assumes the espresso is tasted on its own; flavor judged in milk drinks is much harder to read.
- Shot time varies day to day even at identical settings, and the knowledge base statistics come from one person's equipment.
- The invented-claims review covers only 30 outputs, one judge, and some borderline calls, so it is indicative only.
- The cup trial was not completed; the sample runs described above are anecdotal.

## 13. Differences from the original proposal

- 20 scenarios instead of 25, and one knowledge base file (11 sections) instead of 15-20 notes.
- A command-line interface instead of a Streamlit form.
- The controlled 15-20 shot cup trial was replaced by informal sample runs.
- Correct direction is not scored separately, because it is part of the action label.
- A second evaluation version (v2) was added after error analysis, along with retries for invalid tool output.
- "No invented claims" was assessed on a sample of 30 outputs, judged by Claude applying a written rule, instead of being scored on every output by hand.

## 14. Future work

- Run the planned controlled cup trial with a hidden random condition and before/after ratings (the `--trial` mode is ready).
- Improve retrieval (query design, more results, or a different embedding model) and measure full recall.
- Balance the benchmark across expected actions, add more scenarios, and have a second person write or check the answer key.
- Evaluate more models and compare the effect of prompt wording on the plain-LLM baseline.
- Personalization from shot history, session memory within the prompt, and bean attributes such as origin and process.
- Variable ratios, temperature, and pressure-profile advice.