"""Unfitted 256 HOLD dynamic compensation experiment. Transform the ballast integrator in memory."""
from pathlib import Path
B=Path(__file__).resolve().parent
IN='GBW_MHz slew_V_us source_limit_A rail_V recovery_V base_R feedback_N emitter_R collector_R beta Vbe vterm vt transit_us pole_us storage_us lead_pF'.split()
OUT=('amp_low_V amp_peak_V max_slew_V_us drive_peak_mA saturating_us storage_nC '
     'upset_mA release_peak_mA late_sink_mA onset_ns max_input_mV min_input_mV '
     'high_drain_mA added_uC charge_R_uJ charge_Q_uJ peak_R_W peak_Q_W over_time_US '
     'sense_peak_mA ballast_tracking_mV last_sink_us feed25_mA diff25_mV bad_samples_us after25_uC active_uC early_uC first_fault_ns pre10_max_mA pre10_max_mV in2_max_mA in2_max_mV').split()

def code(study,n):
    source=study.code(n)
    def change(old,new):
        nonlocal source
        if source.count(old)!=1:raise ValueError(old)
        source=source.replace(old,new)
    change("double ac=0.", "double amp=0.,lead=0.,store=0.,bh=0.,iqx=0.,er=0.,eq=0.;double ac=0.")
    change("next.q+=h*y.q;", """next.q+=h*y.q;
        next.amp+=h*y.amp; next.lead+=h*y.lead; next.store+=h*y.store; next.bh+=h*y.bh;
        next.iqx+=h*y.iqx; next.er+=h*y.er; next.eq+=h*y.eq;""")
    change("string name;", """string name;
    double gbw=0.,sr=0.,source=0.,rail=0.,recovery=0.,rbx=0.,nf=0.,re=0.,rbk=0.,beta=0.,vbe=0.,vterm=0.,vt=0.,tf=0.,tb=0.,ts=0.,clead=0.;
    """)
    change("if(!(in>>name))return false;", """if(!(in>>name))return false;
        if(!(in>>gbw>>sr>>source>>rail>>recovery>>rbx>>nf>>re>>rbk>>beta>>vbe>>vterm>>vt>>tf>>tb>>ts>>clead))
            throw runtime_error("short driver");""")
    change('z.sink=(clamp(gain*(x.sense-offset),0.,limit)-x.sink)/tau;',
           (B/'device.inc').read_text())
    change('z.sense=(sig-x.sense)/tauLP;', '''z.sense=(sig-x.sense)/tauLP;
        if(gbw>0.){
            // AC-coupled host to Rdc with a series 1 kohm before the sense capacitor.
            z.ac+=(sig-x.sense)/4.70;
            z.bh=(m.u[3]-x.bh)/.020;
        }''')
    change('x.ac=x.v[3];','''x.ac=x.bh=x.v[3];x.amp=-recovery;x.lead=.020-offset;
        double ampLow=99.,ampHigh=-99.,maxSlew=0.,ipk=0.,over=0.,stored=0.,up=0.,down=0.,late=0.;
        double onset=1.e6,vinmax=-99.,vinmin=99.,hiD=0.,peakR=0.,peakQ=0.,ot=0.,hs=0.,eHost=0.,last=-1.e6,precut=0.,gapcut=0.,badcut=0.,idle=0.,active=0.,early=0.;double firstBad=1e6,hiPrior=0.,vPrior=0.,in2=0.,gap2=0.;''')
    change('maxSink=max(maxSink,next.sink);','''maxSink=max(maxSink,next.sink);
                    ampLow=min(ampLow,next.amp); ampHigh=max(ampHigh,next.amp);
                    maxSlew=max(maxSlew,abs(next.amp-x.amp)/h);
                    ipk=max(ipk,(next.iqx-x.iqx)/h*1e3);
                    peakR=max(peakR,(next.er-x.er)/h);
                    peakQ=max(peakQ,(next.eq-x.eq)/h);
                    if(next.amp>rail)over+=h;
                    if(next.sink>.43)ot+=h;
                    if(next.sink>.001)last=a1;
                    if(a1>25.)idle+=next.q-x.q;
                    else if(a1>=-edge)active+=next.q-x.q;
                    else early+=next.q-x.q;
                    stored=max(stored,next.store*1e3);
                    if(a1< -hold+100.)up=max(up,next.sink*1e3);
                    if(a1> -edge && a1<=25.)down=max(down,next.sink*1e3);
                    if(a1>25.)late=max(late,next.sink*1e3);
                    if(a1>=-edge && next.sink>=.01)onset=min(onset,(a1+edge)*1000.);
                    vinmax=max(vinmax,next.sense*1e3); vinmin=min(vinmin,next.sense*1e3);
                    hiD=max(hiD,1e3*((next.iqx-x.iqx)/h+next.sink));
                    double hpx=endv.u[3]-next.ac;
                    hs=max(hs,abs(hpx/2.2+hpx-next.sense));
                    eHost=max(eHost,1e3*abs(endv.u[3]-next.bh));''')
    change("<<i0min<<'\\n';",r"""<<i0min<<','<<ampLow<<','<<ampHigh<<','<<maxSlew<<','<<ipk<<','<<over
             <<','<<stored<<','<<up<<','<<down<<','<<late<<','<<onset<<','<<vinmax<<','<<vinmin
             <<','<<hiD<<','<<x.iqx<<','<<x.er<<','<<x.eq<<','<<peakR<<','<<peakQ<<','<<ot
             <<','<<hs<<','<<eHost<<','<<last<<','<<precut<<','<<gapcut<<','<<badcut<<','<<idle<<','<<active<<','<<early<<','<<firstBad<<','<<hiPrior<<','<<vPrior<<','<<in2<<','<<gap2<<'\n';""")
    change('if(drop>gMax){',"""if(rel>=-edge && rel<=25.){
                            precut=max(precut,abs(current));
                            gapcut=max(gapcut,abs(drop));
                            const double stamp=(rel+edge)*1.e3;
                            if(stamp<onset-1.e-4){
                                hiPrior=max(hiPrior,abs(current));
                                vPrior=max(vPrior,abs(drop));
                            }
                            if(stamp<=2200.){
                                in2=max(in2,abs(current)); gap2=max(gap2,abs(drop));
                            }
                            if(abs(current)>244. || abs(drop)>50.){
                                firstBad=min(firstBad,stamp);
                                if(rel==a1)badcut+=h;
                            }
                        }
                        if(drop>gMax){""")
    return source
