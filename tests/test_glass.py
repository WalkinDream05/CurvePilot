import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from types import SimpleNamespace
from glass import ARROWS, direction, route, frame, Glass, read_settings, DEFAULTS
from preview import Preview, signal_pick, straight_pick
from predict import Point, Fix
from telemetry import signals


class Signals(unittest.TestCase):
    def test_single_lamp_only(self):
        for bits in (-1,0,3,4,5,6,7):
            self.assertIsNone(signal_pick(bits,[-1,0,1],15,80))
        self.assertEqual(signal_pick(1,[-1,0,1],15,80),0)
        self.assertEqual(signal_pick(2,[-1,0,1],15,80),2)
        self.assertIsNone(signal_pick(2,[.2,.9],20,55))
        self.assertIsNone(signal_pick(1,[-.001,1],20,55))
        self.assertIsNone(signal_pick(1,[-1,0,1],310,100))
        self.assertEqual(signals(0),-1)

    def test_unlit_straight_only(self):
        self.assertEqual(straight_pick(0,[-1,0,.8]),1)
        self.assertEqual(straight_pick(0,[.08,.4]),0)
        for angles in ([-.4,.4],[-.05,.08],[-1,1.2]):
            self.assertIsNone(straight_pick(0,angles))
        for bits in (-1,1,2,3,4,5,6,7):
            self.assertIsNone(straight_pick(bits,[0,1]))

    def test_default_on_real_junction(self):
        f=self.fix._replace(signals=0)
        net=self.net
        net.nav=None
        path,a=net.forecast(f,3.3,123)
        self.assertTrue(net.by_straight)
        self.assertEqual(net.selected,0)
        self.assertGreater(path[-1][0],net.fork_at)
        self.assertEqual(direction(f,net,a,path),(0,net.fork_at,2))
        net.forecast(f._replace(signals=2),3.3,123)
        self.assertTrue(net.by_signal)
        self.assertFalse(net.by_straight)
        net.forecast(f._replace(signals=-1),3.3,123)
        self.assertIsNone(net.selected)
        net.nav=SimpleNamespace(pick=lambda *args:1,pending=1,reset=lambda:None)
        net.forecast(f,3.3,123)
        self.assertEqual(net.selected,1)
        self.assertFalse(net.by_straight)
        net.nav=None

    @classmethod
    def setUpClass(cls):
        cls.net=Preview()
        cls.fix=Fix(11363.6335754,29886.9798279,16.28968,-1.57156,56.76,70,signals=2)

    def test_real_junction(self):
        f=self.fix
        net=self.net
        net.nav=None
        path,a=net.forecast(f,3.3,123)
        self.assertEqual(net.selected,1)
        self.assertTrue(net.by_signal)
        self.assertGreater(path[-1][0],net.fork_at)
        self.assertEqual(a.speed,20)
        self.assertEqual(direction(f,net,a,path),(2,net.fork_at,1))
        path,a=net.forecast(f._replace(signals=4),3.3,123)
        self.assertIsNone(net.selected)
        self.assertEqual(direction(f,net,a,path)[0],3)
        self.assertFalse(net.by_signal)
        net.forecast(f,3.3,0)
        self.assertIsNone(net.selected)

    def test_gps_priority(self):
        f=self.fix
        net=self.net
        net.nav=SimpleNamespace(pick=lambda *args:0,pending=0,reset=lambda:None)
        path,a=net.forecast(f,3.3,123)
        self.assertEqual(net.selected,0)
        self.assertFalse(net.by_signal)
        self.assertEqual(direction(f,net,a,path)[0],0)
        net.nav.pick=lambda *args:None
        net.forecast(f,3.3,123)
        self.assertIsNone(net.selected)
        net.nav=None


class Hud(unittest.TestCase):
    def test_vector_glyphs(self):
        for turn in (1,2):
            for (x,y),(X,Y) in zip(ARROWS[turn],ARROWS[-turn]):
                self.assertAlmostEqual(y,Y)
                self.assertAlmostEqual(x+X,124)
        self.assertEqual(len(ARROWS),6)

    def test_map_bounds_and_straight(self):
        f=Fix(0,0,0,0,80,90)
        path=[(i,Point(i,0,0,0,0)) for i in range(120)]
        net=SimpleNamespace(branches=[])
        self.assertEqual(direction(f,net,None,path)[0],0)
        self.assertIsNone(direction(f,net,None,[])[0])
        pts,m=route(f,path,None)
        self.assertTrue(all(278<=x<=358 and 21<=y<=122 for x,y in pts))
        self.assertEqual(m,-1)
        self.assertEqual(frame(f,net,path,None,None,None)[0],-1)
        self.assertEqual(route(f,[],None),([],-1))

    def test_wrong_pid_cannot_display(self):
        folder=TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path=Path(folder.name)/'settings.json'
        g=Glass(settings=path)
        f=Fix(0,0,0,0,60,0)
        net=SimpleNamespace(branches=[])
        try:
            g.draw(0xffffffff,f,net,[(0,Point(0,0,0,0,0))],None,None,None)
            self.assertEqual(g.status,0)
            g.adjust('h')
            self.assertFalse(g.enabled)
            g.adjust('o')
            self.assertLess(g.alpha,256)
            g.adjust('Up')
            self.assertLess(g.y,.617)
            self.assertAlmostEqual(read_settings(path)[1],.597)
            g.adjust('Home')
            self.assertEqual(g.y,.617)
            self.assertEqual(read_settings(path),DEFAULTS)
            path.write_text('{"x": 1000, "y": null}',encoding='utf8')
            self.assertEqual(read_settings(path),DEFAULTS)
        finally:g.close()

