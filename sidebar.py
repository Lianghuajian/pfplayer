from digest import read_rows, highlights
from bisect import bisect_right
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QProgressBar, QPlainTextEdit, QLabel, QListWidget, QListWidgetItem, QAbstractItemView)



from PySide6.QtCore import QSize, QRect
from PySide6.QtGui import QFont, QFontMetrics, QColor, QPainter
from PySide6.QtWidgets import QStyledItemDelegate, QStyle, QLineEdit


def stamp(t):
    h, r = divmod(int(t), 3600)
    return (f"{h:02}:" if h else "") + f"{r//60:02}:{r%60:02}"


class CueCards(QStyledItemDelegate):
    def __init__(self, rail):
        super().__init__(rail.list)
        self.rail=rail
        self.font=QFont()
        self.font.setPixelSize(13)
        self.original=QFont()
        self.original.setPixelSize(12)
        self.mono=QFont("Consolas")
        self.mono.setPixelSize(12)

    def layout_row(self,index,width):
        label=index.data(Qt.UserRole+1)
        wide=self.rail.index
        tag=QFontMetrics(self.mono).horizontalAdvance(label)+14
        left=12 if wide else tag+19
        top=36 if wide else 12
        bounds=QFontMetrics(self.font).boundingRect(QRect(0,0,max(90,width-left-14),10000),
                Qt.TextWordWrap|Qt.TextWrapAnywhere,index.data())
        return tag,QRect(left,top,max(90,width-left-14),bounds.height()+3)

    def source_box(self,index,row):
        text=index.data(Qt.UserRole+2)
        if not text:
            return QRect()
        height=QFontMetrics(self.original).boundingRect(QRect(0,0,row.width(),10000),
                Qt.TextWrapAnywhere,text).height()
        return QRect(row.x(),row.bottom()+5,row.width(),height+3)

    def sizeHint(self,option,index):
        tag,row=self.layout_row(index,self.rail.list.viewport().width())
        return QSize(0,max(48,row.bottom()+15,self.source_box(index,row).bottom()+15))

    def paint(self,p,option,index):
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(option.rect.topLeft())
        rect=QRect(0,0,option.rect.width(),option.rect.height()-4)
        tag,row=self.layout_row(index,rect.width())
        active=bool(option.state & QStyle.State_Selected)
        hover=bool(option.state & QStyle.State_MouseOver)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(56,189,248,38) if active else QColor(255,255,255,22 if hover else 11 if self.rail.index else 0))
        p.drawRoundedRect(rect,10,10)
        p.setBrush(QColor(56,189,248,33 if active else 19))
        pill=QRect(9,10,tag,21)
        p.drawRoundedRect(pill,10,10)
        p.setFont(self.mono)
        p.setPen(QColor("#7dd3fc" if active or self.rail.index else "#a7c2d7"))
        p.drawText(pill,Qt.AlignCenter,index.data(Qt.UserRole+1))
        p.setFont(self.font)
        p.setPen(QColor("#ffcc80" if index.data(Qt.UserRole) in self.rail.review else "#f8fafc" if active else "#d2dae5"))
        p.drawText(row,Qt.TextWordWrap|Qt.TextWrapAnywhere,index.data())
        if index.data(Qt.UserRole+2):
            p.setFont(self.original)
            p.setPen(QColor("#a2b4cb"))
            p.drawText(self.source_box(index,row),Qt.TextWrapAnywhere,index.data(Qt.UserRole+2))
        p.restore()


