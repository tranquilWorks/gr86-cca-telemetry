"""Run the actual Arduino HAL write rule and both revisions' first GPIO commands."""
import os,sys,subprocess,tempfile
from pathlib import Path
E=Path(__file__).resolve().parents[1]
CORE=Path(os.environ['ESP32_CORE'])/'cores/esp32'
assert CORE.parents[1].name=='3.3.6'
def extract(text,start,end):
    assert text.count(start)==1,start
    return text.split(start,1)[1].split(end,1)[0]
def test(tree):
    folder=tree/'firmware-source/firmware/rev1/cca_telemetry'
    def read(f):return (folder/'src'/f).read_text()
    arduino=(CORE/'esp32-hal-gpio.c').read_text()
    assert 'perimanGetPinBus(pin, ESP32_BUS_TYPE_GPIO) != NULL' in arduino
    rule=extract(arduino,'__digitalWrite(uint8_t pin, uint8_t val) {','\n}')
    assert 'gpio_set_level' in rule and 'log_e' in rule
    assert 'gpio_config(&conf)' in arduino and 'perimanSetPinBus(pin, ESP32_BUS_TYPE_GPIO' in arduino
    snippet=extract((folder/'cca_telemetry.ino').read_text(),'pinMode(board::statusLed, OUTPUT);','analog::begin();')
    snippet+=extract(read('can2.cpp'),'void begin() {','pinMode(board::can2Int')
    snippet+=extract(read('protocol/ports.cpp'),'pinMode(board::usbVbusValid,INPUT);','if (!board::wiredDisplay)')
    snippet+=extract(read('recording/recorder.cpp'),'void isolateAtBoot() {','isolateSocket();')
    code="""
#include <cstdint>
#include <cassert>
#include <cstdio>
#include "board.h"
using gpio_num_t=int;
constexpr unsigned ESP32_BUS_TYPE_GPIO=1,OUTPUT=3,LOW=0,HIGH=1;
unsigned enabled[49],level[49],ignored=0,wrong=0;
int gpio_set_level(int pin,int v){level[pin]=v;return 0;}
void pinMode(unsigned pin,unsigned mode){
 assert(mode==OUTPUT&&!enabled[pin]);enabled[pin]=1;
 unsigned want=pin==15||pin==40;
 if(level[pin]!=want)++wrong;
}
unsigned* perimanGetPinBus(int pin,int){return enabled[pin]?&enabled[pin]:nullptr;}
#define log_e(...) (++ignored)
void digitalWrite(uint8_t pin,uint8_t val){
"""+rule+"""
}
int main(){
 unsigned failures=0;
 for(int mask=0;mask<16;++mask){
   unsigned pins[]={15,40,21,42};
   wrong=0;
   for(int i=0;i<4;++i){
      enabled[pins[i]]=0;
      level[pins[i]]=(mask>>i)&1;
   }
"""+snippet+"""
   for(auto p:pins)assert(enabled[p]==1);
   if(mask==0)printf("%u ",wrong);
   failures+=wrong!=0;
 }
 printf("%u %u",failures,ignored);
}
"""
    with tempfile.TemporaryDirectory() as d:
        exe=Path(d)/'trial'
        subprocess.run(['g++','-std=c++17','-DGR86_E9','-Wall','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all',
                        '-I',folder/'src','-x','c++','-','-o',exe],text=True,input=code,check=True)
        return tuple(map(int,subprocess.check_output([exe],text=True).split()))

if __name__=='__main__':
    assert __debug__
    before=test(E.with_name('E920'))
    after=test(E)
    print('Zero latch errors, wrong startup combinations, ignored writes',before,after)
    assert before==(2,15,48)
    assert after==(0,0,0)
