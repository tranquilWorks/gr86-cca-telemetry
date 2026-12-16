"""Fresh challenges in a synthetic fixture. No connection to hardware."""
import copy
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import zlib

import phase
from calibrate import Simulation


def instant(day,purpose,stage,hour=None):
    t=('10:22','10:24') if purpose=='functional' else ('07:32','07:33')
    if hour is not None:t=(f'{hour:02d}:13',f'{hour:02d}:14')
    return day+'T'+t[phase.STAGES.index(stage)]+':00.000000Z'


def proof_for(folder, meta, purpose, token, hour=None):
    station = json.loads((folder/'station').read_bytes())
    context = phase.identity(folder/'station', station, meta, purpose)
    fixture = Simulation()
    fixture.device, fixture.boot = station['unit'], token
    fixture.power_on()
    proof = dict(context=context)
    for stage in phase.STAGES:
        salt = hashlib.sha256(f'synthetic {stage} {token}'.encode()).hexdigest()[:32]
        started=instant(meta['utc_date'],purpose,stage,hour)
        command = 'CAL BOOT '+phase.nonce(context,stage,salt,started,proof.get('begin'))
        proof[stage] = dict(salt=salt, command=command,started_utc=started,finished_utc=started,
                            reply=fixture.command(command)+'\n', show=station['post_cycle'])
    fixture.off()
    return json.dumps(proof)


def acquire(folder, run, purpose):
    """Drive both interactive stages through their real stdin/stdout."""
    nonce_set = set()
    station = json.loads((folder/'station').read_bytes())
    fixture = Simulation()
    fixture.device = run['unit']
    fixture.boot = int(station['after_boot'],16)
    fixture.power_on()
    fixture.reboot()
    for stage in phase.STAGES:
        # Keep clock injection confined to this synthetic subprocess. The
        # production entry point has no override for the acquisition clock.
        start=instant(run['utc_date'],purpose,stage)
        runner=('import runpy,sys;sys.path.insert(0,sys.argv[1]);sys.path.insert(0,sys.argv[2]);'
                'import utc_time;now=utc_time.parse(sys.argv[3]);utc_time.now=lambda:now;'
                'sys.argv=sys.argv[4:];runpy.run_path(sys.argv[0],run_name="__main__")')
        args = [sys.executable,'-c',runner,Path(phase.__file__).parent,phase.root/'station',
                start,str(Path(phase.__file__)), stage, str(folder)]
        if stage == 'begin':
            args.extend(['--purpose',purpose,'--lot',run['lot'],'--harness',run['harness'],
                         '--media',run['media'],'--image-sha256',run['logger_sha']])
            assert subprocess.run(args, capture_output=True).returncode != 0
            args.append('--off-connection-verified')
        with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
            command = child.stdout.readline().decode().rstrip('\n')
            assert command.startswith('CAL BOOT ') and command not in nonce_set
            nonce_set.add(command)
            child.stdin.write((fixture.command(command)+'\r\n').encode())
            child.stdin.flush()
            assert child.stdout.readline() == b'CAL SHOW\n'
            child.stdin.write(phase.canonical(station['post_cycle']).replace('\n','\r\n').encode()+b'\r\n')
            child.stdin.flush()
            expected=f'{purpose} {stage} boot {fixture.boot:016X}'
            assert expected.encode() in child.stdout.read() and child.wait()==0
        assert subprocess.run(args, capture_output=True).returncode != 0
    fixture.off()
    return (folder/'phase').read_bytes()


def capture_cli(trial):
    folder, run = trial.folder, trial.run
    path = folder/'phase'
    previous = path.read_bytes()
    path.unlink()
    actual = acquire(folder,run,'installed')
    path.write_bytes(previous)
    (folder/'phase-start.json').unlink()
    trial('A07 live challenges, shutdown 2 then installed 3, CRLF', changes=dict(phase=actual))


def check_phase(trial):
    capture_cli(trial)
    station = trial.doc('station')
    raw = trial.doc('phase')
    for label,key,value,reason in [
            ('phase swap','purpose','functional','phase or setup'),
            ('wrong image','logger_sha','f'*64,'phase or setup'),
            ('live reconnection','connected_while_off',False,'phase or setup')]:
        p = copy.deepcopy(raw)
        p['context'][key] = value
        trial('A07 '+label, reason, dict(phase=p))
    end = raw['finish']
    reply,show = end['reply'], end['show']
    for label,key,value,reason in [
            ('stale nonce','command',raw['begin']['command'],'stale phase'),
            ('stale echo','reply',raw['begin']['reply'],'phase challenge echo'),
            ('other MAC','reply',reply.replace(reply.split()[2],'F'*16),'phase challenge echo'),
            ('reboot','reply',reply.replace('0000000000000003\n','0000000000000004\n'),'phase reboot'),
            ('counter','show',show.replace('revision=6','revision=7'),'phase calibration drift'),
            ('fitted SIG','show',show.replace('0.321973','0.321974'),'phase calibration drift'),
            ('CRC','show',show.replace(station['crc'],'FFFFFFFF'),'phase calibration drift')]:
        p = copy.deepcopy(raw)
        assert p['finish'][key] != value
        p['finish'][key] = value
        trial('A07 '+label, reason, dict(phase=p))
    for token in (1,2):
        trial('A07 station boot '+str(token), 'station boot replay',
              dict(phase=proof_for(trial.folder,trial.run,'installed',token)))
    data = (trial.folder/'pressure').read_bytes()
    def patched(offset, payload):
        changed = bytearray(data)
        changed[offset:offset+len(payload)] = payload
        start = offset//32*32
        struct.pack_into('<I', changed, start+28, zlib.crc32(changed[start:start+28]))
        return bytes(changed)
    # Recompute the entire chain after each fault. A CRC failure alone
    # would never exercise continuity of the selected mounting or map.
    def seal(data):
        seed=struct.unpack_from('<I',data,4)[0]
        for at in range(64,len(data),32):
            seed=zlib.crc32(struct.pack('<I',seed)+data[at:at+28])
            struct.pack_into('<I',data,at+28,seed)
        return bytes(data)
    late=bytearray(data)
    struct.pack_into('<IQ',late,4,zlib.crc32(struct.pack('<IQ',4,1400000)),1400000)
    struct.pack_into('<I',late,28,zlib.crc32(late[:28]))
    trial('A07 pre-mount publications','publication before mount',dict(pressure=seal(late)))
    from pressure_test import grid,recording
    installed=dict(station,installed_boot=trial.run['installed_boot'])
    pts=grid(installed,trial.run)
    example=bytearray(recording(installed,[pts[0],dict(pts[0],t_us=1020000),*pts[1:]]))
    trial('A07 additional intervening measurement',changes=dict(pressure=bytes(example)))
    assert example[12*32:12*32+3]==b'GO1'
    example[12*32+24]^=1
    trial('A07 changed calibration CRC between selected steps','calibration mismatch',dict(pressure=seal(example)))
    for label, value, reason in [
            ('station GR1',patched(40,struct.pack('<Q',2)),'boot mismatch'),
            ('other MAC in GB1',patched(48,b'\x04'),'MAC or boot mismatch'),
            ('wrong source ID',patched(16,b'\x00'*8),'pressure source'),
            ('remount',patched(58,b'\x02'),'recording start'),
            ('relabelled family',patched(36,b'\x05'),'family seed'),
            ('interrupted',data[:-1],'invalid pressure recording'),
            ('missing tail group',data[:-96],'missing pressure publication'),
            ('concatenated boot',data+data,'invalid pressure recording')]:
        trial('A07 '+label,reason,dict(pressure=value))
