"""Offline Japanese to Simplified Chinese subtitle worker."""
import argparse
import re
import unicodedata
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


def export(video, cues, language="ja"):
    files = [video.with_suffix(f".{lang}.srt") for lang in (("zh-CN",) if language=="zh" else ("zh-CN", "ja", "dual"))]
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


def report(percent, label):
    percent = int(report.start + percent * report.weight)
    print(f"PROGRESS {percent} {label}", flush=True)


report.start, report.weight = 0, 1


def preview(path, cues, previous=None):
    # Publish only complete snapshots. The first publication must never replace a file.
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        tmp = Path(folder) / "snapshot.srt"
        with tmp.open("w", encoding="utf8") as out:
            for n, (start,end,_,text) in enumerate(cues,1):
                out.write(f"{n}\n{stamp(start)} --> {stamp(end)}\n{text}\n\n")
        identity = tmp.stat()
        if previous is None:
            os.link(tmp, path)
        elif os.path.samestat(previous, path.lstat()):
            tmp.replace(path)
        else:
            raise FileExistsError(path)
    print("PREVIEW", flush=True)
    return identity


def generate(video, device, track, language="auto", alternatives=None, position=None, path=None):
    report(1, "准备音轨")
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
        duration = (media.duration or 0) / av.time_base
        offset = float(offset) - (media.start_time or 0) / av.time_base
    for folder in ("asr",):
        if not ctranslate2.contains_model(str(MODELS / folder)):
            raise ValueError(f"缺少本地模型 {folder}")
    import subprocess
    with tempfile.TemporaryDirectory() as folder:
        audio = Path(folder) / "audio.wav"
        command = ["ffmpeg", "-nostdin", "-v", "error", "-progress", "pipe:1", "-i", str(video),
                   "-map", f"0:a:{track}", "-ac", "1", "-ar", "16000", str(audio)]
        with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as decoder:
            try:
                model = WhisperModel(str(MODELS / "asr"), device=device, local_files_only=True,
                                     compute_type="float16" if device == "cuda" else "int8")
            except Exception:
                decoder.kill()
                raise
            for line in decoder.stdout:
                if line.startswith("out_time_us=") and duration and line[12:].strip().isdigit():
                    report(min(10, 2 + int(8*int(line[12:])/1e6/duration)), "提取音频")
            if decoder.wait():
                raise RuntimeError("无法提取音轨")
        import wave, numpy as np
        with wave.open(str(audio)) as wav:
            pcm = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").astype(np.float32) / 32768
        report(14, "检测中文或日语")
        if language=="auto":
            _, info = model.transcribe(pcm[:16000*60], language=None, vad_filter=True,
                                       temperature=0.0)
            if not info.duration_after_vad and len(pcm)>16000*60:
                _, info = model.transcribe(pcm,language=None,vad_filter=True,temperature=0.0)
            if not info.duration_after_vad:
                raise ValueError("没有识别到对白")
            probs = dict(info.all_language_probs or [])
            language = max(("ja","zh"), key=lambda code: probs.get(code,0))
        label = "中文" if language=="zh" else "日语"
        print("LANG", language, flush=True)
        report(15, "识别"+label)
        if language=="zh":
            del model
            model=None
        rate=16000
        cuts=[0]
        if position is not None and len(pcm)<=45*rate:
            position=None
        if position is not None:
            # First block is short; later blocks amortize model calls.
            center=max(0,min(len(pcm),round((position-offset)*rate)))
            targets=[center-5*rate,center+20*rate]
            targets+=list(range(center+110*rate,len(pcm),90*rate))
            targets+=list(range(center-95*rate,0,-90*rate))
            for t in sorted(targets):
                if t-cuts[-1]<4*rate or len(pcm)-t<4*rate:
                    continue
                area=pcm[t-rate*2:t+rate*2].reshape(-1,1600)
                cuts.append(t-rate*2+int(np.argmin(np.mean(area**2,axis=1)))*1600+800)
        cuts.append(len(pcm))
        ranges=list(zip(cuts,cuts[1:]))
        if position is not None:
            ranges.sort(key=lambda pair: (pair[1]<=center,pair[0]))
        cues=[]
        state={}
        snapshot=None
        finished=0
        for left,right in ranges:
            report.start=15+83*finished/len(pcm)
            report.weight=.83*(right-left)/len(pcm)
            block=recognize(pcm[left:right],offset+left/rate,device,language,model,state,alternatives)
            finished+=right-left
            if block:
                cues.extend(block)
                cues.sort(key=lambda row:row[0])
                if finished<len(pcm):
                    snapshot=preview(path,cues,snapshot)
        report.start,report.weight=0,1
        return cues,language


