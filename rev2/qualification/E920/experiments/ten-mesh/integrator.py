"""Expand the issued U151 solver, keeping its controller, events and relay laws."""
import routes as r
from routes import h,m,np
import profiles
import ramp
import wave
import tens as t

def unpack(b,bank):
    """Split the old grouped data only where the new pads are present."""
    a,b0,c,d,e,f,g,sd=b.t.cap
    v=b.unit
    left=[a-2*v,e-2*v,f-2*v,g,bank*.5,b0,c,d-2*v,*([v]*8),bank*.5]
    h.check(len(left)==r.N and min(left)>=0. and abs(sum(left)-sum(b.t.cap[:7])-bank)<1e-8,'expanded C')
    h.check(abs(sum(left[j] for j in r.UP)-a-b0-c-d)<1e-9,'root sum')
    h.check(abs(sum(left[j] for j in r.DOWN)-e-f-g)<1e-9,'processor sum')
    # Keep C812 in the first socket cluster on actual high and low decks.
    # When the prescribed total differs, halve it for the 8 µF control.
    if b.name=='floor':
        for group in (r.UP,r.DOWN):
            # One state per capacitor, with the measured smaller packages
            # remaining in parallel at C155 and C201. Scale each bank
            # independently to the exact minimum, preserving its ratios.
            ratio=b0/v if group==r.UP else f/(3.*v)
            for j in group:
                if j in (0,1,2,7):
                    left[j]+=2.*v*(1.-ratio)
                elif j>=8:
                    left[j]*=ratio
        h.check(abs(sum(left[j] for j in r.UP)-53.)<1e-8 and
                abs(sum(left[j] for j in r.DOWN)-38.)<1e-8,'minimum bank')
    if b.name not in ('floor','off8') and bank>0. and abs(bank-sd)<1e-8:
        left[4],left[16]=bank-v,v
    return np.array(left)


def package(data,b,loss,row,spec='hf'):
    x,y=t.scalar(data,b,loss,spec)
    arr=np.tile([x,y],(r.N,1))
    p,q=b.series(data,spec)
    arr[6]=[p*loss.r_scale,q+loss.element_nH]
    arr+=[loss.added_mOhm,loss.common_nH]
    arr[3]=[row['ESR_mOhm'],row['ESL_nH']]
    return arr.T*.001


def reduced(row,b,cmd,pads):
    """Forced collapse reproducing the previous eight-state R,L projection."""
    parts=cmd.split()
    old=np.array(list(map(float,parts[52:180]))).reshape(2,8,8)
    coeff=np.array(list(map(float,parts[182:246]))).reshape(4,2,8)
    rl=np.zeros((2,r.N,r.N))
    rl[:,:8,:8]=old
    rl[0,4,4]=row['series_SD_ohm']
    rl[1,4,4]=.005
    rl[:,8:,8:]=np.eye(9)
    probes=np.zeros((len(r.OBSERVER),2,r.N))
    probes[:4,:,:8]=coeff
    # Probe the original branch voltages, including the slot saved as J801.
    for name,port in [('card',4),('mon',4),('host',3),('ref',3),('sense',1),
                      ('sense202',1),('comp',3),('cpu',1)]:
        probes[r.OBSERVER.index(name)]=-rl[:,port]
        if port==4:
            probes[r.OBSERVER.index(name)]-=rl[:,3]
    return rl,probes,np.zeros((r.N,5)),np.zeros((len(r.OBSERVER),5))


def pack(data,b,loss,sample,places=r.STOCK,spec='hf',collapsed=False,startup=False):
    row,cmd=sample
    base=cmd.split()
    h.check(len(base)==(265 if startup else 251),'input length')
    trial=row
    if startup:
        trial=m.s.sample(row['id'],row['temp_C'],row['dc_sign'],L=row['L_uH'],f=row['f_kHz'],
                         v=row['VIN_V'],bank=0.,age=.002,
                         esr=.001 if row['temp_C']<0 else .010,esl=.00025)[0]
    h.check(float(base[32])==trial['SD_uF'] and float(base[180])==trial['feedback_scale'] and
            abs(float(base[24])-trial['series_SD_ohm'])<1e-12,'control agreement')
    bank=trial['SD_uF']
    caps=unpack(b,bank)
    vec=np.array([*map(float,base[36:52])]).reshape(2,8)
    draw=np.zeros((2,r.N))
    draw[:,:8]=vec
    if collapsed:
        M,P,F,T=reduced(trial,b,cmd,places)
        legs=t.vectors(data,b,loss,trial,spec)
        Z=np.ones((2,r.N))
        Z[:,:8]=legs
        caps[:8]=list(map(float,base[28:36]))
        caps[8:]=1.
        caps[16]=0.
    else:
        M,P,F,T=r.project(trial,*draw,places)
        Z=package(data,b,loss,trial,spec)
    if not collapsed:
        incidence=r.K.copy()
        if not bank:
            incidence[:,list(r.SW)]=0.
        for raw,legs in zip(M,Z,strict=True):
            h.check(np.linalg.eigvalsh(raw+incidence.T@np.diag(legs)@incidence).min()>1e-10,
                    'physical losses or ESL')
    h.check(P.shape==(len(r.OBSERVER),2,r.N),'observer shape')
    tail=[*caps,*draw.ravel(),*np.ravel(M),*base[180:182],*P[:4].ravel(),*base[246:251],
          *np.ravel(Z),*F.ravel(),*T.ravel(),*P[4:].ravel(),*base[251:]]
    text=' '.join([*base[:28],*map(str,tail)])
    return row|dict(stimulus=m.sha256(text.encode()).hexdigest()),text


