import re
from collections import Counter
from math import sqrt
def seconds(mark):
    h,m,s=mark.replace(",",".").split(":")
    return int(h)*3600+int(m)*60+float(s)


def read_rows(path):
    rows=[]
    for block in re.split(r"\n\s*\n", path.read_text(encoding="utf-8-sig").strip()):
        match=re.search(r"([\d:,]+) --> ([\d:,]+)[^\n]*\n(.+)",block,re.S)
        if match:
            rows.append((seconds(match[1]),seconds(match[2])," ".join(match[3].split())))
    return rows


def highlights(cues):
    rows=[]
    for start,end,line in cues:
        chars = re.sub(r"[\W_]", "", line)
        tokens = set(zip(chars, chars[1:]))
        rows.append((start,line,tokens))
    if not rows:
        return []
    count = min(8, len(rows), max(3, round(sqrt(len(rows)))))
    sections = [[] for _ in range(count)]
    for i, row in enumerate(rows):
        sections[i*count//len(rows)].append(row)
    result = []
    seen = set()
    for group in sections:
        freq = Counter(t for _,_,ts in group for t in ts)
        def score(row):
            ts = row[2]
            return sum(freq[t] for t in ts-seen) / sqrt(max(1,len(ts)))
        candidates = [r for r in group if r[1] not in {line for _,line in result}]
        if candidates:
            start, line, terms = max(candidates,key=score)
            seen.update(terms)
            result.append((start,line))
    return result

def revise(base, row, original, text):
    """Change only one cue in the selected video's generated subtitle cache."""
    import tempfile
    from pathlib import Path
    changes=[]
    for suffix in (".zh-CN.srt",".dual.srt"):
        path=base.with_suffix(suffix)
        if not path.exists() and suffix==".dual.srt":
            continue
        before=path.read_text(encoding="utf8")
        blocks=before.split("\n\n")
        lines=blocks[row].splitlines() if row<len(blocks) else []
        if len(lines)<3 or lines[2].strip()!=original:
            raise ValueError("字幕已变化，请重新打开视频后校对")
        lines[2]=text
        blocks[row]="\n".join(lines)
        changes.append((path,before,"\n\n".join(blocks)))
    with tempfile.TemporaryDirectory(dir=base.parent) as folder:
        saved=[]
        try:
            for path,before,after in changes:
                tmp=Path(folder)/path.name
                tmp.write_text(after,encoding="utf8")
                tmp.replace(path)
                saved.append((path,before))
        except OSError:
            for path,before in saved:
                path.write_text(before,encoding="utf8")
            raise
