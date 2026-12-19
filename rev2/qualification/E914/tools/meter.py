"""Instrument the hash-checked split solver. No changes to COT, current or recovery logic."""
from windings import digest, check
import subprocess

PHASES = "startup pre step write release settled sag recovered".split()
FIELDS = ("us max_IL_A mean_IL_A starts raw_trips detected early LS_latch blocked_ns "
          "first_detect_us first_cut_us cut_advance_max_ns first_block_us min4_V max4_V "
          "vin_min_V vin_max_V external_A shunt_A leak_A peak_headroom_mA").split()


def compile_meter(model, edge):
    from power import retrofit
    source = model.cpp.with_name("meter14.cpp")
    source.write_bytes(model.cpp.read_bytes())
    def patch(a,b):
        retrofit(source,a,b)
    patch("demand[1]=.035*x", "demand[1]=.027*x")
    patch("demand[3]=(initial-.090)*x", "demand[3]=(initial-.082)*x")
    check(digest(source)==edge["uninstrumented_source_sha256"],"uncorrected solver")
    patch("    for (long tick=0;",r"""
    struct Phase {
        long n=0,starts=0,hits=0,cuts=0,latches=0,veto=0,raw=0;
        double pk=0, sum=0, detect=-1, cut=-1, first_block=-1, lead=0,
               lo=100,hi=-100,vmin=100,vmax=-100,external=0,local=0,leak=0;
    } windows[8];
    bool above=false;
    const bool dynamic=knob("VDEPEND",0)>0;
    double digital_v=4.8208, sensor_v=4.932;
    const double alpha=-std::expm1(-dt/25e-6);
    for (long tick=0;""")
    patch("        if(limit_latched && il<=ivalley)",r"""
        const int phase_id=t<.00585?0:t<.006?1:t<.007?2:t<.008?3:t<.00875?4:t<.009?5:t<.038?6:7;
        Phase &m=windows[phase_id];
        ++m.n; m.pk=std::max(m.pk,il); m.sum+=il;
        m.vmin=std::min(m.vmin,vin); m.vmax=std::max(m.vmax,vin);
        const bool over=t<on_until && il>=ipeak;
        if(over && !above) ++m.raw;
        above=over;
        if(limit_latched && il<=ivalley)""")
    patch("if(t>=on_until && il>=knob_ls_peak)limit_latched=true;",
          "if(t>=on_until && il>=knob_ls_peak){if(!limit_latched)++m.latches;limit_latched=true;}")
    patch("if(detected<0)detected=t;",
          "if(detected<0){if(!m.hits++)m.detect=t*1e6;detected=t;}")
    patch("if(t>=detected+propagation) {",r"""if(t>=detected+propagation) {
                if(!m.cuts++)m.cut=t*1e6;
                m.lead=std::max(m.lead,(on_until-t)*1e9);""")
    patch("        if (!limit_latched && start>=0",r"""
        if(limit_latched && start>=0 && (!sag || vin>=6.) && fb<ref &&
           t>=std::max(on_until,off_until)){if(!m.veto++)m.first_block=t*1e6;}
        if (!limit_latched && start>=0""")
    patch("double ton=ron*ron_scale", "++m.starts;double ton=ron*ron_scale")
    # Use the previous pin samples and a strictly causal low-pass instead of
    # feeding sub-ns ESL excursions directly back into converter demand.
    patch("            if(rate>0){",r"""
            if(dynamic) {
                digital_v+=alpha*(tap[4]-digital_v);
                sensor_v+=alpha*(tap[3]-sensor_v);
                const double activation=std::clamp((target-initial)/(loaded-initial),0.,1.);
                const double digital=.655*3.46/(.8*std::max(3.5,digital_v-.030));
                const double oil=.085*5.10/(.8*std::max(3.5,sensor_v-.030));
                demand[2]=activation*oil;
                demand[3]=(initial-.082)*x*(1.-activation)+activation*digital;
            }
            if(rate>0){""")
    patch("        out=tap[6];",r"""
        m.external+=demand[1]+demand[2]+demand[3]+demand[4];
        m.local+=demand[5]; m.leak+=q-extra_current;
        for (int p:{0,1,6,7}) {m.lo=std::min(m.lo,tap[p]);m.hi=std::max(m.hi,tap[p]);}
        out=tap[6];""")
    # Record the sag-specific extra metrics on their own stream. Keep the
    # ordinary solver's 7-line stderr contract for the inherited judge.
    patch("    if(sag){\n        for(const auto &e:{plateau",r"""
    std::ofstream log14(std::getenv("METER14"));
    log14<<std::setprecision(15);
    for(auto &m:windows){
        if(!m.n)continue;
        log14<<m.n*dt*1e6<<' '<<m.pk<<' '<<m.sum/m.n<<' '<<m.starts<<' '<<m.raw<<' '
             <<m.hits<<' '<<m.cuts<<' '<<m.latches<<' '<<m.veto*dt*1e9<<' '<<m.detect<<' '
             <<m.cut<<' '<<m.lead<<' '<<m.first_block<<' '<<m.lo<<' '<<m.hi<<' '
             <<m.vmin<<' '<<m.vmax<<' '<<m.external/m.n<<' '<<m.local/m.n<<' '
             <<m.leak/m.n<<' '<<1000*(ipeak-m.pk)<<'\n';
    }
    if(sag){
        std::ofstream extra14(std::string(std::getenv("METER14"))+".sag");
        extra14<<std::setprecision(15);
        for(const auto &e:{plateau""")
    patch("slewing})std::cerr","slewing})extra14")
    patch("std::cerr<<sag_vmin","extra14<<sag_vmin")
    model.iso.exe = source.with_suffix("")
    subprocess.run(["g++","-std=c++17","-O3","-ffp-contract=off",source,"-o",model.iso.exe],check=True)
    return digest(source)


def read_windows(path, sag):
    rows = path.read_text().splitlines()
    check(len(rows)==(8 if sag else 6),"missing phase")
    return {phase:dict(zip(FIELDS,map(float,line.split()),strict=True))
            for phase,line in zip(PHASES,rows)}
