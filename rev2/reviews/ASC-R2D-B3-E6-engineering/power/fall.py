from refine import *
if __name__=='__main__':
 jobs=[('articlemax','low',.99,.25,1,'falling',v/1000) for v in range(9850,10451,25)]
 with ProcessPoolExecutor(12) as pool:emit(pool.map(solve,jobs[int(os.getenv('SKIP',0)):]),Path(sys.argv[1]))

