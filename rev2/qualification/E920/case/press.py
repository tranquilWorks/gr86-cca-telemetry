"""Dimensional and electrical sensitivities for removable, insulated bosses."""
from itertools import product
from math import pi,hypot,ceil,atan,degrees
from stand import T,inputs,read,require,sites

# All dimensions in mm. 40 mil stock at +/-10% with the illustrative
# deflection kept between 10 and 30 percent throughout motion.
FILM=1.016
GMIN=.70*1.10*FILM
GMAX=.90*.90*FILM
MID=(GMIN+GMAX)*.5
SPECIFIC=.34*25.4**2
TILE=.381
TILE_HOT=20.
STACK=SPECIFIC+1.10*TILE*1000./TILE_HOT+50.
GEOMETRY={
  # x, y, pocket x/y, uncompressed sheet x/y. Test other cuts explicitly.
  'D1111':(-9.95,43.45,3.1,4.03,2.30,3.38),
  'U201':(71.60,23.,1.90,11.50,1.20,11.20),
}
COLUMNS=('P1','P2','P3','P4','A1','A2','A3','A4')


def aperture(rows):
    for d in (.0,.005,.010,.031,.040,.075,.090,.125,.150):
        matrix={}
        for x in rows:
            key=x['x'],x['y']
            margin=float(x['land_clear_mm'])-.090-d
            matrix.setdefault(key,[]).append((margin,x))
        require(len(matrix)==903 and all(len(q)==2 for q in matrix.values()),'physical vias')
        base=extra=faces=above=0
        low=[]
        for key,q in matrix.items():
            require(len({r['stage'] for _,r in q})==1,'side treatment')
            if q[0][1]['stage']=='fill and cap':
                base+=1
                continue
            low.append(min(m for m,_ in q))
            count=sum(m< -1.e-9 for m,_ in q)
            faces+=count
            extra+=count>0
            above+=count>0 and not any(r['legacy']=='True' for _,r in q)
        yield dict(loss_um=round(1000*d),physical=len(matrix),existing=base,extra_drills=extra,
                 extra_faces=faces,extra_outside_original=above,combined_caps=base+extra,
                 other_vias=len(matrix)-base-extra,min_other_spare_um=1000.*min(low),status='HOLD')


def first_losses(rows):
    table={}
    for s in rows:
        key=s['x'],s['y']
        table.setdefault(key,[]).append(s)
    for _,pair in sorted(table.items(),key=lambda item:tuple(map(float,item[0]))):
        front,rear=sorted(pair,key=lambda r:r['side'],reverse=True)
        require(front['side']=='F' and rear['side']=='B','two via faces')
        if front['stage']=='fill and cap':continue
        gap=min(float(r['land_clear_mm']) for r in pair)
        if gap>.240+1.e-9:continue
        require(gap>=.09-1e-9,'uncapped bore already misses')
        flags={'add_'+str(d)+'um':gap < .09+.001*d-1.e-9 for d in (5,10,31,40,75,90,125,150)}
        yield dict(x_mm=front['x'],y_mm=front['y'],net=front['net'],existing=front['stage'],
              top_mm=front['land_clear_mm'],bottom_mm=rear['land_clear_mm'],
              spare_to_90_um=(gap-.090)*1000.,**flags,status='HOLD')


def mounting(rows):
    for item in rows:
        v=lambda k:float(item[k])
        for diameter,error in product((5.10,5.25,6.,7.,9.),(.10,.20,.30)):
            # Independent 0.10 radial hole-placement budget, APERTURE XY
            # uncertainty in the radial direction and +/-0.05 on the OD.
            r=.5*(diameter+.05)+error
            low=.5*(diameter-.05)-error-.10
            inside=.5*(v('ID')+.10)
            gap=.5*(v('ID')-.10)-.5*3.05-error-.10
            spare=low-inside
            area=pi*(max(low,inside)**2-inside**2)
            clear={k:v(k+'_mm')-r-allow for k,allow in (
                ('edge',.20),('court',.10),('mask',.075),('copper',.075),('silk',.075))}
            yield dict(ref=item['ref'],side=item['side'],diameter=diameter,center_radial_mm=error,
                **{k+'_spare_mm':t for k,t in clear.items()},shank_spare_mm=gap,
                seat_width_mm=spare,seat_area_mm2=area,
                wall_MPa_N=(1./area if area>0. else ''),nearest=min(clear,key=clear.get),
                clear=min(gap,spare,*clear.values())>0.,status='HOLD')


