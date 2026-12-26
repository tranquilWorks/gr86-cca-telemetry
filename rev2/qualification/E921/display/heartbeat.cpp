// Isolate the receiver from the logger. Perturb each counter independently.
#include "dash/dash.h"
#include <cassert>
#include <cstdio>
#include <initializer_list>
int main(){
  uint8_t hello[16]{}, body[32]{1,2,REV1_SD_READY};
  rev1_put_u32(hello+8,REV1_SCHEMA_ID);
  rev1_put_u16(hello+12,REV1_SCHEMA_REVISION);
  wired::Packet reply;
  unsigned checks=0;
  for(uint32_t start: {0u,UINT32_MAX-30}){
    for(unsigned offset: {4,20,28}){
      const unsigned last=offset==4?2500:offset==20?64999:1200;
      for(auto us: {0u,1500u,150000u}){
        Dash d;
        rev1_put_u64(hello,44);
        d.frame({REV1_HELLO,0,1,900,hello,16},start,reply);
        constexpr unsigned wireUs=40*(REV1_HEADER_SIZE+32+REV1_CRC_SIZE+2);
        const auto transit=(wireUs+us+999)/1000;
        rev1_put_u32(body+offset,last-50-transit);
        d.frame({0x30,0,2,1000,body,32},start,reply,us);
        assert(d.storageAt(start+50)==2 && d.storageAt(start+51)==4);
        assert(d.storageAt(start+1500)==4 && d.lossWarning==false);
        rev1_put_u32(body+offset,UINT32_MAX);
        d.frame({0x30,0,3,2000,body,32},start+1510,reply);
        assert(d.storageAt(start+1510)==4);
        rev1_put_u32(body+offset,0);
        rev1_put_u32(body+8,9);
        d.frame({0x30,0,4,3000,body,32},start+1520,reply);
        assert(d.storageAt(start+1520)==2 && d.lossWarning);
        d.frame({REV1_HELLO,0,5,4000,hello,16},start+1750,reply);
        assert(d.storageAt(start+1520+1999-d.transportMs)==4);
        assert(d.storageAt(start+1520+2000-d.transportMs)==0);
        d.frame({REV1_HELLO,0,6,5000,hello,16},start+3850,reply);
        assert(d.lossWarning && !d.storageAt(start+3850));
        d.frame({0x30,0,4,3000,body,32},start+3851,reply);
        assert(d.lossWarning && !d.storageAt(start+3851));
        rev1_put_u64(hello,45);
        rev1_put_u32(body+8,0);
        d.frame({REV1_HELLO,0,7,10,hello,16},start+3860,reply);
        assert(!d.lossWarning && !d.storageAt(start+3860));
        d.frame({0x30,0,8,20,body,32},start+3861,reply);
        assert(d.storageAt(start+3861)==2);
        rev1_put_u32(body+16,UINT32_MAX);
        d.frame({0x30,0,9,21,body,32},start+3862,reply);
        assert(d.storageAt(start+3862)==4);
        rev1_put_u32(body+16,0);
        checks++;
      }
    }
  }
  std::printf("PASS %u independent expiry, replay, wrap and reboot sequences\n",checks);
}
