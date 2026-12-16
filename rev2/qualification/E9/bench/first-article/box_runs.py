"""Issued display and measured receiver characterization have distinct scopes."""
from inspect_run import check, D, digest, display_acceptance, loads, root
from box_trace import identity, PUBLIC_FILES, verify, oil_bound
from rs485 import receiver_evidence, decode, pressure


def recovery(cycles,scope,reported):
    check([x['case'] for x in cycles]==['at_hello','after_hello'], 'issued recovery cases')
    intervals=[]
    boots=set()
    skew=2*D(scope['time_error_us'])
    for row in cycles:
        check(row['capture_id']==scope['capture_id'] and row['automatic'] is True,
              'issued recovery identity or manual restart')
        prior,old,loss,last,invalid,good,visible=[D(row[k]) for k in (
            'previous_hello_us','old_source_us','cut_us','last_live_us','expired_us','good_us','fresh_visible_us')]
        check(old<=loss and prior<=loss and old+skew<=last<invalid-skew and invalid-old+skew<=250000
              and loss+skew<invalid<good-skew and row['expired_glyph'] in ('STALE','NO PRESSURE DATA','SENSOR FAULT'),
              'issued stale display or missing expiry')
        check((loss-prior<=skew if row['case']=='at_hello' else skew<loss-prior<1800000),
              'issued reset timing')
        error=2*D(scope['bus_edge_error_us'])
        hello=decode(row['hello'],error,external=True)
        sample=decode(row['sample'],error,external=True)
        check(hello.direction==sample.direction=='logger' and hello.kind==1 and sample.kind==3
              and not hello.flags and len(hello.payload)==16 and hello.payload[8:14]==bytes.fromhex('018600000100'),
              'issued restart frames')
        boot=int.from_bytes(hello.payload[:8],'little')
        check(boot and boot not in boots and f'{boot:016X}'!=scope['logger_boot'],'issued reboot identity')
        boots.add(boot)
        _,value,age,_=pressure(sample)
        source=D(row['source_us'])
        origin=D(row['logger_epoch_us'])
        conversions=list(map(D,row['clean_us']))
        # The new logger cannot own an observation before its boot epoch.
        check(len(conversions)==3 and good+skew<conversions[0] and -origin+skew<=conversions[0] and
              all(b-a>skew for a,b in zip(conversions,conversions[1:])) and
              conversions[-1]<=source and abs(source+origin-(sample.stamp-age))<=skew,
              'issued recovery source or conversions')
        check(good+skew<=-origin and good+skew<hello.start and 0<hello.stamp<=hello.start+origin+error and
              hello.end+error<sample.start and hello.stamp<sample.stamp<=sample.start+origin+error
              and source+skew<sample.end and sample.end+error<=visible and
              visible-hello.end+error<=1800000 and visible-source+skew<=250000 and
              row['glyph_psi']==f'{value/6894.757:.1f}', 'issued automatic display rejoin')
        intervals.append(visible-good+skew)
    check(max(intervals)==D(reported)*1000000,'issued display recovery time')
    return [float(x) for x in intervals]


def public(plan,paths,read,meta):
    scope=plan['issued']
    check(plan['schema']=='GR86-BOX-1' and plan['identity']==identity(meta,paths['configuration'],plan['identity']['box'])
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
    result['recovery_upper_us']=recovery(loads(paths['issued_recovery'].read_bytes())['cycles'],scope,
                                         meta['measured_bounds']['display_recovery_s'])
    result['image_sha256']=scope['image_sha256']
    return result


def assess(paths,read,meta,characterization):
    plan=loads(paths['display_runs'].read_bytes())
    characterization.update(verify(plan,paths,read,meta,characterization))
    characterization['image_sha256']=plan['characterization']['image_sha256']
    return dict(issued=public(plan,paths,read,meta),characterization=characterization)
