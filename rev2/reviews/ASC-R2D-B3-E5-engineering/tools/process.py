"""Process sensitivity. No supplier capability, quote or acceptance implied."""
import csv,itertools
def read(f):
 with open(f+'.csv') as h:return list(csv.DictReader(h))
def write(f,keys,rows):
 with open('review/'+f+'.csv','w') as h:
  w=csv.writer(h,lineterminator='\n');w.writerow(keys.split());w.writerows(rows)
rows=[]
for err in (0,25,50,75,100,125,150):
 for kind in ('mask','paste'):
  r=[round(float(q['gap_'+kind+'_mm'])*1000-err,3)for q in read('evidence/webs')]
  rows.append([kind,err,len(r),min(r),sum(x<=0 for x in r),sum(x<50 for x in r)])
 for kind in ('via','slot','header'):
  r=[round(float(q['nominal_min_axial_ring_mm'])*1000-err,3)for q in read('review/rings') if ('via' if q['family']=='via' else 'slot' if q['family']=='J1201' else 'header')==kind for _ in range(int(q['count']))]
  rows.append([kind,err,len(r),min(r),sum(x<=0 for x in r),sum(x<50 for x in r)])
write('process','feature combined_loss_um objects residual_min_um at_or_below_zero below_50um',rows)
rows=[]
for foil,face in itertools.product((80,90,100,110,120,130),('F.Cu','B.Cu')):
 data=[q for q in read('review/foil') if q['side']==face]
 ratios=[float(q['ratio_100um'])*100/foil for q in data]
 rows.append([face,foil,len(data),data[ratios.index(min(ratios))]['pads'],round(min(ratios),5),sum(x<.66 for x in ratios),sum(x<.7 for x in ratios),round(sum(float(q['area_mm2'])*foil*.001 for q in data),4)])
write('print','face foil_um count smallest_ratio_pad min_ratio below_0p66 below_0p7 theoretical_mm3',rows)
rows=[]
for lot,price,gm,loss in itertools.product([1,5,25,50],[100,125,150],[0,.2,.3,.4],[0,1]):
 if loss>=lot:continue
 total=price*(lot-loss)*(1-gm)
 rows.append([lot,lot-loss,price,gm,round(total,2),round(total/lot,2)])
write('budget','built sold retail_USD target_gross_fraction max_total_lot_cost_USD max_cost_per_start_USD',rows)
