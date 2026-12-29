"""Live mpv video processing, independent of audio, subtitles and the source file."""
from pathlib import Path
from hashlib import sha256
from time import monotonic

ROOT = Path(__file__).resolve().parent
NETWORK = ROOT / "models/quality/fsrcnnx.glsl"
SHA = "d5a24a271e5d9a3f7f7a053b150c460a44c25b3cf7f770857d57cc3a2e1c9965"
FAST = NETWORK.with_name("fast.glsl")
FAST_SHA = "e800dbc5c1c95185cc82216c597724533ff5f2880179f256eef600f03e8dc2ae"
LABELS = {"off":"关闭", "portrait":"人物", "cinema":"电影"}
PRESETS = {
    "portrait": dict(scale="ewa_lanczossharp", scale_antiring=0.85,
                     deband=True, deband_threshold=22, deband_iterations=1, deband_grain=4),
    "cinema": dict(scale="ewa_lanczos", scale_antiring=0.7,
                   deband=True, deband_threshold=34, deband_iterations=2, deband_grain=12),
}


def available(file=NETWORK, expected=SHA):
    try:
        return sha256(file.read_bytes()).hexdigest() == expected
    except OSError:
        return False


def install():
    for file,expected,channels in [(NETWORK,SHA,16),(FAST,FAST_SHA,8)]:
        download(file,expected,channels)


def download(file,expected,channels):
    import urllib.request
    if available(file,expected):
        return
    url=f"https://github.com/igv/FSRCNN-TensorFlow/releases/download/1.1/FSRCNNX_x2_{channels}-0-4-1.glsl"
    with urllib.request.urlopen(url, timeout=60) as response:
        data=response.read()
    if sha256(data).hexdigest()!=expected:
        raise ValueError("FSRCNNX checksum mismatch")
    NETWORK.parent.mkdir(exist_ok=True,parents=True)
    temp=file.with_suffix(".part")
    temp.write_bytes(data)
    temp.replace(file)


def tier(pixels, fps, speed):
    # Budget based on input work, not the desktop's output resolution.
    work=pixels*max(24, fps or 30)*speed
    if speed>2 or pixels>1920*1080 or work>1280*720*35:
        return 0
    if pixels<=640*480 and work<=640*480*32:
        return 2
    return 1


class Quality:
    def __init__(self, engine):
        self.engine=engine
        self.mode="off"
        self.networks={2:NETWORK if available() else None,1:FAST if available(FAST,FAST_SHA) else None,0:None}
        self.level=0
        self.next_check=0
        self.last_drops=0
        self.original={k:getattr(engine,k) for k in PRESETS["portrait"]}
        self.original["glsl_shaders"]=list(engine.glsl_shaders or [])

    @property
    def neural(self):
        return bool(self.networks[self.level])

    def configure(self):
        if self.mode!="off":
            self.set(self.mode,force=True)

    def monitor(self):
        if not self.level or monotonic()<self.next_check:
            return
        self.next_check=monotonic()+1.2
        drops=self.engine.frame_drop_count or 0
        delta=drops-self.last_drops
        self.last_drops=drops
        if delta>=3 and not self.engine.seeking:
            self.set(self.mode,force=True,limit=self.level-1)

    def set(self,mode,force=False,limit=2):
        if mode not in LABELS:
            raise ValueError(mode)
        if mode==self.mode and not force:
            return
        options=dict(self.original)
        level=0
        if mode!="off":
            options.update(PRESETS[mode])
            pixels=(self.engine.width or 0)*(self.engine.height or 0)
            if pixels:
                level=min(limit,tier(pixels,self.engine.container_fps,self.engine.speed))
            while level and not self.networks[level]:
                level-=1
            shader=ROOT/"assets"/(mode+".glsl")
            if not shader.is_file():
                raise FileNotFoundError(shader)
            if level==0:
                options.update(scale="spline36",deband_iterations=1)
            # FSRCNNX's WHEN condition requires both scale factors > 1.3.
            options["glsl_shaders"]=self.original["glsl_shaders"]+(
                [str(self.networks[level])] if level else [])+[str(shader)]
        try:
            for key,value in options.items():
                setattr(self.engine,key,value)
        except Exception:
            self.mode="off"
            self.level=0
            for key,value in self.original.items():
                setattr(self.engine,key,value)
            raise
        self.mode=mode
        self.level=level
        self.last_drops=self.engine.frame_drop_count or 0
        self.next_check=monotonic()+1.8


if __name__=="__main__":
    install()
