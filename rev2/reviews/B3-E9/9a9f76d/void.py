from pathlib import Path
import sys
sys.argv=['test_withdraw.py','.']
s=Path('desktop/test_withdraw.py').read_text()
s=s.replace('GNRMC,000010.00,V,,,,,,,141226,,,N','GNRMC,000010.00,V,,,,,,,,,,N').replace('&& g_gpsDuplicateRmcEpochs==1','')
s=s.replace("assert idx[0]['review'] and not rows[0]['value'] and 'withdrawn' in rows[0]['quality']","print('row 0', rows[0])")
exec(s)
assert not idx[0]['review'] and float(rows[0]['value'])==33.75
