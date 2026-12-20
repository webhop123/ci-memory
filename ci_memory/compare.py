"""Build a single offline comparison from two paired suites and three Repair replays."""
import argparse
import json
from functools import partial
from pathlib import Path

from .engine import ROOT, MODELS
from .control import verify_control, summarize
from .probes import CANONICAL, ROTATION, check_probes, score
from .report import validate, require, recount, render


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def match(original, replay, size, order, tokens=False):
    model, sha, weights = MODELS[size]
    require(replay["source_run"] == original["run_id"], "Replay uses another source")
    require((replay["model"], replay["weights_sha256"], replay["order"]) == (model, sha, order),
            "Replay has unexpected weights or edit order")
    probes = replay["probes"]
    rows = original["results"]
    check_probes(rows, probes, order, partial(recount, weights=weights) if tokens else None)
    return probes


def stability(rows, canonical, rotated):
    n = len(rows)
    keys = [r["expected"] for r in rows]
    alternate = [p["mapped"] for p in rotated]
    letters = [p["output"] for p in rotated]
    return {
        "tasks": n,
        "original_correct": sum(a == k for a, k in zip(canonical, keys, strict=True)),
        "rotated_correct": sum(a == k for a, k in zip(alternate, keys, strict=True)),
        "same_edit": sum(a == b for a, b in zip(canonical, alternate, strict=True)),
        "correct_both": sum(a == b == k for a, b, k in zip(canonical, alternate, keys, strict=True)),
        "same_letter": sum(a == b for a, b in zip(canonical, letters, strict=True)),
    }


def assemble(folder, tokens=False):
    first, second = (read(folder / filename) for filename in ("paired.json", "advanced.json"))
    require(first.get("suite", "cases") == "cases" and second["suite"] == "advanced",
            "Wrong suite order")
    require(first["weights_sha256"] == MODELS["0.5b"][1] and
            second["weights_sha256"] == MODELS["1.5b"][1], "Unexpected suite model")
    require(first["task_count"] == second["task_count"] == 10, "Expected two complete ten-case suites")
    require(first["meko_pack"] != second["meko_pack"], "Each suite needs a separate datapack")
    validate(first, tokens=tokens)
    validate(second, tokens=tokens)
    control = read(folder / "review-control.json")
    verify_control(second, control, tokens=tokens)
    rows = first["results"]
    probes = {
        "small_rotated": match(first, read(folder / "original-rotated.json"), "0.5b", ROTATION, tokens),
        "large": match(first, read(folder / "large-replay.json"), "1.5b", CANONICAL, tokens),
        "large_rotated": match(first, read(folder / "large-rotated.json"), "1.5b", ROTATION, tokens),
    }
    base = [r["shared"]["first_choice"] for r in rows]
    larger = [p["output"] for p in probes["large"]]
    advanced = [r["shared"]["first_choice"] for r in second["results"]]
    stats = {
        "original_0.5b": stability(rows, base, probes["small_rotated"]),
        "original_1.5b": stability(rows, larger, probes["large_rotated"]),
        "advanced_1.5b": stability(second["results"], advanced, second["probes"]),
        "additional_usage": {k: score(rows, ps) for k, ps in probes.items()},
    }
    stats["additional_usage"]["advanced_rotated"] = score(second["results"], second["probes"])
    stats["review_control"] = summarize(second, control)
    combined = {"original": rows, "original_html": render({**first, "probes": probes["small_rotated"]}),
                "advanced_html": render({**second, "review_control": control["reviews"]}), **probes}
    return combined, stats


def page(data):
    template = (ROOT / "web/compare.html").read_text(encoding="utf-8")
    require(template.count("__CI_COMPARISON_JSON__") == 1, "Invalid comparison template")
    raw = json.dumps(data, separators=(",", ":")).replace("<", r"\u003c")
    return template.replace("__CI_COMPARISON_JSON__", raw)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path, nargs="?", default=ROOT / "results")
    cli.add_argument("--recount", action="store_true", help="Verify counts with each pinned tokenizer")
    cli.add_argument("--html", type=Path)
    args = cli.parse_args()
    data, summary = assemble(args.folder, args.recount)
    print(json.dumps(summary, indent=2))
    if args.html:
        args.html.write_text(page(data), encoding="utf-8")


if __name__ == "__main__":
    main()
