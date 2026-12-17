"""Regression coverage for live driving with no trustworthy road."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from feed import Source, Fix, Load, packet, unmatched, sample, Renderer, FORMAT, EMPTY, road_lost
from app import DEFAULT
import roads

DRIVE=Fix(11363.6335754,29886.9798279,16.28968,-1.57156,56.76,70,signals=2)
UNKNOWN=DRIVE._replace(x=900000,z=900000,speed=82)
SETTINGS=dict(DEFAULT,gps=False)

class NoRoad(TestCase):
    def test_no_stale_fields(self):
        raw=packet(UNKNOWN,SimpleNamespace(branches=[]),[],None,20,Load(2.,0.))
        speed,distance,tone,source,ratio,na,nr,mark,arrow,route,actual=FORMAT.unpack(raw)
        self.assertTrue(road_lost(raw))
        self.assertEqual((speed,distance,tone,na,nr,mark,actual),(-1,-1,0,0,0,-1,82))
        self.assertFalse(any(arrow+route))
        self.assertAlmostEqual(ratio,.4)
    def test_hidden_only_without_telemetry(self):
        self.assertEqual(packet(None,None,[],None,None,None),EMPTY)
        self.assertFalse(road_lost(EMPTY))
        self.assertFalse(road_lost(sample()))
    def test_idle_is_visible(self):
        renderer=Renderer()
        self.addCleanup(renderer.api.finish)
        off=dict(SETTINGS,bar=False)
        stopped=unmatched(UNKNOWN._replace(speed=0),None)
        self.assertEqual(FORMAT.unpack(stopped)[-1],0)
        self.assertNotEqual(renderer.paint(stopped,off),renderer.paint(EMPTY,off))
        self.assertNotEqual(renderer.paint(stopped,off),renderer.paint(unmatched(UNKNOWN,None),off))
    def test_bar_control(self):
        renderer=Renderer()
        self.addCleanup(renderer.api.finish)
        off=dict(SETTINGS,bar=False)
        a,b=(unmatched(UNKNOWN,Load(n,0.)) for n in (1.,4.8))
        self.assertEqual(renderer.paint(a,off),renderer.paint(b,off))
        self.assertNotEqual(renderer.paint(a,SETTINGS),renderer.paint(b,SETTINGS))
    def test_ambiguous_fork_is_not_lost(self):
        net=SimpleNamespace(branches=[(-.5,25),(.8,20)],selected=None,fork_at=28)
        raw=packet(DRIVE,net,[],None,None,None)
        self.assertFalse(road_lost(raw))
        self.assertGreater(FORMAT.unpack(raw)[5],0)
    def test_reconnect(self):
        src=Source(roads.DATA)
        with patch('feed.read',return_value=('ok',DRIVE)) as stream:
            stream.pid=456
            raw,_=src.next(SETTINGS)
            self.assertEqual(FORMAT.unpack(raw)[0],20)
            for n in (82,83,79,0):
                stream.return_value=('ok',UNKNOWN._replace(speed=n))
                raw,status=src.next(SETTINGS)
                self.assertTrue(road_lost(raw))
                self.assertEqual(FORMAT.unpack(raw)[-1],n)
                self.assertIsNone(src.buf.value)
                self.assertIn('道路未匹配',status)
            stream.return_value=('ok',DRIVE._replace(signals=0))
            raw,_=src.next(SETTINGS)
            self.assertEqual(FORMAT.unpack(raw)[0],30)
            self.assertFalse(road_lost(raw))
            stream.pid=0
            stream.return_value=('pause',None)
            self.assertEqual(src.next(SETTINGS)[0],EMPTY)
