"""Build the original CurvePilot combiner in a separate SCS Tools directory."""
from pathlib import Path
import zipfile, subprocess, struct, hashlib, runpy
here=Path(__file__).resolve().parent
root=here.parents[1]/'work'
ct=root/'ct032'
if not ct.exists():
    with zipfile.ZipFile(root/'ct221.zip') as z:
        z.extractall(ct)
runpy.run_path(str(here/'quad.py'))
tools=ct/'bin'/'win_x64'/'tools'
subprocess.run([tools/'resconvert.exe','-update','-root','base'],cwd=tools,check=True)
cache=ct/'rsrc'/'base'/'@cache'
files={p.relative_to(cache).as_posix():p.read_bytes() for p in cache.rglob('*') if p.is_file()}
assert len(files)==5
base='vehicle/bus/cp_glass03/'
mat=next(k for k in files if k.endswith('.mat'))
assert ('/'+mat).encode() in files[base+'combiner.pmd']
assert ('/'+base+'cp_ui.tobj').encode() in files[mat]
files[mat]=files[mat].replace(b'luminance_night : 0.000000',b'luminance_night : 8.000000').replace(b'luminance_output : 0.000000',b'luminance_output : 3200.000000')
assert b'3200.000000' in files[mat]
dds=files[base+'cp_ui.dds']
assert dds[84:88]==b'DX10' and struct.unpack_from('<I',dds,128)==(91,) and len(dds)==148+512*256*4
# Duplicate the ID in green to survive alpha removal.
pixels=bytearray(b'\0\0\0\xff'*(512*256))
for row in (0,255):
    start=row*2048+3
    pixels[start:start+64:4]=b'CP03:6d8472f1HUD'
    pixels[start-2:start+62:4]=b'CP03:6d8472f1HUD'
# Empty source indicator before the renderer recognizes the panel.
for y in range(120,134):
    for x in [192,270]:
        pos=(512*y+x)*4
        pixels[pos:pos+192]=bytes((255,210,106,255))*48
files[base+'cp_ui.dds']=dds[:148]+pixels
files['manifest.sii']=b'''SiiNunit
{
mod_package : .cpglass03 {
    package_version: "0.3.2"
    display_name: "CurvePilot - MAN Glass 0.3 - LIVE"
    author: "CurvePilot Lab"
    category[]: "interior"
    description_file: "readme.txt"
}
}
'''
files['readme.txt']=b'''MAN Lion's Coach 2024. Curve advice only. Needs CurvePilot Glass feed and graphics add-on.
With no signal the panel stays clear. Disable to restore the cabin temperature display.'''
files['def/vehicle/bus/man.lions_24/accessory/tpanel/temperature.sii']=b'''SiiNunit
{
accessory_addon_data : temperature.man.lions_24.tpanel
{
    interior_model: "/vehicle/bus/cp_glass03/combiner.pmd"
    variant: default
    look: default
}
}
'''
dst=here/'CurvePilot_MAN_Glass_03.scs'
with zipfile.ZipFile(dst,'w',compression=zipfile.ZIP_STORED) as z:
    for name,data in sorted(files.items()):
        z.writestr(zipfile.ZipInfo(name),data)
with zipfile.ZipFile(dst) as z:assert z.testzip() is None
print(len(files),hashlib.sha256(dst.read_bytes()).hexdigest())