class Sidebar(QWidget):
    dismiss = Signal()
    modeChanged = Signal(bool)
    markers = Signal(list)
    changed = Signal()
    seek = Signal(float)
    edit = Signal(float)

    def __init__(self):
        super().__init__()
        self.setFixedWidth(340)
        self.setObjectName("rail")
        self.setAttribute(Qt.WA_StyledBackground)
        self.setStyleSheet("""
            #rail {background:rgba(20,22,26,246);border:1px solid rgba(255,255,255,31);border-radius:12px}
            QLabel,QListWidget {background:transparent;border:0}
            QPushButton {padding:4px;background:transparent;font-size:12px;color:#94a3b8}
            QPushButton:hover {background:rgba(255,255,255,20);color:white}
            QPushButton:checked {color:#7dd3fc;background:rgba(56,189,248,29)}
            QLineEdit {background:#222832;border:1px solid #343c48;border-radius:9px;padding:8px;color:#f8fafc;font-size:13px}
            QLineEdit:focus {border:1px solid #38bdf8}
            QProgressBar {background:#303644;border-radius:3px;border:none}
            QProgressBar::chunk {background:#38bdf8;border-radius:3px}
            QScrollBar:vertical {width:4px;background:transparent}
            QScrollBar::handle:vertical {background:#414c5d;border-radius:2px}
        """)
        box=QVBoxLayout(self)
        box.setContentsMargins(12,12,12,12)
        box.setSpacing(10)
        head=QHBoxLayout()
        head.setSpacing(3)
        box.addLayout(head)
        self.tabs=[]
        for i,name in enumerate(("AI 全文字幕","AI 内容总结")):
            b=QPushButton(name)
            b.setCheckable(True)
            b.setFixedSize(93,32)
            b.clicked.connect(lambda _,n=i:self.switch(n))
            head.addWidget(b)
            self.tabs.append(b)
        head.addStretch()
        self.mode=QPushButton()
        self.mode.setCheckable(True)
        self.mode.setToolTip("切换悬浮覆盖 / 分屏")
        self.mode.toggled.connect(self.modeChanged.emit)
        self.export=QPushButton()
        self.export.setToolTip("导出 TXT、SRT 或 Markdown")
        self.close_button=QPushButton()
        self.close_button.setToolTip("关闭侧栏")
        self.close_button.clicked.connect(self.dismiss.emit)
        for b in (self.mode,self.export,self.close_button):
            b.setFixedSize(30,30)
            b.setAccessibleName(b.toolTip())
            head.addWidget(b)
        self.language_bar=QWidget()
        self.language_bar.setObjectName("language")
        self.language_bar.setStyleSheet("""
            #language {background:#101720;border:1px solid #2a3646;border-radius:10px}
            #language QPushButton {border:0;padding:4px;color:#94a3b8;font-size:13px}
            #language QPushButton:checked {background:#203f59;color:#90deff;border-radius:7px}
            #language QPushButton:hover {color:white;background:#233245}
        """)
        language=QHBoxLayout(self.language_bar)
        language.setContentsMargins(5,4,5,4)
        language.setSpacing(4)
        self.quick=QPushButton("快速翻译")
        self.precise=QPushButton("✦ 电影精译")
        self.precise.setToolTip("用本地 Qwen 结合前后对白翻译，再逐句校译。耗时较长，可随时切回。")
        for button in (self.quick,self.precise):
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setFixedHeight(30)
            language.addWidget(button,1)
        self.original_lines=[]
        self.japanese=False
        self.language_bar.hide()
        box.addWidget(self.language_bar)
        self.search=QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText("搜索台词…")
        self.search.textChanged.connect(self.filter_rows)
        self.search.returnPressed.connect(self.first_match)
        box.addWidget(self.search)
        self.note=QLabel()
        self.note.setStyleSheet("color:#94a3b8;font-size:13px")
        self.note.setTextFormat(Qt.PlainText)
        self.note.setWordWrap(True)
        box.addWidget(self.note)
        self.progress=QProgressBar()
        self.progress.setFixedHeight(6)
        self.progress.setTextVisible(False)
        box.addWidget(self.progress)
        self.overview=QPlainTextEdit()
        self.overview.setReadOnly(True)
        self.overview.setAccessibleName("内容总结")
        self.overview.setStyleSheet("background:#1c2a39;color:#f8fafc;border:1px solid #2d435b;border-radius:10px;padding:8px;font-size:13px")
        self.overview.setMinimumHeight(82)
        self.overview.setMaximumHeight(124)
        box.addWidget(self.overview,2)
        self.key_label=QLabel("关键对白  ·  点击跳转")
        self.key_label.setStyleSheet("color:#7dd3fc;font-size:13px")
        box.addWidget(self.key_label)
        self.list=QListWidget()
        self.list.setItemDelegate(CueCards(self))
        self.list.setMouseTracking(True)
        self.list.setFocusPolicy(Qt.NoFocus)
        self.list.setCursor(Qt.PointingHandCursor)
        self.list.setWordWrap(True)
        self.list.setTextElideMode(Qt.ElideNone)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.list.itemClicked.connect(lambda item:self.seek.emit(item.data(Qt.UserRole)))
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self.edit_at)
        box.addWidget(self.list,1)
        self.action=QPushButton("识别字幕")
        self.action.setObjectName("primary")
        box.addWidget(self.action)
        self.index=0
        self.reset()
        self.hide()

    def show_summary(self, text):
        self.overview.setPlainText(text)
        self.overview.setVisible(bool(self.index and text))
        self.key_label.setVisible(bool(self.index and self.rows[1]))

    def edit_at(self, point):
        item=self.list.itemAt(point)
        if item and not self.index:
            self.edit.emit(item.data(Qt.UserRole))

    def translation_mode(self,enabled,active=False,external=False):
        self.japanese=enabled
        self.is_film=active
        self.language_bar.setVisible(enabled and not self.index)
        self.quick.setText("日文原文" if external else "快速翻译")
        self.quick.setChecked(not active)
        self.precise.setChecked(active)
        self.precise.setText("✦ 电影精译")

    def reset(self):
        self.original_lines=[]
        self.uncertain=set()
        self.translation_mode(False)
        self.chapters=[]
        self.duration=0
        self.markers.emit([])
        self.review={}
        self.rows=[[],[]]
        self.search.clear()
        self.overview.clear()
        self.note.setText("自动识别中文或日语，日语对白翻译为中文。")
        self.progress.hide()
        self.action.show()
        self.export.setEnabled(False)
        self.switch(self.index)

    def populate(self,path):
        cues=read_rows(path)
        self.original_lines=[]
        self.uncertain=set()
        original=path.with_suffix("").with_suffix(".ja.srt")
        if self.is_film and original.is_file():
            self.original_lines=[text for _,_,text in read_rows(original)]
            flags=path.parent/"review-lines.txt"
            if flags.exists():
                self.uncertain={int(i) for i in flags.read_text().split(",") if i.isdigit()}
        import json
        sidecar=path.with_suffix("").with_suffix(".review.json")
        self.review={}
        if sidecar.exists():
            try:
                pairs=json.loads(sidecar.read_text(encoding="utf8"))
                for start,_,text in cues:
                    pair=pairs.get(str(round(start*1000)))
                    if pair and pair[0]==text:
                        self.review[start]=pair[1]
            except (OSError,ValueError,TypeError,AttributeError,IndexError):
                self.review={}
        self.ends=[end for _,end,_ in cues]
        self.rows=[[(t,text) for t,_,text in cues],highlights(cues)]
        language="日语 → 中文" if path.with_suffix("").with_suffix(".ja.srt").exists() else "中文"
        self.note.setText(f"{language}    ·    {len(self.rows[0])} 条字幕    ·    右键校对")
        if self.review:
            self.note.setText(f"{language}   ·   {len(self.review)} 句有分歧，右键校对")
        self.progress.hide()
        self.action.hide()
        self.export.setEnabled(True)
        self.switch(self.index)

    def switch(self,index):
        self.index=index
        self.search.setVisible(not index)
        self.language_bar.setVisible(self.japanese and not index)
        self.note.setVisible(not index or not self.rows[0] or not self.progress.isHidden())
        self.key_label.setText("章节大纲" if self.chapters else "关键对白  ·  点击跳转")
        self.overview.setVisible(bool(index and self.overview.toPlainText()))
        self.key_label.setVisible(bool(index and self.rows[1]))
        self.list.clear()
        self.times=[]
        for i,tab in enumerate(self.tabs):
            tab.setChecked(i==index)
        self.action.setText("识别字幕" if not index else "生成内容总结")
        items=self.chapters if index and self.chapters else self.rows[index]
        for i,(start,text) in enumerate(items):
            self.times.append(start)
            time=stamp(start)
            if index and self.chapters:
                end=items[i+1][0] if i+1<len(items) else max(self.duration,self.ends[-1])
                time+=" – "+stamp(end)
            item=QListWidgetItem(text)
            if not index and i<len(self.original_lines):
                item.setData(Qt.UserRole+2,self.original_lines[i])
                if i in self.uncertain:
                    time="◇ "+time
            item.setData(Qt.UserRole+1,time)
            item.setData(Qt.UserRole,start)
            if not index and start in self.review:
                from PySide6.QtGui import QColor
                item.setText("◇ "+item.text())
                item.setForeground(QColor("#FFD48A"))
                item.setToolTip("原音识别："+self.review[start]+"  ·  右键选择或修改")
            else:
                item.setToolTip(text)
            self.list.addItem(item)
        self.active=-2
        self.filter_rows()
        self.changed.emit()

    def set_chapters(self, chapters):
        self.chapters=chapters
        self.markers.emit(chapters)
        if chapters and self.index and self.rows[0]:
            self.switch(1)

    def filter_rows(self):
        term="" if self.index else self.search.text().strip().casefold()
        count=0
        for i in range(self.list.count()):
            item=self.list.item(i)
            matched=term in item.text().casefold() or term in (item.data(Qt.UserRole+2) or "").casefold()
            self.list.item(i).setHidden(not matched)
            count+=int(matched)
        if not self.index and self.rows[0] and self.progress.isHidden():
            hint="中日对照" if self.original_lines else "右键校对"
            if self.uncertain:
                hint=f"◇ {len(self.uncertain)} 条沿用原字幕"
            self.note.setText(f"{count} 条匹配  ·  回车跳转" if term else f"{count} 条字幕  ·  {hint}")
        self.active=-2

    def first_match(self):
        for i in range(self.list.count()):
            if not self.list.item(i).isHidden():
                self.seek.emit(self.times[i])
                return

    def follow(self,t):
        if not self.times or not self.isVisible():
            return
        n=bisect_right(self.times,t)-1
        if not self.index and n>=0 and t>=self.ends[n]:
            n=-1
        if n!=self.active:
            self.active=n
            if n>=0 and self.list.item(n).isHidden():
                n=-1
            self.list.setCurrentRow(n)
            if n>=0 and not self.list.underMouse():
                self.list.scrollToItem(self.list.item(n),QAbstractItemView.PositionAtCenter)

    def document(self,markdown,title):
        lines=[("# " if markdown else "")+title]
        if self.index:
            overview=self.overview.toPlainText()
            if overview and not overview.startswith(("正在","本机未","本地总结暂")):
                lines.extend(["",overview])
            section="章节大纲" if self.chapters else "关键对白"
            lines.extend(["",("## " if markdown else "")+section])
        for i in range(self.list.count()):
            item=self.list.item(i)
            lines.append(("- " if markdown else "")+item.data(Qt.UserRole+1)+"  "+item.text())
        return "\n".join(lines)+"\n"
