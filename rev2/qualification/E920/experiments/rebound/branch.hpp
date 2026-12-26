// Private controls for a PG-only event during or after switch-on.
// Units: A, V, ohms, microseconds, microfarads, microcoulombs, microjoules.
#include <unistd.h>
#include <sys/wait.h>
#include <fstream>
#include <iomanip>
#include <string>
#include <stdexcept>
#include <vector>
#include <cmath>
#include <algorithm>

struct Scenario {
    int idx=0,attempt=0;
    double age=0,hold=0,gap=0,lag=0,charge=0,extra=0,inspect=0;
};

struct Events {
    std::vector<Scenario> stimuli;
    std::string dest;
    unsigned at=0;
    bool child=false;
    double start=0,impulse=0,ending=0,ceiling=0,request=0,opening=0;
    double oldLevel=0,pre=0,before=0,deadline=0,logic=0;
    double r415=0,c408=0,c411=0,e408=0,e411=0,l411=0,quiescent=0,triangle=0;
    double high=0,highTime=0,winding=0,low=1e9,oldLoad=0,demand=0,demandTime=0;
    double minX=1e9,minY=1e9,maxY=0,guard=1e9,pin=1e9,restored=1e9,um=1e9,gnss=1e9;
    double peak415=0,peak151=0,peak175=0,e128=0,e151=0,e175=0,loss=0;
    double injected=0,sdQ=0,onDuration=0,residual=0,cycle=0,maxCycle=0;
    double analog=1e9,raw128=0,off=0,cuts=0,floors=0,blocks=0,startingX=0,startingY=0;
    double pg415=1e9,lateV=1e9,doneV=1e9,lastbelow=-1;
    Scenario spec;

    void read(const std::string& folder) {
        dest=folder+"/measure";
        std::ifstream in(folder+"/plan");
        if(!(in>>r415>>c408>>c411>>e408>>e411>>l411>>quiescent>>triangle))
            throw std::runtime_error("prehistory missing");
        Scenario item;
        while(in>>item.idx>>item.attempt>>item.age>>item.hold>>item.gap>>item.lag
                 >>item.charge>>item.extra>>item.inspect)stimuli.push_back(item);
        if(!in.eof()||stimuli.empty())throw std::runtime_error("trigger plan");
    }

    // At most one child runs at once. Each starts from an unmodified,
    // time-resolved prehistory. Children never advance a retry counter.
    void open(int attempt,double lastOn,double t,double T,double initial,double C,
              double latency,double width,double reserve,double planned) {
        if(child || attempt<0)return;
        while(at<stimuli.size()){
            spec=stimuli[at];
            if(attempt<spec.attempt || t-lastOn+T<=spec.age)return;
            if(attempt!=spec.attempt || t-lastOn>spec.age+1e-5 || spec.age+spec.inspect>=planned)
                throw std::runtime_error("launch crossed in skipped time");
            ++at;
            const auto pid=fork();
            if(pid<0)throw std::runtime_error("branch");
            if(!pid){
                child=true; pre=initial; start=lastOn+spec.age;
                impulse=start+spec.gap+spec.lag;
                ending=impulse+spec.charge/spec.extra;
                request=start+spec.hold;
                opening=lastOn+latency;
                oldLevel=C*3.46/width; deadline=opening+width;
                ceiling=start+spec.inspect;
                logic=reserve;
                break;
            }
            int stat=0;
            if(waitpid(pid,&stat,0)!=pid || !WIFEXITED(stat)||WEXITSTATUS(stat)!=0)
                throw std::runtime_error("branch failed");
        }
        if(!child && at==stimuli.size())_exit(0);
    }

    static double portion(double begin,double end,double a,double b){
        return std::max(0.,std::min(end,b)-std::max(begin,a));
    }

    // Before the switch cuts, keep both the card's load and the actual
    // charging segment. After that instant retain the CPU and the 100 uA
    // isolated current. No credit for loss of the analog port, U121 PG
    // pull current or 3.6 mA SD branch. Integrate edges across substeps.
    template<typename C>
    void demand_step(const C& c,double time,double h,double backup,double digitalSocket,
                     double& digitalLoad,double& charger){
        if(!child||time+h<=start)return;
        double end=time+h, from=std::max(time,start);
        const double exposure=end-from;
        double off=portion(from,end,request,ceiling+5.);
        double held=exposure-off;
        const double cond=portion(from,std::min(end,request),opening,deadline);
        const double rebound=portion(from,end,impulse,ending);
        const double charging=cond*oldLevel;
        sdQ+=charging; onDuration+=held;
        const double dose=spec.extra*rebound;
        injected+=dose;
        const double post=quiescent*portion(from,end,start+spec.gap,ceiling+5.)+dose;
        const double change=post-backup*exposure;
        charger=backup+change/h;
        digitalLoad+=change/h;
        // Input charge is energy divided by conversion efficiency and
        // the lower local voltage. Match the existing 4.55 V after cut.
        const double transfer=3.46/c.eff;
        const double initial=transfer*digitalSocket/c.yv;
        const double active=transfer*((.655+logic)*held+charging)/c.yv;
        const double rest=transfer*(.4751+logic)*off/4.55;
        digitalLoad+=(active+rest-initial*exposure)/h;
        if(off>1e-9)digitalLoad-=(.655-.4751)/(.655+logic)*
                              c.rpulse(end-off,off)*off/h;
    }

    void write(double when,int pulses,int short_pairs,int loose) const {
        std::ofstream f(dest,std::ios::app);
        f<<std::setprecision(16)<<spec.idx;
        for(double v:{start,pre,high,highTime,winding,low,oldLoad,demand,demandTime,minX,minY,maxY,
                      guard,pin,restored,um,gnss,peak415,peak151,peak175,e128,e151,e175,loss,injected,
                      sdQ,onDuration,residual,maxCycle,when-start,double(pulses),double(short_pairs),
                      double(loose),analog,raw128,off,cuts,floors,blocks,startingX,startingY,pg415,lateV,doneV,lastbelow})f<<","<<v;
        f<<"\n";f.flush();_exit(f?0:1);
    }
} branch;
