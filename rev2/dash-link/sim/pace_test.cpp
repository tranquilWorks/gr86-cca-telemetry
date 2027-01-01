#include "pace.h"
#include "pace_capture.h"
#include "pace_clock.h"
#include "routes.h"
#include <cassert>
#include <cstdio>
#include <string>
using namespace pace;
namespace {
uint16_t buffer[800*480],screen[800*480],saved[800*480];
Renderer renderer;
unsigned calls=0;
bool submit(int x,int y,int right,int bottom,const uint16_t* data) {
    assert(x>=0 && y>=0 && right<=800 && bottom<=480 && right>x && bottom>y);
    if (right-x<800 || bottom-y<480) assert(unsigned((right-x)*(bottom-y))<=tilePixels);
    for (;y<bottom;y++,data+=right-x) memcpy(screen+y*800+x,data,(right-x)*2);
    ++calls;
    return true;
}
Value n(int64_t x) { return {x,Source::fixture,Quality::ok}; }
void capture(const char* name,const View& v) {
    Display d=format(v);
    renderer.draw(d,buffer,submit);
    assert(!renderer.clipped && !renderer.failures);
    unsigned before=calls;
    renderer.draw(d,buffer,submit);
    assert(calls==before);
    memcpy(saved,screen,sizeof screen);
    Renderer cold;
    cold.draw(d,buffer,submit);
    assert(!memcmp(saved,screen,sizeof screen)); // no retained digit, bar or warning
    std::string path=std::string(name)+".rgb565";
    auto* f=fopen(path.c_str(),"wb");
    assert(f && fwrite(screen,sizeof screen,1,f)==1);
    fclose(f);
}
}
void clockTest() {
    for (Mode mode:{Mode::monitor,Mode::hybrid,Mode::wired}) {
        CurrentClock clock;
        View v; v.mode=mode;
        v.current=n(1000); v.lap=n(1); v.delta=n(-375); v.previous=n(32400);
        const uint64_t epoch=uint64_t(UINT32_MAX)-60;
        unsigned changes=0;
        int64_t prior=1000;
        for (unsigned t=0;t<4800;t+=25) {
            if (t && !(t%150)) v.current.value+=150;
            v.oil=t==600?Value{}:n(123456);
            v.rpm=n(2000+t);
            auto out=clock.present(v,epoch+t);
            assert(out.current.value>=prior && out.current.value<=v.current.value);
            assert(v.current.value-out.current.value<=(mode==Mode::wired ? 200 : 360));
            assert(out.delta.value==-375 && out.previous.value==32400);
            assert(out.oil.available()==(t!=600) && out.rpm.value==2000+t);
            changes+=out.current.value!=prior;
            prior=out.current.value;
        }
        assert(changes>175);
        for (unsigned t=4800;t<6000;t+=25)
            assert(clock.present(v,epoch+t).current.value<=v.current.value);
        assert(clock.shown==v.current.value);
        v.current=n(6000); assert(clock.present(v,epoch+6000).current.value==6000);
        v.current=n(6200); assert(clock.present(v,epoch+6025).current.value<6200);
        v.current=n(0); v.lap=n(2);
        assert(clock.present(v,epoch+6050).current.value==0);
        v.current=n(200); ++v.session;
        assert(clock.present(v,epoch+6075).current.value==200);
        v.current=n(150); assert(clock.present(v,epoch+6100).current.value==150);
        v.lap={}; v.current={};
        assert(!clock.present(v,epoch+6125).current.available() && !clock.active);
        v.lap=n(2); v.current=n(250);
        assert(clock.present(v,epoch+6150).current.value==250);
        v.current.quality=Quality::stale;
        assert(!clock.present(v,epoch+6175).current.available() && !clock.active);
    }
    puts("PASS current clock cadence, source bounds, pauses, expiry, correction, reconnect and lap reset");
}
int main() {
    clockTest();
    View demo;
    demo.mode=Mode::hybrid;
    demo.demo=demo.online=demo.fix=true;
    demo.phone=phone_monitor::Phase::active;
    demo.rpm=n(6240); demo.oil=n(399896); demo.oilTemp=n(10667);
    demo.coolant=n(8889); demo.intake=n(3167); demo.fuel=n(62);
    demo.lap=n(4); demo.current=n(84680); demo.previous=n(102890); demo.best=n(102310);
    demo.delta=n(-380);
    capture("demo",demo);
    auto d=format(demo);
    assert(!strcmp(d.rpm,"6,240") && !strcmp(d.clock[1],"1:24.68") && !strcmp(d.clock[4],"-0.38"));
    assert(d.card[0].number==58 && d.card[1].number==224 && d.card[2].number==192 && d.card[3].number==89);
    demo.intake={}; demo.fuel={}; demo.demo=false; demo.usb=true;
    demo.delta=n(721); capture("hybrid",demo);
    demo.delta=n(0); capture("even",demo);
    demo.delta={}; demo.oil=n(0); capture("zero",demo);
    assert(format(demo).card[0].quality==Quality::ok && !format(demo).card[0].fill);
    demo.oil.quality=Quality::fault; capture("fault",demo);
    demo.oil=n(12*6895); demo.oil.quality=Quality::low; demo.advisory=true;
    capture("advisory",demo);
    demo.oil.quality=demo.oilTemp.quality=demo.coolant.quality=Quality::stale;
    demo.rpm={}; demo.online=demo.fix=false;
    capture("stale",demo);
    assert(!format(demo).card[0].fill);
    demo.mode=Mode::wired; demo.online=true; demo.current={}; demo.lap={}; demo.delta=n(-432);
    capture("no-fix",demo);
    demo.lap=n(2147483647); demo.current=n(4294967295U); demo.previous=n(59999);
    demo.best=n(2147483647); demo.rpm=n(16383); demo.delta=n(-2147483647);
    demo.oil=n(1040000); demo.oilTemp=n(-4000); demo.coolant=n(60000);
    capture("extremes",demo); d=format(demo);
    assert(d.bars==24 && d.card[0].fill==156 && d.card[0].number==151 && !d.card[1].fill);
    assert(d.card[2].number==1112 && d.card[2].fill==156 && !strcmp(d.clock[2],"1:00.00"));
    assert(!strcmp(d.clock[1],"71582:47.30") && !strcmp(d.clock[4],"-2147483.65"));
    phone_monitor::Snapshot phone;
    phone.phase=phone_monitor::Phase::active; phone.enabled=255;
    int i=0;
    for (int value:{4,84680,-380,102890,102310,2682,3999,6240})
        phone.field[i++]={value,100,true};
    auto m=phoneView(phone,2599,Mode::monitor);
    capture("monitor",m);
    assert(m.oil.value==399900 && !m.oilTemp.available() && !m.fix && m.oil.ageUs==2499000);
    assert(!phoneView(phone,2600,Mode::monitor).oil.available());
    phone.enabled&=~64; assert(!phoneView(phone,200,Mode::monitor).oil.available());
    dashlink::Route r;
    r.wire.known=r.wire.joined=true; r.lastBatch=1;
    r.wire.data[2]={0,100,0,REV1_VALID};
    r.wire.data[3]={10000,100,0,REV1_VALID};
    r.wire.data[4]={8500,100,0,REV1_VALID};
    r.wire.data[1]={1786,100,0,REV1_VALID};
    auto bus=[&](unsigned now){return busView(r,phone,now,Mode::hybrid,true,nullptr);};
    assert(bus(200).rpm.value==1786 && bus(200).oil.available() && !bus(201).rpm.available());
    assert(bus(206).oil.available() && !bus(207).oil.available());
    assert(bus(600).oilTemp.available() && !bus(601).coolant.available());
    r.wire.pressureAge=101000;
    assert(!bus(106).oil.available() && bus(105).oil.available());
    r.wire.suppressPressure(); assert(!bus(100).oil.available());
    r.wire.pressureBlocked=false; r.wire.pressureAge=0;
    r.wire.data[2].value=291645;
    auto w=busView(r,phone,100,Mode::wired,true,nullptr);
    assert(!w.lap.available() && !w.delta.available());
    w.fix=w.line=true; w.lap=n(3); w.current=n(12430); w.best=n(30000); w.previous=n(30100); w.delta=n(100);
    capture("wired",w);
    Capture snap;
    char text[900];
    snap.start(screen,buffer);
    assert(!snap.packet(0,0,text));
    for (int j=0;j<40;j++) snap.step();
    screen[0]=123; screen[239*800+1]=456;
    screen[240*800]=789;
    snap.changed(0,0,2,241);
    while (snap.busy()) snap.step();
    assert(!memcmp(buffer,screen,sizeof screen));
    memset(screen,0,sizeof screen); snap.changed(0,0,800,480);
    assert(buffer[0]==123 && buffer[239*800+1]==456 && buffer[240*800]==789);
    assert(snap.packet(0,0,text) && !strncmp(text,"PX 1 0 0 0001007B",17));
    assert(snap.packet(479,799,text) && !snap.packet(0,800,text) && !snap.packet(480,0,text));
    for (int x=0;x<800;x++) buffer[x]=x;
    assert(snap.packet(0,0,text) && strlen(text)<900);
    puts("PASS USB screenshot bounds, mid-copy redraws and immutable readback");
    puts("PASS Pace routes, clocks, expiries, zero, units, extremes, clamping, redraw parity and pixel bounds");
}
