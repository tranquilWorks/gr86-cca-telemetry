"""Signed movement of like tests. A minimum can move to a different trace."""
import csv
import meshing as h


def read(file):
    with file.open() as f:
        return list(csv.DictReader(f))


def channels(panel,old,now,bank,label,style):
    keys={
      'starts':('upper_guard_mV','lower_after_mV','reset_acquire_mV','peak_spare_A',
                'FB_max_spare_pct','PG_hold_pct','fixed_reverse_A','mean_floor_mV','complete_us','hs_pos_A'),
      'spectral':('phase_reserve_deg','gain_reserve_dB','sample_reserve','Ton_margin_us','Toff_margin_us'),
      'steps':('low_mV','high_mV','lower_guard_mV','upper_guard_mV','sensor_hold_mV','U202_hold_mV',
               'FB_low_reserve_pct','FB_high_reserve_pct','steady_ripple_mV','peak_headroom_A',
               'J801_low_mV','J801_high_mV','lat7','lat8','off7','off8')
    }
    for k in keys[panel]:
        factor=1000. if k.startswith(('lat','off')) else 1.
        a,b=float(old[k])*factor,float(now[k])*factor
        yield dict(panel=panel,bank=bank,loss=label,style=style,metric=k+('_mV' if factor==1000. else ''),
                   cluster_id=old[k+'_id'] if k+'_id' in old else old['id'],
                   placed_id=now[k+'_id'] if k+'_id' in now else now['id'],
                   cluster=a,placed=b,placed_minus_cluster=b-a)


def emit():
    for panel,source in (('starts','start'),('spectral','returns'),('steps','steps')):
        prior=read(h.BANK/f'mixed-{source}-HOLD.csv')
        used=set()
        for row in read(h.HERE/f'{panel}-HOLD.csv'):
            if panel=='starts':
                if row['bank']=='prebias300':
                    continue
                tag,style,loss=row['bank'],'launch',row['profile']
                ident=('bank','temp_C','dc_sign','VIN_V','f_kHz','L_uH','load_A','prebias_V','I_SS_uA')
                matches=[p for p in prior if all(p[k]==row[k] for k in ident)]
            else:
                if not (row['pgnd']=='U151.17' and row['G_factor']=='1' and row['physical']=='True'
                      and row['processor_return']=='U201.1' and row['forced_mesh_mm']=='0'):
                    continue
                tag=row['test']
                if tag in ('off8','charged','floor'):
                    continue
                if panel=='spectral':
                    style,loss=row['sweep'],row['Z']
                    matches=[p for p in prior if (p['test'],p['sweep'],p['profile'])==(tag,style,loss)]
                else:
                    style,loss=row['kind']+'-'+row['band'],row['profile']
                    matches=[p for p in prior if (p['test'],p['kind']+'-'+p['band'],p['profile'])==(tag,style,loss)]
            h.check(len(matches)==1,(panel,tag,style,loss))
            control=matches[0]
            if panel!='starts':
                s=(tag,style,loss)
                h.check(s not in used and all(abs(float(row[k])-float(control[k]))<1.e-6
                      for k in ('local_uF','remote_uF','C803_bank_uF')),'identical trial population')
                used.add(s)
            yield from channels(panel,control,row,tag,loss,style)

