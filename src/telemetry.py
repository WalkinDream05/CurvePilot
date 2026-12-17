"""Read a coherent copy of the latest sample, never create the mapping."""
import ctypes as ct
import struct, math
from typing import NamedTuple
class Fix(NamedTuple):
    x:float; z:float; y:float; angle:float; speed:float; limit:float
    ax:float=0.; az:float=0.; sat:float=-1.
    signals:int=-1
kernel=ct.WinDLL('kernel32',use_last_error=True)
def api(name,out,*args):
    fn=getattr(kernel,name);fn.argtypes=args;fn.restype=out;return fn
P,U=ct.c_void_p,ct.c_uint32
op=api('OpenFileMappingW',P,U,U,ct.c_wchar_p)
view=api('MapViewOfFile',P,P,U,U,U,ct.c_size_t)
close=api('CloseHandle',U,P)
unmap=api('UnmapViewOfFile',U,P)
clock=api('GetTickCount64',ct.c_uint64)
def signals(pid):
    handle=op(4,0,f'Local\\TsukiCurveSignals1_{pid}')
    if not handle:return -1
    p=view(handle,4,0,0,24)
    try:
        if not p:return -1
        for _ in range(4):
            seq,tag,owner,bits,tick=struct.unpack('<4IQ',ct.string_at(p,24))
            if seq&1 or seq!=U.from_address(p).value:continue
            if owner==pid and tag==0x43505331 and bits&8 and abs(clock()-tick)<600:
                return bits&7
            break
        return -1
    finally:
        if p:unmap(p)
        close(handle)

def read():
    read.pid=0
    handle=op(4,0,'Local\\TsukiCurvePilot11')
    if not handle:return '等待游戏加载插件',None
    p=view(handle,4,0,0,72)
    try:
        if not p:return '无法读取遥测',None
        for _ in range(6):
            seq=U.from_address(p).value
            if seq&1:continue
            buf=ct.string_at(p,72)
            if seq!=U.from_address(p).value:continue
            _,tag,pid,active,tick,x,y,z,h,speed,lim,ax,az,sat=struct.unpack('<4IQ3d6f',buf)
            if tag!=0x43503131 or not all(map(math.isfinite,(x,y,z,h,speed,lim,ax,az,sat))):return '数据无效',None
            if not active:return '已连接 · 暂停或在菜单中',None
            if abs(clock()-tick)>1200:return '等待新一帧数据',None
            if speed<-.3:return '倒车 · 预测暂停',None
            read.pid=pid
            return '实时',Fix(x,z,y,-math.pi/2-h*math.tau,max(0,speed*3.6),lim*3.6,ax,az,sat,signals(pid))
        return '正在同步',None
    finally:
        if p:unmap(p)
        close(handle)
if __name__=='__main__':print(read())

