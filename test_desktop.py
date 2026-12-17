import tempfile, unittest, subprocess
from pathlib import Path
from unittest.mock import patch
import coaches
import library as lib, install, feed, app, roads

class Desktop(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data=Path(tmp.name)
        self.main=self.data/'Steam'
        lib2=self.data/'其他游戏'
        self.root=lib2/'steamapps/common'/lib.GAME
        (self.root/lib.BIN).mkdir(parents=True)
        (self.main/'steamapps').mkdir(parents=True)
        (self.main/'steamapps/libraryfolders.vdf').write_text('"path" "'+str(lib2).replace('\\','\\\\')+'"',encoding='utf8')
        for name in [lib.BIN/'eurotrucks2.exe','base_map.scs','base.scs','def.scs','dlc_bus.scs',lib.BIN/'dxgi.dll']:
            (self.root/name).write_bytes(b'Test')
        self.inst=install.Install(self.root,self.data,self.data/'Documents')
        fixture=b'generated coach model'
        for mock in [patch('coaches.build',return_value=fixture),
                     patch.dict(install.HASHES,{install.MODEL:coaches.sha(fixture)}),
                     patch('install.RUNTIME',lib.sha(self.inst.bin/'dxgi.dll')),patch('install.stopped')]:
            mock.start()
            self.addCleanup(mock.stop)
    def test_library2(self):
        self.assertEqual(lib.discover(self.main),self.root)
    def test_cache_corruption_and_dlc(self):
        key=lib.fingerprint(self.root)
        with patch('roads.build') as r,patch('junctions.models'),patch('junctions.placements',return_value=(None,None)),patch('junctions.bake') as j:
            def write(dst,name):
                (dst/name).write_bytes(b'good')
                return 11111
            r.side_effect=lambda root,dst,cb:write(dst,'roads.bin')
            j.side_effect=lambda *args:write(args[-1],'junctions.bin')
            dst,*_=lib.build(self.root,self.data,lambda *a:None)
            self.assertEqual(lib.cache(self.root,self.data)[0],dst)
            (dst/'junctions.bin').write_bytes(b'bad')
            self.assertIsNone(lib.cache(self.root,self.data))
        (self.root/'dlc_fr.scs').touch()
        self.assertNotEqual(lib.fingerprint(self.root),key)
    def test_existing_stable_remains(self):
        p=self.inst.paths[install.MODEL]
        p.parent.mkdir(parents=True)
        p.write_bytes(b'generated coach model')
        self.inst.apply()
        self.inst.apply()
        self.assertEqual(len(self.inst.owned()),3)
        self.assertEqual(set(self.inst.inspect().values()),{'匹配'})
        self.inst.apply(True)
        self.assertEqual([x for x in self.inst.paths.values() if x.exists()],[p])
        self.assertEqual(len(list(self.inst.data.glob('restore-*/*'))),3)
    def test_collision(self):
        p=self.inst.paths['CurvePilotGlass.addon64']
        p.write_bytes(b'Other')
        with self.assertRaises(ValueError):self.inst.apply()
        self.assertEqual(p.read_bytes(),b'Other')
        self.assertFalse(self.inst.paths[install.MODEL].exists())
    def test_runtime_mismatch(self):
        (self.inst.bin/'dxgi.dll').write_bytes(b'unknown')
        with self.assertRaises(ValueError):self.inst.apply()
    def test_changed_file(self):
        self.inst.apply()
        p=self.inst.paths[install.MODEL]
        p.write_bytes(b'edited')
        self.inst.apply(True)
        self.assertEqual(p.read_bytes(),b'edited')
    def test_failure_undo(self):
        (self.inst.bin/'plugins').write_bytes(b'not a directory')
        with self.assertRaises(OSError):self.inst.apply()
        self.assertFalse(any(p.exists() for p in self.inst.paths.values()))
    def test_bad_config(self):
        lib.save(self.data/'settings.json',dict(light=0,gps='yes',look=500,root=str(self.root)))
        cfg,root=app.settings(self.data)
        self.assertEqual([cfg['light'],cfg['gps'],cfg['look'],root],[100,True,500,self.root])
    def test_pixel_controls(self):
        renderer=feed.Renderer()
        self.addCleanup(renderer.api.finish)
        raw=feed.sample()
        a=renderer.paint(raw,app.DEFAULT)
        for key,val in [('height',16),('height',-16),('light',50),('zoom',75),('bar',False)]:
            self.assertNotEqual(a,renderer.paint(raw,dict(app.DEFAULT,**{key:val})))
        with self.assertRaises(ValueError):renderer.paint(raw,dict(app.DEFAULT,zoom=250))
    def test_live_route(self):
        src=feed.Source(roads.DATA)
        f=feed.Fix(11363.6335754,29886.9798279,16.28968,-1.57156,56.76,70,signals=2)
        with patch('feed.read',return_value=('ok',f)) as read:
            read.pid=100
            cfg=dict(app.DEFAULT,gps=False,look=320)
            raw,_=src.next(cfg)
            self.assertEqual(src.net.look,320)
            self.assertEqual(feed.FORMAT.unpack(raw)[0],20)
            self.assertTrue(src.net.by_signal)
            src.next(dict(cfg,lamps=False))
            self.assertFalse(src.net.by_signal)
            read.return_value=('pause',None)
            read.pid=0
            self.assertEqual(src.next(cfg)[0],feed.EMPTY)

if __name__=='__main__':unittest.main()
