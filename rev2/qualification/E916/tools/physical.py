"""E916 stateful load experiments. Keep every E915 pin, phase and rating check."""
from pathlib import Path
import re

HERE = Path(__file__).parent
NAMES = ("idle5", "work5", "work8", "slow", "step", "line14", "issued", "late5", "ride5", "slowFine", "stepFine", "idleFine", "workFine")


def cases(group, plan, ns):
    high = plan["high-short-crank-1.25"]
    low = plan["low-reserve-0.3125"]
    soft = plan["low-slow-soft-0.625"]
    # Keep the same bank, corners, delay and line as the reference where possible.
    # The second command below the 912 mA screen is the actual service challenge.
    write = ns["WRITE"]
    values = dict(idle5=dict(high), work5=dict(high,amp=write,dt=1.25),
                  work8=dict(high,amp=write,dt=2.5,sag=8.),
                  slow=dict(soft,dt=1.25),step=dict(low,dt=1.25),
                  line14=dict(amp=write,dt=2.5,poly=220,esr=.098),
                  issued=dict(amp=write,dt=1.25),
                  late5=dict(high,dt=2.5,amp=write),ride5=dict(high,dt=1.25,amp=write),
                  slowFine=dict(soft),stepFine=dict(low),idleFine=dict(high,dt=.625),
                  workFine=dict(high,dt=.625,amp=write))
    if set(values)!=set(NAMES):
        raise ValueError(group)
    return [(group,values[group])]


def knobs(name):
    return dict(LIVE16=str(int(name in ("work5","work8","ride5","workFine","late5"))),
                LATE16=str(int(name=="late5")), LAG16="1.25" if name=="late5" else ".52")


def modify(s, replace, group):
    _ride=group in ('ride5','workFine','late5')
    # Shift only the stimulus and observation boundaries. Never jump the physical clock.
    s = replace(s,"    const double fall_time=",'''    const double lag16=setting("LAG16",.52);
    const bool late16=setting("LATE16",0)>0, live16=setting("LIVE16",0)>0;
    const double fall_time=''')
    s = replace(s,"fall_time=.010+", "fall_time=lag16+.010+")
    s = replace(s,"stop_time=sag?.042:(bank_model>=2?.130:.009);",
                "stop_time=sag?2*lag16+.042:lag16+.009;")
    s = replace(s,"t_apply=.006+shift,t_release=.008+shift;",
                "t_apply=lag16+.006+shift,t_release=lag16+.008+shift;")
    s = re.sub(r"\b(t|last_edge)(>=|<|−|-)(\.0(?:0585?|06|07(?:5|506)?|08(?:75)?|09|10|21|22(?:006)?|24|38|42))\b",
               lambda m:m[1]+m[2]+"(" + ("2*" if m[3] in (".038",".042") else "")+"lag16+"+m[3]+")",s)
    # For a series voltage drop u at U152, all three downstream capacitors
    # present v+u to the existing linear kernel. Subtract u again at X and Y.
    s = replace(s,"    explicit Kernel",'''    double response[outputs]={}, admittance=0;
    explicit Kernel''')
    s = replace(s,'''    }
    void advance''','''        if constexpr(N==10){
            for(int a=0;a<outputs;a++)
                response[a]=matrix[a][7]+matrix[a][8]+matrix[a][9];
            admittance=response[7]+response[8]+response[9];
            if(!(admittance<0))throw std::runtime_error("U152 singular");
        }
    }
    void advance''')
    s = replace(s,"double &error) const{", "double &error,double lower,double upper) const{")
    s = replace(s,"            residual-=y[k];",'''            if(k==0){
                double flow=y[7]+y[8]+y[9]+load[3];
                if(flow<lower || flow>upper){
                    double drop=(std::clamp(flow,lower,upper)-flow)/admittance;
                    for(int j=0;j<outputs;++j)y[j]+=drop*response[j];
                    y[N+4]-=drop; y[N+8]-=drop;
                }
            }
            residual-=y[k];''')
    s = replace(s,'    for (long tick=0;', (HERE/'states.inc').read_text()+'\n    for (long tick=0;')
    start=s.index('        if(add&&t>=.00581)')
    stop=s.index('        for(int j=0;j<6;j++)minimum16',start)
    s = s[:start] + (HERE/'loads.inc').read_text() + '\n' + s[stop:]
    # The logger uses CORE for ADC and CAN2 status. SD current can
    # continue until actual U151 or processor reset. Challenge both laws.
    if _ride:
        s=replace(s,"lt+(ready?1.:-1.)","lt+((ready || (power3 && esp && lt>0 && !core))?1.:-1.)")
        s=replace(s,"double digital16=(power3?.068*scaleX:0.)+activity*dBuck;",
                  "double digital16=power3?(.068*scaleX+activity*dBuck):0.;")
        s=replace(s,"if(rate>0 && activity>0)","if(rate>0 && activity>0 && power3)")
    return replace(s,'    check16 << "KCL_A,"',r'''    check16<<"C206_reverse_A,"<<reverse206<<"\nU152_reverse_A,"<<reverse152
           <<"\nC206_charge_at_write_A,"<<writecharge<<"\nC206_max_at_write_A,"<<writebulk
           <<"\nstartup_to_pre_low_V,"<<startupfloor<<"\nstartup_to_pre_high_V,"<<startupceil
           <<"\nmax_5V_loss_A,"<<maxloss<<"\nready_misses,"<<miss16
           <<"\nQ152_max_J,"<<maxjoule<<"\nresets16,"<<rst16
           <<"\nmax_C206_KCL_A,"<<err206<<"\nU152_en_clamp_A,"<<err152<<"\n";
    check16 << "KCL_A,"''')
