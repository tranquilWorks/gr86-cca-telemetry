// Distance and predecessor from every legal cell to the requested existing copper.
#include <algorithm>
#include <cstdint>
#include <functional>
#include <limits>
#include <queue>
#include <utility>
#include <vector>

extern "C" void field(int nx,int ny,const uint8_t* open,const uint8_t* via,
        const uint8_t* targets,float via_cost,float* distance,int32_t* parent) {
    const int cells=nx*ny,total=cells*4;
    std::fill(distance,distance+total,std::numeric_limits<float>::infinity());
    std::fill(parent,parent+total,-1);
    using Item=std::pair<float,int>;
    std::priority_queue<Item,std::vector<Item>,std::greater<Item>> queue;
    for(int i=0;i<total;++i) if(targets[i]&&open[i]){
        distance[i]=0; parent[i]=i; queue.emplace(0,i);
    }
    while(!queue.empty()){
        const auto [cost,i]=queue.top(); queue.pop();
        if(cost>distance[i])continue;
        int x=i%nx,y=i/nx%ny,layer=i/cells;
        auto visit=[&](int j,float step){
            if(open[j]&&cost+step<distance[j]){
                distance[j]=cost+step; parent[j]=i; queue.emplace(distance[j],j);
            }
        };
        for(int dx=-1;dx<=1;dx++)for(int dy=-1;dy<=1;dy++){
            if((dx==0&&dy==0)||x+dx<0||x+dx>=nx||y+dy<0||y+dy>=ny)continue;
            if(dx&&dy&&(!open[i+dx]||!open[i+dy*nx]))continue;
            visit(i+dx+dy*nx,dx&&dy?1.414214f:1.f);
        }
        if(via[i%cells])for(int l=0;l<4;l++)if(layer!=l)visit(i%cells+l*cells,via_cost);
    }
}
