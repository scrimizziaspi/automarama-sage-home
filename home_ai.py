"""Automarama Home AI Starter. Windows x64, Python 3.9 or newer."""
import argparse
import hashlib
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import zipfile

DATA = Path(__file__).resolve().parent / "local-data"
MODEL = "SmolLM2-360M-Instruct-Q4_K_M.gguf"
MODEL_URL = "https://huggingface.co/bartowski/SmolLM2-360M-Instruct-GGUF/resolve/7be6f65f1db715fe5dc5a4634c0d459b4eed42ec/" + MODEL
MODEL_SHA = "2fa3f013dcdd7b99f9b237717fa0b12d75bbb89984cc1274be1471a465bac9c2"
RUNTIME_URL = "https://github.com/ggml-org/llama.cpp/releases/download/b12803/llama-b12803-bin-win-cpu-x64.zip"
RUNTIME_SHA = "c9d69aef51a6a66dd39036c62adfa5f857b4e0181ef3dd29972f6672e99fd63b"


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(url, target, expected):
    if target.is_file() and sha256(target) == expected:
        return
    print("Downloading " + target.name, flush=True)
    with tempfile.TemporaryDirectory(dir=DATA) as temp:
        partial = Path(temp) / "download"
        curl = Path(os.environ["SystemRoot"]) / "System32" / "curl.exe"
        subprocess.run([str(curl), "--disable", "--fail", "--location", "--silent",
                        "--show-error", "--proto", "=https", "--proto-redir", "=https",
                        "--connect-timeout", "30", "--max-time", "900", "--output",
                        str(partial), url], check=True)
        if sha256(partial) != expected:
            raise RuntimeError("Download checksum failed for " + target.name + ". Run setup again.")
        partial.replace(target)


def setup():
    DATA.mkdir(exist_ok=True)
    archive = DATA / "llama-win-cpu.zip"
    download(RUNTIME_URL, archive, RUNTIME_SHA)
    runtime = DATA / "runtime"
    with zipfile.ZipFile(archive) as zip_file:
        for member in zip_file.infolist():
            target = (runtime / member.filename).resolve()
            if not target.is_relative_to(runtime.resolve()):
                raise RuntimeError("Unexpected archive path")
        zip_file.extractall(runtime)
    download(MODEL_URL, DATA / MODEL, MODEL_SHA)
    if not list(runtime.rglob("llama-cli.exe")):
        raise RuntimeError("Expected llama-cli.exe in the runtime archive.")
    print("Setup complete. Disconnect from the internet and try the ask command.")


def run(prompt):
    engines = list((DATA / "runtime").rglob("llama-cli.exe"))
    model = DATA / MODEL
    if len(engines) != 1 or not model.is_file():
        raise RuntimeError("Run the setup command once while connected to the internet.")
    args = [str(engines[0]), "--offline", "-m", str(model), "-c", "2048", "-n", "160", "-ngl", "0", "--temp", "0.3"]
    if prompt is not None:
        args += ["--single-turn", "-p", prompt]
    return subprocess.run(args, check=False).returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("setup", help="Download and verify the runtime and model (about 296 MB).")
    commands.add_parser("chat", help="Start a conversation on this computer. Ctrl+C to exit.")
    commands.add_parser("ask", help="Ask one question and exit.").add_argument("prompt")
    args = parser.parse_args()
    if os.name != "nt" or platform.machine().lower() not in {"amd64", "x86_64"}:
        parser.error("This edition is for Windows x64 on Intel or AMD.")
    if args.command == "setup":
        setup()
        return 0
    return run(getattr(args, "prompt", None))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, subprocess.CalledProcessError, zipfile.BadZipFile) as error:
        sys.exit(str(error))
