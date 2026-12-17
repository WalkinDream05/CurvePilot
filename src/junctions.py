"""Build local intersection index from SCS sectors and their PPD assets."""
from roads import PACKS,sectors,records,u32
from math import atan2,pi,sin,cos,hypot
from collections import Counter
import re,struct,zlib,sys
from clickhouse_cityhash.cityhash import CityHash64 as ShortHash
from cityhash import CityHash64 as LongHash
def token(name):
    alphabet=' 0123456789abcdefghijklmnopqrstuvwxyz_'
    return sum(alphabet.index(c)*38**i for i,c in enumerate(name.lower()))
def files(f):
    h=f.read(64)
    eo,mo=struct.unpack_from('<QQ',h,28)
    f.seek(eo);e=zlib.decompress(f.read(u32(h,16)[0]))
    f.seek(mo);m=zlib.decompress(f.read(u32(h,24)[0]))
    for uid,i,num,flags,_ in struct.iter_unpack('<QIHBB',e):
        if not num or flags&1:continue
        k=u32(m,i*4)[0]
        if k>>24!=128:continue
        size,n,_,offset=struct.unpack_from('<4I',m,4*(k&0xffffff))
        if size>>28 in (0,1): yield uid,offset*16,size,n
def read(f,pos,size):
    f.seek(pos)
    buf=f.read(size&0xffffff)
    return zlib.decompress(buf) if size>>28 else buf
def models(root):
    paths={}
    with (root/'def.scs').open('rb') as f:
        for uid,pos,size,n in sorted(files(f),key=lambda e:e[1]):
            if n<130:continue
            data=read(f,pos,size)
            if b'prefab_model' not in data:continue
            for name,path in re.findall(rb'prefab_model\s*:\s*prefab\.(\w+)[^}]*?prefab_desc\s*:\s*"/([^"]+\.ppd)"',data):
                paths[token(name.decode())]=path
    ids={func(path):path for path in paths.values() for func in (ShortHash,LongHash)}
    assets={}
    for name in ['base','base_share']+PACKS[1:]:
        p=root/(name+'.scs')
        if not p.exists():continue
        with p.open('rb') as f:
            for uid,pos,size,n in files(f):
                if uid in ids:assets[ids[uid]]=read(f,pos,size)
    print('Defs/PPD',len(paths),len(assets),Counter(u32(buf)[0] for buf in assets.values()),flush=True)
    return {t:assets[path] for t,path in paths.items() if path in assets}
def placements(valid,root,progress):
    items={};nodes={}
    def collect(d,end):
        keep=set()
        for m in re.finditer(rb'\x04\0\0\0',d):
            i=m.start()
            if i+105>end:break
            if d[i+54]&2:continue
            model=struct.unpack_from('<Q',d,i+57)[0]
            if model not in valid:continue
            at=i+77+8*u32(d,i+73)[0]
            if at+8>end:continue
            n=u32(d,at)[0]
            if not 2<=n<=16:continue
            at+=4
            if at+8*n+14>end:continue
            ids=struct.unpack_from('<%dQ'%n,d,at)
            at+=8*n
            at+=12+8*u32(d,at)[0]
            if at+10+12*n>end:continue
            origin=struct.unpack_from('<H',d,at)[0]
            if origin>=n:continue
            uid=struct.unpack_from('<Q',d,i+4)[0]
            items[uid]=(model,ids,origin)
            keep.update(ids)
        return keep
    for i,name in enumerate(PACKS):
        p=root/(name+'.scs')
        if p.exists():
            for d in sectors(p):records(d,nodes,None,i,collect)
            progress(name,len(items))
    return nodes,items



def parse_model(buf):
    ver,n,nc,*_,nodes,curves=struct.unpack_from('<14I',buf)
    if ver!=25 or not (2<=n<=16 and 0<nc<=500):return
    loc=[];ins={};outs={}
    for i in range(n):
        x,y,z,u,_,v,*lanes=struct.unpack_from('<6f16i',buf,nodes+104*i+16)
        loc.append([x,z,y,atan2(v,u)])
        for q in lanes[:8]:
            if 0<=q<nc:ins[q]=i
        for q in lanes[8:]:
            if 0<=q<nc:outs[q]=i
    geom=[];links=[]
    for i in range(nc):
        x,y,z,X,Y,Z,w,_,q,_,W,_,Q,_,L,*nxt=struct.unpack_from('<15f4i',buf,curves+132*i+16)
        geom.append([round(v,6) for v in (x,z,y,atan2(-q,w)*2-pi/2,X,Z,Y,atan2(-Q,W)*2-pi/2,L)])
        links.append([j for j in nxt if 0<=j<nc])
    routes=[]
    for start,i in ins.items():
        todo=[(start,)]
        # Shortest simple lane path for each incoming/outgoing lane pair.
        seen=set()
        while todo:
            path=todo.pop(0);k=path[-1]
            if k in seen:continue
            seen.add(k)
            if k in outs:
                if outs[k]!=i:routes.append([i,outs[k],path])
            elif len(path)<50:todo.extend(path+(j,) for j in links[k] if j not in seen)
    if routes:return loc,geom,routes

def bake(nodes,items,assets,output):
    import json
    specs={t:parse_model(buf) for t,buf in assets.items()}
    places=[];used=set(); reasons=Counter()
    for uid,(t,ids,o) in items.items():
        if not specs[t] or any(k not in nodes or uid not in nodes[k][4:] for k in ids):continue
        loc,geom,routes=specs[t]
        if len(ids)!=len(loc):continue
        ids=list(ids)
        ids=ids[-o:]+ids[:-o] if o else ids
        x,z,y,v,pr,nx=nodes[ids[o]]
        u,k,w,r=loc[o]
        ang=v-r+(pi if pr==uid else 0)
        c=cos(ang);s=sin(ang)
        tx=x-u*c+k*s;tz=z-u*s-k*c;ty=y-w
        if any(hypot(tx+X*c-Z*s-nodes[key][0],tz+X*s+Z*c-nodes[key][1])>1 or abs(ty+Y-nodes[key][2])>3 for key,(X,Z,Y,_) in zip(ids,loc)):
            reasons['misaligned']+=1;continue
        places.append((t,ids,tx,tz,ty,ang))
        used.add(t);reasons['verified']+=1
    print('PPD',reasons,'models',len(used),'routes',sum(len(specs[t][2]) for t,*_ in places))
    if len(places)<10000:raise ValueError('Insufficient matching junctions')
    tmp=output/'junctions.tmp'
    tmp.write_bytes(zlib.compress(json.dumps([{k:specs[k] for k in used},places],separators=(',',':')).encode(),6))
    tmp.replace(output/'junctions.bin')

    return len(places)

