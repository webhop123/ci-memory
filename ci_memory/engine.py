"""Process-per-turn inference. Only reviewed, static case files can reach pytest."""
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
MODEL = "Qwen2.5-Coder-0.5B-Instruct Q4_K_M"
MODEL_HASH = "1d9614638d18024d0fbb36575a15f1302a3adf044df10345688ec4f6e1c4ff32"
RUNTIME = ROOT / ".runtime"
BIN = RUNTIME / "llama" / ("llama-completion.exe" if os.name == "nt" else "llama-completion")
WEIGHTS = RUNTIME / "qwen.gguf"
LARGE_MODEL = "Qwen2.5-Coder-1.5B-Instruct Q4_K_M"
LARGE_HASH = "cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046"
LARGE_WEIGHTS = RUNTIME / "qwen-1.5b.gguf"
MODELS = {"0.5b": (MODEL, MODEL_HASH, WEIGHTS), "1.5b": (LARGE_MODEL, LARGE_HASH, LARGE_WEIGHTS)}


def elapsed(start):
    return round((time.perf_counter() - start) * 1000, 2)


def check_runtime(model="0.5b"):
    _, digest, path = MODELS[model]
    if not BIN.is_file() or not path.is_file():
        raise RuntimeError(f"Run python scripts/setup.py --model {model} to install the pinned runtime")
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != digest:
            raise ValueError("Unexpected model checksum")
    v = subprocess.run([BIN, "--version"], capture_output=True, text=True, check=True)
    if "13368" not in v.stderr + v.stdout:
        raise ValueError("Expected llama.cpp b13368")


def read_case(path):
    spec = json.loads(path.read_text(encoding="utf-8"))
    file = spec["file"]
    if not re.fullmatch(r"[a-z_]+\.py", file):
        raise ValueError("Only local fixture modules allowed")
    test, = path.parent.glob("test_*.py")
    spec.update(source=(path.parent / file).read_text(encoding="utf-8"),
                test_file=test.name, test_source=test.read_text(encoding="utf-8"))
    spec["tests"] = [f.name for f in ast.parse(spec["test_source"]).body
                     if isinstance(f, ast.FunctionDef) and f.name.startswith("test_")]
    for edit in spec["candidates"]:
        if spec["source"].count(edit["old"]) != 1:
            raise ValueError(f"Ambiguous edit in {path}")
    return spec


def execute(case, edit=None, witness=None):
    source = case["source"]
    if edit is not None:
        source = source.replace(edit["old"], edit["new"], 1)
    target = case["test_file"]
    if witness is not None:
        if witness not in case["tests"]:
            raise ValueError("Unknown test")
        target += "::" + witness
    env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP",
                                      "SystemRoot", "COMSPEC", "LANG") if k in os.environ}
    env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONUTF8="1", PYTHONHASHSEED="0",
               PYTHONDONTWRITEBYTECODE="1", COLUMNS="90")
    with tempfile.TemporaryDirectory(prefix="ci-replay-") as folder:
        for name, text in [(case["file"], source), (case["test_file"], case["test_source"])]:
            (Path(folder) / name).write_text(text, encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "--tb=short", "--color=no",
             "--disable-warnings", "-p", "no:cacheprovider", target],
            cwd=folder, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", timeout=20)
    log = result.stdout.strip().replace(folder, "<case>").replace(Path(folder).as_posix(), "<case>")
    log = log.replace(sys.base_prefix, "<python>").replace(str(ROOT), "<repo>")
    log = re.sub(r" in [0-9.]+s\b", "", log)
    log = re.sub(r"0x[0-9a-fA-F]{6,}", "<address>", log)
    # Requesting a node in a module that cannot be imported produces pytest exit 4.
    collection = "ERROR collecting" in log and (
        result.returncode == 2 or (witness and result.returncode == 4 and "no collectors" in log)
    )
    if result.returncode not in (0, 1) and not collection:
        raise RuntimeError("Unexpected pytest result\n" + log)
    return {"passed": result.returncode == 0, "log": log}


def parse_response(log, text, letters):
    # b13368 emits n decoded runs excluding EOS, plus the number of prompt tokens.
    prompt = re.search(r"prompt eval time\s*=.*?/\s*(\d+) tokens", log)
    decoded = re.search(r"common_perf_print:\s+eval time\s*=.*?/\s*(\d+) runs", log)
    choice = text.replace("[end of text]", "").strip()
    if not prompt or not decoded or choice not in tuple(letters) or int(decoded[1]) != 1:
        raise ValueError(f"Unexpected generation {text!r}\n{log[-750:]}")
    if "context shift" in log.lower() or "truncating" in log.lower():
        raise ValueError("Input exceeded the context budget")
    return choice, int(prompt[1]), int(decoded[1])


def format_prompt(agent, instructions, body, options):
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[:len(options)]
    menu = "\n".join(f"{k}. {v}" for k, v in zip(letters, options, strict=True))
    return (f"<|im_start|>system\nYou are the {agent} agent for a Python CI team. "
            f"{instructions} Respond with one letter.<|im_end|>\n"
            f"<|im_start|>user\n{body}\n\n{menu}<|im_end|>\n<|im_start|>assistant\n")


def infer(agent, instructions, body, options, retrieved, model="0.5b"):
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[:len(options)]
    prompt = format_prompt(agent, instructions, body, options)
    result = generate(prompt, letters, model)
    return {"agent": agent, **result, "decision": options[letters.index(result["output"])],
            "retrieved": retrieved}


def generate(prompt, letters, model):
    """Evaluate an exact stored prompt, or one assembled by a worker."""
    start = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="ci-turn-") as folder:
        message = Path(folder) / "input.txt"
        # llama.cpp b13368 removes one final newline from -f input. Preserve ChatML.
        message.write_text(prompt + "\n", encoding="utf-8", newline="\n")
        proc = subprocess.run([
            BIN, "-m", MODELS[model][2], "--offline", "--no-display-prompt", "--no-conversation",
            "--no-warmup", "--temp", "0", "-t", "4", "-tb", "6", "-c", "4096",
            "--seed", "42", "--grammar", f"root ::= [{letters}]", "-n", "4",
            "--perf", "--no-escape", "-f", message,
        ], text=True, encoding="utf-8", capture_output=True, timeout=180)
    if proc.returncode:
        raise RuntimeError(proc.stderr[-500:])
    key, n_in, n_out = parse_response(proc.stderr, proc.stdout, letters)
    return {"prompt": prompt, "prompt_tokens": n_in, "completion_tokens": n_out,
            "latency_ms": elapsed(start), "output": key}
