import unittest
from unittest.mock import patch
from predict import Point,Fix
from navigator import Navigator,decide,project,project_local,W,H,Reader
def render(f,points):
    data=bytearray(W*H)
    for p in points:
        pos=project(*project_local(f,p))
        if not pos:continue
        x,y=pos
        x,y=224+round(x),168-round(y)
        r=7
        for j in range(y-r,y+r+1):data[j*W+x-r:j*W+x+r+1]=b'\1'*(r*2+1)
    return bytes(data)

def lane(x,z):
    return Point(z,x,0,0,0)

class SplitTests(unittest.TestCase):
    def setUp(self):
        self.f=Fix(0,0,0,0,60,0)
        self.approach=[lane(0,j) for j in range(0,100,2)]
        self.legs=[[lane(dx*j,100+(1-abs(dx))*j) for j in range(190)] for dx in (-1,0,1)]
    def test_left_through_right(self):
        for i,leg in enumerate(self.legs):
            data=render(self.f,self.approach+leg)
            self.assertEqual(decide(data,self.f,self.approach,self.legs)[0],i)
    def test_no_ribbon_and_unclear(self):
        for mask in (None,bytes(W*H),render(self.f,self.approach),render(self.f,self.approach+self.legs[0]+self.legs[1])):
            self.assertIsNone(decide(mask,self.f,self.approach,self.legs)[0])
    def test_parallel_paths(self):
        mask=render(self.f,self.approach+self.legs[1])
        legs=[self.legs[1],[lane(3,x) for x in range(100,300)]]
        self.assertIsNone(decide(mask,self.f,self.approach,legs)[0])
    def test_close_and_reacquire(self):
        class Sample:
            data=None
            def read(self,pid):return 300,self.data
        source=Sample()
        nav=Navigator(source)
        def choose(k=1):
            return nav.pick(1,self.f,self.approach,[(k,b) for b in range(3)],self.legs)
        with patch('navigator.monotonic',side_effect=[.2*i for i in range(18)]):
            source.data=render(self.f,self.approach+self.legs[2])
            self.assertEqual([choose() for _ in range(3)],[None,None,2])
            source.data=None
            self.assertIsNone(choose())
            source.data=render(self.f,self.approach+self.legs[0])
            self.assertEqual([choose() for _ in range(3)],[None,None,0])
            self.assertIsNone(choose(2))
            nav.enabled=False
            self.assertIsNone(choose())
    def test_pid_guard(self):
        self.assertEqual(Reader().read(0),(0,None))
if __name__=='__main__':unittest.main()

