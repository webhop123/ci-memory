# Methods and evidence

## Original suite

Ten synthetic Python failures model common CI issues. The graph case is a small reconstruction of an optional import failure. The other cases cover paths, batching, option parsing, mutable defaults, escaping, version comparison, calendar boundaries, retry limits and query parameters. Each ships a short developer request, one implementation, pytest checks and four curated edits. A known good edit exists in every set. There are two A answers, three B, three C and two D.

The runner removes the answer key before either arm starts. It reproduces the original failure once and passes exactly that captured input to both arms. Each pytest invocation uses a fresh temporary folder containing only the target module and tests. Child environments omit credentials and disable pytest plugin autoload. This process isolation is intended for the reviewed fixtures in this repository. It cannot sandbox untrusted Python code. The model can choose a letter only. No generated program is executed.

## Three roles

1. **Triage** sees the issue, source, tests and original pytest log. It picks a failure class. A small deterministic extractor can turn that classification and the log into three memory records covering the first error, failing test nodes and a code clue.
2. **Repair** ranks one of four trusted edits first. CI runs that edit and then any remaining edits in alphabetical order until a suite passes. Each candidate starts from the original source. The maximum is four suite runs. The repair trace contains the full candidate menu and every attempted outcome.
3. **Review** selects a named regression test. CI replays it on the original and on the passing edit. A collection failure before repair counts as a blocked test. The review score is reported independently of the full-suite outcome.

The three workers use the same quantized model in separate local processes, with their own prompts and tools. The first arm passes the full issue and CI transcript downstream, appending the triage decision, patch choices and trial logs as they become available. The second stores triage evidence in Meko. Repair gets the issue, module, one retrieved clue and the same four edits. It stores the verified change and test summary. Review gets the issue, a failure record and the repair record. Both reviewers see the same test names.

## What Meko does

The runner creates a new local datapack per invocation. Every agent owns a separate conversation per case. The MCP calls are implemented in [meko.py](ci_memory/meko.py).

- **conversation_create** and **conversation_add_message** persist the inputs, decisions and measured usage for the three workers.
- **memory_add** writes three failure records and one accepted patch per case. **memory_search** ranks the failure records using the query from the requesting agent. A case ID and evidence type restrict all searches. A single patch is available for each case. There is no sharing across the two arms or across different cases.
- A missing hit, unrelated ID, wrong metadata or same-agent record aborts the comparison. There is no fallback to full history.
- **artifact_put** saves a small JSON receipt with the first choice, selected patch, tokens, fee and regression outcome. The verifier reads back stored messages, retrieved memories and receipt bytes. Lookup scores and API timings are observational data.

The pinned self-hosted MCP tool list did not expose track_token_usage. Each conversation turn therefore stores the actual llama.cpp counters as metadata. No estimated savings field from Meko is used. There is no claim of a hosted token dashboard, knowledge-base ingestion or cross-task learning in this run.

## Measurement

One full run used ten distinct cases, each once per arm, in alphabetical order. The starting arm alternates by case. The seed is 42 and temperature is zero. The model has a 4,096-token context, four generation threads and six batch threads. It emits a single constrained letter per call, for a total of 60 model calls. Quantized CPU inference can vary across platforms.

The total per turn is the llama.cpp prompt evaluation count plus one decoded answer token. The meter excludes the end-of-sequence marker, embedding work, MCP transport and pytest output outside model prompts. The report can re-tokenize every exact input and output with llama-tokenize. Literal Python backslashes are preserved. The runner compensates for the single trailing newline removed by the llama.cpp file reader. An earlier incomplete setup run exposed that behavior and was excluded before the complete benchmark.

The saving is one minus the ratio of aggregate token counts. Each elapsed time starts at the beginning of the arm and includes process startup, model loading, inference, retrieval, trace logging, candidate tests and both review executions. Initial service startup, per-run datapack creation, shared red-log capture and post-run audits are excluded. Measurements come from a shared workstation with background workloads. They are descriptive. One pair per case gives no stable latency distribution. The two zero-dollar values cover inference API fees only. Neither electricity nor hardware costs are priced.

