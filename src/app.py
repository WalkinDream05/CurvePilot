"""CurvePilot Windows companion for Coaches 0.7."""
import os, sys, queue, threading, time, json, traceback, ctypes as ct, winreg
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, filedialog
import library as lib
from install import Install
from feed import road_lost, Renderer, Source, EMPTY, sample, packet, FORMAT, Fix, Load
from resources import GENERATED
BG='#09121e'; PANEL='#112032'; TRACK='#22364c'; FG='#edf5ff'; MUTED='#a3b8d0'; ACC='#63ead6'; WARN='#ffc679'
TITLE='CurvePilot  ·  Coaches  /  0.7.2'
LIMITS={'height':(-16,16,0),'light':(30,100,100),'zoom':(70,105,100),'comfort':(16,40,33),'look':(200,600,420)}
DEFAULT={**{k:v[2] for k,v in LIMITS.items()},'gps':True,'bar':True,'lamps':True,'straight':True,'mini':True}
RUN=r'Software\Microsoft\Windows\CurrentVersion\Run'
CMD='"'+sys.executable+'" --minimized'
def settings(data):
    base=dict(DEFAULT)
    try:
        file=data/'settings.json'
        if data.name=='0.7' and not file.exists():file=data.parent/'0.6'/'settings.json'
        obj=json.loads(file.read_text(encoding='utf8'))
        if isinstance(obj,dict):
            for k,v in obj.items():
                if k in base and type(v)==type(base[k]):
                    if k in LIMITS and not LIMITS[k][0]<=v<=LIMITS[k][1]:continue
                    base[k]=v
            if isinstance(obj.get('root'),str) and lib.valid(obj['root']):return base,Path(obj['root'])
    except (OSError,ValueError):pass
    return base,lib.discover()

def box(parent,x,y,w,h,color=PANEL):
    f=tk.Frame(parent,bg=color)
    f.place(x=x,y=y,width=w,height=h)
    return f
def label(parent,text,x,y,w,h=26,size=14,fg=FG,bold=False,anchor='w'):
    t=tk.Label(parent,text=text,bg=parent['bg'],fg=fg,font=('Microsoft YaHei UI',-size,'bold' if bold else 'normal'),
               anchor=anchor,padx=0,pady=0,borderwidth=0)
    t.place(x=x,y=y,width=w,height=h)
    return t
def button(parent,text,x,y,w,command,main=False,h=37):
    t=tk.Button(parent,text=text,command=command,bg=ACC if main else TRACK,fg=BG if main else FG,bd=0,
        activebackground='#a9f9ef' if main else '#365473',activeforeground=BG if main else FG,cursor='hand2',
        highlightthickness=0,font=('Microsoft YaHei UI',-14,'bold'),padx=0,pady=0)
    t.place(x=x,y=y,width=w,height=h)
    return t

