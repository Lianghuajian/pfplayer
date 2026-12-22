import os, sys, hashlib, tempfile, shutil
from pathlib import Path
from PySide6.QtCore import Qt, QTimer, QProcess, QSettings
from PySide6.QtWidgets import (QApplication, QWidget, QPushButton, QSlider, QLabel,
    QVBoxLayout, QHBoxLayout, QFileDialog, QStackedWidget, QMessageBox, QComboBox)
from PySide6.QtGui import QShortcut, QKeySequence

ROOT = Path(__file__).resolve().parent
os.environ["PATH"] = str(ROOT/"models") + os.pathsep + os.environ["PATH"]
import mpv

LANG = ("zh-CN", "ja", "dual")
def clock(seconds):
    h, m = divmod(int(seconds or 0), 3600)
    return f"{h:02}:{m//60:02}:{m%60:02}"


class Player(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PFPlayer")
        self.setAcceptDrops(True)
        self.resize(1050, 680)
        self.setMinimumSize(850, 460)
        self.settings = QSettings("pfplayer", "desktop")
        if self.settings.contains("window"):
            self.restoreGeometry(self.settings.value("window"))
        self.setStyleSheet("""
        QWidget {background:#101218;color:#e6eaf4;font:14px 'Microsoft YaHei UI'}
        QPushButton,QComboBox {background:#242836;border-radius:7px;padding:8px 13px}
        QPushButton:hover,QComboBox:hover {background:#374054}
        QPushButton:disabled {color:#8c94a8}
        QPushButton#primary {background:#82e6cb;color:#0c2120;font-weight:bold}
        QPushButton#primary:hover {background:#a5f7dc}
        QSlider::groove:horizontal {height:4px;background:#343a49;border-radius:2px}
        QSlider::sub-page:horizontal {background:#82e6cb}
        QSlider::handle:horizontal {background:white;width:12px;margin:-4px 0;border-radius:6px}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16,12,16,14)
        top = QHBoxLayout()
        layout.addLayout(top)
        self.title = QLabel("PFPlayer")
        top.addWidget(self.title,1)
        self.status = QLabel("")
        top.addWidget(self.status)
        self.digest_target=None
        self.button(top,"对白速览",self.digest)
        self.button(top,"打开文件",self.choose)
        self.stack = QStackedWidget()
        layout.addWidget(self.stack,1)
        welcome = QWidget()
        home = QVBoxLayout(welcome)
        home.addStretch()
        logo = QLabel("▶  PFPlayer")
        logo.setStyleSheet("font:bold 36px 'Segoe UI';color:#82e6cb")
        home.addWidget(logo,0,Qt.AlignCenter)
        home.addWidget(QLabel("拖入本地视频开始播放"),0,Qt.AlignCenter)
        home.addSpacing(16)
        self.button(home,"选择视频",self.choose,True)
        home.setAlignment(home.itemAt(home.count()-1).widget(),Qt.AlignCenter)
        home.addStretch()
        self.stack.addWidget(welcome)
        self.screen = QWidget()
        self.screen.setAttribute(Qt.WA_NativeWindow)
        self.screen.setAttribute(Qt.WA_DontCreateNativeAncestors)
        self.stack.addWidget(self.screen)
        self.engine = mpv.MPV(wid=str(int(self.screen.winId())),config=False,
            input_default_bindings=False, input_vo_keyboard=False, osc=False,
            keep_open="yes",hwdec="auto-safe",sub_auto="no",sub_font="Microsoft YaHei",
            sub_font_size=36,sub_border_size=2)
        self.seek = QSlider(Qt.Horizontal)
        self.seek.setRange(0,10000)
        self.seek.sliderReleased.connect(self.jump)
        self.screen.mouseDoubleClickEvent=lambda e:self.full()
        layout.addWidget(self.seek)
        bar = QHBoxLayout()
        layout.addLayout(bar)
        self.play = self.button(bar,"播放",self.toggle)
        self.time = QLabel("00:00:00 / 00:00:00")
        bar.addWidget(self.time)
        volume = QSlider(Qt.Horizontal)
        volume.setRange(0,100)
        volume.setFixedWidth(80)
        volume.setValue(75)
        self.engine.volume=75
        volume.valueChanged.connect(lambda v:setattr(self.engine,"volume",v))
        bar.addWidget(volume)
        bar.addStretch()
        self.subs = QComboBox()
        self.subs.addItems(["无字幕","简体中文","日文","中日双语"])
        self.subs.activated.connect(self.select_sub)
        bar.addWidget(self.subs)
        self.generate = self.button(bar,"生成中文字幕",self.start,True)
        self.button(bar,"导出",self.save)
        self.button(bar,"全屏",self.full)
        self.video = self.base = self.job = None
        self.tracks = {}
        self.ready = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(200)
        for key,fn in [("Space",self.toggle),("F",self.full),("Escape",self.showNormal),
                       ("Ctrl+O",self.choose),("Right",lambda:self.skip(5)),("Left",lambda:self.skip(-5))]:
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.activated.connect(fn)

    def button(self,layout,label,fn,primary=False):
        b=QPushButton(label)
        b.setFocusPolicy(Qt.NoFocus)
        if primary:
            b.setObjectName("primary")
        b.clicked.connect(fn)
        layout.addWidget(b)
        return b

    def choose(self):
        file,_=QFileDialog.getOpenFileName(self,"打开本地视频")
        if file:
            self.load(Path(file))

    def dragEnterEvent(self,e):
        if e.mimeData().hasUrls() and e.mimeData().urls()[0].isLocalFile():
            e.acceptProposedAction()

    def dropEvent(self,e):
        file=Path(e.mimeData().urls()[0].toLocalFile())
        if file.suffix.lower() in (".srt",".ass",".vtt") and self.ready:
            self.engine.sub_add(str(file),"select")
        else:
            self.load(file)

    def load(self,file):
        if not file.is_file():
            return
        self.digest_target=None
        self.video=file.resolve()
        self.title.setText(self.fontMetrics().elidedText(file.name,Qt.ElideMiddle,410))
        self.stack.setCurrentIndex(1)
        self.ready=False
        self.base=None
        self.tracks.clear()
        self.subs.setCurrentIndex(0)
        self.status.setText("正在打开…")
        self.engine.play(str(self.video))
        self.engine.pause=False

    def tick(self):
        p=self.engine
        if not self.video:
            return
        if not self.ready and p.path and Path(p.path)==self.video and p.duration:
            self.ready=True
            self.status.clear()
            self.base=self.cache_path()
            if self.base.with_suffix(".zh-CN.srt").exists():
                self.select_sub(1)
        self.play.setText("播放" if p.pause else "暂停")
        self.time.setText(clock(p.time_pos)+" / "+clock(p.duration))
        if not self.seek.isSliderDown():
            self.seek.setValue(int((p.percent_pos or 0)*100))

    def toggle(self):
        if self.ready:
            if self.engine.eof_reached:
                self.engine.seek(0,"absolute")
                self.engine.pause=False
            else:
                self.engine.pause=not self.engine.pause

    def full(self):
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def skip(self,seconds):
        if self.ready:
            self.engine.seek(seconds,"relative+exact")

    def jump(self):
        if self.ready:
            self.engine.seek(self.seek.value()/100,"absolute-percent+exact")

    def cache_path(self):
        info=self.video.stat()
        key=f"{self.video}|{info.st_size}|{info.st_mtime_ns}|ja-base-nllb-v1|{self.audio_index()}"
        return ROOT/"build"/"subs"/hashlib.sha256(key.encode()).hexdigest()/"captions"

    def audio_index(self):
        tracks=[t for t in self.engine.track_list if t["type"]=="audio"]
        return next((i for i,t in enumerate(tracks) if t.get("selected")),0)

    def digest(self):
        from digest import show_digest
        if not self.ready:
            self.status.setText("请先打开视频")
            return
        base=self.cache_path()
        if base.with_suffix(".zh-CN.srt").exists():
            self.base=base
            show_digest(self)
        elif not self.job or self.job_target==base:
            self.digest_target=base
            if not self.job:
                self.start()
            self.status.setText("正在听译，完成后显示速览")
        else:
            self.status.setText("请等待上一视频处理完成")

    def start(self):
        if not self.ready or self.job:
            return
        base=self.cache_path()
        if base.with_suffix(".zh-CN.srt").exists():
            self.base=base
            self.select_sub(1)
            self.status.setText("已载入缓存")
            return
        base.parent.mkdir(parents=True,exist_ok=True)
        self.job_target=base
        self.job=QProcess(self)
        self.message="生成失败"
        self.job.setProcessChannelMode(QProcess.MergedChannels)
        self.job.finished.connect(lambda code,_:self.done(base,code))
        self.job.readyReadStandardOutput.connect(self.progress)
        self.generate.setEnabled(False)
        self.status.setText("正在识别日语…")
        python = str(Path(sys.executable).with_name("python.exe")) if os.name == "nt" else sys.executable
        device = "cuda" if os.name == "nt" else "cpu"
        self.job.start(python,["-X","utf8","-u",str(ROOT/"subtitles.py"),str(self.video),
            "--output",str(base),"--device",device,"--track",str(self.audio_index())])

    def progress(self):
        self.message=bytes(self.job.readAllStandardOutput()).decode("utf8","replace").strip()
        self.status.setText(self.message[-32:])

    def done(self,base,code):
        self.job.deleteLater()
        self.job=None
        self.generate.setEnabled(True)
        pending=self.digest_target
        self.digest_target=None
        if code:
            self.status.setText(getattr(self,"message","生成失败")[-38:])
        elif self.ready and self.cache_path()==base:
            self.base=base
            self.select_sub(1)
            self.status.setText("中文字幕已就绪")
            if pending==base:
                self.digest()
        else:
            self.status.setText("上一视频的字幕已缓存")

    def select_sub(self,index):
        if not index:
            self.engine.sid="no"
        elif self.base and (path:=self.base.with_suffix("."+LANG[index-1]+".srt")).exists():
            if index not in self.tracks:
                self.engine.sub_add(str(path),"select")
                self.tracks[index]=self.engine.sid
            else:
                self.engine.sid=self.tracks[index]
        else:
            self.status.setText("请先生成字幕")
            index=0
            self.engine.sid="no"
        self.subs.setCurrentIndex(index)

    def save(self):
        if not self.base or not self.subs.currentIndex():
            self.status.setText("请先选择生成的字幕")
            return
        suffix="."+LANG[self.subs.currentIndex()-1]+".srt"
        file,_=QFileDialog.getSaveFileName(self,"导出字幕",str(self.video.with_suffix(suffix)),"字幕 (*.srt)")
        if file:
            try:
                with self.base.with_suffix(suffix).open("rb") as src, open(file,"xb") as dest:
                    shutil.copyfileobj(src,dest)
                self.status.setText("已导出")
            except OSError as error:
                QMessageBox.warning(self,"导出失败",str(error))

    def closeEvent(self,event):
        if self.job:
            if QMessageBox.question(self,"退出","取消正在生成的字幕并退出？") != QMessageBox.Yes:
                event.ignore()
                return
            self.job.finished.disconnect()
            self.job.kill()
            self.job.waitForFinished(3000)
        self.timer.stop()
        self.settings.setValue("window",self.saveGeometry())
        self.engine.terminate()
        event.accept()


if __name__=="__main__":
    app=QApplication(sys.argv)
    window=Player()
    window.show()
    if len(sys.argv)>1:
        window.load(Path(sys.argv[1]))
    sys.exit(app.exec())
