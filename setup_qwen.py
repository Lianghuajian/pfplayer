"""Install pinned offline summary assets on Windows. No model choice needed."""
import hashlib
from pathlib import Path
import shutil
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent / "models" / "qwen"
MODEL = "https://huggingface.co/Qwen/Qwen3-8B-GGUF/resolve/main/Qwen3-8B-Q4_K_M.gguf"
RUNTIME = "https://github.com/ggml-org/llama.cpp/releases/download/b13665/llama-b13665-bin-win-vulkan-x64.zip"


def download(name, url, expected):
    path = ROOT / name
    def valid(file):
        if not file.exists():
            return False
        with file.open("rb") as data:
            return hashlib.file_digest(data, "sha256").hexdigest() == expected
    if valid(path):
        return path
    temp = path.with_suffix(".part")
    if not valid(temp):
        with urllib.request.urlopen(url, timeout=180) as response, temp.open("wb") as out:
            shutil.copyfileobj(response, out, 1024*1024)
        if not valid(temp):
            raise ValueError("Checksum mismatch: " + name)
    temp.replace(path)
    return path


def install():
    ROOT.mkdir(parents=True, exist_ok=True)
    download("qwen.gguf", MODEL, "d98cdcbd03e17ce47681435b5150e34c1417f50b5c0019dd560e4882c5745785")
    runtime = download("runtime.zip", RUNTIME, "c34fe372c6ff1917e379fdc6a6a1577e1fd833064efb4731f43ce807aa79ebd0")
    with zipfile.ZipFile(runtime) as archive:
        archive.extractall(ROOT / "runtime")


def install_translation():
    ROOT.mkdir(parents=True, exist_ok=True)
    download("hymt.gguf",
             "https://huggingface.co/tencent/HY-MT1.5-7B-GGUF/resolve/main/HY-MT1.5-7B-Q4_K_M.gguf",
             "fc87637e4dd29547811a28170770c2ac17725fb7690b7c4aafa4f463c3e77568")


if __name__ == "__main__":
    install()
