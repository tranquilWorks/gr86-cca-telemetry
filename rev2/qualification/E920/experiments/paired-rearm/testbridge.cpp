// Exercise the same factorization against a second assembly of the circuit.
#include <algorithm>
#include <cmath>
#include <fstream>
#include <iostream>
#include <iomanip>
#include <stdexcept>
#include <string>
struct Source{ double g,b; };
#include "bridge.hpp"
int main(){
    std::cin.exceptions(std::ios::badbit);
    int count;
    if(!(std::cin>>count) || count<=0)throw std::runtime_error("count");
    std::cout<<std::setprecision(17);
    while(count--){
        Bridge b;
        int steps;
        std::cin>>steps;
        for(auto& row:b.z)for(double& x:row)std::cin>>x;
        for(auto a:{b.c,b.r,b.l,b.voltage,b.current})for(int i=0;i<b.n;++i)std::cin>>a[i];
        std::cin>>b.sink;
        while(steps--){
            double h,total,gps,rs,v,ilo,ihi;
            if(!(std::cin>>h>>total>>gps>>rs>>v>>ilo>>ihi))throw std::runtime_error("arguments");
            Source y=b.form(h,total,gps);
            double drive=(v+rs*y.b)/(1.+rs*y.g);
            const double request=(v-drive)/rs;
            double source=std::clamp(request,ilo,ihi);
            if(source!=request)drive=(y.b+source)/y.g;
            double cap=b.advance(h,drive);
            std::cout<<drive<<' '<<source<<' '<<cap<<' '<<b.local<<' '<<b.gps<<' '<<b.shifted;
            for(double x:b.voltage)std::cout<<' '<<x;
            for(double x:b.current)std::cout<<' '<<x;
            std::cout<<'\n';
        }
    }
}
