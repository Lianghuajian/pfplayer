from pathlib import Path
import tempfile
import unittest
from PySide6.QtWidgets import QApplication
from local_summary import LocalSummary, split_text


class SummaryTests(unittest.TestCase):
    def test_long_dialogue_keeps_first_and_last_lines(self):
        lines = ["开场", "要点" * 5000, "最后确认"]
        chunks = list(split_text(lines))
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(c.encode()) <= 12000 for c in chunks))
        self.assertEqual("".join(chunks).replace("\n", ""), "".join(lines))

    def test_cache_requires_same_dialogue_and_video(self):
        app = QApplication.instance() or QApplication([])
        summary = LocalSummary(app)
        messages = []
        summary.display.connect(messages.append)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            before = [(0, "周二")]
            summary.start(root, root / "one", before)
            summary.cache.write_text("缓存内容", encoding="utf8")
            summary.reset()
            summary.start(root, root / "one", before)
            self.assertEqual(messages[-1], "缓存内容")
            summary.start(root, root / "one", [(0, "周三")])
            self.assertNotEqual(messages[-1], "缓存内容")
            summary.start(root, root / "two", before)
            self.assertNotEqual(messages[-1], "缓存内容")
