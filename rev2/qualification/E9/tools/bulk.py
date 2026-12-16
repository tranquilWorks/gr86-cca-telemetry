"""C206 sensitivity set shared by startup and steady-state studies."""
from pathlib import Path
import json
part=json.loads((Path(__file__).resolve().parents[1]/'parts.json').read_text())['C206']
assert part['MPN']=='6TPE680MI'
assert '680uF +/-20%, -55 to 105C' in part['Capacitance_Condition']
assert 'sensitivity only' in part['Capacitance_Condition']
assert '304.64uF minimum,1432.08uF maximum' in part['Capacitance_Condition']
caps=(304.64,544,680,816,1432.08)
rail=3.46
def branch(cap):
    # fastest trial slope, bleed and startup leakage allowance, in mA
    return 1000*cap/((.35*64600+20)*.75)+rail/.99+.5
