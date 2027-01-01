#include "pace.h"
#include "routes.h"
#include <cstdio>
#include <cmath>

namespace pace {
namespace {
void clockText(char (&out)[24],const Value& v) {
    if (!v.available()) { strcpy(out,"~"); return; }
    const auto ticks=static_cast<unsigned long>((v.value+5)/10);
    snprintf(out,sizeof(out),"%lu:%02lu.%02lu",ticks/6000,ticks/100%60,ticks%100);
}
unsigned fill(double v, double max, unsigned width) {
    return v<=0 ? 0 : v>=max ? width : unsigned(std::lround(v*width/max));
}
}
View phoneView(const phone_monitor::Snapshot& s,uint64_t now,Mode mode) {
    using namespace phone_monitor;
    View v;
    v.mode=mode;
    if (mode==Mode::wired) return v;
    v.phone=s.phase;
    v.session=s.session;
    v.rejected=s.rejected;
    auto field=[&](Field f) {
        const auto& r=s.field[f];
        if (s.phase!=Phase::active || !(s.enabled & (1u<<f)) || !r.available || now<r.at)
            return Value{0,Source::phone};
        return Value{r.value,Source::phone,r.fresh(now,freshMs)?Quality::ok:Quality::stale,(now-r.at)*1000};
    };
    v.lap=field(lap);
    if (v.lap.available()) { v.current=field(current); v.delta=field(delta); }
    v.previous=field(previous);
    v.best=field(best);
    if (mode==Mode::monitor) {
        v.rpm=field(rpm);
        v.oil=field(pressure);
        if (v.oil.available()) v.oil.value*=100; // tenth kPa -> Pa
    }
    return v;
}

View busView(const dashlink::Route& r,const phone_monitor::Snapshot& phone,uint64_t now,
             Mode mode,bool usb,const char* notice) {
    View v=phoneView(phone,now,mode);
    if (mode==Mode::monitor) return v;
    const auto& w=r.wire;
    const auto t=uint32_t(now);
    const bool joined=w.known && w.joined && t-w.lastHello<=1800;
    v.online=joined && r.lastBatch && t-w.data[REV1_CH_OIL_PRESSURE].at<=250;
    v.usb=usb; v.notice=notice; v.loss=w.lossWarning;
    v.fix=joined && r.timer.fresh(now);
    v.line=r.timer.marked();
    v.advisory=w.policy.psi>0;
    auto get=[&](int id) {
        const auto& a=w.data[id];
        const bool pressure=id==REV1_CH_OIL_PRESSURE;
        const auto age=(uint64_t(t-a.at)*1000)+(pressure && w.pressureAge>a.age ? w.pressureAge : a.age);
        Quality q=Quality::missing;
        if (joined && r.lastBatch) {
            if (a.validity==REV1_SENSOR_FAULT) q=Quality::fault;
            else if (a.validity==REV1_CONFIG_ERROR) q=Quality::uncalibrated;
            else if (pressure ? w.pressureVisible(t) && a.value>=0 : w.valid(id,t)) {
                q=pressure && w.low && v.advisory ? Quality::low : Quality::ok;
            } else if (a.validity) q=Quality::stale;
        }
        return Value{a.value,Source::bus,q,age};
    };
    v.oil=get(REV1_CH_OIL_PRESSURE);
    v.rpm=get(REV1_CH_RPM);
    v.oilTemp=get(REV1_CH_OIL_TEMP);
    v.coolant=get(REV1_CH_COOLANT_TEMP);
    if (mode==Mode::wired) {
        const auto& timer=r.timer;
        auto local=[](int64_t n) {return Value{n,Source::timer,Quality::ok};};
        if (v.fix && timer.lap()) {
            v.lap=local(timer.lap()); v.current=local(timer.currentMs());
        }
        if (timer.lastMs()) v.previous=local(timer.lastMs());
        if (timer.bestMs()) v.best=local(timer.bestMs());
        if (timer.haveDelta()) v.delta=local(timer.deltaMs());
    }
    return v;
}

Display format(const View& v) {
    Display d;
    d.mode=v.mode;
    const bool wired=v.mode==Mode::wired, monitor=v.mode==Mode::monitor;
    const bool phone=v.phone==phone_monitor::Phase::active;
    if (v.lap.available()) snprintf(d.clock[0],24,"LAP %02lu",(unsigned long)v.lap.value);
    else strcpy(d.clock[0],"LAP ~");
    clockText(d.clock[1],v.current); clockText(d.clock[2],v.previous); clockText(d.clock[3],v.best);
    if (v.delta.available()) {
        const auto x=v.delta.value;
        const unsigned long cs=((x<0?-x:x)+5)/10;
        d.sign=!cs ? 0 : x<0 ? -1 : 1;
        snprintf(d.clock[4],24,"%s%lu.%02lu",!cs?"":x<0?"-":"+",cs/100,cs%100);
    } else strcpy(d.clock[4],"~");
    // Presentation spans only. They do not commission a shift point or oil policy.
    if (v.rpm.available()) {
        const auto n=static_cast<unsigned long>(v.rpm.value);
        if (n>=1000) snprintf(d.rpm,sizeof d.rpm,"%lu,%03lu",n/1000,n%1000);
        else snprintf(d.rpm,sizeof d.rpm,"%lu",n);
        d.bars=fill(n,8000,24);
    } else strcpy(d.rpm,"~");
    const Value fields[]={v.oil,v.oilTemp,v.coolant,v.intake,v.fuel};
    constexpr int spans[]={100,350,350,200,100};
    for (int i=0;i<5;i++) {
        const auto& f=fields[i]; auto& c=d.card[i];
        c.quality=f.quality;
        if (!f.available()) continue;
        const double value=i==0 ? f.value/6894.757293 : i==4 ? double(f.value) : f.value*.018+32;
        c.number=int32_t(std::lround(value));
        c.fill=fill(value,spans[i],i==4?130:156);
    }
    d.ready=monitor ? v.lap.available() : v.fix;
    const char* status=monitor ? (v.lap.available()?"LAP ACTIVE":phone?"NO LAP":"NO TIMING") :
                       !v.online?"LINK WAIT":!v.fix?"NO GPS FIX":"GPS FIX";
    strcpy(d.state,status);
    const char* bus=v.usb?"USB SIM":"RS485";
    if (monitor) snprintf(d.left,sizeof d.left,"BLE / %s",phaseName(v.phone));
    else snprintf(d.left,sizeof d.left,"%s / %s%s",bus,v.online?"LIVE":"WAIT",v.loss?" / LOG LOSS":"");
    if (!monitor && !v.loss) strcat(d.left,v.advisory?" / ADV ON":" / ADV OFF");
    const char* timing=!phone ? (monitor?"LAPS UNAVAILABLE":phaseName(v.phone)) : v.rejected?"CHANNEL REJECTED":
                       v.lap.available()?"LAP ACTIVE":"WAITING FOR LAP";
    if (wired) timing=v.notice?v.notice:!v.fix?"WAITING FOR FIX":!v.line?"NO LINE / TAP TO MARK":
                       v.lap.available()?"TIMING / HOLD TWO TO CLEAR":"ARMED / HOLD TWO TO CLEAR";
    snprintf(d.right,sizeof d.right,"%s",v.demo?"DEMO DATA":timing);
    return d;
}
} // namespace pace
