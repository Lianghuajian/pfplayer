import re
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


from sidebar import Sidebar
from local_summary import LocalSummary
from film_translation import FilmTranslation, destination, complete, import_srt
from quality import Quality, LABELS as QUALITY_LABELS
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QStyle


from PySide6.QtWidgets import QMenu, QToolTip
from PySide6.QtGui import QCursor


class Track(QSlider):
    duration = 0

    def __init__(self):
        super().__init__(Qt.Horizontal)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.NoFocus)
        self.setMinimumHeight(20)

    def at(self, event):
        return QStyle.sliderValueFromPosition(0, self.maximum(),
            round(event.position().x()) - 6, max(1, self.width()-12))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.setSliderDown(True)
            self.setValue(self.at(event))

    def mouseMoveEvent(self, event):
        value = self.at(event)
        if self.isSliderDown():
            self.setValue(value)
        if self.duration:
            QToolTip.showText(event.globalPosition().toPoint(),
                              clock(self.duration*value/self.maximum()), self)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.setSliderDown(False)
            QToolTip.hideText()

    def wheelEvent(self, event):
        event.ignore()


from PySide6.QtGui import QPainter, QLinearGradient, QColor, QIcon, QPixmap
from PySide6.QtCore import QSize, QPoint, QByteArray
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtCore import QRectF, QPropertyAnimation, QEvent
from cinema import Timeline, ResizeFrame
from PySide6.QtCore import QVariantAnimation, QEasingCurve
from PySide6.QtWidgets import QSizePolicy

GLYPHS = {
    "file":"M5 2h9l5 5v15H5Z M14 2v6h5 M9 12h6m-6 4h6",
    "quality":"M13 4H4a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6 M5 16l4-5 4 4 2-2 4 3 M18 1q0 5 5 5-5 0-5 5 0-5-5-5 5 0 5-5Z",
    "download":"M12 3v12m-5-5 5 5 5-5 M4 16v5h16v-5",
    "gear":"M9 3l1-1h4l1 3 3 1 3 1 1 4-2 2 1 4-3 3-3-1-2 3H9l-1-3-4-1-2-4 2-3-1-4 4-1Z M15.5 12a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0",
    "pin":"M8 3h8l-1 8 4 4H5l4-4Z M12 15v6",
    "pip":"M3 18V5h18v4 M11 12h10v8H11Z",
    "back":"M9 4H3v6m0-6 8 8 M12 13h9v7h-9Z",
    "min":"M4 12h16", "max":"M5 5h14v14H5Z",
    "restore":"M8 8V4h12v12h-4 M4 8h12v12H4Z",
    "close":"M5 5l14 14M19 5L5 19",
    "play":"M6 4v16l13-8Z",
    "pause":"M8 5v14M16 5v14",
    "volume":"M3 9h4l5-5v16l-5-5H3Z M16 8q4 4 0 8 M19 5q7 7 0 14",
    "mute":"M3 9h4l5-5v16l-5-5H3Z M16 9l6 6m0-6-6 6",
    "rotate":"M4 9V6h11a5 5 0 0 1 5 5v3m-4-4 4 4 3-4 M4 12h10v9H4Z",
    "captions":"M2 5h20v14H2Z M6 11h3m3 0h6M6 15h7m3 0h2",
    "summary":"M3 7h7M3 13h10M3 19h16 M17 2q0 5 5 5-5 0-5 5 0-5-5-5 5 0 5-5Z",
    "panel":"M2 4h20v16H2Z M15 4v16 M10 9l-3 3 3 3",
    "collapse":"M2 4h20v16H2Z M15 4v16 M7 9l3 3-3 3",
    "full":"M3 9V4h6m6 0h6v5m0 6v5h-6m-6 0H3v-5",
    "exit":"M9 4v5H3m18 0h-6V4m0 16v-5h6M3 15h6v5",
    "prev":"M5 5v14h1V5Z M18 5 7 12l11 7Z",
    "next":"M19 5v14h-1V5Z M6 5l11 7-11 7Z",
    "more":"M5 12h.2M12 12h.2M19 12h.2",
}


VIDEO_TYPES = set(".mp4 .mkv .mov .avi .webm .m4v .flv .wmv .ts .m2ts .mpg .mpeg .3gp .rmvb .vob .mts .ogv .asf .f4v .divx".split())


def neighbors(video):
    def order(path):
        return tuple(int(x) if i % 2 else x for i,x in enumerate(re.split(r"(\d+)",path.name.casefold())))
    try:
        files = sorted((f for f in video.parent.iterdir()
                        if (f == video or f.suffix.lower() in VIDEO_TYPES) and f.is_file()),
                       key=lambda f:(order(f), f.name))
        index = files.index(video)
    except (OSError, ValueError):
        return None, None
    return (files[index-1] if index else None,
            files[index+1] if index+1 < len(files) else None)


def glyph(name):
    width=3.5 if name in ("pause","more") else 1.8
    fill="white" if name in ("play","prev","next") else "none"
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path fill="{fill}" stroke="white" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round" d="{GLYPHS[name]}"/></svg>'
    if name in ("captions","summary"):
        svg=svg.replace('stroke="white"', 'stroke="#76d7ff"')
    pix=QPixmap(64,64)
    pix.fill(Qt.transparent)
    painter=QPainter(pix)
    QSvgRenderer(QByteArray(svg.encode())).render(painter)
    painter.end()
    return QIcon(pix)


