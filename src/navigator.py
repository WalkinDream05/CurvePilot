"""Perspective route matching on a transient, local ETS2 Route Advisor mask."""
import ctypes as ct
from math import sin,cos,hypot
from resources import NATIVE
W,H=448,244
class Reader:
    def __init__(self):
        self.read_map=ct.CDLL(str(NATIVE/'map_reader.dll')).read_map
        self.read_map.argtypes=[ct.c_uint32,ct.c_void_p,ct.c_int]
        self.read_map.restype=ct.c_int
        self.buf=ct.create_string_buffer(W*H)
    def read(self,pid):
        n=self.read_map(pid,self.buf,W*H)
        if n<=1:return n,None
        data=self.buf.raw
        return n,data if data.count(1)>=190 else None

def project_local(f,p):
    dx,dz=p.x-f.x,p.z-f.z
    return -dx*sin(f.angle)+dz*cos(f.angle),dx*cos(f.angle)+dz*sin(f.angle)


from time import monotonic
from statistics import median

def project(x,z,scale=1.0):
    # Perspective of the normal 3D Route Advisor, in 1600p-equivalent pixels.
    z=z*scale
    den=1+z*.9/200
    if den<.5:return None
    u,v=1.4*x*scale/den,.9*z/den
    if not (-204<u<204 and -52<v<154):return None
    return u,v

def hit(mask,u,v,r):
    x,y=round(224+u),round(168-v)
    for j in range(max(0,y-r),min(H,y+r+1),2):
        if mask.find(b'\x01',j*W+max(0,x-r),j*W+min(W,x+r+1))!=-1:return True
    return False

def sample(f,pts):
    out=[]
    for p in pts:
        x,z=project_local(f,p)
        if not out or hypot(x-out[-1][0],z-out[-1][1])>=4:out.append((x,z))
    return out

def match_scale(mask,common,lanes,scale):
    # Align the lane centreline to the displayed GPS ribbon using the shared approach.
    offsets=[]
    for x,z in common:
        uv=project(x,z,scale)
        if not uv:continue
        u,v=uv
        if not 17<v<115:continue
        j=round(168-v)*W
        xx=[i-224 for i in range(max(0,round(u)+196),min(W,round(u)+253)) if mask[j+i]]
        if len(xx)>5 and xx[-1]-xx[0]<40:offsets.append((median(xx)-u)/(1-v/200))
    shift=max(-12,min(12,median(offsets))) if offsets else 0
    def place(pt):
        pos=project(*pt,scale)
        if pos:
            u,v=pos
            return u+shift*(1-v/200),v
    def support(pos):
        u,v=pos
        if hit(mask,u,v,2):return 1.
        if hit(mask,u,v,6):return .65
        if hit(mask,u,v,10):return .25
        return 0.
    approach=[support(q) for p in common if (q:=place(p)) and q[1]>17]
    if len(approach)>=5 and sum(approach)/len(approach)<.46:return None
    lines=[]
    for lane in lanes:
        line=[]
        for pt in lane:
            uv=place(pt)
            if not uv:break
            if hypot(*uv)<20:continue
            if not line or hypot(uv[0]-line[-1][0],uv[1]-line[-1][1])>=2.5:line.append(uv)
        lines.append(line)
    if any(len(line)<4 for line in lines):return None
    scores=[]
    for i,line in enumerate(lines):
        unique=[]
        other=[p for k,l in enumerate(lines) if k!=i for p in l]
        for u,v in line:
            gap=max(10,24*(1-v/200))
            if any(abs(u-a)<gap and abs(v-b)<gap and (u-a)**2+(v-b)**2<gap*gap for a,b in other):continue
            unique.append((u,v))
        if len(unique)<4 or hypot(unique[-1][0]-unique[0][0],unique[-1][1]-unique[0][1])<11:return None
        part=unique[:24]
        hits=[support(p) for p in part]
        scores.append(sum(hits)/len(hits))
    return scores

def decide(mask,f,approach,legs):
    if not mask or len(legs) not in (2,3,4):return None,[]
    if not any(hit(mask,u,v,5) for u in (-15,0,15) for v in (23,34,-26)):return None,[]
    common=sample(f,approach)
    lanes=[sample(f,leg) for leg in legs]
    votes=[vote for s in (1.,.90,1.10) if (vote:=match_scale(mask,common,lanes,s))]
    if len(votes)<2:return None,[]
    scores=[round(median(x),3) for x in zip(*votes)]
    i,j=sorted(range(len(legs)),key=lambda i:-scores[i])[:2]
    if scores[i]<.70 or scores[i]-scores[j]<.40 or scores[j]>.43:return None,scores
    if any(vote[j]>vote[i] for vote in votes):return None,scores
    return i,scores

class Navigator:
    def __init__(self,reader=None):
        self.reader=reader or Reader()
        self.enabled=True
        self.reset()
    def reset(self):
        self.key=None;self.pending=None;self.count=0;self.lock=None
        self.last=-10.;self.status='待分岔' if self.enabled else '已关闭'
        self.scores=[]
    def pick(self,pid,f,approach,keys,legs):
        now=monotonic()
        key=tuple(keys)
        if not self.enabled or not pid:
            self.reset();return None
        if key!=self.key or now-self.last>.65:
            self.reset();self.key=key
        if now-self.last<.18:return self.lock
        self.last=now
        n,mask=self.reader.read(pid)
        i,self.scores=decide(mask,f,approach,legs)
        if i is None:
            self.pending=None;self.lock=None;self.count=0
            self.status='未匹配' if mask else ('需游戏前台' if n==0 else '未见路线')
            return None
        self.count=self.count+1 if self.pending==i else 1
        self.pending=i
        self.lock=i if self.count>=3 else None
        self.status='已匹配' if self.lock is not None else '比对中'
        return self.lock

