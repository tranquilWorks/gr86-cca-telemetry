// Compare a device framebuffer with a clean redraw of the same visible Monitor values.
#include "pace.h"
#include <cstdio>
#include <cstring>
#include <cassert>
#include <cstdlib>
namespace {
uint16_t actual[800*480],expected[800*480],scratch[800*480];
bool submit(int x,int y,int right,int bottom,const uint16_t* p) {
    for (;y<bottom;y++,p+=right-x) memcpy(expected+y*800+x,p,(right-x)*2);
    return true;
}
}
int main(int argc,char** argv) {
    if (argc!=10) {
        puts("pace_compare capture.rgb565 rpm psi fill lap current previous best delta");
        return 2;
    }
    FILE* f=fopen(argv[1],"rb");
    assert(f && fread(actual,sizeof actual,1,f)==1 && fgetc(f)==EOF);
    fclose(f);
    pace::View view;
    view.phone=phone_monitor::Phase::active;
    view.lap={1,pace::Source::phone,pace::Quality::ok};
    if (strcmp(argv[2],"~")) view.rpm={atoi(argv[2]),pace::Source::phone,pace::Quality::ok};
    auto d=pace::format(view);
    if (strcmp(argv[3],"--")) d.card[0]={atoi(argv[3]),pace::Quality::ok,unsigned(atoi(argv[4]))};
    snprintf(d.clock[0],sizeof d.clock[0],"LAP %s",argv[5]);
    for (int i=1;i<5;++i) snprintf(d.clock[i],sizeof d.clock[i],"%s",argv[i+5]);
    d.sign=d.clock[4][0]=='-'?-1:d.clock[4][0]=='+'?1:0;
    pace::Renderer r;
    r.draw(d,scratch,submit);
    assert(!r.failures && !r.clipped);
    int diff=0,left=0,x0=800,y0=480,x1=0,y1=0;
    for (int i=0;i<800*480;i++) {
        if (expected[i]==actual[i]) continue;
        int x=i%800,y=i/800;
        diff++;
        if (x<238) left++;
        if (x<x0) x0=x;
        if (y<y0) y0=y;
        if (x>x1) x1=x;
        if (y>y1) y1=y;
    }
    printf("%s: %d differences in 384000 RGB565 pixels, %d in left 238 columns",argv[1],diff,left);
    if (diff) printf(" bounding box %d %d %d %d",x0,y0,x1,y1);
    puts("");
    return diff!=0;
}
