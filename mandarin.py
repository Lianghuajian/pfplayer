"""Local Chinese recognition with word-level timestamps."""
import numpy as np


def clean_audio(audio):
    """Suppress steady broadband noise only when quiet frames have a high noise floor."""
    if len(audio) < 16000:
        return audio
    window = np.hanning(512).astype(np.float32)
    padded = np.pad(audio, (256, 512))
    frames = np.lib.stride_tricks.sliding_window_view(padded, 512)[::128]
    spec = np.fft.rfft(frames * window)
    power = np.abs(spec)**2
    energy = power.mean(axis=1)
    quiet, loud = np.percentile(energy, [12, 95])
    if quiet < .025 * loud or loud < 1e-7:
        return audio
    noise = power[energy <= quiet].mean(axis=0)
    flatness = np.exp(np.log(noise+1e-12).mean())/(noise.mean()+1e-12)
    if flatness < .18:
        return audio
    smooth = (np.roll(power,1,axis=0)+2*power+np.roll(power,-1,axis=0))/4
    gain = np.maximum(.22, 1 - 0.8*noise/(smooth+1e-9))
    filtered = np.fft.irfft(spec * gain) * window
    result = np.zeros_like(padded)
    for k in range(4):
        strip = filtered[k::4].reshape(-1)
        result[k*128:k*128+len(strip)] += strip
    return result[256:256+len(audio)] / 1.5



from functools import lru_cache

@lru_cache(maxsize=1)
def _recognizer(folder):
    import sherpa_onnx
    return sherpa_onnx.OfflineRecognizer.from_sense_voice(
        model=str(folder / "model.int8.onnx"), tokens=str(folder / "tokens.txt"),
        language="zh", use_itn=True, num_threads=4)


def transcribe(pcm, offset, folder, report, alternatives=None):
    from faster_whisper.vad import get_speech_timestamps
    rate = 16000
    recognizer = _recognizer(folder)
    chunks = get_speech_timestamps(pcm, min_silence_duration_ms=1200,
                                   max_speech_duration_s=24, speech_pad_ms=300)
    cues = []
    for chunk in chunks:
        left, right = chunk["start"], chunk["end"]
        stream = recognizer.create_stream()
        raw = pcm[left:right]
        audio = clean_audio(raw)
        stream.accept_waveform(rate, audio)
        recognizer.decode_stream(stream)
        result = stream.result
        tokens, times = result.tokens, result.timestamps
        if len(tokens) != len(times) or not times:
            if result.text.strip():
                raise ValueError("中文识别未返回有效时间戳")
            continue
        alternate = None
        if audio is not raw and alternatives is not None:
            check = recognizer.create_stream()
            check.accept_waveform(rate, raw)
            recognizer.decode_stream(check)
            other = check.result.tokens
            # Only pair equal-length token sequences, never guess across insertions.
            if len(other)==len(tokens) and other!=tokens:
                alternate = other
        origin = offset + left/rate
        first = 0
        for i, token in enumerate(tokens):
            last = i == len(tokens)-1
            gap = last or times[i+1]-times[i] >= .56
            if not (gap or token in "。！？；" or i-first >= 23 or
                    (i-first >= 9 and token in "，、") or times[i]-times[first]>=5.5):
                continue
            text = "".join(tokens[first:i+1]).replace("▁"," ").strip()
            start = max(0, round((origin+times[first]-.12)*1000))
            limit = offset+right/rate if last else origin+times[i+1]-.12
            end = round(min(limit,origin+times[i]+.34)*1000)
            if text and any(c.isalnum() for c in text):
                if cues:
                    start = max(start,cues[-1][1])
                if alternate:
                    prior = "".join(alternate[first:i+1]).replace("▁"," ").strip()
                    if prior and prior != text:
                        alternatives[str(start)] = [text,prior]
                cues.append((start,max(start+1,end),text,text))
            first = i+1
        report(15+int(82*right/len(pcm)), "识别中文")
    return cues
