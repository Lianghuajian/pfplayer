"""Native controls shared by the video overlay and mini player."""
from PySide6.QtCore import Qt, QPoint, QRectF, QTimer, QProcess, QVariantAnimation
from PySide6.QtGui import QPainter, QColor, QPixmap, QTransform
from PySide6.QtWidgets import QWidget, QSlider, QLabel, QVBoxLayout, QStyle


class FrameBubble(QWidget):
    def __init__(self, owner):
        super().__init__(owner, Qt.ToolTip | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet("QLabel{background:transparent;color:white;font:12px Consolas}")
        box=QVBoxLayout(self)
        box.setContentsMargins(6,6,6,6)
        box.setSpacing(4)
        self.frame=QLabel()
        self.frame.setFixedSize(168,94)
        self.frame.setAlignment(Qt.AlignCenter)
        self.frame.hide()
        self.chapter=QLabel()
        self.chapter.setStyleSheet("color:#90dbff;font:12px 'Microsoft YaHei UI';background:transparent")
        self.chapter.setWordWrap(True)
        self.chapter.setAlignment(Qt.AlignCenter)
        self.chapter.setTextFormat(Qt.PlainText)
        self.chapter.hide()
        box.addWidget(self.chapter)
        self.label=QLabel()
        self.label.setAlignment(Qt.AlignCenter)
        box.addWidget(self.frame,0,Qt.AlignHCenter)
        box.addWidget(self.label)
        self.worker=QProcess(self)
        self.worker.finished.connect(self.received)
        self.timer=QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.extract)
        self.target=self.active=None
        self.cache={}

    def paintEvent(self,event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setBrush(QColor(15,15,18,232))
            p.setPen(QColor(255,255,255,45))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(.5,.5,-.5,-.5),10,10)

    def cancel(self):
        self.hide()
        self.timer.stop()
        self.target=None
        self.frame.hide()
        if self.worker.state()!=QProcess.NotRunning:
            self.worker.kill()

    def point(self, video, seconds, pos, rotation):
        h,r=divmod(int(seconds),3600)
        self.label.setText((f"{h:02}:" if h else "")+f"{r//60:02}:{r%60:02}")
        timeline=self.parent().seek
        nearby=min(timeline.chapters,key=lambda c:abs(c[0]-seconds),default=None)
        title=nearby[1] if nearby and abs(nearby[0]-seconds)*(timeline.width()-16)/timeline.duration<9 else ""
        self.chapter.setText(title[:42])
        self.chapter.setVisible(bool(title))
        self.anchor=pos
        key=(video,round(seconds*2)/2,rotation)
        if key!=self.target:
            self.target=key
            if key in self.cache:
                self.render_frame(self.cache[key])
            else:
                self.frame.hide()
                if not self.timer.isActive():
                    self.timer.start(95)
        self.relocate()
        self.show()

    def relocate(self):
        dock=self.parent().footer.geometry()
        w,h=(90,31) if self.frame.isHidden() else (180,128)
        if not self.chapter.isHidden():
            w,h=220,h+52
        x=max(dock.left(),min(self.anchor-w//2,dock.right()-w))
        self.setGeometry(x,dock.top()-h-8,w,h)

    def render_frame(self,pix):
        self.frame.setPixmap(pix)
        self.frame.show()
        self.relocate()

    def extract(self):
        if not self.target or self.worker.state()!=QProcess.NotRunning:
            return
        self.active=self.target
        video,seconds,_=self.active
        self.worker.start("ffmpeg",["-nostdin","-loglevel","error","-threads","2",
            "-ss",str(seconds),"-i",str(video),"-an","-sn","-frames:v","1",
            "-vf","scale=168:94:force_original_aspect_ratio=decrease","-f","image2pipe","-vcodec","png","-"])

    def received(self,code,*_):
        data=self.worker.readAllStandardOutput()
        if not self.target:
            return
        if self.active!=self.target:
            if self.target not in self.cache:
                self.timer.start(10)
            return
        pix=QPixmap()
        if not code and pix.loadFromData(data):
            if self.active[2]:
                pix=pix.transformed(QTransform().rotate(self.active[2])).scaled(
                    168,94,Qt.KeepAspectRatio,Qt.SmoothTransformation)
            if len(self.cache)>=40:
                self.cache.pop(next(iter(self.cache)))
            self.cache[self.active]=pix
            self.render_frame(pix)


class Timeline(QSlider):
    def __init__(self,owner):
        super().__init__(Qt.Horizontal)
        self.owner=owner
        self.bubble=FrameBubble(owner)
        self.duration=0
        self.ranges=[]
        self.chapters=[]
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.NoFocus)
        self.setFixedHeight(24)
        self.thickness=4.
        self.animation=QVariantAnimation(self)
        self.animation.setDuration(130)
        self.animation.valueChanged.connect(self.thicken)

    def thicken(self,value):
        self.thickness=value
        self.update()

    def animate(self,height):
        self.animation.stop()
        self.animation.setStartValue(self.thickness)
        self.animation.setEndValue(float(height))
        self.animation.start()

    def enterEvent(self,e):
        self.animate(6)

    def leaveEvent(self,e):
        if not self.isSliderDown():
            self.animate(4)
            self.bubble.cancel()

    def mousePressEvent(self,e):
        if self.duration and e.button()==Qt.LeftButton:
            self.setSliderDown(True)
            self.mouseMoveEvent(e)

    def mouseMoveEvent(self,e):
        if not self.duration:
            return
        x=max(0,min(self.width()-16,round(e.position().x())-8))
        value=QStyle.sliderValueFromPosition(0,self.maximum(),x,max(1,self.width()-16))
        if self.isSliderDown():
            self.setValue(value)
        self.bubble.point(self.owner.video,min(self.duration-.001,self.duration*value/self.maximum()),
                          self.mapToGlobal(QPoint(x+8,0)).x(),self.owner.engine.video_rotate)

    def mouseReleaseEvent(self,e):
        if self.isSliderDown() and e.button()==Qt.LeftButton:
            self.mouseMoveEvent(e)
            self.setSliderDown(False)
            if not self.underMouse():
                self.leaveEvent(e)

    def hideEvent(self,e):
        self.bubble.cancel()

    def wheelEvent(self,e):
        e.ignore()

    def paintEvent(self,e):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            width=self.width()-16
            y=self.height()/2
            h=self.thickness
            p.setPen(Qt.NoPen)
            def line(a,b,color):
                p.setBrush(color)
                if b>a:
                    p.drawRoundedRect(QRectF(8+a*width,y-h/2,(b-a)*width,h),h/2,h/2)
            line(0,1,QColor(255,255,255,53))
            if self.duration:
                for span in self.ranges:
                    line(max(0,span["start"]/self.duration),min(1,span["end"]/self.duration),QColor(255,255,255,85))
            frac=self.value()/max(1,self.maximum())
            line(0,frac,QColor("#ff8a00"))
            if self.duration:
                for start,_ in self.chapters:
                    cx=8+width*start/self.duration
                    p.setBrush(QColor("#121922"))
                    p.drawEllipse(QRectF(cx-4,y-4,8,8))
                    p.setBrush(QColor("#83deff"))
                    p.drawEllipse(QRectF(cx-2.5,y-2.5,5,5))
            x=8+width*frac
            radius=7 if self.isSliderDown() else 3+h/2
            for extra,alpha in [(6,18),(3,48),(0,255)]:
                r=radius+extra
                p.setBrush(QColor(255,138,0,alpha))
                p.drawEllipse(QRectF(x-r,y-r,r*2,r*2))
            if self.isSliderDown():
                p.setBrush(Qt.white)
                p.drawEllipse(QRectF(x-3,y-3,6,6))


class ResizeFrame(QWidget):
    """The native mpv child covers the client edges, so hit-test only a thin outer ring."""
    def __init__(self,owner):
        super().__init__(owner,Qt.Tool|Qt.FramelessWindowHint|Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setMouseTracking(True)

    def sync(self):
        from PySide6.QtGui import QRegion
        owner=self.parent()
        if not owner.isVisible() or owner.isFullScreen() or owner.isMaximized() or owner.isMinimized():
            self.hide()
            return
        if self.geometry()!=owner.geometry() or self.isHidden():
            self.setGeometry(owner.geometry())
            self.setMask(QRegion(self.rect())-QRegion(self.rect().adjusted(5,5,-5,-5)))
        self.show()

    def paintEvent(self,event):
        with QPainter(self) as p:
            p.fillRect(self.rect(),QColor(0,0,0,2))

    def mouseMoveEvent(self,event):
        e=self.parent().edge(event.position())
        if e in (Qt.LeftEdge|Qt.TopEdge,Qt.RightEdge|Qt.BottomEdge):
            self.setCursor(Qt.SizeFDiagCursor)
        elif e in (Qt.LeftEdge|Qt.BottomEdge,Qt.RightEdge|Qt.TopEdge):
            self.setCursor(Qt.SizeBDiagCursor)
        else:
            self.setCursor(Qt.SizeHorCursor if e & (Qt.LeftEdge|Qt.RightEdge) else Qt.SizeVerCursor)

    def mousePressEvent(self,event):
        if event.button()==Qt.LeftButton:
            self.parent().windowHandle().startSystemResize(self.parent().edge(event.position()))
