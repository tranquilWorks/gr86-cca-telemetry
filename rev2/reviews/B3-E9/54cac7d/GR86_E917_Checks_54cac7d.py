"""Independent offline checks for GR86 54cac7d. Run from trusted repository root.

Requires Python 3.11+, GNU C++17, and the checked-out E912 and E917 data.
Add --custody for the optional synthetic station test (requires OpenSSL and the
project's fixture dependencies). Uses temporary files only. Exit zero means
the baseline findings reproduced, including failures. Never authorizes hardware.
"""
import argparse
import csv
import inspect
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
E = Path.cwd() / 'rev2/qualification/E917'
B = E / 'buck'
A = E / 'auxiliary'


def require(ok, why):
    if not ok:
        raise RuntimeError(why)


def rows(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream))


def divider(temp):
    # Evaluate the DC stress already present in design.py in the transient solver.
    # Preserve original initial conditions and timestep controls.
    src = (B/'switched.cpp').read_text()
    raw = (B/'stimuli.csv').read_text().splitlines()
    cases = [r for r in raw if r.split(',')[0] in ('maxLDO','upperLowC16')]
    require(len(cases)==2, 'stimulus mismatch')
    stim = temp/'cases.csv'
    stim.write_text('\n'.join([raw[0]]+cases)+'\n')
    prog = temp/'model.cpp'
    exe = temp/'model'
    require(src.count('.0012')==4 and src.count('.0037')==1, 'divider anchors')
    for label, leg, trim in [('as issued','.0012','.0037'),
                             ('100 K + 500 ppm on main legs','.0015','.0037'),
                             ('125 K + 1000 ppm','.002125','.005125')]:
        prog.write_text(src.replace('.0012',leg).replace('.0037',trim))
        subprocess.run(['g++','-std=c++17','-O3','-ffp-contract=off',prog,'-o',exe],check=True)
        subprocess.run([exe,stim,temp],check=True,timeout=300)
        def extrema(path):
            ph = {(r['case'],r['phase']):r for r in rows(path)}
            return (float(ph['maxLDO','charge']['T_min']),
                    float(ph['upperLowC16','release']['P_max']))
        lo, hi = extrema(temp/'phases-HOLD.csv')
        if label=='as issued':
            for actual,saved in zip((lo,hi),extrema(B/'phases-HOLD.csv')):
                require(abs(actual-saved)<1e-6,'base waveform mismatch')
        if label.startswith('125'):
            require(lo<4.9005 and hi>5.0995,'expected two-sided excursion')
        print(f'{label}: T minimum {lo:.8f} V, P maximum {hi:.8f} V, '
              f'spare {(lo-4.9005)*1000:+.3f} / {(5.0995-hi)*1000:+.3f} mV',flush=True)


def reservoir():
    # Disconnect the branch at the bus in the averaged model. The unused store
    # is static. Preserve load waveform, R/L, ESR and converter response.
    sys.path.insert(0,str(A))
    import waveform
    text = inspect.getsource(waveform.step)
    for old, new in [
        ('i0=(load0+ref/(bled+rs)+leak*bled/(bled+rs))/(1+rr/(bled+rs))','i0=load0'),
        ('bus=(b+esr*(line-load+h*store))/(1+esr*g)','bus=b+esr*(line-load)'),
        ('ic=(node-store)/branch-leak','ic=0.'),
        ('ir=(bus-node)/rs','ir=0.')]:
        require(text.count(old)==1,'step anchor '+old)
        text=text.replace(old,new)
    namespace=vars(waveform).copy()
    exec(compile(text,'scratch_step','exec'),namespace)
    paths=waveform.routes()
    comparisons=[]
    for r in rows(A/'load-HOLD.csv'):
        if r['mode']!='metered' or float(r['C206_uF']) not in waveform.FITTED:
            continue
        t=int(r['T_path_C'])
        args={-40:(4.418,319.11,990.,544.,.0001),25:(4.70,330.,997.5,680.,.005),
              125:(4.982,340.89,990.,816.,.01)}[t]
        corner=tuple(float(r[k]) for k in
                     ['Vref_V','model_kHz','local_uF','load_uF','L151_uH','Vin_V'])+args
        loads=(float(r['base_A']),float(r['write_A']))
        params=(paths[t,'L151.2'],corner,loads,float(r['edge_us']))
        control=waveform.step(*params)[0]
        trial=namespace['step'](*params)[0]
        keys=['min_rail_V','max_rail_V','max_source_V']
        require(all(abs(float(r[k])-control[k])<1e-7 for k in keys),'baseline control')
        comparisons.append((loads[0],control,trial,max(abs(control[k]-trial[k]) for k in keys)))
    require(len(comparisons)==24,'24 metered cases')
    print('Maximum change in three extrema over 24 metered cases, mV',
          round(1000*max(r[3] for r in comparisons),5))
    for base,k,op in [(.47,'min_rail_V',min),(.02,'max_source_V',max)]:
        print('Base A',base,k,'fitted and disconnected',
              [round(op(r[j][k] for r in comparisons if r[0]==base),7) for j in (1,2)])

    print('3.35 V, R158 = 4.7 ohm, R168 = 1 kohm, zero leakage, DC drop mV',
          round(3350*4.7/(1000+4.7),4))
    # Trend study only. A real capacitor change alters transfer functions.
    # Use the hot-path R/L, 25 uF on the bus, and 630 mA application/release.
    for freq in (20,10):
        for cs in (25,40):
            trial=[]
            for rv in (3.293299,3.406892):
                corner=(rv,freq,cs,25,8.16,4.55,4.982,340.89,990.,816.,.01)
                for slew in (.1,5.):
                    values,_=namespace['step'](paths[125,'L151.2'],corner,(.020,.650),slew)
                    trial.append(values['max_source_V'])
            print(f'Without auxiliary branch, {freq} kHz, {cs} uF local, peak {max(trial):.6f} V')


