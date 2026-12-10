// Eight-neighbour routing with a through-via option. All geometry checks use the caller's masks.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <limits>
#include <queue>
#include <vector>
extern "C" int route(int nx,int ny,const uint8_t* ok,const uint8_t* vias,int sx,int sy,int sm,int ex,int ey,int em,float via_cost,int* result,int capacity) {
    struct Item { float f, g; int pos; bool operator<(const Item& b)const{return f>b.f;} };
    int area=nx*ny,count=area*4;
    auto index=[&](int x,int y,int z){return x+nx*y+area*z;};
    auto h=[&](int x,int y,int z){int dx=std::abs(x-ex),dy=std::abs(y-ey);return float(std::max(dx,dy)+.41421356*std::min(dx,dy)+((em&(1<<z))?0:via_cost));};
    std::priority_queue<Item> q;std::vector<float> distances(count,std::numeric_limits<float>::infinity());std::vector<int> parent(count,-1);
    for(int z=0;z<4;z++)if((sm&(1<<z)) && ok[index(sx,sy,z)]){int pos=index(sx,sy,z);distances[pos]=0;q.push({h(sx,sy,z),0,pos});}
    while(!q.empty()){
        auto item=q.top();q.pop();int i=item.pos;if(item.g>distances[i])continue;
        int z=i/area,x=i%nx,y=i%area/nx;
        if(x==ex && y==ey && (em&(1<<z))){std::vector<int> path;for(;i!=-1;i=parent[i])path.push_back(i);if((int)path.size()>capacity)return -1;std::reverse(path.begin(),path.end());std::copy(path.begin(),path.end(),result);return path.size();}
        auto visit=[&](int xx,int yy,int zz,float cost){int j=index(xx,yy,zz);float g=item.g+cost;if(ok[j] && g<distances[j]){distances[j]=g;parent[j]=i;q.push({g+h(xx,yy,zz),g,j});}};
        for(int dx=-1;dx<=1;dx++)for(int dy=-1;dy<=1;dy++){
            int xx=x+dx,yy=y+dy;if(!(dx||dy)||xx<0||yy<0||xx>=nx||yy>=ny)continue;
            if(dx&&dy&&(!ok[index(xx,y,z)]||!ok[index(x,yy,z)]))continue;
            visit(xx,yy,z,(dx&&dy?1.41421356f:1.f)*(z==1?1.15f:1.f));}
        if(vias[x+nx*y])for(int zz=0;zz<4;zz++)if(zz!=z)visit(x,y,zz,via_cost);
    }return 0;
}
