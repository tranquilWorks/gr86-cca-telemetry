"""Offline fit, orientation and drill evidence. No package or process approval.

Angles are degrees, all lengths in millimetres. Model sources and residual
assumptions are in CONTACTS.md. Hold all assemblies for measured confirmation.
"""
from collections import Counter
from copy import deepcopy
from math import cos,hypot,radians,sin,sqrt
from pathlib import Path
import json
import re

HEADERS={"F1":12,"J701":4,"J702":4,"J703":4,"J704":4,"J705":6,"J706":8}
FIXTURES={**HEADERS,"J202":2,"J203":2,"J1201":4,"C407":2}


def pad_record(k,pad):
    """Read local and absolute coordinates independently from KiCad 9."""
    kind={k.PAD_ATTRIB_PTH:"PTH",k.PAD_ATTRIB_NPTH:"NPTH"}[pad.GetAttribute()]
    pos=pad.GetPosition()
    local=pad.GetFPRelativePosition()
    size=pad.GetSize()
    drill=pad.GetDrillSize()
    assert drill.x and drill.y
    assert pad.GetOrientationDegrees()%180==pad.GetParentFootprint().GetOrientationDegrees()%180
    shape={k.PAD_SHAPE_ROUNDRECT:"roundrect",k.PAD_SHAPE_RECT:"rect",
           k.PAD_SHAPE_CIRCLE:"circle",k.PAD_SHAPE_OVAL:"oval"}[pad.GetShape()]
    assert (pad.GetDrillShape()==k.PAD_DRILL_SHAPE_OBLONG)==(drill.x!=drill.y)
    um=1000000
    return dict(ref=pad.GetParentFootprint().GetReference(),pin=pad.GetNumber(),net=pad.GetNetname(),kind=kind,
                x_mm=pos.x/um,y_mm=-pos.y/um,local_x_mm=local.x/um,local_y_mm=local.y/um,
                bore_x_mm=drill.x/um,bore_y_mm=drill.y/um,
                land_x_mm=size.x/um,land_y_mm=size.y/um,shape=shape,
                mask_top_mm=pad.GetSolderMaskExpansion(k.F_Mask)/um,
                mask_bottom_mm=pad.GetSolderMaskExpansion(k.B_Mask)/um,status="HOLD")


def outline(p,flip=False):
    if flip:
        p={**p,"local_y_mm":-p["local_y_mm"]}
    return tuple(p[k]for k in ("pin","kind","local_x_mm","local_y_mm","bore_x_mm","bore_y_mm",
                                "land_x_mm","land_y_mm","shape","mask_top_mm","mask_bottom_mm"))


def microns(value):
    scaled=float(value)*1000
    assert abs(scaled-round(scaled))<1e-7,"unexpected Excellon precision"
    return round(scaled)


