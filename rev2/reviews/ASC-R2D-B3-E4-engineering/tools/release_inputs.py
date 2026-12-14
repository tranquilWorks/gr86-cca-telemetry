"""Cross-check manufacturing inputs against extracted pads and the intended population."""
from pathlib import Path
import csv,json,math,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'power'))
from limits import checks
def load():
 result={}
 for f in ('evidence/CPL','evidence/labels','evidence/BOM','evidence/paste-links','forms/material','evidence/placement-datums','review/transitions','evidence/webs','results/fullFinal'):
  with open(f+'.csv') as h:result[f.split('/')[-1]]=list(csv.DictReader(h))
 result['board']=json.loads(Path('evidence/board.json').read_text())
 return result
def require(flag,message):
 if not flag:raise ValueError(message)
def validate(data):
 b=data['board']
 places={r['Designator']:r for r in data['CPL']}
 labels={r['reference']:r for r in data['labels']}
 smt={k for k,r in labels.items() if r['process'] in ('SMT','MIXED')}
 require(len(places)==320 and set(places)==smt|{k for k,r in labels.items() if r['process']=='TH'},'factory population')
 for ref,r in labels.items():
  require(0<float(r['left_pt'])<float(r['right_pt'])<2384 and 0<float(r['bottom_pt'])<float(r['top_pt'])<1684,'clipped print')
 for k,r in places.items():
  f=b['fp'][k]
  require(r['Layer']==('Top' if f['l']==0 else 'Bottom') and labels[k]['side']==r['Layer'].lower(),'wrong side')
  require(math.dist(f['xy'],(float(r['Mid X'].removesuffix('mm')),-float(r['Mid Y'].removesuffix('mm'))))<2e-6 and abs(math.remainder(float(r['Rotation'])-f['angle'],360))<1e-5,'placement transform')
 pads={(p['ref'],p['num'],p['n']):[] for p in b['p']}
 for p in b['p']:pads[p['ref'],p['num'],p['n']].append(p['xy'])
 require({r['reference'] for r in data['placement-datums']}==set(places),'datum population')
 for r in data['placement-datums']:
  key=r['reference'],r['contact'],r['contact_net']
  require(any(math.dist((float(r['contact_x_mm']),-float(r['contact_y_mm'])),p)<2e-6 for p in pads.get(key,[])),'shifted contact')
 aperture={}
 for r in data['paste-links']:
  ref=r['reference']
  require(ref in smt and places[ref]['Layer']==r['side'],'paste population')
  require(aperture.setdefault((r['side'],r['aperture']),ref)==ref,'shared paste')
 require(set(aperture.values())==smt and len(aperture)==933,'missing paste')
 codes={ref:(r['MPN'],r['LCSC Part #']) for r in data['BOM'] for ref in r['Designator'].split(',')}
 require(set(codes)==set(places) and codes=={ref:(r['mpn'],r['code']) for r in data['material'] for ref in r['refs'].split()},'order code')
 require(min(min(float(r['gap_mask_mm']),float(r['gap_paste_mm'])) for r in data['webs'])>=.1,'exposed bore')
 g={(round(p['xy'][0],3),round(p['xy'][1],3)) for p in b['v'] if p['n']=='GND'}
 for r in data['transitions']:
  if r['net'] in ('SD_CLK','CAN2_SCK','CAN2_MISO'):
   require((round(float(r['ground_x']),3),round(float(r['ground_y']),3)) in g,'missing return')
 for r in data['fullFinal']:
  if r['expected']!='True':continue
  v=lambda k:float(r[k])
  reasons=checks(min(v('min_V'),v('pre_min_V')),max(v('max_V'),v('pre_max_V')),v('short_ns'),v('sw_min_ns'),v('sw_max_ns'),v('ripple_mV'),v('step_ns'),.5,.5,.5,int(r['cycles']))
  if reasons:raise ValueError(reasons[0])
if __name__=='__main__':
 validate(load())
 print('Placement, datum, population, print, purchase, return, web and power inputs agree.')
