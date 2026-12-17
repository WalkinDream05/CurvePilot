"""Build an offline, per-installation coach mod. SCS game assets never enter the release."""
import io,struct,zipfile,hashlib,math
from pathlib import Path
from junctions import files,read,ShortHash,LongHash,token

NAME='CurvePilot_Coaches_07.scs'
TEMPLATE=Path(__file__).resolve().parent/'assets/CurvePilot_MAN_Glass_03.scs'
BASE='vehicle/bus/cp_glass03/'
FLEET={
    'man_lions_24':(('121h4','139h6'),'a018d4ee95a639be2fd87a4c3f476e1fb5c3485eaea68009d1f2b8338450661f','84998b6c0daa8d5d1b816fb275bab768a73822fc25fd0e3563f8addbcfb9cb45'),
    'scania_touring_23':(('129h4','137h6'),'6947a817a099c9d6727b43c873236f3b540404335f976b5fb05d16be1dc99880','d5ec00e4f07451ce35796b642eba0a9cf85b712f69301f3067e901c79023128a'),
    'volvo_9700_23':(('143d6',),'694b70d0f4d6d9234b210eb6a400aa060a9130546e6b4059ef74b3d9e822d0b0','af0a0225695f34389d49a2c60980da89f045d1bdfd07aa5aa2932bc5c69206bd')
}
MANIFEST=b'''SiiNunit
{
mod_package : .cpcoaches07 {
    package_version: "0.7.0"
    display_name: "CurvePilot - Coaches 0.7"
    author: "CurvePilot Lab"
    category[]: "interior"
    description_file: "readme.txt"
}
}
'''
def require(ok):
    if not ok:raise ValueError('客车模型未通过兼容性检查，请保留原版本')
def sha(b):return hashlib.sha256(b).hexdigest()
def mirror(b):return f'vehicle/bus/{b}/accessory/rv_mirror/standard_int.'
def cabin(b,v):return f'vehicle/bus/{b}/interior/model/standard_{v}_int.pmg'
def extract(root):
    names=[mirror(b)+e for b in FLEET for e in ('pmd','pmg')]
    names+=[cabin(b,v) for b,(variants,*_) in FLEET.items() for v in variants]
    ids={h(n):n for n in names for h in (LongHash,ShortHash)}
    found={}
    with (root/'dlc_bus.scs').open('rb') as f:
        for uid,pos,size,n in files(f):
            if uid in ids:
                require(n<16000000 and ids[uid] not in found)
                found[ids[uid]]=read(f,pos,size)
    require(set(names)==set(found))
    return found
def anchor(d):
    require(d[:4]==struct.pack('<I',1349347093))
    start,end=struct.unpack_from('<2I',d,80)
    require(112<=start<=end<len(d) and (end-start)%44==0)
    matches=[struct.unpack_from('<8f',d,i+8) for i in range(start,end,44)
             if struct.unpack_from('<Q',d,i)[0]==token('rv_mirror')]
    require(len(matches)==1 and matches[0][3:]==(1.,1.,0.,0.,0.))
    x,y,z=matches[0][:3]
    require(.55<x<.8 and 0<y<1 and -1.1<z<-.7)
    return x,y,z

def materials(d,n,material):
    h=list(struct.unpack_from('<16I',d))
    require(h[:8]==[4,n,1,0,1,1,1,4] and h[14:]==[108,108+4*n] and h[8]+h[15]==len(d))
    offsets=struct.unpack_from('<%dI'%n,d,108)
    require(offsets[0]==h[15] and d.endswith(b'\0') and material.endswith(b'.mat\0'))
    h[1]+=1
    h[8]+=len(material)
    h[15]+=4
    return (struct.pack('<16I',*h)+d[64:108]+struct.pack('<%dI'%(n+1),*[o+4 for o in offsets],len(d)+4)
            +d[108+n*4:]+material)

