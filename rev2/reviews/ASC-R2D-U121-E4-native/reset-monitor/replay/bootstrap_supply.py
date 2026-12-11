"""Bound charging of the fitted VCC bypass using the controller's short-circuit current and VCC enable threshold."""
import argparse,hashlib,json
from pathlib import Path

def build(src,out,limit_ma,threshold,stop_ms):
    out.mkdir(parents=True,exist_ok=True)
    macro=(src/'controller.lib').read_bytes()
    def change(a,b):
        nonlocal macro
        assert macro.count(a)==1,a
        macro=macro.replace(a,b)
    change(b'E_U3_ABM4         VCC 0 VALUE',b'E_U3_ABM4         BIAS_TARGET 0 VALUE')
    change(b'E_U4_E3         U4_N16855274 AGND VCC AGND 1',f"""V_U4_LO_FEED VCC U4_N16855274 0
B_U3_LDO VIN VCC I={{min({limit_ma/1000:g},max(0,(v(BIAS_TARGET)-v(VCC))/.5))}}
B_U3_QUIESCENT VCC AGND I={{.0023*min(1,max(0,v(VCC)/4.8))}}
""".strip().encode())
    # The vendor comparator still decides whether EN met its own rising/falling threshold.
    change(b'X_U3_U3         EN_UVLO_INT U3_TEST U3_N16763833',b'X_U3_U3         EN_UVLO_INT U3_TEST EN_ABOVE_UVLO')
    marker=b'E_U3_ABM4         BIAS_TARGET'
    change(marker,f"""S_U3_BIAS_OK EN_ABOVE_UVLO U3_N16763833 VCC AGND VCC_QUAL
R_U3_BIAS_OFF U3_N16763833 AGND 100k
""".encode()+marker)
    deck=(src/'cold.cir').read_text()
    assert deck.count('.include controller.lib')==1 and deck.count('Cbias vcc 0 2.2e-06')==1
    deck=deck.replace('.include controller.lib',f'.model VCC_QUAL SW(Ron=.1 Roff=1e12 Vt={threshold-.13:.3f} Vh=.13)\n.include controller.lib')
    deck=deck.replace('v(zcurrent)\n.control','v(zcurrent) v(vcc) v(xmain.bias_target) v(xmain.u3_n16763833)\n.control')
    if stop_ms:deck=deck.replace('8.001m 0',f'{stop_ms:g}m 0')
    (out/'cold.cir').write_text(deck);(out/'controller.lib').write_bytes(macro)
    (out/'model.json').write_text(json.dumps(dict(current_limit_mA=limit_ma,VCC_rising_V=threshold,VCC_hysteresis_V=.26,
        source_resistance_sensitivity_ohm=.5,active_bias_draw_assumption_mA=2.3,input_deck_sha256=hashlib.sha256((src/'cold.cir').read_bytes()).hexdigest(),
        input_macro_sha256=hashlib.sha256((src/'controller.lib').read_bytes()).hexdigest()),indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('src','out'):p.add_argument(k,type=Path)
    p.add_argument('--limit-ma',type=float,required=True,choices=[40,50,70]);p.add_argument('--threshold',type=float,required=True,choices=[4.8,4.93,5.2])
    p.add_argument('--stop-ms',type=float);build(**vars(p.parse_args()))