def core(src,collapsed=False):
    """KVL and return drops use the same extracted incidence matrix."""
    src=t.dynamic_code(src)
    def patch(old,new,count=1):
        nonlocal src
        h.check(src.count(old)==count,old)
        src=src.replace(old,new)
    patch('constexpr int N=8;',f'''constexpr int N={r.N}, M={len(r.READ)}, P=M+4;
using Five=array<double,5>;
enum Scope{{{','.join('K_'+x for x in r.READ)}}};
static bool on_card(int j){{return j==4||j==16;}}''')
    patch('struct Sample{','struct Sample{array<double,M> v{};')
    patch('Mat R={},H={},inv={},K={};','''Mat R={},H={},inv={},K={};
    array<Five,N> force{};
    array<Five,P> obs{};
    array<array<Vec,2>,M> wires{};
    double sdExtra=0.,sdSlope=0.;''')
    patch('throw runtime_error("group losses");','''throw runtime_error("group losses");
            for(auto &row:force)for(auto &q:row)if(!(extra_columns>>q))throw runtime_error("force");
            for(auto &p:obs)for(auto &q:p)if(!(extra_columns>>q))throw runtime_error("obs");
            for(auto &s:wires)for(auto &v:s)for(auto &q:v)
                if(!(extra_columns>>q))throw runtime_error("wires");''')
    patch('H[4][4]=.005;','')
    patch('R[4][4]=rc;','')
    patch('j==4 && !c[j]','on_card(j) && !c[j]')
    patch('j==4?3:0','on_card(j)?3:0')
    if collapsed:
        patch('for(int j=0;j<n;++j){\n            if(on_card(j)', '''for(int j=0;j<n;++j){
            if(j>=8){inv[j][j]=1.;c[j]=1.;continue;}
            if(on_card(j)''')
    patch('bool hs,Sample &m)const {','bool hs,Sample &m,double stage=0.,bool observe=true)const {')
    patch('Vec u={},w={};','''Vec u={},w={};
        const double extraSD=sdExtra+stage*sdSlope;
        auto prescribed=[&](const Five &v){
            return v[0]+v[1]*a+v[2]*da+v[3]*extraSD+v[4]*sdSlope;
        };''')
    patch('-(j==5?m.ib:0.);','-(j==5?m.ib:0.)-(j==4?extraSD:0.);')
    patch('l[j]*delta[j]*da;', 'l[j]*(delta[j]*da+(j==4?sdSlope:0.));')
    patch('for(int j=0;j<n;++j)for(int k=0;k<n;++k)z.i[j]+=inv[j][k]*w[k];',
          '''for(int j=0;j<n;++j)w[j]-=prescribed(force[j]);
        for(int j=0;j<n;++j)for(int k=0;k<n;++k)z.i[j]+=inv[j][k]*w[k];''')
    patch('double e=ref-m.pick;', '''m.pre+=prescribed(obs[0]);m.post+=prescribed(obs[1]);
        m.pick+=prescribed(obs[2]);m.tap+=prescribed(obs[3]);
        if(observe)for(int j=0;j<M;++j){
            m.v[j]=m.u[0]+prescribed(obs[4+j]);
            for(int k=0;k<n;++k)
                m.v[j]+=wires[j][0][k]*x.i[k]+wires[j][1][k]*z.i[k];
        }
        double e=ref-m.pick;''')
    patch('da,hs,s);','da,hs,s,h*.5,false);',2)
    patch('da,hs,end);','da,hs,end,h);')
    if 'x.i=base;' in src:
        patch('x.i[3]+=base[4];','x.i[3]+=base[4]+base[16];')
        patch('for(int j:{1,2,3,5})x.i[0]+=x.i[j];',
              'for(int j=1;j<n;++j)if(!on_card(j))x.i[0]+=x.i[j];')
        patch('double initial=ref+bias;','double initial=ref+bias-obs[2][0];')
        patch('if(j==4)x.v[j]=x.v[3];','if(on_card(j))x.v[j]=x.v[3];\n                x.v[j]-=force[j][0];')
        patch('x.i[0]-=half;','if(cff>0)x.feed+=(obs[2][0]-obs[3][0])*feedback_scale;\n        x.i[0]-=half;')
    return src


