"""Align the two revision-specific schematic title blocks with the board mark; preserve circuit and component identity."""
import argparse,re
from pathlib import Path
def update(cad,version):
    board=(cad/'GR86_Rev1.kicad_pcb').read_text();assert f'GR86 R2D {version} TRIAL' in board
    for name in ('GR86_Rev1','Power_5V'):
        f=cad/(name+'.kicad_sch');s=f.read_text()
        pattern=r'\(rev "R2D PWR-E4\.\d+ trial( schematic)?"\)'
        s,n=re.subn(pattern,lambda m:f'(rev "R2D PWR-{version} trial{m[1] or ""}")',s);assert n==1
        s,n=re.subn(r'\(date "2026-12-\d+"\)','(date "2026-12-11")',s,count=1);assert n==1
        f.write_text(s)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('cad',type=Path);p.add_argument('version');update(**vars(p.parse_args()))