def geometry(d,quad,loc):
    # Static PMG 0x15: one part, one material per piece, no skeleton or locators.
    n=struct.unpack_from('<I',d,4)[0]
    start,vs,idx,isz=struct.unpack_from('<4I',d,96)
    require(3<=n<=5 and start==136+n*100 and idx==start+vs and idx+isz==len(d))
    require(struct.unpack_from('<8I',d)==(1349347093,n,1,0,0,0,0,0))
    require(struct.unpack_from('<6I',d,72)==(112,112,136,136,start,0))
    require(struct.unpack_from('<4I',d,120)==(n,0,0,0))
    require(len(quad)==392 and struct.unpack_from('<4I',quad,96)==(236,144,380,12))
    head=bytearray(d[:start])
    struct.pack_into('<I',head,4,n+1)
    struct.pack_into('<I',head,120,n+1)
    struct.pack_into('<6I',head,88,start+100,0,start+100,vs+144,idx+244,isz+12)
    for i in range(n):
        off=136+i*100
        require(struct.unpack_from('<I',d,off+16)[0]==i)
        for field in range(64,100,4):
            address=struct.unpack_from('<i',d,off+field)[0]
            if address==-1:continue
            require(idx<=address<len(d) if field==96 else start<=address<idx)
            struct.pack_into('<I',head,off+field,address+(244 if field==96 else 100))
    piece=bytearray(quad[136:236])
    verts=bytearray(quad[236:380])
    # Rebase the proven MAN low panel from tpanel to each interior's mirror socket.
    delta=tuple(a-b for a,b in zip((.319381088,.989529669,-.610609055),loc))
    for i in range(4):
        v=struct.unpack_from('<3f',verts,i*36)
        struct.pack_into('<3f',verts,i*36,*(x+y for x,y in zip(v,delta)))
    for offset in (20,36,48):
        p=struct.unpack_from('<3f',piece,offset)
        struct.pack_into('<3f',piece,offset,*(x+y for x,y in zip(p,delta)))
    struct.pack_into('<I',piece,16,n)
    for field in (64,68,72,76):
        struct.pack_into('<I',piece,field,idx+100+struct.unpack_from('<I',piece,field)[0]-236)
    struct.pack_into('<I',piece,96,len(d)+244)
    mn=[min(a,b) for a,b in zip(struct.unpack_from('<3f',head,48),struct.unpack_from('<3f',piece,36))]
    mx=[max(a,b) for a,b in zip(struct.unpack_from('<3f',head,60),struct.unpack_from('<3f',piece,48))]
    center=[(x+y)/2 for x,y in zip(mn,mx)]
    struct.pack_into('<10f',head,32,*center,math.dist(mn,mx)/2+.00001,*mn,*mx)
    return bytes(head+piece+d[start:idx]+verts+d[idx:]+quad[380:])

def build(root):
    data=extract(root)
    with zipfile.ZipFile(TEMPLATE) as z:
        quad=z.read(BASE+'combiner.pmg')
        material=z.read(BASE+'combiner.pmd')[112:]
        out={p:z.read(p) for p in z.namelist() if p.endswith(('.mat','.tobj','.dds'))}
    require(len(out)==3 and material[1:-1].decode() in out)
    for b,(variants,dh,gh) in FLEET.items():
        anchors={anchor(data[cabin(b,v)]) for v in variants}
        require(len(anchors)==1)
        key=mirror(b)
        desc,mesh=data[key+'pmd'],data[key+'pmg']
        require(sha(desc)==dh and sha(mesh)==gh)
        n=struct.unpack_from('<I',mesh,4)[0]
        out[key+'pmd']=materials(desc,n,material)
        out[key+'pmg']=geometry(mesh,quad,anchors.pop())
    out['manifest.sii']=MANIFEST
    out['readme.txt']=b'Local build. MAN Lion\'s Coach, Scania Touring and Volvo 9700. Use the stock interior mirror. Disable MAN Glass 0.3 before use. Requires CurvePilot and the graphics add-on. Do not redistribute this generated file.'
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:
        for k,v in sorted(out.items()):z.writestr(zipfile.ZipInfo(k),v)
    return buf.getvalue()
if __name__=='__main__':
    from library import discover
    buf=build(discover())
    print(len(buf),sha(buf))
