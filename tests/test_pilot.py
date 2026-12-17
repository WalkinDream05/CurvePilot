import unittest, math
from predict import Network, Fix, Point, advise, arc, flip, span
class Geometry(unittest.TestCase):
    def test_straight(self):
        line=(1,2,3,0,0,0,0,200,0,0,0,200,0)
        self.assertIsNone(advise(list(span(arc(line))),100))
    def test_radius(self):
        R=100
        points=[Point(R*math.sin(i/100),R*(1-math.cos(i/100)),0,i/100,.01) for i in range(90)]
        path=list(span(points))
        a=advise(path,90)
        self.assertEqual((a.speed,a.side),(60,'右'))
        self.assertEqual(advise(path,90,50).speed,50)
        self.assertEqual(advise(path,90,50).curve,60)
        self.assertEqual(advise(path,90,0,2).speed,50)
        self.assertEqual(advise(list(span(map(flip,reversed(points)))),90).side,'左')
    def test_approach(self):
        path=[(i,Point(i,0,0,0,0 if i<150 else -.01)) for i in range(180)]
        a=advise(path,100)
        self.assertEqual((a.side,a.distance,a.speed),('左',150,60))
        self.assertLess(a.start,0)
        self.assertGreater(advise(path,80).start,0)
    def test_map(self):
        net=Network()
        self.assertIsNone(net.match(Fix(1e6,1e6,0,0,70,0)))
        self.assertIsNone(net.forecast(Fix(1e6,1e6,0,0,70,0))[1])
        route=net.follow(5473651461848369677,look=3000)
        self.assertGreater(route[-1][0],2800)
        early=0
        for d,p in route[::4]:
            f=Fix(p.x,p.z,p.y,p.angle,80,0)
            path,a=net.forecast(f)
            if a and a.distance>50 and a.speed<80:early+=1
        self.assertGreater(early,10)
        print('Verified roads:',len(net.rows),'early turn advisories:',early)
    def test_live_regression(self):
        net=Network()
        f=Fix(11363.6335754,29886.9798279,16.28968,-1.57156,56.76,70)
        path,a=net.forecast(f)
        self.assertEqual(a.side,'右')
        self.assertEqual(a.speed,55)
        self.assertTrue(115<path[-1][0]<118)

class Junctions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from preview import Preview
        cls.net=Preview()
    def test_inside_and_continuation(self):
        f=Fix(2251.006,1863.107,-5,2.51250,50,0)
        self.assertIsNone(self.net.match(f))
        path,tip=self.net.forecast(f)
        self.assertEqual(self.net.source,'路口车道')
        self.assertGreater(path[-1][0],100)
        self.assertEqual(tip.side,'右')
        self.assertTrue(all(0 < q[0]-p[0] < 6 for p,q in zip(path,path[1:])))
    def test_height_guard(self):
        path,a=self.net.forecast(Fix(2251.006,1863.107,78,2.5125,50,0))
        self.assertFalse(path)
        self.assertFalse(self.net.branches)
    def test_fork_does_not_choose(self):
        f=Fix(11363.6335754,29886.9798279,16.28968,-1.57156,56.76,70)
        path,tip=self.net.forecast(f)
        self.assertEqual(len(self.net.branches),2)
        self.assertLess(path[-1][0],130)
        self.assertEqual(tip.side,'右')
        self.assertGreater(tip.speed,self.net.forecast(f,3.0)[1].speed)
        self.assertLess(self.net.branches[1][1],tip.speed)
        self.net.forecast(Fix(1e6,1e6,0,0,40,0))
        self.assertFalse(self.net.branches)
    def test_directional_matching(self):
        f=Fix(2251.006,1863.107,-5,2.51250,50,0)
        self.assertTrue(self.net.inside(f))
        self.assertFalse(self.net.inside(f._replace(angle=f.angle+math.pi)))
    def test_slot(self):
        from preview import DEFAULT
        from pilot import Panel
        from types import SimpleNamespace
        fake=SimpleNamespace(comfort=DEFAULT)
        vals=[]
        for _ in range(4):
            Panel.click(fake,SimpleNamespace(x=240,y=389));vals.append(fake.comfort)
        self.assertEqual(vals,[3,2.5,2,3.3])
if __name__=='__main__':unittest.main(verbosity=2)
