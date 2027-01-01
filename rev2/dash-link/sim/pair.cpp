#include "Arduino.h"
#include "NimBLEDevice.h"
#include "board_io.h"
#include "route_usb.h"
#include "routes.h"
#include <cassert>
#include <cmath>
#include <string>

// Use the actual sender sketch and the display transport in one simulated clock domain.
#define Serial senderUsb
#define delay(ticks) ((void)0)
#include "bench_cca.ino"
#undef delay
#undef Serial

uint64_t dashlink::nowMs() { return host::clock; }
namespace {
phone_monitor::Lines screen;
using dashlink::Mode;
NimBLEConnInfo phone{12};
auto& logger = NimBLEDevice::logger;
auto& display = NimBLEDevice::server;
int oil = -1, rpm = -1, speed = -1;
unsigned positions = 0, oilPackets = 0;
bool usb = false;
}
pace::View rendered;
void panel::showPace(const pace::View& view,const phone_monitor::Lines& rows) {
    rendered=view;
    memcpy(screen, rows, sizeof(screen));
}

namespace {
void phoneConnect() {
    assert(NimBLEDevice::loggerAdv.name == "GR86 Bench" && NimBLEDevice::loggerAdv.isAdvertising());
    assert(logger.service.id == 0x1ff8 && logger.service.chars.size() == 6);
    logger.connected = true;
    logger.cb->onConnect(&logger,phone);
    auto& chars = logger.service.chars;
    chars.at(2).write(phone,{0});
    chars.at(2).write(phone,{2,0,20,0,0,7,0x10});
    chars.at(2).write(phone,{2,0,40,0,0,0,0x40});
    chars.at(1).subscription(phone,1);
    chars.at(3).subscription(phone,1);
    chars.at(1).receiver = [](const auto& p) {
        assert(p.size() == 12);
        if (p[0] == 0x10 && p[1] == 7) {
            ++oilPackets;
            oil = p[6] ? INT32_MAX : int(std::lround((p[4]*256 + p[5])*6.894757293));
        } else {
            assert(p[0] == 0x40 && p[1] == 0);
            rpm = (p[6] + p[7]*256) & 0x3fff;
        }
    };
    chars.at(3).receiver = [](const auto& p) {
        assert(p.size() == 20 && (p[3]>>6) == 1);
        ++positions;
        speed = int(std::lround((p[14]*256+p[15])/3.6));
    };
}

void writeFields(std::initializer_list<std::pair<uint8_t,int32_t>> values) {
    std::vector<uint8_t> data;
    for (auto [id,value] : values) {
        data.push_back(id);
        for (int shift : {24,16,8,0}) data.push_back(uint8_t(uint32_t(value)>>shift));
    }
    display.service.chars.at(6).write(phone,data);
}

void negotiate(Mode mode) {
    phone_monitor::begin(mode == Mode::hybrid);
    phone_monitor::service();
    auto& cfg = display.service.chars.at(5);
    display.cb->onConnect(&display,phone);
    cfg.subscription(phone,2);
    std::string equation;
    unsigned fields = 0;
    for (int i = 0; i < 40; ++i) {
        phone_monitor::service();
        assert(sim::indications.size() == 1);
        const auto msg = sim::indications.front().data;
        sim::indications.pop_front();
        cfg.status(phone,BLE_HS_EDONE);
        if (msg[0] == 0) continue;
        if (msg[0] == 4) break;
        equation.append(msg.begin()+3,msg.end());
        if (msg[0] == 3) {
            ++fields;
            if (mode == Mode::hybrid) assert(equation.find("device(lap)") != std::string::npos);
            assert(fields == msg[1]);
            cfg.write(phone,{0,msg[1]});
            equation.clear();
        }
    }
    assert(fields == (mode == Mode::hybrid ? 5 : 8));
    assert(phone_monitor::snapshot().phase == phone_monitor::Phase::active);
}
void deliver() {
    writeFields({{1,4},{2,12345},{3,-287},{4,87432}});
    writeFields({{5,86210},{6,speed},{7,oil},{8,rpm}});
}

void checkUsbBatch() {
    route_io::RouteUsb out;
    out.enabled = true;
    out.report("LINK usb=%u\n",1u);
    struct { uint8_t bytes[2]; size_t length; } frame{{1,0},2};
    bench::send(out,frame);
    out.report("%s",std::string(1050,'x').c_str());  // No partial row.
    out.report("%s\n","DASH ok");
    bench::send(out,frame);
    assert(Serial.written.empty());
    out.drain();
    assert(Serial.written == "BUS 0100\nBUS 0100\nLINK usb=1\nDASH ok\n");
    Serial.written.clear();
    out.drain();
    assert(Serial.written.empty());
    puts("PASS USB replies and diagnostics batched with complete records");
}

void relayFrames() {
    if (host::clock%1000 == 1) {
        command("BENCH ON");
        route_io::command("BENCH ON");
    }
    if (!senderUsb.written.empty()) {
        auto text = senderUsb.written;
        senderUsb.written.clear();
        text.pop_back();
        route_io::command(text.c_str());
    }
    route_io::usbOutput.drain();
    if (!Serial.written.empty()) {
        auto text = Serial.written;
        Serial.written.clear();
        text.pop_back();
        command(text.c_str());
    }
}

void advance(unsigned ms) {
    for (unsigned i=0; i<ms; ++i) {
        ++host::clock;
        if (host::cable) route_io::service();
        loop();
        if (usb) relayFrames();
    }
}
void draw() { route_io::draw(host::clock,true,false); }
void expect(unsigned row, const std::string& part) {
    if (std::string(screen[row]).find(part)==std::string::npos) {
        std::cerr << host::clock << " expected " << part << " in row " << row << '\n';
        for (auto& text : screen) std::cerr << text << '\n';
        std::abort();
    }
}

void radio(Mode mode) {
    phoneConnect();
    negotiate(mode);
    advance(1500);
    assert(oilPackets >= 70 && positions >= 14 && speed == 2682 && rpm == 1786 && oil == 2916);
    const auto source = bench::radioStatus(uint64_t(host::clock)*1000);
    assert(source.link && source.gps && source.can && source.filtered && source.sessions);
    assert(source.oilAllowed && source.rpmAllowed && source.rpm==1786 && source.psi10==423 && source.sent);
    deliver();
    assert(phone_monitor::snapshot().session && phone_monitor::snapshot().writes==2);
    if (mode == Mode::monitor) {
        phone_monitor::format(phone_monitor::snapshot(),host::clock,screen);
        const auto m=pace::phoneView(phone_monitor::snapshot(),host::clock,mode);
        assert(m.delta.value==-287 && m.oil.value==291600 && m.rpm.value==1786 && !m.coolant.available());
        expect(0,"RACECHRONO / MONITOR");
        expect(1,"LAP 4   0:12.345"); expect(4,"-0.287");
        expect(5,"MPH 60.0   OIL PSI 42.3"); expect(6,"1786");
        advance(3800); deliver();
        phone_monitor::format(phone_monitor::snapshot(),host::clock,screen);
        expect(5,"OIL PSI 57.0"); expect(6,"3420");
        assert(!Serial1.started);
        puts("PASS BLE: bench sketch -> E9.20 GATT -> phone fixture -> Monitor, two engine stages");
        return;
    }
    if (!usb) assert(host::replies >= 12 && !wired::unexpectedReplies && !wired::displayRx.errors());
    // Deliberately send inconsistent phone readings. Hybrid may only use wired sensors.
    writeFields({{6,0},{7,0},{8,1}});
    draw(); expect(0,usb ? "HYBRID USB SIM OK" : "HYBRID 485 OK"); expect(1,"LAP 4"); expect(4,"-0.287");
    expect(5,"MPH 60.0   OIL PSI 42.3"); expect(6,"1786");
    const auto d=pace::format(rendered);
    assert(rendered.rpm.value==1786 && rendered.delta.value==-287 && rendered.usb==usb);
    assert(d.card[0].number==42 && d.card[1].number==212 && d.card[2].number==185);
    command("WIRE OFF"); advance(700); deliver(); draw();
    assert(!rendered.oil.available() && !rendered.coolant.available() && rendered.lap.available());
    expect(5,"MPH --   OIL PSI --"); expect(6,"RPM       --"); expect(1,"LAP 4");
    command("WIRE ON"); advance(500);
    display.disconnect(phone.handle); draw();
    assert(!rendered.lap.available() && rendered.oil.available());
    expect(1,"LAP --"); expect(5,"OIL PSI 42.3");
    command("OIL FAULT"); advance(200); draw();
    assert(rendered.oil.quality==pace::Quality::fault && !pace::format(rendered).card[0].fill);
    expect(5,"OIL PSI --"); expect(6,"OIL FAULT");
    command("OIL OK"); advance(300); draw(); expect(5,"OIL PSI 42.3");
    puts(usb ? "PASS USB hybrid: wired protocol and BLE laps through independent links" :
               "PASS HYBRID: 5 BLE lap fields + granted 485 telemetry, independent loss, pressure fault and recovery");
}

void autonomous(bool restore) {
    advance(1800); draw();
    expect(0,usb ? "USB SIM" : "485");
    expect(5,"MPH 60.0   OIL PSI 42.3"); expect(6,"1786");
    if (restore) {
        expect(0,"ARMED"); expect(1,"LAP --"); expect(2,"LAST      --");
        advance(30200); draw(); expect(1,"LAP 1"); expect(2,"LAST      --");
        route_io::clear(); draw(); expect(0,"NO LINE");
        puts("PASS saved gate after power cycle, first crossing starts a new lap, clear");
        return;
    }
    expect(0,"NO LINE");
    if (usb) route_io::command("BENCH MARK");
    else {
        route_io::command("BENCH MARK");  // A delayed relay command must never affect the car.
        draw(); expect(0,"NO LINE");
        route_io::mark(false);
    }
    draw(); expect(0,"TIMING"); expect(1,"LAP 1");
    advance(30100); draw();
    expect(2,"0:30.000"); expect(3,"0:30.000"); expect(1,"LAP 2");
    advance(30000); draw();
    expect(2,"0:30.000"); expect(4,"LAST-BEST +0.000"); expect(1,"LAP 3");
    assert(rendered.delta.available() && rendered.delta.value==0 && rendered.previous.value==30000);
    if (usb) {
        route_io::command("BUS 0100");
        draw(); expect(1,"LAP --"); expect(5,"OIL PSI --");
        advance(300); draw(); expect(0,"ARMED"); expect(2,"0:30.000");
        usb = false;
        advance(3100);
        // Even if draw hasn't run since expiry, a late keepalive starts clean.
        route_io::command("BENCH ON");
        draw(); expect(0,"USB SIM / WAITING"); expect(2,"LAST      --");
        advance(3100); draw(); expect(0,"485"); expect(5,"OIL PSI --");
        puts("PASS USB simulation: paired firmware envelopes, two laps, timeout restores physical UART");
        return;
    }
    assert(!logger.connected && !NimBLEDevice::advertising.onAir && host::replies > 600);
    command("GPS LOST"); advance(400); draw(); expect(0,"NO FIX"); expect(1,"LAP --");
    command("GPS OK"); advance(1200); draw(); expect(0,"ARMED");
    host::corrupt = true;
    advance(500);
    assert(!wired::unexpectedReplies && !wired::displayRx.errors());
    std::printf("PASS WIRED: 2 x 30.000 s, GPS interruption, %u frames, %u granted replies, no phone\n",
                host::packets,host::replies);
}

void geometry() {
    using namespace dashlink;
    LapTimer timer;
    assert(!timer.restore(Gate{}));
    assert(timer.restore({0,0,-1000,0}));
    uint64_t us = (1ULL << 32)-500000;
    auto drive = [&](int north, int east, int speedMm = 20000) {
        us += 100000;
        timer.receive({us,north,east,speedMm},us/1000);
    };
    drive(-6000,0);
    drive(-5800,0);
    for (int y=-5600; y<=200; y+=200) drive(y,0);
    assert(timer.lap()==1 && timer.currentMs()==100);
    {
        Route r;
        r.timer = timer;
        uint8_t payload[16]{};
        rev1_put_u16(payload+4,REV1_POLL);
        rev1_put_u16(payload+6,8);
        wired::FrameView poll{};
        poll.type=REV1_COMMAND;
        poll.flags=REV1_FLAG_REQUEST_REPLY;
        poll.payload=payload;
        poll.length=sizeof(payload);
        r.discardLate(poll,us/1000+10);
        assert(r.timer.lap()==1 && r.errors==1 && r.wire.pressureBlocked);
        r.discardLate(poll,us/1000+401);
        assert(!r.timer.lap());
        r.timer=timer;
        uint8_t batch[52]{};
        rev1_put_u16(batch,4);
        const uint16_t ids[]={REV1_CH_LATITUDE,REV1_CH_LONGITUDE,REV1_CH_GPS_SPEED,REV1_CH_GNSS_FIX_QUAL};
        for (unsigned i=0; i<4; ++i) {
            rev1_put_u16(batch+4+i*12,ids[i]);
            batch[6+i*12]=REV1_VALID;
            rev1_put_u32(batch+8+i*12,1);
        }
        wired::FrameView sample{};
        sample.type=REV1_SAMPLE_BATCH;
        sample.timeUs=us+5000;
        sample.payload=batch;
        sample.length=sizeof(batch);
        r.discardLate(sample,us/1000+10);
        assert(r.timer.lap()==1 && !r.timer.fresh(us/1000+401) && !r.lastBatch);
        rev1_put_u32(batch+44,0);
        r.discardLate(sample,us/1000+10);
        assert(!r.timer.lap());
        r.timer=timer;
        poll.type=REV1_SAMPLE_BATCH;
        r.discardLate(poll,us/1000+10);
        assert(!r.timer.lap());
    }
    for (int y=400; y<=6000; y+=200) drive(y,0);
    for (int y=5800; y>=-6000; y-=200) drive(y,0);
    // Reverse crossing is ignored. Offset a parallel return by 22 m.
    for (int x=200; x<=2000; x+=200) drive(-6000,x);
    for (int y=-5800; y<=6000; y+=200) drive(y,2000);
    assert(timer.lap()==1);
    for (int y=5800; y>=-6000; y-=200) drive(y,2000);
    for (int x=1800; x>=0; x-=200) drive(-6000,x);
    for (int y=-5800; y<=-100; y+=200) drive(y,0);
    drive(-50,0);
    drive(150,0);
    assert(timer.lap()==2 && timer.currentMs()==75);
    drive(0,0,0);
    for (int i=0; i<120; ++i) drive(i%2 ? 10 : -10,0,0);
    assert(timer.lap()==2 && !timer.mark(us/1000));
    us += 500000;
    drive(100,0);
    assert(timer.lap()==0 && timer.lastMs()>0);
    timer.receive({us+100000,900000001,0,20000},us/1000+100);
    assert(!timer.fresh(us/1000+100));
    for (int i=1; i<=8; ++i) drive(i*200,0);
    auto saved = timer;
    assert(saved.mark(us/1000));
    drive(1800,0);
    timer.applySavedMark(saved,us/1000);
    assert(timer.lap()==1 && timer.currentMs()==100);
    auto arrival = timer;
    arrival.receive({us+100000,2000,0,20000},us/1000+401);
    assert(!arrival.lap() && arrival.interrupted == timer.interrupted+1);
    assert(!strcmp(arrival.lastLoss,"arrival"));
    auto epoch = timer;
    epoch.receive({us+400001,2000,0,20000},us/1000+100);
    assert(!epoch.lap() && !strcmp(epoch.lastLoss,"epoch"));
    auto boundary = timer;
    boundary.receive({us+400000,2000,0,20000},us/1000+400);
    assert(boundary.lap()==1);
    timer.loseFix();
    timer.applySavedMark(saved,us/1000);
    assert(timer.marked() && !timer.lap());
    puts("PASS directional finite gate, adjacent lane, 25 ms interpolation, stationary jitter, gap, range and clock wrap");
}
}  // namespace
int main(int argc, char** argv) {
    assert(argc == 2);
    const std::string name = argv[1];
    if (name == "geometry") { checkUsbBatch(); geometry(); return 0; }
    const Mode mode = (name == "hybrid" || name == "usb-hybrid") ? Mode::hybrid : name == "ble" ? Mode::monitor : Mode::wired;
    usb = name == "usb" || name == "usb-hybrid";
    host::cable = mode != Mode::monitor && !usb;
    setup();
    if (mode != Mode::monitor) route_io::begin(mode,true);
    if (mode == Mode::wired) autonomous(name=="restore");
    else radio(mode);
}