def slots():
    # Repo design/fit.py assumptions vs standard JLCPCB capability.
    # https://jlcpcb.com/capabilities/pcb-capabilities
    for undersize,position in ((.05,.05),(.08,.05),(.08,.075)):
        slack=(.85-undersize-.52)/2-position-.025-6.15*math.sin(math.radians(.5))
        print('C407 slot undersize and position mm',undersize,position,
              'lateral spare, um',round(1000*slack,3))


def custody():
    # Two incomplete erased first reads, with separate signed approvals in an
    # isolated test station. Exercise A -> B -> A receipt reuse with new I05 IDs.
    os.chdir(E)
    os.environ.pop('GR86_I05_CUSTODY',None)
    sys.path.insert(0,str(E/'tools'))
    from gate_test import Unit,PROFILES,stamp,now,station,encode,sha256,identity,openssl
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp)
        private,public=base/"synthetic.private",base/"synthetic.pub"
        openssl("genpkey","-algorithm","Ed25519","-out",private)
        openssl("pkey","-in",private,"-pubout","-out",public)
        u=station(base,public)
        original=u.doc["after_i04"]
        for i in (2,3):
            u.begin("logger")
            before=set(u.station.glob("*/hold.json"))
            short=b"\xff"*((PROFILES["logger"][1]<<20)-1)
            u.file("logger","initial.bin").write_bytes(short)
            cap=dict(u.read("logger","capture"),initial_sha256=sha256(short).hexdigest())
            u.file("logger","capture.json").write_bytes(encode(cap))
            u.cmd("preflight",*u.opt("logger"),why="full dump length")
            hold,=set(u.station.glob("*/hold.json"))-before
            signed=stamp(now())
            fresh=Unit(base,u.station,i)
            if i==3:
                fresh.doc["after_i04"]=original
                fresh.log()
            proposal=dict(decision="REACQUIRE ONLY",hold_sha256=sha256(hold.read_bytes()).hexdigest(),
                      new_request={k:v for k,v in identity(fresh.doc).items() if k!="i04_utc"},reviewer="synthetic independent test",signed_utc=signed)
            ticket=fresh.folder/"disposition.json"
            ticket.write_bytes(encode(proposal))
            openssl("pkeyutl","-sign","-inkey",private,"-rawin","-in",ticket,"-out",str(ticket)+".sig")
            u=fresh
        u.ok_target("logger")
        u.ok_target("display")
        print("after_i04 reused",u.doc["after_i04"]==original,"Pack",u.cmd("pack",str(base/"test.zip")))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--custody',action='store_true')
    args=parser.parse_args()
    require(__debug__, 'Disable Python optimization')
    tree=subprocess.check_output(['git','rev-parse','HEAD:rev2/qualification/E917'],text=True).strip()
    require(tree=='fb71ea19dfed5e7b4e50a9693d5caa1132e65089','Wrong E917 tree')
    subprocess.run(['sha256sum','--quiet','-c','SHA256SUMS'],cwd=E,check=True)
    with tempfile.TemporaryDirectory() as tmp:
        divider(Path(tmp))
    reservoir()
    slots()
    if args.custody:
        custody()
    print('Review evidence only. HOLD.')
