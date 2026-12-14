from refine import *
if __name__=='__main__':
 jobs=[(c,k,.99,.25,1,d,v) for c,k,d,v in product(['articlemin','articlemax'],['low','stress','high'],['rising','falling'],[8.26,10.25,10.75,11,11.25,12,16])]
 with ProcessPoolExecutor(12) as pool:emit(pool.map(solve,jobs[int(os.getenv('SKIP',0)):]),Path(sys.argv[1]))

