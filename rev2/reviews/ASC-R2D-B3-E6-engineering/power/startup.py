from refine import *
def study(job):
 cap,pull,out,harness,corner,level=job
 os.environ.update(PULL_U=str(pull),OUT_U=str(out),C102_N=str(cap))
 if job==(cap,20,200,.25,'low',10.25):
  os.environ['SAVE_EDGES']=f'../results/start{cap}.csv'
 else:os.environ.pop('SAVE_EDGES',None)
 r=solve(('articlemax',corner,.99,harness,1,'falling',level))
 return dict(C102_nF=cap,Iup_uA=pull,total_uF=out,**r)
if __name__=='__main__':
 jobs=list(product([10,4.7],[20,60,100],[200,337,400,680],[.025,.25],['low','stress'],[10.25]))
 jobs+=list(product([4.7],[20,60,100],[337,400,680],[.25],['low'],[9.95,10,10.1,10.15,10.2,10.225,10.275,10.3,10.4,10.5]))
 with ProcessPoolExecutor(12) as pool:emit(pool.map(study,jobs),Path('../results/startup.csv'))
