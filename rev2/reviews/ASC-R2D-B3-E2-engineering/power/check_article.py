from refine import *
if __name__=='__main__':
 jobs=[('article','stress',.99,.25,1,'rising',v) for v in (12,16)]
 jobs.extend(('article',k,.99,.25,slew,d,v) for k,d,slew,v in product(['low','stress','high'],['rising','falling'],[.1,10],[8.26,10.25,10.75,11,11.25]))
 jobs.extend(('article',k,.99,.25,1,'rising',v/1000) for k,v in product(['low','stress','high'],range(10600,11300,25)))
 with ProcessPoolExecutor(4) as pool:emit(pool.map(solve,jobs[int(os.getenv('SKIP',0)):]),Path(sys.argv[1]))

