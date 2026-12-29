"""Run once online. Inference never calls this script."""
from pathlib import Path
import hashlib
import json
import urllib.request
import shutil
import sys

root = Path(__file__).resolve().parent / "models"
for folder, repo, files in [
    ("zh", "csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17", ["tokens.txt","model.int8.onnx"]),
    ("asr", "Systran/faster-whisper-base", ["config.json","tokenizer.json","vocabulary.txt","model.bin"]),
    ("mt", "JustFrederik/nllb-200-distilled-600M-ct2-int8",
     ["config.json","sentencepiece.bpe.model","shared_vocabulary.txt","model.bin"])
]:
    dest = root / folder
    dest.mkdir(exist_ok=True, parents=True)
    with urllib.request.urlopen(f"https://huggingface.co/api/models/{repo}?blobs=true",timeout=30) as response:
        meta = json.load(response)
    for name in files:
        path = dest / name
        item = next(x for x in meta["siblings"] if x["rfilename"] == name)
        def valid(file):
            if not file.exists() or file.stat().st_size != item["size"]:
                return False
            with file.open("rb") as data:
                if "lfs" in item:
                    return hashlib.file_digest(data,"sha256").hexdigest() == item["lfs"]["sha256"]
                return hashlib.sha1(f"blob {item['size']}\\0".replace("\\0", chr(0)).encode()+data.read()).hexdigest() == item["blobId"]
        if valid(path):
            continue
        temp = path.with_suffix(".part")
        print("Downloading", name, flush=True)
        with urllib.request.urlopen(f"https://huggingface.co/{repo}/resolve/{meta['sha']}/{name}",timeout=300) as response, temp.open("wb") as out:
            shutil.copyfileobj(response,out)
        if not valid(temp):
            raise ValueError(f"Download verification failed: {name}")
        temp.replace(path)
    print("Verified",repo,meta["sha"])


if sys.platform == "win32":
    from setup_qwen import install
    install()

from quality import install as install_quality
install_quality()
