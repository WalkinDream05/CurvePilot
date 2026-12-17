"""Small desktop preview panel for ETS2, no game overlays."""
import sys, time, bisect, traceback
import tkinter as tk
from tkinter import messagebox
from predict import ExitBuffer, Fix, sin,cos,LOOK
from preview import Preview,DEFAULT
from telemetry import read,kernel
from roads import HERE
from navigator import Navigator
from glass import Glass
from comfort import BendAlert, Meter, SIDE, WARN, HIGH, caution
BG='#101923'; MID='#192837';WHITE='#edf6fd';MUTED='#a7bfd1';MINT='#60ebc4';AMBER='#ffc568';RED='#ff9083'
DEMO=5473651461848369677
class Panel:
    def __init__(self,root,network):
        self.root=root;self.net=network
        root.title('CurvePilot 1.7.2  ·  欧卡 2 弯道助手')
        root.resizable(False,False)
        root.configure(bg=BG)
        self.c=tk.Canvas(root,width=510,height=420,bg=BG,highlightthickness=0)
        self.c.pack()
        self.mode='--demo' in sys.argv
        self.comfort=DEFAULT
        self.exit_buffer=ExitBuffer()
        self.meter=Meter()
        self.alert=BendAlert()
        self.load=None
        try:self.glass=Glass('--no-hud' not in sys.argv)
        except OSError:self.glass=None
        root.bind('<KeyPress>',self.hud_key)
        root.bind('<Destroy>',self.cleanup)
        self.start=time.monotonic()
        self.path=self.net.follow(DEMO,look=3000) if DEMO in network.rows else []
        self.dist=[v[0] for v in self.path]
        self.pin=tk.BooleanVar(value='--pin' in sys.argv)
        if self.pin.get():root.attributes('-topmost',True)
        self.c.bind('<Button-1>',self.click)
        self.net.branches=[]
        if '--no-gps' not in sys.argv:
            try:self.net.nav=Navigator()
            except OSError:self.net.nav=None
        root.bind('<g>',self.toggle_gps)
        root.bind('<G>',self.toggle_gps)
        root.bind('<Escape>',lambda e:root.destroy())
        root.bind('<space>',lambda e:self.toggle())
        if kernel is not None:
            from ctypes import windll
            if windll.user32.GetSystemMetrics(76)<=-530 and windll.user32.GetSystemMetrics(80)>1:
                root.geometry('+-530+48')
            else:root.geometry('+50+55')
        self.tick()
    def cleanup(self,event):
        if event.widget is self.root and self.glass:self.glass.close()
    def hud_key(self,event):
        if self.glass:self.glass.adjust(event.keysym.lower() if len(event.keysym)==1 else event.keysym)
    def toggle_gps(self,event=None):
        if self.net.nav:
            self.net.nav.enabled=not self.net.nav.enabled
            self.net.nav.reset()
            self.net.selected=None
    def toggle(self):
        self.mode=not self.mode
        self.start=time.monotonic()
    def click(self,e):
        if e.y<=45 and 142<=e.x<=255:
            if self.glass:self.glass.adjust('h')
            return
        if 296<=e.y<=365 and e.x>=313:
            self.toggle_gps()
            return
        if not 373<=e.y<=407:return
        if e.x<165:self.toggle()
        elif e.x<352:self.comfort={3.3:3.,3.:2.5,2.5:2.,2.:3.3}[self.comfort]
        else:
            self.pin.set(not self.pin.get());self.root.attributes('-topmost',self.pin.get())
    def label(self,x,y,value,size=11,color=WHITE,bold=False,anchor='w'):
        self.c.create_text(x,y,text=value,anchor=anchor,fill=color,font=('Microsoft YaHei UI',-size,'bold' if bold else 'normal'))
    def draw(self,status,f,path,a):
        c=self.c;c.delete('all')
        text=self.label
        color=AMBER if self.mode else MINT if f else MUTED
        text(19,24,'CURVE  /  PILOT',15,MINT,True)
        if f and not self.mode and self.net.source:status+='  ·  '+self.net.source
        if f and not self.mode and f.signals>=0:
            status+= '  '+{0:'◇',1:'◀',2:'▶'}.get(f.signals,'◀▶')
        text(489,24,status,14,color,True,'e')
        c.create_line(18,46,492,46,fill='#304458')
        context=(self.mode,self.comfort,self.net.selected,self.net.by_straight,self.net.by_signal,0 if self.mode else read.pid)
        display=self.exit_buffer.update(a,f,context,time.monotonic())
        if self.glass:
            self.glass.draw(0 if self.mode else read.pid,f,self.net,path,a,display,self.load)
        hud='HUD  [H]'
        tint=MUTED
        if not self.glass or self.glass.status<0:hud='HUD  !';tint=RED
        elif not self.glass.enabled:hud='HUD  关 [H]'
        elif self.glass.status==1:tint=MINT
        else:hud='HUD  待机'
        c.create_rectangle(150,10,247,38,fill=MID,outline='#32495e')
        text(199,24,hud,13,tint,True,'center')
        held=a and display<a.speed
        heading='出弯参考  ·  暂缓提速' if held else '建议过弯速度'
        if not held and a and a.speed<a.curve:heading+='  ·  受限速约束'
        if a and a.pair and not held:heading=heading.replace('建议过弯速度','连续弯道目标')
        has=bool(path);reach=int(min(LOOK,path[-1][0])) if has else 0
        warn=a and f.speed>a.speed+1
        tone=(RED if a.start<0 else AMBER) if warn else MINT
        if a:
            target=str(display) if display else '<5'
            title=f'{a.side}弯   ·   '+(f'距控速点 {round(a.distance)} m' if a.distance>8 else '弯中')
            note=('请平缓减速' if a.start<=0 else f'约 {int(a.start)} m 后开始减速') if warn else '当前速度低于或接近建议值'
            detail=f'弯速 {a.curve} km/h   ·   R≈{int(a.radius)} m   ·   前瞻 {reach} m'
            if a.pair:
                chain=' → '.join(f"{side} {val if val else '<5'}（{round(d)} m）" for side,val,d in a.pair)
                detail=f'{chain}  km/h'
                if not warn:note='连续弯道，保持平稳车速'
            if held:
                title='出弯过渡'
                if not warn:note='先稳住车速，暂缓提速'
                if not a.pair:detail=f'当前地图参考   {a.side}弯 {a.speed} km/h'
            if f.limit>0 and f.speed>f.limit+1:
                note='超过当前限速，请平缓减速'
        else:
            target='—'
            title=('暂无需提示的弯道' if reach>=100 else '前方可用路段较短') if has else ('道路匹配不确定' if f else '等待行驶数据')
            note=(f'仅覆盖前方 {reach} m' if has else '路口或未收录道路，暂停预测' if f else '进入驾驶画面后自动连接')
            detail='不推测未知路段的速度'
        forks=self.net.branches if f else []
        selected=self.net.selected if f else None
        gps='演示停用' if self.mode else self.net.nav.status if self.net.nav else '未加载'
        if forks and not a and selected is None:
            title='前方分岔' if reach>8 else '正在经过路口'
            note='按导航方向查看下方弯速'
            detail='大数字只提示已确认的路段'
        if selected is not None and not a:
            title='未打灯，暂按直行' if self.net.by_straight else '按转向灯推测路线' if self.net.by_signal else '导航路线已匹配'
            note='已识别段暂无弯速提示'
            detail=f'前瞻约 {reach} m  ·  请核对导航方向'
        text(16,127,target,74,tone,True)
        text(186,146,'km/h',16,MUTED)
        text(20,192,title,20,WHITE,True)
        turn=self.alert.update(path,f.speed if f else 0,self.load)
        hint=caution(self.load,a,f.speed,self.meter.trend,turn) if f else None
        show_hint=hint and forks and not warn
        text(20,225,hint if show_hint else note,16,AMBER if show_hint else tone,True)
        compact_hint=hint if forks and warn else None
        if compact_hint and a.pair:
            heading=compact_hint
            compact_hint=None
        text(20,72,heading,15,AMBER if heading==hint else MUTED)
        text(20,253,compact_hint or detail,12,AMBER if compact_hint else MUTED)
        c.create_rectangle(288,59,491,238,fill=MID,outline='')
        if has:
            pts=[];marker=None;secondary=[]
            for d,p in path:
                x,z=p.x-f.x,p.z-f.z
                pts.append((-x*sin(f.angle)+z*cos(f.angle),x*cos(f.angle)+z*sin(f.angle)))
                if a and abs(d-a.distance)<.01:marker=len(pts)-1
                elif a and a.pair and any(abs(d-item[2])<.01 for item in a.pair):
                    secondary.append(len(pts)-1)
            scale=min(1.6,90/max(1,max(abs(x) for x,z in pts)),132/max(1,max(z for x,z in pts)-min(0,min(z for x,z in pts))))
            y0=218+min(0,min(z for x,z in pts))*scale
            xy=[(390+x*scale,y0-z*scale) for x,z in pts]
            if len(xy)>1:
                for col,width in [('#345064',10),('#9abcd2',2)]:
                    c.create_line(*xy,width=width,fill=col,capstyle='round',joinstyle='round')
            for i in secondary:
                x,y=xy[i]
                c.create_oval(x-4,y-4,x+4,y+4,fill=MID,outline=WHITE,width=2)
            if marker is not None:
                x,y=xy[marker];c.create_oval(x-6,y-6,x+6,y+6,fill=tone,outline=BG,width=2)
            c.create_polygon(390,y0-9,383,y0+7,390,y0+4,397,y0+7,fill=WHITE,outline=BG)
        text(390,72,'道路前瞻  ·  示意',12,MUTED,False,'center')
        text(390,255,'模拟车速' if self.mode else '实时车速',13,MUTED,False,'center')
        text(390,278,f'{f.speed:.0f} km/h' if f else '—',19,WHITE,True,'center')
        if f and not self.mode:
            limit=f'限速 {f.limit:.0f} km/h' if f.limit>0 else '限速未知'
            text(274,276,limit,12,MUTED,False,'e')
            if self.load is None:
                text(20,276,'正在估算 G 力…',12,MUTED)
            else:
                ratio=self.load.fraction
                tint=RED if ratio>=HIGH else AMBER if ratio>=WARN else MINT
                text(20,276,f'横向 {abs(self.load.lateral)/9.80665:.2f} G',12,MUTED)
                text(102,276,f'偏移 ≈{ratio:.0%}',12,tint,True)
                c.create_rectangle(20,289,274,293,fill='#364c60',outline='')
                c.create_rectangle(20,289,20+254*min(1,ratio),293,fill=tint,outline='')
                marker=20+254*self.comfort/SIDE
                c.create_line(marker,287,marker,295,fill=WHITE,width=2)
        else:
            text(20,279,'西巴尔干地图 · 模拟行车' if self.mode else '仅供游戏测试',13,MUTED)
        c.create_rectangle(16,300,493,362,fill=MID,outline='')
        text(480,315,'GPS  '+gps+'   [G]',13,MINT if selected is not None else MUTED,False,'e')
        if forks:
            distance=round(self.net.fork_at)
            heading='默认直行' if self.net.by_straight else '转向灯推测' if self.net.by_signal else '导航推测' if selected is not None else '分支参考'
            where=f'{distance} m' if distance>8 else '路口内'
            text(26,315,f'{heading}  ·  {where}    km/h',13,MUTED)
            if len(forks)>4:
                text(26,344,'复杂路口，请按游戏导航行驶',16,AMBER,True)
            else:
                names=[('左转' if t<0 else '右转') if abs(t)>.60 else ('偏左' if t<0 else '偏右') if abs(t)>.13 else '直行' for t,v in forks]
                for i,((angle,value),name) in enumerate(zip(forks,names)):
                    if names.count(name)>1:name+=str(names[:i].count(name)+1)
                    label='—' if value is None else str(value) if value else '<5'
                    focus=i==selected
                    prefix='◆ ' if focus else ''
                    text(255+(i-(len(forks)-1)/2)*458/len(forks),343,f'{prefix}{name}  {label}',15 if len(forks)==4 else 16,MINT if focus else WHITE,True,'center')
        else:
            text(26,316,'舒适提醒' if hint else '前方路线',13,AMBER if hint else MUTED)
            note='当前前瞻范围内未识别到分岔' if has else '等候位置匹配' if f else '遥测暂停时不沿用上次预测'
            text(26,343,hint or note,15,AMBER if hint else WHITE)
        for x,s in [(16,'切换实时' if self.mode else '地图演示'),(179,f'舒适值  {self.comfort:.1f} m/s²'),(342,'取消置顶' if self.pin.get() else '窗口置顶')]:
            c.create_rectangle(x,373,x+151,407,fill=MID,outline='#32495e')
            text(x+76,390,s,14,WHITE,True,'center')
    def tick(self):
        try:
            if self.mode and self.path:
                d=195+((time.monotonic()-self.start)*22.22)%2330
                _,p=self.path[bisect.bisect_left(self.dist,d)]
                status,f='地图演示 · 非实时',Fix(p.x,p.z,p.y,p.angle,80,0)
            elif self.mode:status,f='演示路段缺失',None
            else:status,f=read()
            self.load=self.meter.update(None if self.mode else f)
            if not f and self.net.nav:self.net.nav.reset()
            path,a=self.net.forecast(f,self.comfort,0 if self.mode else read.pid) if f else ([],None)
            self.draw(status,f,path,a)
        except Exception:
            if self.glass:self.glass.hide()
            self.load=self.meter.update(None)
            (HERE/'error.log').write_text(traceback.format_exc(),encoding='utf8')
            self.draw('读取失败 · 详见 error.log',None,[],None)
        self.root.after(100,self.tick)
if __name__=='__main__':
    try:
        from ctypes import windll
        windll.user32.SetProcessDPIAware()
        root=tk.Tk()
        panel=Panel(root,Preview())
        root.mainloop()
    except Exception:
        (HERE/'error.log').write_text(traceback.format_exc(),encoding='utf8')
        messagebox.showerror('CurvePilot','启动失败，详情见目录下的 error.log。')
