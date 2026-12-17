#pragma once
#include <windows.h>
#include <cstdint>
#include <cstring>
namespace cp {
constexpr int width=512,height=256,bytes=width*height*4;
constexpr auto channel=L"Local\\TsukiCurveGlass031";
constexpr auto lockName=L"Local\\TsukiCurveGlass031Lock";
struct Packet {
    uint32_t magic,visible;
    ULONGLONG stamp,serial;
    uint32_t pixels[width*height];
};
static_assert(sizeof(Packet)==24+bytes);
struct Mapping {
    HANDLE handle=nullptr,lock=nullptr;
    Packet *ptr=nullptr;
    bool open(bool writer) {
        lock=writer?CreateMutexW(nullptr,FALSE,lockName):
            OpenMutexW(SYNCHRONIZE|MUTEX_MODIFY_STATE,FALSE,lockName);
        if(!lock)return false;
        handle=writer?CreateFileMappingW(INVALID_HANDLE_VALUE,nullptr,PAGE_READWRITE,0,sizeof(Packet),channel):
            OpenFileMappingW(FILE_MAP_READ,FALSE,channel);
        if(!handle)return false;
        ptr=(Packet*)MapViewOfFile(handle,writer?FILE_MAP_WRITE:FILE_MAP_READ,0,0,sizeof(Packet));
        return ptr!=nullptr;
    }
    ~Mapping(){
        if(ptr)UnmapViewOfFile(ptr);
        if(handle)CloseHandle(handle);
        if(lock)CloseHandle(lock);
    }
    bool acquire(){
        auto r=WaitForSingleObject(lock,0);
        return r==WAIT_OBJECT_0||r==WAIT_ABANDONED;
    }
    void send(const uint32_t* pixels,bool on){
        if(!acquire())return;
        ptr->magic=0; ++ptr->serial;
        if(on)memcpy(ptr->pixels,pixels,bytes);
        ptr->stamp=GetTickCount64();ptr->visible=on;
        ptr->magic=0x43504733;
        ReleaseMutex(lock);
    }
};
struct FrameReader {
    uint32_t pixels[width*height]{};
    ULONGLONG stamp=0,serial=0;
    // Called by the rendering thread. Never wait on the producer.
    bool refresh(){
        Mapping m;
        if(m.open(false)&&m.acquire()){
            const auto &p=*m.ptr;
            ULONGLONG next=(p.magic==0x43504733 && p.visible==1 &&
                            GetTickCount64()-p.stamp<=650)?p.stamp:0;
            bool changed=next && (next!=stamp||serial!=p.serial); if(changed){serial=p.serial;memcpy(pixels,p.pixels,bytes);}
            ReleaseMutex(m.lock);
            if(changed){stamp=next;return true;}
            if(next)return false;
        }else if(GetTickCount64()-stamp<=650)return false;
        if(!stamp)return false;
        stamp=0;memset(pixels,0,bytes);return true;
    }
};
}