class App:
    def __init__(self,win,data,test=False):
        self.win,self.data,self.test=win,data,test
        self.cfg,self.root=settings(data)
        self.render=Renderer()
        self.source=None
        self.ready=self.busy=self.active=False
        self.want=True
        self.channel=queue.Queue()
        self.mode=0
        self.last=None
        self.rows={}
        self.example=sample()
        self.live=EMPTY
        self.key=None
        self.error=None
        self.check_at=0
        win.title(TITLE)
        win.geometry('944x622')
        win.resizable(False,False)
        win.configure(bg=BG)
        win.iconbitmap(str(GENERATED/'cp.ico'))
        win.protocol('WM_DELETE_WINDOW',self.quit)
        win.report_callback_exception=self.exception
        mark=tk.Canvas(win,bg=BG,highlightthickness=0)
        mark.place(x=24,y=22,width=34,height=35)
        mark.create_line(8,32,8,20,12,12,20,9,24,9,width=5,smooth=True,fill=ACC)
        mark.create_polygon(19,1,32,9,19,17,fill=ACC)
        label(win,'CurvePilot',68,14,158,43,26,FG,True)
        label(win,'COACHES     0.7.2',231,24,198,27,13,MUTED,True)
        self.status=label(win,'正在检测',445,19,475,36,15,ACC,True,'e')
        left=box(win,24,76,548,365)
        self.tag=label(left,'玻璃预览   /   示例',18,11,240,28,15,FG,True)
        label(left,'MAN    /    Scania    /    Volvo',260,12,270,26,13,MUTED,False,'e')
        self.screen=tk.Label(left,bd=0,highlightthickness=0)
        self.screen.place(x=18,y=50,width=512,height=256)
        self.maps=label(left,'准备地图索引',18,318,512,27,14,MUTED)
        self.progress=box(left,0,362,1,3,ACC)
        install=box(win,24,455,548,82)
        label(install,'欧卡 2 安装目录',18,9,360,26,14,FG,True)
        self.folder=label(install,'',18,40,400,28,13,MUTED)
        button(install,'选择目录',428,22,102,self.choose)
        self.launchbutton=button(win,'启动欧卡 2  +  HUD',24,552,260,self.launch,True,46)
        self.hudbutton=button(win,'暂停 HUD',296,552,133,self.pause,False,46)
        button(win,'重新检测',441,552,131,self.refresh,False,46)
        self.side=box(win,588,76,332,522)
        self.tabs=[button(self.side,name,16+100*i,16,98,lambda j=i:self.tab(j)) for i,name in enumerate(('显示','预测','管理'))]
        self.body=box(self.side,16,65,300,444)
        self.tab(0)
        self.display()
        self.refresh()
        win.after(50,self.tick)
    def exception(self,*args):
        self.stop()
        self.want=False
        self.error=''.join(traceback.format_exception(*args))
        lib.atomic(self.data/'error.log',self.error.encode())
        if not self.test:messagebox.showerror('CurvePilot',str(args[1])+'\n错误日志已保存到 '+str(self.data))
    def save(self):
        lib.save(self.data/'settings.json',dict(self.cfg,root=str(self.root or '')))
    def slide(self,k,name,y,fmt,step=1):
        label(self.body,name,1,y,180,26,14,FG,True)
        val=label(self.body,fmt(self.cfg[k]),182,y,116,26,15,ACC,True,'e')
        def changed(v):
            n=int(float(v))
            if n!=self.cfg[k]:
                self.cfg[k]=n
                val.config(text=fmt(n))
                self.save()
                self.display()
        lo,hi,_=LIMITS[k]
        scale=tk.Scale(self.body,from_=lo,to=hi,resolution=step,orient='horizontal',showvalue=False,
             borderwidth=0,highlightthickness=0,sliderrelief='flat',bg=ACC,activebackground='#a9f9ef',
             troughcolor=TRACK,width=9,sliderlength=19,cursor='hand2')
        scale.set(self.cfg[k])
        scale.config(command=changed)
        scale.place(x=0,y=y+32,width=300,height=20)
        self.rows[k]=scale
    def switch(self,k,name,y):
        label(self.body,name,1,y,243,33,14)
        def on():return self.cfg[k] if k!='login' else lib.reg(RUN,'CurvePilot')==CMD
        def flip():
            enabled=not on()
            if k=='login':
                if self.test or not getattr(sys,'frozen',False):return
                if lib.reg(RUN,'CurvePilot') not in ('',CMD):
                    return messagebox.showwarning('已有启动项','请先从旧版助手关闭登录启动。')
                with winreg.CreateKey(winreg.HKEY_CURRENT_USER,RUN) as run:
                    if enabled:winreg.SetValueEx(run,'CurvePilot',0,winreg.REG_SZ,CMD)
                    else:winreg.DeleteValue(run,'CurvePilot')
            else:
                self.cfg[k]=enabled
                self.save()
                self.display()
            draw()
        def draw():
            state=on()
            t.configure(text='开' if state else '关',bg=ACC if state else TRACK,fg=BG if state else MUTED)
        t=button(self.body,'',251,y+2,47,flip,False,29)
        draw()
        self.rows[k]=t
    def tab(self,i):
        self.mode=i
        for idx,t in enumerate(self.tabs):
            t.configure(bg=ACC if i==idx else TRACK,fg=BG if i==idx else MUTED)
        for t in self.body.winfo_children():t.destroy()
        self.rows={}
        if i==0:
            self.slide('height','显示高度',6,lambda n:f'{n:+d} px' if n else '原位')
            self.slide('zoom','图形大小',78,lambda n:f'{n}%')
            self.slide('light','亮度',150,lambda n:f'{n}%')
            self.switch('bar','显示 G 力负荷条',225)
            self.switch('mini','启动游戏后最小化助手',269)
            self.switch('login','登录 Windows 时后台启动',313)
            label(self.body,'调整仅影响玻璃面板内的图形。',0,360,300,28,13,MUTED)
        elif i==1:
            self.slide('comfort','横向舒适值',6,lambda n:f'{n/10:.1f} m/s²')
            self.slide('look','最远预测距离',78,lambda n:f'{n} m',10)
            self.switch('gps','识别右下角导航路线',159)
            self.switch('lamps','分岔时参考转向灯',206)
            self.switch('straight','未打灯时优先直行',253)
            label(self.body,'舒适值越低，建议过弯速度越保守。',0,311,300,25,13,MUTED)
            label(self.body,'导航优先。仅在直行出口明确时默认直行。',0,338,300,26,13,MUTED)
            label(self.body,'导航画面仅在本机处理，不保存。',0,365,300,25,13,MUTED)
        else:
            for j,(name,state) in enumerate(self.checks.items()):
                label(self.body,name,0,4+33*j,212,28,13)
                label(self.body,state,214,4+33*j,84,28,13,ACC if state=='匹配' else WARN,True,'e')
            button(self.body,'生成并安装',0,279,145,lambda:self.install(False))
            button(self.body,'撤销安装',155,279,145,lambda:self.install(True))
            button(self.body,'重建本地地图',0,327,300,lambda:self.refresh(True))
            label(self.body,'停用旧 MAN Glass，启用 Coaches 0.7。',0,376,300,26,13,MUTED)
            label(self.body,'撤销仅移除本助手新增且未被修改的文件。',0,402,300,26,13,MUTED)
            return
        button(self.body,'恢复本页默认值',0,401,300,self.reset)
    def reset(self):
        for k in self.rows:
            if k in DEFAULT:self.cfg[k]=DEFAULT[k]
        self.save()
        self.tab(self.mode)
        self.display()
    def display(self):
        raw=self.live if self.active else EMPTY
        key=(raw,self.cfg['bar'],self.cfg['zoom'],self.cfg['light'],self.cfg['height'])
        if self.last==key:return
        self.last=key
        self.tag.config(text='玻璃预览   /   '+('示例' if raw==EMPTY else '道路未匹配' if road_lost(raw) else '实时'))
        ppm=self.render.paint(self.example if raw==EMPTY else raw,self.cfg)
        self.photo=tk.PhotoImage(data=ppm,format='PPM')
        self.screen.config(image=self.photo)
    def choose(self):
        if self.busy:return
        path=filedialog.askdirectory(title='选择含有 base_map.scs 的游戏安装目录',initialdir=self.root or lib.steam())
        if not path:return
        if not lib.valid(path):return messagebox.showwarning('目录无效','没有找到欧卡 2 的 64 位程序和地图包。')
        self.root=Path(path)
        self.save()
        self.refresh()
    def stop(self):
        if self.active:self.render.api.releaseFeed()
        self.active=False
        self.live=EMPTY
    def pause(self):
        self.want=not self.want
        if not self.want:self.stop()
        self.hudbutton.config(text='暂停 HUD' if self.want else '恢复 HUD')
        self.display()
    def install(self,remove):
        if self.busy or not self.root or self.test:return
        msg='撤销本助手新增的组件并备份？' if remove else '使用本机客车 DLC 生成三车型玻璃模组，只添加缺少的组件。请先退出游戏。继续吗？'
        if not messagebox.askyesno('CurvePilot',msg):return
        self.stop()
        try:messagebox.showinfo('组件管理',Install(self.root,self.data).apply(remove))
        except Exception as e:messagebox.showwarning('未完成操作',str(e))
        self.refresh()
    def launch(self):
        if self.test:return
        if self.busy:return messagebox.showinfo('准备中','地图就绪后即可启动。')
        if not self.ready or not self.source:
            self.tab(2)
            return messagebox.showwarning('暂未就绪','请先确认游戏目录、地图状态和组件。')
        if not self.want:self.pause()
        if not self.connect():return
        os.startfile('steam://rungameid/227300')
        if self.cfg['mini']:self.win.iconify()
    def connect(self):
        if self.active:return True
        if self.test:return False
        if not self.render.api.acquireFeed():
            self.pause()
            messagebox.showwarning('通道占用','请先关闭旧版 HUD 或其他助手窗口，再点击恢复 HUD。')
            return False
        self.active=True
        return True
    def refresh(self,force=False):
        if self.busy:return
        self.stop()
        self.key=self.source=None
        self.ready=False
        self.checks={}
        if not lib.valid(self.root):self.root=lib.discover()
        s=str(self.root or '未找到游戏，请手动选择')
        self.folder.config(text=s if len(s)<=54 else s[:8]+'…'+s[-43:])
        if self.root:
            docs=self.data/'mock-documents' if self.test else None
            package=Install(self.root,self.data,docs)
            if self.test:
                import coaches
                model=package.paths[coaches.NAME]
                model.parent.mkdir(parents=True,exist_ok=True)
                generated=package.payload()[coaches.NAME]
                lib.atomic(model,generated)
            self.checks=package.inspect()
        self.ready=bool(self.checks) and all(v=='匹配' for v in self.checks.values())
        if self.mode==2:self.tab(2)
        if not self.root:
            self.maps.config(text='请选择游戏目录',fg=WARN)
            return
        root=self.root
        self.busy=True
        self.maps.config(text='正在检查本机地图…',fg=MUTED)
        self.progress.place_configure(width=3)
        def worker():
            try:
                def update(n,msg):self.channel.put(('progress',n,msg))
                key=lib.fingerprint(root)
                cached=None if force else lib.cache(root,self.data)
                dst,n,j=cached or lib.build(root,self.data,update)
                update(98,'加载本地索引…')
                src=Source(dst)
                if key!=lib.fingerprint(root):raise RuntimeError('游戏已更新，请重新检测')
                self.channel.put(('done',key,src,n,j))
            except Exception as e:self.channel.put(('error',str(e),traceback.format_exc()))
        threading.Thread(target=worker,daemon=True).start()
    def tick(self):
        start=time.monotonic()
        while not self.channel.empty():
            item=self.channel.get()
            if item[0]=='progress':
                self.progress.place_configure(width=max(1,round(item[1]*5.48)))
                self.maps.config(text=item[2],fg=MUTED)
            elif item[0]=='error':
                self.busy=False
                self.error=item[2]
                lib.atomic(self.data/'error.log',item[2].encode())
                self.maps.config(text='建图失败 · '+item[1][:44],fg=WARN)
            else:
                _,self.key,self.source,n,j=item
                self.busy=False
                self.progress.place_configure(width=548)
                self.maps.config(text=f'本地地图    /    {n:,} 条道路     ·     {j:,} 个路口',fg=ACC)
        if self.source and start>self.check_at:
            self.check_at=start+20
            if not lib.valid(self.root) or self.key!=lib.fingerprint(self.root):self.refresh()
        if self.busy:status='正在准备地图'
        elif not self.ready:status='请在「管理」页检查组件'
        elif not self.source:status='地图未就绪'
        elif not self.want:status='HUD 已暂停'
        elif self.test:status='测试模式'
        elif self.connect():
            self.live,status=self.source.next(self.cfg)
            if self.live!=EMPTY or self.lastsent!=EMPTY:self.render.paint(self.live,self.cfg,False)
            self.lastsent=self.live
        else:status='通道被占用'
        self.status.config(text='●    '+status,fg=ACC if self.ready and self.want and not road_lost(self.live) else WARN)
        if self.win.state()=='normal':self.display()
        self.win.after(max(10,round(100-1000*(time.monotonic()-start))),self.tick)
    lastsent=EMPTY
    def quit(self):
        if self.busy and not self.test and not messagebox.askyesno('退出','地图尚未加载完成，确定退出吗？'):return
        self.stop()
        self.render.api.finish()
        self.win.destroy()

