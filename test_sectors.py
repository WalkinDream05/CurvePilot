import struct,unittest
from roads import NODE,node_bounds,records
from predict import Point
from preview import resolve_seam

def sector(flags,links=(),start=320):
    header=bytearray(start)
    struct.pack_into('<5I',header,0,907,7668833,0,3,1)
    struct.pack_into('<I',header,20,8)
    rows=b''.join(NODE.pack(i,256*i,0,256*i,1,0,0,0,i+100,i+101,flag)
                  for i,flag in enumerate(flags,1))
    return header+struct.pack('<I',len(flags))+rows+struct.pack('<I',len(links))+b''.join(struct.pack('<Q',x) for x in links)

class Sectors(unittest.TestCase):
    def test_flags_are_not_counts(self):
        for n in (250,519):
            d=sector([1]*n)
            nodes={}
            records(d,nodes,{},0)
            self.assertEqual(len(nodes),n)
            self.assertEqual(node_bounds(d),(320,324+n*56))
    def test_short_suffix_and_visibility(self):
        d=sector([1,2,1,4],(12345678,7654321))
        self.assertEqual(node_bounds(d),(320,324+4*56))
    def test_one_real_node(self):
        self.assertEqual(node_bounds(sector([1])),(320,380))
    def test_short_and_empty(self):
        self.assertIsNone(node_bounds(b''))
        self.assertIsNone(node_bounds(bytes(300)))
    def test_invalid_longer_candidate(self):
        d=sector([1,1,1])
        struct.pack_into('<I',d,320-56,4)
        self.assertEqual(node_bounds(d),(320,492))

class Seam(unittest.TestCase):
    p=Point(10,20,4,0,0)
    a=(.05,40,5,6,[p])
    b=(.08,41,6,7,[p._replace(x=10.002),p._replace(x=15)])
    def test_join(self):
        self.assertEqual(resolve_seam([self.a,self.b]),[self.b])
    def test_no_unrelated(self):
        a,b=self.a,self.b
        for choice in [(0,41,8,7,b[-1]),(0,40,6,7,b[-1]),(0,41,6,7,[self.p]),
                       (0,41,6,7,[self.p._replace(y=14),self.p]),
                       (0,41,6,7,[self.p._replace(angle=3.14),self.p]),
                       (0,41,6,7,[self.p._replace(z=25),self.p])]:
            self.assertEqual(resolve_seam([a,choice]),[a,choice])
    def test_keep_all_valid_branches(self):
        other=(.2,41,6,9,self.b[-1])
        self.assertEqual(resolve_seam([self.a,self.b,other]),[self.b,other])

