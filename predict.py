"""Geometric curve preview. Coordinates in simulation metres, speeds in km/h."""
import math
from bisect import bisect_left
from math import sin,cos,pi,hypot,sqrt
from functools import lru_cache
from collections import defaultdict
from typing import NamedTuple
from roads import INDEX,ROAD
from telemetry import Fix

LOOK=420
BRAKE=1.5
class Point(NamedTuple):
    x:float; z:float; y:float; angle:float; k:float
class Advice(NamedTuple):
    speed:int; distance:float; radius:float; side:str; start:float; now:float; curve:int
    pair:tuple | None=None
@lru_cache(maxsize=2500)
def arc(row):
    uid,a,b,x,z,y,t,X,Z,Y,T,L,pack=row
    # Cubic Hermite centreline with tangent scale equal to horizontal chord.
    d=hypot(X-x,Z-z)
    u,v=cos(t)*d,sin(t)*d
    U,V=cos(T)*d,sin(T)*d
    A,B=2*(x-X)+u+U,2*(z-Z)+v+V
    C,D=3*(X-x)-2*u-U,3*(Z-z)-2*v-V
    n=max(3,math.ceil(L/3))
    pts=[]
    for i in range(n+1):
        r=i/n
        dx,dz=(3*A*r+2*C)*r+u,(3*B*r+2*D)*r+v
        mag=hypot(dx,dz)
        k=(dx*(6*B*r+2*D)-dz*(6*A*r+2*C))/max(.001,mag**3)
        pts.append(Point(x+((A*r+C)*r+u)*r,z+((B*r+D)*r+v)*r,y+(Y-y)*r,math.atan2(dz,dx),k))
    return pts
def flip(p):return Point(p.x,p.z,p.y,p.angle+pi,-p.k)
def span(points):
    length=0.
    for i,p in enumerate(points):
        if i:length+=hypot(p.x-last.x,p.z-last.z)
        last=p
        yield length,p
class Bend(NamedTuple):
    distance: float
    side: str
    radius: float
    curve: int
    work: float


def _groups(bends):
    """Split at a reversal, a straight, or a sustained easing and retightening."""
    groups = []
    for b in bends:
        if not groups or b.side != groups[-1][-1].side or b.distance - groups[-1][-1].distance > 10:
            groups.append([])
        groups[-1].append(b)
    for group in groups:
        start = low = crest = 0
        for i, b in enumerate(group):
            if b.curve >= group[crest].curve:
                crest = i
            if (group[crest].curve >= max(group[low].curve, b.curve) + 15
                    and group[crest].distance - group[low].distance >= 8
                    and b.distance - group[crest].distance >= 8):
                yield group[start:crest]
                start = crest
                low = crest = i
            elif b.curve <= group[low].curve:
                low = crest = i
        yield group[start:]


def _linked(first, second, limit):
    a = min(first, key=lambda b:b.curve)
    b = min(second, key=lambda b:b.curve)
    if b.distance - a.distance < 12:
        return None
    v = min(a.curve, limit) / 3.6
    w = min(b.curve, limit) / 3.6
    # Use the same point for planning, displaying and timing the entry.
    # Work is the available reduction in squared speed, in (m/s)^2.
    available = b.work - a.work
    # Check whether a 5 km/h increase would be useful before braking
    # again. Allow 1 m/s² to regain speed, then 2.5 seconds of coasting.
    peak = min(v+5/3.6, limit/3.6) if w <= v else v
    regain = BRAKE * max(0, peak*peak-v*v)
    if available > regain + max(0, peak*peak-w*w) + 2*BRAKE*peak*2.5:
        return None
    # Upper bound at the first bend if we need to keep slowing in it.
    entry = v*3.6 if v*v <= w*w+available else 5*math.floor((3.6*sqrt(w*w+available)+1e-6)/5)
    return a, b, round(entry), round(w*3.6)


def advise(path, speed, limit=0, comfort=3.0, look=LOOK):
    if len(path) < 3 or path[-1][0] < 6:
        return None
    # Cumulative braking capacity on the resolved route. On tighter
    # curves budget less longitudinal acceleration than on a straight.
    distances, work, bends = [0.], [0.], []
    previous = None
    for dist, p in path:
        if dist > look or dist < distances[-1] or dist-distances[-1] > 6:
            break
        k = abs(p.k)
        decel = BRAKE - .7*min(1., max(0., (k-.002)/.008))
        if dist > distances[-1]:
            work.append(work[-1] + (dist-distances[-1])*(decel+(previous or decel)))
            distances.append(dist)
        previous = decel
        if k < .001:
            continue
        radius = 1/k
        target = 3.6*sqrt(comfort*max(1, radius-min(3, radius*.1)))
        if target <= 110:
            curve = 5*math.floor((target+1e-6)/5)
            bends.append(Bend(dist, '右' if p.k > 0 else '左', radius, curve, work[-1]))
    if not bends or distances[-1] < 6:
        return None

    def interpolate(xs, ys, x):
        if x <= 0:
            return 0.
        j = bisect_left(xs, x)
        if j >= len(xs):
            return ys[-1]
        return ys[j-1] + (ys[j]-ys[j-1])*(x-xs[j-1])/(xs[j]-xs[j-1])

    reaction = speed/3.6
    lost = interpolate(distances, work, reaction)
    def budget(b):
        return (b.curve/3.6)**2 + max(0., b.work-lost)

    def brake_start(b):
        need = max(0., (speed**2-b.curve**2)/3.6**2)
        remain = b.work-need
        if remain < 0:
            return remain/(2*BRAKE)-reaction
        return interpolate(work, distances, remain)-reaction

    controlling = min(bends, key=budget)
    # A bend already below its geometric limit must not hide a second
    # bend requiring an upcoming slowdown.
    if controlling.curve >= speed - 1:
        controlling = min((b for b in bends if b.curve < speed - 1),
                          key=budget, default=controlling)
    selected = controlling
    start = min((brake_start(b) for b in bends if b.curve < speed),
                default=controlling.distance-reaction)
    cap = round(limit) if limit > 0 else math.inf
    groups = list(_groups(bends))
    index = next(i for i,g in enumerate(groups) if controlling in g)
    pair = None
    for i in (index-1, index):
        if i < 0 or i+1 >= len(groups):
            continue
        link = _linked(groups[i], groups[i+1], cap)
        if not link:
            continue
        a, b, entry, following = link
        # If a second slowdown would begin almost immediately, carry its
        # lower target through the intervening gap. Never delay braking.
        if index == i and b.curve < controlling.curve:
            selected = b
        if speed > entry:
            start = min(start, brake_start(a._replace(curve=entry)))
        pair = ((a.side, entry, a.distance), (b.side, following, b.distance))
        break
    if speed > cap:
        start = min(0., start)
    return Advice(min(selected.curve, cap), selected.distance, selected.radius,
                  selected.side, start, sqrt(budget(controlling))*3.6, selected.curve, pair)

