"""Issued display and measured receiver characterization have distinct scopes."""
from inspect_run import check, D, digest, display_acceptance, loads, root
from box_trace import identity, PUBLIC_FILES, verify, oil_bound
from rs485 import receiver_evidence
import outages


def public(plan,paths,read,meta):
    scope=plan['issued']
    check(plan['schema']=='GR86-BOX-2' and plan['identity']==identity(meta,paths['configuration'],plan['identity']['box'])
          and scope['role']=='issued' and scope['image_sha256']==meta['display_sha']==digest(root/'checks/images/dash.ino.bin'),
          'issued display or setup identity')
    check(scope['sha256']=={k:digest(paths[k]) for k in PUBLIC_FILES}
          and scope['capture_id']==meta['artifacts']['issued_presentation']['acquisition_id'],
          'issued capture digest or identity')
    m=scope['metrics']
    check(0<D(scope['time_error_us'])<=D(scope['bus_edge_error_us'])<=1000,
          'issued timing uncertainty')
    wires=read('issued_display_wire')
    frames=read('issued_presentation')
    result=display_acceptance(wires,frames,m,scope)
    result.update(receiver_evidence(wires,frames,None,read('issued_bus_turns'),read('issued_analyzer'),scope,m))
    check(result['logger_boot']==scope['logger_boot'],'issued logger boot')
    check(0<D(m['max_visible_gap_ms'])<=250 and 0<D(m['presentation_latency_ms'])<=250
          and D(m['visible_Hz'])<=D(m['rs485_wire_Hz']),'issued visible timing')
    result['max_oil_service_us']=float(oil_bound(scope))
    result.update(outages.verify(plan,paths,meta))
    result['image_sha256']=scope['image_sha256']
    return result


def assess(paths,read,meta,characterization):
    plan=loads(paths['display_runs'].read_bytes())
    characterization.update(verify(plan,paths,read,meta,characterization))
    characterization['image_sha256']=plan['characterization']['image_sha256']
    return dict(issued=public(plan,paths,read,meta),characterization=characterization)
