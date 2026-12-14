from input_study import *
if __name__=='__main__':
 voltages=[8.26,9,9.5,10,10.2,10.4,10.6,10.8,11,11.2,11.4,11.6,12,16]
 jobs=[(sys.argv[1],k,.99,.25,1,d,v,5,.02) for v,k,d in product(voltages,('stress','high','low'),('rising','falling'))]
 jobs+=[(sys.argv[1],k,.99,.25,1,d,8.26,1.25,.02) for k,d in product(['R135+1','stress'],['rising','falling'])]
 with ProcessPoolExecutor(4) as pool:emit(pool.map(run,jobs[int(os.getenv('SKIP','0')):]),Path(sys.argv[2]))

