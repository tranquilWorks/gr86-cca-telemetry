"""Check withdrawal and re-acquisition on live channels and captured data."""
import tempfile,subprocess,csv
from pathlib import Path
from rmc_probe import src,code,Writer,run
code+=r'''
int main() {
 // An undated void cannot create a new epoch or cross a stale day boundary.
 gps::SolutionEpoch clock;
 gps::RmcData fix;
 fix.has_time=fix.has_date=fix.valid=true;
 fix.year=2026;fix.month=12;fix.day=14;fix.hour=23;fix.minute=59;fix.second=59;
 assert(clock.observe(fix,100)==gps::EpochResult::First);
 auto v=fix;v.valid=v.has_date=false;
 assert(clock.observe(v,500100)==gps::EpochResult::Duplicate);
 assert(clock.observe(v,500101)==gps::EpochResult::Missing);
 v.hour=v.minute=v.second=0;
 assert(clock.observe(v,500102)==gps::EpochResult::Missing);
 ++fix.day;fix.hour=fix.minute=fix.second=0;
 assert(clock.observe(fix,500110)==gps::EpochResult::Advanced);
 assert(clock.observe(v,500111)==gps::EpochResult::Duplicate);
 v.second=1;
 assert(clock.observe(v,500112)==gps::EpochResult::Missing);
 v.has_time=false;
 assert(clock.observe(v,500113)==gps::EpochResult::Missing);
 assert(clock.arrivalUs()==500110);
 sentence("GPRMC,000010.00,A,3345.0,N,11200.0,W,10,0,141226,,,A",1110000);
 uint8_t m[12]; wired::sample(REV1_CH_LATITUDE,1110001,m);
 assert(m[2]==REV1_VALID);
 sentence("GNRMC,000010.00,V,,,,,,,141226,,,N",1120000);
 wired::sample(REV1_CH_LATITUDE,1120001,m);
 assert(m[2]==REV1_UNAVAILABLE && g_gpsDuplicateRmcEpochs==1);
 fprintf(stderr,"live channel after duplicate = unavailable, duplicate count %d, RMC epochs saved %d\n",g_gpsDuplicateRmcEpochs,g_gpsRmcSequence);
 sentence("GPRMC,000010.00,A,3345.0,N,11200.0,W,10,0,141226,,,A",1130000);
 wired::sample(REV1_CH_LATITUDE,1130001,m);
 assert(m[2]==REV1_UNAVAILABLE && g_gpsRmcSequence==1);
 sentence("GPRMC,000011.00,A,3345.0,N,11200.0,W,10,0,141226,,,A",2110000);
 sentence("GNRMC,000011.00,A,3345.0,N,11200.0,W,10,0,141226,,,A",2120000);
 wired::sample(REV1_CH_LATITUDE,2120001,m);
 assert(m[2]==REV1_VALID && g_gpsRmcSequence==2);
 sentence("GPRMC,000012.00,A,3345.0,N,11200.0,W,10,0,141226,,,A",3110000);
 sentence("GPRMC,000013.00,V,,,,,,,141226,,,N",4110000);
 sentence("GNRMC,000013.00,A,3345.0,N,11200.0,W,10,0,141226,,,A",4120000);
 wired::sample(REV1_CH_LATITUDE,4120001,m);
 assert(m[2]==REV1_UNAVAILABLE && g_gpsRmcSequence==4);
}
'''
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp)
    subprocess.run(['c++','-std=c++17','-I',str(src),str(src/'gps_nmea.cpp'),str(src/'protocol/live.cpp'),'-x','c++','-','-o',str(p/'probe')],input=code,text=True,check=True)
    for variant in ('dated','undated'):
        if variant=='undated':
            source=code.replace('GNRMC,000010.00,V,,,,,,,141226,,,N','GNRMC,000010.00,V,,,,,,,,,,N')
            subprocess.run(['c++','-std=c++17','-I',str(src),str(src/'gps_nmea.cpp'),str(src/'protocol/live.cpp'),'-x','c++','-','-o',str(p/'probe')],input=source,text=True,check=True)
        output=subprocess.check_output([p/'probe'])
        if variant=='dated':first=output
        else:assert first==output
    w=Writer(p,1,123)
    for i in range(0,len(output),32):
        raw=output[i:i+32]
        if raw[:3]==b'GT2':
            t=int.from_bytes(raw[8:16],'little')-110000
            w.add('GP1',t,1,1000000,1,t//1000000)
        w.add(raw[:3].decode(),int.from_bytes(raw[8:16],'little'),raw[3],raw[16:28],fmt='12s')
    out=p/'data'
    idx=run([w.path],out,100)
    folder=out/idx[0]['folder']
    with (folder/'channels.csv').open() as f: rows=list(csv.DictReader(f))
    assert idx[0]['review'] and not rows[0]['value'] and 'withdrawn' in rows[0]['quality']
    assert len(rows)==12 and float(rows[3]['value'])==33.75 and not rows[-1]['value']
    print('index.review',idx[0]['review'],'first latitude',rows[0]['value'],'quality',rows[0]['quality'])