def choose(w,h,cw,ch):
    # Do not claim credit for pressure-driven area growth. Contain the
    # worst incompressible volume in the pocket at 30% compression.
    pool=[]
    for n,m in product(range(21),repeat=2):
        a=round(w-.05-.025*n,4)
        b=round(h-.05-.025*m,4)
        free=.70*(cw-.05)*(ch-.05)-(a+.05)*(b+.05)
        if free>.05*(a+.05)*(b+.05):
            pool.append(((a-.05)*(b-.05),-abs(a/w-b/h),a,b))
    require(pool,'no possible die cut')
    return max(pool)[2:]


def board(rows,coordinated=True):
    for q in rows:
        n=lambda k:float(q[k])
        w,h,cw,ch=map(n,('width','height','pocket_width','pocket_height'))
        if coordinated:cw=min(cw,WIDTH.get(q['site'],cw))
        a,b=choose(w,h,cw,ch)
        area=(a-.05)*(b-.05)
        old=debit=n('window_loss_mm2')
        if coordinated:
            require(abs(a-.05-n('minimum_cut_width'))<1e-9 and
                    abs(b-.05-n('minimum_cut_height'))<1e-9,'changed pocket')
            debit=n('swept_loss_mm2')
            require(-1e-9<=debit<=old+1e-8,'swept loss')
        active=area-debit
        loss=(w*h-active)/(w*h)
        free=(cw-.05)*(ch-.05)-(a+.05)*(b+.05)/.70
        core=(a-.05-.45)*(b-.05-.45)-debit
        # Outer lip and adhesive remain electrically insulating. No
        # conductor should project beyond the original W by H rectangle.
        edge=n('edge_mm')-(max(cw-w,ch-h)*.5+.125+.2+.025+.20)
        yield dict(site=q['site'],ref=q['ref'],face=q['side'],x=n('x'),y=n('y'),sheet_w=a,sheet_h=b,
            pocket_w=cw,pocket_h=ch,pocket_volume_spare_mm3=free*GMIN,volume_spare_pct=70.*free/((a+.05)*(b+.05)),
            wall_max_w=cw+.25,wall_max_h=ch+.25,solid_mm2=area,
            active_mm2=active,central_mm2=core,projected_loss=loss,
            prior_full_window_W_m2K=1.e6*(area-old)/(w*h*STACK),debit_mm2=debit,
            specific_K_mm2_W=STACK,contact_W_m2K=1.e6*(1.-loss)/STACK,
            contact_spare_upto2500=1.e6*(1.-loss)/STACK-2500.,
            available_additional_K_mm2_W=400.*(1.-loss)-STACK,
            shift_mm=.20,minimum_wall_gap_mm=.075,edge_lower_mm=edge,
            metal_edge_mm=n('edge_mm')-.20-.025-.20,
            principle=q['site'] in COLUMNS,status='HOLD')


