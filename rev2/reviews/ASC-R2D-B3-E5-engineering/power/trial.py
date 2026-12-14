from screen import *
cases=[(s,i,k) for s in ('timing','uvlo','main')for i in range(2,len(inputs[s])+2) for k in ('hot','fast')]
search('trial',[(34000,17400,330,2550,2400,15,200,4.7)],cases)
