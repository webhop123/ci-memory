"""Counterfactual tests of Repair on frozen, pre-verification inputs."""
import argparse
import json
from pathlib import Path

from .engine import MODELS, check_runtime, generate

CANONICAL = "ABCD"
ROTATION = "BCDA"


def question(row, order):
    """Change just the four displayed alternatives. Keep the same issue and memory."""
    if order not in (CANONICAL, ROTATION):
        raise ValueError("Unexpected repair menu")
    prompt = row["shared"]["steps"][1]["prompt"]
    edits = {e["id"]: f"Replace {e['old']!r} with {e['new']!r}" for e in row["candidates"]}

    def menu(ids):
        return "\n".join(f"{slot}. {edits[edit]}" for slot, edit in zip(CANONICAL, ids, strict=True))

    original = menu(CANONICAL)
    if prompt.count(original) != 1:
        raise ValueError("Stored model input does not have a unique canonical edit menu")
    return prompt.replace(original, menu(order))


def measure(row, order, model):
    decision = generate(question(row, order), CANONICAL, model)
    mapped = order[CANONICAL.index(decision["output"])]
    return {"id": row["id"], "order": order, "mapped": mapped, **decision}


def check_probes(rows, probes, order=ROTATION, recount=None):
    for row, p in zip(rows, probes, strict=True):
        if (row["id"] != p["id"] or p["order"] != order
                or p["prompt"] != question(row, order)
                or p["output"] not in tuple(CANONICAL)
                or p["mapped"] != order[CANONICAL.index(p["output"])]
                or p["prompt_tokens"] <= 0 or p["completion_tokens"] != 1 or p["latency_ms"] <= 0):
            raise ValueError("Invalid isolated choice probe")
        if recount and (recount(p["prompt"]) != p["prompt_tokens"] or recount(p["output"]) != 1):
            raise ValueError("Probe token count mismatch")


def score(rows, probes):
    return {
        "n": len(rows),
        "first": sum(p["mapped"] == row["expected"] for row, p in zip(rows, probes, strict=True)),
        "tokens": sum(p["prompt_tokens"] + p["completion_tokens"] for p in probes),
        "seconds": round(sum(p["latency_ms"] for p in probes) / 1000, 3),
        "choices": "".join(p["output"] for p in probes),
    }


def save(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    temp = path.with_suffix(".partial")
    temp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("document", type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--model", choices=MODELS, required=True)
    ap.add_argument("--rotate", action="store_true", help="Rotate BCDA. Default is the exact stored inputs.")
    args = ap.parse_args()
    if args.out.exists():
        ap.error("Choose a fresh output path")
    data = json.loads(args.document.read_text(encoding="utf-8"))
    rows = data["results"]
    if len(rows) != data["task_count"] or not rows:
        ap.error("Expected a complete run")
    order = ROTATION if args.rotate else CANONICAL
    check_runtime(args.model)
    record = {"source_run": data["run_id"], "model": MODELS[args.model][0],
              "weights_sha256": MODELS[args.model][1], "order": order, "probes": []}
    for row in rows:
        result = measure(row, order, args.model)
        print(row["id"], result["output"], result["mapped"], result["latency_ms"], flush=True)
        record["probes"].append(result)
        save(args.out.with_suffix(".progress"), record)
    check_probes(rows, record["probes"], order)
    print(score(rows, record["probes"]))
    args.out.with_suffix(".progress").replace(args.out)


if __name__ == "__main__":
    main()
