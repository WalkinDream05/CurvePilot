from PIL import Image,ImageDraw
from pathlib import Path
im=Image.new('RGBA',(512,512))
d=ImageDraw.Draw(im)
d.rounded_rectangle((8,8,503,503),116,fill='#102238',outline='#28516a',width=10)
d.line([(111,389),(145,253),(181,132)],fill='#538fa9',width=19)
d.line([(393,389),(365,263)],fill='#538fa9',width=19)
d.arc((218,156,476,413),180,270,fill='#65efdb',width=52)
d.rectangle((218,282,269,393),fill='#65efdb')
d.polygon([(312,93),(421,177),(312,252)],fill='#65efdb')
output=Path(__file__).resolve().parents[1]/'build'/'cp.ico'
output.parent.mkdir(exist_ok=True)
im.save(output,sizes=[(x,x) for x in (16,24,32,48,64,128,256)])
