"""Bench-only receiver capture, conversion and independent issued-image review."""
import argparse
import csv
import json
import os
from pathlib import Path
import re
import secrets
import select
import struct
import termios
import time
import tty

import box_trace as trace
import outages
from inspect_run import check, digest, loads, records, root
from box_runs import public


def read_csv(path):
    with path.open(newline='') as stream:
        return list(records(stream))


def write_csv(path,rows):
    with path.open('x',newline='') as stream:
        w=csv.DictWriter(stream,list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def save(path,obj):
    with path.open('x') as stream:
        json.dump(obj,stream,indent=2)
        stream.write('\n')


def plan_for(meta,configuration,box,capture,span):
    public_id=meta['artifacts']['issued_presentation']['acquisition_id']
    check(all(re.fullmatch('[0-9a-f]{32}',k) and int(k,16) for k in (capture,public_id)) and
          public_id!=capture, 'assign distinct A06 receipts')
    check(60000000<=span<=120000000,'capture span')
    return dict(schema='GR86-BOX-2',identity=trace.identity(meta,configuration,box),
        issued=dict(role='issued',image_sha256=meta['display_sha'],capture_id=public_id,
            window_us=[None,None],concurrent_load=False,display_epoch_us=None,
            bus_edge_error_us=None,time_error_us=None,logger_boot='',oil_reply='',oil_error_us=None,
            metrics=dict.fromkeys('rs485_min_guard_us rs485_wire_Hz visible_Hz presentation_latency_ms max_visible_gap_ms'.split())),
        characterization=dict(role='characterization',image_sha256=trace.PROFILE['application_sha256'],
            capture_id=capture,span_us=span,logger_boot='',oil_reply='',oil_error_us=None,extra_cost_upper_us=None,ab_shift_us=None,
            mapping=dict(common_epoch_us=None,ppm=None,error_us=None,units='us',clock=meta['channels']['analyzer'])))


def collect(fd,plan,timeout=160):
    """Only invoke with an already authorized, separately identified target."""
    check(plan['characterization']['image_sha256']==trace.PROFILE['application_sha256'],
          'wrong characterization build')
    deadline=time.monotonic()+timeout
    def receive(size):
        data=bytearray()
        while len(data)<size:
            check(select.select([fd],[],[],max(0,deadline-time.monotonic()))[0],'receiver export timeout')
            part=os.read(fd,size-len(data))
            check(part,'truncated receiver export')
            data.extend(part)
        return bytes(data)
    cmd=b'!'+trace.token(plan)+struct.pack('<I',plan['characterization']['span_us'])
    check(os.write(fd,cmd)==len(cmd),'short observer command')
    ack=b'GR86RX10 ARMED\r\n'
    check(receive(len(ack))==ack,'receiver not armed')
    print('ARMED. Start the approved workload at HELLO.',flush=True)
    head=receive(trace.HEAD.size)
    count,_=trace.header(head,plan)
    blob=head+receive(count*trace.ROW.size+4)
    trace.records(blob,plan)
    return blob


def path_for(folder,draft,key):
    name=Path(draft['artifacts'][key]['file'])
    p=folder/name
    check(not name.is_absolute() and '..' not in name.parts and p.is_file() and
          p.resolve().is_relative_to(folder.resolve()) and not p.is_symlink(), 'capture file '+key)
    return p


def main():
    p=argparse.ArgumentParser(description='Separate issued BOX observations from GR86RX10 characterization')
    modes=p.add_subparsers(dest='action',required=True)
    prepare=modes.add_parser('prepare',help='prepare the two capture identities before measurement')
    prepare.add_argument('folder',type=Path)
    prepare.add_argument('box',help='16 uppercase hex digits of ESP.getEfuseMac() for this BOX')
    prepare.add_argument('--span-us',type=int,default=61200000)
    gap=modes.add_parser('recovery',help='preserve and verify six issued outage captures on a common trigger')
    gap.add_argument('folder',type=Path)
    gap.add_argument('originals',type=Path,help='directory containing six bound capture folders')
    arm=modes.add_parser('collect',help='arm a bench observer already waiting on native USB CDC')
    arm.add_argument('folder',type=Path)
    arm.add_argument('--port',required=True)
    arm.add_argument('--observed-sha256',required=True,help='independently verified bench application')
    for name,desc in [('oil','expand the measured whole-boot logger maximum conservatively'),
                      ('export','derive analyzer and receiver CSV from measured channels'),
                      ('issued','check external traces only, leaving characterization pending'),
                      ('index','bind hashes after both acquisitions')]:
        modes.add_parser(name,help=desc).add_argument('folder',type=Path)
    args=p.parse_args()
    folder=args.folder
    draft=loads((folder/'draft.json').read_bytes())
    check(folder.name==draft['run_id'] and draft['display_sha']==digest(root/'checks/images/dash.ino.bin')
          and not (folder/'run.json').exists(), 'use an open, identified draft')
    doc=folder/'box-plan.json'
    def path(k):
        return path_for(folder,draft,k)
    if args.action=='prepare':
        plan=plan_for(draft,path('configuration'),args.box,secrets.token_hex(16),args.span_us)
        setup=dict(outages.bindings(plan,draft['channels']['analyzer']))
        save(doc,plan)
        save(folder/'outage-plan.json',setup)
        print('Set presentation acquisition_id to',plan['characterization']['capture_id'])
        return
    plan=loads(doc.read_bytes())
    check(plan['identity']==trace.identity(draft,path('configuration'),plan['identity']['box']),
          'changed configuration since arm')
    check(plan['schema']=='GR86-BOX-2' and plan['issued']['capture_id']==draft['artifacts']['issued_presentation']['acquisition_id']
          and plan['issued']['image_sha256']==draft['display_sha'] and plan['issued']['role']=='issued'
          and plan['characterization']['image_sha256']==trace.PROFILE['application_sha256']
          and plan['characterization']['role']=='characterization','capture identity since preparation')
    if args.action=='recovery':
        check(loads((folder/'outage-plan.json').read_bytes())==
              dict(outages.bindings(plan,draft['channels']['analyzer'])),'changed outage plan')
        result=outages.export(plan,folder,args.originals,draft)
        print(json.dumps(result))
        return
    if args.action=='collect':
        check(args.observed_sha256==trace.PROFILE['application_sha256'],'identify the bench image first')
        output=folder/'trace_binary'
        check(not output.exists(),'previous capture exists')
        fd=os.open(args.port,os.O_NOCTTY|os.O_RDWR)
        try:
            tty.setraw(fd)
            termios.tcflush(fd,termios.TCIFLUSH)
            blob=collect(fd,plan)
        finally:
            os.close(fd)
        with output.open('xb') as stream:
            stream.write(blob)
        print('Retained',digest(output))
        return
    if args.action=='oil':
        rows=list(trace.oil_rows(plan['characterization'],read_csv(path('trace_wire')),draft['bus_edge_error_us']))
        check(rows,'missing logger batches')
        write_csv(folder/'trace_oil',rows)
        return
    if args.action=='export':
        analyzer,receiver,stats=trace.export(plan,path('trace_binary').read_bytes(),
                read_csv(path('trace_wire')),read_csv(path('display_wire')),read_csv(path('trace_oil')),draft)
        write_csv(folder/'analyzer',analyzer)
        write_csv(folder/'receiver',receiver)
        print(json.dumps(stats))
        return
    plan['issued']['sha256']={k:digest(path(k)) for k in trace.PUBLIC_FILES}
    result=public(plan,{k:path(k) for k in trace.PUBLIC_FILES+['configuration']},
                  lambda k:read_csv(path(k)),draft)
    if args.action=='issued':
        print(json.dumps(dict(issued=result,characterization='PENDING',automatic_release=False)))
        return
    plan['characterization']['sha256']={k:digest(path(k)) for k in trace.CHAR_FILES}
    save(folder/'display_runs',plan)
    print('Indexed both captures. Seal the complete run and use inspect_run.py.')


if __name__=='__main__':
    main()
