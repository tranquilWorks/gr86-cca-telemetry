"""U152 audit. Analytical two-bank transfer after RUN and independent storage identities."""
from dataclasses import dataclass
from math import exp,log,expm1
from pathlib import Path
import argparse,csv,io,json,lzma
P=Path(__file__).resolve().parent
E=P.parent
B=E.with_name("E920")
R=B/"experiments/reverse"
A=B/"experiments/advance"
X,Y=181.485,251.462575  # uF, drop 0 only
RPATH=.211245768        # hot source + switch, ohm
SHORT=.1*(5+10+1/.44)   # uC diagnostic allowance for a brief isolation transient only

def records(src):
    with src.open() as fd:
        return list(csv.DictReader(fd))

def report(rows,name,write):
    f=P/(name+"-HOLD.csv")
    text=io.StringIO()
    table=csv.DictWriter(text,list(rows[0]),lineterminator='\n')
    table.writeheader()
    for r in rows:
        table.writerow({k:f"{v:.9f}" if isinstance(v,float) else v for k,v in r.items()})
    if write:f.write_text(text.getvalue())
    assert f.read_bytes()==text.getvalue().encode()

def history(write):
    out=[]
    for label,count in (("traces",152),("prebias",213)):
        a=records(R/(label+"-HOLD.csv"))
        assert len(a)==count
        for j,r in enumerate(a):
            assert j==int(r['index'])
            n=lambda k:float(r[k])
            x=n("qX")+n("reverse_uC")+n("qL")-n("draw_X")-n("forward_uC")
            y=n("qY")+n("forward_uC")-n("draw_Y")-n("reverse_uC")
            assert max(abs(x),abs(y),n("errX"),n("errY"))<2e-8
            assert abs(n("reverse_uC")-n("joined_uC")-n("blocked_uC"))<2e-8
            # probe.hpp initializes aPin and aDeb to 99 and only updates
            # them inside the contact window. Never count an empty
            # window as a 96.5 V reserve, even when there are rejoins.
            sampled=n('min_join_B')!=99
            assert sampled==(n('min_join_Y')!=99)
            # Conservative upper screen at the Y rail's 5.10 V service limit.
            # Another voltage guard is required before using it as a bound.
            out.append(dict(source=label,index=j,X_resid_uC=x,Y_resid_uC=y,
                forward_uC=n("forward_uC"),reverse_on_uC=n("joined_uC"),
                reverse_tail_uC=n("blocked_uC"),tail_reference_spare_uC=SHORT-n("blocked_uC"),
                Y_reverse_lower_uJ=n("min_Y")*n("reverse_uC"),at_5V10_uJ=5.10*n("reverse_uC"),
                Y_spare_mV=1000*(n("min_Y")-2.738),
                Y_guard35_mV=1000*(n("min_Y")-2.773),
                bias_spare_mV=1000*(n("min_join_B")-2.5) if sampled else '',
                peak_reverse_A=n("max_rev_A"),rejoin_reverse_A=n("rejoin_rev_A"),
                rejoin_start_V=n("rejoin_initial_delta_V"),U152_rejoins=n("rejoin_count"),status="HOLD"))
    report(out,"reverse-history",write)
    print("histories",len(out),"Y misses",sum(r["Y_spare_mV"]<0 for r in out),
          "bias flags",sum(r["bias_spare_mV"]!='' and r["bias_spare_mV"]<0 for r in out),
          "unobserved",sum(r["bias_spare_mV"]=='' for r in out),
          "tail over stress",sum(r["tail_reference_spare_uC"]<0 for r in out))
    return out

def pulse(write):
    sel=records(A/"series-choices-HOLD.csv")
    raw=records(A/"series-raw-HOLD.csv")
    assert len(sel)==len(raw)==76
    rows=[]
    for j,(s,d) in enumerate(zip(sel,raw,strict=True)):
        assert int(d['index'])==int(s['index'])==j
        q=float(d['total_reverse_uC'])
        assert abs(q-float(s['total_reverse_uC']))<1e-5
        rows.append(dict(case=j,scenario=s['label'],depth_us=s['depth'],RUN_us=s['RUN_us'],
                         isolated_us=s['U152_us'],before_RUN_uC=s['reverse_before_RUN_uC'],
                         total_uC=q,peak_A=s['peak_reverse_A'],after_command_uC=s['reverse_tail_uC'],
                         status="HOLD"))
    report(rows,"detector",write)
    assert rows[11]['depth_us']=='100' and rows[12]['depth_us']=='105'
    assert 41.501<rows[11]['total_uC']<41.502 and .022<rows[12]['total_uC']<.023
    return rows

