#include "pace.h"
#include <cstdio>
#include <algorithm>
#include <cmath>

namespace pace {
namespace {
struct Glyph { uint16_t index; int8_t advance,x,y; uint8_t w,h; };
struct Face { const uint8_t* data; const Glyph* glyphs; };
#include "pace_fonts.inc"
using Color=uint32_t;
constexpr Color ink=0x081114, paper=0xedf3ef, muted=0xa8b5b0, signal=0xe6ad4b, soft=0xffd486,
                oxide=0xe17555, moss=0x79bea9, rule=0x29393b, alert=0xff503d;
constexpr uint16_t rgb(Color c) {return uint16_t(((c>>8)&0xf800)|((c>>5)&0x7e0)|((c>>3)&31));}
uint16_t mix(Color a,Color b,unsigned level) {
    const auto rb=((a&0xff00ff)*(15-level)+(b&0xff00ff)*level);
    const auto g=((a&0xff00)*(15-level)+(b&0xff00)*level);
    return rgb((((rb>>16)/15)<<16)|((g/15)&0xff00)|((rb&65535)/15));
}
struct Style {const char* name;Color accent,bg,edge,track;};
constexpr Style styles[]={
    {"OIL PRESS",signal,0x252219,0x594729,0x463b26},
    {"OIL TEMP",oxide,0x281e1b,0x623d32,0x49332c},
    {"COOLANT",0x91bdb7,0x14292c,0x3b5d60,0x304548},
    {"INTAKE",moss,0x152a22,0x38604d,0x30463b}};
enum Align { left,center,right };
struct Tile {
    uint16_t* p;
    Submit send;
    unsigned& clipped;
    int x,y,w,h;
    void begin(int a,int b,int width,int height) {
        x=a; y=b; w=width; h=height;
        std::fill_n(p,w*h,rgb(ink));
    }
    bool end() { return send(x,y,x+w,y+h,p); }
    void rect(int a,int b,int width,int height,Color c,int radius=0) {
        if (width<=0 || height<=0) return;
        if (a<x || b<y || a+width>x+w || b+height>y+h) { ++clipped; return; }
        radius=std::min(radius,width/2);
        for (int i=0;i<height;i++) {
            int pad=0;
            if (radius) {
                const int t=radius-std::min(i,height-1-i);
                if (t>0) pad=radius-int(std::sqrt(float(radius*radius-t*(t-1)))+.5f);
            }
            std::fill_n(p+(b-y+i)*w+(a-x)+pad,width-2*pad,rgb(c));
        }
    }
    // Coordinates are fixed screen boxes, with proportional labels and tabular digits.
    // Fit exceptionally long values into their own box, never into adjacent units.
    int text(int a,int base,int width,const Face& f,const char* s,Color c,Align align=left,Color bg=ink) {
        int advance=0;
        for (auto q=s;*q;q++) advance+=f.glyphs[*q-32].advance;
        int scale=advance>width ? (width*256/advance) : 256;
        int span=(advance*scale)>>8;
        int origin=a+(align==center?(width-span)/2:align==right?width-span:0);
        uint16_t palette[16];
        for (int i=0;i<16;i++) palette[i]=mix(bg,c,i);
        int cursor=0;
        for (;*s;s++) {
            const auto& g=f.glyphs[*s-32];
            int dx=origin+((cursor+g.x)*scale>>8), dy=base+(g.y*scale>>8);
            int gw=(g.w*scale+255)>>8, gh=(g.h*scale+255)>>8;
            for (int r=0;r<gh;r++) {
                const int row=dy+r-y;
                const int src=(scale==256?r:r*256/scale)*g.w;
                for (int j=0;j<gw;j++) {
                    const int index=src+(scale==256?j:j*256/scale);
                    const uint8_t byte=f.data[g.index+index/2];
                    const int alpha=(index&1)?(byte&15):(byte>>4);
                    if (!alpha) continue;
                    int col=dx+j-x;
                    if (col<0 || row<0 || col>=w || row>=h) { ++clipped; continue; }
                    p[row*w+col]=palette[alpha];
                }
            }
            cursor+=g.advance;
        }
        return origin+span;
    }
};
bool same(const Card& a,const Card& b) {
    return a.number==b.number && a.quality==b.quality && a.fill==b.fill;
}
bool visible(const Card& c) {return c.quality==Quality::ok || c.quality==Quality::low;}
void vital(Tile& t,int i,const Card& c) {
    const int x=22+i*192;
    const auto& s=styles[i];
    const bool warning=c.quality==Quality::low || c.quality==Quality::fault || c.quality==Quality::uncalibrated;
    const int border=warning?3:1;
    t.begin(x,303,180,122);
    t.rect(x,303,180,122,warning?alert:s.edge,7);
    t.rect(x+border,303+border,180-2*border,122-2*border,s.bg,7-border);
    const char* name=c.quality==Quality::low?"LOW OIL PRESS":c.quality==Quality::fault?"SENSOR FAULT":
                     c.quality==Quality::uncalibrated?"UNCALIBRATED":s.name;
    t.text(x+12,325,156,label,name,warning?paper:s.accent,left,s.bg);
    char value[18]="~";
    if (visible(c)) snprintf(value,sizeof value,"%ld",long(c.number));
    int end=t.text(x+12,377,119,gauge,value,visible(c)?paper:muted,left,s.bg);
    t.text(end+4,389,33,label,i?"@F":"psi",muted,left,s.bg);
    if (c.quality==Quality::stale) t.text(x+91,363,76,small,"STALE",muted,right,s.bg);
    t.rect(x+12,405,156,10,s.track,5);
    t.rect(x+12,405,c.fill,10,s.accent,5);
}
} // namespace

void Renderer::draw(const Display& d,uint16_t* scratch,Submit submit) {
    Tile t{scratch,submit,clipped,0,0,0,0};
    const bool first=!initialized;
    bool ok=true;
    auto finish=[&] { if (!t.end()) { ++failures; ok=false; } };
    if (first) {
        t.begin(0,0,800,480);
        for (int y:{46,88,293,435}) t.rect(22,y,756,1,rule);
        t.text(25,149,204,label,"CURRENT",muted);
        t.text(25,225,204,label,"LAST",muted);
        t.text(580,149,196,label,"BEST",muted,right);
        t.text(580,225,196,label,"FUEL",moss,right);
        finish();
    }
    for (int i=0;i<4;i++) {
        if (first || !same(d.card[i],last.card[i])) { vital(t,i,d.card[i]); finish(); }
    }
    if (first || d.mode!=last.mode || d.ready!=last.ready || strcmp(d.state,last.state)) {
        if (first || d.mode!=last.mode) t.begin(12,5,776,38); else t.begin(524,10,129,26);
        if (first || d.mode!=last.mode) {
        for (int i=0;i<3;i++) for (int j=0;j<10+i*8;j++)
            t.rect(22+i*10+j/5,34-j,7,1,i==2?signal:paper);
        t.text(62,29,200,title,"CCA / PACE",paper);

        t.rect(659,10,120,30,rule,5); t.rect(660,11,118,28,ink,4);
        t.text(663,27,112,small,d.mode==Mode::wired?"RS485":d.mode==Mode::hybrid?"HYBRID":"BLE / MONITOR",paper,center);
        }
        t.rect(532,21,9,9,d.ready?moss:signal,4);
        t.text(551,28,100,small,d.state,muted);
        finish();
    }
    if (first || strcmp(d.rpm,last.rpm) || d.bars!=last.bars) {
        t.begin(18,49,762,33);
        t.text(22,68,50,label,"RPM",muted); t.text(79,70,97,revs,d.rpm,paper);
        for (unsigned i=0;i<24;i++) {
            Color color=i<d.bars ? (i<17?moss:i<22?soft:oxide) : (i<22?rule:0x482e2a);
            t.rect(182+i*595/24,58,23,20,color,1);
        }
        finish();
    }
    if (first || strcmp(d.clock[0],last.clock[0])) {
        t.begin(22,92,212,35); t.text(25,114,205,title,d.clock[0],muted); finish();
    }
    for (int i=1;i<=3;i++) if (first || strcmp(d.clock[i],last.clock[i])) {
        int y=i==2?264:188;
        t.begin(i==3?574:22,y-36,204,46);
        t.text(i==3?578:25,y,198,timeFace,d.clock[i],paper,i==3?right:left);
        finish();
    }
    if (first || d.mode!=last.mode || strcmp(d.clock[4],last.clock[4])) {
        bool wired=d.mode==Mode::wired;
        if (first || d.mode!=last.mode) {
            t.begin(238,91,334,27);
            t.text(248,113,324,title,wired?"LAST VS PRIOR BEST":"DELTA TO REF",muted,center);
            finish();
        }
        t.begin(238,118,334,102);
        Color c=d.sign<0?moss:d.sign>0?oxide:muted;
        t.text(248,204,324,large,d.clock[4],c,center);
        finish();
        t.begin(238,225,334,36);
        const char* caption=d.clock[4][0]=='~'?"NO COMPARISON":!d.sign?"EVEN":
                            wired?(d.sign<0?"SECONDS FASTER":"SECONDS SLOWER"):
                                  (d.sign<0?"SECONDS AHEAD":"SECONDS BEHIND");
        t.text(248,250,324,label,caption,c,center);
        finish();
    }
    if (first || !same(d.card[4],last.card[4])) {
        t.begin(580,228,200,62);
        char fuel[18]="~";
        if (visible(d.card[4])) snprintf(fuel,sizeof fuel,"%ld%%",long(d.card[4].number));
        t.text(590,262,186,fuelFace,fuel,paper,right);
        t.rect(647,276,130,10,rule,5); t.rect(647,276,d.card[4].fill,10,moss,5);
        finish();
    }
    if (first || strcmp(d.left,last.left) || strcmp(d.right,last.right)) {
        t.begin(16,439,768,32);
        t.text(23,462,345,small,d.left,muted);
        t.text(375,462,402,small,d.right,muted,right);
        finish();
    }
    last=d;
    initialized=ok; // resubmit on an LCD error
}
} // namespace pace
