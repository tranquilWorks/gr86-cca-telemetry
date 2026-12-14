from screen import *
critical=focus+[('main',i,k)for i,k in [(807,'fast'),(1974,'hot'),(1070,'hot')]]
pars=itertools.product([31600,34000,37400],[5490,6800,7500,8250],[180,330,390],[2540],[2400],[22,33,47,68],[200],[10])
search('coilScreen',pars,critical)
