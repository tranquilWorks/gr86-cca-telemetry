"""Measure socket-vs-logic skew and the differential seen by U804B.
Reuse switched trajectories without altering controller or switching equations.
"""
import sys
from check import BASE
sys.path.insert(0,str(BASE.parent/"auxiliary"))

POLES=(.08,.48,.82,1.10,1.50,1.70,2.10,3.60,4.25,4.35,5.10,7.50,8.90)


def instrument(src):
    def add(a,b):
        nonlocal src
        if src.count(a)!=1:raise RuntimeError(a)
        src=src.replace(a,b)
    add('double nextSample=first-10;','''double nextSample=first-10;
        double gapMax=-9,ref_min=99,ref_raw=99,ref_life=99,ref_cond=99,ref_severe=99,legacy=99,imax=-9,tc=0;
        double vf[3]={},vc[3]={};
        double trial[13]={},lat[13],off[13],delta[13],minimum[13];
        double rc[]={.08,.48,.82,1.10,1.50,1.70,2.10,3.60,4.25,4.35,5.10,7.50,8.90};
        for(int i=0;i<13;++i){
            trial[i]=x.v[3];lat[i]=99;off[i]=99;delta[i]=0;minimum[i]=99;
        }
        for(int i=0;i<3;++i){vf[i]=x.v[3];vc[i]=x.v[4];}
    ''')
    add('                if(t>=first-25.){','''                for(int i=0;i<3;++i){
            double tf[]={.04,.1,.22},tc[]={.022,.11,.22};
            vf[i]+=h/tf[i]*(.5*(startv.u[3]+endv.u[3])-vf[i]);
            vc[i]+=h/tc[i]*(.5*(startv.u[4]+endv.u[4])-vc[i]);
        }
        for(int z=0;z<13;++z)
            trial[z]+=h/(rc[z]+.5*h)*(.5*(startv.u[3]+endv.u[3])-trial[z]);
        if(t>=first-25.){
            double f=*max_element(vf,vf+3),c=*min_element(vc,vc+3);
            auto spare=[](double v,double sd,double age){
                double hi=.001125+age;
                return sd/(1.+(40700*(1+hi)+.30)/(10000*(1-.00135)-.05))
                  -v/(1.+(33200*.997875+10000*.99865-.15)/(10000*1.00135+.05))-.005;
            };
            gapMax=max(gapMax,startv.u[3]-startv.u[4]);
            if(spare(f,c,.006)<ref_min){ref_min=spare(f,c,.006);tc=rel;}
            double h40700=40700*1.003125+.15;
            double l43200=33200*.996875+10000*.99765-.20;
            double l10k=10000*.99765-.05;
            double h10000=10000*(1+.0001+.00025+.002)+.05;
            ref_life=min(ref_life,c/(1+h40700/l10k)-f/(1+l43200/h10000)-.005);
            // Dynamic misregistration at both U804B edges. Charge
            // lag on SD can make the falling edge falsely favorable.
            double lead=max(0.,*max_element(vc,vc+3)-startv.u[4]);
            // Independent +/-6250ppm and 0.30 ohm on both 0603
            // monitor tops include the 10 ppm/K, 125 K and 4500 ppm
            // pressure cases. Each leg reaches its own adverse sign.
            double bmin=1+(40700*.99375-.30)/(10000*1.00235+.05);
            double refmax=1+(33200*1.00625+10000*1.00235+.35)/(10000*.99765-.05);
            for(int z=0;z<13;++z){
                double diverging=40700*1.00625+.30;
                double dvlo=(trial[z]/refmax-.005)*bmin;
                lat[z]=min(lat[z],c/(1+diverging/l10k)-trial[z]/(1+(33200*.99375+10000*.99765-.35)/h10000)-.005);
                off[z]=min(off[z],.30-startv.u[3]+dvlo-lead);
                delta[z]=max(delta[z],startv.u[3]-trial[z]);
                minimum[z]=min(minimum[z],trial[z]);
            }
            ref_raw=min(ref_raw,spare(startv.u[3],startv.u[4],.006));
            // Retain the predecessor's 1% opposed drift as an explicit
            // control and stress the 40.7k leg at an extra 3% as well.
            double old=c/(1.+(36500*1.014125+.05)/(4990*.998275-.05))
                  -f/(1.+(36500*.985875-.05)/(4700*1.00135+.05))-.005;
            legacy=min(legacy,old);
            ref_cond=min(ref_cond,spare(f,c,.030));
            ref_severe=min(ref_severe,spare(f,c,.060));
            imax=max(imax,x.i[4]);''')
    add('<<plateau_high<<','<<plateau_high<<\',\'<<gapMax<<\',\'<<ref_min<<\',\'<<ref_life<<\',\'<<ref_raw<<\',\'<<legacy<<\',\'<<ref_severe<<\',\'<<ref_cond<<\',\'<<imax<<\',\'<<tc<<')
    add('plateau_high_V','plateau_high_V,gap,ref_min,ref_life,ref_raw,legacy,ref_severe,ref_cond,imax,tcond')
    columns=[(k,j) for j in range(len(POLES)) for k in ("lat","off","delta","minimum")]
    add("imax,tcond","imax,tcond,"+",".join(k+str(j) for k,j in columns))
    add("<<tc<<","<<tc"+''.join("<<','<<"+k+"["+str(j)+"]" for k,j in columns)+"<<")
    return src


