# Espresso Tuner: A Grounded Grind-Adjustment Assistant for Dialing In Espresso

**Author:** Richard Chen
**Status:** Project proposal (Submission 1). Results and conclusions will be added to the final submission.

---

## 1. Project Description

Dialing in espresso means adjusting variables (mostly grind size) until a shot tastes balanced. Beginners often chase the wrong variable: they grind finer when the real problem is a cold machine, stale beans, or channeling. General-purpose chatbots can give grind advice, but their answers are not grounded in a checkable source and can be confidently wrong.

**Espresso Tuner** is a RAG-based assistant. The user enters the details of a shot they just pulled (coffee, roast level, roast date, dose, time to reach a 2:1 output-to-input yield, taste, notes). The assistant retrieves relevant passages from a small knowledge base of dial-in principles, combines them with values calculated in Python (flow rate, days off roast, warm-up flag), and recommends a single adjustment with reasoning and the knowledge base sections it used.

To keep the problem well-defined, the tuner is limited to a fixed **2:1 output-to-input recipe** (for example, 17 g in, 34 g out). Yield is held constant, so shot time is the main measurement and grind is the main variable being adjusted.

The project is also an experiment: does retrieval, and then calculated facts, make the advice better than a plain LLM?

## 2. Why This Project

I am interested in espresso and have been dialing in shots at home for two years. Dial-in is a good fit for an AI project because it has measurable inputs (dose, time, yield), observable outcomes (taste), and a real risk of plausible-sounding but wrong advice. That makes it possible to evaluate the system instead of just demoing it.

## 3. Objectives and Goals

1. Build a working end-to-end tuner: validated form input, retrieval, LLM recommendation, cited output.
2. Write a single knowledge base file of about 10 short sections covering extraction, sour and bitter shots, channeling, the 2:1 recipe, freshness, and machine warm-up.
3. Compare three conditions on the same test cases:
   - **A. Plain LLM:** shot data only.
   - **B. RAG:** shot data + retrieved knowledge base passages.
   - **C. RAG + computed facts:** B + flow rate, days off roast, and a warm-up flag calculated in Python.
4. Evaluate with a 25-scenario benchmark and a real-world trial (Section 6).
5. Document the method, results, and limitations honestly, including where the system fails.

## 4. Planned Approach and Technologies

| Component | Plan |
|---|---|
| Language | Python |
| LLM | Claude via the Anthropic API |
| Retrieval | ChromaDB (local vector store) with its default embedding model |
| Knowledge base | One Markdown file (`knowledge_base.md`) with one `##` section per topic; each section is a retrieval chunk and its heading is used as the citation |
| Computed facts | Plain Python (pandas/standard library) |
| Front end | Streamlit form (built last; a command-line version is the fallback) |
| Evaluation | Script that runs every scenario under every condition and saves outputs to CSV |

**Pipeline**

1. The form collects and validates inputs (dropdowns and numeric ranges, free-text notes capped in length).
2. `compute_facts()` calculates flow rate (yield ÷ time), days off roast, and whether it is an early-session shot.
3. `retrieve()` queries ChromaDB for the 3-4 most relevant knowledge base sections.
4. `build_prompt()` assembles a fixed template. Conditions A, B, and C differ only in which blocks are included.
5. The LLM returns structured output: diagnosis, recommended action, reasoning, and the knowledge base sections used.

**Scope decisions**

- All shots use a fixed 2:1 output-to-input ratio. The assistant does not recommend ratio changes.
- The recommended action is limited to a small set: grind finer, grind coarser, change nothing, or check prep/freshness/warm-up. This keeps scoring objective.
- The assistant does not use a personal shot history and does not look up bean attributes such as origin or process. These are listed under Future Work to keep the project finishable.
- Inputs are validated in code. The LLM never talks to the user directly, and shot notes are treated as data, not instructions.

## 5. Expected Outcomes

- A working Streamlit (or command-line) tuner, runnable with a few commands.
- A knowledge base file of about 10 sections.
- A benchmark of 25 scenarios with expected answers, and results for all three conditions.
- A real-world trial of 15-20 shots (Section 6).
- A write-up with a results table, error analysis, and limitations.

My hypothesis is that retrieval will improve the trap cases (see below), and calculated facts will help most where arithmetic matters, such as flow rate, days off roast, and warm-up timing. The results may show smaller differences than expected, and I will report that if so.

## 6. Evaluation Plan

**Scenario benchmark (25 cases).** I will write scenarios from my own dial-in experience, each with an expected action category. They will include:

- Classic cases: fast and sour, slow and bitter, balanced.
- Trap cases where the obvious answer is wrong: a fast, sour shot caused by dose or puck prep (such as an underfilled basket) rather than grind size; a shot on beans only a few days off roast; a "bitter" shot that is really channeling; the first shot of the day on a cold machine.
- Cases where the correct answer is "change nothing."

Scoring rubric per output: (1) correct action category, (2) correct direction, (3) cites a relevant knowledge base section, (4) no invented claims. I will also check retrieval separately, i.e., whether the right sections were returned.

**Real-world trial (15-20 shots).** Every shot is stopped at 2x the dose by weight (a 2:1 output-to-input ratio) and the time is recorded. For each trial I will:

1. Log taste tag (sour / balanced / bitter) and a 1-5 score *before* seeing any advice.
2. Run the tuner and follow one condition's advice exactly, chosen at random.
3. Pull the next shot and rate it the same way.
4. Record the outcome: improved, same, or worse.

Rating scale: 5 = would serve to a friend, 3 = drinkable, 1 = drain shot.

## 7. Initial Work (Proposal Stage)

- GitHub repository created with this README and `.gitignore` (API key excluded)
- Project structure created (`knowledge_base.md`, `src/`, `eval/`)
- 3-4 starter knowledge base sections written (sour, bitter, channeling, warm-up drift)

## 8. Known Limitations

- All tests use a fixed 2:1 output-to-input ratio because I am testing shots individually. Results may not generalize to other ratios or recipes, and problems caused by ratio are out of scope.
- Taste is subjective and rated by one person, unblinded to the coffee.
- The real-world trial is small (15-20 shots), so it is illustrative, not conclusive.
- Shot time varies day to day even with identical settings, so a single result can be noise.
- Benchmark scenarios and expected answers are written by me, so results reflect my judgment of good advice.
- The assistant assumes a typical home espresso setup and cannot know my grinder's exact step size.

## 9. Future Work

- Personal shot-history retrieval (I have about two years of logs that could be used).
- Bean attributes (origin, process, roast level) to generalize to coffees with little history.
- Variable ratios (for example 1:1.5 to 1:3) and ratio-adjustment advice.
- Temperature and pressure-profile advice.

## 10. Use of AI

I am using Claude to help plan the project and draft code. I review, run, and test all code, and I verify knowledge base content against my own experience.

## 11. How to Run

*To be completed with the final submission (install dependencies, set `ANTHROPIC_API_KEY`, build the index, run the app and evaluation).*

## 12. Results and Conclusions

*To be completed with the final submission.*
