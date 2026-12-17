"""Read-only ETS2 1.62 HashFS v2 road index. No third-party modules."""
import math, struct, re, zlib, sys
from pathlib import Path
from collections import Counter
PACKS='base_map dlc_east dlc_north dlc_fr dlc_it dlc_balt dlc_balkan_e dlc_iberia dlc_balkan_w dlc_greece dlc_polar dlc_iceland'.split()
HERE=Path(__file__).resolve().parent
import os
DATA=Path(os.environ.get('CURVEPILOT_TEST_MAPS',HERE))
INDEX=DATA/'roads.bin'
ROAD=struct.Struct('<QQQ9fB')
NODE=struct.Struct('<Qiii4fQQI')
u32=struct.Struct('<I').unpack_from
def sectors(path):
    with path.open('rb') as f:
        h=f.read(64)
        if h[:6]!=b'SCS#\x02\x00':raise ValueError(path)
        eo,mo=struct.unpack_from('<QQ',h,28)
        f.seek(eo); e=zlib.decompress(f.read(u32(h,16)[0]))
        f.seek(mo); m=zlib.decompress(f.read(u32(h,24)[0]))
        offsets=[]
        for _,i,num,flags,_ in struct.iter_unpack('<QI HBB', e):
            if not num or flags&1:continue
            k=u32(m,i*4)[0]
            if k>>24!=128:continue
            size,n,_,offset=struct.unpack_from('<4I',m,4*(k&0xffffff))
            if 100<n<32000000 and size>>28 in (0,1):offsets.append((16*offset,size,n))
        for offset,size,n in sorted(offsets):
            f.seek(offset);head=f.read(512)
            try: start=zlib.decompressobj().decompress(head,20) if size>>28 else head
            except zlib.error:continue
            if start[4:12]!=b'a\x04u\0\0\0\0\0' or not 875<=u32(start)[0]<=907:continue
            f.seek(offset);data=f.read(size&0xffffff)
            if size>>28:data=zlib.decompress(data)
            if len(data)==n: yield data

def node_bounds(data):
    """Return the count offset and exclusive end of the complete sector node array."""
    # A node ends in a flags word (often 1). That word also looks like the
    # count of a perfectly valid one-node suffix. Check the largest arrays
    # first and require a coherent rotation and ID for every node.
    size=len(data)
    if size<84:return None
    for links in range(min(10000,(size-84)//8)+1):
        end=size-4-8*links
        if u32(data,end)[0]!=links:continue
        if not .98<sum(q*q for q in NODE.unpack_from(data,end-NODE.size)[4:8])<1.02:continue
        for count in range((end-24)//NODE.size,0,-1):
            start=end-4-NODE.size*count
            if u32(data,start)[0]!=count:continue
            rows=NODE.iter_unpack(memoryview(data)[start+4:end])
            if all(row[0] and .98<sum(q*q for q in row[4:8])<1.02 for row in rows):
                return start,end
    return None

def records(data,nodes,roads,pack,collect=None):
    if len(data)<289 or u32(data,20)[0]>100:return
    bounds=node_bounds(data)
    if not bounds:return
    start,end=bounds
    wanted=collect(data,start) if collect else None
    for uid,x,y,z,w,qx,qy,qz,prev,nxt,flags in NODE.iter_unpack(memoryview(data)[start+4:end]):
        if wanted is not None and uid not in wanted:continue
        if uid and (prev or nxt) and .98<w*w+qx*qx+qy*qy+qz*qz<1.02:
            nodes[uid]=(x/256,z/256,y/256,math.atan2(-qy,w)*2-math.pi/2,prev,nxt)
    if roads is None:return
    for match in re.finditer(rb'\x03\0\0\0',data,0) :
        i=match.start()
        if i+269>start:break
        if data[i+55]&2 or (i+269!=start and data[i+270:i+273]!=bytes(3)):continue
        a,b,length=struct.unpack_from('<QQf',data,i+249)
        if not (a and b and 1<length<5000):continue
        uid=struct.unpack_from('<Q',data,i+4)[0]
        if uid:roads[uid]=(a,b,length,pack)

def build(root,output,progress=print):
    nodes={}; roads={};total=Counter()
    for i,name in enumerate(PACKS):
        path=root/(name+'.scs')
        if not path.exists():continue
        before=len(roads)
        for data in sectors(path):records(data,nodes,roads,i)
        progress(name,len(roads))
    tmp=output/'roads.tmp'
    with tmp.open('wb') as f:
        for uid,(a,b,L,i) in roads.items():
            if a not in nodes or b not in nodes:continue
            x,z,h,t,_,p=nodes[a];X,Z,H,T,q,_=nodes[b]
            if uid!=p or uid!=q:continue
            d=math.hypot(X-x,Z-z)
            if not 0.50*L<d<L*1.02 or abs(h-H)>.45*L:continue
            if (X-x)*math.cos(t)+(Z-z)*math.sin(t)<-.1*d:continue
            f.write(ROAD.pack(uid,a,b,x,z,h,t,X,Z,H,T,L,i));total[i]+=1
    print('Verified:',sum(total.values()),{PACKS[i]:v for i,v in total.items()})
    if sum(total.values())<5000:raise RuntimeError('Insufficient verified roads')
    tmp.replace(output/'roads.bin')
    return sum(total.values())

