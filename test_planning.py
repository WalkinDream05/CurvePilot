import unittest

from predict import ExitBuffer, Fix, Point, advise


def route(segments, end=410):
    return [(d, Point(d, 0, 0, 0, next((k for a,b,k in segments if a<=d<b),0.)))
            for d in range(end+1)]


class Planning(unittest.TestCase):
    def test_sequence_looks_through_first_turn(self):
        path=route([(40,100,.004),(110,150,-.015)])
        first=advise(path[:108],85,100,3.3)
        plan=advise(path,85,100,3.3)
        self.assertEqual(plan.pair,(('右',70,40),('左',50,110)))
        self.assertLess(plan.pair[0][1],first.speed)
        self.assertEqual((plan.side,plan.speed),('左',50))
        self.assertLess(plan.start,0)
        self.assertIsNone(first.pair)

    def test_limited_straight_braking_distance(self):
        flat=advise(route([(190,230,-.015)]),85,100,3.3)
        curved=advise(route([(40,180,.004),(190,230,-.015)]),85,100,3.3)
        self.assertEqual(curved.speed,flat.speed)
        self.assertGreater(curved.start,0)
        self.assertGreater(flat.start-curved.start,10)

    def test_long_shallow_bend_allows_gradual_slowdown(self):
        a=advise(route([(40,280,.004),(290,330,-.015)]),85,100,3.3)
        self.assertGreater(a.start,100)
        self.assertGreaterEqual(a.pair[0][1],85)

    def test_same_direction_and_limits(self):
        a=advise(route([(50,75,.01),(95,115,.015)]),76,48,3.3)
        self.assertEqual(a.pair,(('右',48,50),('右',48,95)))
        self.assertEqual(a.speed,48)
        self.assertLessEqual(a.start,0)

    def test_separate_or_disconnected(self):
        path=route([(20,60,.01),(330,370,-.015)])
        self.assertIsNone(advise(path,80).pair)
        self.assertIsNone(advise(path[:10]+path[330:],80))
        self.assertEqual(advise(path[:70]+path[330:],80).side,'右')

    def test_exit_does_not_hide_stricter_target(self):
        m=ExitBuffer()
        f=Fix(0,0,0,0,55,90)
        a=advise(route([(0,50,.01)]),55)
        self.assertEqual(m.update(a,f,0,1.),60)
        self.assertEqual(m.update(a._replace(speed=85),f,0,1.1),60)
        self.assertEqual(m.update(a._replace(speed=45),f,0,1.2),45)
        self.assertIsNone(m.update(None,f,0,1.3))
        self.assertEqual(m.update(a,f,0,1.4),60)
        self.assertEqual(m.update(a._replace(speed=85),f,1,1.5),85)

    def test_exit_expires_and_resets_on_jump(self):
        m=ExitBuffer()
        f=Fix(0,0,0,0,55,90)
        a=advise(route([(0,50,.01)]),55)
        b=a._replace(speed=85)
        m.update(a,f,0,1.)
        for t in (1.3,1.6,1.9,2.2):
            self.assertEqual(m.update(b,f,0,t),60)
        self.assertEqual(m.update(b,f,0,2.4),85)
        m.update(a,f,0,2.6)
        self.assertEqual(m.update(b,f._replace(x=200),0,2.7),85)

