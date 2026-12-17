"""Build a new MAN bus UI test quad in SCS intermediate format."""
from pathlib import Path
import math,struct
project=Path(__file__).resolve().parents[2]/'work'
base=project/'ct032'/'base'
folder=base/'vehicle'/'bus'/'cp_glass03'
folder.mkdir(exist_ok=True,parents=True)
# Local origin of the optional screen relative to the driver eye.
# Keep the 0.3.1 panel orientation and lower it vertically by 41 mm.
cx,cy,cz=0.,-.215,-.930
ax,ay,az=.319381,.989530,-.610609
tilt=math.radians(9.5)
positions=[(cx-ax+x*.090,cy-ay+y*.045*math.cos(tilt),cz-az+y*.045*math.sin(tilt))
           for x,y in [(-1,1),(1,1),(-1,-1),(1,-1)]]
def save(name,s):
    (folder/name).write_text(s,encoding='ascii')
def stream(fmt,tag,values,alias=''):
    result='    Stream {\n        Format: '+fmt+'\n        Tag: "'+tag+'"\n'+alias
    for i,row in enumerate(values):
        result+='        %d ( %s )\n'%(i,' '.join('&'+struct.pack('>f',v).hex() for v in row))
    return result+'    }\n'
pim='''Header {
    FormatVersion: 5
    Source: "CurvePilot Lab"
    Type: "Model"
    Name: "combiner"
}
Global {
    VertexCount: 4
    TriangleCount: 2
    MaterialCount: 1
    PieceCount: 1
    PartCount: 1
    BoneCount: 0
    LocatorCount: 0
    Skeleton: ""
}
Material {
    Alias: "cp_screen"
    Effect: "eut2.unlit.vcol.tex.add"
}
Piece {
    Index: 0
    Material: 0
    VertexCount: 4
    TriangleCount: 2
    StreamCount: 4
'''
pim+=stream('FLOAT3','_POSITION',positions)
pim+=stream('FLOAT3','_NORMAL',[(0,-math.sin(tilt),math.cos(tilt))]*4)
pim+=stream('FLOAT4','_RGBA',[(.82,1.36,1.58,1.)]*4)
pim+=stream('FLOAT2','_UV0',[(.002,.002),(.998,.002),(.002,.998),(.998,.998)],'        AliasCount: 1\n        Aliases: "_TEXCOORD0"\n')
pim+='''    Triangles {
        0 ( 0 1 2 )
        1 ( 1 3 2 )
    }
}
Part {
    Name: "defaultpart"
    PieceCount: 1
    LocatorCount: 0
    Pieces: 0
    Locators:
}
'''
save('combiner.pim',pim)
save('combiner.pit','''Header {
    FormatVersion: 1
    Source: "CurvePilot Lab"
    Type: "Trait"
    Name: "combiner"
}
Global {
    LookCount: 1
    VariantCount: 1
    PartCount: 1
    MaterialCount: 1
}
Look {
    Name: "default"
    Material {
        Alias: "cp_screen"
        Effect: "eut2.unlit.vcol.tex.add"
        Flags: 0
        AttributeCount: 0
        TextureCount: 1
        Texture {
            Tag: "texture[0]:texture_base"
            Value: "/vehicle/bus/cp_glass03/cp_ui"
        }
    }
}
Variant {
    Name: "default"
    Part {
        Name: "defaultpart"
        AttributeCount: 1
        Attribute {
            Format: INT
            Tag: "visible"
            Value: ( 1 )
        }
    }
}
''')
save('cp_ui.tobj','map 2d cp_ui.tga\naddr clamp_to_edge clamp_to_edge\nnomips\nnocompress\n')
(folder/'cp_ui.tga').write_bytes(struct.pack('<BBB9xHHBB',0,0,2,512,256,32,40)+bytes(512*256*4))



