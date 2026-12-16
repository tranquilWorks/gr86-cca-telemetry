"""Post-shutdown boot proof. Never switches DUT power or sends UART commands."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import re
import secrets
import sys

from inspect_run import check, digest, loads, root
from calibrate import audit, canonical, parse_final
import utc_time as utc

STAGES = ('begin', 'finish')


def identity(station_path, station, meta, purpose):
    """Bind both challenges to one exact station file, setup and acquisition."""
    check(station['version'] == 5 and station['mode'] == 'fixture'
          and station['verdict'] == 'electrical sweep only'
          and station['outputs_off'] is True and station['open_after_shutdown'] is True,
          'station shutdown required')
    check(station['serial'] == meta['serial'] and station['unit'] == meta['unit']
          and station['date'] == meta['utc_date'], 'phase station identity')
    check(meta['logger_sha'] == station['equipment']['firmware_sha256']
          == digest(root/'checks/images/cca_telemetry.ino.bin'), 'phase firmware')
    keys = ('lot', 'serial', 'unit', 'utc_date', 'media', 'harness', 'logger_sha', 'run_id')
    check(all(isinstance(meta[k], str) and meta[k].strip() and not meta[k].startswith('<')
              for k in keys), 'phase identifiers')
    return dict(version=2, purpose=purpose, connected_while_off=True,
                station_sha256=digest(station_path), **{k:meta[k] for k in keys})


def nonce(context, stage, salt, started, begin=None):
    # A new random salt on each call. The finish challenge commits to the
    # actual opening exchange. A stale transcript cannot be relabelled.
    check(re.fullmatch('[0-9a-f]{32}', salt), 'phase challenge salt')
    data = json.dumps([context, stage, salt, started, begin], sort_keys=True,
                      separators=(',', ':')).encode('ascii')
    return hashlib.sha256(data).hexdigest()[:16].upper()


def validate(proof, context, station, *, opening=False):
    stages = STAGES[:1] if opening else STAGES
    check(set(proof) == {'context', *stages} and proof['context'] == context
          and proof['context']['connected_while_off'] is True
          and type(proof['context']['version']) is int, 'phase or setup mismatch')
    device = int.from_bytes(bytes.fromhex(station['unit'].replace(':','')), 'little')
    used = {cmd for cmd,_ in station['commands'] if cmd.startswith('CAL BOOT ')}
    salts = set()
    boot = None
    after = utc.end(station['finished_utc'])
    for stage in stages:
        item = proof[stage]
        check(set(item) == {'salt','command','reply','show','started_utc','finished_utc'}, 'phase exchange fields')
        start,stop = item['started_utc'],item['finished_utc']
        check(after<=utc.observed(start)<=utc.observed(stop) and
              start[:10]==stop[:10]==context['utc_date'], 'phase UTC order or rollover')
        after=utc.end(stop)
        command = 'CAL BOOT ' + nonce(context, stage, item['salt'], start,
                                      None if stage == 'begin' else proof['begin'])
        check(item['command'] == command and command not in used and item['salt'] not in salts,
              'stale phase challenge')
        used.add(command)
        salts.add(item['salt'])
        match = re.fullmatch(f'BOOT {command[9:]} {device:016X} ([A-F0-9]{{16}})',
                             canonical(item['reply']))
        check(match and int(match[1],16), 'phase challenge echo or MAC')
        check(match[1] not in (station['before_boot'], station['after_boot']),
              'station boot replay')
        check(boot in (None, match[1]), 'phase reboot')
        boot = match[1]
        check(parse_final(item['show'], station['unit']) == station['parsed']
              and canonical(item['show']) == canonical(station['post_cycle']),
              'phase calibration drift')
    return boot


def verify(paths, meta, purpose):
    """Call only after the station report itself has passed audit()."""
    station = loads(paths['station'].read_bytes())
    context = identity(paths['station'], station, meta, purpose)
    return validate(loads(paths['phase'].read_bytes()), context, station)


def tokens(meta, paths):
    # Even a failed phase can contain a real boot or nonce. Do not allow
    # these to return as a new acquisition after a retest or on another unit.
    boots=set()
    commands=set()
    if 'station' in paths:
        s=loads(paths['station'].read_bytes())
        boots.update(s.get(k) for k in ('before_boot','after_boot') if s.get(k))
        commands.update(c for c,_ in s.get('commands',[]) if c.startswith('CAL BOOT '))
    if meta.get('installed_boot'):
        boots.add(meta['installed_boot'])
    if 'phase' in paths:
        proof=loads(paths['phase'].read_bytes())
        for stage in STAGES:
            if stage in proof:
                exchange=proof[stage]
                if exchange.get('command'):
                    commands.add(exchange['command'])
                match=re.search(r' ([0-9A-F]{16})\s*$',exchange.get('reply',''))
                if match:
                    boots.add(match[1])
    return boots,commands


def verify_history(generations):
    seen_boots=set()
    seen_commands=set()
    for i,(meta,rows,paths) in enumerate(reversed(generations)):
        if any(row['test_id']=='A07' and row['result']=='PASS' for row in rows):
            station=loads(paths['station'].read_bytes())
            audit(station,datetime.date.fromisoformat(meta['utc_date']))
            boot=verify(paths,meta,'installed')
            check(meta['installed_boot']==boot and boot not in seen_boots,
                  'reused or mismatched installed boot')
            proof=loads(paths['phase'].read_bytes())
            check(all(proof[k]['command'] not in seen_commands for k in STAGES),
                  'reused phase challenge')
            if 'partial' in meta:
                from pressure import read_pressure
                from strict_records import records
                from inspect_run import D
                with paths['loom'].open() as stream:
                    times={D(r['t_us']) for r in records(stream)}
                check(times,'missing installed publications')
                read_pressure(paths['pressure'],times,station,boot)
        if i+1==len(generations):
            break
        boots,commands=tokens(meta,paths)
        seen_boots.update(boots)
        seen_commands.update(commands)


def capture(args):
    folder = args.folder
    path = folder/'station'
    part = folder/'phase-start.json'
    target = folder/'phase'
    check(not folder.is_symlink() and not path.is_symlink() and not part.is_symlink()
          and not target.exists() and not target.is_symlink(), 'new unlinked phase required')
    station = loads(path.read_bytes())
    day = datetime.date.fromisoformat(station['date'])
    audit(station, day)
    if args.stage == 'begin':
        check(not part.exists() and args.off_connection_verified,
              'confirm disconnected stimulus and connection while off')
        meta = dict(serial=station['serial'], unit=station['unit'], utc_date=station['date'],
                    lot=args.lot, harness=args.harness, media=args.media, run_id=folder.name,
                    logger_sha=args.image_sha256)
        if args.purpose == 'functional':
            check(folder.name == station['serial'], 'routine serial directory')
        context = identity(path, station, meta, args.purpose)
        proof = dict(context=context)
    else:
        proof = loads(part.read_bytes())
        binding = proof['context']
        check(binding['purpose'] in ('functional', 'installed') and
              binding['run_id'] == folder.name, 'phase directory')
        context = identity(path, station, binding, binding['purpose'])
        validate(proof, context, station, opening=True)
    started=utc.stamp(utc.now())
    previous=station if args.stage=='begin' else proof['begin']
    check(started[:10]==context['utc_date'] and utc.parse(started)>=utc.end(previous['finished_utc']),
          'phase UTC order or rollover')
    salt = secrets.token_hex(16)
    command = 'CAL BOOT ' + nonce(context, args.stage, salt, started, proof.get('begin'))
    print(command, flush=True)
    reply = sys.stdin.buffer.readline(256).decode('ascii')
    print('CAL SHOW', flush=True)
    show = b''.join(sys.stdin.buffer.readline(512) for _ in range(6)).decode('ascii')
    proof[args.stage] = dict(salt=salt, command=command, reply=reply, show=show,
                             started_utc=started, finished_utc=utc.stamp(utc.now()))
    opening = args.stage == 'begin'
    try:
        boot = validate(proof, context, station, opening=opening)
    except (ValueError, KeyError, TypeError, IndexError):
        # Preserve both clocks and the original exchange, with no credit.
        with (folder/('phase-'+args.stage+'-abort.json')).open('x') as stream:
            json.dump(proof,stream,indent=2)
        raise
    with (part if opening else target).open('x') as stream:
        json.dump(proof, stream, indent=2)
        stream.write('\n')
    print('Recorded', context['purpose'], args.stage, 'boot', boot, 'for independent review')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='stage', required=True)
    begin = commands.add_parser('begin')
    begin.add_argument('folder', type=Path)
    begin.add_argument('--purpose', choices=('installed','functional'), required=True)
    for key in ('lot','harness','media','image-sha256'):
        begin.add_argument('--'+key, required=True)
    begin.add_argument('--off-connection-verified', action='store_true', required=True)
    commands.add_parser('finish').add_argument('folder', type=Path)
    try:
        capture(parser.parse_args())
    except (ValueError, KeyError, OSError, AttributeError, TypeError, IndexError) as error:
        sys.exit('BLOCKED '+str(error))
