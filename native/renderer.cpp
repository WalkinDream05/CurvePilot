// Local 512x256 texture publisher. Renders a validated frame from the desktop app.
// This program has no access to the game process or to other windows' pixels.
#define NOMINMAX
#include <windows.h>
#include <gdiplus.h>
#include <algorithm>
#include <cmath>
#include <cwchar>
#include <cstring>
#include <cstdio>
#include <cstdint>
using namespace Gdiplus;
constexpr int W=512,H=256;
struct Frame {
    int speed, meters, tone, source;
    float ratio;
    int na,nr,marker;
    PointF arrow[96], road[256];
    int actualSpeed;
};
static_assert(sizeof(Frame)==2852);
constexpr int NO_ROAD=3;



static const DWORD ice=0xffb4faff, white=0xfff5ffff, mint=0xff69ffda;
static const DWORD amber=0xffffcd63, red=0xffff826e;
static bool valid(const Frame& f){
    if(f.source==NO_ROAD){
        if(f.na||f.nr||f.speed!=-1||f.meters!=-1||f.actualSpeed < -1||f.actualSpeed>999)return false;
    }else if(f.actualSpeed!=-1)return false;
    if(f.na<0||f.na>96||f.nr<0||f.nr>256||f.marker < -1||f.marker>=f.nr
       ||f.speed < -1||f.speed>200||f.meters < -1||f.meters>1000||!std::isfinite(f.ratio))return false;
    for(int i=0;i<f.na+f.nr;i++){
        auto p=i<f.na?f.arrow[i]:f.road[i-f.na];
        if(!(p.X>=0&&p.X<=380&&p.Y>=0&&p.Y<=152))return false;
    }
    return true;
}
static void path(Graphics& g,GraphicsPath& p,DWORD col,float width=0){
    if(width){
        Pen pen(Color(col),width);
        pen.SetLineJoin(LineJoinRound);
        pen.SetLineCap(LineCapRound,LineCapRound,DashCapRound);
        g.DrawPath(&pen,&p);
    }else{
        SolidBrush brush{Color(col)};g.FillPath(&brush,&p);
    }
}
static void label(Graphics& g,const wchar_t* s,float x,float y,float size,float width,DWORD col,int style){
    FontFamily face(L"Segoe UI");
    GraphicsPath p;
    p.AddString(s,-1,&face,style,size,PointF(0,0),StringFormat::GenericTypographic());
    RectF b;p.GetBounds(&b);
    float sx=std::min(1.f,width/std::max(1.f,b.Width));
    Matrix m(sx,0,0,1,x-sx*(b.X+b.Width/2),y-(b.Y+b.Height/2));
    p.Transform(&m);path(g,p,col);
}
// An amber pin with a broken outline and slash replaces the turn arrow.
// A different position, type scale, dial and colour distinguish actual speed.
static void lostRoad(Graphics& g,int speed){
    GraphicsPath pin;
    pin.AddBezier(36.f,43.f,37.f,14.f,87.f,11.f,88.f,47.f);
    pin.AddBezier(88.f,47.f,88.f,57.f,84.f,63.f,81.f,68.f);
    pin.StartFigure();
    pin.AddBezier(74.f,79.f,70.f,85.f,66.f,90.f,62.f,96.f);
    pin.AddBezier(62.f,96.f,52.f,82.f,40.f,66.f,37.f,57.f);
    pin.StartFigure();
    pin.AddLine(29.f,28.f,95.f,92.f);
    path(g,pin,amber,6);
    if(speed<0)return;
    GraphicsPath dial;
    dial.AddArc(290.f,21.f,56.f,56.f,158.f,224.f);
    dial.StartFigure();
    dial.AddLine(318.f,49.f,330.f,36.f);
    path(g,dial,mint,5);
    GraphicsPath hub;
    hub.AddEllipse(313.f,44.f,10.f,10.f);
    path(g,hub,mint);
    wchar_t text[12]={};
    swprintf_s(text,L"%d",speed);
    label(g,text,318,85,45,98,mint,FontStyleBold);
    label(g,L"km/h",318,118,17,66,mint,FontStyleBold);
}
static void render(Graphics& g,const Frame& f,bool on,float zoom,float dy){
    g.Clear(Color(255,0,0,0));
    if(!on)return;
    g.SetSmoothingMode(SmoothingModeAntiAlias);
    g.TranslateTransform(256*(1-zoom),128+dy-104*zoom);
    g.ScaleTransform(zoom*W/380.f,zoom*W/380.f);
    DWORD accent=f.tone==2?red:f.tone==1?amber:white;
    if(f.source==NO_ROAD)lostRoad(g,f.actualSpeed);
    if(f.na>=3){
        GraphicsPath p;p.AddPolygon(f.arrow,f.na);
        path(g,p,f.source==1?mint:f.source==2?amber:ice);
    }
    wchar_t buf[28]={};
    if(f.meters>=0){
        swprintf_s(buf,L"%d m",f.meters);
        label(g,buf,62,120,23,110,ice,FontStyleBold);
    }
    if(f.speed<0)wcscpy_s(buf,L"– –");
    else if(!f.speed)wcscpy_s(buf,L"<5");
    else swprintf_s(buf,L"%d",f.speed);
    label(g,buf,186,62,102,151,accent,FontStyleRegular);
    label(g,L"km/h",186,116,20,70,ice,FontStyleBold);
    if(f.nr>1){
        GraphicsPath line;line.AddLines(f.road,f.nr);path(g,line,0xff64d5fb,5);
        if(f.marker>=0){
            auto point=f.road[f.marker];GraphicsPath pin;
            pin.AddEllipse(point.X-6,point.Y-6,12.f,12.f);path(g,pin,accent);
        }
        auto c=f.road[0];
        PointF vertices[]={{c.X,c.Y-11},{c.X+10,c.Y+10},{c.X,c.Y+5},{c.X-10,c.Y+10}};
        GraphicsPath car;car.AddPolygon(vertices,4);path(g,car,white);
    }
    if(f.ratio>=0){
        for(int i=0;i<20;++i){
            GraphicsPath tick;
            tick.AddLine(114.f+7.5f*i,139.f,118.f+7.5f*i,139.f);
            DWORD color=f.ratio>=.9?red:f.ratio>=.75?amber:mint;
            path(g,tick,i+.5f<=20*f.ratio?color:0xff183d44,4);
        }
    }
}

