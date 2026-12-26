"""Inspect the actual issued logger ELF, including both TWAI inhibits and controller workaround."""
import hashlib,os,re,subprocess,sys
from pathlib import Path
E=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(E/'images'))
from route import rows
iso='_ZN3ccaL13canTxIsolatedEv'
start='_ZN3ccaL15serviceCanStartEm'
health='_ZN3ccaL16serviceCanHealthEm'
check='<'+iso+'>'
def sequence(code,items):
    indices=[]
    n=0
    for marker in items:
        while n<len(code) and marker not in code[n][1]:n+=1
        assert n<len(code),marker
        indices.append(n)
        n+=1
    return indices

def audit(folder):
    assert 'CONFIG_TWAI_ERRATA_FIX_LISTEN_ONLY_DOM=y' in (folder/'sdkconfig').read_text().splitlines()
    path=folder/"cca_telemetry.ino.elf"
    issued=(E/"images/cca_telemetry.ino.bin").read_bytes()
    assert hashlib.sha256(path.read_bytes()).digest()==issued[176:208]
    tool=Path(os.environ['ESP32_TOOLS'])/"esp-x32/2511/bin/xtensa-esp32s3-elf-objdump"
    def read(*args):
        return subprocess.check_output([tool,*args,path],timeout=30,text=True)
    def dis(symbol):return rows(read('--disassemble='+symbol))
    def branch(code,idx,count):
        target,=re.findall(r" ([0-9a-f]{8}) <",code[idx][1])
        location=int(target,16)
        return rows(read('-d',f'--start-address={location}',f'--stop-address={location+count}'))
    symbols=read('-t')
    assert 'twai_transmit' not in symbols and 'twai_driver_install' in symbols
    main=dis(start)
    protection=sequence(main,['<twai_start>','<__digitalRead>','beqi a10, 1,'])
    # The branch starts one byte after a padding byte. Decode at the
    # branch target. A linear disassembly misses the second inhibit.
    release=branch(main,protection[-1],14)
    watcher=dis(health)
    fail=branch(watcher,sequence(watcher,[check,'beqz a10,'])[-1],5)
    probes=[
      (main,['movi.n a11, 1','movi.n a10, 15','<__digitalWrite>','<__digitalRead>',
             'beqi a10, 1,','<twai_driver_install>','<twai_driver_install>',
             'movi.n a10, 5','<gpio_reset_pin>','beqz.n a10,','movi.n a11, 1','movi.n a10, 5',
             '<gpio_set_direction>','bnez a10,','60004568 <GPIO+0x568>','movi a9, 0x500',
             's32i.n a9, a8, 0','<delayMicroseconds>',check,'beqz a10,','<twai_start>',
             '<__digitalRead>','beqi a10, 1,']),
      (release,[check,'beqz a10,','movi a11, 0','movi.n a10, 15','<__digitalWrite>']),
      (dis(iso),['60004568 <GPIO+0x568>','movi a9, 0x500','l32i a8, a8, 0','extui a8, a8, 0, 12',
                 'bne a8, a9,','60004020 <GPIO+0x20>','l32i a8, a8, 0','bbsi a8, 5,',
                 'movi.n a10, 5','<gpio_get_level>','addi.n a2, a10, -1','nsau a2, a2','srli a2, a2, 5']),
      (watcher,[check,'beqz a10,','g_lastCanHealthMs','<twai_read_alerts>']),
      (fail,['scheduleCanRestart']),
      (dis('twai_hal_start'),['l8ui a12, a2, 20','beqz a12,','l32i.n a9, a8, 56',
             'movi a11, 128','or a9, a9, a11','s32i.n a9, a8, 56'])]
    count=0
    for code,terms in probes:
        keys=sequence(code,terms)
        for index in keys:
            bad=code.copy()
            bad[index]=(code[index][0],'nop')
            try:sequence(bad,terms)
            except AssertionError:count+=1
            else:raise AssertionError(('ambiguous witness',code[index]))
    print('TWAI listen-only workaround, GPIO5 route, direction, feedback, STB release and monitoring;',count,'altered steps rejected')
if __name__=='__main__':
    assert __debug__
    audit(Path(sys.argv[1]))
