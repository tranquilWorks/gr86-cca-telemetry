"""Inject faults into memory only. Require rejection for the intended reason."""
from release_inputs import validate,load
from test_fa26 import Check
from fa26 import analyze
data=load()
validate(data)
print("input,verdict,reason")
print("export,accepted,baseline")
def reject(case,reason,fn):
 try:fn()
 except ValueError as err:
  if reason!=str(err):raise
  print(case+',rejected,'+reason)
 else:raise RuntimeError('accepted '+case)
def edit(case,table,row,key,value,reason):
 old=row[key]
 try:
  row[key]=value
  reject(case,reason,lambda:validate(data))
 finally:row[key]=old
def pick(table,field,target):
 return next(i for i in data[table] if i[field]==target)
edit("U123 flipped","CPL",pick("CPL","Designator","U123"),"Layer","Top","wrong side")
edit("C905 rotated","CPL",pick("CPL","Designator","C905"),"Rotation","90","placement transform")
edit("U123 pin 1","placement-datums",pick("placement-datums","reference","U123"),"contact_x_mm","61.8","shifted contact")
edit("DNP aperture","paste-links",data["paste-links"][0],"reference",pick("labels","process","DNP")["reference"],"paste population")
edit("catalog code swap","BOM",data["BOM"][0],"LCSC Part #",data["BOM"][1]["LCSC Part #"],"order code")
edit("sheet edge","labels",data["labels"][0],"right_pt","2390","clipped print")
g=pick("transitions","net","SD_CLK")
vias=data['board']['v']
i=next(i for i,v in enumerate(vias) if v['n']=='GND' and all(round(x,3)==float(g[k]) for x,k in zip(v['xy'],('ground_x','ground_y'))))
out=vias.pop(i)
try:reject("clock ground via removed","missing return",lambda:validate(data))
finally:vias.insert(i,out)
edit("wet bore","webs",data["webs"][0],"gap_paste_mm","-0.01","exposed bore")
edit("switch period","fullCorrected",pick("fullCorrected","expected","True"),"short_ns","990","frequency")
fixture=Check('test_nominal')
fixture.setUp()
analyze(fixture.r,fixture.s)
fixture.r[300]['time_s']=fixture.r[299]['time_s']
reject("repeated timestamp","Supply uniform or timestamped samples with at most 10 ns gaps",lambda:analyze(fixture.r,fixture.s))
validate(data)
