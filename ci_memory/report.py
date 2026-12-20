"""Validate one benchmark and export a self-contained report."""
import argparse
from collections import Counter
from functools import lru_cache, partial
import json
from pathlib import Path
import subprocess

from .engine import BIN, ROOT, MODELS, WEIGHTS, execute, read_case
from .probes import check_probes


def require(flag, label):
    if not flag:
        raise ValueError(label)


def select_weights(doc):
    for name, sha, weights in MODELS.values():
        if (doc["model"], doc["weights_sha256"]) == (name, sha):
            return weights
    raise ValueError("Unknown model or model checksum")


@lru_cache(maxsize=256)
def recount(text, weights=WEIGHTS):
    binary = BIN.with_name(BIN.name.replace("completion", "tokenize"))
    result = subprocess.run([binary, "-m", weights, "--ids", "--offline", "--stdin", "--no-escape"],
                            input=text.encode(), check=True, capture_output=True, timeout=30)
    return len(json.loads(result.stdout))


def check_result(pair, name, count_tokens=None):
    arm = pair[name]
    attempts, steps = arm["attempts"], arm["steps"]
    require([s["agent"] for s in steps] == ["Triage", "Repair", "Review"], "Missing role")
    require(arm["tokens"] == sum(s["prompt_tokens"] + s["completion_tokens"] for s in steps),
            "Total tokens do not match")
    require(arm["latency_ms"] >= sum(s["latency_ms"] for s in steps) > 0, "Invalid timing")
    require(arm["cost_usd"] == 0, "Unexpected charge")
    for step in steps:
        require(step["prompt_tokens"] > 0 and step["completion_tokens"] == 1, "Invalid usage")
        require(all(hit in step["prompt"] for hit in step["retrieved"]), "Unconsumed memory")
        if count_tokens:
            for key, meter in (("prompt", "prompt_tokens"), ("output", "completion_tokens")):
                require(count_tokens(step[key]) == step[meter], f"Tokenizer mismatch {pair['id']} {key}")
    require(arm["first_choice"] == steps[1]["output"] == attempts[0]["id"], "First choice")
    order = sorted("ABCD", key=lambda x: x != arm["first_choice"])
    require([a["id"] for a in attempts] == order[:len(attempts)], "Changed validation order")
    require(not any(a["passed"] for a in attempts[:-1]) and attempts[-1]["passed"], "CI gate")
    require(arm["selected"] == attempts[-1]["id"] and arm["suite_passed"], "Selected wrong edit")
    require(arm["passed"] == (arm["selected"] == pair["expected"]), "Incorrect quality score")
    require(arm["witness"] == steps[2]["decision"] == pair["tests"][ord(steps[2]["output"]) - 65],
            "Wrong witness")
    witnessed = not arm["witness_before"]["passed"] and arm["witness_after"]["passed"]
    require(arm["witness_passed"] == witnessed, "Incorrect regression score")
    if name == "shared":
        lookups = arm["trace"]["lookups"]
        require([x["kind"] for x in lookups] == ["failure", "failure", "patch"], "Search trace")
        require(all(len(x["hits"]) == 1 for x in lookups), "Retrieval count")
        require([len(s["retrieved"]) for s in steps] == [0, 1, 2], "Wrong shared context")
        require(all(s["message_id"] for s in steps) and arm["trace"]["receipt"], "Missing trace")
    else:
        require(not arm["trace"] and all(not s["retrieved"] for s in steps), "Baseline leakage")
        require(all(pair["original_failure"] in s["prompt"] for s in steps), "Missing red CI log")


def validate(doc, tokens=False, replay=False):
    rows = doc["results"]
    require(len(rows) == len({r["id"] for r in rows}) == doc["task_count"] > 0,
            "Partial run or duplicated case")
    weights = select_weights(doc)
    meter = partial(recount, weights=weights) if tokens else None
    suite = doc.get("suite", "cases")
    require(suite in ("cases", "advanced") and doc["backend"] == "Meko", "Unexpected setup")
    if "probes" in doc:
        check_probes(rows, doc["probes"], recount=meter)
    for i, pair in enumerate(rows):
        label = pair["id"]
        require(label.replace("-", "").isalpha() and label.isascii(), "Unexpected case slug")
        case = read_case(ROOT / suite / label / "case.json")
        require(all(pair[k] == v for k, v in case.items()), f"Fixture drift for {label}")
        require(pair["order"] == (["shared", "baseline"] if i % 2 else ["baseline", "shared"]),
                "Run order mismatch")
        require(pair["baseline"]["steps"][0]["prompt"] == pair["shared"]["steps"][0]["prompt"],
                "Mismatched triage inputs")
        for strategy in ("baseline", "shared"):
            check_result(pair, strategy, meter)
        if replay:
            require(not execute(case)["passed"], f"Expected red CI for {label}")
            for edit in case["candidates"]:
                require(execute(case, edit)["passed"] == (edit["id"] == case["expected"]),
                        f"Unexpected result for {label} {edit['id']}")
            for witness in {pair[s]["witness"] for s in ("baseline", "shared")}:
                patch = next(e for e in case["candidates"] if e["id"] == case["expected"])
                b = execute(case, witness=witness)["passed"]
                a = execute(case, patch, witness)["passed"]
                for s in ("baseline", "shared"):
                    if pair[s]["witness"] == witness:
                        require((b, a) == (pair[s]["witness_before"]["passed"],
                                            pair[s]["witness_after"]["passed"]), "Witness drift")


def aggregate(doc):
    result = {}
    for k in ("baseline", "shared"):
        total = Counter()
        for pair in doc["results"]:
            arm = pair[k]
            total.update(tasks=1, tokens=arm["tokens"], seconds=arm["latency_ms"] / 1000,
                         first=int(arm["first_choice"] == pair["expected"]), green=int(arm["passed"]),
                         witness=int(arm["witness_passed"]), attempts=len(arm["attempts"]),
                         cost=arm["cost_usd"])
            for s in arm["steps"]:
                total[s["agent"]] += s["prompt_tokens"] + s["completion_tokens"]
        result[k] = dict(total)
    return result


def render(doc):
    template = (ROOT / "web/report.html").read_text(encoding="utf-8")
    require(template.count("__CI_MEMORY_JSON__") == 1, "Report template is missing its data slot")
    raw = json.dumps(doc, separators=(",", ":")).replace("<", r"\u003c")
    return template.replace("__CI_MEMORY_JSON__", raw)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("input", type=Path)
    cli.add_argument("--html", type=Path)
    cli.add_argument("--recount", action="store_true", help="Re-tokenize every model input and answer")
    cli.add_argument("--replay", action="store_true", help="Re-run every fixture and witness in pytest")
    args = cli.parse_args()
    doc = json.loads(args.input.read_text(encoding="utf-8"))
    validate(doc, args.recount, args.replay)
    print(json.dumps(aggregate(doc), indent=2))
    if args.html:
        args.html.write_text(render(doc), encoding="utf-8")


if __name__ == "__main__":
    main()
