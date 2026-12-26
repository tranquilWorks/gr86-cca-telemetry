"""Selected soft-start repeats with independent ESR and ESL at all eight branches."""
import ramp
import tens as t
from profiles import m


def launch(data,b,tag,loss,temp,sg,V,L,f,prebias,fast,group,wait=True,load=.2543):
    css,iss=(9.4,3.) if fast else (10.6,1.)
    row,line=m.launch(tag,b.t.cap,css,iss,temp,sg,V,L,f,prebias,load,wait=wait)
    words=line.split()
    # The startup model removes the card. C801 and retained switched-side
    # charging hypotheses are unchanged. Insert exactly 16 branch entries
    # after the final controller word, before the 14 startup controls.
    R,H=t.vectors(data,b,loss,{'ESR_mOhm':float(words[9])*1e3,'ESL_nH':float(words[10])*1e3})
    m.require(len(words)==265 and float(words[32])==0. and float(words[251])==prebias,'launch tail')
    words[251:251]=map(str,(*R,*H))
    cmd=' '.join(words)
    row.update(group=group,bank=b.name,profile=loss.label,tag=b.part,
               stimulus=m.sha256(cmd.encode()).hexdigest())
    return row,cmd


def deck(data):
    targets={b.name:b for b in t.targets(data)}
    upper=t.bank(data,"TY263",unit=15.6,extra=1.608)
    i=0
    for grid,b,loss in (('upper',upper,t.BASE),):
        for temp,sign,V,L,f,bias,fast in m.product((-40,125),(-1,1),(4.55,5.10),(4.352,8.16),(570.,1090.),(0.,.10),(True,False)):
            i+=1
            yield launch(data,b,'T'+str(i),loss,temp,sign,V,L,f,bias,fast,grid)
    for name,mode in (('TYupper',t.BASE),('TY620',t.BASE),('TY620',t.CROSS),('TY620',t.HIGH),
                      ('TY85',t.BASE),('TY55',t.BASE),('K620',t.BASE)):
        b=targets[name]
        for sign,V,f,fast in m.product((-1,1),(4.55,5.10),(570.,1090.),(True,False)):
            i+=1
            yield launch(data,b,'T'+str(i),mode,-40 if sign<0 else 125,sign,V,4.352,f,.1,fast,'spread')
    for b in (upper,targets['TY620']):
        for temp,sign,bias,load in m.product((-40,125),(-1,1),(.10,.30),(.004,.2543)):
            i+=1
            yield launch(data,b,'T'+str(i),t.BASE,temp,sign,5.10,4.352,570.,bias,True,'no-wait',False,load)


def simulate(data,jobs):
    program=t.dynamic_code(ramp.code())
    with m.ProcessPoolExecutor(jobs) as pool,m.TemporaryDirectory() as folder:
        exe=m.s.build(folder,program)
        rows=[]
        for i,r in enumerate(pool.map(m.starting.solve,((exe,a) for a in deck(data)))):
            if i%32==0:
                print('Distributed startup',i,flush=True)
            rows.append(r)
        return rows

