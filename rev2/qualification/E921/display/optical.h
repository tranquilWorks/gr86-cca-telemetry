// Synthetic draw decisions only. Verify displayed strings after rounding,
// isolate phone data in Hybrid and evaluate every rolling one-second window.
#include <cstring>
#include <string>
#include <array>

struct Count {
 unsigned ring[20]{}, n=0, bins[60]{}, span=0;
 void add(unsigned t) {
    if(n>=19)span=std::max(span,t-(n==19?1000000u:ring[n%20]));
    ring[n++%20]=t;
    ++bins[(t-1000000)/1000000];
 }
 void finish(unsigned& slow,unsigned& fewest) {
    slow=std::max(slow,n>=20?std::max(span,61000000-ring[n%20]):60000000u);
    fewest=std::min(fewest,*std::min_element(bins,bins+60));
 }
};

void optical(unsigned period,unsigned late,unsigned every) {
 using namespace dashlink;
 assert(routeHistory.size()==batches.size());
 struct Pixel {std::string rpm,oil;};
 std::vector<Pixel> pixels;
 unsigned skew=0;
 for(size_t n=0;n<batches.size();n++){
    const auto& snap=routeHistory[n];
    phone_monitor::Snapshot opposite{};
    opposite.field[phone_monitor::rpm]={8100,batches[n]/1000,true};
    opposite.field[phone_monitor::pressure]={0,batches[n]/1000,true};
    phone_monitor::Lines w,h;
    snap.format(Mode::wired,batches[n]/1000,{},false,nullptr,w);
    snap.format(Mode::hybrid,batches[n]/1000,opposite,false,nullptr,h);
    if(std::strcmp(h[5],w[5]) || std::strcmp(h[6],w[6]))++skew;
    const char* psi=std::strstr(w[5],"OIL PSI ");
    assert(psi && !std::strncmp(w[6],"RPM",3));
    pixels.push_back({w[6],psi+8});
    if(batches[n]>=1000000 && (pixels.back().oil=="--" || std::strstr(w[6],"--")))++skew;
 }
 unsigned fewRPM=100,fewOil=100,slowRPM=0,slowOil=0,oldest=0,bad=0,phases=0;
 auto wake=[&](unsigned t){return t+((t/period)%every==0?late:0);};
 for(unsigned phase=0; phase<period;phase+=100){
    ++phases;
    Count rpms, oils;
    unsigned next=1000000+phase;
    if(wake(next-period)>=1000000)next-=period;
    size_t i=0,prior=pixels.size();
    for(unsigned t=next-period;wake(t)<61000000;t+=period){
        const auto now=wake(t);
        while(i+1<batches.size() && batches[i+1]<=now)++i;
        const auto& w=routeHistory[i].wire;
        // The strings were rendered once per frame above. Reuse them only
        // while both channels are still current at this particular draw.
        if(!accepted[i] || !w.joined || !w.valid(REV1_CH_RPM,now/1000) ||
           !w.pressureVisible(now/1000) || !sources[i] || sources[i]>now) {
            ++bad;
            continue;
        }
        if(now>=1000000 && prior<pixels.size() && i!=prior) {
            if(pixels[i].rpm!=pixels[prior].rpm)rpms.add(now);
            if(sources[i]!=sources[prior] && pixels[i].oil!=pixels[prior].oil)oils.add(now);
        }
        if(now>=1000000)oldest=std::max(oldest,unsigned(now-sources[i]+8));
        prior=i;
    }
    rpms.finish(slowRPM,fewRPM);
    oils.finish(slowOil,fewOil);
 }
 printf("\nOPTICAL %u %u %u %u %u %u %u %u\n",phases,fewRPM,fewOil,slowRPM,slowOil,oldest,bad,skew);
}
