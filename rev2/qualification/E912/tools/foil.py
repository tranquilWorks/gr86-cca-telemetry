"""C1401 impedance control. Resolve the plotted branch after subtracting terminals.

Ohmic foil resistance only. A controlled stack, etch microsection and fitted
AC impedance are separate acceptance requirements. Units are mm, mOhm and A.
"""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json,math,os
from zipfile import ZipFile
import shapely as sh
from sheet import work,pad,net,GerberFile,object_shape,raster,profile,HOME
from results import output,table,require,read

geo=json.loads((work/"geometry.json").read_text())
with ZipFile(HOME/"checks/plots-HOLD.zip") as z:
    def film(ext):
        name,=[f for f in z.namelist() if f.endswith(ext)]
        a=GerberFile.from_string(z.read(name).decode()).objects
        require(all(e.polarity_dark for e in a),"positive film")
        return a
    F,B,G=map(film,(".gtl",".gbl",".g1"))
lands={pad(q):q for p in (F,B) for q in p if pad(q)}
signal=(63.82,-24.24)
ground=(61.02,-23.79)
ep=[(46.35,-24.50),(47.65,-24.50),(46.35,-28.50),(47.65,-28.50)]
vias={(v["xy"][0],-v["xy"][1]):v for v in geo["v"]}
for pos in [signal,ground]+ep:
    q=vias[pos]
    require(q["n"]==("5V_SOURCE" if pos==signal else "GND") and q["d"]==(.2 if pos in ep else .30),
            "via binding")
def conductor(layer,label,limits):
    box=sh.box(*limits)
    return sh.union_all([object_shape(x).intersection(box) for x in layer if net(x)==label])
front=conductor(F,"5V_SOURCE",(62.80,-31.75,68.6,-22.5))
back=conductor(B,"5V_SOURCE",(63.15,-26.15,66.75,-22.5))
ret=conductor(B,"GND",(60.30,-26.15,63.1,-22.5))
crop=(42,-32,64,-20)
region,=[g for g in (object_shape(o) for o in G if type(o).__name__=="Region") if g.area>5000]
plate=region.intersection(sh.box(*crop)).union(conductor(G,"GND",crop))
voids=sh.union_all([sh.Point(xy).buffer(v["d"]/2) for xy,v in vias.items()
                    if xy not in ep+[ground,signal] and sh.box(42,-34,69,-20).contains(sh.Point(xy))])
def electrode(code,cold):
    m=lands[code]
    s=object_shape(m)
    if cold:return s
    x,y=m.x,m.y
    a,b=(.60,1.25) if code=="L121.2" else (.15,.82)
    e=sh.box(x-a,y-b,x+a,y+b)
    require(s.covers(e),code)
    return e
def samples():
    for change in (-.025,0.,.025):
        cold=change<0
        top=electrode("L121.2",cold)
        bottom=electrode("C1401.1",cold)
        point=sh.Point(signal).buffer(.175 if cold else .15)
        vret=sh.Point(ground).buffer(.175 if cold else .15)
        for label,layer,a,b in [("feed",front,top,point),("tap",back,point,bottom),
                                ("escape",ret,vret,electrode("C1401.2",cold))]:
            for h,d in ((.025,0.),(.015,.25),(.010,.12)):
                yield "E912",(label,layer.difference(voids),a,b),h,change,d
    for h,d in ((.06,0.),(.05,.12),(.04,.21)):
        yield "E912",("return",plate.difference(voids),sh.Point(ground).buffer(.15),
                     sh.union_all([sh.Point(v).buffer(.10) for v in ep])),h,.025,d
with ThreadPoolExecutor(min(3,int(os.getenv("JOBS",3)))) as pool:
    mesh=list(pool.map(profile,map(raster,samples())))
table("checks/power/C1401-mesh.csv",mesh)
def span(label,change):
    return [r["squares"] for r in mesh if r["segment"]==label and r["etch_each_mm"]==change]
q=span("return",.025)
require(len(mesh)==30 and len(q)==3,"coverage")
tails=[]
for case,d,t,T,via_mm,plating,board in [
        ("wide cold",-.025,.084,-40,.35,.035,1.40),
        ("nominal",0.,.07,20,.30,.025,1.51),
        ("thin hot",.025,.060,125,.25,.020,1.70)]:
    rho=.01724*(1+.00393*(T-20))
    groups=[span(s,d)for s in ("feed","tap","escape")]
    require(all(len(o)==3 for o in groups),case)
    spread=max(abs(x[1]/x[2]-1)for x in groups)
    for i,h in enumerate((.025,.015,.010)):
        rf,rb,rg=(x[i]*rho/t for x in groups)
        barrel=rho*board/(math.pi*via_mm*plating)
        # Count NO ground foil, barrel or plane drop in the lower screen.
        # For an isolated upper path let the ground via run all the way to
        # L2, a second via cross the remaining distance and one plane
        # carry all the return current. Exclude fillet and part impedance.
        plane=q[i]*rho/(t/2)
        minimum=rf+rb+barrel
        maximum=minimum+rg+barrel*(.82+.18*.30/.2)+plane
        tails.append(dict(case=case,pitch=h,plane_pitch=(.06,.05,.04)[i],etch_per_edge=d,
                    um=t*1000,temp_C=T,barrel_mm=via_mm,wall_mm=plating,span_mm=board,
                    feed_mOhm=rf,land_mOhm=rb,signal_via_mOhm=barrel,return_land_mOhm=rg,
                    plane_mOhm=plane,low_mOhm=minimum,one_plane_mOhm=maximum,mesh_spread=spread))
require(max(r["mesh_spread"] for r in tails)<.04 and len(tails)==9,"mesh convergence")
require(all(5.<r["low_mOhm"]<r["one_plane_mOhm"]<38. for r in tails) and
        all(11.5<r["low_mOhm"]<r["one_plane_mOhm"]<15.5 for r in tails if r["case"]=="nominal"),
        "ripple path loss")
table("checks/power/C1401-foil.csv",tails)
for v in tails:print(v["case"],v["pitch"],round(v["low_mOhm"],4),round(v["one_plane_mOhm"],4),round(v["mesh_spread"],5))
