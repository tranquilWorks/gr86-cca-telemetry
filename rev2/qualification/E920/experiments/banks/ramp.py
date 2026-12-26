"""Keep the issued switched startup. Observe high-side charge without changing its state."""
import model as m

def code():
    src=m.starting.code()
    def sub(old,new):
        nonlocal src
        m.require(src.count(old)==1,old)
        src=src.replace(old,new)
    sub("while(t<t_full+750.)", """double iym=-1.,iyma=-1.,tym=0.,tyma=0.,ti2=0.,vym=0.,peak_q=0.,cycleD=0.;
        while(t<t_full+750.)""")
    sub("double origin=t;","double origin=t,charge=0.,timeHS=0.,qpos=0.;")
    sub("if(next.i[0]>max_i)", """if(on){
                    const double dq=(next.i[0]+x.i[0])*.5*h;
                    timeHS+=h;
                    charge+=dq;
                    qpos+=max(0.,dq);
                }
                if(next.i[0]>max_i)""")
    sub("                x=next;\n            }","""                x=next;
            }
            double iy=charge/(t-origin), iya=qpos/(t-origin);
            if(iy>iym){iym=iy;tym=origin;vym=vout;cycleD=timeHS/(t-origin);ti2=period;}
            if(iya>iyma){iyma=iya;tyma=origin;}
            if(charge>peak_q)peak_q=charge;""")
    sub("<<t_good<<','<<t_full", """<<t_good<<','<<t_full<<','<<iym<<','<<tym<<','<<vym<<','<<cycleD<<','<<ti2<<','<<iyma<<','<<tyma<<','<<peak_q""")
    sub("PG93_us,complete_us","PG93_us,complete_us,hs_A,hs_time_us,hs_Vout_V,hs_duty,hs_period_us,hs_pos_A,hs_pos_time_us,hs_peak_charge_uC")
    return src

F1_BASE=150.+10.03426051+10.+4.46642144*31.41125+1.006+560.+.500+5.+28.010+.020+10.
SPECIAL=((),())
CENTRE=(("C155",),("C201",))
SPLIT=(("C179",),("C204",))


def deck():
    built=code().encode()
    num=0
    def case(label,choice,nf,t,d,v,l,f,bias,quick,added=0.,**extra):
        nonlocal num
        num+=1
        css,iss=(nf*.94,3.) if quick else (nf*1.06,1.)
        lo,far=choice
        bank=m.high(lo,far,extra=added)
        cfg,cmd=m.launch("B%d"%num,bank,css,iss,t,d,v,l,f,bias,**extra)
        cfg.update(panel=label,nominal_nF=nf,local47=''.join(lo) or '-',remote47=''.join(far) or '-',
                   charge_add_uF=added,input_sha256=m.sha256(built+cmd.encode()).hexdigest())
        return cfg,cmd
    # Upper envelopes. Two different ports retain full positive stress.
    for profile,nf in ((SPECIAL,10),(CENTRE,10),(CENTRE,12),(CENTRE,15)):
        for t,d,v,l,f,b,q in m.product((-40,125),(-1,1),(4.55,5.10),(4.352,8.16),(570.,1090.),(0.,.10),(True,False)):
            yield case("corners",profile,nf,t,d,v,l,f,b,q)
    for nf in (10,12,15):
        for t,d,f,q in m.product((-40,125),(-1,1),(570.,1090.),(True,False)):
            yield case("remote-extra",SPLIT,nf,t,d,5.1 if d>0 else 4.55,4.352,f,.1,q,1.608)
        for t,d,threshold,tracking in m.product((-40,125),(-1,1),((.10,.30),(.20,.40),(.30,.55)),(False,True)):
            yield case("gain",CENTRE,nf,t,d,4.55,4.352,570.,.1,True,fold=threshold,scaled=tracking)
        for t,d,load,bias,q in m.product((-40,125),(-1,1),(.004,.2543),(.10,.30),(True,False)):
            yield case("no-wait",CENTRE,nf,t,d,5.1,4.352,570.,bias,q,current=load,wait=False)
        for profile in ((CENTRE[0],()),((),CENTRE[1])):
            for t,d,q in m.product((-40,125),(-1,1),(True,False)):
                yield case("single",profile,nf,t,d,4.55,4.352,570.,.1,q)


def simulate(jobs):
    rows=[]
    with m.TemporaryDirectory() as folder,m.ProcessPoolExecutor(jobs) as pool:
        exe=m.s.build(folder,code())
        items=list(deck())
        for i,r in enumerate(pool.map(m.starting.solve,((exe,cfg)for cfg in items))):
            if i%64==0:
                print("startup",i,"of",len(items),flush=True)
            # Retain 930 ms independently. Do not spend an assumed extra 3 ms
            # until the unseen delays in the old 14.78 ms allocation are timed.
            r.update(PG_delay_reserve_ms=14.78-.001*r['PG93_us'],
                     full_delay_reserve_ms=14.78-.001*r['complete_us'],
                     F1_full_reserve_ms=930.-F1_BASE-.001*r['complete_us'],
                     F1_shifted_reserve_ms=930.-F1_BASE-14.78-.001*r['complete_us']*(1.-10./r['nominal_nF']),
                     hs_only_mA=1000.*(.930-.1005-r['hs_pos_A']))
            rows.append(r)
    return rows
