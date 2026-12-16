    class Pair(Corner):
        def __init__(self,bias):
            super().__init__()
            self.bias=bias
            self.saved=[]
        def command(self,s):
            orig=self.signal
            if self.mode=='high' and s=='CAL RAW':
                self.signal += self.bias
                parsed=super().command(s)
                self.signal=orig
                self.saved.append((parsed,self.signal,self.exc))
                return parsed
            return super().command(s)
    for bias in [.000,.003,.040]:
        f=Pair(bias)
        report={}
        run(f.device,f,report,True)
        print('Injected',bias,'V',report['verdict'],report['bounds'],report['ratio'],report['retest'])
        def volts(k,r):
            a,b,c,d=report['fits'][k]
            return c+(r-a)*(d-c)/(b-a)
        print('saved pairs', len(f.saved))
        for reply,true_s,true_e in f.saved:
            s,e=map(float,reply.split()[-2:])
            ps=volts('SIG',s)
            pe=volts('EXC',e)
            print(reply,'signal err V',ps-true_s,'ratio observed', ps/pe, 'ground truth',true_s/true_e,'difference',ps/pe-true_s/true_e)
