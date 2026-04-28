# Context Continuity Eval

TutorClaw now includes a repo-native evaluation harness for the three context layers:

- session summary compression
- global profile memory
- notebook history analysis

## Run the built-in demo suite

```bash
python scripts/eval_context_continuity.py
python scripts/eval_context_continuity.py --builtin interview
```

This uses `fixture` mode by default, so it does not require a live LLM provider.

## Run against the live model stack

```bash
python scripts/eval_context_continuity.py --mode live
python scripts/eval_context_continuity.py --builtin interview --mode live --format json
```

`live` mode reuses the current project wiring:

- `ContextBuilder` for conversation-summary compression
- `MemoryService` for profile and summary updates
- `NotebookAnalysisAgent` for notebook-history grounding

Make sure the active LLM configuration is already working before running `live` mode.

## Suite format

The built-in sample suite lives at:

`tutorclaw/evals/suites/context_continuity_demo.yaml`

The interview-grade suite lives at:

`tutorclaw/evals/suites/context_continuity_interview.yaml`

You can copy it and extend:

- `summary_cases`: replay multi-turn sessions and score `context_text` or `summary`
- `memory_cases`: replay user/assistant turns and score `profile`, `summary`, or `memory_context`
- `notebook_cases`: seed notebooks, resolve notebook references, and score both analysis text and selected records

## Suggested project metrics

For reporting long-dialogue continuity, the harness outputs:

- `accuracy`: exact checkpoint pass rate
- `average_score`: partial-credit average across substring expectations
- `H@50`, `H@75`, `H@85`, `H@90`: the last evaluated turn that stayed above the threshold without an earlier checkpoint dropping below it

For this project, `H@85` is a practical headline metric for “how many turns continuity still holds”.

## Interview-Grade Protocol

If you need results that hold up well under technical questioning, use the following protocol instead of quoting a single demo score:

1. Run a fixed suite with distractors and updates.
   Use the built-in `interview` suite or a stricter internal variant. It already covers:
   - long-range summary retention
   - stale-summary removal after a schedule change
   - profile updates that overwrite old preferences
   - filtering transient chatter out of long-term memory
   - notebook retrieval with distractor records
   - multi-record notebook grounding

2. Separate fixture and live evals.
   - `fixture` mode proves the scoring pipeline and dataset are deterministic
   - `live` mode measures the actual LLM-backed system behavior

3. Report more than one metric.
   A solid interview answer should include at least:
   - `accuracy`
   - `average_score`
   - `H@85` for continuity
   - notebook selection `F1`
   - stale-memory failure examples

4. Run ablations.
   Compare:
   - recent-window only
   - summary only
   - summary + profile memory
   - full system with notebook grounding

5. Use repeated live runs.
   For live evaluations, run the same suite at least 3 times and report mean plus spread, because LLM outputs are not perfectly deterministic.

## Recommended Interview Narrative

When describing this work, avoid saying “the system supports N turns” without qualification. A stronger claim is:

- “We measured continuity with fixed checkpoints and report `H@85` rather than claiming an arbitrary max turn count.”
- “We evaluate both retention and correctness under updates, so stale memory counts as a failure.”
- “Notebook analysis is scored not only by answer text but also by record-selection F1, which reduces the chance of hiding retrieval mistakes behind a fluent final answer.”
- “We keep fixture evals for deterministic CI and live evals for the actual model-backed stack.”
