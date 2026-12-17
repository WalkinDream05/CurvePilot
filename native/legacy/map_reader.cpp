// Local Route Advisor feature mask for CurvePilot. No input or hooks.
#define NOMINMAX
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <cwchar>
#include <cmath>
#include <algorithm>
static bool game(HWND h, DWORD pid){
    if(!h || !pid || h!=GetForegroundWindow() || IsIconic(h))return false;
    DWORD owner=0;GetWindowThreadProcessId(h,&owner);
    if(owner!=pid)return false;
    wchar_t title[96]={};GetWindowTextW(h,title,96);
    return wcscmp(title,L"Euro Truck Simulator 2")==0;
}
extern "C" __declspec(dllexport) int read_map(DWORD pid, unsigned char* out, int bytes){
    // Coordinates normalised to the supplied 1600p layout. u right, v forward.
    constexpr int W=448,H=244;
    if(!out || bytes!=W*H)return -1;
    ZeroMemory(out,bytes);
    HWND win=GetForegroundWindow();
    if(!game(win,pid))return 0;
    RECT r={};GetClientRect(win,&r);
    if(r.bottom<640 || r.bottom>5000 || r.right<r.bottom)return -1;
    double scale=r.bottom/1600.;
    int left=r.right-int(500*scale+.5),top=r.bottom-int(412*scale+.5);
    int w=int(W*scale+.5),h=int(H*scale+.5);
    POINT at={left,top};
    if(!ClientToScreen(win,&at))return -1;
    left=at.x;top=at.y;
    for(int y=0;y<3;y++)for(int x=0;x<3;x++){
        if(WindowFromPoint({left+(w-1)*x/2,top+(h-1)*y/2})!=win)return 0;
    }
    HDC src=GetDC(nullptr);if(!src)return -1;
    HDC dst=CreateCompatibleDC(src);
    BITMAPINFO bi={};bi.bmiHeader.biSize=sizeof(BITMAPINFOHEADER);
    bi.bmiHeader.biWidth=w;bi.bmiHeader.biHeight=-h;bi.bmiHeader.biPlanes=1;
    bi.bmiHeader.biBitCount=32;bi.bmiHeader.biCompression=BI_RGB;
    void* data=nullptr;
    HBITMAP bitmap=CreateDIBSection(src,&bi,DIB_RGB_COLORS,&data,nullptr,0);
    int result=-1;
    if(dst && bitmap){
        auto prev=SelectObject(dst,bitmap);
        BOOL ok=BitBlt(dst,0,0,w,h,src,left,top,SRCCOPY);
        GdiFlush();
        if(ok && game(win,pid)){
            int blue=0;
            for(int y=0;y<H;y++){
                const auto line=(const unsigned char*)data+4*w*std::min(h-1,int(y*scale));
                for(int x=0;x<W;x++){
                    int u=x-224,v=168-y;
                    const auto px=line+4*std::min(w-1,int(x*scale));
                    int b=px[0],g=px[1],r=px[2];
                    if(abs(u)<=15 && abs(v)<=14 && b>150 && b>g+35 && g>80 && g>r+45)blue++;
                    if(u< -163 && v>66)continue; // limit badge
                    if((r>155 && r>g+84 && g>=28 && g<117 && b<67 && g>b+12)
                        ||(g>=160 && r<156 && g>r+60 && b<86))out[y*W+x]=1;
                }
            }
            result=blue>=55?blue:1;
            if(result==1)ZeroMemory(out,bytes);
        }
        SelectObject(dst,prev);
    }
    if(bitmap)DeleteObject(bitmap);
    if(dst)DeleteDC(dst);
    ReleaseDC(nullptr,src);
    return result;
}


