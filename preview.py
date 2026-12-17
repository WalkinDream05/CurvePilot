"""Join validated SCS junction lane paths to the continuous road graph."""
import json,zlib,math
from collections import defaultdict
from functools import lru_cache
from math import cos,sin,hypot,pi
from roads import DATA
from predict import Point,arc,span,Network,LOOK,advise

DEFAULT=3.3
def delta(t):return (t+pi)%(2*pi)-pi
def road_cost(f,p):
    dx,dz=f.x-p.x,f.z-p.z
    return dx*dx+dz*dz+2.5*(p.y-f.y)**2+220*(1-cos(f.angle-p.angle))

def resolve_seam(options):
    """Discard a finished lane only when its continuation shares the exact exit."""
    def finished(row):
        _,idx,_,end,tail=row
        if len(tail)!=1:return False
        p=tail[0]
        for _,other,start,_,leg in options:
            if other==idx or end!=start or len(leg)<2:continue
            q=leg[0]
            if (hypot(p.x-q.x,p.z-q.z)<.30 and abs(p.y-q.y)<.20
                    and cos(p.angle-q.angle)>.995):
                return True
        return False
    return [r for r in options if not finished(r)]

def join(points,patch):
    # Ignore lateral separation of a lane from its parent road centreline at a seam.
    if not patch:return
    if not points:
        points.extend(patch)
        return
    last=points[-1];first=patch[0]
    if cos(last.angle-first.angle)<.94 or abs(first.y-last.y)>3:return
    x=last.x-first.x;z=last.z-first.z
    if hypot(x,z)>17:return
    # Keep successive points distinct, taper the display offset along the next leg.
    for d,p in span(patch):
        if d<.01:continue
        w=max(0,1-d/65)
        points.append(Point(p.x+w*x,p.z+w*z,p.y,p.angle,p.k))

def prefix(options):
    common=[]
    for group in zip(*options):
        p=group[0]
        if any(hypot(q.x-p.x,q.z-p.z)>1 or cos(q.angle-p.angle)<.995 for q in group[1:]):break
        common.append(p)
    return common

def signal_pick(bits, angles, distance, speed):
    # A switch must unambiguously identify a branch. Do not interpret
    # hazards, lane changes far from a junction, or an unlit lamp as intent.
    if bits not in (1,2) or distance > min(260,max(130,speed/3.6*8)):
        return None
    sign = -1 if bits==1 else 1
    choices = [i for i,a in enumerate(angles) if .06 < sign*a < 2.90]
    return choices[0] if len(choices)==1 else None


def straight_pick(bits, angles):
    """Only a confirmed all-off state can imply a straight intention."""
    if bits != 0:
        return None
    candidates = [i for i,a in enumerate(angles) if abs(a) <= .13]
    return candidates[0] if len(candidates)==1 else None