#include "channel.hpp"
static ULONG_PTR token;
static HANDLE singleton;
static cp::Mapping* channel;
static uint32_t pixels[W*H];
#define API extern "C" __declspec(dllexport)
API int start(){
    if(token)return 1;
    GdiplusStartupInput settings;
    return GdiplusStartup(&token,&settings,nullptr)==Ok;
}
API void releaseFeed(){
    if(channel){channel->send(nullptr,false); delete channel; channel=nullptr;}
    if(singleton){CloseHandle(singleton);singleton=nullptr;}
}
API int acquireFeed(){
    if(channel)return 1;
    singleton=CreateMutexW(nullptr,FALSE,L"Local\\CurvePilotGlass031Producer");
    if(!singleton||GetLastError()==ERROR_ALREADY_EXISTS){releaseFeed();return 0;}
    channel=new cp::Mapping;
    if(!channel->open(true)){releaseFeed();return 0;}
    return 1;
}
API void finish(){
    releaseFeed();
    if(token){GdiplusShutdown(token);token=0;}
}
// A non-null output requests an isolated preview, never sent to the vehicle.
API int paint(const Frame* src,int size,int scale,int shift,int light,BYTE* out,int outSize){
    if(!token||!src||size!=sizeof(Frame)||!valid(*src)||(out&&outSize!=W*H*3)
        ||scale<70||scale>110||shift< -16||shift>16||light<30||light>100)return 0;
    bool visible=src->source==NO_ROAD||src->nr||src->na||src->speed>=0;
    {
        Bitmap bmp(W,H,W*4,PixelFormat32bppPARGB,(BYTE*)pixels);
        Graphics g(&bmp);render(g,*src,visible,scale*.01f,float(shift));
    }
    for(int i=0;i<W*H;i++){
        auto p=(BYTE*)&pixels[i];
        if(light!=100)for(int c=0;c<3;++c)p[c]=BYTE((p[c]*light+50)/100);
        if(out){
            // Preview only: dark windscreen, a subtle horizon and lane guides.
            int x=i%W,y=i/W;
            const float d=std::abs(float(x-256));
            float t=std::max(0.f,(y-42.f)/214.f),edge=38.f+t*235;
            int guide=0;
            if(y>=42){
                if(std::abs(d-edge)<.6f+t)guide=36;
                if(std::abs(d-edge*.62f)<.4f+t && (int(80*std::log(t+.12f))%32+32)%32<13)guide=20;
                if(d>edge)guide-=5;
            }
            int glow=int(13*std::exp(-std::abs(y-42)/65.f));
            int bkg[]={11+glow+guide,21+glow+guide,33+glow+guide};
            for(int c=0;c<3;++c)out[i*3+c]=BYTE(std::min(255,bkg[c]+p[2-c]));
        }
    }
    if(!out){
        if(!channel)return 0;
        channel->send(pixels,visible);
    }
    return 1;
}
