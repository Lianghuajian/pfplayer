from pathlib import Path
from unittest import TestCase
import tempfile
from film_translation import validated, destination, import_srt, FilmTranslation
from digest import read_rows


class TranslationTests(TestCase):
    def test_numbers_and_negation(self):
        rows=[(0,1,"明日7時に会おう"),(2,3,"行かない。")]
        self.assertEqual(validated("[1] 明天八点见。\n[2] 我要去。",rows,[0,1]),{})
        self.assertEqual(validated("[1] 明天七点见。\n[2] 我不去。",rows,[0,1]),{0:"明天七点见。",1:"我不去。"})

    def test_restrictive_negative(self):
        self.assertEqual(validated("[1] 只有两张票。",[(0,2,"切符は2枚しかありません。")],[0]),{0:"只有两张票。"})

    def test_duplicate_line_and_untranslated_content(self):
        rows=[(0,2,"元気？"),(3,5,"今日は？")]
        self.assertFalse(validated("[1] 好吗\n[1] 好\n[2] 今日は？\n[3] 多余",rows,[0,1]))

    def test_external_cache_is_independent_and_timed(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            text="1\n00:01:12,120 --> 00:01:13,900\n何時ですか？\n"
            original=root/"a.srt"
            original.write_text(text,encoding="utf8")
            base=import_srt(root/"captions",original)
            job=FilmTranslation()
            job.dest=destination(base)
            job.rows=read_rows(original)
            job.translated={0:"几点了？"}
            job.fallback=0
            job.flagged=[]
            job.save()
            self.assertEqual(original.read_text(encoding="utf8"),text)
            chinese=job.dest.with_suffix(".zh-CN.srt")
            self.assertEqual(read_rows(chinese),[(72.12,73.9,"几点了？")])
            self.assertIn("何時ですか？",job.dest.with_suffix(".dual.srt").read_text(encoding="utf8"))
            job.translated[0]="其他译文"
            job.save()
            self.assertEqual(read_rows(chinese)[0][-1],"几点了？")
