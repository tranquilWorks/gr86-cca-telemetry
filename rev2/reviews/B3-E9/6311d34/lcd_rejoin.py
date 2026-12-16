"""Run python lcd_rejoin.py /path/to/rev2/qualification/E9. Moves reset to first sample just after HELLO, requiring another HELLO for valid data."""
from pathlib import Path
import sys,tempfile,subprocess
e9=Path(sys.argv[1]).resolve()
s=(e9/'display/rate.py').read_text().split('    import sys,csv,bisect')[0]
s=s.replace('Dash connected;', 'Dash connected; bool armed=false;uint64_t resetTime=0;int dropped=0;')
s=s.replace('connected=Dash{};rejoined=true;', '''armed=true;
     }
     if(armed && !rejoined && msg.type==REV1_SAMPLE_BATCH) {
       connected=Dash{};rejoined=true;resetTime=busy;''')
s=s.replace('assert(rev1_get_u16(msg.payload)==6);','''if(resetTime){
     if(!connected.valid(2,busy/1000))++dropped;
     else {printf("REJOIN reset-to-valid=%llu lost=%d\\n", (unsigned long long)(busy-resetTime),dropped);resetTime=0;}
   }
   assert(rev1_get_u16(msg.payload)==6);''')
exec(s)
with tempfile.TemporaryDirectory() as tmp:
    run(e9,Path(tmp))
    for tick in [1000,4970,5040]:
        data=subprocess.check_output([tmp+'/rate',str(tick),'0','32','0','30000','1000','2','5500','1'],text=True)
        print(tick,[a for a in data.splitlines() if 'REJOIN' in a or 'TEST' in a])
        assert 'REJOIN reset-to-valid=' in data
        if tick==4970:
            assert 'reset-to-valid=1003940 lost=32' in data and 'TEST 4970 4970 96 23 ' in data
