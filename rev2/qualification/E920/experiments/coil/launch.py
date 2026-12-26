"""Optional L121 DCR contrast using the issued switched harness. No physical data."""
from contextlib import redirect_stdout
from pathlib import Path
import argparse
import csv
import io
import os
import shutil
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
PCB = '6336da91507fb06dad61b83387dd0f436b414441b2adaa2e6e4bb6bb765d7328'
# Each row changes just these three resistance coefficients in one source location.
# First always matches the unmodified native immediate-launch replay, including FET losses.
COLD = .0247 * .90 * (1 - 60 * .00393)
CASES = [
    ('issued', .042, .150, .085),
    ('DCR20', .0247, .150, .085),
    ('DCRmin', COLD, .150, .085),
    ('DCRmin_FETtyp', COLD, .095, .045),
]
FIELDS = 'IL_high_A winding_spare_mA shunt_spare_mA minimum_guard_mV X_spare_mV Y_spare_mV sd_X sd_Y KCL_nA'.split()


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def run(product, tmp, label):
    # All imports are from the issued simulation directory. Do not import any network client.
    from hashlib import sha256
    check(sha256((product/'cad/GR86_Rev1.kicad_pcb').read_bytes()).hexdigest() == PCB, 'wrong issue')
    buck = product/'buck'
    sys.path.insert(0, str(buck))
    import input_socket as socket
    import input_tps
    kind = 'launch' if label == 'cold' else 'tps'
    with (buck/f'pwm80-{kind}-HOLD.csv').open() as f:
        controls = list(csv.DictReader(f))
    for table in ['native','terminals','returns']:
        shutil.copyfile(buck/f'pwm80-{table}-HOLD.csv', tmp/f'pwm-{table}-HOLD.csv')
    items = []
    for idx in ((8,15) if kind=='launch' else (229,269,271)):
        if kind=='launch':
            case = list(socket.launches(label))[idx]
            base, = [q for q in controls if q['matrix']==label and int(q['index'])==idx]
        else:
            case = (*list(input_tps.trials())[idx],None,None,0.)
            base = controls[idx]
        check(base['matrix']==label and base['profile']==case[0][0]
              and base['card_uF']=='34.788', 'wrong launch')
        variants = CASES if idx==8 else [CASES[0], CASES[2]]
        for coef in variants:
            items.append((idx,case,base,coef))
    initial = socket.instrument
    anchor = 'double dcr=c.side?.042:.0247, rh=c.side?.15:.095, rl=c.side?.085:.045;'
    start = 'Files logs(argv[2]);'
    # Reads a local contrast index exactly once per executable invocation.
    def instrument(*args):
        source = initial(*args)
        check(source.count(anchor) == source.count(start) == 1, 'switched harness changed')
        return ('static double rd=-1,rh1=-1,rl1=-1;\n' + source.replace(start, start +
            '\n    ifstream coef(string(argv[2])+"/coil");\n'
            '    if (!(coef>>rd>>rh1>>rl1) || !(rd>0&&rh1>0&&rl1>0)) return 43;')
            .replace(anchor, 'double dcr=rd, rh=rh1, rl=rl1;'))
    original = socket.build
    def build(p, folder, *args):
        job, r = original(p, folder, *args)
        check(job['changes']['divider_extreme'] == -1 and job['changes']['L_uH'] == 14.08,
              'resistance or L anchor')
        (folder/'coil').write_text(' '.join(map(str, items[int(folder.name)][3][1:])))
        return job, r
    try:
        socket.instrument, socket.build = instrument, build
        with redirect_stdout(sys.stderr):
            rows = socket.solve(tmp, tmp/label, label, lambda _: [item[1] for item in items], False)
    finally:
        socket.instrument, socket.build = initial, original
    out = []
    for (idx,case,base,coef), row in zip(items,rows,strict=True):
        tag,rd,rh,rl=coef
        if tag=='issued':
            for k in FIELDS:
                check(abs(float(row[k])-float(base[k])) < 2e-6, 'native mismatch '+label+' '+k)
        # Front-loaded and triple-rate charging rows remain negative controls even
        # if terminal currents happen to meet the separate circuit ceiling.
        check(row['profile_ok']==(idx in (8,229)), (label, idx, tag, 'socket profile'))
        check(row['conditional_screen']==(idx!=271), (label, idx, tag, 'electrical verdict'))
        out.append(dict(table=kind,matrix=label,launch=idx,trial=tag,profile=row['profile'],
                        profile_ok=row['profile_ok'],electrical_ok=row['conditional_screen'],
                        DCR_mOhm=f'{1000*rd:.6f}',
                        HS_mOhm=round(1000*rh), LS_mOhm=round(1000*rl),
                        **{k:f'{float(row[k]):.6f}' for k in FIELDS}, status='HOLD'))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--product', type=Path, default=BASE)
    parser.add_argument('--print', action='store_true', dest='emit')
    a = parser.parse_args()
    for key in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','SD_JOBS','MKL_NUM_THREADS']:
        os.environ[key] = '1'
    # Two terminal matrices on the 80% width branch.
    with tempfile.TemporaryDirectory() as out:
        rows = []
        for label in ('cold', 'hot'):
            rows.extend(run(a.product.resolve(), Path(out), label))
    f = io.StringIO()
    w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    if a.emit:
        sys.stdout.write(f.getvalue())
    else:
        check((HERE/'launch-HOLD.csv').read_text()==f.getvalue(), 'cold launch table changed')
        print('L121 cold contrast checked, 12 rows, five native controls, all HOLD')


if __name__ == '__main__':
    main()
