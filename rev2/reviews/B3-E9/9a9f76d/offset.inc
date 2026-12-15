    class Bias(Corner):
        def __init__(self):
            super().__init__()
            self.resetDone=False
            self.idx=0
        def reboot(self):
            self.resetDone=True
            return super().reboot()
        def command(self,s):
            old=self.signal
            if self.resetDone and self.mode=='open' and s=='CAL RAW':
                self.idx+=1
                self.signal += .0004 if self.idx%2 else -.0004
            out=super().command(s)
            self.signal=old
            return out
    f=Bias();report={};run(f.device,f,report,True)
    e=[r[3] for r in report['open_signal']]
    print(report['verdict'],report['bounds'],report['retest'],e,max(map(abs,e))+max(e)-min(e)+.0022)
    assert report['retest']['SIG']<=report['bounds']['SIG']<max(map(abs,e))+max(e)-min(e)+.0022