## Interpreting quality

- First choice requires exact agreement with the answer key before retries.
- Verified repair requires both a passing full suite and agreement with the key.
- A successful regression witness fails or blocks collection before the fix and passes after the fix. The cache-toggle witness failed this criterion in both arms.
- A complete replay checks the original and every possible edit, then independently repeats the unique selected witnesses on both versions. The dashboard compares observed attempts with the number a fixed A-to-D search would need.

The baseline measures the cost of forwarding a transcript. The comparison bundles evidence extraction, case filtering and Meko retrieval. It cannot establish an advantage over a hand-written concise summary. Most of the observed improvement is in the review prompt. The model strongly favored the first menu position and frequently misclassified the initial failure.

## Follow-up experiments

**Model change on fixed inputs.** We replayed the exact ten Meko Repair prompts from the original run through Qwen2.5-Coder-1.5B-Instruct Q4_K_M. The four alternatives, issue, code, retrieved clue, generation settings and answer mapping are fixed. We kept the original 0.5B output as the reference. This isolates a model change at one decision, with no new repair tools or downstream retries. The replay is offline and uses the saved context. It cannot tell us how a different triage model would have affected retrieval.

**Order sensitivity.** On the original inputs, both models also saw the menu in the order B, C, D, A. A returned A now represents the original edit B. Each question is checked against the stored prompt and exactly one substitution of the alternative list is allowed. Each edit changes position. A repeated letter is therefore evidence of a changed choice for that item. One cyclic rotation cannot establish invariance over all 24 permutations. Replays are linked to a source run ID and excluded from the paired totals.

**Advanced suite.** The second ten-case suite uses the 1.5B model in all three roles and both study arms. Each original fails one of three named tests and passes the other two. The failing test appears first three times, second four times and third three times. A reviewer always selecting the first test would score 3/10 here. Several original tasks had multiple valid witnesses. The two suites therefore differ in difficulty as well as model size. We compare full history and Meko within each suite. We do not treat the difference between suite totals as a model effect.

These cases cover replayed events, cursor ties, nested intervals, comment parsing, job leases, Unicode equivalence, signed offsets, workflow dependencies, records spanning byte chunks and one-shot iterators. Across the two menus each answer position is correct five times. Final fixture wording clarifies the unquoted comment rule and checks Unicode equivalence after case folding. Both adjustments preceded the first paired run of the corresponding case. Within each pair the two arms share the identical fixture and red log. The rotated Repair probe runs after both arms, with no writes to Meko or feedback into either arm.

**Compact review control.** This is an additional diagnostic introduced during the advanced run. It replays the reviewer after the paired benchmark, holding the Meko-side triage decision, extracted notes, verified patch, test list, model, system instruction and generation settings fixed. The reviewer receives all three extracted failure notes in a fixed order instead of the single retrieved note. This condition uses no search. The control reconstructs the stored prompt from evidence before changing the notes. Each chosen witness is tested on both versions. The compact versus retrieved difference measures the effect of keeping just one ranked note under this extractor. It does not isolate embedding quality from the size of the handoff or demonstrate an advantage over the best deterministic filter. Full-history review is an additional reference because its repair history may differ.

The advanced study adds 60 paired agent calls, 10 rotated repair calls and 10 compact review calls. The original model comparison adds 30 calls, including 10 rotated-menu replays per model and 10 unmodified replays on 1.5B. Together with the original 60 calls there are 170 recorded model decisions. Only the 120 decisions inside complete paired runs enter headline task totals. The extra 50 are local diagnostics with separate usage. All per-task timing comparisons include process loading and pytest work. Auxiliary replays and audits can overlap and their timing is unsuitable for model speed comparisons.