def decode(data,kind):
    """Parse the requested KiCad metric decimal Excellon dialect, including routed slots."""
    label={"PTH":"Plated","NPTH":"NonPlated"}[kind]
    assert data.count("; #@! TF.FileFunction,"+label+",1,6,"+kind+"\n")==1
    rows=[line for line in data.splitlines() if not line.startswith(";")]
    assert rows[:3]==["M48","FMAT,2","METRIC"] and rows[-1]=="M30"
    idx=rows.index("%")
    assert rows[idx:idx+3]==["%","G90","G05"]
    tools={}
    for text in rows[3:idx]:
        match=re.fullmatch(r"(T\d+)C([\d.]+)",text)
        assert match and match[1] not in tools
        tools[match[1]]=microns(match[2])
    active=0
    used=set()
    cuts=[]
    def xy(s):
        t=re.fullmatch(r"X(-?[\d.]+)Y(-?[\d.]+)",s)
        assert t,s
        return microns(t[1]),microns(t[2])
    i=idx+3
    while i<len(rows)-1:
        t=rows[i]
        i+=1
        if t in tools:
            active=tools[t]
            used.add(t)
            continue
        assert active>0
        if t.startswith("G00"):
            assert kind=="PTH" and rows[i]=="M15" and rows[i+1].startswith("G01")
            assert rows[i+2:i+4]==["M16","G05"]
            x,y=xy(t[3:])
            u,v=xy(rows[i+1][3:])
            assert x==u and y!=v and (y+v)%2==0,"only vertical centered USB slots expected"
            cuts.append((kind,x,(y+v)//2,active,active+abs(y-v)))
            i+=4
        else:
            x,y=xy(t)
            cuts.append((kind,x,y,active,active))
    assert i==len(rows)-1 and tools.keys()==used and len(set(cuts))==len(cuts)
    return sorted(cuts)


def reconcile(rows,vias,cuts):
    """Require each and every tool, center and extent, including non-component holes."""
    coords={(kind,x,y):(w,h) for kind,x,y,w,h in cuts}
    assert len(coords)==len(cuts)==len(rows)+len(vias)
    expected=[(r["kind"],r["x_mm"],r["y_mm"],r["bore_x_mm"],r["bore_y_mm"])for r in rows]
    expected.extend(("PTH",x/1e6,-y/1e6,diam/1e6,diam/1e6) for x,y,diam,_,_ in vias)
    offsets=[]
    for kind,x,y,w,h in expected:
        # Nearest 1 µm absolute-coordinate output. Match either rounding
        # direction for an exact half, with no duplicates or omissions.
        match=[(kind,a,b) for a in (round(1000*x)-1,round(1000*x),round(1000*x)+1)
               for b in (round(1000*y)-1,round(1000*y),round(1000*y)+1)
               if abs(a-1000*x)<=.50000001 and abs(b-1000*y)<=.50000001 and (kind,a,b) in coords]
        assert len(match)==1,(kind,x,y)
        (_,u,v),=match
        dx,dy=coords.pop(match[0])
        errors=[abs(a*1000-b)for a,b in zip((x,y,w,h),(u,v,dx,dy))]
        assert max(errors)<=.50000001,(kind,x,y,w,h,errors)
        offsets.append(errors)
    assert not coords
    return [round(max(q),6) for q in zip(*offsets)]


def drillcheck(root,pads):
    vias=json.loads((root/"vias.json").read_bytes())
    sets=[]
    for cli in ("K9","K10"):
        cuts=[]
        for kind in ("PTH","NPTH"):
            (f,)=(root/cli/"drills").glob("*-"+kind+".drl")
            data=f.read_text()
            cuts.extend(decode(data,kind))
        sets.append(cuts)
    assert sets[0]==sets[1]
    cuts=sets[0]
    error=reconcile(pads,vias,cuts)
    assert Counter(row[0]for row in cuts)=={"PTH":len(vias)+52,"NPTH":21}
    assert sum(c[3]!=c[4]for c in cuts)==4
    assert error[2:]==[.4,.4]
    i=next(i for i,row in enumerate(cuts) if row[3]!=row[4])
    old,x,y,w,h=cuts[i]
    changes=[cuts+cuts[:1],cuts[1:]]
    for wrong in (("NPTH",x,y,w,h),(old,x+1,y,w,h),(old,x,y-1,w,h),
                  (old,x,y,h,w),(old,x,y,w+1,h),(old,x,y,w,h+1),(old,x,y,w,w)):
        changes.append(cuts[:i]+[wrong]+cuts[i+1:])
    for bad in changes:
        try:reconcile(pads,vias,bad)
        except AssertionError:continue
        raise AssertionError("altered Excellon result accepted")
    print("PASS",len(cuts),"K9/K10 drill hits including four routed slots and",len(vias),"vias. Max XYWH delta µm",error,
          len(changes),"adverse cases refused.")


def check_pins(rows):
    assert len(rows)==63 and Counter(r["kind"]for r in rows)=={"PTH":52,"NPTH":11}
    assert {r["ref"]for r in rows}==FIXTURES.keys()
    assert len({(r["x_mm"],r["y_mm"])for r in rows})==len(rows)
    for ref,n in FIXTURES.items():
        current=[r for r in rows if r["ref"]==ref]
        contacts=[r for r in current if r["kind"]=="PTH"]
        locks=[r for r in current if r["kind"]=="NPTH"]
        assert len(contacts)==n
        assert all(r["net"] and r["pin"]for r in contacts)
        assert all(not r["net"] and not r["pin"]for r in locks)
        if ref!="J1201":
            assert {r["pin"] for r in contacts}=={str(i+1)for i in range(n)}
        for r in current:
            u,v=r["local_x_mm"],r["local_y_mm"]
            w,h=r["bore_x_mm"],r["bore_y_mm"]
            a,b=r["land_x_mm"],r["land_y_mm"]
            assert r["mask_top_mm"]==r["mask_bottom_mm"]
            mask=r["mask_top_mm"]
            if ref!="J1201" or not r["pin"]:
                assert a==b and w==h and mask==0
            if not r["pin"]:
                assert r["shape"]=="circle" and a==w
                continue
            if ref in HEADERS:
                i=int(r["pin"])-1
                assert (u,v)==(3*(i%(n//2)),3*(i//(n//2)))
                assert w==1.02 and a==1.85
                assert r["shape"]==("roundrect" if i==0 else "circle")
            elif ref in ("J202","J203"):
                assert (u,v)==(0,(int(r["pin"])-1)*2.54)
                assert (w,a)==(1.2,2.0)
                assert r["shape"]==("rect" if r["pin"]=="1" else "oval")
            elif ref=="J1201":
                assert w==.6 and h in (1.4,1.7) and a==1.32
                assert abs(a+2*mask-1)<1e-8 and abs((b-h)-(a-w))<1e-8
                assert r["shape"]=="oval" and r["pin"]=="S1" and r["net"]=="GND"
                assert abs(u)==4.32 and v=={1.4:-1.075,1.7:3.105}[h]
            else:
                assert r["shape"]==("roundrect" if r["pin"]=="1" else "circle")
                assert ref=="C407" and w==1.5 and a==2.6 and (u,v)==((5.9 if r["pin"]=="1" else -5.9),0)
        if ref in HEADERS:
            x=3*(n//2-1)
            pattern=[x/2] if n<8 else [2.15,x-2.15]
            want=[(u,-4.32,3.)for u in pattern]
        elif ref=="J1201":
            want=[(-2.89,2.605,.65),(2.89,2.605,.65)]
        else:
            want=[]
        assert sorted((r["local_x_mm"],r["local_y_mm"],r["bore_x_mm"])for r in locks)==want
    for group in (HEADERS,{"J202","J203"},{"J1201"}):
        assert len({r["land_x_mm"]for r in rows if r["ref"] in group and r["pin"]})==1


def pincheck(root,contacts):
    all_pads=json.loads((root/"padbores.json").read_bytes())
    drillcheck(root,all_pads)
    selected=sorted((r for r in all_pads if r["ref"] in FIXTURES),
        key=lambda r:(r["ref"],r["pin"],r["local_x_mm"],r["local_y_mm"]))
    check_pins(selected)
    for r in selected:
        t=contacts[r["ref"]]
        u,v=r["local_x_mm"],r["local_y_mm"]
        x,y=t["xy"]
        c,s=cos(radians(t["rot"])),sin(radians(t["rot"]))
        assert abs(r["x_mm"]-(x+c*u+s*v))<1e-7 and abs(r["y_mm"]-(y+s*u-c*v))<1e-7
    cases=[("F1","1","local_x_mm",.01),("F1","2","bore_x_mm",1.1),
        ("J701","","local_y_mm",-4.3),("J705","","kind","PTH"),("J706","","bore_y_mm",2.95),
        ("J702","2","land_x_mm",1.55),("J1201","S1","land_x_mm",1.12),
        ("J202","1","bore_x_mm",1.1),("J202","2","local_y_mm",2.5),("J203","1","land_y_mm",1.68),
        ("J1201","","local_x_mm",0),("J1201","S1","mask_bottom_mm",0),
        ("J1201","S1","bore_x_mm",.55),("J1201","S1","pin","S2"),
        ("C407","1","local_x_mm",-5.9),("C407","2","shape","rect")]
    for ref,pin,key,value in cases:
        trial=deepcopy(selected)
        next(r for r in trial if r["ref"]==ref and r["pin"]==pin)[key]=value
        try:check_pins(trial)
        except AssertionError:continue
        raise AssertionError((ref,pin,key,"altered pattern accepted"))
    print("PASS connector and secondary joint patterns. 42 Micro-Fit pins and nine locks.",len(cases),"mutations refused.")
    return selected


def dimensions(rows):
    """Map exact bores back to their own lands, independently of table order."""
    groups={}
    for group,count in (("Molex",42),("Wurth",4),("GCT14",2),("GCT17",2),("C407",2)):
        selected=[]
        for r in rows:
            if r["kind"]!="PTH":
                continue
            ref=r["ref"]
            label=("Molex" if ref in HEADERS else "Wurth" if ref in {"J202","J203"}
                   else "GCT"+str(round(float(r["bore_y_mm"])*10)) if ref=="J1201" else ref)
            if label==group:
                selected.append(tuple(float(r[k])for k in ("bore_x_mm","bore_y_mm","land_x_mm","land_y_mm")))
        assert len(selected)==count and len(set(selected))==1,(group,selected)
        groups[group]=selected[0]
    assert sum(r["kind"]=="PTH" for r in rows)==52
    return groups


def annulus(land_x,land_y,bore_x,bore_y,radial_registration,radial_loss):
    # For concentric aligned obrounds, the support width in direction t
    # is x + (y-x)*abs(sin(t)). The difference is affine in abs(sin(t))
    # so the axial minimum covers all directions. Registration must include
    # any additional end shift due to rotation, stagger or route taper.
    assert 0<bore_x<=bore_y and 0<land_x<=land_y
    assert radial_registration>=0 and radial_loss>=0
    return min(land_x-bore_x,land_y-bore_y)/2-radial_registration-radial_loss


def stake(width,length,minus,plus,x,y,offset,yaw):
    """Conservative rectangular stake inside every allowed straight rounded slot."""
    assert 0<=yaw<10 and offset>=0 and minus>=0 and plus>=0
    straight=(length-minus-width-plus)/2
    assert straight>=0
    # Simultaneous upper bounds at every angle inside the given interval.
    dx=(x+y*sin(radians(yaw)))/2
    dy=(y+x*sin(radians(yaw)))/2
    return (width-minus)/2-hypot(dx,max(0,dy-straight))-offset


def can_clearance(bore,pitch,position,fixture,yaw):
    """PHV lead-pair midpoints aligned by a floating fixture. Continuous bound."""
    assert bore>0 and pitch>0 and min(position,fixture,yaw)>=0
    t=radians(yaw)
    half=12.3/2
    delta=max(abs(pitch-v) for v in (11.3,12.3))/2
    x=delta+half*(1-cos(t))+position+fixture
    y=half*sin(t)+position+fixture
    return (bore-.52)/2-hypot(x,y)


def shell(rows,offset,yaw):
    """One origin for both locator posts and all four stakes, no local recentering."""
    spare=[]
    for r in rows:
        if r["ref"]!="J1201":
            continue
        radius=hypot(float(r["local_x_mm"]),float(r["local_y_mm"]))
        err=offset+2*radius*sin(radians(yaw)/2)
        width,length=(float(r[k]) for k in ("bore_x_mm","bore_y_mm"))
        if r["kind"]=="NPTH":
            spare.append((width-.05-.51)/2-err)
        else:
            spare.append(stake(width,length,.05,.05,.38,length-.60,err,yaw))
    assert len(spare)==6
    return min(spare)


def study(rows):
    """Signed spare versus the design thresholds, without supplier claims."""
    results=[]
    def add(group,trial,role,measure,margin,conditions):
        results.append(dict(feature=group,trial=trial,category=role,measure=measure,
            margin_mm=round(margin,8),conditions=conditions,status="HOLD"))
    for group,(dx,dy,wx,wy) in dimensions(rows).items():
        caption="finished copper over 0.254"
        add(group,"nominal","artwork","copper over 0.254",annulus(wx,wy,dx,dy,0,0)-.254,
            "concentric nominal dimensions")
        for name,kind,hi,pos,loss,condition in (
                ("published size stress","adverse",.13,hypot(.075,.075),.050,
                 "+0.130 bore and independent ±0.075 per axis with 0.050 land loss"),
                ("tighter size alone","adverse",.05,hypot(.075,.075),.005,
                 "+0.050 bore and independent ±0.075 per axis with 0.005 land loss"),
                ("registered size","conditional",.05,.065,.005,
                 "+0.050 bore and 0.065 total radial error with 0.005 land loss")):
            if group=="C407" and name!="published size stress":
                continue
            add(group,name,kind,caption,annulus(wx,wy,dx+hi,dy+hi,pos,loss)-.254,condition)
        if group=="C407":
            u=[float(r["local_x_mm"])for r in rows if r["ref"]=="C407"]
            pitch=max(u)-min(u)
            assert pitch==11.80
            for label,role,hi,error,center,yaw in (
                    ("floating fixture","conditional",.08,.075,.025,.5),
                    ("two degree","adverse",.08,.075,.025,2.),
                    ("datum only","adverse",.08,.075,.100,.5)):
                add(group,label,role,"continuous radial lower bound",
                    can_clearance(dx-hi,pitch,error,center,yaw),
                    f"{dx-hi:.2f} min bore, Ø0.52 lead, 11.3 to 12.3 pitch, pitch error per leg per axis {error:.3f}, fixture {center:.3f} per axis, yaw {yaw:.1f}°")
            # Maximum case dimensions from Eaton, including board-edge routing error.
            a=radians(.5)
            center=sum(float(r["y_mm"])for r in rows if r["ref"]=="C407")/2
            assert center==4.57
            add(group,"rear edge","conditional","height under board boundary",
                10-center-4.5*cos(a)-8.65*sin(a)-.075-.025-.20,
                "Maximum 17.3 × 9 body, 0.5° yaw, 0.075 common plus 0.025 fixture shift and 0.20 edge allowance")
        if group=="Molex":
            add(group,"wide hole, controlled registration","sensitivity",caption,
                annulus(wx,wy,1.15,1.15,.075,.005)-.254,
                "1.150 size sensitivity beyond part layout bounds with 0.075 radial and 0.005 loss")
            for label,pos in (("legacy precision",.015),("legacy shift",.017)):
                add(group,label,"sensitivity",caption,annulus(wx,wy,1,1,pos,.005)-.254,
                    f"finished bore 1.000 and radial error {pos:.3f} with 0.005 land loss")
            for label,role,d,corner,error in (
                    ("published minimum","adverse",dx-.08,.64*sqrt(2),.10),
                    ("pitch extremes","adverse",dx-.05,.64*sqrt(2),.10),
                    ("generic 0.89 square","adverse",dx-.05,.89*sqrt(2),0),
                    ("retained 0.980 control","control",.980,.910,.030),
                    ("registered fixture","conditional",1.,.910,.030)):
                add(group,label,role,"insertion radial",(d-corner)/2-error,
                    f"min bore {d:.3f} and corner diameter {corner:.6f} with {error:.3f} radial mismatch")
        elif group=="Wurth":
            for label,role,d,square,error in (
                    ("published minimum","adverse",dx-.08,.79,.125),
                    ("nominal at full pin","adverse",dx,.79,0),
                    ("manufacturer maximum","adverse",1.25,.79,.125),
                    ("registered full pin","adverse",dx-.05,.79,.125),
                    ("registered fixture","conditional",dx-.05,.70,.065)):
                add(group,label,role,"insertion radial",(d-square*sqrt(2))/2-error,
                    f"min bore {d:.3f} and square {square:.3f} with {error:.3f} radial mismatch")
        elif group.startswith("GCT"):
            for label,role,minus,plus,tab,along,offset,yaw in (
                    ("published minimum","adverse",.08,.13,.53,dy-.45,hypot(.075,.075),.5),
                    ("registered full tab","adverse",.05,.05,.53,dy-.45,.040,.5),
                    ("registered fixture","conditional",.05,.05,.38,dy-.60,.040,.5),
                    ("double placement error","adverse",.05,.05,.38,dy-.60,.080,.5)):
                add(group,label,role,"insertion radial",
                    stake(dx,dy,minus,plus,tab,along,offset,yaw),
                    f"slot (-{minus:.3f}/+{plus:.3f}), tab {tab:.3f} × {along:.3f}, residual {offset:.3f} radial, yaw {yaw:.1f}°")
            # A guarantee on the physical mask is separate from the copper annulus.
            gap=min(float(r[k])for r in rows if r["ref"]=="J1201" and r["pin"]=="S1"
                    and float(r["bore_y_mm"])==dy for k in ("top_mask_ring_mm","bottom_mask_ring_mm"))
            add(group,"guarded opening","conditional","positive exposed rim",gap-.025-.065-.020,
                "plotted minimum less 0.025 bore radial growth, 0.065 relative registration and 0.020 mask encroachment")
    for name,d,role in (("full post",.65,"adverse"),("screened post",.51,"conditional")):
        add("GCT post",name,role,"insertion radial",(.60-d)/2-.025,
            f"post {d:.3f} and hole min 0.600 with 0.025 offset")
    for label,role,offset,yaw in (
            ("registered shell","conditional",.015,.2),
            ("half-degree rigid shell","adverse",.025,.5),
            ("double error","adverse",.03,.25)):
        add("GCT assembly",label,role,"coupled insertion radial",
            shell(rows,offset,yaw),
            f"Both Ø0.51 posts, 0.38 × 0.8/1.1 tabs, shared origin, total pre-rotation residual ≤{offset:.3f}, yaw {yaw:.2f}°")
    add("GCT stake","minimum reach","adverse","tip projection",.80-1.76,
        "0.95 ±0.15 stake, board upper stress 1.76, seated")
    add("GCT stake","maximum reach","adverse","tip projection",1.1-1.44,
        "0.95 ±0.15 stake, board lower stress 1.44, seated")
    add("Wurth tail","minimum reach","conditional","tip projection",2.8-1.76,
        "3.00 ±0.20 tail, board upper stress 1.76, seated before trim")
    assert len({(r["feature"],r["trial"])for r in results})==len(results)
    return results


def controls():
    """Legacy failures, equality cases and independent geometric bounds."""
    def m(*args):
        return round(annulus(*args)-.254,8)
    assert m(1.55,1.55,1.,1.,.015,.005)==.001
    assert m(1.55,1.55,1.,1.,.016,.005)==0
    assert m(1.55,1.55,1.,1.,.017,.005)==-.001
    assert m(1.70,1.70,1.07,1.07,.075,0)==-.014
    assert m(1.85,1.85,1.07,1.07,.065,.005)==.066
    assert m(1.85,1.85,1.15,1.15,.075,.005)==.016
    assert m(1.78,1.78,1.07,1.07,.065,.005)==.031
    assert m(1.32,2.12,.65,1.45,.065,.005)==.011
    assert m(1.32,2.12,.65,1.48,.065,.005)<0
    assert m(1.32,2.42,.65,1.75,hypot(.075,.075),.005)<0
    assert m(1.12,1.92,.65,1.45,.065,.005)<0
    assert m(2.,2.,1.25,1.25,.065,.005)==.051
    assert m(1.7,1.7,1.15,1.15,.065,.005)<0
    good=can_clearance(1.42,11.80,.075,.025,.5)
    assert good>.067 and can_clearance(1.42,11.80,.075,.025,2)<0
    # Independently compare the conservative lead fit with all sign choices.
    for i in range(-50,51):
        a=radians(i*.01)
        for p in range(113,124):
            for x in (-.10,.10):
                for y in (-.10,.10):
                    actual=(1.42-.52)/2-hypot(p/20*cos(a)-5.90+x,p/20*sin(a)+y)
                    assert actual>=good
    # Enumerate boundary points to independently test the capsule lower bound.
    for length in (1.4,1.7):
        for side,dy in ((.38,length-.60),(.53,length-.45)):
            limit=stake(.6,length,.05,.05,side,dy,.04,.5)
            assert (limit>0)==(side==.38)
            for w in (.55,.60,.65):
                for y in (length-.05,length,length+.05):
                    for q in range(-10,11):
                        a=radians(q*.05)
                        for sign in (-1,1):
                            x0=(side*cos(a)-sign*dy*sin(a))/2
                            y0=(side*sin(a)+sign*dy*cos(a))/2
                            for step in range(36):
                                x=x0+.04*cos(radians(10*step))
                                v=y0+.04*sin(radians(10*step))
                                assert w/2-hypot(x,max(0,abs(v)-(y-w)/2))>=limit-1e-12
    print("PASS thirteen annulus controls and 54,432 obround edge checks. HOLD.")


def setback(rows,board):
    """Measure the first-row datum to the straight Edge.Cuts across each header."""
    lines=[]
    for block in re.findall(r'^\t\(gr_line\n(.*?)^\t\)',board,re.S|re.M):
        if '(layer "Edge.Cuts")' not in block:
            continue
        lines.append([tuple(map(float,re.search(r"\("+tag+r" ([^)]+)\)",block)[1].split()))for tag in ("start","end")])
    assert any(a[1]==b[1]==-10 and min(a[0],b[0])<=27 and max(a[0],b[0])>=45
               for a,b in lines),"unverified C407 rear edge"
    result=[]
    for ref,n in HEADERS.items():
        points={int(r["pin"]):(float(r["x_mm"]),-float(r["y_mm"])) for r in rows if r["ref"]==ref and r["pin"]}
        axis=0 if ref in {"F1","J706"} else 1
        # The first terminal row faces the PCB edge. Pin 1 is on
        # the right looking at the cable entry with Edge.Cuts below.
        sign=-1 if axis==0 else 1
        first=points[1][axis]
        assert all(points[1+i][axis]==first for i in range(n//2))
        assert all(abs((points[n//2+1+i][axis]-first)*sign+3)<1e-7 for i in range(n//2))
        assert all(abs(points[1+i][1-axis]-points[1][1-axis]+3*i)<1e-7 for i in range(n//2))
        center=(points[1][1-axis]+points[n//2][1-axis])/2
        width={4:9.65,6:12.65,8:15.65,12:21.65}[n]
        half=(width+.25)/2
        trim=.20
        placement=.075+.030
        angle=radians(.5)
        reserve=trim+placement+half*sin(angle)
        crossing=[]
        for a,b in lines:
            lo,hi=sorted((a[1-axis],b[1-axis]))
            if not lo<center<hi:
                continue
            worst=max((endpoint[axis]-first)*sign for endpoint in (a,b))
            if worst>0:
                crossing.append((worst,min(center-lo,hi-center)-half-reserve))
        assert crossing,ref
        distance,sides=min(crossing)
        assert distance>0 and sides>0
        result.append(dict(ref=ref,contacts=n,axis=("left" if axis==0 else "bottom"),
                           nominal_body_span_mm=width,pin1_setback_mm=round(distance,6),
                           limit_mm=10.16,guard_mm=round(reserve,6),axial_spare_mm=round(10.16-distance-reserve,6),
                           side_spare_mm=round(sides,6),status="HOLD"))
    assert len(result)==7
    return result


def maskcheck(openings,items,face):
    """Actual Gerber mask, independent of the paste. Runs inside the CAM interpreter."""
    import shapely as sh
    tree=sh.STRtree(openings)
    for r in items:
        x,y,wx,wy,dx,dy=(r[k]for k in ("x_mm","y_mm","land_x_mm","land_y_mm","bore_x_mm","bore_y_mm"))
        axis=(dy-dx)/2
        core=sh.LineString([(x,y-axis),(x,y+axis)]) if axis else sh.Point(x,y)
        hits=tree.query(core,predicate="covered_by")
        assert len(hits)==1,(face,r["ref"],r["pin"],"wrong mask center")
        opening=openings[hits[0]]
        nominal=wx/2+r[face+"_mm"]
        actual=opening.boundary.distance(core)
        # Native maximum polygon sagitta is 5 µm. Keep the loss in
        # the reported aperture margin instead of normalizing it out.
        assert nominal-.005001<=actual<=nominal+.000001,(face,r["ref"],actual,nominal)
        a,b,c,d=opening.bounds
        assert abs((a+c)/2-x)<.000002 and abs((b+d)/2-y)<.000002
        assert abs(c-a-2*nominal)<=.010002 and abs(d-b-2*nominal-2*axis)<=.010002
        r[face.removeprefix("mask_")+"_mask_ring_mm"]=round(actual-dx/2,7)
        if r["kind"]=="PTH":
            assert actual-dx/2>.190


def mask_controls(openings,items,face):
    import shapely as sh
    from shapely.affinity import translate
    for ref in ("J1201","F1"):
        r=next(p for p in items if p["ref"]==ref and p["pin"])
        point=sh.Point(r["x_mm"],r["y_mm"])
        index=sh.STRtree(openings).nearest(point)
        g=openings[index]
        for wrong in (None,translate(g,xoff=.001),g.buffer(-.006),g.buffer(.02)):
            copies=list(openings)
            if wrong is None:
                del copies[index]
            else:
                copies[index]=wrong
            try:maskcheck(copies,[dict(r)],face)
            except AssertionError:continue
            raise AssertionError("accepted altered mask region")
