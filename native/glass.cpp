// ReShade 6 / D3D11: identify only the original CP03 accessory texture.
// Late uploads are handled by two 16-pixel strips. No full texture dump.
#define NOMINMAX
#include <windows.h>
#include <d3d11.h>
#include <wrl/client.h>
#include <reshade.hpp>
#include <array>
#include <mutex>
#include <atomic>
#include <cstdio>
#include "channel.hpp"
using namespace reshade::api;
using Microsoft::WRL::ComPtr;
namespace {
using Lock=std::lock_guard<std::recursive_mutex>;
std::recursive_mutex guard;
void info(const char* text){reshade::log::message(reshade::log::level::info,text);}
bool tagged(const void* data,UINT pitch,UINT bottom){
    if(!data||pitch<64||pitch>65536)return false;
    auto p=static_cast<const BYTE*>(data);
    static constexpr char id[]="CP03:6d8472f1HUD";
    bool alpha=true,green=true;
    for(UINT y:{0U,bottom})for(UINT i=0;i<16;++i){
        auto q=p+y*pitch+4*i;
        alpha &= q[3]==id[i];
        green &= q[1]==id[i]&&q[0]==0&&q[2]==0;
    }
    return alpha||green;
}
bool tagged(const subresource_data* data){
    return data && data->row_pitch>=2048 && tagged(data->data,data->row_pitch,255);
}
bool supported(const resource_desc& d){
    if(d.type!=resource_type::texture_2d||d.texture.width!=512||d.texture.height!=256||
        d.texture.depth_or_layers!=1||d.texture.samples!=1||
        (d.usage&resource_usage::shader_resource)==resource_usage::undefined)return false;
    auto f=UINT(d.texture.format);
    return (f>=27&&f<=29)||f==87||f==90||f==91;
}
struct Candidate{
    device *dev=nullptr;
    ComPtr<ID3D11Resource> src;
    ComPtr<ID3D11Texture2D> strips;
    ULONGLONG due=0;
    int tries=0;
};
std::array<Candidate,64> jobs;
std::atomic<int> pending{0};
std::atomic<uint64_t> handle{0};
device *owner=nullptr;
cp::FrameReader reader;
uint32_t swapped[512*256];
bool dynamicTex=false,rgba=false,dirty=false;
ULONGLONG due=0;
void attach(device* dev,ID3D11Resource* tex,const char* origin){
    D3D11_TEXTURE2D_DESC d{};
    static_cast<ID3D11Texture2D*>(tex)->GetDesc(&d);
    if(d.Usage!=D3D11_USAGE_DEFAULT&&d.Usage!=D3D11_USAGE_DYNAMIC){
        info("Glass031: tagged texture is not writable");return;
    }
    Lock l(guard);
    rgba=d.Format>=DXGI_FORMAT_R8G8B8A8_TYPELESS&&d.Format<=DXGI_FORMAT_R8G8B8A8_UNORM_SRGB;
    dynamicTex=d.Usage==D3D11_USAGE_DYNAMIC;
    owner=dev;handle=reinterpret_cast<uint64_t>(tex);dirty=true;due=0;
    char msg[192];
    sprintf_s(msg,"Glass031: both tags confirmed (%s), DXGI=%u usage=%u mips=%u",origin,UINT(d.Format),UINT(d.Usage),d.MipLevels);
    info(msg);
}
bool creating(device* dev,resource_desc& d,subresource_data* data,resource_usage){
    if(!supported(d)||dev->get_api()!=device_api::d3d11||!tagged(data))return false;
    if(d.texture.levels!=1)return false;
    d.flags &= ~resource_flags::immutable;
    d.heap=memory_heap::upload;d.flags|=resource_flags::dynamic;
    return true;
}
void created(device* dev,const resource_desc& d,const subresource_data* data,resource_usage,resource r){
    if(d.type!=resource_type::texture_2d||d.texture.width!=512||d.texture.height!=256||
       dev->get_api()!=device_api::d3d11)return;
    static std::atomic<unsigned> reported{0};
    if(reported.fetch_add(1)<24){
        char msg[144];
        sprintf_s(msg,"Glass031: 512x256 DXGI=%u mips=%u heap=%u initial=%u",UINT(d.texture.format),d.texture.levels,UINT(d.heap),data&&data->data?1U:0U);
        info(msg);
    }
    if(!supported(d))return;
    auto src=reinterpret_cast<ID3D11Resource*>(r.handle);
    if(tagged(data)){attach(dev,src,"initial");return;}
    if((d.flags&resource_flags::immutable)!=resource_flags::none)return;
    Lock l(guard);
    for(auto& job:jobs)if(!job.src){
        job.dev=dev;job.src=src;job.due=GetTickCount64();++pending;return;
    }
}
void discard(Candidate& job){
    auto old=std::move(job);
    job=Candidate{};--pending;
}
void probe(device* dev,ID3D11DeviceContext* ctx,ULONGLONG now){
    int quota=4;
    for(auto& job:jobs){
        if(job.dev!=dev||!job.src||now<job.due)continue;
        if(!quota--)break;
        auto src=job.src.Get();
        if(job.strips){
            D3D11_MAPPED_SUBRESOURCE m{};
            HRESULT hr=ctx->Map(job.strips.Get(),0,D3D11_MAP_READ,D3D11_MAP_FLAG_DO_NOT_WAIT,&m);
            if(hr==DXGI_ERROR_WAS_STILL_DRAWING)continue;
            if(FAILED(hr)){discard(job);continue;}
            bool ok=tagged(m.pData,m.RowPitch,1);
            ctx->Unmap(job.strips.Get(),0);
            job.strips.Reset();
            if(ok){attach(dev,src,"delayed GPU upload");discard(job);continue;}
            const unsigned wait[]={50,200,750,2500};
            if(job.tries==4){discard(job);continue;}
            job.due=now+wait[job.tries++];continue;
        }
        D3D11_TEXTURE2D_DESC d{};
        static_cast<ID3D11Texture2D*>(src)->GetDesc(&d);
        d.Width=16;d.Height=2;d.MipLevels=1;d.BindFlags=0;d.MiscFlags=0;
        d.Usage=D3D11_USAGE_STAGING;d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
        auto native=reinterpret_cast<ID3D11Device*>(dev->get_native());
        if(FAILED(native->CreateTexture2D(&d,nullptr,&job.strips))){discard(job);continue;}
        for(UINT y:{0U,255U}){
            D3D11_BOX line{0,y,0,16,y+1,1};
            ctx->CopySubresourceRegion(job.strips.Get(),0,0,y?1:0,0,src,0,&line);
        }
    }
}
void removed(device* dev,resource r){
    if(handle.load()!=r.handle)return;
    Lock l(guard);
    if(owner==dev&&handle.load()==r.handle){owner=nullptr;handle=0;info("Glass031: released");}
}
void shutdown(device* dev){
    Lock l(guard);
    if(owner==dev){owner=nullptr;handle=0;}
    for(auto& job:jobs)if(job.dev==dev)discard(job);
}
void present(command_queue* queue,swapchain*,const rect*,const rect*,uint32_t,const rect*){
    if(!pending.load()&&!handle.load())return;
    auto dev=queue->get_device();
    if(dev->get_api()!=device_api::d3d11)return;
    auto ctx=reinterpret_cast<ID3D11DeviceContext*>(queue->get_native());
    Lock l(guard);
    auto now=GetTickCount64();
    if(pending.load())probe(dev,ctx,now);
    if(owner!=dev||now<due||!handle.load())return;
    due=now+30;
    auto before=reader.stamp;
    if(!reader.refresh()&&!dirty)return;
    auto target=reinterpret_cast<ID3D11Resource*>(handle.load());
    auto pixels=reader.pixels;
    if(rgba){
        for(int i=0;i<512*256;i++){
            auto p=pixels[i];swapped[i]=(p&0xff00ff00)|((p&255)<<16)|((p>>16)&255);
        }
        pixels=swapped;
    }
    if(dynamicTex){
        D3D11_MAPPED_SUBRESOURCE m{};
        if(FAILED(ctx->Map(target,0,D3D11_MAP_WRITE_DISCARD,0,&m))){dirty=true;return;}
        for(int y=0;y<256;++y)memcpy((BYTE*)m.pData+y*m.RowPitch,pixels+512*y,2048);
        ctx->Unmap(target,0);
    }else ctx->UpdateSubresource(target,0,nullptr,pixels,2048,cp::bytes);
    if((dirty||!before)&&reader.stamp)info("Glass031: live frame uploaded");
    if(before&&!reader.stamp)info("Glass031: panel cleared");
    dirty=false;
}
}
extern "C" __declspec(dllexport) const char *NAME="CurvePilot MAN Glass";
extern "C" __declspec(dllexport) const char *DESCRIPTION="CurvePilot 0.3.1 local advisory display";
#define EVENTS(F) \
 F<reshade::addon_event::create_resource>(creating); \
 F<reshade::addon_event::init_resource>(created); \
 F<reshade::addon_event::destroy_resource>(removed); \
 F<reshade::addon_event::destroy_device>(shutdown); \
 F<reshade::addon_event::present>(present)
BOOL APIENTRY DllMain(HMODULE module,DWORD reason,LPVOID){
    if(reason==DLL_PROCESS_ATTACH){
        if(!reshade::register_addon(module))return FALSE;
        EVENTS(reshade::register_event);
    }else if(reason==DLL_PROCESS_DETACH){
        EVENTS(reshade::unregister_event);
        reshade::unregister_addon(module);
    }
    return TRUE;
}