def body_options(lids):
    for q in lids:
        tag=q['site']
        v=lambda k:float(q[k])
        for variant,registration,end,chamfer,penalty in product(
               ('rectangular','pocket'),(.20,.30,.50,.75),(1.05,1.25,1.50),(.15,.30),(.0,50.,125.)):
            x,y,cw,ch,a,b=GEOMETRY[tag]
            if tag=='D1111'and end!=1.05:continue
            if variant=='rectangular':
                x,y=v('x'),v('y')
                a,b=v('width'),v('height')
                # An unconfined, isotropic spread at position of lowest
                # gap. A constrained material need not spread this way.
                outer_w=(a+.05)/.70**.5
                outer_h=(b+.05)/.70**.5
                reserve=0.
            else:
                outer_w,outer_h=cw+.25,ch+.25
                reserve=((cw-.05)*(ch-.05)-(a+.05)*(b+.05)/.70)*GMIN
            area=(a-.05)*(b-.05)
            # Body limits use the guarded package extremes. Module left
            # shield setback is deliberately a tested variable.
            if tag=='D1111':
                xgap=6.60/2.-outer_w/2.-registration-chamfer
                ygap=5.59/2.-outer_h/2.-registration-chamfer
                third=2.15-outer_w/2.-registration-.10
                third_name='lead land'
                limit=50.
            else:
                xgap=x-outer_w/2.-(v('nominal_part_x')-25.5/2.+end)-registration-chamfer
                ygap=15.8/2.-outer_h/2.-registration-chamfer
                third=v('nominal_part_x')+25.5/2.-6.-15.-registration-(x+outer_w/2.)
                third_name='antenna'
                limit=35.
            clearance=min(xgap,ygap,third)
            spare=limit-(STACK+penalty)/area
            use=variant=='pocket'and end==1.05 and chamfer==.15 and penalty==0. and (
                registration==(.30 if tag=='D1111'else .50))
            yield dict(site=tag,geometry=variant,x=x,y=y,active_width=a,active_height=b,
                outer_width=outer_w,outer_height=outer_h,allowed_origin_error=registration,
                shield_setback_mm=end if tag=='U201'else '',edge_rolloff_mm=chamfer,
                flat_x_spare_mm=xgap,flat_y_spare_mm=ygap,bound=third_name,
                terminal_or_RF_mm=third,least_mm=clearance,pocket_spare_mm3=reserve,
                volume_spare_pct=70.*reserve/(GMIN*(a+.05)*(b+.05)),
                effective_mm2=area,additional_K_mm2_W=penalty,stack_K_W=(STACK+penalty)/area,
                package_and_bond_allowance_K_W=spare,selected=use,
                possible=spare>0 and clearance>0 and reserve>=0.,status='HOLD')


def tilt(rows):
    # The 0.3 mm body range comes from the WROOM drawing, the 0.61
    # mm range from the SMC. Add the *full* illustrated solder variation.
    for q in rows:
        if q.get('selected')is False:continue
        tag=q['site']
        length=hypot(float(q.get('active_width',q.get('sheet_w')))+.05,
                     float(q.get('active_height',q.get('sheet_h')))+.05)
        rise={'U201':.300,'D1111':.610}.get(tag,0.)
        solder=.1 if tag in ('U201','D1111') else 0.
        for datum,warp in product((.00,.010,.020,.025,.05),(.0,.10,.20)):
            gap=GMAX-GMIN-2*datum
            theta=degrees(atan(gap/length)) if gap>0 else 0.
            stroke=rise+2*(solder+warp+datum)
            yield dict(site=tag,local_error_mm=datum,registered_plane_error_mm=warp,
                full_package_range_mm=rise,solder_full_range_mm=2*solder,gap_center_mm=MID,
                total_tilt_gap_mm=gap,local_tilt_deg=theta,
                travel_to_center_mm=stroke,
                rigid_spare_mm=GMAX-GMIN-stroke,
                fixed_possible=GMAX-GMIN>=stroke,active_allowance=gap>0.,status='HOLD')


def dielectric():
    for film,k,stock,eps,voltage in product((.90,1.10),(6.5,8.5),(0.,.9,1.1),(9.4,12.),(16.,60.,101.)):
        if stock==0. and eps!=9.4:continue
        h=.70*FILM*film
        thickness=stock*TILE
        Carea=.0088541878128/(h/k+thickness/eps)
        # Illustrative uniform single-layer field in each sheet. No
        # withstand inference at defects, board edges, gaps or the metal.
        yield dict(film_mm=h,tile_mm=thickness,film_eps=k,tile_eps=eps,
            pF_mm2=Carea,plate_V=voltage,film_V_mm=voltage/h,
            tile_V_mm=(voltage/thickness if stock else ''),
            tile_field_fraction=(voltage/thickness/12000. if stock else ''),
            ideal_R_ohm_mm2=1.e10*h*1000.+1.e12*thickness*1000.,status='HOLD')


