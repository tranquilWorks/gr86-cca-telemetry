// Multi-source search over all accessible points on two native copper islands.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <queue>
#include <vector>
static int search_islands(int nx,int ny,const uint8_t* open,const uint8_t* via,
        const int32_t* start,int ns,const int32_t* goal,int ng,float via_cost,int32_t* out,const uint8_t* track_cost,const uint8_t* drill_cost){
    if(!ns||!ng)return 0;
    const int cells=nx*ny,total=4*cells;
    std::vector<int> parent(total,-1);std::vector<float> dist(total,std::numeric_limits<float>::infinity());
    std::vector<uint8_t> end(total);
    int x0=nx,x1=0,y0=ny,y1=0;unsigned layers=0;
    for(int i=0;i<ng;i++){int v=goal[i],x=v%nx,y=v/nx%ny;x0=std::min(x0,x);x1=std::max(x1,x);y0=std::min(y0,y);y1=std::max(y1,y);layers|=1u<<(v/cells);end[v]=1;}
    auto heuristic=[&](int v){int x=v%nx,y=v/nx%ny,dx=std::max({0,x0-x,x-x1}),dy=std::max({0,y0-y,y-y1});return std::max(dx,dy)+.41421f*std::min(dx,dy)+(layers&(1u<<(v/cells))?0:via_cost);};
    struct Item{float f,g;int v;bool operator<(const Item& b)const{return f>b.f;}};
    std::priority_queue<Item> q;
    for(int i=0;i<ns;i++){int v=start[i];if(open[v]){dist[v]=0;q.push({heuristic(v),0,v});}}
    while(!q.empty()){
        auto t=q.top();q.pop();int v=t.v;if(t.g>dist[v])continue;
        if(end[v]){int n=0;for(int i=v;i!=-1;i=parent[i])out[n++]=i;std::reverse(out,out+n);return n;}
        int x=v%nx,y=v/nx%ny,l=v/cells;
        auto visit=[&](int j,float g){g+=t.g;if(track_cost)g+=track_cost[j];if(open[j]&&g<dist[j]){parent[j]=v;dist[j]=g;q.push({g+heuristic(j),g,j});}};
        for(int dx=-1;dx<=1;dx++)for(int dy=-1;dy<=1;dy++){
            if((!dx&&!dy)||x+dx<0||x+dx>=nx||y+dy<0||y+dy>=ny)continue;
            if(dx&&dy&&(!open[v+dx]||!open[v+dy*nx]))continue;
            visit(v+dx+dy*nx,(dx&&dy?1.414214f:1.f)*(l==1?1.15f:1.f));
        }
        if(via[v%cells])for(int k=0;k<4;k++)if(k!=l)visit(v%cells+k*cells,via_cost+(drill_cost?drill_cost[v%cells]:0));
    }
    return 0;
}

extern "C" int connect_islands(int nx,int ny,const uint8_t* open,const uint8_t* via,
        const int32_t* start,int ns,const int32_t* goal,int ng,float via_cost,int32_t* out){
    return search_islands(nx,ny,open,via,start,ns,goal,ng,via_cost,out,nullptr,nullptr);
}
extern "C" int connect_with_obstructions(int nx,int ny,const uint8_t* open,const uint8_t* via,
        const int32_t* start,int ns,const int32_t* goal,int ng,float via_cost,int32_t* out,
        const uint8_t* track_cost,const uint8_t* drill_cost){
    return search_islands(nx,ny,open,via,start,ns,goal,ng,via_cost,out,track_cost,drill_cost);
}
