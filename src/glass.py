"""Small non-interactive windscreen overlay. All distances are simulation metres."""
import ctypes as ct
import json
from math import isfinite
from math import sin,cos
from pathlib import Path
from resources import NATIVE

HERE=Path(__file__).resolve().parent

# Filled arrow outlines, in a 100 x 100 view box. Negative keys are mirrors.
SHAPES={
    0:'M44 94 L44 33 L24 47 L50 5 L76 47 L56 33 L56 94 Z',
    1:'M21 94 C21 61 33 39 59 22 L40 16 L88 6 L72 53 L67 33 C44 48 34 66 34 94 Z',
    2:'M17 94 L17 64 C17 39 31 26 55 26 L61 26 L51 10 L95 32 L51 55 L61 39 L55 39 C39 39 30 46 30 64 L30 94 Z',
    3:'M44 94 L44 75 C44 57 36 45 24 36 L21 52 L5 11 L47 21 L33 27 C40 33 46 40 50 48 C54 40 60 33 67 27 L53 21 L95 11 L79 52 L76 36 C64 45 56 57 56 75 L56 94 Z'
}

def outline(key):
    tokens=iter(SHAPES[abs(key)].split())
    points=[]
    def point(x):
        return (12+(100-x if key<0 else x),6+float(next(tokens)))
    for cmd in tokens:
        if cmd=='Z':break
        p=point(float(cmd[1:]))
        if cmd[0] in 'ML':
            points.append(p)
        else:
            a=points[-1]
            b=point(float(next(tokens)))
            c=point(float(next(tokens)))
            for i in range(1,21):
                t=i/20
                points.append(tuple((1-t)**3*x+3*(1-t)**2*t*y+3*(1-t)*t*t*z+t**3*w
                                    for x,y,z,w in zip(a,p,b,c)))
    return points

ARROWS={i:outline(i) for i in (-2,-1,0,1,2,3)}


def direction(f,net,a,path):
    # Distances under arrows belong to the manoeuvre, not necessarily
    # the minimum speed point further down the selected route.
    fork=bool(net.branches)
    fd=net.fork_at if fork else float('inf')
    if a and (not fork or (fd>260 and a.distance+8 < fd)):
        side,d=a.side,a.distance
        if a.pair and a.pair[0][2]+8<d:
            side,_,d=a.pair[0]
        return (1 if side=='右' else -1),d,0
    if fork:
        if net.selected is None:return 3,fd,2
        if net.by_straight:return 0,fd,2
        angle=net.branches[net.selected][0]
        by_lamp=net.by_signal
        magnitude=2 if abs(angle)>.65 else 1 if abs(angle)>(.06 if by_lamp else .13) else 0
        return (-magnitude if angle<0 else magnitude),fd,int(by_lamp)
    if not path or path[-1][0]<35:return None,None,0
    # Straight when the verified road is roughly straight. A shallow
    # curve may have no target speed while the road still changes heading.
    p=min(path,key=lambda e:abs(e[0]-80))[1]
    angle=sin(p.angle-f.angle)
    return (1 if angle>.13 else -1 if angle<-.13 else 0),None,0


def route(f,path,a):
    pts=[]
    for d,p in path:
        dx,dz=p.x-f.x,p.z-f.z
        x=-dx*sin(f.angle)+dz*cos(f.angle)
        y=dx*cos(f.angle)+dz*sin(f.angle)
        pts.append((x,y))
    if len(pts)<2:return [],-1
    x0=min(x for x,y in pts);x1=max(x for x,y in pts)
    y0=min(y for x,y in pts);y1=max(y for x,y in pts)
    scale=min(2.2,78/max(1,x1-x0),99/max(1,y1-y0))
    u=318-(x1+x0)*.5*scale
    marker=next((i for i,(d,p) in enumerate(path) if a and abs(d-a.distance)<.01),-1)
    return [(u+x*scale,121-(y-y0)*scale) for x,y in pts],marker


def coords(values):
    return (ct.c_float*(2*len(values)))(*(v for xy in values for v in xy))

P=ct.POINTER(ct.c_float)
I,F=ct.c_int,ct.c_float
ARGS=[I,I,I,I,F,P,I,P,I,I]

def frame(f,net,path,a,display,load):
    key,d,source=direction(f,net,a,path)
    arrow=ARROWS.get(key,[])
    road,mark=route(f,path,a)
    tone=0
    if a and f.speed>a.speed+1:
        tone=2 if a.start<=0 else 1
    return (display if display is not None else -1,round(d) if d is not None else -1,
            tone,source,load.fraction if load else -1,coords(arrow),len(arrow),
            coords(road),len(road),mark)


DEFAULTS=(.5,.617,1.,222)
OPACITIES=(165,195,222,245)
SETTINGS=HERE/'hud_settings.json'

def read_settings(path):
    try:
        cfg=json.loads(path.read_text(encoding='utf-8-sig'))
        x,y,zoom,alpha=(cfg[k] for k in ('x','y','zoom','alpha'))
        if (all(isfinite(v) for v in (x,y,zoom)) and .25<=x<=.75 and .24<=y<=.79
                and .75<=zoom<=1.5 and type(alpha) is int and alpha in OPACITIES):
            return x,y,zoom,alpha
    except (OSError,ValueError,KeyError,TypeError,OverflowError):
        pass
    return DEFAULTS


class Glass:
    def __init__(self,enabled=True,settings=SETTINGS):
        self.lib=ct.CDLL(str(NATIVE/'glass.dll'))
        self.lib.draw_hud.argtypes=[ct.c_uint32,*ARGS,F,F,F,I]
        self.lib.draw_hud.restype=I
        self.lib.hide_hud.restype=self.lib.close_hud.restype=None
        self.enabled=enabled
        self.settings=settings
        self.x,self.y,self.zoom,self.alpha=read_settings(settings)
        self.status=0
    def adjust(self,key):
        if key=='h':self.enabled=not self.enabled
        if key=='Left':self.x=max(.25,self.x-.02)
        if key=='Right':self.x=min(.75,self.x+.02)
        if key=='Up':self.y=max(.24,self.y-.02)
        if key=='Down':self.y=min(.79,self.y+.02)
        if key=='minus':self.zoom=max(.75,self.zoom-.1)
        if key in ('equal','plus'):self.zoom=min(1.5,self.zoom+.1)
        if key=='o':self.alpha={222:245,245:165,165:195,195:222}[self.alpha]
        if key=='Home':self.x,self.y,self.zoom,self.alpha=DEFAULTS
        if key in ('Home','Up','Down','Left','Right','minus','plus','equal','o'):
            cfg=dict(x=round(self.x,4),y=round(self.y,4),zoom=round(self.zoom,3),alpha=self.alpha)
            temp=self.settings.with_suffix('.tmp')
            try:
                temp.write_text(json.dumps(cfg),encoding='utf8')
                temp.replace(self.settings)
            except OSError:pass
        if not self.enabled:self.hide()
    def hide(self):
        self.lib.hide_hud()
        self.status=0
    def draw(self,pid,f,net,path,a,display,load):
        if not self.enabled or not pid or not f or (not path and not net.branches):
            self.hide()
            return
        self.status=self.lib.draw_hud(pid,*frame(f,net,path,a,display,load),
                                      self.x,self.y,self.zoom,self.alpha)
        if self.status<0:self.lib.hide_hud()
    def close(self):
        self.lib.close_hud()

