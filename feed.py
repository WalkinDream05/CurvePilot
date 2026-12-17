"""Local coach HUD frames. The final field is actual speed only during road loss."""
import struct
import ctypes as ct
import time

from pathlib import Path

HERE=Path(__file__).resolve().parent

from glass import frame,coords,ARROWS
from navigator import Navigator
from telemetry import read
from preview import Preview, DEFAULT
from predict import ExitBuffer, Fix, Advice, Point
from comfort import Meter, Load


# Private frame shared with renderer.dll. Game-facing pixel protocol is unchanged.
NO_ROAD=3
FORMAT=struct.Struct('<4if3i768s2048si')
EMPTY=FORMAT.pack(-1,-1,0,0,-1,0,0,-1,b'',b'',-1)

def unmatched(f,load):
    # Never forward the last manoeuvre or the last advisory to an unknown road.
    measured=round(f.speed)
    if not 0<=measured<=999:measured=-1
    return FORMAT.pack(-1,-1,0,NO_ROAD,load.fraction if load else -1,0,0,-1,b'',b'',measured)

def road_lost(raw):
    return struct.unpack_from('<i',raw,12)[0]==NO_ROAD

def packet(f,net,path,tip,display,load):
    if f is None:return EMPTY
    if not path and not net.branches:return unmatched(f,load)
    speed,distance,tone,source,ratio,arrow,na,road,nr,mark=frame(f,net,path,tip,display,load)
    if na>96 or nr>256:
        return unmatched(f,load)
    return FORMAT.pack(speed,distance,tone,source,ratio,na,nr,mark,bytes(arrow),bytes(road),-1)


def sample():
    arrow=ARROWS[1]
    road=[(290+64*(i/30)**2,120-i*3.15) for i in range(31)]
    return FORMAT.pack(65,180,0,0,.38,len(arrow),len(road),19,bytes(coords(arrow)),bytes(coords(road)),-1)

class Source:
    def __init__(self,folder):
        self.net=Preview(folder)
        self.net.nav=Navigator()
        self.reset()
        self.key=None
    def reset(self):
        self.meter=Meter()
        self.buf=ExitBuffer()
        self.net.nav.reset()
    def next(self,cfg):
        msg,f=read()
        pid=read.pid
        key=(pid,cfg['look'],cfg['lamps'],cfg['straight'],cfg['gps'],cfg['comfort'])
        if key!=self.key:
            self.key=key
            self.net.look,self.net.lamps,self.net.straight,self.net.nav.enabled=key[1:5]
            self.reset()
        if f is None:return EMPTY,msg
        path,tip=self.net.forecast(f,cfg['comfort']/10,pid)
        context=(pid,self.net.selected,self.net.by_straight,self.net.by_signal)
        display=self.buf.update(tip,f,context,time.monotonic())
        load=self.meter.update(f)
        state=packet(f,self.net,path,tip,display,load)
        if road_lost(state):
            self.buf.reset()
            return state,'道路未匹配  ·  实际车速 %d km/h'%round(f.speed)
        nav='转向灯' if self.net.by_signal else '默认直行' if self.net.by_straight else self.net.nav.status
        return state,'实时  ·  %d km/h  ·  %s'%(round(f.speed),nav)

class Renderer:
    def __init__(self):
        self.api=ct.CDLL(str(HERE/'renderer.dll'))
        self.api.paint.argtypes=[ct.c_void_p]+[ct.c_int]*4+[ct.c_void_p,ct.c_int]
        self.api.finish.restype=self.api.releaseFeed.restype=None
        self.out=ct.create_string_buffer(512*256*3)
        if not self.api.start():raise RuntimeError('无法启动绘图服务')
    def paint(self,raw,cfg,preview=True):
        if not cfg['bar']:raw=raw[:16]+struct.pack('<f',-1)+raw[20:]
        dest=self.out if preview else None
        if not self.api.paint(raw,len(raw),cfg['zoom'],-cfg['height'],cfg['light'],dest,len(self.out)):
            raise ValueError('HUD 帧无效或通道未打开')
        if preview:return b'P6\n512 256\n255\n'+self.out.raw