@dataclass
class Pair:
    x:float
    y:float
    cx:float=X
    cy:float=Y
    def flow(self,h,ix,iy,r,leak=0.):
        """Exact constant-load solution. Units A, V, ohm, us, uF, uJ. Positive X to Y."""
        x,y=self.x,self.y
        if r is None:
            p=leak
            b=0.
            tau=1.
        else:
            tau=r*self.cx*self.cy/(self.cx+self.cy)
            p=(self.cx*iy-self.cy*ix)/(self.cx+self.cy)
            b=(x-y)/r-p
        integral=lambda z:p*z-b*tau*expm1(-z/tau)
        q=integral(h)
        i0=p+b
        i1=p+b*exp(-h/tau)
        # Split sign changes inside a bin before accumulating charge and energy.
        if i0*i1<0 and b and -p/b<1:
            z=-tau*log(-p/b)
            if 1e-8<z<h-1e-8:
                u=self.flow(z,ix,iy,r,leak)
                v=self.flow(h-z,ix,iy,r,leak)
                return (*(u[k]+v[k] for k in range(5)),max(u[5],v[5]),max(u[6],v[6]))
        self.x=x-(ix*h+q)/self.cx
        self.y=y-(iy*h-q)/self.cy
        k=p*h*h/2+b*tau*(h+tau*expm1(-h/tau))
        inty=y*h+(k-iy*h*h/2)/self.cy
        intx=x*h-(k+ix*h*h/2)/self.cx
        ey=.5*self.cy*(self.y**2-y**2)+iy*inty
        ex=.5*self.cx*(x**2-self.x**2)-ix*intx
        loss=ex-ey
        if r:
            i2=p*p*h-2*p*b*tau*expm1(-h/tau)-.5*b*b*tau*expm1(-2*h/tau)
            assert abs(loss-r*i2)<1.e-8 and loss>=-1e-8
        return max(q,0.),max(-q,0.),-ey if q<0 else 0.,-ex if q<0 else 0.,loss,max(0.,i0,i1),max(0.,-i0,-i1)

def traces():
    rows=[]
    with lzma.open(R/"window-HOLD.csv.xz","rt") as file:
        for row in csv.DictReader(file):
            if row['index']!='0':break
            if float(row['us'])>=149.99:
                rows.append({k:float(v) for k,v in row.items()})
    assert abs(rows[0]['us']-150)<1e-5 and abs(rows[-1]['us']-4202.272727)<1e-5
    assert rows[-1]['reverse']>185.44 and all(r['inductor']==0. for r in rows)
    return rows

