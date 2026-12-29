import tempfile
import unittest
from pathlib import Path

from subtitles import preview


class PreviewSafety(unittest.TestCase):
    def test_existing_files_survive_preview(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ("movie.mp4", "existing.srt"):
                with self.subTest(name=name):
                    target = Path(folder) / name
                    target.write_bytes(b"original")
                    target.with_suffix(".tmp").write_bytes(b"neighbor")
                    with self.assertRaises(FileExistsError):
                        preview(target, [(0, 500, "a", "first")])
                    self.assertEqual(target.read_bytes(), b"original")
                    self.assertEqual(target.with_suffix(".tmp").read_bytes(), b"neighbor")

    def test_only_own_snapshot_is_updated(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "preview.srt"
            neighbor = path.with_suffix(".tmp")
            neighbor.write_bytes(b"keep")
            first = preview(path, [(0, 500, "", "one")])
            second = preview(path, [(0, 500, "", "two")], first)
            self.assertIn("two", path.read_text(encoding="utf8"))
            self.assertEqual(neighbor.read_bytes(), b"keep")
            path.rename(path.with_suffix(".old"))
            path.write_bytes(b"other")
            with self.assertRaises(FileExistsError):
                preview(path, [(0, 500, "", "three")], second)
            self.assertEqual(path.read_bytes(), b"other")


class PlayerIsolation(unittest.TestCase):
    def test_switch_during_recognition(self):
        self.run_switch(queued=False)

    def test_next_video_gets_its_own_subtitles(self):
        self.run_switch(queued=True)

    def run_switch(self, queued):
        import subprocess
        from unittest.mock import patch
        import player
        from PySide6.QtTest import QTest
        from PySide6.QtCore import QSettings
        app = player.QApplication.instance() or player.QApplication([])

        def wait_for(condition):
            for _ in range(200):
                if condition():
                    return
                QTest.qWait(25)
            self.fail("timeout waiting for player or worker")

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            a, b = root / "a.mp4", root / "b.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "color=black:s=160x90:d=15", "-c:v", "mpeg4", str(a)], check=True)
            b.write_bytes(a.read_bytes())
            (root / "subtitles.py").write_text("""
import sys
from pathlib import Path
def finish(label):
    base = Path(sys.argv[sys.argv.index("--output")+1])
    base.with_suffix(".zh-CN.srt").write_text("1\\n00:00:00,000 --> 00:00:04,000\\n"+label+"\\n\\n", encoding="utf8")
    sys.exit(0)
if Path(sys.argv[1]).stem == "b":
    finish("new video")
print("PROGRESS 31 first", flush=True)
input()
print("PROGRESS 72 stale", flush=True)
print("old task failed", flush=True)
if input() == "success":
    finish("old video")
sys.exit(1)
""", encoding="utf8")
            settings = QSettings(str(root / "test.ini"), QSettings.IniFormat)
            with patch.object(player, "ROOT", root), patch.object(player, "QSettings", return_value=settings):
                w = player.Player()
                try:
                    w.load(a)
                    wait_for(lambda: w.ready)
                    (w.summary if queued else w.drawer).click()
                    wait_for(lambda: "31%" in w.drawer.text())
                    old = w.job
                    if not queued:
                        w.drawer.click()
                    w.load(b)
                    wait_for(lambda: w.ready)
                    with self.subTest("reset"):
                        self.assertNotIn("%", w.drawer.text())
                    old.write(b"\n")
                    wait_for(lambda: w.message == "old task failed")
                    with self.subTest("late progress"):
                        self.assertNotIn("%", w.drawer.text())
                        self.assertTrue(w.rail.progress.isHidden())
                    if queued:
                        old.write(b"success\n")
                        wait_for(lambda: w.job is None)
                        self.assertTrue(w.summary.isChecked())
                        self.assertEqual(w.rail.index, 1)
                        w.drawer.click()
                        self.assertTrue(w.drawer.isChecked())
                        self.assertFalse(w.rail.isHidden())
                        self.assertEqual(w.rail.index, 0)
                        self.assertEqual(w.rail.rows[0], [(0.0, "new video")])
                        self.assertEqual(w.subs.currentIndex(), 1)
                        self.assertNotIn("排队", w.status.text())
                        return
                    old.write(b"\n")
                    wait_for(lambda: w.job is None)
                    self.assertNotIn("old task failed", w.status.text())
                    self.assertEqual(w.subs.currentIndex(), 0)
                finally:
                    if w.job:
                        w.job.kill()
                        w.job.waitForFinished(2000)
                    w.close()
                    settings.sync()
