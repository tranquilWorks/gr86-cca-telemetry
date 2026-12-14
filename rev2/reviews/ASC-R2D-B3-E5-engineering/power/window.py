from optimize import *
if __name__=='__main__':
 points=cases("m2404h m2396h t238f m807f m1974h t205h t69f m1108f m1949h m1070h t247h m2798f u736h t164h")
 pars=[(33200,ra,cb,rt,rb,15,cap,ca)for rt,rb,cb in [(3400,3220,240),(2540,2400,330),(3400,3220,270)] for ca,ra in [(1,82500),(2.2,36500),(4.7,17400),(10,8060),(22,3740)] for cap in [94,147,200,300] ]
 search('ceramic',pars,points)
