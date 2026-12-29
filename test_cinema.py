import tempfile
import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from sidebar import Sidebar
from local_summary import parse_outline
from subtitles import export


class CinemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def test_outline_rejects_bad_cue_ids(self):
        overview,chapters=parse_outline("摘要\n[1] 开始\n[99] 无效\n[3] 结束\n[2] 倒序",
                                        [(1,"甲"),(5,"乙"),(9,"丙")])
        self.assertEqual(overview,"摘要")
        self.assertEqual(chapters,[(1,"开始"),(9,"结束")])

    def test_search_and_chapter_jump_share_original_clock(self):
        with tempfile.TemporaryDirectory() as folder:
            path=export(Path(folder)/"sample",[(1000,2000,"","开场"),(55000,58000,"","约在渡口")],"zh")[0]
            rail=Sidebar()
            rail.populate(path)
            rail.duration=100
            clicks=[]
            rail.seek.connect(clicks.append)
            rail.search.setText("渡口")
            rail.first_match()
            self.assertEqual(clicks,[55.0])
            self.assertTrue(rail.list.item(0).isHidden())
            self.assertIn("开场",rail.document(False,"样片"))
            rail.set_chapters([(1,"出发"),(55,"相约")])
            rail.show_summary("两人约在渡口。")
            rail.switch(1)
            self.assertEqual(rail.list.item(1).data(Qt.UserRole),55)
            self.assertIn("00:55 – 01:40",rail.document(True,"样片"))
            rail.reset()
            self.assertFalse(rail.chapters)
            self.assertEqual(rail.overview.toPlainText(),"")

    def test_dock_wake_hold_and_fade(self):
        import subprocess
        from unittest.mock import patch
        from PySide6.QtCore import QPoint,QSettings
        from PySide6.QtTest import QTest
        import player

        with tempfile.TemporaryDirectory() as folder:
            video=Path(folder)/"quiet.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",
                            "color=black:s=160x90:d=40","-c:v","mpeg4",str(video)],check=True)
            settings=QSettings(str(video.with_suffix(".ini")),QSettings.IniFormat)
            with patch.object(player,"QSettings",return_value=settings), patch.object(player,"QCursor") as mouse:
                w=player.Player()
                def move(x,y):
                    mouse.pos.return_value=w.mapToGlobal(QPoint(x,y))
                    QTest.qWait(170)
                try:
                    mouse.pos.return_value=QPoint(0,0)
                    w.show()
                    w.load(video)
                    for _ in range(100):
                        if w.ready:
                            break
                        QTest.qWait(40)
                    self.assertTrue(w.ready)
                    move(270,180)
                    QTest.qWait(3350)
                    self.assertTrue(w.footer.isHidden())
                    move(272,183)
                    self.assertTrue(w.footer.isHidden())
                    move(275,w.height()-10)
                    self.assertTrue(w.footer.isVisible())
                    self.assertTrue(w.header.isHidden())
                    w.seek.setSliderDown(True)
                    move(270,180)
                    w.hide_controls()
                    QTest.qWait(310)
                    self.assertTrue(w.footer.isVisible())
                    w.seek.setSliderDown(False)
                    self.assertTrue(w.idle.isActive())
                    w.toggle()
                    QTest.qWait(250)
                    w.hide_controls()
                    QTest.qWait(300)
                    self.assertTrue(w.paused and w.footer.isVisible())
                    mouse.pos.return_value=w.play.mapToGlobal(w.play.rect().center())
                    w.play.click()
                    QTest.qWait(300)
                    w.hide_controls()
                    QTest.qWait(300)
                    self.assertTrue(w.footer.isHidden())
                    w.skip(5)
                    QTest.qWait(180)
                    self.assertTrue(w.footer.isVisible())
                finally:
                    w.close()
                    settings.sync()