def startup():
    src=core(ramp.code())
    old='e.pre,e.post,e.u[0],e.u[5],e.u[6],e.u[7]'
    new=old+',e.u[8],e.u[9],e.u[10],e.u[11]'
    bus='e.u[1],e.u[2],e.u[3]'
    plus=bus+',e.u[12],e.u[13],e.u[14],e.u[15],e.v[K_cpu],e.v[K_host],e.v[K_ref],e.v[K_sense],e.v[K_sense202],e.v[K_comp]'
    h.check(src.count(old)==2 and src.count(bus)==1,'startup observers')
    return src.replace(old,new).replace(bus,plus).replace('const double src=max({'+new+'});',
                      'const double src=max({'+new+','+plus+'});')


def motion(collapsed=False):
    src=core(wave.source(),collapsed)
    def patch(old,new):
        nonlocal src
        h.check(src.count(old)==1,old)
        src=src.replace(old,new)
    patch('struct Sample{array<double,M> v{};', 'struct Sample{array<double,M> v{};Vec ic{};')
    patch('z.v[j]=ic/c[j];','m.ic[j]=ic;z.v[j]=ic/c[j];')
    patch('Vec lo{},hi{};','Vec lo{},hi{},ipeak{},i2{};double observed=0.;')
    patch('lo[j]=min({lo[j],startv.u[j],endv.u[j]});','''lo[j]=min({lo[j],startv.u[j],endv.u[j]});
                        ipeak[j]=max({ipeak[j],abs(startv.ic[j]),abs(endv.ic[j])});
                        i2[j]+=.5*h*(startv.ic[j]*startv.ic[j]+endv.ic[j]*endv.ic[j]);''')
    patch('peak=max(peak,x.i[0]);','observed+=h;peak=max(peak,x.i[0]);')
    # Avoid a signed shift when a nonmodulated test label contains digits.
    patch('double modulation;', 'double modulation;\n        if(amplitude==0.)mode=0;')
    patch('double nextSample=first-10;', '''array<double,M> mn{},mx{};
        mn.fill(1000.);mx.fill(-1000.);
        double gRef=0.,gCard=0.,gVin=0.,g810=0.,g811=0.,direct=-99.,critLead=-99.,gMax=-99.;
        double nextSample=first-10;''')
    for side in ('startv','endv'):
        src=src.replace(side+'.u[3]',side+'.v[K_ref]').replace(side+'.u[4]',side+'.v[K_mon]')
    src=src.replace('x.i[4]', '(x.i[4]+x.i[16])')
    patch('prelo=min({prelo,startv.pre,endv.pre});','''prelo=min({prelo,startv.pre,endv.pre});
                    for(int j=0;j<M;++j){
                        mn[j]=min({mn[j],startv.v[j],endv.v[j]});
                        mx[j]=max({mx[j],startv.v[j],endv.v[j]});
                    }
                    for(const Sample* y:{&startv,&endv}){
                        const auto &q=y->v;
                        gRef=max(gRef,abs(q[K_ga]-q[K_gr]));
                        gCard=max(gCard,abs(q[K_ga]-q[K_gc]));
                        gVin=max(gVin,abs(q[K_ga]-q[K_gv]));
                        g810=max(g810,abs(q[K_ga]-q[K_g810]));
                        g811=max(g811,abs(q[K_ga]-q[K_g811]));
                        direct=max({direct,abs(q[K_ref]-q[K_card]),abs(y->u[3]-q[K_card])});
                        gMax=max({gMax,abs(q[K_cpu]-q[K_card]),abs(q[K_host]-q[K_card])});
                        critLead=max(critLead,max({q[K_cpu],q[K_host],y->u[3]})-q[K_ref]+q[K_mon]-q[K_card]);
                    }''')
    patch('for(int j=0;j<5;++j)out', 'for(int j=0;j<4;++j)out')
    patch("out<<','<<branch", "out<<','<<mn[K_card]<<','<<mx[K_card]<<','<<branch")
    outputs=['C803',*(r.CAP[8:]),'p_cpu','p_host','p_ref','p_mon','p_card','p_sense','p_sense202','p_ga','p_gr','p_gc','p_gv','p_comp','p_g810','p_g811']
    h.check(len(outputs)==10+len(r.READ),'extra output count')
    names=','.join(x+y for x in outputs for y in ('_lo','_hi'))
    names+=','+','.join(x+y for x in r.CAP for y in ('_peak_A','_rms_A'))
    patch('c179hi\\n";','c179hi,'+names+',gRef,gCard,gVin,g810,g811,ref_gap,cpu_gap,extra_gap\\n";')
    patch("<<hi[7]<<'\\n';", r"""<<hi[7];
        out<<','<<lo[4]<<','<<hi[4];
        for(int i=8;i<n;++i)out<<','<<lo[i]<<','<<hi[i];
        for(int i=0;i<M;++i)out<<','<<mn[i]<<','<<mx[i];
        for(int i=0;i<n;++i)out<<','<<ipeak[i]<<','<<sqrt(i2[i]/observed);
        out<<','<<gRef<<','<<gCard<<','<<gVin<<','<<g810<<','<<g811<<','<<direct<<','<<gMax<<','<<critLead<<'\n';""")
    return src

