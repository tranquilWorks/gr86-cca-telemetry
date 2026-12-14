from optimize import *
points=cases('m2404h m2396h t238f t205h t69f t247h m2798f u736h t164h m807f m1974h m1108f m1949h m1070h m302f m819f m1998h m2248h m2233h m830h')
if __name__=='__main__':
 pars=[]
 for rt,rb,pf in [(2490,2350,330),(2550,2400,330),(2100,1980,390),(3160,2980,270),(3400,3210,240)]:
  for ca,ra in [(1,82500),(2.2,36500),(4.7,17400),(10,8250),(22,3740),(47,1740)]:
   for ron in (32400,34000,35700):
    for cb in (pf,{330:360,390:430,270:300,240:270}[pf]):
     pars.append((ron,ra,cb,rt,rb,15,200,ca))
 search('available',pars,points)