class Preview(Network):
    def __init__(self,folder=DATA):
        super().__init__(folder/'roads.bin')
        self.look=LOOK
        self.lamps=True
        self.straight=True
        spec,places=json.loads(zlib.decompress((folder/'junctions.bin').read_bytes()))
        self.nav=None
        self.selected=None
        self.by_signal=False
        self.by_straight=False
        self.fork_at=0.
        self.spec={int(k):v for k,v in spec.items()}
        self.places=places
        self.entries=defaultdict(list);self.near=defaultdict(list)
        self.branches=[];self.source=''
        for idx,(model,ids,x,z,y,t) in enumerate(places):
            loc,geom,routes=self.spec[model]
            for a in {r[0] for r in routes}:self.entries[ids[a]].append(idx)
            u,v=cos(t),sin(t)
            corners=[(x+u*p[k]-v*p[k+1],z+v*p[k]+u*p[k+1]) for p in geom for k in (0,4)]
            xs,zs=zip(*corners)
            for i in range(math.floor((min(xs)-12)/80),math.floor((max(xs)+12)/80)+1):
                for j in range(math.floor((min(zs)-12)/80),math.floor((max(zs)+12)/80)+1):
                    self.near[i,j].append(idx)
    @lru_cache(maxsize=480)
    def lanes(self,idx):
        model,ids,x,z,y,t=self.places[idx]
        loc,geom,routes=self.spec[model]
        c,s=cos(t),sin(t)
        parts={}
        def part(i):
            if i not in parts:
                row=geom[i]
                local=arc((0,0,0,*row,0))
                parts[i]=[Point(x+c*p.x-s*p.z,z+s*p.x+c*p.z,y+p.y,t+p.angle,p.k) for p in local]
            return parts[i]
        result=[]
        for a,b,route in routes:
            pts=[]
            for i in route:
                seq=part(i)
                if pts and (hypot(pts[-1].x-seq[0].x,pts[-1].z-seq[0].z)>.6 or cos(pts[-1].angle-seq[0].angle)<.94):break
                pts.extend(seq[1:] if pts else seq)
            else:
                if len(pts)>1:result.append((ids[a],ids[b],pts))
        return result
    def inside(self,f):
        choices=[]
        for idx in self.near.get((math.floor(f.x/80),math.floor(f.z/80)),()):
            for a,b,pts in self.lanes(idx):
                best=34.;index=-1
                for i,p in enumerate(pts):
                    if abs(p.x-f.x)>5.5 or abs(p.z-f.z)>5.5 or abs(p.y-f.y)>3:continue
                    val=road_cost(f,p)
                    if val<best:best=val;index=i
                if index<0:continue
                p=pts[index]
                dot=(f.x-p.x)*cos(p.angle)+(f.z-p.z)*sin(p.angle)
                if index==0 and dot< -1 or index==len(pts)-1 and dot>1:continue
                choices.append((best,idx,a,b,pts[index:]))
        if not choices:return []
        choices.sort(key=lambda opt:opt[0])
        cost=choices[0][0]
        return [v for v in choices if v[0]<=cost+5]
    def road_out(self,node,angle):
        valid=[]
        for uid in self.links.get(node,()):
            row=self.rows[uid]
            direct=row[1]==node
            pts=arc(row)
            if cos((pts[0] if direct else pts[-1]).angle-angle)*(1 if direct else -1)>.975:
                valid.append((uid,0 if direct else len(pts)-1,1 if direct else -1))
        return valid[0] if len(valid)==1 else None
    def road_part(self,match,look):
        uid,i,sign=match
        path=self.follow(uid,i,sign,look=look)
        pts=[p for d,p in path]
        if not pts or path[-1][0]>=look:return pts,None
        # Find the actual last endpoint, including chains with multiple roads.
        seen=set()
        while uid not in seen:
            seen.add(uid)
            row=self.rows[uid]
            node=row[2 if sign==1 else 1]
            links=self.links[node]
            if len(links)!=2:
                x,z=row[7:9] if sign==1 else row[3:5]
                if hypot(pts[-1].x-x,pts[-1].z-z)>.1:return pts,None
                return pts,node
            uid=links[0] if links[1]==uid else links[1]
            sign=1 if self.rows[uid][1]==node else -1
        return pts,None
    def exits(self,node,last,visited):
        options=[]
        for idx in self.entries.get(node,()):
            if idx in visited:continue
            for a,b,pts in self.lanes(idx):
                if a!=node or cos(pts[0].angle-last.angle)<.94:continue
                if abs(pts[0].y-last.y)>3 or hypot(pts[0].x-last.x,pts[0].z-last.z)>16:continue
                options.append((hypot(pts[0].x-last.x,pts[0].z-last.z),idx,a,b,pts))
        return options
    def visual_leg(self,idx,node,initial):
        # Follow uniquely connected continuations to see more of the route ribbon.
        leg=initial.copy()
        visited={idx}
        for _ in range(4):
            road=self.road_out(node,leg[-1].angle)
            if road:
                tail,node=self.road_part(road,200)
                before=len(leg)
                join(leg,tail)
                if node is None or len(leg)<=before:break
            opts=self.exits(node,leg[-1],visited)
            if len({(i,b) for _,i,_,b,_ in opts})!=1:break
            _,idx,_,node,pts=opts[0]
            visited.add(idx)
            join(leg,pts)
            if len(leg)>170:break
        return leg
    def choose(self,options,points,f,comfort):
        groups=defaultdict(list)
        for _,idx,a,b,pts in options:groups[idx,b].append(pts)
        if len(groups)==1:
            key=next(iter(groups))
            return (*key,groups[key][0])
        if not groups:return None
        # Only the first fork may be selected from one Route Advisor observation.
        common=prefix([lanes[0] for lanes in groups.values()])
        if self.branches:
            join(points,common)
            return None
        base=points[-1].angle if points else f.angle
        rows=[]
        for (idx,b),lanes in groups.items():
            leg=lanes[0].copy()
            out=self.road_out(b,leg[-1].angle)
            if out:join(leg,self.road_part(out,100)[0])
            angle=delta(lanes[0][-1].angle-base)
            tip=advise(list(span(leg)),f.speed,f.limit,comfort)
            rows.append((angle,tip.speed if tip else None,(idx,b),leg,lanes[0]))
        rows.sort(key=lambda v:(v[0],v[2]))
        self.branches=[r[:2] for r in rows]
        trunk=points.copy()
        join(trunk,common)
        self.fork_at=min(self.look,sum(hypot(a.x-b.x,a.z-b.z) for a,b in zip(trunk,trunk[1:])))
        if self.nav and self.pid:
            legs=[self.visual_leg(*r[2],r[4]) for r in rows]
            self.selected=self.nav.pick(self.pid,f,points,[r[2] for r in rows],legs)
        if self.pid and self.selected is None and (not self.nav or getattr(self.nav,'pending',None) is None):
            self.selected=signal_pick(f.signals if self.lamps else -1,[r[0] for r in rows],self.fork_at,f.speed)
            self.by_signal=self.selected is not None
            if self.selected is None:
                self.selected=straight_pick(f.signals if self.straight else -1,[r[0] for r in rows])
                self.by_straight=self.selected is not None
        if self.selected is not None:
            _,_,(idx,b),_,lane=rows[self.selected]
            return idx,b,lane
        points[:]=trunk
        return None
    def forecast(self,f,comfort=DEFAULT,pid=0):
        self.pid=pid
        self.selected=None
        self.by_signal=False
        self.by_straight=False
        self.fork_at=0.
        self.branches=[];self.source=''
        try:
            return self._forecast(f,comfort)
        finally:
            if self.nav and (not self.branches or not pid):self.nav.reset()
    def _forecast(self,f,comfort):
        points=[];visited=set()
        match=self.match(f)
        options=self.inside(f)
        if match and options:
            uid,i,sign=match
            p=arc(self.rows[uid])[i]
            if sign<0:p=p._replace(angle=p.angle+pi)
            if road_cost(f,p)+2<options[0][0]:options=[]
        if options:
            self.source='路口车道'
            if len({v[1] for v in options})>1:options=resolve_seam(options)
            if len({v[1] for v in options})>1:return [],None
        elif match:
            self.source='普通道路'
            points,node=self.road_part(match,self.look)
            if node is not None:options=self.exits(node,points[-1],visited)
        for _ in range(8):
            if not options:break
            choice=self.choose(options,points,f,comfort)
            if not choice:break
            idx,node,leg=choice
            visited.add(idx)
            before=len(points)
            join(points,leg)
            if len(points)==before and len(leg)>1:break
            if self.source=='普通道路':self.source='跨路口'
            length=sum(hypot(a.x-b.x,a.z-b.z) for a,b in zip(points,points[1:]))
            if length>=self.look:break
            road=self.road_out(node,points[-1].angle)
            if road:
                tail,node=self.road_part(road,self.look-length)
                before=len(points);join(points,tail)
                if node is None or len(points)==before:break
            options=self.exits(node,points[-1],visited)
        path=[]
        for d,p in span(points):
            path.append((d,p))
            if d>=self.look:break
        return path,advise(path,f.speed,f.limit,comfort,self.look)


