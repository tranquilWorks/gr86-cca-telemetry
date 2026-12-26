// Alternative X-fed OD at SS/TRK. µs, µF, volts, ohms, amperes.
// This observer reads a state coupled to C138. It never drives UV_RELEASE.
struct SoftInput {
    int parallel=0;
    double cap=.022,output=1.23,rss=2000.,rs=1e6,cs=.000025,
           bias=0.,source=0.,offSource=0.,timerDown=20.,timerUp=35.,
           high=.439,low=.352,lowTime=0.,highTime=0.,clamp=.0,
           missing=0.,supplyLag=1.8,stay=0.;
    double pin=0.,riseVolts=0.,startPower=-1.,reached=-1.,ready=-1.,firstOff=-1.,
           ssMin=99.,pinMin=99.,preSS=-1.,prePin=-1.,ssAtX=-1.,
           reachedMax=-1.,postOff=-1.,afterOn=-1.,longest=0.,lowOn=-1.,
           tripped=-1.,recover=-1.,iCharge=0.,iOff=0.,burstMax=0.,offAge=0.,
           absPin=0.,ssRef=0.,surface=0.,minSweep=0.,peakSweep=0.,
           maxTransfer=0.,er=0.,pinErr=0.,maxTail=0.,lastLow=0.,rising=0.,edgeMax=0.;
    int hits=0,discharges=0;
    bool sink=true,conducted=false,prior=false;
    void load(ifstream& f){
        if(!(f>>parallel>>cap>>output>>rss>>rs>>cs>>bias>>source>>offSource>>timerDown>>timerUp
                 >>high>>low>>clamp>>missing>>supplyLag>>surface))
            throw runtime_error("SS parameters");
    }
    // The ordinary reference clamp and the full off-discharge FET remain
    // independent of one another. Compare 1% feedback high/low in the original
    // deck. Update throughout a cycle containing overdrive-transient samples.
    void step(double h,double at,bool enabled,double &ss,double x,bool live,bool awake) {
        if(enabled){
            if(startPower<0.)startPower=at;
            if(live&&firstOff>=0.&&afterOn<0.)afterOn=at;
            offAge=0.;
        } else {
            if(live&&firstOff<0.)firstOff=at;
            offAge+=h;
            if(prior&&live)discharges++;
        }
        prior=enabled;
        bool clamped=clamp<1.&&x<supplyLag;
        double probe=clamped?.2:0.;
        double g=1./rs,gp=cs/h+probe,gd=(!enabled&&offAge<=missing)?1./rss:0.;
        double i=(enabled?source:offSource)-surface;
        double q=cs*pin/h+probe*clamp-bias;
        double a=cap/h+gd+g*gp/(gp+g),b=cap*ss/h+i+g*q/(gp+g);
        double v=min(output,max(0.,b/a)),w=(q+g*v)/(gp+g);
        double pull=(v-w)*g;
        if(startPower>=0.&&ready<0.&&ss<1.013){
            peakSweep=max(peakSweep,(v-ss)/h);minSweep=min(minSweep,(v-ss)/h);
        }
        if(v>0.&&v<output)er=max(er,abs(cap*(v-ss)/h+gd*v+pull-i));
        pinErr=max(pinErr,abs(cs*(w-pin)/h+bias+probe*(w-clamp)-pull));
        if(clamped)iOff=max(iOff,pull);
        iCharge=max(iCharge,pull); maxTransfer=min(maxTransfer,pull);
        ss=v;pin=w;
        absPin=max(absPin,abs(w));burstMax=max(burstMax,ss);
        if(x>=1.80&&ssAtX<0.){ssAtX=v;reached=at;}
        if(v>=1.013&&ready<0.)ready=at;
        if(v>=1.20&&reachedMax<0.)reachedMax=at;
        if(live){
            if(firstOff<0.){preSS=v;prePin=w;}
            if(firstOff>=0.&&x>=1.8&&postOff<0.){
                ssMin=min(ssMin,ss);pinMin=min(pinMin,pin);
            }
            if(firstOff>=0.&&!awake&&postOff<0.)postOff=at;
        }
        lowTime=awake&&pin<=low?lowTime+h:0.;
        highTime=awake&&pin>=high?highTime+h:0.;
        if(live&&lowTime>0.&&lowOn<0.)lowOn=at;
        if(live&&firstOff>=0.)longest=max(longest,lowTime);
        if(!sink&&(lowTime>=timerDown||!awake)){
            sink=true;
            if(live&&awake){
                hits++;
                if(tripped<0.)tripped=at;
            }
        }
        if(sink&&highTime>=timerUp){
            sink=false;
            if(live&&tripped>=0.&&recover<0.)recover=at;
        }
        if(live)maxTail=max(maxTail,offAge);
    }
    void report(const string& dir)const{
        ofstream f(dir+"/soft.csv");
        f<<"soft_start,soft_X,soft_at_X,soft_1013,soft_1200,soft_off,soft_back,soft_pre,soft_pin_pre,"
           "soft_min,soft_peak,soft_pin_min,soft_pin_peak,soft_slope,soft_droop,soft_low,soft_detect,"
           "soft_clear,soft_wide,soft_drive_off,soft_N,soft_sink_N,soft_clamp_A,soft_pos_A,soft_neg_A,"
           "soft_KCL,soft_pin_KCL,fet_window_us\n";
        f<<setprecision(15)<<startPower<<','<<reached<<','<<ssAtX<<','<<ready<<','<<reachedMax<<','
         <<firstOff<<','<<afterOn<<','<<preSS<<','<<prePin<<','<<ssMin<<','<<burstMax<<','<<pinMin<<','
         <<absPin<<','<<peakSweep<<','<<minSweep<<','<<lowOn<<','<<tripped<<','<<recover<<','
         <<longest<<','<<postOff<<','<<discharges<<','<<hits<<','<<iOff<<','<<iCharge<<','<<maxTransfer
         <<','<<er<<','<<pinErr<<','<<maxTail<<'\n';
        if(!f)throw runtime_error("SS capture");
    }
};

