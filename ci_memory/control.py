"""One-stage ablation. Replay Review with the same evidence extractor and no search."""
import argparse
import json
from pathlib import Path

from .engine import ROOT, MODELS, check_runtime, execute, format_prompt, infer, read_case
from .pipeline import REVIEW_TASK, evidence, patch_summary
from .probes import save
from .report import recount, require, select_weights, validate


def inputs(row):
    arm = row["shared"]
    chosen = next(c for c in row["candidates"] if c["id"] == arm["selected"])
    subject = row["id"] + " | " + row["issue"]
    cards = evidence(row, row["original_failure"], arm["steps"][0]["decision"])
    patch = patch_summary(row, chosen, arm["attempts"][-1]["log"])
    review = arm["steps"][2]
    hit, selected = review["retrieved"]
    require(hit in cards and selected == patch, "Review evidence does not match the extractor")
    original = format_prompt("Review", REVIEW_TASK, "\n".join([subject, hit, patch]), row["tests"])
    require(review["prompt"] == original, "Original Review prompt drift")
    return "\n".join([subject, *cards, patch]), chosen


def outcomes(case, edit, test):
    before = execute(case, witness=test)
    after = execute(case, edit, witness=test)
    return {"before": before, "after": after, "witness_passed": not before["passed"] and after["passed"]}


def verify_control(doc, control, tokens=False, replay=False):
    require(control["source_run"] == doc["run_id"] and control["model"] == doc["model"]
            and control["weights_sha256"] == doc["weights_sha256"], "Control mismatch")
    weights = select_weights(doc)
    for row, step in zip(doc["results"], control["reviews"], strict=True):
        body, edit = inputs(row)
        prompt = format_prompt("Review", REVIEW_TASK, body, row["tests"])
        require(step["id"] == row["id"] and step["agent"] == "Review" and step["prompt"] == prompt
                and step["retrieved"] == [] and step["completion_tokens"] == 1
                and step["prompt_tokens"] > 0 and step["latency_ms"] > 0, "Control prompt mismatch")
        letter = step["output"]
        require(len(letter) == 1 and 0 <= ord(letter) - 65 < len(row["tests"])
                and step["decision"] == row["tests"][ord(letter) - 65], "Control output mismatch")
        expected = not step["before"]["passed"] and step["after"]["passed"]
        require(expected == step["witness_passed"], "Control score mismatch")
        if tokens:
            require(recount(prompt, weights) == step["prompt_tokens"] and recount(letter, weights) == 1,
                    "Control tokenizer mismatch")
        if replay:
            case = read_case(ROOT / doc.get("suite", "cases") / row["id"] / "case.json")
            actual = outcomes(case, edit, step["decision"])
            require(all(actual[k]["passed"] == step[k]["passed"] for k in ("before", "after")),
                    "Control replay mismatch")


def summarize(doc, control):
    result = {}
    for key in ("baseline", "compact", "shared"):
        if key == "compact":
            reviews = control["reviews"]
            steps = reviews
        else:
            reviews = [row[key] for row in doc["results"]]
            steps = [arm["steps"][2] for arm in reviews]
        result[key] = {"tokens": sum(s["prompt_tokens"] + s["completion_tokens"] for s in steps),
                       "witness": sum(r["witness_passed"] for r in reviews)}
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", type=Path)
    ap.add_argument("control", type=Path)
    ap.add_argument("--verify", action="store_true", help="Audit existing control and replay witnesses")
    args = ap.parse_args()
    doc = json.loads(args.input.read_text(encoding="utf-8"))
    validate(doc)
    if args.verify:
        data = json.loads(args.control.read_text(encoding="utf-8"))
        verify_control(doc, data, tokens=True, replay=True)
    else:
        if args.control.exists():
            ap.error("Use --verify or choose a fresh output path")
        model = next(k for k, spec in MODELS.items() if spec[1] == doc["weights_sha256"])
        check_runtime(model)
        data = {"source_run": doc["run_id"], "model": doc["model"],
                "weights_sha256": doc["weights_sha256"], "reviews": []}
        for row in doc["results"]:
            body, chosen = inputs(row)
            step = infer("Review", REVIEW_TASK, body, row["tests"], [], model)
            outcome = outcomes(row, chosen, step["decision"])
            data["reviews"].append({"id": row["id"], **step, **outcome})
            print(row["id"], step["output"], outcome["witness_passed"], flush=True)
            save(args.control.with_suffix(".progress"), data)
        verify_control(doc, data)
        args.control.with_suffix(".progress").replace(args.control)
    print(json.dumps(summarize(doc, data)))


if __name__ == "__main__":
    main()