class ExitBuffer:
    """Hold only the displayed number for up to 1.3 s after an apex."""
    def __init__(self):
        self.reset()

    def reset(self):
        self.until = 0.
        self.value = None
        self.previous = None

    def update(self, tip, f, context, now):
        if not tip or not f:
            self.reset()
            return None
        if self.previous:
            last, old, key = self.previous
            if (context != key or not 0 < now-last < .5
                    or hypot(f.x-old.x,f.z-old.z) > max(6., (now-last)*(f.speed/3.6+8)*2)
                    or cos(f.angle-old.angle) < .85):
                self.reset()
        self.previous = now, f, context
        if self.value is not None and tip.speed > self.value and now < self.until:
            return self.value
        if tip.distance <= 8 and tip.speed > 0:
            self.until, self.value = now+1.3, tip.speed
        else:
            self.value = None
        return tip.speed


class Network:
    def __init__(self,index=INDEX):
        self.rows={};self.grid=defaultdict(list);self.links=defaultdict(list)
        for row in ROAD.iter_unpack(index.read_bytes()):
            uid,a,b,x,z,_,_,X,Z,_,_,L,_=row
            self.rows[uid]=row
            self.links[a].append(uid);self.links[b].append(uid)
            pad=L*.16+17
            for i in range(math.floor((min(x,X)-pad)/100),math.floor((max(x,X)+pad)/100)+1):
                for j in range(math.floor((min(z,Z)-pad)/100),math.floor((max(z,Z)+pad)/100)+1):
                    self.grid[i,j].append(uid)
    def match(self,f):
        best={}
        for uid in self.grid.get((math.floor(f.x/100),math.floor(f.z/100)),()):
            row=self.rows[uid]
            pts=arc(row)
            for i,p in enumerate(pts):
                dx,dz,dy=f.x-p.x,f.z-p.z,f.y-p.y
                if abs(dx)>16 or abs(dz)>16 or abs(dy)>6:continue
                if i in (0,len(pts)-1) and (dx*cos(p.angle)+dz*sin(p.angle))*(1 if i else -1)>3.5:continue
                dot=cos(f.angle-p.angle)
                if abs(dot)<.78:continue
                cost=dx*dx+dz*dz+dy*dy*2.5+220*(1-abs(dot))
                if cost>196:continue
                if uid not in best or cost<best[uid][0]:best[uid]=(cost,uid,i,1 if dot>0 else -1)
        if not best:return None
        order=sorted(best.values())
        cost,uid,i,sign=order[0]
        if len(order)>1 and order[1][0]-cost<5 and not set(self.rows[uid][1:3]).intersection(self.rows[order[1][1]][1:3]):return None
        return uid,i,sign
    def follow(self,uid,i=0,sign=1,look=LOOK):
        pts=[];visited=set();length=0
        while uid not in visited:
            visited.add(uid)
            row=self.rows[uid];chunk=arc(row)
            for j in range(i,len(chunk) if sign==1 else -1,sign):
                p=chunk[j] if sign==1 else flip(chunk[j])
                if pts:
                    gap=hypot(p.x-pts[-1].x,p.z-pts[-1].z)
                    if gap<.001:continue
                    length+=gap
                pts.append(p)
                if length>=look:return list(span(pts))
            node=row[2] if sign==1 else row[1]
            links=self.links[node]
            if len(links)!=2:break
            nxt=links[0] if links[1]==uid else links[1]
            nr=self.rows[nxt]
            sign=1 if nr[1]==node else -1
            i=0 if sign==1 else len(arc(nr))-1
            if cos(pts[-1].angle-arc(nr)[i].angle)*sign<.975:break
            uid=nxt
        return list(span(pts))
    def forecast(self,f,comfort=3):
        match=self.match(f)
        if not match:return [],None
        path=self.follow(*match)
        return path,advise(path,f.speed,f.limit,comfort)