def vocalization(text):
    """Return a literal sound pair, an empty pair for noise, or None for speech."""
    clean = unicodedata.normalize("NFKC", text)
    letters = "".join(c for c in clean if c.isalnum() and c not in "ーっッ")
    if not letters:
        return ("", "")
    if any(c not in "んンあアぁァ" for c in letters):
        return None
    sounds = "".join("ん" if c in "んン" else "あ" for c in letters)
    groups = re.sub(r"(.)\1+", r"\1", sounds)
    # Never infer agreement, refusal or a sentence from a stretched vowel.
    suffix = "…" if len(sounds)>2 or "ー" in clean or "…" in text else ""
    if not suffix and clean.endswith(("?", "？")):
        suffix = "？"
    short = groups[:3]
    return short+suffix, short.translate(str.maketrans("んあ","嗯啊"))+("……" if suffix=="…" else suffix)


def translation_loop(text):
    compact = "".join(c for c in text if c.isalnum())
    return ("⁇" in text or "�" in text or not compact or
            bool(re.search(r"(.{1,12})\1{5,}", compact)))


def merge_stutter(cues):
    """Coalesce only dense runs of the exact same short, contiguous cue."""
    result=[]
    i=0
    while i<len(cues):
        start,end,ja,zh=cues[i]
        j=i+1
        while (j<len(cues) and len(ja)<=8 and cues[j][2:]==(ja,zh)
               and cues[j][0]-cues[j-1][1]<=120 and cues[j][1]-start<=6000):
            j+=1
        if j-i>=4:
            result.append((start,cues[j-1][1],ja,zh))
        else:
            result.extend(cues[i:j])
        i=j
    return result


def recognize(pcm,offset,device,language,model,state,alternatives):
    import ctranslate2
    import sentencepiece
    if language=="zh":
        from mandarin import transcribe
        return transcribe(pcm,offset,MODELS/"zh",report,alternatives)
    parts,info=model.transcribe(pcm,language="ja",vad_filter=True,temperature=0.0,
                                word_timestamps=True,condition_on_previous_text=False)
    previous=15
    label="日语"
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
        percent = 15 + int((82 if language=="zh" else 60)*min(1,segment.end/max(info.duration,0.01)))
        if percent > previous:
            report(percent, "识别"+label)
            previous = percent
        for word in segment.words or []:
            if words and (word.start - words[-1].end > 0.65 or
                          word.end - words[0].start > 6 or
                          (word.word.startswith(" ") and word.start - words[-1].end > 0.2)):
                flush()
            words.append(word)
            if word.word.endswith(("。","！","？","!","?")):
                flush()
        flush()
    translations = state.setdefault("translations",{})
    prepared=[]
    for start,end,text in lines:
        sound=vocalization(text)
        if sound is not None:
            text,zh=sound
            if not text:
                continue
            translations[text]=zh
        prepared.append((start,end,text))
    lines=prepared
    unique = list(dict.fromkeys(text for _,_,text in lines if text not in translations))
    if unique:
        report(76, "翻译日语对白")
        if "translator" not in state:
            state["sp"] = sentencepiece.SentencePieceProcessor(model_file=str(MODELS / "mt/sentencepiece.bpe.model"))
            state["translator"] = ctranslate2.Translator(str(MODELS / "mt"), device=device,
            compute_type="int8_float16" if device=="cuda" else "int8")
        sp,translator=state["sp"],state["translator"]
        for i in range(0,len(unique),16):
            batch = unique[i:i+16]
            inputs = [["jpn_Jpan", *sp.encode(t,out_type=str), "</s>"] for t in batch]
            results = translator.translate_batch(inputs, target_prefix=[["zho_Hans"] for _ in batch], beam_size=4,
                                                 no_repeat_ngram_size=6, max_decoding_length=128)
            for text,result in zip(batch,results):
                translations[text] = sp.decode(result.hypotheses[0][1:]).strip()
            report(76+int(22*(i+len(batch))/len(unique)), "翻译日语对白")
    cues = []
    for start,end,text in lines:
        zh = translations.get(text,text)
        if translation_loop(zh):
            zh = "（听不清）"
        start = max(0, start, cues[-1][1] if cues else 0)
        cues.append((start, max(start+1,end),text,zh))
    return merge_stutter(cues)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("video", type=Path)
    parser.add_argument("--device", choices=["cpu", "cuda"], default="cpu")
    parser.add_argument("--track", type=int, default=0)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--language", choices=["auto","zh","ja"], default="auto")
    parser.add_argument("--position",type=float)
    parser.add_argument("--preview",type=Path)
    args = parser.parse_args()
    video = args.video.resolve(strict=True)
    base = args.output or video
    for lang in ("zh-CN", "ja", "dual"):
        target = base.with_suffix(f".{lang}.srt")
        if target.exists():
            raise FileExistsError(target)
    started = time.monotonic()
    alternatives = {}
    cues, language = generate(video,args.device,args.track,args.language,alternatives,
                             args.position if args.preview else None,args.preview)
    if args.output and alternatives:
        import json
        base.with_suffix(".review.json").write_text(json.dumps(alternatives,ensure_ascii=False),encoding="utf8")
    report(99,"保存字幕")
    for target in export(base, cues, language):
        print(target)
    print(f"{len(cues)} 条字幕，耗时 {time.monotonic()-started:.1f} 秒")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        sys.exit(f"生成失败，{error}")
