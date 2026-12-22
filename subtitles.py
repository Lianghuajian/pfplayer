"""Offline Japanese to Simplified Chinese subtitle worker."""
import argparse
import os
from pathlib import Path
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent
MODELS = ROOT / "models"


def stamp(ms):
    seconds, ms = divmod(ms, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02},{ms:03}"


def export(video, cues):
    files = [video.with_suffix(f".{lang}.srt") for lang in ("zh-CN", "ja", "dual")]
    if not cues:
        raise ValueError("没有识别到对白")
    created = []
    with tempfile.TemporaryDirectory(dir=video.parent) as folder:
        try:
            for index, target in enumerate(files):
                tmp = Path(folder) / target.name
                with tmp.open("w", encoding="utf-8") as out:
                    for n, (start, end, ja, zh) in enumerate(cues, 1):
                        line = (zh, ja, zh + "\n" + ja)[index]
                        out.write(f"{n}\n{stamp(start)} --> {stamp(end)}\n{line}\n\n")
                os.link(tmp, target)
                created.append(target)
        except Exception:
            for target in created:
                target.unlink(missing_ok=True)
            raise
    return files


def generate(video, device, track):
    if device == "cuda" and os.name == "nt":
        bins = list((Path(sys.prefix) / "Lib/site-packages/nvidia").glob("*/bin"))
        os.environ["PATH"] = os.pathsep.join([*map(str,bins), os.environ["PATH"]])
        handles = [os.add_dll_directory(str(p)) for p in bins]
    import av
    import ctranslate2
    import sentencepiece
    from faster_whisper import WhisperModel

    with av.open(str(video)) as media:
        if not 0 <= track < len(media.streams.audio):
            raise ValueError("没有指定的音轨")
        offset = (media.streams.audio[track].start_time or 0) * media.streams.audio[track].time_base
        offset = float(offset) - (media.start_time or 0) / av.time_base
    for folder in ("asr", "mt"):
        if not ctranslate2.contains_model(str(MODELS / folder)):
            raise ValueError(f"缺少本地模型 {folder}")
    import subprocess
    with tempfile.TemporaryDirectory() as folder:
        audio = Path(folder) / "audio.wav"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(video),
                        "-map", f"0:a:{track}", "-ac", "1", "-ar", "16000", str(audio)], check=True)
        model = WhisperModel(str(MODELS / "asr"), device=device, local_files_only=True,
                             compute_type="float16" if device == "cuda" else "int8")
        import wave, numpy as np
        with wave.open(str(audio)) as wav:
            pcm = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").astype(np.float32) / 32768
        parts, _ = model.transcribe(pcm, language="ja", vad_filter=True, temperature=0.0,
                                    word_timestamps=True, condition_on_previous_text=False)
        lines = []
        words = []
        def flush():
            if words:
                text = "".join(w.word for w in words).strip()
                if text:
                    lines.append((round((words[0].start+offset)*1000),
                                  round((words[-1].end+offset)*1000), text))
                words.clear()
        for segment in parts:
            for word in segment.words or []:
                if words and (word.start - words[-1].end > 0.65 or
                              word.end - words[0].start > 6 or
                              (word.word.startswith(" ") and word.start - words[-1].end > 0.2)):
                    flush()
                words.append(word)
                if word.word.endswith(("。","！","？","!","?")):
                    flush()
            flush()
        print(f"识别完成，共 {len(lines)} 段，正在翻译", flush=True)
        del model
    if not lines:
        return []
    sp = sentencepiece.SentencePieceProcessor(model_file=str(MODELS / "mt/sentencepiece.bpe.model"))
    translator = ctranslate2.Translator(str(MODELS / "mt"), device="cpu", compute_type="int8")
    cues = []
    for start, end, text in lines:
        source = ["jpn_Jpan", *sp.encode(text, out_type=str), "</s>"]
        result = translator.translate_batch([source], target_prefix=[["zho_Hans"]], beam_size=4)[0]
        zh = sp.decode(result.hypotheses[0][1:]).strip()
        if not zh:
            raise ValueError("翻译为空，请检查模型")
        start = max(0, start, cues[-1][1] if cues else 0)
        cues.append((start, max(start+1, end), text, zh))
    return cues


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("video", type=Path)
    parser.add_argument("--device", choices=["cpu", "cuda"], default="cpu")
    parser.add_argument("--track", type=int, default=0)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    video = args.video.resolve(strict=True)
    base = args.output or video
    for lang in ("zh-CN", "ja", "dual"):
        target = base.with_suffix(f".{lang}.srt")
        if target.exists():
            raise FileExistsError(target)
    started = time.monotonic()
    cues = generate(video, args.device, args.track)
    for target in export(base, cues):
        print(target)
    print(f"{len(cues)} 条字幕，耗时 {time.monotonic()-started:.1f} 秒")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        sys.exit(f"生成失败，{error}")




