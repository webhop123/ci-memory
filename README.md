# CI Memory

What does it cost to pass the entire CI transcript from one coding agent to the next?

[Explore the live benchmark](https://webhop123.github.io/ci-memory/) · [Watch the 81-second demo](https://webhop123.github.io/ci-memory/advanced-demo.mp4) · [Download the offline comparison](https://raw.githubusercontent.com/webhop123/ci-memory/main/results/index.html)

Select a suite, then a pair of bars to compare the prompts, retrieved memories, candidate changes and pytest logs. The offline comparison works as a single HTML file. Save it and open it in your browser.

Built for [ContextCon, challenge 08](https://www.hackerearth.com/lp/challenges/contextcon). The project measures how much context three agents need to choose and check a repair from a fixed set of edits.

## Advanced results with the 1.5B model

Each of the [ten advanced fixtures](advanced) has a single failing test and two passing alternatives. We ran the entire workflow twice per case. Both sides used the same model, inputs, candidate edits and pytest budget. [Inspect the recorded pairs](results/advanced.json) or open the [advanced report](https://webhop123.github.io/ci-memory/advanced.html).

| Metric | Full history | Meko handoff |
|---|---:|---:|
| Total coding-model tokens | 16,043 | 7,690 |
| Mean tokens per task | 1,604.3 | 769.0 |
| Mean elapsed time per task | 28.62 s | 21.71 s |
| Local inference API fees | $0 | $0 |
| First choice correct | 4/10 | 3/10 |
| Verified after retries | 10/10 | 10/10 |
| Valid regression witnesses | 3/10 | 9/10 |
| Candidate suites run | 24 | 25 |

The Meko workflow consumed **52.1% fewer tokens** and took **24.2% less time** in this run. Both strategies eventually found all ten fixes. Meko needed one more candidate attempt overall. The largest practical difference was in finding a test that actually failed before the patch.

In the webhook example, the original code treats a timestamp of zero as absent. The full-history reviewer chose a parallel-jobs test that had always passed. Meko returned the failing job and the verified change. Its reviewer chose the test that catches the duplicate delivery. Retrieval was insufficient in the queue case. The model received the correct failing node but still chose another test.

### How much did the short summary help?

We replayed just the Review step with a [compact control](results/review-control.json). Each reviewer saw the same patch and issue. The compact control sent all three extracted failure notes with no search. The Meko condition sent one retrieved failure note. Across ten reviews, the compact control used 1,929 tokens and reproduced seven failures. Meko used 1,433 tokens and reproduced nine. The **25.7%** reduction here applies to Review alone. Full-history review used 7,358 tokens. Much of the saving comes from compressing the original logs.

### Does a larger model pick better edits?

On the ten original frozen Repair prompts, the 1.5B model chose three correct edits, up from two with 0.5B. With the alternatives rotated, the scores were four and three. Across both orders, only one case had two correct answers with 1.5B, and none with 0.5B. The advanced suite also had just one robust first choice. With this small sample and strong position effects, we would keep the test gate.

## Original evidence

[Original report](https://webhop123.github.io/ci-memory/report.html) · [Raw pairs](results/paired.json) · [Graph example video](https://webhop123.github.io/ci-memory/demo.mp4)

## First experiment with the 0.5B model

One local run on December 20, 2026 compared ten paired tasks. Each pair used the same failing example, tests and model.

| Metric | Full history | Meko handoff |
|---|---:|---:|
| Total coding-model tokens | 22,992 | 9,841 |
| Mean tokens per task | 2,299.2 | 984.1 |
| Mean elapsed time per task | 17.61 s | 11.11 s |
| Local inference API fees | $0 | $0 |
| First choice correct | 2/10 | 2/10 |
| Verified after retries | 10/10 | 10/10 |
| Regression test reproduced the failure | 9/10 | 9/10 |
| Candidate suites run | 25 | 26 |

**The Meko workflow used 57.2% fewer coding-model tokens.** Input reductions came after triage. Repair went from 6,766 to 2,600 total tokens and review from 10,630 to 1,645. Triage cost exactly 5,596 tokens in each arm. The average elapsed time was 36.9% lower on this workstation.

**The small model picked A far too often.** Full history selected A ten times and Meko eight times. Trying A through D without any model would have reached every expected fix in 25 attempts. The evidence supports a smaller context budget for this workflow. It gives no evidence of better patch selection than fixed order. The high final success rate depends on having a correct candidate and a strong test oracle. Neither first-choice accuracy nor a general ability to write code can be inferred from that final rate.

## Inspect one case

The [graph-extra](cases/graph-extra) fixture recreates the pattern behind a [Tenstorrent GraphSAGE collection fix](https://github.com/tenstorrent/tt-blacksmith/commit/82d5f7545c803128d5489dae4df6a4f9f9390c98). A module imports a graph backend before core tests can run. The fixture simulates PyG absence and availability locally. It does not run the original hardware jobs.

Both repair agents tried edit A first. A fallback silently replaced the missing backend and failed the suite. B failed too. Edit C moved the import inside the export function, so core code could load without PyG and an explicit export still reported the missing dependency. Both reviewers selected the same core test. Pytest could not collect it before the fix and it passed afterward. The full team consumed 2,476 tokens. The Meko team consumed 1,030.

## Fast path

Python 3.11+ is required. The reference environment was Python 3.14.0 on Windows x64 with an Intel Core Ultra 7 155U and Ubuntu 24.04 on WSL 2. These checks require neither a running model nor a Meko service.

~~~powershell
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements.txt
& $py -m pytest -q
& $py -m ci_memory.report results/paired.json --html results/report.html
~~~

On Linux use the interpreter at .venv/bin/python. The [full methodology](METHODS.md) includes the scoring rules, the limits of the comparison and the exact evidence available in each trace.

## Reproduce a live run

The first setup fetches pinned open-source binaries and weights. Allow around 1.5 GB of disk space. The Windows runner uses the default Linux user of the selected WSL distribution. For a different distribution change the name in both commands. No API key, Docker, cloud database or GPU is required.

~~~powershell
& $py scripts/setup.py
$distribution = "Ubuntu-24.04"
wsl.exe --distribution $distribution --exec bash scripts/meko-local.sh start
$token = (wsl.exe --distribution $distribution --exec bash -c 'wslpath -w ~/ci-memory-tools/data/client.token').Trim()
& $py -m ci_memory --token-file $token --case graph-extra --out scratch/graph.json
& $py -m ci_memory --token-file $token --out scratch/full.json
& $py -m ci_memory.report scratch/full.json --html scratch/report.html --recount --replay
& $py -m ci_memory.verify_meko scratch/full.json --token-file $token
wsl.exe --distribution $distribution --exec bash scripts/meko-local.sh stop
~~~

Linux x64 with a recent Ubuntu userland can run both components directly. Windows with WSL is the end-to-end tested configuration.

~~~bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/setup.py
bash scripts/meko-local.sh start
python -m ci_memory --out scratch/full.json
python -m ci_memory.report scratch/full.json --html scratch/report.html --recount --replay
python -m ci_memory.verify_meko scratch/full.json
bash scripts/meko-local.sh stop
~~~

Use a fresh output filename for each run. Each complete pair is saved atomically. The report refuses partial or duplicate runs. The Meko audit requires the original local datapack that produced the named JSON. A fresh installation can audit its own new runs. The archived reference report always works offline.

The setup scripts use [Meko 1.20261215.0](https://github.com/yugabyte/meko/releases/tag/meko-v1.20261215.0), [llama.cpp b13368](https://github.com/ggml-org/llama.cpp/releases/tag/b13368) and [Qwen2.5-Coder-0.5B-Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-Coder-0.5B-Instruct-GGUF). Setup verifies the SHA-256 digest of each download. Keep the token inside the private Meko data directory.

## Reproduce the extended comparison

To rebuild the combined dashboard from the included records, run `python -m ci_memory.compare results --html results/index.html` in the virtual environment. No model or Meko process is needed. The comparison contains both full reports, the changed option orders, all stored prompts and the review-only control.

For new runs, the [1.5B weights](https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF/tree/f86cb2c1fa58255f8052cc32aeede1b7482d4361) add about 1.12 GB. Use the same Windows setup variables as above and a fresh output folder. The model replay commands read the new original run, never its answer key as prompt content. On Linux use the virtual environment's Python interpreter and omit the token-file arguments when using the default path.

~~~powershell
& $py scripts/setup.py --model both
wsl.exe --distribution $distribution --exec bash scripts/meko-local.sh start
$out = "scratch/comparison"
& $py -m ci_memory --token-file $token --out "$out/paired.json"
& $py -m ci_memory --token-file $token --suite advanced --model 1.5b --rotate --out "$out/advanced.json"
& $py -m ci_memory.verify_meko "$out/paired.json" --token-file $token
& $py -m ci_memory.verify_meko "$out/advanced.json" --token-file $token
wsl.exe --distribution $distribution --exec bash scripts/meko-local.sh stop
& $py -m ci_memory.probes "$out/paired.json" --model 0.5b --rotate --out "$out/original-rotated.json"
& $py -m ci_memory.probes "$out/paired.json" --model 1.5b --out "$out/large-replay.json"
& $py -m ci_memory.probes "$out/paired.json" --model 1.5b --rotate --out "$out/large-rotated.json"
& $py -m ci_memory.control "$out/advanced.json" "$out/review-control.json"
& $py -m ci_memory.control "$out/advanced.json" "$out/review-control.json" --verify
& $py -m ci_memory.report "$out/advanced.json" --replay
& $py -m ci_memory.compare $out --recount --html "$out/index.html"
~~~

To rerecord either captioned demo, install Playwright with Chromium and put ffmpeg on PATH. Run `python scripts/demo.py` for the original or `python scripts/demo.py --report results/advanced.html --out results/advanced-demo.mp4` for the advanced recording. Both use the local reference reports.
