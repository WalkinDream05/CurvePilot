// Optional ETS2 telemetry plugin. Publishes only the three logical switch states.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include "scssdk_telemetry.h"
#include "common/scssdk_telemetry_truck_common_channels.h"

struct Block { volatile LONG seq; DWORD tag, pid, bits; ULONGLONG tick; };
static_assert(sizeof(Block)==24);
static HANDLE handle;
static Block* block;
static bool active;
static unsigned char bits, valid;
static const unsigned char flags[] = {1, 2, 4};

static void publish(){
    if(!block) return;
    InterlockedIncrement(&block->seq);
    block->tag=0x43505331;
    block->pid=GetCurrentProcessId();
    block->bits=(active && valid==7) ? (bits|8) : 0;
    block->tick=GetTickCount64();
    InterlockedIncrement(&block->seq);
}
static SCSAPI_VOID event_cb(scs_event_t e,const void*,scs_context_t){
    if(e==SCS_TELEMETRY_EVENT_started) active=true;
    if(e==SCS_TELEMETRY_EVENT_paused) active=false;
    publish();
}
static SCSAPI_VOID channel_cb(scs_string_t,scs_u32_t,const scs_value_t* v,scs_context_t ctx){
    unsigned char flag=*static_cast<const unsigned char*>(ctx);
    if(!v || v->type!=SCS_VALUE_TYPE_bool){valid&=~flag;bits&=~flag;return;}
    valid|=flag;
    if(v->value_bool.value) bits|=flag;
    else bits&=~flag;
}
SCSAPI_VOID scs_telemetry_shutdown(){
    active=false; publish();
    if(block) UnmapViewOfFile(block);
    if(handle) CloseHandle(handle);
    block=nullptr; handle=nullptr;
}
SCSAPI_RESULT scs_telemetry_init(scs_u32_t version,const scs_telemetry_init_params_t* params){
    if(version!=SCS_TELEMETRY_VERSION_1_00 && version!=SCS_TELEMETRY_VERSION_1_01) return SCS_RESULT_unsupported;
    const auto p=static_cast<const scs_telemetry_init_params_v100_t*>(params);
    active=false; bits=valid=0;
    wchar_t name[96];
    wsprintfW(name,L"Local\\TsukiCurveSignals1_%lu", GetCurrentProcessId());
    handle=CreateFileMappingW(INVALID_HANDLE_VALUE,nullptr,PAGE_READWRITE,0,sizeof(Block),name);
    if(!handle) return SCS_RESULT_generic_error;
    block=(Block*)MapViewOfFile(handle,FILE_MAP_WRITE,0,0,sizeof(Block));
    if(!block){scs_telemetry_shutdown();return SCS_RESULT_generic_error;}
    InterlockedExchange(&block->seq,0);publish();
    auto evt=[&](scs_event_t e){return p->register_for_event(e,event_cb,nullptr)==SCS_RESULT_ok;};
    auto reg=[&](const char* name,int i){
        return p->register_for_channel(name,SCS_U32_NIL,SCS_VALUE_TYPE_bool,0,channel_cb,
            const_cast<unsigned char*>(&flags[i]))==SCS_RESULT_ok;
    };
    if(!evt(SCS_TELEMETRY_EVENT_frame_end)||!evt(SCS_TELEMETRY_EVENT_started)||
        !evt(SCS_TELEMETRY_EVENT_paused)||!reg(SCS_TELEMETRY_TRUCK_CHANNEL_lblinker,0)||
        !reg(SCS_TELEMETRY_TRUCK_CHANNEL_rblinker,1)||!reg(SCS_TELEMETRY_TRUCK_CHANNEL_hazard_warning,2)){
        scs_telemetry_shutdown();return SCS_RESULT_generic_error;
    }
    p->common.log(SCS_LOG_TYPE_message,"[CurvePilot] signals ready 1.0");
    return SCS_RESULT_ok;
}

