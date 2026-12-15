  for(int phaseUs:{50000,125000,200000}){
    auto test=m;
    int visible=0, sent=0, frames=0;
    uint64_t t0=t+1000000ULL;
    for(unsigned sec=0;sec<60;sec++){
        uint64_t now=t0+sec*1000000;
        assert(test.next(now,packet)==1&&packet[0]==4);
        test.indication(true,now+1000);
        int delta=sec*10;
        some[11]=some[12]=0;some[13]=delta>>8;some[14]=delta;
        test.values(some,sizeof(some),now+1500);
        test.values(best,5,now+1800);sent++;
        // confirmed force-update lap and delta both, then nine legal delta-only changes
        test.snapshot(true,now+3000,lap);
        assert((rev1_get_u16(lap+2)&5)==5);
        int nextDelta=1;
        for(int i=0;i<4;i++){
          const int arrival=i*250000+phaseUs;
          while(nextDelta*100000<=arrival){
              delta=sec*10+nextDelta;
              some[13]=delta>>8;some[14]=delta;
              test.values(some+10,5,now+nextDelta*100000);
              nextDelta++;
          }
          test.snapshot(true,now+arrival,lap);
          unsigned frameTime=1000+sec*1000+arrival/1000;
          dash.lastHello=frameTime;
          deliver(frameTime);
          frames++;
          visible+=dash.lapVisible(frameTime);
        }
    }
    printf("phase=%d us; %d complete acknowledged refreshes; %d/%d frames showing lap and delta\n",phaseUs,sent,visible,frames);
  }
#endif
}
