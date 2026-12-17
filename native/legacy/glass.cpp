// CurvePilot desktop HUD. The only game reference is its foreground window rectangle.
#define NOMINMAX
#include <windows.h>
#include <gdiplus.h>
#include <algorithm>
#include <cmath>
#include <cwchar>
using namespace Gdiplus;
static HWND overlay;
static ULONG_PTR token;
static HDC dc;
static HBITMAP dib;
static HGDIOBJ original;
static void* pixels;
static int width, height;
static const DWORD ice=0xffb4faff, white=0xfff5ffff, mint=0xff69ffda;
static const DWORD amber=0xffffcd63, red=0xffff826e, ink=0xde051722;
static bool game(HWND h,DWORD pid){
    if(!h || !pid || IsIconic(h) || GetForegroundWindow()!=h)return false;
    DWORD owner=0; GetWindowThreadProcessId(h,&owner);
    wchar_t title[80]={}; GetWindowTextW(h,title,80);
    return owner==pid && !wcscmp(title,L"Euro Truck Simulator 2");
}
static void clearSurface(){
    if(dc && original)SelectObject(dc,original);
    if(dib)DeleteObject(dib);
    if(dc)DeleteDC(dc);
    original=nullptr;dib=nullptr;dc=nullptr;pixels=nullptr;
}
static bool surface(int w,int h){
    if(dc && width==w && height==h)return true;
    clearSurface();
    BITMAPINFO bi={}; bi.bmiHeader.biSize=sizeof(BITMAPINFOHEADER);
    bi.bmiHeader.biWidth=w;bi.bmiHeader.biHeight=-h;
    bi.bmiHeader.biPlanes=1;bi.bmiHeader.biBitCount=32;bi.bmiHeader.biCompression=BI_RGB;
    dc=CreateCompatibleDC(nullptr);
    dib=CreateDIBSection(dc,&bi,DIB_RGB_COLORS,&pixels,nullptr,0);
    if(!dc||!dib||!pixels){clearSurface();return false;}
    original=SelectObject(dc,dib);width=w;height=h;
    return true;
}
static void stroke(Graphics& g, GraphicsPath& p, DWORD color, float size){
    Pen pen(Color(color),size);
    pen.SetLineJoin(LineJoinRound);
    pen.SetLineCap(LineCapRound,LineCapRound,DashCapRound);
    g.DrawPath(&pen,&p);
}
static void solid(Graphics& g, GraphicsPath& p,DWORD color){
    SolidBrush fill{Color(color)};
    g.FillPath(&fill,&p);
}
static void glyph(Graphics& g,GraphicsPath& p,DWORD color,float edge){
    stroke(g,p,0x29001322,edge+7);
    stroke(g,p,0x59001420,edge+3);
    stroke(g,p,ink,edge);
    solid(g,p,color);
}
static void text(Graphics& g,const wchar_t* label,float x,float y,float size,DWORD color,float maxwidth){
    FontFamily face(L"Segoe UI");
    GraphicsPath p;
    p.AddString(label,-1,&face,FontStyleBold,size,PointF(0,0),StringFormat::GenericTypographic());
    RectF bounds;p.GetBounds(&bounds);
    float sx=std::min(1.f,maxwidth/std::max(1.f,bounds.Width));
    Matrix m(sx,0,0,1,x-sx*(bounds.X+bounds.Width*.5f),y-(bounds.Y+bounds.Height*.5f));
    p.Transform(&m);glyph(g,p,color,size>30?3.5f:2.8f);
}
static void line(Graphics& g,float x,float y,float u,float v,DWORD col,float thickness){
    GraphicsPath p;p.AddLine(x,y,u,v);stroke(g,p,col,thickness);
}
// Design space is 380 x 152. Both the navigation glyph and road are vector paths.
static void paint(Graphics& g, float scale, int speed,int meters,int tone,int source,
                  float ratio,const PointF* arrow,int na,const PointF* road,int nr,int mark){
    g.Clear(Color(0,0,0,0));
    g.SetSmoothingMode(SmoothingModeAntiAlias);
    g.SetPixelOffsetMode(PixelOffsetModeHighQuality);
    g.ScaleTransform(scale,scale);
    DWORD color=tone==2?red:tone==1?amber:white;
    DWORD arrowColor=source==2?amber:source==1?mint:ice;
    wchar_t buf[24]={};
    if(na>=3){
        GraphicsPath p(FillModeWinding);p.AddPolygon(arrow,na);
        glyph(g,p,arrowColor,3.8f);
    }
    if(meters>=0){
        swprintf_s(buf,L"%d m",meters);
        text(g,buf,62,118,21,white,100);
    }
    if(source==1){
        GraphicsPath p;p.AddEllipse(57.f,135.f,10.f,5.f);glyph(g,p,mint,2.f);
    }
    if(speed>=0){
        if(speed)swprintf_s(buf,L"%d",speed);else wcscpy_s(buf,L"<5");
        text(g,buf,185,65,94,color,151);
    }else{
        for(float x:{152.f,191.f}){
            line(g,x,66,x+26,66,ink,10);
            line(g,x,66,x+26,66,ice,5);
        }
    }
    text(g,L"km/h",185,115,19,ice,60);
    if(ratio>=0){
        float end=122.f+126.f*std::min(ratio,1.f);
        line(g,122,136,248,136,0xbd061925,7);
        line(g,122,136,248,136,0xaa8ba5b0,2);
        if(end>122.5f)line(g,122,136,end,136,ratio>=.9f?red:ratio>=.75f?amber:mint,4);
        line(g,216.5f,132,216.5f,140,ink,4);
        line(g,216.5f,132,216.5f,140,white,1.5f);
    }
    if(nr>1){
        GraphicsPath p;p.AddLines(road,nr);
        stroke(g,p,0x45061c2b,17);stroke(g,p,ink,10);
        stroke(g,p,0xdd4bcadb,5);stroke(g,p,0xebd3ffff,1.6f);
        if(mark>=0 && mark<nr){
            auto c=road[mark];GraphicsPath dot;
            dot.AddEllipse(c.X-5,c.Y-5,10.f,10.f);glyph(g,dot,tone?color:white,3.f);
        }
        auto c=road[0];
        PointF car[]={{c.X,c.Y-10},{c.X+9,c.Y+9},{c.X,c.Y+5},{c.X-9,c.Y+9}};
        GraphicsPath pin;pin.AddPolygon(car,4);glyph(g,pin,white,3.f);
    }
}
#define API extern "C" __declspec(dllexport)
API void hide_hud(){if(overlay && IsWindowVisible(overlay))ShowWindow(overlay,SW_HIDE);}
API void close_hud(){
    if(overlay)DestroyWindow(overlay);overlay=nullptr;
    clearSurface();
    if(token)GdiplusShutdown(token);token=0;
}
static bool init(){
    if(!token){GdiplusStartupInput in;if(GdiplusStartup(&token,&in,nullptr)!=Ok)return false;}
    return true;
}
API int draw_hud(DWORD pid,int speed,int meters,int tone,int source,float ratio,
                 const PointF* arrow,int na,const PointF* road,int nr,int mark,
                 float xpos,float ypos,float zoom,int opacity){
    HWND win=GetForegroundWindow();
    if(!game(win,pid)){hide_hud();return 0;}
    RECT rect={};POINT pos={};
    if(!GetClientRect(win,&rect)||!ClientToScreen(win,&pos)||rect.bottom<480||rect.right<640){
        hide_hud();return 0;
    }
    if(!init())return -1;
    if(!overlay){
        overlay=CreateWindowExW(WS_EX_NOACTIVATE|WS_EX_LAYERED|WS_EX_TOOLWINDOW|WS_EX_TRANSPARENT|WS_EX_TOPMOST,
          L"STATIC",L"CurvePilot Glass",WS_POPUP,0,0,0,0,nullptr,nullptr,GetModuleHandle(nullptr),nullptr);
        if(!overlay)return -2;
    }
    float scale=std::clamp(rect.bottom/1600.f*zoom,.62f,2.4f);
    int w=int(ceilf(380*scale)),h=int(ceilf(152*scale));
    if(!surface(w,h)){hide_hud();return -3;}
    {
        Bitmap bmp(w,h,w*4,PixelFormat32bppPARGB,(BYTE*)pixels);
        Graphics g(&bmp);
        paint(g,scale,speed,meters,tone,source,ratio,arrow,na,road,nr,mark);
    }
    if(!game(win,pid)){hide_hud();return 0;}
    pos.x+=std::clamp(int(rect.right*xpos)-w/2,0,std::max(0,int(rect.right)-w));
    pos.y+=std::clamp(int(rect.bottom*ypos)-h/2,0,std::max(0,int(rect.bottom)-h));
    POINT origin={};SIZE size={w,h};BLENDFUNCTION blend={AC_SRC_OVER,0,(BYTE)opacity,AC_SRC_ALPHA};
    if(!UpdateLayeredWindow(overlay,nullptr,&pos,&size,dc,&origin,0,&blend,ULW_ALPHA)){hide_hud();return -4;}
    if(!IsWindowVisible(overlay))SetWindowPos(overlay,HWND_TOPMOST,0,0,0,0,
        SWP_NOACTIVATE|SWP_NOMOVE|SWP_NOSIZE|SWP_SHOWWINDOW);
    return 1;
}
#ifdef TEST_GLASS
API int render_sample(BYTE* buffer,int speed,int meters,int tone,int source,float ratio,
                const PointF* arrow,int na,const PointF* road,int nr,int mark){
    if(!init() || !surface(760,304))return 0;
    { Bitmap bmp(760,304,760*4,PixelFormat32bppPARGB,(BYTE*)pixels);Graphics g(&bmp);
      paint(g,2.f,speed,meters,tone,source,ratio,arrow,na,road,nr,mark); }
    CopyMemory(buffer,pixels,760*304*4);return 1;
}
#endif

