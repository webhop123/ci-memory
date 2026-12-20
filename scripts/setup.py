"""Install the pinned CPU runtime and selected models. No downloaded code is executed."""

import argparse
import hashlib
import platform
import re
import tarfile
import zipfile
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

RUNTIME = Path(__file__).resolve().parents[1] / ".runtime"
MODEL_URL = (
    "https://huggingface.co/Qwen/Qwen2.5-Coder-0.5B-Instruct-GGUF/resolve/"
    "ebb2015119c907b064c512bf053e945850b5875f/"
    "qwen2.5-coder-0.5b-instruct-q4_k_m.gguf?download=true"
)
MODEL_SHA256 = "1d9614638d18024d0fbb36575a15f1302a3adf044df10345688ec4f6e1c4ff32"
MODELS = {
    "0.5b": ("qwen.gguf", MODEL_URL, MODEL_SHA256),
    "1.5b": (
        "qwen-1.5b.gguf",
        "https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF/resolve/"
        "f86cb2c1fa58255f8052cc32aeede1b7482d4361/"
        "qwen2.5-coder-1.5b-instruct-q4_k_m.gguf?download=true",
        "cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046",
    ),
}
RELEASE = "https://github.com/ggml-org/llama.cpp/releases/download/b13368/"
ARCHIVES = {
    "Windows": (
        "llama.zip",
        "llama-b13368-bin-win-cpu-x64.zip",
        "6ddc1b22f4d41c191097cb1474e6ccc64d76f006c2b178cb04c61e64cddc103f",
    ),
    "Linux": (
        "llama.tar.gz",
        "llama-b13368-bin-ubuntu-x64.tar.gz",
        "20bc773e5520fd593df1cd7f51d9845f4b7e565296fbda940db739727358ba83",
    ),
}


@contextmanager
def staged(path):
    """Publish each file only after a complete, successful write."""
    with TemporaryDirectory(dir=path.parent) as temp:
        candidate = Path(temp) / path.name
        yield candidate
        candidate.replace(path)


def download(path, url, expected):
    if path.is_file() and not path.is_symlink():
        with path.open("rb") as cached:
            if hashlib.file_digest(cached, "sha256").hexdigest() == expected:
                print(f"Verified {path.name}")
                return

    print(f"Downloading {url}", flush=True)
    digest = hashlib.sha256()
    with staged(path) as candidate:
        with urlopen(url, timeout=90) as source, candidate.open("wb") as output:
            while chunk := source.read(1024 * 1024):
                digest.update(chunk)
                output.write(chunk)
        if digest.hexdigest() != expected:
            raise SystemExit(f"SHA-256 mismatch for {path.name}. Download discarded.")
    print(f"Verified {path.name}")


def install_file(folder, name, data, executable=False):
    # Both pinned releases have a flat set of binaries and libraries.
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*", name):
        raise SystemExit(f"Unexpected archive entry {name!r}")
    target = folder / name
    if target.is_file() and not target.is_symlink() and target.read_bytes() == data:
        if not executable or target.stat().st_mode & 0o100:
            return
    with staged(target) as candidate:
        candidate.write_bytes(data)
        if executable:
            candidate.chmod(0o755)


def unpack(archive, folder):
    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as bundle:
            for name in bundle.namelist():
                install_file(folder, name, bundle.read(name))
    else:
        with tarfile.open(archive, "r:gz") as bundle:
            for member in bundle.getmembers():
                if member.isdir():
                    continue
                if not (member.isfile() or member.issym()):
                    raise SystemExit(f"Unexpected archive entry {member.name!r}")
                name = member.name.removeprefix("llama-b13368/")
                # Resolve library aliases inside the archive, never on the host.
                with bundle.extractfile(member) as source:
                    install_file(folder, name, source.read(), member.mode & 0o111)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=(*MODELS, "both"), default="0.5b",
                        help="Qwen2.5-Coder weights to install (default: 0.5b)")
    args = parser.parse_args(argv)
    system = platform.system()
    if system not in ARCHIVES or platform.machine().lower() not in {"x86_64", "amd64"}:
        raise SystemExit("This installer supports Windows x64 and Linux x64.")

    folder = RUNTIME / "llama"
    if folder.resolve() != folder:
        raise SystemExit(f"Refusing to install through a directory link at {folder}")
    folder.mkdir(parents=True, exist_ok=True)
    local_name, asset, checksum = ARCHIVES[system]
    archive = RUNTIME / local_name
    download(archive, RELEASE + asset, checksum)
    unpack(archive, folder)
    selected = MODELS if args.model == "both" else (args.model,)
    for model in selected:
        filename, url, digest = MODELS[model]
        download(RUNTIME / filename, url, digest)
    print(f"Ready in {RUNTIME}")


if __name__ == "__main__":
    main()
