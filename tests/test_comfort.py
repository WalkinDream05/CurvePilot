import unittest
from math import pi, cos, sin, hypot
from comfort import BendAlert, Meter, Load, SIDE, caution, approaching
from predict import Fix, Advice, Point


class ComfortTests(unittest.TestCase):
    def test_heading_wrap_both_directions(self):
        for sign in (1,-1):
            meter=Meter()
            for i in range(18):
                angle=sign*(pi-.12+i*.02)
                f=Fix(100*sin(angle)*sign,-100*cos(angle)*sign,0,angle%(2*pi),72,0)
                q=meter.update(f,.1*i)
            self.assertAlmostEqual(q.lateral,4*sign,places=3)
            self.assertAlmostEqual(q.longitudinal,0)
            self.assertAlmostEqual(q.fraction,4/SIDE,places=3)

    def test_braking_and_combined(self):
        meter=Meter()
        for i in range(16):
            t=i*.1
            q=meter.update(Fix(20*t-1.5*t*t,0,0,0,(20-3*t)*3.6,0),t)
        self.assertAlmostEqual(q.longitudinal,-3)
        self.assertAlmostEqual(q.fraction,.726)
        self.assertAlmostEqual(Load(3,-2).fraction,hypot(.6*.83, .478*.76))

    def test_no_stale_data(self):
        m=Meter()
        def frame(x):return Fix(x,0,0,0,36,0)
        for i in range(6):q=m.update(frame(i),i*.1)
        self.assertIsNotNone(q)
        self.assertIsNone(m.update(None))
        self.assertIsNone(m.update(frame(6),.6))
        for i in range(7,12):m.update(frame(i),i*.1)
        self.assertIsNone(m.update(frame(500),1.2))
        self.assertIsNone(m.update(frame(501),1.3))
        for i in range(2,7):m.update(frame(500+i),1.2+i*.1)
        self.assertIsNone(m.update(frame(507),3.0))
        self.assertIsNone(m.push(10,10,1,float('nan'),.1))

    def test_stop_and_decay(self):
        m=Meter()
        for i in range(10):q=m.push(10,10,1,.03,.1)
        self.assertAlmostEqual(q.lateral,3.)
        for i in range(12):q=m.push(10,10,1,0,.1)
        self.assertAlmostEqual(q.fraction,0)
        for i in range(12):q=m.push(0,0,0,0,.1)
        self.assertEqual(q.fraction,0)

    def test_combined_caution_only_near_bend(self):
        a=Advice(60,20,90,'右',10,70,60)
        self.assertIsNone(caution(None,a,60))
        self.assertIsNone(caution(Load(0,-1.5),a,60))
        self.assertIsNotNone(caution(Load(0,-2.6),a,60))
        self.assertIsNone(caution(Load(0,-2.6),a._replace(distance=100),60))
        self.assertIsNone(caution(Load(0,-2.6),a,20))
        self.assertIn('纵向',caution(Load(.1,-3.6),None,65))
        self.assertIn('横向',caution(Load(4.3,-.2),None,65))


    def test_projection_and_reset(self):
        m=Meter()
        for _ in range(12):m.push(20,20,2,0,.1)
        for _ in range(4):m.push(20,20,2,.03,.1)
        self.assertLess(m.load.fraction,.75)
        self.assertGreater(m.trend.fraction,.75)
        self.assertIn('增大',caution(m.load,None,72,m.trend))
        m.update(None)
        self.assertIsNone(m.trend)
        self.assertIsNone(m.load)

    def test_s_curve_finds_second_bend(self):
        path=[(i,Point(i,0,0,0,.004 if i<22 else -.011)) for i in range(80)]
        self.assertEqual(approaching(path,72,0),'左')
        # With a gentle slowdown the turn becomes comfortable. Stronger
        # braking can itself consume enough margin to trigger a warning.
        self.assertIsNone(approaching(path,72,-1.5))
        self.assertEqual(approaching(path,72,-2.6),'左')
        self.assertIsNone(approaching(path[:26],72,0))
        self.assertIsNone(approaching(path,40,0))
        self.assertIn('左弯',caution(Load(.4,0),None,72,None,approaching(path,72,0)))

    def test_no_stale_turn_on_lost_match(self):
        path=[(i,Point(i,0,0,0,.011)) for i in range(50)]
        alert=BendAlert()
        q=Load(.2,0)
        self.assertEqual([alert.update(path,72,q) for _ in range(3)],[None,None,'右'])
        self.assertIsNone(alert.update([],72,q))
        self.assertIsNone(alert.update(path,72,q))
        self.assertIsNone(alert.update(path,72,None))
        self.assertIsNone(alert.update(path,72,q))

    def test_short_spike_or_missing_road(self):
        path=[(i,Point(i,0,0,0,.05 if i==20 else 0)) for i in range(70)]
        self.assertIsNone(approaching(path,90,0))
        self.assertIsNone(approaching([],90,0))
        self.assertIsNone(approaching(path[:5]+path[20:],90,0))

    def test_combined_margin_and_symmetry(self):
        a,b=Load(3.5,-1.9),Load(-3.5,1.9)
        self.assertAlmostEqual(a.fraction,b.fraction)
        self.assertLess(a.fraction,.75)
        self.assertIn('弯中加减速',caution(a,None,40))

    def test_correction_is_bounded(self):
        m=Meter()
        for _ in range(15):q=m.push(15,15,1.5,0,.1,1000)
        self.assertLessEqual(abs(q.lateral),1.01)
        self.assertIsNone(m.push(15,15,1.5,0,.1,float('nan')))
        self.assertIsNone(m.trend)
