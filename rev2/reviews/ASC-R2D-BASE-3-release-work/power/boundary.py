from input_study import *
if __name__=='__main__':
 voltages=[6.5,7,7.8,8.2,8.26,8.27,8.5,9]+[round(9.1+.05*i,3) for i in range(32)]+[11,12,16]
 jobs=[(sys.argv[1],k,.99,.25,1,d,v,5,.02) for v,k,d in product(voltages,('stress','high','low'),('rising','falling'))]
 jobs+=[(sys.argv[1],k,.99,.25,1,d,8.26,1.25,.02) for k,d in product(['R135+1','stress'],['rising','falling'])]
 with ProcessPoolExecutor(6) as pool:emit(pool.map(run,jobs),Path(sys.argv[2]))

