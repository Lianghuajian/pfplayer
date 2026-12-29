from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace
import quality


class QualityTests(TestCase):
    def setUp(self):
        self.engine=SimpleNamespace(width=640,height=360,container_fps=30,speed=1,
            frame_drop_count=0,seeking=False,scale="lanczos",scale_antiring=0,
            deband=False,deband_grain=32,deband_threshold=48,deband_iterations=1,
            glsl_shaders=["other.glsl"],volume=77,video_rotate=90)
        with patch("quality.available",return_value=True):
            self.fx=quality.Quality(self.engine)

    def test_restore_and_switch_without_stacking(self):
        baseline=vars(self.engine).copy()
        for mode in ("portrait","cinema","portrait"):
            self.fx.set(mode)
            self.assertEqual(len(self.engine.glsl_shaders),3)
            self.assertTrue(self.engine.glsl_shaders[-1].endswith(mode+".glsl"))
        self.fx.set("off")
        self.assertEqual(vars(self.engine),baseline)

    def test_drop_budget(self):
        self.fx.set("cinema")
        self.assertEqual(self.fx.level,2)
        for i in (1,0):
            self.fx.next_check=0
            self.engine.frame_drop_count+=4
            self.fx.monitor()
            self.assertEqual(self.fx.level,i)
        self.assertTrue(self.engine.deband)

    def test_high_speed_and_resolution(self):
        self.assertEqual(quality.tier(1280*720,30,1),1)
        self.assertEqual(quality.tier(1920*1080,30,1),0)
        self.assertEqual(quality.tier(640*360,30,8),0)

    def test_missing_network_still_enhances(self):
        with patch("quality.available",return_value=False):
            fx=quality.Quality(self.engine)
        fx.set("portrait")
        self.assertFalse(fx.neural)
        self.assertTrue(self.engine.glsl_shaders[-1].endswith("portrait.glsl"))
