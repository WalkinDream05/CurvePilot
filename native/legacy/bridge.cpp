// ETS2 telemetry only. No game input, network, disk I/O or rendering.
#include <windows.h>
#include "scssdk_telemetry.h"
#include "common/scssdk_telemetry_truck_common_channels.h"
#include "common/scssdk_telemetry_job_common_channels.h"
struct Sample {
    DWORD pid, active;
    ULONGLONG ticks;
    double x,y,z;
    float heading, speed, limit, ax, az, satisfaction;
};
static_assert(sizeof(Sample)==64);
struct Block { volatile LONG seq; DWORD tag; Sample sample; };
static HANDLE handle;
static Block* block;
static Sample s;
static bool active, located;
static void publish() {
    if (!block) return;
    s.ticks = GetTickCount64();
    s.active = active && located;
    InterlockedIncrement(&block->seq);
    block->tag=0x43503131;
    block->sample=s;
    InterlockedIncrement(&block->seq);
}
static SCSAPI_VOID event_cb(scs_event_t e,const void*,scs_context_t) {
    if (e==SCS_TELEMETRY_EVENT_started) active=true;
    if (e==SCS_TELEMETRY_EVENT_paused) active=false;
    publish();
}
static SCSAPI_VOID channel_cb(scs_string_t,scs_u32_t,const scs_value_t* v,scs_context_t to) {
    if (to==&s.x) {
        located=v && v->type==SCS_VALUE_TYPE_dplacement;
        if (!located) return;
        const auto& p=v->value_dplacement;
        s.x=p.position.x; s.y=p.position.y; s.z=p.position.z; s.heading=p.orientation.heading;
    } else if(to==&s.ax) {
        if (v && v->type==SCS_VALUE_TYPE_fvector) {
            s.ax=v->value_fvector.x; s.az=v->value_fvector.z;
        } else s.ax=s.az=0;
    } else {
        *static_cast<float*>(to)=v && v->type==SCS_VALUE_TYPE_float ? v->value_float.value : (to==&s.satisfaction?-1.f:0.f);
    }
}
SCSAPI_VOID scs_telemetry_shutdown() {
    active=false; publish();
    if(block) UnmapViewOfFile(block);
    if(handle) CloseHandle(handle);
    block=nullptr; handle=nullptr;
}
SCSAPI_RESULT scs_telemetry_init(scs_u32_t version,const scs_telemetry_init_params_t* params) {
    if(version!=SCS_TELEMETRY_VERSION_1_00 && version!=SCS_TELEMETRY_VERSION_1_01) return SCS_RESULT_unsupported;
    auto p=static_cast<const scs_telemetry_init_params_v100_t*>(params);
    active=located=false; s={}; s.pid=GetCurrentProcessId(); s.satisfaction=-1;
    handle=CreateFileMappingW(INVALID_HANDLE_VALUE,nullptr,PAGE_READWRITE,0,sizeof(Block),L"Local\\TsukiCurvePilot11");
    if(!handle) return SCS_RESULT_generic_error;
    block=(Block*)MapViewOfFile(handle,FILE_MAP_WRITE,0,0,sizeof(Block));
    if(!block) {scs_telemetry_shutdown();return SCS_RESULT_generic_error;}
    InterlockedExchange(&block->seq,0);
    publish();
    auto reg=[&](const char* name,scs_value_type_t type,void* target) {
        return p->register_for_channel(name,SCS_U32_NIL,type,0,channel_cb,target)==SCS_RESULT_ok;
    };
    auto evt=[&](scs_event_t e){return p->register_for_event(e,event_cb,nullptr)==SCS_RESULT_ok;};
    if (!evt(SCS_TELEMETRY_EVENT_frame_end)||!evt(SCS_TELEMETRY_EVENT_started)||!evt(SCS_TELEMETRY_EVENT_paused)
        || !reg(SCS_TELEMETRY_TRUCK_CHANNEL_world_placement,SCS_VALUE_TYPE_dplacement,&s.x)
        || !reg(SCS_TELEMETRY_TRUCK_CHANNEL_speed,SCS_VALUE_TYPE_float,&s.speed)) {
        scs_telemetry_shutdown();return SCS_RESULT_generic_error;
    }
    reg(SCS_TELEMETRY_TRUCK_CHANNEL_navigation_speed_limit,SCS_VALUE_TYPE_float,&s.limit);
    reg(SCS_TELEMETRY_TRUCK_CHANNEL_local_linear_acceleration,SCS_VALUE_TYPE_fvector,&s.ax);
    reg(SCS_TELEMETRY_BUS_JOB_CHANNEL_average_satisfaction,SCS_VALUE_TYPE_float,&s.satisfaction);
    p->common.log(SCS_LOG_TYPE_message,"[CurvePilot] telemetry ready 1.1");
    return SCS_RESULT_ok;
}
