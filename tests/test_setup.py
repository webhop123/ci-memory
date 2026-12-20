import hashlib
from io import BytesIO
from unittest.mock import Mock, call

import pytest

from scripts import setup


PINS = {
    "0.5b": (
        "qwen.gguf",
        "ebb2015119c907b064c512bf053e945850b5875f",
        "1d9614638d18024d0fbb36575a15f1302a3adf044df10345688ec4f6e1c4ff32",
    ),
    "1.5b": (
        "qwen-1.5b.gguf",
        "f86cb2c1fa58255f8052cc32aeede1b7482d4361",
        "cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046",
    ),
}


@pytest.mark.parametrize("args,models", [
    ([], ["0.5b"]),
    (["--model", "0.5b"], ["0.5b"]),
    (["--model", "1.5b"], ["1.5b"]),
    (["--model", "both"], ["0.5b", "1.5b"]),
])
def test_model_selection(tmp_path, monkeypatch, args, models):
    root = tmp_path.resolve()
    download, unpack = Mock(), Mock()
    monkeypatch.setattr(setup, "RUNTIME", root)
    monkeypatch.setattr(setup.platform, "system", lambda: "Linux")
    monkeypatch.setattr(setup.platform, "machine", lambda: "x86_64")
    monkeypatch.setattr(setup, "download", download)
    monkeypatch.setattr(setup, "unpack", unpack)
    setup.main(args)

    archive, asset, checksum = setup.ARCHIVES["Linux"]
    expected = [call(root / archive, setup.RELEASE + asset, checksum)]
    for model in models:
        filename, revision, digest = PINS[model]
        url = (f"https://huggingface.co/Qwen/Qwen2.5-Coder-{model.upper()}-Instruct-GGUF/"
               f"resolve/{revision}/qwen2.5-coder-{model}-instruct-q4_k_m.gguf?download=true")
        expected.append(call(root / filename, url, digest))
    assert download.call_args_list == expected
    unpack.assert_called_once_with(root / archive, root / "llama")


def test_checksum_failure_preserves_cached_file(tmp_path, monkeypatch):
    target = tmp_path / "qwen-1.5b.gguf"
    target.write_bytes(b"previous")
    monkeypatch.setattr(setup, "urlopen", Mock(return_value=BytesIO(b"truncated")))
    with pytest.raises(SystemExit, match="SHA-256 mismatch"):
        setup.download(target, "https://example.invalid", hashlib.sha256(b"complete").hexdigest())
    assert target.read_bytes() == b"previous"
    assert list(tmp_path.iterdir()) == [target]
