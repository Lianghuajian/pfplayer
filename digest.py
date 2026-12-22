import re
from collections import Counter
from math import sqrt
from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QPushButton
from PySide6.QtCore import Qt


def highlights(path):
    rows = []
    for block in re.split(r"\n\s*\n", path.read_text(encoding="utf-8-sig").strip()):
        match = re.search(r"(\d+):(\d\d):(\d\d),(\d+) --> [^\n]+\n(.+)", block, re.S)
        if not match:
            continue
        h, m, s, ms = map(int, match.groups()[:4])
        line = " ".join(match[5].split())
        chars = re.sub(r"[\W_]", "", line)
        tokens = set(zip(chars, chars[1:]))
        rows.append((3600*h+60*m+s+ms/1000, line, tokens))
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


def show_digest(player):
    rows = highlights(player.base.with_suffix(".zh-CN.srt"))
    dialog = QDialog(player)
    dialog.setWindowTitle("对白速览")
    dialog.resize(620,420)
    layout = QVBoxLayout(dialog)
    layout.addWidget(QLabel("按对白顺序摘选中文字幕，点击回到原片" if rows else "没有可用对白"))
    def jump(t):
        player.engine.seek(t,"absolute+exact")
        player.engine.pause=False
        dialog.accept()
    for t,line in rows:
        h,rem=divmod(int(t),3600)
        button=QPushButton(f"{h:02}:{rem//60:02}:{rem%60:02}     "+dialog.fontMetrics().elidedText(line,Qt.ElideRight,425))
        button.setToolTip(line)
        button.setStyleSheet("text-align:left")
        button.clicked.connect(lambda _,pos=t:jump(pos))
        layout.addWidget(button)
    layout.addStretch()
    dialog.setAttribute(Qt.WA_DeleteOnClose)
    dialog.open()

