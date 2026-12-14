// Exercise the unchanged E6 interrupt queue with modeled comparator crossing times.
#include "edge_queue.h"
#include <cmath>
#include <cassert>
#include <iostream>
#include <algorithm>
int main() {
 double hz,duty,rise,fall; int line;
 std::cout<<"source_line,edges,cycles,drops,max_period_error_us,max_width_error_us\n";
 while(std::cin>>line>>hz>>duty>>rise>>fall){
  flex_input::EdgeQueue q; q.arm();
  double period=1e6/hz; double high=duty*period+fall-rise;
  assert(high>0 && high<period);
  double maxp=0,maxw=0; uint64_t prev=0;
  for(int c=0;c<256;c++){
   for(int j=0;j<2;j++){
    uint64_t t=uint64_t(UINT32_MAX)-10000+llround(period*c+(j?duty*period+fall:rise));
    q.push(t,!j);
    flex_input::Edge e;
    assert(q.pop(e) && e.level==!j && !e.droppedBefore && e.ordinal==unsigned(2*c+j));
    if(j)maxw=std::max(maxw,std::abs(double(e.timeUs-prev)-high));
    else {if(c)maxp=std::max(maxp,std::abs(double(e.timeUs-prev)-period));prev=e.timeUs;}
   }
  }
  assert(maxp<=1.00001 && maxw<=1.00001 && q.dropped()==0);
  std::cout<<line<<","<<q.observed()<<",256,"<<q.dropped()<<","<<maxp<<","<<maxw<<"\n";
 }
}
