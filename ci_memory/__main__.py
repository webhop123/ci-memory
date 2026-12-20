"""Execute complete paired runs. Write an atomic checkpoint after each completed pair."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import platform
import pytest
from .engine import ROOT, MODELS, check_runtime, execute, read_case
from .meko import Meko
from .pipeline import run
from .probes import ROTATION, measure, save


def compare(case, index, db, model):
    key = case.pop("expected")
    original = execute(case)
    if original["passed"]:
        raise ValueError("Expected a reproducible red CI run")
    order = ["baseline", "shared"]
    if index % 2:
        order.reverse()
    paired = {}
    for name in order:
        print(f"  {name}", flush=True)
        result = run(case, original["log"], db if name == "shared" else None, model)
        result["passed"] = result["suite_passed"] and result["selected"] == key
        paired[name] = result
        print(f"  {result['tokens']} tokens, {result['latency_ms']} ms, "
              f"first {result['first_choice']}, selected {result['selected']}, "
              f"witness {result['witness_passed']}", flush=True)
    return {**case, "expected": key, "original_failure": original["log"], "order": order, **paired}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--token-file", type=Path, default=Path.home() / "ci-memory-tools/data/client.token")
    parser.add_argument("--port", type=int, default=17990)
    parser.add_argument("--model", choices=MODELS, default="0.5b")
    parser.add_argument("--suite", choices=("cases", "advanced"), default="cases")
    parser.add_argument("--rotate", action="store_true", help="Re-run Meko Repair with BCDA after both arms")
    parser.add_argument("--case", action="append", help="Select by slug. Defaults to all ten.")
    parser.add_argument("--out", type=Path, default=ROOT / "scratch/run.json")
    args = parser.parse_args()
    paths = sorted((ROOT / args.suite).glob("*/case.json"))
    if args.case:
        paths = [p for p in paths if p.parent.name in args.case]
        if len(paths) != len(args.case):
            parser.error("Unknown or duplicate case")
    if args.out.exists():
        parser.error("Output exists. Choose another --out path.")
    if not paths:
        parser.error("No fixtures found")
    check_runtime(args.model)
    model, digest, _ = MODELS[args.model]
    db = Meko(args.token_file, args.port)
    doc = {"model": model, "weights_sha256": digest, "runtime": "llama.cpp b13368",
           "suite": args.suite,
           "python": platform.python_version(), "platform": platform.system(), "pytest": pytest.__version__,
           "backend": "Meko", "meko_pack": db.pack, "run_id": db.run_id,
           "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "task_count": len(paths), "results": []}
    if args.rotate:
        doc["probes"] = []
    for i, path in enumerate(paths):
        print(f"{i+1}/{len(paths)} {path.parent.name}", flush=True)
        pair = compare(read_case(path), i, db, args.model)
        doc["results"].append(pair)
        if args.rotate:
            doc["probes"].append(measure(pair, ROTATION, args.model))
        save(args.out, doc)
    print(f"Saved {args.out}")


if __name__ == "__main__":
    main()
