// Separate clock challenge for the actual BOX selector, independent of
// the BLE phone script. All relative whole-ms phases of periodic service.
#include "phone_monitor.h"
#include <cassert>
#include <algorithm>
#include <cstdio>
using namespace phone_monitor;
using dashlink::Reading;

struct Changes {
    int last=-1, events=0, span=0, history[20]={};
    void add(int time,int value) {
        assert(value>=last);
        if(value==last)return;
        last=value;
        auto& prev=history[events++%20];
        if(events>20)span=std::max(span,time-prev);
        prev=time;
    }
};

void timing(int source, int gap, int period) {
    constexpr int delay=35;
    int initial=0,now=0,oil=0,oilAge=0,rpmAge=0,local=0;
    for (int phase=0;phase<period;++phase)for (int draw=0;draw<gap;++draw) {
        Changes legacy,corrected,pressureChanges;
        RpmPanel panel;
        // Warm the pipeline. Use the actual write time for age, never
        // the draw time. RPM and 20 ms oil come from separate IDs.
        for(int t=1000+draw;t<62000;t+=gap) {
            int write=t-(t-phase)%period;
            auto get=[=](int at) {
                return Reading{(at-delay)/source,static_cast<uint64_t>(at),true};
            };
            Snapshot s;
            s.phase=Phase::active;
            s.field[rpm]=get(write);
            int prev=write-period;
            while(get(prev).value==s.field[rpm].value)prev-=period;
            s.priorRpm=get(prev);
            const int psi=(write-delay)/20;
            s.field[pressure]={psi,static_cast<uint64_t>(write),true};
            if(t>=2000)legacy.add(t,s.field[rpm].value);
            panel.select(s,t);
            if(t<2000)continue;
            assert(s.field[pressure].value==psi && s.field[pressure].at==unsigned(write));
            assert(s.field[pressure].fresh(t,41) && s.field[rpm].fresh(t,101));
            corrected.add(t,s.field[rpm].value);
            pressureChanges.add(t,psi);
            oilAge=std::max(oilAge,t-psi*20+10);
            rpmAge=std::max(rpmAge,t-s.field[rpm].value*source);
            local=std::max(local,t-int(s.field[rpm].at));
        }
        assert(std::min({legacy.events,corrected.events,pressureChanges.events})>900);
        initial=std::max(initial,legacy.span);
        now=std::max(now,corrected.span);
        oil=std::max(oil,pressureChanges.span);
    }
    std::printf("%d,%d,%d,%d,%d,%d,%d,%d,%d,%d\n",source,gap,period,gap*period,
                initial,now,oil,oilAge,rpmAge,local);
}

int main() {
    // A pending RPM cannot undo invalidation or a stale sample.
    for(int reason=0;reason<6;++reason) {
        RpmPanel panel;
        panel.shown={601,50,true};
        Snapshot frame;
        frame.phase=Phase::active;
        frame.priorRpm={602,81,true};
        frame.field[rpm]={603,100,true};
        if(reason==1)frame.phase=Phase::waitingPhone;
        if(reason==2)frame.field[rpm].available=false;
        if(reason==3)frame.priorRpm.at=50;
        if(reason==4)frame.priorRpm.value=601;
        if(reason==5)frame.priorRpm.at=100;
        panel.select(frame,110);
        assert(frame.field[rpm].value==(reason?603:602));
        assert(frame.field[rpm].available==(reason!=2));
    }
    std::puts("rpm_offer_ms,draw_ms,phone_ms,phases,legacy_rpm20_ms,rpm20_ms,oil20_ms,oil_age_ms,rpm_age_ms,local_rpm_age_ms");
    for(int source : {40,20})for (int gap=30;gap<=32;++gap)for(int period=20;period<=40;++period)timing(source,gap,period);
}
