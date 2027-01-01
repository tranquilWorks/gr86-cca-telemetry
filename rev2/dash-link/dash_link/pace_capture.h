#pragma once
#include <cstdint>
#include <cstring>
#include <cstdio>

namespace pace {
// The controls task is the sole writer of the RGB driver framebuffer. Reuse
// idle startup scratch, never freeze telemetry during a USB screenshot.
struct Capture {
    static constexpr unsigned width=800, height=480;
    const uint16_t* lcd=nullptr;
    uint16_t* copy=nullptr;
    unsigned rows=0, id=0;
    bool busy() const { return lcd && rows<height; }
    void start(const uint16_t* source,uint16_t* target) {
        lcd=source; copy=target; rows=0; ++id;
    }
    void step() {
        if (!busy()) return;
        constexpr unsigned block=6;
        static_assert(height%block==0);
        const unsigned index=rows*width;
        memcpy(copy+index,lcd+index,block*width*sizeof(uint16_t));
        rows+=block;
    }
    // Re-read already captured portions of any changed rectangle directly
    // from the driver. Once rows reaches 480 the snapshot is immutable.
    void changed(unsigned x,unsigned y,unsigned endX,unsigned endY) {
        if (!busy()) return;
        for (;y<rows && y<endY;++y) {
            const unsigned index=y*width+x;
            memcpy(copy+index,lcd+index,(endX-x)*sizeof(uint16_t));
        }
    }
    bool packet(unsigned y,unsigned x,char (&out)[900]) const {
        if (!lcd || busy() || y>=height || x>=width) return false;
        const auto* row=copy+y*width;
        unsigned used=snprintf(out,sizeof out,"PX %u %u %u ",id,y,x);
        uint32_t hash=2166136261u;
        constexpr char hex[]="0123456789ABCDEF";
        while (x<width && used+20<sizeof out) {
            const uint16_t v=row[x];
            unsigned count=0;
            while (x<width && row[x]==v) {
                hash=(hash^v)*16777619u;
                ++x; ++count;
            }
            for (int shift=12;shift>=0;shift-=4) out[used++]=hex[(count>>shift)&15];
            for (int shift=12;shift>=0;shift-=4) out[used++]=hex[(v>>shift)&15];
        }
        snprintf(out+used,sizeof out-used," %08lX",(unsigned long)hash);
        return true;
    }
};
} // namespace pace
