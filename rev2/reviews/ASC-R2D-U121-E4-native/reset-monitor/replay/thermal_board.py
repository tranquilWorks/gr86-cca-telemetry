"""Estimate steady MOSFET mounting-base temperature rise on the four-layer CAD for specified cooling assumptions."""
import argparse,csv,json,math
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import splu

def run(a):
    d=json.loads((a.board/'geometry.json').read_text());pads=json.loads((a.board/'pads.json').read_text())
    z=json.loads(a.zones.read_text());pitch=a.pitch_mm;sub=16
    bounds=np.concatenate([np.asarray(p[0]) for p in d['outline']]);origin=np.floor(bounds.min(axis=0)/pitch)*pitch
    nx,ny=np.ceil((bounds.max(axis=0)-origin)/pitch).astype(int);size=(nx*sub,ny*sub)
    def image():return Image.new('L',size)
    def coords(xy):return [tuple(p) for p in np.rint((np.asarray(xy)-origin)*sub/pitch-.5).astype(int)]
    def polygons(dest,shapes):
        for outer,holes in shapes:
            if len(outer)<3:continue
            if not holes:ImageDraw.Draw(dest).polygon(coords(outer),fill=255);continue
            temp=image();pen=ImageDraw.Draw(temp);pen.polygon(coords(outer),fill=255)
            for hole in holes:
                if len(hole)>=3:pen.polygon(coords(hole),fill=0)
            dest.paste(255,mask=temp)
    def circle(pen,xy,radius,fill):
        pen.ellipse([*coords([np.asarray(xy)-radius])[0],*coords([np.asarray(xy)+radius])[0]],fill=fill)
    def frac(im):return np.asarray(im).reshape(ny,sub,nx,sub).mean((1,3))/255
    board=image();polygons(board,d['outline'])
    layers=[image() for _ in range(4)]
    for lay,net,shapes in z:polygons(layers[lay],shapes)
    drain={pads[ref]['pads'][-1][1]:ref for ref in ['Q121','Q122']};sources={}
    for net,ls,kind,r,points,uid in d['metal']:
        for l in ls:
            pen=ImageDraw.Draw(layers[l])
            if kind=='pad':polygons(layers[l],points)
            elif kind=='via':circle(pen,points[0],r,255)
            elif kind=='line':
                pen.line(coords(points),fill=255,width=max(1,round(2*r*sub/pitch)))
                for p in [points[0],points[-1]]:circle(pen,p,r,255)
        if uid in drain:
            assert kind=='pad' and ls==[3]
            im=image();polygons(im,points);sources[drain[uid]]=frac(im)
    barrels=np.zeros((ny,nx))
    for net,xy,r,nonplated in d['holes']:
        if not nonplated and net:
            x,y=np.floor((np.asarray(xy)-origin)/pitch).astype(int)
            if 0<=x<nx and 0<=y<ny:barrels[y,x]+=math.pi*((r+.018)**2-r*r)*1e-6
        circle(ImageDraw.Draw(board),xy,r,0)
        for layer in layers:circle(ImageDraw.Draw(layer),xy,r,0)
    area=frac(board);active=area>.05
    cu=np.array([frac(layer) for layer in layers]);w=np.array([.07,.035,.035,.07])*1e-3
    dielectric=np.array([.203,1.02,.203])*1e-3;spacing=dielectric+(w[1:]+w[:-1])*.5
    fill=np.array([dielectric[0]/2,(dielectric[0]+dielectric[1])/2,(dielectric[1]+dielectric[2])/2,dielectric[2]/2])
    # Thermal-only area-averaged in-plane sheets, through-board dielectric and plated barrel walls.
    sheet=390*w[:,None,None]*cu+.30*fill[:,None,None]*area
    ids=np.full((4,ny,nx),-1,dtype=int);count=active.sum();ids[:,active]=np.arange(4*count).reshape(4,count)
    ii=[];jj=[];xx=[]
    def edge(aa,bb,gg):
        valid=(aa>=0)&(bb>=0);aa=aa[valid];bb=bb[valid];gg=gg[valid]
        ii.extend([aa,bb,aa,bb]);jj.extend([aa,bb,bb,aa]);xx.extend([gg,gg,-gg,-gg])
    for ax in [1,2]:
        first=[slice(None)]*3;other=first.copy();first[ax]=slice(None,-1);other[ax]=slice(1,None);i,j=tuple(first),tuple(other)
        u,v=sheet[i],sheet[j];edge(ids[i],ids[j],2*u*v/np.maximum(u+v,1e-32))
    for l in range(3):edge(ids[l],ids[l+1],(.30*area*(pitch*1e-3)**2+390*barrels)/spacing[l])
    assert len(sources)==2 and z
    watts=np.zeros((4*count,2))
    for k,ref in enumerate(('Q121','Q122')):
        weights=sources[ref][active];assert weights.sum()>0;watts[ids[3][active],k]=weights/weights.sum()
    A=coo_matrix((np.concatenate(xx),(np.concatenate(ii),np.concatenate(jj))),shape=(4*count,4*count)).tocsc()
    def face_loss(h):
        diag=np.zeros(4*count);loss=h*(pitch*1e-3)**2*area[active]
        for face in (0,3):diag[ids[face][active]]=loss
        return diag
    from scipy.sparse import diags
    a.out.mkdir(parents=True,exist_ok=True);records=[]
    for h in a.h:
        sink=face_loss(h);m=A+diags(sink,format='csc');lu=splu(m,permc_spec='MMD_AT_PLUS_A')
        sol=lu.solve(watts);residual=np.abs(m@sol-watts).max()
        response=watts.T@sol;balance=sink@sol
        assert residual<1e-8 and np.max(np.abs(balance-1))<1e-6 and np.min(sol)>-1e-9 and abs(response[0,1]-response[1,0])<1e-7
        for i,r in enumerate(('Q121','Q122')):
            for j,src in enumerate(('Q121','Q122')):
                records.append(dict(pitch_mm=pitch,surface_h_W_m2K=h,observed_pad=r,unit_heat_source=src,
                                    pad_rise_K_per_W=response[i,j],unit_energy_balance_W=balance[j],max_residual_W=residual))
    with (a.out/'matrix.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(records[0]),lineterminator='\n');writer.writeheader();writer.writerows(records)
    (a.out/'mesh.json').write_text(json.dumps(dict(nodes=int(4*count),pitch_mm=pitch,raster_subdivisions=sub,area_mm2=float(area.sum()*pitch**2),
        heat_to_ambient_surfaces=2,copper_conductivity_W_mK=390,FR4_conductivity_W_mK=.30,barrel_plating_mm=.018,
        copper_thickness_mm=(w*1000).tolist(),dielectric_mm=(dielectric*1000).tolist(),native_zone_layer_records=len(z)),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('board','zones','out'):p.add_argument(k,type=Path)
    p.add_argument('--pitch-mm',type=float,default=1);p.add_argument('--h',type=float,nargs='+',default=[5,10,20]);run(p.parse_args())
