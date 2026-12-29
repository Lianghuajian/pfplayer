"""Run from project root after generating fixtures with make_speech.ps1."""
import re
from pathlib import Path
import wave
import numpy as np
import sherpa_onnx as sh
from mandarin import clean_audio

def normalize(text):
    return re.sub(r"\W", "", text).replace("10点","十点")

def evaluate():
    model=sh.OfflineRecognizer.from_sense_voice(model="models/zh/model.int8.onnx",
        tokens="models/zh/tokens.txt",language="zh",use_itn=True,num_threads=4)
    def recognize(x):
        stream=model.create_stream()
        stream.accept_waveform(16000,x)
        model.decode_stream(stream)
        return normalize(stream.result.text)
    refs=Path("samples/refs.txt").read_text(encoding="utf-8-sig").splitlines()
    paths=sorted(Path("samples").glob("Microsoft*.wav"))
    assert len(paths)==3*len(refs)
    rng=np.random.default_rng(23)
    for noise in (0,.85):
        before=after=regressions=0
        for path in paths:
            ref=refs[int(path.stem.split("-")[-1])]
            with wave.open(str(path)) as w:
                x=np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").astype("float32")/32768
                rate=w.getframerate()
            if noise:
                x=x+rng.normal(0,np.std(x)*noise,len(x))
            pcm=np.interp(np.arange(0,len(x),rate/16000),np.arange(len(x)),x).astype("float32")
            raw=recognize(pcm)
            filtered=clean_audio(pcm)
            final=raw if filtered is pcm else recognize(filtered)
            before+=int(raw==ref)
            after+=int(final==ref)
            regressions+=int(raw==ref and final!=ref)
            if final!=ref:
                print(path.stem,ref,final)
        print("noise",noise,"total",len(paths),"before",before,"after",after,"regressions",regressions)
if __name__=="__main__":
    evaluate()
