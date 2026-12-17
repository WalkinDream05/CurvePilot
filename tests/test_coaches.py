"""Integration tests against local game files. No game, profile or mod directory writes."""
from pathlib import Path
import io, struct, unittest, zipfile, math
from unittest.mock import patch
from tempfile import TemporaryDirectory
import coaches as c, install, library

def i32(buf,pos=0):return struct.unpack_from('<I',buf,pos)[0]
def vec(buf,pos):return struct.unpack_from('<3f',buf,pos)
def materials(d):
    count=i32(d,4)
    table=i32(d,56)
    return [d[i32(d,table+4*i):].split(b'\0',1)[0] for i in range(count)]
def parts(buf):
    num=i32(buf,4)
    for i in range(num):
        off=136+i*100
        n,count,_,_,mat=struct.unpack_from('<5I',buf,off)
        stride=i32(buf,off+60)
        vertices=i32(buf,off+64)
        faces=i32(buf,off+96)
        yield (mat,buf[vertices:vertices+stride*count],buf[faces:faces+2*n])

class Coaches(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=library.discover()
        if not cls.root:raise unittest.SkipTest('Local game required')
        cls.old=c.extract(cls.root)
        cls.raw=c.build(cls.root)
        cls.z=zipfile.ZipFile(io.BytesIO(cls.raw))
        cls.addClassCleanup(cls.z.close)
    def test_reproducible(self):
        self.assertEqual(c.sha(self.raw),install.HASHES[install.MODEL])
        self.assertIsNone(self.z.testzip())
        self.assertEqual(len(self.z.namelist()),11)
        self.assertFalse(any(s.startswith('def/') or 'tpanel' in s for s in self.z.namelist()))
    def test_five_cabins(self):
        count=0
        for brand,(variants,*_) in c.FLEET.items():
            d=self.z.read(c.mirror(brand)+'pmg')
            _,quad,indices=list(parts(d))[-1]
            self.assertEqual(struct.unpack('<6H',indices),(0,1,2,1,3,2))
            for v in variants:
                loc=c.anchor(self.old[c.cabin(brand,v)])
                verts=[tuple(x+y for x,y in zip(vec(quad,i*36),loc)) for i in range(4)]
                center=tuple(sum(axis)/4 for axis in zip(*verts))
                self.assertLess(math.dist(center,(0,-.215,-.930)),1e-6)
                self.assertAlmostEqual(math.dist(verts[0],verts[1]),.18,places=6)
                self.assertAlmostEqual(math.dist(verts[0],verts[2]),.09,places=6)
                count+=1
        self.assertEqual(count,5)
    def test_preserve_mirrors(self):
        for brand in c.FLEET:
            key=c.mirror(brand)
            old,new=self.old[key+'pmg'],self.z.read(key+'pmg')
            self.assertEqual(list(parts(old)),list(parts(new))[:-1])
            mats=materials(self.z.read(key+'pmd'))
            self.assertEqual(materials(self.old[key+'pmd']),mats[:-1])
            self.assertEqual(list(parts(new))[-1][0],len(mats)-1)
            self.assertIn(mats[-1].decode()[1:],self.z.namelist())
            self.assertEqual(i32(new,120),len(mats))
            self.assertEqual(i32(new,104)+i32(new,108),len(new))
            for i,(mat,verts,faces) in enumerate(parts(new)):
                off=136+100*i
                self.assertEqual(mat,i)
                stride=i32(new,off+60)
                self.assertEqual(len(verts),i32(new,off+4)*stride)
                self.assertLess(max(n[0] for n in struct.iter_unpack('<H',faces)),len(verts)//stride)
                for k in range(0,len(verts),stride):
                    pos=vec(verts,k)
                    self.assertLessEqual(math.dist(pos,vec(new,32)),struct.unpack_from('<f',new,44)[0]+1e-5)
                    for mn,x,mx in zip(vec(new,48),pos,vec(new,60)):
                        self.assertTrue(mn-1e-5<=x<=mx+1e-5)
    def test_marker(self):
        pixels=self.z.read(c.BASE+'cp_ui.dds')[148:]
        for row in (0,255):
            start=row*2048
            self.assertEqual(pixels[start+1:start+65:4],b'CP03:6d8472f1HUD')
    def test_changed_dlc(self):
        changed=dict(self.old)
        changed[c.mirror('volvo_9700_23')+'pmd']=b'bad'
        with patch('coaches.extract',return_value=changed),self.assertRaises(ValueError):c.build(self.root)
    def test_prior_mod_untouched(self):
        with TemporaryDirectory() as temp:
            base=Path(temp)
            inst=install.Install(self.root,base,base/'docs')
            # Redirect all component targets to the sandbox before exercising deployment.
            inst.paths={key:base/'dry'/p.name for key,p in inst.paths.items()}
            folder=base/'dry'
            folder.mkdir()
            prior=folder/'CurvePilot_MAN_Glass_02.scs'
            prior.write_bytes(c.TEMPLATE.read_bytes())
            with patch('install.stopped'),patch.object(inst,'inspect',return_value={'test':'缺少'}):
                inst.apply()
                self.assertEqual(inst.paths[c.NAME].read_bytes(),self.raw)
                inst.apply(True)
                self.assertEqual(prior.read_bytes(),c.TEMPLATE.read_bytes())
                self.assertFalse(inst.paths[c.NAME].exists())
