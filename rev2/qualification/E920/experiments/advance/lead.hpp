// Supplemental state at the independent MR input. Times are microseconds.
// Leave primary PWM, winding, load, contact, retention and CT equations intact.
struct Lead {
    // 0 = X alone, 1 = protected VIN, 2 = split R125, 3 = direct HV at U123.1.
    int circuit=0,request=0;
    double rt=0,rb=0,ic=0,cs=0,tf=0,tr=0,low=0,high=0,
           por=0,valid=0,odVol=0,mdrop=0,mup=0,rmr=0,cmr=0,ileak=0,
           rp=0,rs=0,rd=0,offG=0,errG=0,drop=0,deep=0,slope=0,back=0,
           width=0,retry=0,budget=0,refLoad=0;
    bool sink=true,hold=true,local=false;
    double sense=0,vmr=0,elapsedLow=0,elapsedHigh=0,vsAge=0,mAge=0;
    double ga=0,go=0,y0=0,upDraw=0;
    double qOn=0,qTail=0,qAfter=0,qPost=0,qAbs=0,peakNeg=0,peakTail=0;
    double beforeOff=0,firstRet=-1,first100=-1,atMinusX=-1,atMinusY=-1;
    double odPeak=0,mrPeak=0,lowPeak=0,extraMax=0,loadPeak=0,extraMin=1.e6;
    double coldRise=-1,coldMR=-1,coldEdge=-1,coldDrop=1.e6,coldH=0,coldY=-1;
    double prevCold=0,preX=-1,preMR=-1,firstTrip=-1,firstEdge=-1,enFirst=-1,
           firstClamp=-1,preEdge=-1,preUV=-1,firstUV=-1,uvAgain=-1,preSense=-1,
           afterTrip=-1,afterEdge=-1,afterClamp=-1,vinMin=1.e6,vmrMin=1.e6;
    double rawLate=-1,rawDeep=-1,rawRestore=-1,rawCore=-1,rawSD=-1,
           rawX=-1,rawY=-1,first5=-1,first3=-1,firstRelease=-1;
    double lowMRTime=0,maxLowMR=0,vAtEdge=-1,gateAtEdge=-1,xAtClamp=-1,
           bAtClamp=-1,latePeak=0,minlogic=1.e6,retimed=-1,extraEnd=0,
           testDuration=0,firstMRIn=-1,lastDelta=-1,worstDelta=-99;
    int nEdges=0,nClamps=0,nWave=0,nCold=0;
    void load(ifstream& f){
        if(!(f>>circuit>>rt>>rb>>ic>>cs>>tf>>tr>>low>>high>>por>>valid>>odVol
            >>mdrop>>mup>>rmr>>cmr>>ileak>>rp>>rs>>rd>>offG>>errG
            >>request>>drop>>deep>>slope>>back>>width>>retry>>budget>>refLoad))
            throw runtime_error("additional monitor parameters");
        f>>ws;if(!f.eof())throw runtime_error("extra monitor parameters");
        if(!circuit){sink=false;hold=false;}
    }
    double command(double z,double vin,double start,bool &thermal){
        if(z<0||request==0)return vin;
        const double p=z-drop;
        if(p<0.)return start;
        const bool bounded=p<width || (retry>0.&&p>=width+retry&&p<2.*width+retry);
        if(request==1){thermal=bounded;return start;}
        if(request==2){local=bounded;return start;}
        // Pulsed or held protected supply. The chosen slopes apply at the
        // converter pins, after the automotive front end.
        const double a=(start-deep)/slope;
        const double z1=a+width;
        const double start2=z1+retry;
        if(p<a)return start-p*slope;
        const double rec=min(start,deep+back*max(0.,p-z1));
        if(retry<=0.||p<start2)return rec;
        const double s=min(start,deep+back*retry),turn=(s-deep)/slope;
        return p-start2<turn?s-(p-start2)*slope:
               min(start,deep+back*max(0.,p-start2-turn-width));
    }
    void path(double h,double &g,double &b){
        // Replace R125 with the series equivalent including actual input current.
        // The nodal storage uses the same backward step as the U123 reference.
        if(circuit==2) {
            ga=1./rt;
            go=ga+1./rb+cs/h;
            y0=sense*cs/h-ic;
            g+=ga*(1.-ga/go);
            b+=ga*y0/go;
        }else{
            g+=1./19100.;
            if(circuit==3){g+=cs/h;b+=sense*cs/h-ic;}
        }
        if(local)g+=1./50.;
    }
    // Advance a real input from protected VIN or the release network. The
    // falling comparator test is continued until the observed low interval
    // meets the full delay. Clamp logic tracks both state and loss of bias.
    void tick(double h,double at,double vin,double gate,bool up,double x,bool live){
        if(live){
            if(!up&&firstUV<0.){firstUV=at;preUV=vin;}
            if(up&&firstUV>=0.&&uvAgain<0.)uvAgain=at;
            if(gate<=.40&&firstRelease<0.)firstRelease=at;
        }
        if(!circuit)return;
        if(circuit==1){
            const double g=1./rt+1./rb;
            const double target=(vin/rt-ic)/g;
            sense=target+(sense-target)*exp(-g*h/cs);
        }else if(circuit==2)sense=(y0+ga*gate)/go;
        else sense=gate;
        vsAge=x>=valid?vsAge+h:0.;
        // A completed comparator recovery needs a valid supply throughout.
        const bool canRead=vsAge>=por;
        elapsedLow=sense<=low&&canRead?elapsedLow+h:0.;
        elapsedHigh=sense>=high&&canRead?elapsedHigh+h:0.;
        if(live&&!sink&&elapsedLow>0.&&firstTrip<0.){
            firstTrip=at;preEdge=vin;preSense=sense;
        }
        if(live&&sink&&elapsedHigh>0.&&afterTrip<0.)afterTrip=at;
        if(!sink&&(elapsedLow>=tf||!canRead)){
            sink=true;
            if(live&&firstEdge<0.){firstEdge=at;vAtEdge=vin;gateAtEdge=gate;}
            if(live)nEdges++;
        }
        if(sink&&elapsedHigh>=tr){
            sink=false;
            if(!live&&coldEdge<0.)coldEdge=at;
            if(live&&firstEdge>=0.&&afterEdge<0.)afterEdge=at;
        }
        // The transition delay includes charging or discharging the open
        // drain through its stated VOL. A separate RC models the MR load.
        const bool drive=sink&&x>=valid;
        double g=1./rmr,b=x/rmr-ileak;
        const double supply=max(0.,x+errG),vhold=odVol+offG;
        if(circuit==3){
            g+=1./rd;
            if(drive){g+=1./rs;b+=vhold/rs;}
            else {g+=1./(rp+rs);b+=supply/(rp+rs);}
        }
        const double target=b/g;
        vmr=target+(vmr-target)*exp(-g*h/cmr);
        if(drive&&circuit!=3)vmr=min(vmr,vhold);
        const double ipu=max(0.,(x-vmr)/rmr);
        const double ext=circuit==3?max(0.,drive?(supply-vhold)/rp:(supply-vmr)/(rp+rs)):0.;
        const double sinkLoad=drive?(circuit==3?ext+(vmr-vhold)/rs:ipu-ileak):0.;
        upDraw=ipu+ext;
        if(drive)lowPeak=max(lowPeak,vmr);
        odPeak=max(odPeak,sinkLoad);
        mrPeak=max(mrPeak,ipu);
        if(live&&drive&&vmr<=mdrop&&firstMRIn<0.)firstMRIn=at;
        lowMRTime=vmr<=mdrop&&x>=1.7?lowMRTime+h:0.;
        maxLowMR=max(maxLowMR,lowMRTime);
        if(vmr<=mdrop)mAge+=h;else mAge=0.;
        if(!hold&&mAge>=mrDelay){
            hold=true;
            if(live){
                nClamps++;
                if(firstClamp<0.){firstClamp=at;xAtClamp=x;bAtClamp=vmr;}
            }
        }
        if(hold&&vmr>=mup){
            hold=false;
            if(!live&&coldMR<0.)coldMR=at;
            if(live&&firstClamp>=0.&&afterClamp<0.)afterClamp=at;
        }
        if(live)vmrMin=min(vmrMin,vmr);
    }
    double mrDelay=0.;
    double burden(double x,bool clamp,double pull,double series,double bottom,
                  double capSense,double v0){
        // Include a rectangular sink stress in budget (A). All normal current
        // paths are also resolved independently, including the MR pullup.
        const double fixed=v0*norm(x/1.5);
        const double leg=clamp&&x>=1.7?x/pull:x/(pull+series+bottom);
        const double actual=leg+pos(x)/capSense+upDraw+fixed;
        const double draw=actual+(budget-refLoad)*norm(x/5.1);
        loadPeak=max(loadPeak,actual);
        extraMax=max(extraMax,draw);extraMin=min(extraMin,draw);
        return draw;
    }
    void inlet(bool live,double at,double v,double x,double y,double en,double u,
              bool pg,bool core,bool iso,bool mrHold,bool clamped,bool boot){
        if(!live){
            if(x>=1.72&&coldRise<0.)coldRise=at;
            if(clamped&&x>=1.72)coldDrop=min(coldDrop,en);
            if(!clamped&&coldH==0.)coldH=at;
            if(iso&&coldY<0.)coldY=at;
            if(clamped&&!prevCold)nCold++;
            prevCold=clamped;
            return;
        }
        if(preX<0.){preX=x;preMR=vmr;}
        vinMin=min(vinMin,v);
        if(v<6.73210997951&&rawLate<0.)rawLate=at;
        if(v<6.472934657162&&rawDeep<0.)rawDeep=at;
        if(v>=7.973&&rawLate>=0.&&rawRestore<0.)rawRestore=at;
        if(!pg&&first5<0.)first5=at;
        if(!core&&rawCore<0.)rawCore=at;
        if(en<.64&&enFirst<0.)enFirst=at;
        if(x<4.84&&rawX<0.)rawX=at;
        if(y<4.70&&rawY<0.)rawY=at;
        if(u<3.11605&&first3<0.)first3=at;
        if(!boot)minlogic=min(minlogic,u);
        if(boot&&x<1.7)extraEnd+=1.;
        if(mrHold&&clamped)latePeak=max(latePeak,x);
        testDuration=at;
    }
    void save(double h,double ts,double x,double y,double current,bool joined,bool tail,bool boot){
        const double negative=max(0.,-current);
        qAbs+=negative*h;
        if(!boot)beforeOff+=negative*h;
        if(joined)qOn+=negative*h;else if(tail)qTail+=negative*h;else qAfter+=negative*h;
        if(boot&&joined)qPost+=negative*h;
        if(negative>0.&&firstRet<0.){firstRet=ts;atMinusX=x;atMinusY=y;}
        if(negative>.1&&first100<0.)first100=ts;
        peakNeg=max(peakNeg,negative);
        if(!joined)peakTail=max(peakTail,negative);
    }
    void report(const string &folder)const{
        ofstream o(folder+"/advance.csv");
        o<<setprecision(15)
         <<"qJoined,qTail,qAfter,qPost,qTotal,peakNeg,peakTail,beforeRUN,firstRet,first100,atMinusX,atMinusY,"
         <<"odPeak,mrPeak,lowPeak,extraMax,loadPeak,extraMin,coldRise,coldMR,coldEdge,coldH,coldY,"
         <<"preX,preMR,tripFall,edgeFall,mrRecognized,ENearly,vinAtTrip,vinAtUV,uvOff,uvOn,senseAtTrip,"
         <<"tripRise,edgeRise,mrRestored,vinMin,vmrMin,rawLate,rawDeep,rawRestore,rawCore,rawX,rawY,first5,first3,"
         <<"uvUnder400,lowDwell,vinAtEdge,gateAtEdge,xAtClamp,mrAtClamp,minlogic,durationUS,MRLow,toggle,clamps,restarts,deltaLast,deltaWorst\n"
         <<qOn<<','<<qTail<<','<<qAfter<<','<<qPost<<','<<qAbs<<','<<peakNeg<<','<<peakTail<<','
         <<beforeOff<<','<<firstRet<<','<<first100<<','<<atMinusX<<','<<atMinusY<<','
         <<odPeak<<','<<mrPeak<<','<<lowPeak<<','<<extraMax<<','<<loadPeak<<','<<extraMin<<','
         <<coldRise<<','<<coldMR<<','<<coldEdge<<','<<coldH<<','<<coldY<<','
         <<preX<<','<<preMR<<','<<firstTrip<<','<<firstEdge<<','<<firstClamp<<','<<enFirst<<','
         <<preEdge<<','<<preUV<<','<<firstUV<<','<<uvAgain<<','<<preSense<<','
         <<afterTrip<<','<<afterEdge<<','<<afterClamp<<','<<vinMin<<','<<vmrMin<<','
         <<rawLate<<','<<rawDeep<<','<<rawRestore<<','<<rawCore<<','<<rawX<<','<<rawY<<','
         <<first5<<','<<first3<<','<<firstRelease<<','<<maxLowMR<<','<<vAtEdge<<','<<gateAtEdge<<','
         <<xAtClamp<<','<<bAtClamp<<','<<minlogic<<','<<testDuration<<','<<firstMRIn<<','
         <<nEdges<<','<<nClamps<<','<<nWave<<','<<lastDelta<<','<<worstDelta<<'\n';
        if(!o)throw runtime_error("advance results");
    }
};