class Strip(QWidget):
    # Owned windows keep the controls above mpv's native video surface.
    def __init__(self,owner,top):
        super().__init__(owner,Qt.Tool|Qt.FramelessWindowHint|Qt.WindowDoesNotAcceptFocus)
        self.top=top
        self.fade=QPropertyAnimation(self,b"windowOpacity")
        self.fade.setDuration(220)
        self.fade.finished.connect(self.fade_end)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setStyleSheet("""
            QLabel,QPushButton,QComboBox,QSlider {background:transparent;color:rgba(255,255,255,217);border:0}
            QPushButton,QComboBox {padding:0;font-weight:500;border-radius:16px}
            QPushButton:hover,QComboBox:hover,QPushButton:checked {background:rgba(255,255,255,28);color:white}
            QPushButton[entry="true"] {background:rgba(56,189,248,31);border:1px solid rgba(56,189,248,89);color:#d3efff;padding:0 10px;font-size:13px}
            QPushButton[entry="true"]:hover {background:rgba(56,189,248,55)}
            QPushButton[entry="true"]:checked {background:rgba(56,189,248,85);border:1px solid #38bdf8;color:white}
            QPushButton#play {background:rgba(255,255,255,38);border:1px solid rgba(255,255,255,31);border-radius:20px}
            QPushButton#play:hover {background:#ff8a00}
            QPushButton#quality:checked {background:rgba(255,138,0,75);border:1px solid rgba(255,160,44,150)}
            QPushButton#pin:checked {background:rgba(255,138,0,110)}
            QPushButton#close:hover {background:#E81123}
            QComboBox::drop-down {width:0;border:0}
            QSlider::groove:horizontal {height:4px;background:rgba(255,255,255,80)}
            QSlider::sub-page:horizontal {background:#ff8a00}
            QSlider::handle:horizontal {width:12px;background:white;margin:-5px 0;border-radius:6px}
        """)

    def fade_end(self):
        if self.windowOpacity()<.01:
            self.hide()
            if not self.top and self.parent().ready:
                self.parent().engine.sub_pos=100
                self.parent().subtitle_position=100

    def reveal(self):
        if self.fade.state()==QPropertyAnimation.Running and self.fade.endValue()==1.0:
            return
        self.fade.stop()
        self.fade.setDuration(105)
        self.show()
        if self.windowOpacity()<1:
            self.fade.setStartValue(self.windowOpacity())
            self.fade.setEndValue(1.)
            self.fade.start()

    def dismiss(self):
        if self.isHidden() or (self.fade.state()==QPropertyAnimation.Running and self.fade.endValue()==0.):
            return
        self.fade.stop()
        self.fade.setDuration(220)
        self.fade.setStartValue(self.windowOpacity())
        self.fade.setEndValue(0.)
        self.fade.start()

    def paintEvent(self,event):
        with QPainter(self) as p:
            if self.top:
                grad=QLinearGradient(0,0,0,self.height())
                grad.setColorAt(0,QColor(0,0,0,153))
                grad.setColorAt(1,QColor(0,0,0,0))
                p.fillRect(self.rect(),grad)
            else:
                p.setRenderHint(QPainter.Antialiasing)
                p.setBrush(QColor(20,22,26,217))
                p.setPen(QColor(255,255,255,31))
                p.drawRoundedRect(QRectF(self.rect()).adjusted(.5,.5,-.5,-.5),12,12)

    def mousePressEvent(self,event):
        owner=self.parent()
        e=owner.edge(owner.mapFromGlobal(event.globalPosition().toPoint()))
        if e and not owner.isMaximized() and not owner.isFullScreen():
            owner.windowHandle().startSystemResize(e)
        elif self.top and event.button()==Qt.LeftButton:
            self.parent().windowHandle().startSystemMove()

    def mouseDoubleClickEvent(self,event):
        if self.top:
            self.parent().maximize()


