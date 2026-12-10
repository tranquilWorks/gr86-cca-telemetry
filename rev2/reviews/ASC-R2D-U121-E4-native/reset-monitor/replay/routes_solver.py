"""Use Z3's native optimizer to find compatible per-net routing choices."""
import ctypes
import ctypes.util
import re
def select(order,prohibited,incompatible,weight):
    lib=ctypes.CDLL(ctypes.util.find_library('z3'));ptr=ctypes.c_void_p;string=ctypes.c_char_p;integer=ctypes.c_int
    def api(name,inputs,out):
        fn=getattr(lib,name);fn.argtypes=inputs;fn.restype=out;return fn
    config=api('Z3_mk_config',[],ptr)();ctx=api('Z3_mk_context',[ptr],ptr)(config);api('Z3_del_config',[ptr],None)(config)
    try:
        z=api('Z3_mk_optimize',[ptr],ptr)(ctx);api('Z3_optimize_inc_ref',[ptr,ptr],None)(ctx,z)
        names=sorted(order);ids={n:f'choice_{i}' for i,n in enumerate(names)};idx={(n,k):j for n,keys in order.items() for j,k in enumerate(keys)}
        smt=[];cost=[]
        for n in names:
            v=ids[n];smt.extend((f'(declare-const {v} Int)',f'(assert (and (>= {v} 0) (< {v} {len(order[n])})))'))
            for k in order[n]:
                w=round(1000*(weight(n,k)-min(weight(n,j) for j in order[n])))
                if w:cost.append(f'(ite (= {v} {idx[n,k]}) {w} 0)')
        for n,k in sorted(prohibited):smt.append(f'(assert (distinct {ids[n]} {idx[n,k]}))')
        for p in sorted(incompatible):
            clause=' '.join(f'(distinct {ids[n]} {idx[n,k]})' for n,k in p);smt.append(f'(assert (or {clause}))')
        smt.append('(minimize (+ '+' '.join(cost)+'))')
        api('Z3_optimize_from_string',[ptr,ptr,string],None)(ctx,z,'\n'.join(smt).encode())
        result=api('Z3_optimize_check',[ptr,ptr,ctypes.c_uint,ptr],integer)(ctx,z,0,None)
        if result!=1:return None
        m=api('Z3_optimize_get_model',[ptr,ptr],ptr)(ctx,z);api('Z3_model_inc_ref',[ptr,ptr],None)(ctx,m)
        raw=api('Z3_model_to_string',[ptr,ptr],string)(ctx,m).decode()
        vals={v:int(j) for v,j in re.findall(r'(choice_\d+)\s*->\s*(\d+)',raw)}
        if set(vals)!=set(ids.values()):raise ValueError(raw[:500])
        return {n:order[n][vals[v]] for n,v in ids.items()}
    finally:api('Z3_del_context',[ptr],None)(ctx)
