import unittest
from types import SimpleNamespace as Obj
from subtitles import recognize


def transcribe(pairs):
    segments=[]
    for i,(src,_) in enumerate(pairs):
        word=Obj(start=i*3,end=i*3+2,word=src)
        segments.append(Obj(end=word.end,words=[word]))
    model=Obj(transcribe=lambda *a,**kw:(segments,Obj(duration=len(pairs)*3)))
    state={"translations":dict(pairs),"translator":None,"sp":None}
    return recognize(None,0,"cpu","ja",model,state,None)


class Interjections(unittest.TestCase):
    def test_repetitions_do_not_turn_into_invented_dialogue(self):
        cases=[("ん"*215,"现在我知道,"+"我知道,"*56),
               ("ん"*218,"现在我知道,我不知道,"+"我知道,"*56),
               ("あ"*298,"⁇ , "*20),("あ、"*20,"⁇ , "*8)]
        rows=transcribe(cases)
        self.assertEqual([r[3] for r in rows],["嗯……","嗯……","啊……","啊……"])
        self.assertTrue(all(len(r[2])<=4 for r in rows))

    def test_real_negation_and_dialogue_survive(self):
        pairs=[("ううん","不是"),("あの人は誰？","那个人是谁？"),("うん、帰ろう","嗯，回去吧")]
        self.assertEqual([r[2:] for r in transcribe(pairs)],pairs)

    def test_punctuation_has_no_dialogue(self):
        self.assertEqual(transcribe([("…","现在我们要做什么")]),[])

    def test_repeated_short_cues_keep_ordinary_replies(self):
        from subtitles import merge_stutter
        run=[(i*500,(i+1)*500,"いいね","很好") for i in range(8)]
        self.assertEqual(merge_stutter(run),[(0,4000,"いいね","很好")])
        self.assertEqual(merge_stutter(run[:2]),run[:2])

    def test_unreadable_translation_is_not_shown_as_dialogue(self):
        self.assertEqual(transcribe([("声","⁇ , ⁇ , ⁇")])[0][3],"（听不清）")