class Player(QWidget):
    menuRequested = Signal()
    volumeStep = Signal(int)
    clickedVideo = Signal()

    def __init__(self):
        super().__init__()
        self.setWindowTitle("PFPlayer")
        self.setWindowIcon(QIcon(str(ROOT/"assets/pf.svg")))
        self.setWindowFlag(Qt.FramelessWindowHint)
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.resize(1050, 680)
        self.setMinimumSize(850, 460)
        self.settings = QSettings("pfplayer", "desktop")
        if self.settings.contains("window"):
            self.restoreGeometry(self.settings.value("window"))
        self.setStyleSheet("""
        QMenu {padding:5px;border:1px solid #374054}
        QMenu::item {padding:7px 18px}
        QMenu::item:selected {background:#374054}
        QWidget {background:black;color:#e6eaf4;font:14px 'Microsoft YaHei UI'}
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
        layout.setContentsMargins(0,0,0,0)
        top = QHBoxLayout()
        self.header = Strip(self,True)
        self.header.setLayout(top)
        top.setContentsMargins(14,4,12,8)
        top.setSpacing(3)
        self.icon_button(top,"file","打开视频 (Ctrl+O)",self.choose)
        self.title = QLabel("PFPlayer")
        top.addWidget(self.title,1)
        self.status = QLabel("")
        top.addWidget(self.status)
        self.title.setStyleSheet("font-size:13px;font-weight:500")
        self.title.setMinimumWidth(0)
        self.title.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.title.setTextFormat(Qt.PlainText)
        self.status.setMaximumWidth(260)
        self.status.setStyleSheet("font-size:12px;color:rgba(255,255,255,180)")
        self.mini=False
        self.pin=self.icon_button(top,"pin","窗口置顶",self.pin_window)
        self.pin.setCheckable(True)
        self.icon_button(top,"min","最小化",self.showMinimized)
        self.max_btn=self.icon_button(top,"max","最大化或还原",self.maximize)
        self.icon_button(top,"close","关闭",self.close)
        self.rail=Sidebar()
        self.film=FilmTranslation(self)
        self.source_base=None
        self.external_ja=False
        self.film.done.connect(self.film_done)
        self.film.status.connect(self.rail.precise.setText)
        self.film.error.connect(self.film_error)
        self.rail.quick.clicked.connect(self.use_quick)
        self.rail.precise.clicked.connect(self.use_film)
        self.local_summary=LocalSummary(self)
        self.local_summary.display.connect(self.rail.show_summary)
        self.local_summary.outline.connect(self.rail.set_chapters)
        for b,name in ((self.rail.close_button,"close"),(self.rail.export,"download"),(self.rail.mode,"panel")):
            b.setIcon(glyph(name))
            b.setIconSize(QSize(17,17))
        self.rail.dismiss.connect(lambda:self.set_panel(False))
        self.rail.modeChanged.connect(self.set_overlay)
        self.rows_pending=False
        self.rail.seek.connect(self.go_to)
        self.rail.edit.connect(self.correct)
        self.rail.action.clicked.connect(self.start)
        self.rail.export.clicked.connect(self.save)
        self.stack = QStackedWidget()
        center=QHBoxLayout()
        center.setSpacing(0)
        layout.addLayout(center,1)
        center.addWidget(self.stack,1)
        self.stack.setAttribute(Qt.WA_NativeWindow)
        self.rail.setParent(self)
        self.rail.setAttribute(Qt.WA_NativeWindow)
        self.rail.hide()
        self.opened=False
        self.panel_width=0
        self.overlay=self.settings.value("overlay",False,type=bool)
        self.rail.mode.setChecked(self.overlay)
        self.slide=QVariantAnimation(self)
        self.slide.setDuration(230)
        self.slide.setEasingCurve(QEasingCurve.OutCubic)
        self.slide.valueChanged.connect(self.position_panel)
        self.slide.finished.connect(self.finish_panel)
        welcome = QWidget()
        home = QVBoxLayout(welcome)
        home.addStretch()
        mark = QLabel()
        mark.setPixmap(self.windowIcon().pixmap(80,80))
        home.addWidget(mark,0,Qt.AlignCenter)
        logo = QLabel("PFPlayer")
        logo.setStyleSheet("font:bold 30px 'Segoe UI';color:white")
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
        self.stack.resizeEvent=lambda event:self.align_controls() if self.slide.state()!=QVariantAnimation.Running else None
        self.engine = mpv.MPV(wid=str(int(self.screen.winId())),config=False,
            input_default_bindings=False, input_vo_keyboard=True, input_cursor=True, window_dragging=False, osc=False,
            cache="yes",cache_secs=20,demuxer_max_bytes=67108864,
            keep_open="yes",hwdec="auto-safe",sub_auto="no",sub_font="Microsoft YaHei",
            sub_font_size=36,sub_border_size=2)
        self.seek = Timeline(self)
        self.rail.markers.connect(self.update_markers)
        self.buffer_tick=0
        self.seek.setAccessibleName("播放进度")
        self.seek.setRange(0,10000)
        self.seek.sliderReleased.connect(self.jump)
        self.clickTimer=QTimer(self)
        self.clickTimer.setSingleShot(True)
        self.clickTimer.timeout.connect(self.toggle)
        self.clickedVideo.connect(self.click_video)
        self.engine.register_key_binding("MBTN_LEFT",lambda state,*args:
            self.clickedVideo.emit() if state[0] in "dp" else None)
        self.menuRequested.connect(self.video_menu)
        self.volumeStep.connect(self.adjust_volume)
        for key, action in (("MBTN_RIGHT", self.menuRequested.emit),
                            ("WHEEL_UP", lambda: self.volumeStep.emit(5)),
                            ("WHEEL_DOWN", lambda: self.volumeStep.emit(-5))):
            self.engine.register_key_binding(key, lambda state,*args,fn=action:
                fn() if state[0] in "dp" else None)
        self.screen.mousePressEvent=self.video_press
        self.screen.wheelEvent=lambda e:self.adjust_volume(5 if e.angleDelta().y()>0 else -5)
        self.screen.mouseDoubleClickEvent=self.screen.mousePressEvent
        self.footer=Strip(self,False)
        bottom=QVBoxLayout(self.footer)
        bottom.setContentsMargins(14,3,14,7)
        bottom.setSpacing(0)
        bottom.addWidget(self.seek)
        bar=QHBoxLayout()
        self.bar=bar
        bar.setSpacing(5)
        bottom.addLayout(bar)
        self.play=self.icon_button(bar,"play","播放",self.toggle)
        self.play.setFixedSize(40,40)
        self.navigation=[]
        for i,(icon,label) in enumerate((("prev","上一个视频"),("next","下一个视频"))):
            b=self.icon_button(bar,icon,label,lambda checked=False,n=i:self.navigate(n))
            b.setIconSize(QSize(18,18))
            b.setEnabled(False)
            self.navigation.append(b)
        bar.insertWidget(0,self.navigation[0])
        self.volbox=QWidget()
        self.volbox.setSizePolicy(QSizePolicy.Maximum,QSizePolicy.Fixed)
        self.volbox.setStyleSheet("background:transparent")
        volrow=QHBoxLayout(self.volbox)
        volrow.setContentsMargins(0,0,0,0)
        volrow.setSpacing(0)
        self.speaker=self.icon_button(volrow,"volume","音量 · 点击静音",self.open_sound)
        bar.addWidget(self.volbox)
        self.paused=None
        self.update_icon(True)
        self.time = QLabel("00:00:00 / 00:00:00")
        self.time.setStyleSheet("font:12px Consolas;color:rgba(255,255,255,217)")
        bar.addWidget(self.time)
        self.volume = Track()
        self.volume.setRange(0,200)
        self.volume.setAccessibleName("音量")
        self.volume.setFocusPolicy(Qt.NoFocus)
        self.volume.setSizePolicy(QSizePolicy.Fixed,QSizePolicy.Fixed)
        self.volume.setMinimumWidth(0)
        self.volume.setMaximumWidth(0)
        volrow.addWidget(self.volume)
        self.volbox.installEventFilter(self)
        self.volanim=QPropertyAnimation(self.volume,b"maximumWidth")
        self.volanim.setDuration(175)
        self.volanim.valueChanged.connect(lambda n:self.volbox.setFixedWidth(32+int(n)))
        self.volbox.setFixedWidth(32)
        self.last_volume=100
        self.boosted=False
        self.gain_timer=QTimer(self)
        self.gain_timer.setSingleShot(True)
        self.gain_timer.timeout.connect(self.apply_volume)
        self.volume.setValue(self.settings.value("volume",100,type=int))
        self.volume.valueChanged.connect(self.set_volume)
        self.set_volume(self.volume.value())
        bar.addStretch()
        self.subs = QComboBox(self)
        self.subs.hide()
        self.subs.addItems(["无字幕","简体中文","日文","中日双语"])
        self.subs.activated.connect(self.choose_sub)
        self.requested=False
        self.preview_id=None
        self.preview_dir=None
        self.subs.setEnabled(False)

        self.speed=QComboBox(self)
        self.speed.hide()
        for rate in (1,1.25,1.5,1.75,2,2.5,3,3.5,4,4.5,5,5.5,6,6.5,7,7.5,8):
            self.speed.addItem("1.0x" if rate==1 else f"{rate:g}x",rate)
        self.speed.currentIndexChanged.connect(self.set_speed)
        self.rate_button=self.button(bar,"1.0x",self.choose_speed)
        self.rate_button.setFixedSize(48,32)
        self.rate_button.setToolTip("播放速度")
        self.percent=None
        self.drawer=self.button(bar,"全文字幕",lambda:self.toggle_sidebar(0))
        self.summary=self.button(bar,"内容总结",lambda:self.toggle_sidebar(1))
        for button,icon,tip in ((self.drawer,"captions","全文字幕 · 按时间定位对白"),
                                (self.summary,"summary","内容总结 · 本地概括全文，点击关键对白跳转")):
            button.setProperty("entry",True)
            button.setCheckable(True)
            button.setIcon(glyph(icon))
            button.setIconSize(QSize(19,19))
            button.setFixedHeight(34)
            button.setAccessibleName(button.text())
            button.setToolTip(tip)
        self.rail.changed.connect(self.sync_panel)
        self.divider=QWidget()
        self.divider.setFixedSize(1,20)
        self.divider.setStyleSheet("background:rgba(255,255,255,31)")
        bar.addWidget(self.divider)
        self.quality=Quality(self.engine)
        self.quality_button=self.icon_button(bar,"quality","画质增强",self.quality_menu)
        self.quality_button.setCheckable(True)
        last=self.settings.value("lastQuality","cinema")
        self.last_quality=last if last in ("portrait","cinema") else "cinema"
        saved=self.settings.value("qualityMode","off")
        self.set_quality(saved if saved in QUALITY_LABELS else "off",notify=False)
        self.pip=self.icon_button(bar,"pip","画中画",self.toggle_mini)
        self.generate=self.rail.action
        self.generate.setEnabled(False)
        self.more=self.icon_button(bar,"gear","播放器设置",self.video_menu)
        self.full_button=self.icon_button(bar,"full","全屏 (F)",self.full)
        self.was_maximized=False
        self.idle=QTimer(self)
        self.idle.setSingleShot(True)
        self.idle.setTimerType(Qt.PreciseTimer)
        self.idle.timeout.connect(self.hide_controls)
        self.cursor_pos=None
        self.pointer_zone=None
        self.play_anchor=None
        self.pointer_timer=QTimer(self)
        self.pointer_timer.setInterval(40)
        self.pointer_timer.timeout.connect(self.watch_pointer)
        self.seek.sliderPressed.connect(self.hold_controls)
        self.volume.sliderPressed.connect(self.hold_controls)
        self.volume.sliderReleased.connect(self.show_dock)
        self.menu_closed=QTimer(self)
        self.menu_closed.setSingleShot(True)
        self.menu_closed.timeout.connect(self.show_dock)
        self.menu=QMenu(self)
        self.menu.aboutToHide.connect(lambda:self.menu_closed.start(0))
        self.rim=ResizeFrame(self)
        self.video = self.base = self.job = None
        self.tracks = {}
        self.ready = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(100)
        for key,fn in [("Up",lambda:self.adjust_volume(5)),
                       ("Down",lambda:self.adjust_volume(-5)),
                       ("V",self.toggle_quality),("Space",self.toggle),("F",self.full),("Escape",self.exit_full),
                       ("R",lambda:self.rotate(90)),("Shift+R",lambda:self.rotate(-90)),
                       ("Ctrl+R",lambda:self.rotate(0)),
                       ("Ctrl+O",self.choose),("Right",lambda:self.skip(5)),("Left",lambda:self.skip(-5))]:
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.activated.connect(fn)

    def icon_button(self,layout,name,label,fn):
        b=self.button(layout,"",fn)
        b.setObjectName(name)
        b.setCursor(Qt.PointingHandCursor)
        b.setIcon(glyph(name))
        size=16 if layout==self.header.layout() else 20
        b.setIconSize(QSize(size,size))
        b.setFixedSize(32,32)
        b.setAccessibleName(label)
        b.setToolTip(label)
        return b

    def maximize(self):
        if self.isFullScreen():
            self.exit_full()
        elif self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def pin_window(self,checked):
        if self.windowHandle():
            self.windowHandle().setFlag(Qt.WindowStaysOnTopHint,checked)
        self.pin.setChecked(checked)
        self.pin.setToolTip("取消置顶" if checked else "窗口置顶")

    def toggle_mini(self):
        if not self.mini:
            self.saved_window=(self.saveGeometry(),self.pin.isChecked(),self.opened)
            available=self.windowHandle().screen().availableGeometry()
            self.set_panel(False,instant=True)
            self.mini=True
            self.showNormal()
            self.setMinimumSize(360,210)
            self.setGeometry(available.right()-505,available.bottom()-295,480,270)
            self.pin_window(True)
            self.pip.setIcon(glyph("back"))
            self.pip.setToolTip("返回播放器")
        else:
            geometry,pinned,rail=self.saved_window
            self.mini=False
            self.setMinimumSize(850,460)
            self.restoreGeometry(geometry)
            self.pin_window(pinned)
            self.set_panel(rail,instant=True)
            self.sync_panel()
            self.pip.setIcon(glyph("pip"))
            self.pip.setToolTip("画中画")
        self.full_button.setIcon(glyph("exit" if self.isFullScreen() else "full"))
        self.align_controls()
        self.show_controls()

    def eventFilter(self,obj,event):
        if obj is getattr(self,"volbox",None) and event.type() in (QEvent.Enter,QEvent.Leave):
            expand=event.type()==QEvent.Enter
            if not self.mini and self.width()-self.panel_width<610:
                self.rate_button.setVisible(not expand)
                self.bar.activate()
            self.volanim.stop()
            self.volanim.setStartValue(self.volume.maximumWidth())
            self.footer.layout().activate()
            space=self.dock_width()-self.footer.minimumSizeHint().width()+self.volume.maximumWidth()
            self.volanim.setEndValue(min(90,max(12,space-4)) if expand else 0)
            self.volanim.start()
        return super().eventFilter(obj,event)

    def open_sound(self):
        if self.volume.value():
            self.last_volume=self.volume.value()
            self.volume.setValue(0)
        else:
            self.volume.setValue(self.last_volume)

    def dock_width(self):
        return min(1280,self.width()-self.panel_width-(20 if self.mini else 48))

    def align_controls(self):
        if not hasattr(self,"full_button"):
            return
        if hasattr(self,"rim"):
            self.rim.sync()
        origin=self.mapToGlobal(QPoint(0,0))
        self.header.setGeometry(origin.x(),origin.y(),self.width(),44)
        self.rail.setGeometry(self.width()-self.panel_width,44,340,self.height()-44)
        self.status.setVisible(not self.mini)
        w=self.width()-self.panel_width
        compact=w<820
        tiny=w<680
        self.entry_labels()
        if self.volume.maximumWidth() and (not self.volbox.underMouse() or self.footer.minimumSizeHint().width()>self.dock_width()):
            self.volanim.stop()
            self.volume.setMaximumWidth(0)
            self.volbox.setFixedWidth(32)
        for b in (self.drawer,self.summary):
            b.setVisible(not self.mini)
        for b in self.navigation:
            b.setVisible(not self.mini or w>=435)
        self.max_btn.setVisible(not self.mini)
        self.pin.setVisible(not self.mini)
        self.rate_button.setVisible(not self.mini and not (w<610 and self.volbox.underMouse()))
        self.full_button.setVisible(not self.mini)
        self.divider.setVisible(not self.mini and not tiny)
        self.quality_button.setVisible(not self.mini and w>=910)
        self.time.setVisible(not tiny)
        self.bar.setSpacing(1 if tiny else 2 if compact else 7)
        self.rate_button.setFixedWidth(46 if compact else 52)
        self.time.setFixedWidth(65 if compact else 132)
        dock_width=self.dock_width()
        self.footer.setGeometry(origin.x()+(w-dock_width)//2,origin.y()+self.height()-(88 if self.mini else 100),dock_width,80)
        if getattr(self,"video",None) and self.footer.isVisible():
            self.place_subtitles()

    def place_subtitles(self):
        position=max(60,100-round(10800/max(1,self.stack.height())))
        if getattr(self,"subtitle_position",None)!=position:
            self.engine.sub_pos=position
            self.subtitle_position=position

    def moveEvent(self,event):
        self.align_controls()

    def resizeEvent(self,event):
        self.align_controls()

    def showEvent(self,event):
        self.pointer_timer.start()
        self.show_controls()

    def hideEvent(self,event):
        self.pointer_timer.stop()
        self.idle.stop()
        self.rim.hide()
        self.header.hide()
        self.footer.hide()

    def changeEvent(self,event):
        if event.type()==event.Type.WindowStateChange and hasattr(self,"footer"):
            self.max_btn.setIcon(glyph("restore" if self.isMaximized() or self.isFullScreen() else "max"))
            if self.isMinimized():
                self.header.hide()
                self.footer.hide()
            else:
                self.show_controls()
        super().changeEvent(event)

    def edge(self,pos):
        e=Qt.Edge(0)
        if pos.x()<5: e|=Qt.LeftEdge
        if pos.x()>=self.width()-5: e|=Qt.RightEdge
        if pos.y()<5: e|=Qt.TopEdge
        if pos.y()>=self.height()-5: e|=Qt.BottomEdge
        return e

    def mouseMoveEvent(self,event):
        e=self.edge(event.position())
        self.setCursor(Qt.SizeHorCursor if e & (Qt.LeftEdge|Qt.RightEdge) else Qt.SizeVerCursor if e else Qt.ArrowCursor)

    def mousePressEvent(self,event):
        e=self.edge(event.position())
        if e and event.button()==Qt.LeftButton:
            self.windowHandle().startSystemResize(e)

    def button(self,layout,label,fn,primary=False):
        b=QPushButton(label)
        b.setCursor(Qt.PointingHandCursor)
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
            self.requested=False
            self.engine.sub_visibility=True
            self.engine.sub_add(str(file),"select")
        else:
            self.load(file)

    def refresh_navigation(self):
        self.targets=neighbors(self.video)
        for button,target in zip(self.navigation,self.targets):
            button.setEnabled(target is not None)
            button.setToolTip(button.accessibleName()+" · "+(target.name if target else "没有更多视频"))

    def navigate(self,index):
        target=self.targets[index]
        if target and target.is_file():
            self.load(target)
        else:
            self.refresh_navigation()

    def load(self,file):
        if not file.is_file():
            return
        self.clickTimer.stop()
        self.film.cancel()
        self.source_base=None
        self.external_ja=False
        self.engine.video_rotate=0
        self.seek.bubble.cancel()
        self.seek.bubble.cache.clear()
        self.seek.ranges=[]
        self.seek.duration=0
        self.seek.setValue(0)
        self.percent=None
        self.entry_labels()
        self.rail.progress.setValue(0)
        self.local_summary.reset()
        self.rail.reset()
        self.rows_pending=False
        self.preview_id=None
        self.requested=self.opened
        self.subs.setEnabled(False)
        for i in range(2,4):
            self.subs.model().item(i).setEnabled(False)
        self.video=file.resolve()
        self.refresh_navigation()
        self.title.setText(self.fontMetrics().elidedText(file.name,Qt.ElideMiddle,410))
        self.title.setToolTip(file.name)
        self.stack.setCurrentIndex(1)
        self.ready=False
        self.generate.setEnabled(False)
        self.base=None
        self.tracks.clear()
        self.subs.setCurrentIndex(0)
        self.status.setText("正在打开…")
        self.show_controls()
        self.engine.play(str(self.video))
        self.engine.pause=False

    def tick(self):
        p=self.engine
        if not self.video:
            return
        if not self.ready:
            current_path=p.path
            duration=p.duration
            if not current_path or Path(current_path)!=self.video or not duration:
                return
            self.ready=True
            self.show_controls()
            self.seek.duration=duration
            self.quality.configure()
            self.generate.setEnabled(not self.job)
            self.subs.setEnabled(True)
            self.status.clear()
            self.base=self.cache_path()
            if self.base.with_suffix(".zh-CN.srt").exists():
                self.activate_captions()
            elif self.requested or self.opened:
                self.request_chinese()
        self.quality.monitor()
        self.update_icon(p.pause or p.eof_reached)
        pos=p.time_pos or 0
        self.rail.follow(pos)
        if self.footer.isVisible() and self.buffer_tick%5==0:
            state=p.demuxer_cache_state or {}
            self.seek.ranges=state.get("seekable-ranges",[])
            self.seek.update()
        self.buffer_tick+=1
        if self.seek.isSliderDown():
            pos=self.seek.duration*self.seek.value()/self.seek.maximum()
        def stamp(t):
            text=clock(t)
            return text[3:] if text.startswith("00:") else text
        self.time.setText(stamp(pos)+" / "+stamp(p.duration) if self.width()-self.panel_width>=820 else stamp(pos))
        if not self.seek.isSliderDown():
            self.seek.setValue(round(pos*10000/self.seek.duration) if self.seek.duration else 0)

    def toggle(self):
        self.show_dock()
        if self.ready:
            if self.engine.eof_reached:
                self.engine.seek(0,"absolute")
                self.engine.pause=False
            else:
                self.engine.pause=not self.engine.pause

    def full(self):
        if self.mini:
            self.toggle_mini()
            return
        if self.isFullScreen():
            self.exit_full()
        else:
            self.was_maximized=self.isMaximized()
            self.showFullScreen()
            self.full_button.setIcon(glyph("exit"))
            self.show_controls()

    def exit_full(self):
        if self.mini:
            self.toggle_mini()
            return
        if self.isFullScreen():
            self.showMaximized() if self.was_maximized else self.showNormal()
            self.full_button.setIcon(glyph("full"))
            self.show_controls()

    def zone_at(self,pos):
        point=self.mapFromGlobal(pos)
        if not self.rect().contains(point):
            return "outside"
        if point.y()<44:
            return "title"
        if point.x()>=self.width()-self.panel_width:
            return "sidebar"
        if self.footer.geometry().adjusted(-6,-10,6,0).contains(pos) or point.y()>=self.height()-24:
            return "bottom"
        return "video"

    def watch_pointer(self):
        # Native mpv consumes move events. Sample logical pixels independently of playback rate.
        if not self.video or self.isMinimized():
            return
        pos=QCursor.pos()
        if self.cursor_pos==pos:
            return
        zone=self.zone_at(pos)
        previous=self.pointer_zone
        moved=self.cursor_pos is None or (pos-self.cursor_pos).manhattanLength()>=9
        if zone==previous and not moved:
            return
        self.cursor_pos=pos
        self.pointer_zone=zone
        self.play_anchor=None
        if zone in ("outside","sidebar"):
            if previous not in ("outside","sidebar") and self.idle.isActive():
                self.idle.start(900)
            return
        if self.seek.isSliderDown() or self.volume.isSliderDown() or self.menu.isVisible():
            return
        if zone=="bottom":
            self.show_dock()
        elif zone=="title":
            self.show_controls()
        elif previous!="outside" or moved:
            self.show_controls()

    def hold_controls(self):
        self.show_dock()
        self.idle.stop()

    def show_dock(self):
        self.show_controls(title=False)

    def show_controls(self,title=True):
        if not self.isVisible() or self.isMinimized():
            return
        self.cursor_pos=QCursor.pos()
        self.pointer_zone=self.zone_at(self.cursor_pos)
        if (title and self.header.isHidden()) or self.footer.isHidden():
            self.align_controls()
        if title or not self.video:
            self.header.reveal()
        if self.video:
            if self.footer.isHidden() or self.footer.windowOpacity()<1:
                self.place_subtitles()
            self.footer.reveal()
        self.idle.start(3000)

    def hide_controls(self):
        if not self.ready or self.isMinimized() or not self.isVisible():
            return
        if self.seek.isSliderDown() or self.volume.isSliderDown() or self.menu.isVisible():
            return
        pos=QCursor.pos()
        over_title=self.header.isVisible() and self.header.geometry().contains(pos)
        over_dock=self.footer.isVisible() and self.footer.geometry().contains(pos)
        just_played=self.play_anchor is not None and (pos-self.play_anchor).manhattanLength()<9
        if QApplication.activePopupWidget() or QApplication.mouseButtons():
            self.idle.start(350)
            return
        if not over_title:
            self.header.dismiss()
        if not self.paused and (not over_dock or just_played):
            self.footer.dismiss()
        if over_title or (over_dock and not just_played):
            self.idle.start(350)

    def video_press(self,event):
        if event.button()==Qt.LeftButton:
            self.click_video()
        elif event.button()==Qt.RightButton:
            self.video_menu()

    def adjust_volume(self,step):
        self.volume.setValue(self.volume.value()+step)
        self.show_dock()

    def rotate(self,delta):
        if self.ready:
            angle=(self.engine.video_rotate+delta)%360 if delta else 0
            self.engine.video_rotate=angle
            self.engine.show_text(f"旋转 {angle}°" if angle else "原始方向",900)

    def toggle_quality(self):
        self.set_quality(self.last_quality if self.quality.mode=="off" else "off")

    def set_quality(self,mode,notify=True):
        try:
            self.quality.set(mode)
        except (ValueError,TypeError,RuntimeError,OSError,SystemError):
            self.status.setText("当前渲染器无法启用此增强模式")
            notify=False
        active=self.quality.mode
        if active!="off":
            self.last_quality=active
            self.settings.setValue("lastQuality",active)
        self.settings.setValue("qualityMode",active)
        label="画质增强 · "+QUALITY_LABELS[active]
        if active!="off" and not self.quality.neural:
            label+="（自适应）"
        self.quality_button.setChecked(active!="off")
        self.quality_button.setToolTip(label+"  ·  V 切换原画")
        if notify and self.ready:
            self.engine.show_text(label,1000)

    def quality_options(self,menu):
        details={"off":"原画","portrait":"柔和降噪","cinema":"细节增强"}
        for mode,label in QUALITY_LABELS.items():
            action=menu.addAction(label+"    "+details[mode])
            action.setCheckable(True)
            action.setChecked(mode==self.quality.mode)
            action.triggered.connect(lambda checked=False,key=mode:self.set_quality(key))
        menu.addSeparator()
        menu.addAction("快速开关\tV").triggered.connect(self.toggle_quality)

    def quality_menu(self):
        self.quality_button.setChecked(self.quality.mode!="off")
        self.menu.clear()
        self.quality_options(self.menu)
        self.menu.popup(self.quality_button.mapToGlobal(QPoint(0,-self.menu.sizeHint().height()-8)))

    def video_menu(self):
        self.clickTimer.stop()
        self.menu.clear()
        for label,fn in [
                (("播放" if self.paused else "暂停")+"\tSpace",self.toggle),
                ("顺时针旋转 90°\tR",lambda:self.rotate(90)),
                ("逆时针旋转 90°\tShift+R",lambda:self.rotate(-90)),
                ("恢复原始方向\tCtrl+R",lambda:self.rotate(0)),
                ("全文字幕",lambda:self.toggle_sidebar(0)),
                ("内容总结",lambda:self.toggle_sidebar(1)),
                (("退出全屏" if self.isFullScreen() else "全屏")+"\tF",self.full)]:
            self.menu.addAction(label).triggered.connect(fn)
        self.quality_options(self.menu.addMenu("画质增强 · "+QUALITY_LABELS[self.quality.mode]))
        self.menu.addAction("导入日文 SRT 并精译…").triggered.connect(lambda:self.import_japanese())
        langs=self.menu.addMenu("字幕语言")
        for i in range(self.subs.count()):
            action=langs.addAction(self.subs.itemText(i))
            action.setCheckable(True)
            action.setChecked(i==self.subs.currentIndex())
            action.setEnabled(self.subs.isEnabled() and self.subs.model().item(i).isEnabled())
            action.triggered.connect(lambda checked=False,index=i:self.choose_sub(index))
        if self.sender()==self.more:
            self.menu.popup(self.more.mapToGlobal(QPoint(0,-self.menu.sizeHint().height())))
        else:
            self.menu.popup(QCursor.pos())

    def skip(self,seconds):
        if self.ready:
            self.engine.seek(seconds,"relative+exact")
            self.show_dock()

    def jump(self):
        if self.ready:
            self.engine.seek(self.seek.value()*self.seek.duration/10000,"absolute+exact")
            self.show_dock()

    def cache_path(self):
        info=self.video.stat()
        key=f"{self.video}|{info.st_size}|{info.st_mtime_ns}|auto-sensevoice-nllb-v3|{self.audio_index()}"
        return ROOT/"build"/"subs"/hashlib.sha256(key.encode()).hexdigest()/"captions"

    def audio_index(self):
        tracks=[t for t in self.engine.track_list if t["type"]=="audio"]
        return next((i for i,t in enumerate(tracks) if t.get("selected")),0)

    def set_volume(self,value):
        if hasattr(self,"speaker"):
            self.speaker.setIcon(glyph("volume" if value else "mute"))
        self.volume.setToolTip(f"{value}%")
        self.settings.setValue("volume",value)
        if value>100 and self.volume.isSliderDown():
            self.gain_timer.start(50)
        else:
            self.apply_volume()

    def apply_volume(self):
        self.gain_timer.stop()
        value=self.volume.value()
        self.engine.volume=min(value,100)
        if value>100:
            # Limit the amplified signal before output.
            gain=(value-100)*0.12
            self.engine.command("af","set",f"lavfi=[volume={gain}dB,alimiter=limit=0.95:level=0:latency=1]")
            self.boosted=True
        elif self.boosted:
            self.engine.command("af","set","")
            self.boosted=False

    def choose_speed(self):
        self.menu.clear()
        for i in range(self.speed.count()):
            action=self.menu.addAction(self.speed.itemText(i))
            action.setCheckable(True)
            action.setChecked(i==self.speed.currentIndex())
            action.triggered.connect(lambda _,n=i:self.speed.setCurrentIndex(n))
        self.menu.popup(self.rate_button.mapToGlobal(QPoint(0,-self.menu.sizeHint().height()-8)))

    def set_speed(self,index):
        self.rate_button.setText(self.speed.itemText(index))
        rate=self.speed.itemData(index)
        self.engine.speed=rate
        self.quality.configure()
        self.timer.setInterval(max(25,round(100/rate)))

    def update_icon(self,paused):
        if self.paused==paused:
            return
        self.paused=paused
        if getattr(self,"ready",False):
            self.show_dock()
            # A stationary mouse on Play should not keep the movie covered forever.
            pos=QCursor.pos()
            on_play=self.play.rect().contains(self.play.mapFromGlobal(pos))
            self.play_anchor=pos if on_play and not paused else None
        self.play.setIcon(glyph("play" if paused else "pause"))
        self.play.setToolTip("播放" if paused else "暂停")
        self.play.setAccessibleName(self.play.toolTip())

    def click_video(self):
        if self.clickTimer.isActive():
            self.clickTimer.stop()
            self.full()
        else:
            self.clickTimer.start(275)

    def go_to(self,t):
        if self.ready:
            self.engine.seek(t,"absolute+exact")
            self.engine.pause=False
            self.show_dock()

    def correct(self, start):
        if self.film.busy or (self.external_ja and self.base==self.source_base):
            self.status.setText("精译完成后可校对中文")
            return
        if self.job and self.base==self.job_target:
            self.status.setText("识别完成后可以校对")
            return
        from PySide6.QtWidgets import QInputDialog
        from digest import revise
        base=self.base
        row=next(i for i,(t,_) in enumerate(self.rail.rows[0]) if t==start)
        original=self.rail.rows[0][row][1]
        alternate=self.rail.review.get(start)
        if alternate:
            text,ok=QInputDialog.getItem(self,"核对对白","选择或直接修改，第一项为降噪结果，第二项为原音结果",
                                         [original,alternate],0,True)
        else:
            text,ok=QInputDialog.getText(self,"校对字幕","修改本句中文，保留原时间轴",text=original)
        if not ok or not text.strip() or self.base!=base:
            return
        try:
            if text.strip()!=original:
                revise(base,row,original,text.strip())
                self.local_summary.reset()
            if alternate:
                import json
                path=base.with_suffix(".review.json")
                data=json.loads(path.read_text(encoding="utf8"))
                data.pop(str(round(start*1000)),None)
                tmp=path.with_suffix(".tmp")
                tmp.write_text(json.dumps(data,ensure_ascii=False),encoding="utf8")
                tmp.replace(path)
            self.show_rows()
            for i in (1,3):
                if i in self.tracks:
                    self.engine.command("sub-reload",str(self.tracks[i]))
            self.status.setText("已保存校对")
        except (OSError,ValueError,RuntimeError) as error:
            QMessageBox.warning(self,"校对字幕",str(error))

    def update_markers(self,chapters):
        self.seek.chapters=chapters
        self.seek.update()

    def set_overlay(self,enabled):
        self.overlay=enabled
        self.settings.setValue("overlay",enabled)
        if hasattr(self,"slide"):
            self.position_panel(self.panel_width)

    def position_panel(self,width):
        self.panel_width=int(width)
        self.layout().setContentsMargins(0,0,0 if self.overlay else self.panel_width,0)
        self.align_controls()

    def finish_panel(self):
        if not self.opened:
            self.rail.hide()
        self.align_controls()

    def set_panel(self,opened,instant=False):
        self.opened=opened
        self.slide.stop()
        if opened:
            self.rail.show()
            self.rail.raise_()
        width=340 if opened else 0
        if instant or self.panel_width==width:
            self.position_panel(width)
            self.finish_panel()
        else:
            self.slide.setStartValue(self.panel_width)
            self.slide.setEndValue(width)
            self.slide.start()
        self.sync_panel()

    def entry_labels(self):
        if self.width()-self.panel_width<680:
            self.drawer.setText(f"{self.percent}%" if self.percent is not None else "")
            self.summary.setText("")
            return
        compact=self.width()-self.panel_width<820
        label="字幕" if compact else "全文字幕"
        self.drawer.setText(label if self.percent is None else f"字幕 {self.percent}%")
        self.summary.setText("总结" if compact else "内容总结")

    def sync_panel(self):
        opened=self.opened
        self.drawer.setChecked(opened and self.rail.index==0)
        self.summary.setChecked(opened and self.rail.index==1)
        if (opened and self.rail.index == 1 and not self.film.busy and self.base and self.rail.rows[0]
                and self.base.with_suffix(".zh-CN.srt").is_file()
                and not (self.job and self.job_target == self.base)):
            self.local_summary.start(ROOT, self.base, self.rail.rows[0])

    def toggle_sidebar(self,index=0):
        if self.mini:
            self.toggle_mini()
        self.show_controls()
        if self.opened:
            if index==self.rail.index:
                self.set_panel(False)
            else:
                self.rail.switch(index)
        else:
            if index!=self.rail.index:
                self.rail.switch(index)
            if self.rows_pending:
                self.show_rows()
            self.set_panel(True)
            if not self.external_ja and (not self.base or not self.base.with_suffix(".zh-CN.srt").exists() or not self.subs.currentIndex()):
                self.request_chinese()
        self.sync_panel()
        QTimer.singleShot(0,self.align_controls)

    def choose_sub(self,index):
        if index==1:
            self.request_chinese()
        else:
            self.requested=False
            self.select_sub(index)

    def request_chinese(self):
        if self.external_ja and self.base==self.source_base:
            self.use_film()
            return
        self.requested=True
        if not self.ready:
            return
        self.subs.setCurrentIndex(1)
        if self.base.with_suffix(".zh-CN.srt").exists():
            self.select_sub(1)
        elif not self.job:
            self.start()
        elif self.job_target==self.base:
            self.preview()
        else:
            self.status.setText("当前视频已排队")

    def preview(self):
        if self.base!=self.job_target or not self.preview_path.exists():
            return
        if self.requested:
            self.engine.sub_visibility=True
            if self.preview_id is None:
                self.engine.sub_add(str(self.preview_path),"select")
                self.preview_id=self.engine.sid
            else:
                self.engine.command("sub-reload",str(self.preview_id))
                self.engine.sid=self.preview_id
        if self.opened:
            self.rail.populate(self.preview_path)
            self.rail.export.setEnabled(False)
            self.rail.progress.show()
            self.rail.note.setText("已显示部分字幕，正在继续识别…")

    def use_film(self):
        if not self.source_base:
            return
        self.rail.precise.setChecked(True)
        if self.film.busy or self.base!=self.source_base:
            return
        self.rail.quick.setChecked(False)
        self.film.busy=True
        self.local_summary.reset()
        self.film.start(ROOT,self.source_base)

    def film_error(self,message):
        self.rail.translation_mode(True,False,self.external_ja)
        self.rail.note.setText(message)
        self.status.setText(message)

    def film_done(self,target,fallback):
        if not self.source_base or target!=self.film.dest:
            return
        self.base=target
        self.settings.setValue("film/"+self.source_base.parent.name,True)
        self.rail.translation_mode(True,True,self.external_ja)
        self.tracks.clear()
        self.show_rows()
        if self.subs.currentIndex():
            self.select_sub(1)
        if fallback:
            self.rail.note.setText(f"◇ {fallback} 句未通过检查，沿用原字幕")

    def use_quick(self):
        if not self.source_base:
            return
        self.film.cancel()
        self.base=self.source_base
        self.settings.setValue("film/"+self.source_base.parent.name,False)
        self.local_summary.reset()
        self.rail.translation_mode(True,False,self.external_ja)
        self.tracks.clear()
        self.show_rows()
        if self.subs.currentIndex():
            self.select_sub(2 if self.external_ja else 1)

    def import_japanese(self,file=None):
        if not self.ready:
            return
        if self.job:
            self.status.setText("请等待当前识别完成")
            return
        if not file:
            name,_=QFileDialog.getOpenFileName(self,"选择 UTF-8 日文字幕","","字幕 (*.srt)")
            if not name:
                return
            file=Path(name)
        try:
            from digest import read_rows
            rows=read_rows(file)
            if not rows:
                raise ValueError()
            source=import_srt(self.cache_path(),file)
        except (OSError,ValueError):
            self.status.setText("请选择有效的 UTF-8 日文 SRT")
            return
        self.film.cancel()
        self.local_summary.reset()
        self.source_base=self.base=source
        self.external_ja=True
        self.rows_pending=False
        self.requested=False
        self.tracks.clear()
        self.rail.reset()
        self.rail.switch(0)
        self.rail.translation_mode(True,False,True)
        self.show_rows()
        self.select_sub(2)
        self.set_panel(True)
        self.use_film()

    def activate_captions(self):
        self.source_base=self.base if self.base.with_suffix(".ja.srt").exists() else None
        if self.source_base and self.settings.value("film/"+self.base.parent.name,False,type=bool):
            refined=destination(self.source_base,(ROOT/"models/qwen/hymt.gguf").is_file())
            if complete(refined):
                self.base=refined
        self.rail.translation_mode(bool(self.source_base),self.base!=self.source_base and bool(self.source_base))
        # Playback owns the track. The sidebar only reads it when opened.
        self.select_sub(1)
        if self.subs.currentIndex()==1:
            self.status.clear()
        self.rows_pending=True
        if self.opened:
            self.show_rows()
        else:
            self.enable_tracks()

    def show_rows(self):
        self.rail.duration=self.seek.duration
        suffix=".ja.srt" if self.external_ja and self.base==self.source_base else ".zh-CN.srt"
        self.rail.populate(self.base.with_suffix(suffix))
        self.rows_pending=False
        self.enable_tracks()

    def enable_tracks(self):
        for index,lang in enumerate(LANG,1):
            self.subs.model().item(index).setEnabled(self.base.with_suffix("."+lang+".srt").exists())

    def start(self):
        if not self.ready or self.job:
            return
        self.requested=True
        self.subs.setCurrentIndex(1)
        base=self.cache_path()
        if base.with_suffix(".zh-CN.srt").exists():
            self.base=base
            self.activate_captions()
            return
        base.parent.mkdir(parents=True,exist_ok=True)
        self.status.clear()
        self.job_target=base
        self.preview_dir=tempfile.TemporaryDirectory()
        self.preview_path=Path(self.preview_dir.name)/"preview.srt"
        self.generate.hide()
        self.job=QProcess(self)
        self.message="生成失败"
        self.job.setProcessChannelMode(QProcess.MergedChannels)
        self.job.finished.connect(lambda code,_:self.done(base,code))
        self.job.readyReadStandardOutput.connect(self.progress)
        self.generate.setEnabled(False)
        self.rail.progress.setValue(0)
        self.rail.progress.show()
        self.rail.note.setText("准备识别…")
        self.buffer=b""
        python = str(Path(sys.executable).with_name("python.exe")) if os.name == "nt" else sys.executable
        device = "cuda" if os.name == "nt" else "cpu"
        self.job.start(python,["-X","utf8","-u",str(ROOT/"subtitles.py"),str(self.video),
            "--position",str(self.engine.time_pos or 0),"--preview",str(self.preview_path),
            "--output",str(base),"--device",device,"--track",str(self.audio_index())])

    def progress(self):
        self.buffer+=bytes(self.job.readAllStandardOutput())
        while b"\n" in self.buffer:
            raw,self.buffer=self.buffer.split(b"\n",1)
            line=raw.decode("utf8","replace").strip()
            if line.startswith("PROGRESS "):
                _,percent,label=line.split(" ",2)
                if self.base==self.job_target:
                    self.percent=percent
                    self.entry_labels()
                    self.rail.progress.setValue(int(percent))
                    self.rail.note.setText(f"{label}    {percent}%")
            elif line=="PREVIEW":
                self.preview()
            elif line:
                self.message=line

    def done(self,base,code):
        self.progress()
        if self.preview_id:
            self.engine.command("sub-remove",str(self.preview_id))
            self.preview_id=None
        self.preview_dir.cleanup()
        self.preview_dir=None
        self.job.deleteLater()
        self.job=None
        self.generate.setEnabled(self.ready)
        # An old job can release the worker slot, but cannot change the new video's UI.
        if not self.ready or self.base!=base:
            if self.ready and self.requested and not self.base.with_suffix(".zh-CN.srt").exists():
                self.request_chinese()
            return
        self.percent=None
        self.entry_labels()
        self.rail.progress.hide()
        if code:
            self.status.setText(self.message[-30:])
            self.rail.reset()
            self.subs.setCurrentIndex(0)
            self.rail.note.setText(self.message[-120:])
        elif self.cache_path()==base:
            if self.requested:
                self.activate_captions()
            else:
                self.show_rows()

    def select_sub(self,index):
        if not index:
            self.engine.sid="no"
            self.status.clear()
        elif self.base and (path:=self.base.with_suffix("."+LANG[index-1]+".srt")).exists():
            try:
                self.engine.sub_visibility=True
                track=next((t["id"] for t in self.engine.track_list
                            if t["type"]=="sub" and t.get("external-filename")
                            and Path(t["external-filename"])==path),None)
                if track is None:
                    self.engine.sub_add(str(path),"select")
                    track=self.engine.sid
                else:
                    self.engine.sid=track
                if not track or track=="no":
                    raise RuntimeError("字幕轨未选中")
                self.tracks[index]=track
            except (RuntimeError,ValueError,mpv.ShutdownError):
                self.status.setText("字幕加载失败，请重新选择字幕")
                index=0
        else:
            self.status.setText("请先生成字幕")
            index=0
            self.engine.sid="no"
        self.subs.setCurrentIndex(index)

    def save(self):
        if not self.base or not self.rail.rows[0]:
            return
        base=self.base
        suffix=".ja.srt" if self.external_ja and self.base==self.source_base else "."+LANG[max(1,self.subs.currentIndex())-1]+".srt"
        filters=["字幕文件 (*.srt)","纯文本 (*.txt)","Markdown (*.md)"]
        if self.rail.index:
            filters.reverse()
        file,fmt=QFileDialog.getSaveFileName(self,"导出",str(self.video.with_suffix("")),";;".join(filters))
        if not file or self.base!=base:
            return
        try:
            ext=Path(file).suffix.lower()
            if ext not in (".txt",".srt",".md"):
                ext=fmt.split("*")[-1].rstrip(")")
                file+=ext
            if ext==".srt":
                data=base.with_suffix(suffix).read_bytes()
            else:
                text=self.rail.document(ext==".md",self.video.stem)
                data=text.encode("utf8")
            with open(file,"xb") as out:
                out.write(data)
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
        self.seek.bubble.cancel()
        self.seek.bubble.worker.waitForFinished(1500)
        self.film.cancel()
        self.local_summary.reset()
        self.slide.stop()
        self.pointer_timer.stop()
        self.menu_closed.stop()
        self.idle.stop()
        self.timer.stop()
        self.clickTimer.stop()
        self.settings.setValue("window",self.saved_window[0] if self.mini else self.saveGeometry())
        self.engine.terminate()
        if self.preview_dir:
            self.preview_dir.cleanup()
        event.accept()


if __name__=="__main__":
    if sys.platform=="win32":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("PFPlayer.Desktop")
    app=QApplication(sys.argv)
    app.setWindowIcon(QIcon(str(ROOT/"assets/pf.svg")))
    window=Player()
    window.show()
    if len(sys.argv)>1:
        window.load(Path(sys.argv[1]))
    sys.exit(app.exec())
