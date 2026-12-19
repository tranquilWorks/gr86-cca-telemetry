"""E9.15 passive instrumentation on the E9.14 solver. No change to any state law."""
import subprocess

from windings import check, digest

FIELDS = ("enable_us reset_us last_enable_us first_pg_low_us first_pg_typ_us first_pg_high_us "
          "pg_low_down pg_typ_down pg_high_down pg_typ_up pg_last_up_us pg_last_down_us "
          "guard_from_us poly_peak_A poly_uC ceramic_peak_A ceramic_uC external_peak_A "
          "input_peak_A input_rms_A il_rms_A rise_drawdown_mV raw_drawdown_mV "
          "period_ns off_ns slack_ns min_to_1250_mA").split()


PG_FIELDS = ("pg5_first_us pg5_last_us pg5_down_us pg5_falls pg5_count pg5_min_rise_us pg5_max_rise_us "
             "pg5_low_falls pg5_high_falls input_on_peak_A ramp_at_guard_us").split()


TRACE_FIELDS="drop_us drop_from_V drop_to_V shortest_end_us shortest_at_V shortest_vin_V shortest_fb_V shortest_pg5".split()


def equip(model, deglitch=False, detail=False):
    old = model.iso.exe.with_suffix(".cpp")
    path = old.with_name("meter15.cpp")
    src = old.read_text()

    def add(anchor, code):
        nonlocal src
        check(src.count(anchor) == 1, anchor)
        src = src.replace(anchor, code + "\n" + anchor)

    add("    for (long tick=0;", r"""
    struct Audit {
        double en=-1,down=-1,last_en=-1,guard=-1,cap=0,charge=0,cer=0,qcer=0,ext=0,
            inj=0,in2=0,il2=0,bin=0,prior=0,drop=0,raw=0,rawdrop=0,period=1,off=1,free=1;
        long samples=0;
        double up[3]={-1,-1,-1}, last=-1,fall=-1;
        int falls[3]={},rises=0;
    } audits[8];
    const double rises[3]={1.105,1.140,1.175}, falls[3]={1.055,1.080,1.100};
    bool active_pg[3]={},was_on=false;
    const long bin_width=std::lround(25e-6/dt);
    """)
    add("        Phase &m=windows[phase_id];", r"""
        Audit &a15=audits[phase_id];
        if(start>=0 && !was_on){if(a15.en<0)a15.en=t*1e6; a15.last_en=t*1e6;}
        if(start<0 && was_on && a15.down<0)a15.down=t*1e6;
        was_on=(start>=0);
        for(int k=0;k<3;k++) {
            if(!active_pg[k] && was_on && fb>=rises[k]){
                active_pg[k]=true;
                if(a15.up[k]<0)a15.up[k]=t*1e6;
                if(k==1){a15.rises++;a15.last=t*1e6;}
            }
            if(active_pg[k] && (!was_on || fb<falls[k])){
                active_pg[k]=false;a15.falls[k]++;
                if(k==1)a15.fall=t*1e6;
            }
        }
        a15.il2+=il*il;
    """)
    add("            ++m.starts;double ton=",r"""
            // Assign an interval crossing a boundary to the window of the second start.
            if(pulse_start>=0 && on_until>=pulse_start){
                double gap=t-on_until;
                a15.period=std::min(a15.period,t-pulse_start);
                a15.off=std::min(a15.off,gap);
                a15.free=std::min(a15.free,gap-((on_until-pulse_start)<.3e-6?.25e-6:.05e-6));
            }
    """)
    add("        m.external+=demand[1]",r"""
        a15.inj=std::max(a15.inj,current);
        a15.in2+=current*current;
        a15.cap=std::max(a15.cap,extra_current); a15.charge+=extra_current*dt;
        a15.cer=std::max(a15.cer,amps[0]+amps[1]);a15.qcer+=(amps[0]+amps[1])*dt;
        a15.ext=std::max(a15.ext,demand[1]+demand[2]+demand[3]+demand[4]);
        if(a15.guard<0)a15.guard=t;
        for(int k:{0,1,6,7}) if(tap[k]<4.9005 || tap[k]>5.0995)a15.guard=t+dt;
        // Track raw and complete 25 us-bin mean drawdown until first attainment of 4.9005 V.
        if(phase_id==0 && a15.raw<4.9005){
            a15.raw=std::max(a15.raw,tap[6]);
            a15.rawdrop=std::max(a15.rawdrop,a15.raw-tap[6]);
            a15.bin+=tap[6];
            if(++a15.samples==bin_width){
                double mean=a15.bin/a15.samples;
                a15.drop=std::max(a15.drop,a15.prior-mean);
                a15.prior=std::max(a15.prior,mean);a15.bin=0;a15.samples=0;
            }
        }
    """)
    add("    std::ofstream log14(",r"""
    std::ofstream log15(std::string(std::getenv("METER14"))+".observe");
    log15<<std::setprecision(15);
    for(int j=0;j<8;j++){
        const Audit &a=audits[j];
        const Phase &p=windows[j];
        if(!p.n)continue;
        log15<<a.en<<' '<<a.down<<' '<<a.last_en<<' '<<a.up[0]<<' '<<a.up[1]<<' '<<a.up[2]<<' '
             <<a.falls[0]<<' '<<a.falls[1]<<' '<<a.falls[2]<<' '<<a.rises<<' '<<a.last<<' '<<a.fall<<' '
             <<a.guard*1e6<<' '<<a.cap<<' '<<a.charge*1e6<<' '<<a.cer<<' '<<a.qcer*1e6<<' '<<a.ext<<' '
             <<a.inj<<' '<<std::sqrt(a.in2/p.n)<<' '<<std::sqrt(a.il2/p.n)<<' '<<a.drop*1e3<<' '
             <<a.rawdrop*1e3<<' '<<(a.period==1?-1:a.period*1e9)<<' '<<(a.off==1?-1:a.off*1e9)<<' '
             <<(a.free==1?-1:a.free*1e9)<<' '<<1000*(1.25-p.pk)<<'\n';
    }
    """)
    if deglitch:
        add("    for (long tick=0;",r"""
    struct Delayed {
        double first[3]={-1,-1,-1}, last=-1, fall=-1, ipk=0, reached=-1;
        int losses[3]={},n=0;
    } filtered[8];
    bool output_high[3]={};
    double since[3]={-1,-1,-1};
    """)
        add("        a15.il2+=il*il;",r"""
        Delayed &z15=filtered[phase_id];
        for(int k=0;k<3;k++){
            if(!active_pg[k]){
                since[k]=-1;
                if(output_high[k]){
                    z15.losses[k]++;
                    if(k==1)z15.fall=t*1e6;
                }
                output_high[k]=false;
            }else{
                if(since[k]<0)since[k]=t;
                if(!output_high[k] && t>=since[k]+5e-6){
                    output_high[k]=true;
                    if(z15.first[k]<0)z15.first[k]=t*1e6;
                    if(k==1){z15.n++;z15.last=t*1e6;}
                }
            }
        }
    """)
        add("        a15.inj=std::max",r"""
        if(was_on)z15.ipk=std::max(z15.ipk,current);
        if(z15.reached<0 && tap[6]>=4.9005)z15.reached=t*1e6;
    """)
        add("    std::ofstream log15(",r"""
    std::ofstream pg15(std::string(std::getenv("METER14"))+".pg");
    pg15<<std::setprecision(15);
    for(int j=0;j<8;j++){
        const auto &z=filtered[j];
        if(!windows[j].n)continue;
        pg15<<z.first[1]<<' '<<z.last<<' '<<z.fall<<' '<<z.losses[1]<<' '<<z.n<<' '
            <<z.first[0]<<' '<<z.first[2]<<' '<<z.losses[0]<<' '<<z.losses[2]<<' '<<z.ipk<<' '<<z.reached<<'\n';
    }
    """)
    if detail:
        add("    for (long tick=0;",r"""
    struct Detail {
        double when=-1,from=0,to=0,edge=-1,voltage=-1,input=-1,feedback=-1;
        int released=-1;
    } traces[8];
    """)
        add("                a15.period=std::min",r"""
                if(t-pulse_start<a15.period){
                    auto &v=traces[phase_id];
                    v.edge=t*1e6; v.voltage=out; v.input=vin; v.feedback=fb; v.released=output_high[1];
                }
    """)
        add("                a15.drop=std::max",r"""
                if(a15.prior-mean>a15.drop){
                    auto &v=traces[phase_id];
                    v.when=t*1e6; v.from=a15.prior; v.to=mean;
                }
    """)
        add("    std::ofstream log15(",r"""
    std::ofstream trace(std::string(std::getenv("METER14"))+".detail");
    trace<<std::setprecision(15);
    for(int j=0;j<8;j++){
        const auto &v=traces[j];
        if(!windows[j].n)continue;
        trace<<v.when<<' '<<v.from<<' '<<v.to<<' '<<v.edge<<' '<<v.voltage<<' '<<v.input<<' '
             <<v.feedback<<' '<<v.released<<'\n';
    }
    """)
    path.write_text(src)
    model.iso.exe = path.with_suffix("")
    subprocess.run(["g++", "-std=c++17", "-O3", "-ffp-contract=off", path, "-o", model.iso.exe], check=True)
    return digest(path)


def collect(path, phases, deglitch=False, detail=False):
    if detail:
        for row,line in zip(phases.values(),path.with_suffix(".txt.detail").read_text().splitlines(),strict=True):
            row.update(zip(TRACE_FIELDS,map(float,line.split()),strict=True))
    if deglitch:
        for row,line in zip(phases.values(),path.with_suffix(".txt.pg").read_text().splitlines(),strict=True):
            row.update(zip(PG_FIELDS,map(float,line.split()),strict=True))
    for row, line in zip(phases.values(), path.with_suffix(".txt.observe").read_text().splitlines(), strict=True):
        row.update(zip(FIELDS, map(float, line.split()), strict=True))
