from input_study import *
def solve(job):
 for step in (2.5,1.25,.625):
  r=run((*job,step,.02))
  if r['solved']:break
 return r
if __name__=='__main__':
 jobs=[('gate','stress',.99,.25,1,'rising',11.1)]
 for d,center in (('rising',10.75),('falling',10.3)):
  for k in ('stress','high','low'):
   for v in ([round(center+i*.025,3) for i in range(-5,6)]+[8.26,10.9,11.2,11.35]):
    jobs.append(('gate',k,.99,.25,1,d,v))
   for slew in [.1,10]:
    for v in [8.26,center,11.1]:
     jobs.append(('gate',k,.99,.25,slew,d,v))
 with ProcessPoolExecutor(6) as pool:emit(pool.map(solve,jobs[int(os.getenv('SKIP','0')):]),Path(sys.argv[1]))