def loadcap(rows):
    nominal=.0088541878128/(GMIN/6.5+TILE*.90/9.4)
    sensitivity=.0088541878128/(.70*FILM*.9/8.5)
    for q in rows:
        area=float(q['overlap_mm2'])
        c=area*sensitivity
        yield dict(site=q['site'],net=q['net'],window_mm=q['expansion_mm'],area_mm2=area,
            nominal_pF=area*nominal,high_pF=c,mA_at_20mV_us=c*.020*.001,
            mA_at_250mV_us=c*.250*.001,mA_at_1V_ns=c,
            isolated_Q_16V_pC=c*16.,status='HOLD')


def separation(sheets,bodies,mounts):
    rect=[]
    for p in sheets:
        if p['site']not in COLUMNS:continue
        rect.append((p['site'],p['face'],p['x'],p['y'],p['wall_max_w']*.5+.225,p['wall_max_h']*.5+.225))
    for p in bodies:
        if not p['selected']:continue
        error=p['allowed_origin_error']
        rect.append((p['site'],'F',p['x'],p['y'],p['outer_width']*.5+error,p['outer_height']*.5+error))
    require(len(rect)==10,'envelope contacts')
    for i,(a,face,x,y,w,h)in enumerate(rect):
        for b,other,x2,y2,w2,h2 in rect[:i]:
            if face!=other:continue
            gap=hypot(max(0.,abs(x-x2)-w-w2),max(0.,abs(y-y2)-h-h2))
            yield dict(site=a,peer=b,face=face,least_mm=gap,separate=gap>.075,status='HOLD')
        for m in mounts:
            if m['side']!=face:continue
            gap=hypot(max(0.,abs(x-float(m['x']))-w),max(0.,abs(y-float(m['y']))-h))-.5*5.15-.1
            yield dict(site=a,peer=m['ref'],face=face,least_mm=gap,separate=gap>.075,status='HOLD')


WIDTH={'P2':4.85,'P3':3.55,'P1':2.50,'A2':6.90}


def sizing(rows):
    by={r['site']:r for r in rows}
    # The independent maxima overrun at two neighbors. For each affected
    # pair, constrain the *combined* X span, including separate X errors.
    for a,b in [('P2','P3'),('P1','A2')]:
        separation=abs(float(by[a]['x'])-float(by[b]['x']))
        for gap in (.10,.15,.20,.25,.30):
            options=[]
            origin=float(by[a]['pocket_width'])
            stop=float(by[b]['pocket_width'])
            for i in range(41):
                left=round(origin-.05*i,5)
                right=round(2.*(separation-gap-.70)-left,5)
                if right>stop or min(left,right)<=0.:continue
                try:
                    house=list(board([dict(by[a],pocket_width=left),dict(by[b],pocket_width=right)],False))
                except ValueError as err:
                    if 'no possible die cut' not in str(err):raise
                    continue
                options.append((min(x['contact_W_m2K']for x in house),
                    sum(x['active_mm2']for x in house),left,right))
            if not options:continue
            best=max(options)
            for conductance,area,left,right in options:
                top=(conductance,area,left,right)==best
                chosen=left==WIDTH[a]and right==WIDTH[b]
                yield dict(left=a,right=b,min_gap_mm=gap,left_width=left,right_width=right,
                    least_contact_W_m2K=conductance,area_mm2=area,highest=top,chosen=chosen,status='HOLD')


def generate(dest,base):
    from stand import write
    get=lambda tag:read(base/(tag+'-HOLD.csv'))
    rows=get('board')
    bodies=list(body_options(get('lids')))
    def save(k,v):write(dest,k,v)
    for tag,fn,src in [('losses',aperture,'bores'),('exceptions',first_losses,'bores'),
                       ('mounting',mounting,'supports'),('capacitive',loadcap,'fields')]:
        save(tag,fn(get(src)))
    save('sizing',sizing(rows))
    save('bodies',bodies)
    for test in (False,True):
        sheets=list(board(rows,test))
        prefix=''if test else 'crowded-'
        save(prefix+'sheet',sheets)
        save(prefix+'separation',separation(sheets,bodies,get('supports')))
    save('insulation',dielectric())
    save('motion',tilt([*sheets,*bodies]))