def verify(app):
    def check():
        if app.error:raise AssertionError(app.error)
        if not app.busy:
            assert app.source and app.ready
            before=app.render.paint(app.example,app.cfg)
            app.rows['bar'].invoke()
            assert app.render.paint(app.example,app.cfg)!=before
            app.reset()
            app.tab(1)
            app.rows['gps'].invoke()
            assert not settings(app.data)[0]['gps']
            app.reset()
            app.tab(2)
            assert len(app.checks)==6
            app.tab(0)
            app.pause()
            app.pause()
            net=app.source.net
            net.nav.enabled=False
            speeds=[]
            for bits in (0,2,4,-1):
                f=Fix(11363.6335754,29886.9798279,16.28968,-1.57156,56.76,70,signals=bits)
                path,a=net.forecast(f,3.3,1)
                raw=packet(f,net,path,a,a.speed if a else None,Load(1.9,-.3))
                speeds.append(FORMAT.unpack(raw)[0])
                assert len(app.render.paint(raw,app.cfg))==393231
            assert speeds[1]==20
            from types import SimpleNamespace
            demo=packet(f._replace(speed=82),SimpleNamespace(branches=[]),[],None,None,Load(1.9,-.3))
            assert road_lost(demo) and FORMAT.unpack(demo)[-1]==82
            png=tk.PhotoImage(data=app.render.paint(demo,app.cfg),format='PPM')
            png.write(str(app.data/'no-road.png'),format='png')
            assert not road_lost(raw) and app.render.paint(demo,app.cfg)!=app.render.paint(EMPTY,app.cfg)
            lib.save(app.data/'verified.json',dict(maps=app.maps['text'],states=app.checks,speeds=speeds,no_road_kmh=FORMAT.unpack(demo)[-1],
                preview=[app.photo.width(),app.photo.height()],frozen=getattr(sys,'frozen',False)))
            app.quit()
        else:app.win.after(200,run)
    def run():
        try:check()
        except Exception:
            lib.atomic(app.data/'failure.log',traceback.format_exc().encode())
            app.quit()
    app.win.after(200,run)

if __name__=='__main__':
    test=len(sys.argv)==3 and sys.argv[1]=='--self-test'
    data=Path(sys.argv[2]).resolve() if test else Path(os.environ['LOCALAPPDATA'])/'CurvePilot'/'0.7'
    try:
        ct.windll.user32.SetProcessDPIAware()
        if not test:
            kernel=ct.WinDLL('kernel32',use_last_error=True)
            kernel.CreateMutexW.restype=ct.c_void_p
            single=kernel.CreateMutexW(None,False,'Local\\CurvePilot07Window')
            if not single or ct.get_last_error()==183:
                user=ct.windll.user32
                user.FindWindowW.restype=ct.c_void_p
                handle=ct.c_void_p(user.FindWindowW(None,TITLE))
                if handle:
                    user.ShowWindow(handle,9)
                    user.SetForegroundWindow(handle)
                sys.exit()
        win=tk.Tk()
        if test:win.withdraw()
        app=App(win,data,test)
        if test:verify(app)
        elif '--minimized' in sys.argv:win.iconify()
        win.mainloop()
    except Exception:
        lib.atomic(data/'failure.log',traceback.format_exc().encode())
        if not test:raise
        sys.exit(1)