def compare(series,write):
    out=[]
    # Mean load in each measured interval from cumulative charge. Replaying
    # the SAME demand even on isolation avoids credit for voltage rolloff.
    for label,ohms,delay,retry,leak in [
            ("enabled",RPATH,5000,5000,0.),("lower_route",.141,5000,5000,0.),
            ("ideal",None,0,5000,0.),("disabled_sensitivity",None,0,5000,11e-6),
            ("stuck_partial",RPATH+.024*9,5000,5000,0.),
            ("one_percent",RPATH+.024*99,5000,5000,0.),
            ("release_10",RPATH,10,5000,11e-6),
            ("release_50",RPATH,50,5000,11e-6),("late_1ms",RPATH,1000,5000,11e-6),
            ("rejoin_2ms",RPATH,50,2000,11e-6)]:
        start=series[0]
        model=Pair(start['X'],start['Y'])
        terms=[0.]*5
        fmax=rmax=0.
        for p,n in zip(series,series[1:]):
            h=n['us']-p['us']
            ix=(n['load_X']-p['load_X'])/h
            iy=(n['load_Y']-p['load_Y'])/h
            a=p['us']-start['us']
            cuts=[a]+[z for z in (delay,retry) if a<z<a+h]+[a+h]
            for left,right in zip(cuts,cuts[1:]):
                path=ohms if left<delay or left>=retry else None
                result=model.flow(right-left,ix,iy,path,-leak if path is None else 0.)
                for i in range(5):terms[i]+=result[i]
                fmax=max(fmax,result[5])
                rmax=max(rmax,result[6])
        forward,reverse,ey,ex,loss=terms
        assert abs(X*(start['X']-model.x)+reverse-forward-n['load_X']+start['load_X'])<1e-8
        assert abs(Y*(start['Y']-model.y)+forward-reverse-n['load_Y']+start['load_Y'])<1e-8
        # R164 sensitivity. Explicitly separate the local drop and Y withdrawal.
        max_q=Y*(start['Y']-.035-2.738)+forward-(n['load_Y']-start['load_Y'])
        out.append(dict(option=label,ohm=ohms if ohms else "",open_us=delay,reclose_us=retry,
            forward_uC=forward,reverse_uC=reverse,Y_extracted_uJ=ey,X_received_uJ=ex,
            loss_uJ=loss,peak_forward_A=fmax,peak_reverse_A=rmax,X_end_V=model.x,Y_end_V=model.y,
            X_bias_spare_V=model.x-2.50,Y_charge_allowance_uC=max_q,
            Y_charge_spare_uC=max_q-reverse,Y_energy_spare_uJ=.5*Y*(model.y**2-(2.738+.035)**2),
            cap_only_equalization_A=max(0.,model.y-model.x)/RPATH,status="SENSITIVITY"))
    assert abs(out[0]['reverse_uC']-(n['reverse']-start['reverse']))<1.0
    assert out[2]['reverse_uC']==0 and out[2]['Y_end_V']>out[0]['Y_end_V']
    assert out[2]['X_end_V']<out[0]['X_end_V'] and out[-1]['peak_reverse_A']>3.
    report(out,"transfer",write)
    for r in (out[0],out[2],out[-1]):
        print(r["option"],*(round(r[k],5) for k in ("reverse_uC","Y_extracted_uJ","X_end_V","Y_end_V",
                                                     "Y_energy_spare_uJ","peak_reverse_A")))

def challenge(write):
    # Independent charge-sharing limit on unannounced loss/rejoin. 150 us
    # onward and a separate local short bracket. No feedback or cap ESL credit.
    out=[]
    for tag,x,y in (("service",4.87,4.70),("retry",3.,3.729275355795594),
                    ("empty_X",0.,4.025),("precharged_X",4.87,0.)):
        for cy in (210.56,251.462575):
            for r in (.141,RPATH,RPATH+.024*9):
                ce=X*cy/(X+cy)
                tau=r*ce
                i=(x-y)/r
                # Pure redistribution is a reference only. A clamped source
                # maintains the forcing voltage and changes both integrals.
                v=(X*x+cy*y)/(X+cy)
                q=ce*(x-y)
                energy=.5*ce*(x-y)**2
                a=Pair(x,y,X,cy)
                u=a.flow(50*tau,0.,0.,r)
                assert max(abs(a.x-v),abs(a.y-v),abs(u[0]-u[1]-q),abs(u[4]-energy))<1e-7
                limit=SHORT/(ce*(1-exp(-10/tau)))
                out.append(dict(state=tag,X_V=x,Y_V=y,Cy_uF=cy,path_ohm=r,I0_A=i,exchange_uC=q,
                    eq_V=v,tau_us=tau,loss_uJ=energy,guard_5A_V=5*r,
                    short_reference_delta_10us_V=limit,Y_to_X_10us_uC=max(-q,0.)*(1-exp(-10/tau)),
                    fast_0A_to_5A_V=r*5.,R151_share_uJ=.15/r*energy if r>.15 else "",
                    status="UNLIMITED_RC_STRESS"))
    report(out,"rejoin",write)

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--write',action='store_true')
    flag=cli.parse_args().write
    history(flag);pulse(flag);compare(traces(),flag);challenge(flag)
