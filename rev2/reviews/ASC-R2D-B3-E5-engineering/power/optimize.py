from screen import *
def cases(spec):
 return [({'t':'timing','m':'main','u':'uvlo'}[s[0]],int(s[1:-1]),'hot' if s[-1]=='h' else 'fast')for s in spec.split()]
priority=cases('m2404h m2396h t247h t238f m807f m1974h t164h t205h u736h t254f m3534h')
if __name__=='__main__':
 pars=[]
 for ca,cb0,ra0 in [(10,330,8000),(4.7,330,16000),(2.2,330,36500),(1,330,80000),(22,330,3600),(47,330,1700)]:
  for rt,rb in [(2540,2400),(1690,1600),(1270,1200),(3400,3220),(5100,4820)]:
   for cb in [cb0*.74,cb0,cb0*1.3]:
    for ra in [ra0*.85,ra0,ra0*1.15]:
     pars.append((33200,round(ra),round(cb),rt,rb,15,200,ca))
 search('scale',pars,priority)
