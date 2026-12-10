// Combine every fitted compensation profile with each independent output-network corner.
// The Python driver writes the complex controller response and native passive values.
#include <algorithm>
#include <array>
#include <cmath>
#include <complex>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <string>
#include <vector>

using Z = std::complex<double>;
constexpr int bins = 321, profiles = 32;
using Spectrum = std::array<double,bins>;
struct Branch {double c, esr, esl, resistor, lead;};
struct Margin {
    double phase=999, gain=999, unity=0;
    int crossings=0;
};
double unwrap(double phase, double prev) {
    while(phase-prev>180) phase-=360;
    while(phase-prev<-180) phase+=360;
    return phase;
}
Margin measure(const Spectrum &x, const Spectrum &angle, const Spectrum &frequency,
               const Spectrum &controller, const Spectrum &controller_angle) {
    Margin m;
    double last=x[0]+controller[0];
    double previous=unwrap(angle[0]+controller_angle[0],0);
    for (int i=1;i<bins;i++) {
        double mag=x[i]+controller[i];
        double phase=unwrap(angle[i]+controller_angle[i],previous);
        if ((mag>=0)!=(last>=0)) {
            double a=-last/(mag-last);
            double pm=180+previous+a*(phase-previous);
            if(pm<m.phase) {m.phase=pm;m.unity=frequency[i-1]*std::pow(frequency[i]/frequency[i-1],a);}
            ++m.crossings;
        }
        if ((phase>=-180)!=(previous>=-180)) {
            double a=(-180-previous)/(phase-previous);
            m.gain=std::min(m.gain,-(last+a*(mag-last)));
        }
        last=mag;previous=phase;
    }
    if(!m.crossings) m.phase=-180;
    return m;
}
int main(int argc,char **argv) {
    if(argc!=5 && argc!=8) return 2;
    double low_sw=argc==8?std::stod(argv[5]):.035;
    double high_sw=argc==8?std::stod(argv[6]):.20;
    double gain_scale=argc==8?std::stod(argv[7]):1.;
    if (low_sw<=0 || high_sw<low_sw || gain_scale<=0) return 2;
    std::ifstream response(argv[1]), val(argv[2]);
    std::ofstream out(argv[3]);
    int mode=std::stoi(argv[4]); // 0 named separate dampers, 1 common damper, 2 common restricted range
    Spectrum f{}; std::array<Spectrum,profiles> g{},angle{};
    double real,imag;
    for(int k=0;k<profiles;k++) for(int i=0;i<bins;i++) {
        if(!(response>>f[i]>>real>>imag))return 3;
        Z z(real,imag);g[k][i]=20*std::log10(abs(z));angle[k][i]=arg(z)*180/M_PI;
    }
    double inductance,shunt,bulk,ceramic,gps,aux,reservoir,damper;
    if(!(val>>inductance>>shunt>>bulk>>ceramic>>gps>>aux>>reservoir>>damper))return 3;
    std::vector<Branch> branches;
    std::vector<double> branchScale=mode==0?std::vector<double>{.980625,1.019375}:std::vector<double>{1};
    std::vector<double> branchLead=mode==0?std::vector<double>{.5,5}:std::vector<double>{0};
    std::vector<double> esrs=mode==2?std::vector<double>{.010,.040,.12}:std::vector<double>{0,.010,.040,.12};
    for(double c:{bulk*160/220,bulk*1.2})for(double e:esrs)for(double l:{15.,100.})
    for(double r:branchScale)for(double lead:branchLead)branches.push_back({c,e,l,r,lead});
    auto commonScale=mode==0?std::vector<double>{1}:std::vector<double>{.980625,1.019375};
    auto commonLead=mode==1?std::vector<double>{.5,5}:std::vector<double>{0};
    std::vector<std::array<Z,bins>> branch_y(branches.size());
    for(size_t j=0;j<branches.size();j++)for(int i=0;i<bins;i++) {
        auto b=branches[j];Z s(0,2*M_PI*f[i]);
        branch_y[j][i]=1./(b.esr+(mode==0?damper*b.resistor:0.)+s*(b.esl+b.lead)*1e-9+1./(s*b.c));
    }
    out<<std::setprecision(10)<<"C1_F,ESR1_ohm,ESL1_nH,R1_scale,lead1_nH,C2_F,ESR2_ohm,ESL2_nH,R2_scale,lead2_nH,L_scale,DCR_ohm,Rsw_ohm,ceramic_scale,bank,load_S,common_R_scale,common_L_nH,failed_profiles,min_phase_deg,phase_profile,unity_Hz,min_gain_dB,gain_profile\n";
    Spectrum mag{},ph{};long long rows=0,fail=0;
    double lowest=999,lowest_gain=999;
    for(size_t l=0;l<branches.size();l++)for(size_t r=l;r<branches.size();r++)
    for(double lf:{.72,1.2})for(double dcr:{.02775,.05518})for(double sw:{low_sw,high_sw})
    for(double cf:{.35,1.10})for(int bank:{0,1})for(double load:{0.,.99/4.9})
    for(double common:commonScale)for(double lead:commonLead) {
        for(int i=0;i<bins;i++) {
            Z s(0,2*M_PI*f[i]),poly=branch_y[l][i]+branch_y[r][i];
            if(mode!=0)poly=1./(damper*common+s*lead*1e-9+1./poly);
            Z y=s*ceramic*cf+poly+1./(.1+1./(s*gps*cf))+1./(.1+1./(s*aux*cf));
            if(bank)y+=1./(.15+1./(s*reservoir));
            Z plant=15.*gain_scale/(1.+(s*inductance*lf+dcr+shunt+sw)*(y+load));
            mag[i]=20*std::log10(abs(plant));ph[i]=arg(plant)*180/M_PI;
        }
        double pm=999,gm=999,fc=0;int kp=0,kg=0,bad=0;
        for(int k=0;k<profiles;k++){
            Margin m=measure(mag,ph,f,g[k],angle[k]);
            if(m.phase<pm){pm=m.phase;kp=k;fc=m.unity;}
            if(m.gain<gm){gm=m.gain;kg=k;}
            bad+=m.phase<45||m.gain<6||m.crossings!=1;
        }
        for(size_t b:{l,r})out<<branches[b].c<<','<<branches[b].esr<<','<<branches[b].esl<<','<<branches[b].resistor<<','<<branches[b].lead<<',';
        out<<lf<<','<<dcr<<','<<sw<<','<<cf<<','<<bank<<','<<load<<','<<common<<','<<lead<<','<<bad<<','<<pm<<','<<kp<<','<<fc<<','<<gm<<','<<kg<<'\n';
        rows+=profiles;fail+=bad;lowest=std::min(lowest,pm);lowest_gain=std::min(lowest_gain,gm);
    }
    std::cout<<std::setprecision(14)<<rows<<' '<<fail<<' '<<lowest<<' '<<lowest_gain<<'\n';
    return !out;
}
