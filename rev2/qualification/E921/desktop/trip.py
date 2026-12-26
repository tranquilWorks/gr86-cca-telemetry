"""User-attested ordering of separate recording families, with no clock extrapolation."""
import json
from html import escape
from clock_path import advance
import hashlib

def read_report(path, entry):
    data=path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=entry.get('manifest_sha256'):
        raise ValueError('changed session manifest')
    report=json.loads(data)
    if report.get('decoder')!='E9.21' or not isinstance(report.get('clock_points'),list):
        raise ValueError('missing E9.21 clock evidence')
    return report


def coverage(root,manifest):
    for name in ('review-only.json','review-only.svg','join-rejected.json'):
        (root/name).unlink(missing_ok=True)
    try:return join(root,manifest)
    except ValueError as exc:
        if str(exc)=='disputed session or damaged source':
            # Validate ALL identities before producing even a review overlay.
            # No inferred pairwise durations or shared time axis in this view.
            damaged_view(root,manifest)
        raise

def damaged_view(root,manifest):
    available={r['folder']:r for r in json.loads((root/'index.json').read_text())}
    seen=set()
    spans=[]
    for item in manifest['sessions']:
        name=item['folder']
        if name not in available or item['trip']!=manifest['trip']:raise ValueError('unrelated session')
        report=read_report(root/name/'manifest.json',available[name])
        ident=report['identity']
        hashes=[s['sha256'] for s in report['segments']]
        if (ident!=available[name]['identity'] or ident['unit']!=manifest['unit'] or
            ident['boot']!=item['boot'] or not hashes or hashes!=item['sha256'] or
            len(set(hashes))!=len(hashes) or seen.intersection(hashes)):
            raise ValueError('review identity mismatch')
        seen.update(hashes)
        spans.append(dict(folder=name,identity=ident,sha256=hashes,
            review=available[name]['review'],verified_blocks=report['verified_blocks'],
            gap_to_next_us=None,local_trace=name+'/timeline.jsonl'))
    (root/'review-only.json').write_text(json.dumps(dict(certified=False,sessions=spans),indent=2)+'\n')
    labels=[]
    for span in spans:
        if labels:labels.append('UNKNOWN GAP')
        labels.append(span['folder']+(' • damaged or disputed' if span['review'] else ''))
        for b,ends in span['verified_blocks'].items():
            labels.append(f"Block {b} • verified observations at boot {ends['first']['boot_us']} … {ends['last']['boot_us']} µs")
        if not span['verified_blocks']:labels.append('No verified time endpoints')
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="960" height="{80+32*len(labels)}" font-family="sans-serif">',
         '<text x="20" y="30" font-size="20">Review only • separate clocks • no interpolation</text>']
    for i,label in enumerate(labels):
        color='#9c3814' if label=='UNKNOWN GAP' else '#173657'
        svg.append(f'<text x="20" y="{68+32*i}" fill="{color}">{escape(label)}</text>')
    (root/'review-only.svg').write_text('\n'.join(svg+['</svg>']))

def join(root,manifest):
    # Never leave an old accepted plot beside a rejected retry.
    for name in ('coverage.json','coverage.svg'):
        (root/name).unlink(missing_ok=True)
    trip,unit=manifest['trip'],manifest['unit']
    if not trip.strip() or not unit.strip() or len(manifest['sessions'])<2:
        raise ValueError('missing trip, unit or sessions')
    available={r['folder']:r for r in json.loads((root/'index.json').read_text())}
    seen=set()
    previous=None
    intervals=[]
    watermark=None
    boots={}
    last_boot=anchor_boot=anchor=None
    observed=0
    high=None
    # Propagate the feasible UTC window. A middle observation cannot be
    # simultaneously late for one join and early for the next.
    feasible=None
    for item in manifest['sessions']:
        name=item['folder']
        if item['trip']!=trip or name not in available:
            raise ValueError('unrelated trip or unknown family')
        report=read_report(root/name/'manifest.json',available[name])
        identity=report.get('identity',{})
        if (len(report.get('verified_blocks',{}))>1 or available[name].get('review') or available[name].get('identity')!=identity or
            report.get('review') or report.get('gaps') or report.get('fix_conflicts') or
            any(s.get('tail_bytes') or s.get('diagnostics') or s['valid_bytes']!=s['size']
                for s in report['segments'])):
            raise ValueError('disputed session or damaged source')
        hashes=[s['sha256'] for s in report['segments']]
        if (not hashes or hashes!=item['sha256'] or seen.intersection(hashes) or len(set(hashes))!=len(hashes)
            or identity.get('unit')!=unit or identity.get('boot')!=item['boot'] or report.get('unjoined')):
            raise ValueError('wrong unit, boot, duplicate or unverified file set')
        seen.update(hashes)
        start,end=report.get('first_verified'),report.get('last_verified')
        key=(unit,identity['boot'])
        lo,hi=report.get('boot_min'),report.get('boot_max')
        # A validated GB1 on a chained profile-7 recording binds the E9
        # monotonic counter to a boot. Header time is mount time, not zero.
        header=report.get('header',{})
        if header.get('board_profile')!=7 or 'chain_seed' not in header:
            raise ValueError('unverified boot clock origin')
        if type(lo) is not int or type(hi) is not int or not 0<=lo<=hi:
            raise ValueError('missing boot bounds')
        if key!=last_boot and key in boots:
            raise ValueError('reused boot token')
        if key in boots:
            high,prior=boots[key]
            if lo<=high:raise ValueError('same boot overlap')
            if prior and start:
                boot=start['boot_us']-prior['boot_us']
                elapsed=start['utc_us']-prior['utc_us']
                if abs(elapsed-boot)*4000>boot+4000*(start['uncertainty_us']+prior['uncertainty_us']):
                    raise ValueError('inconsistent clock across same boot')
        boots[key]=hi,end or boots.get(key,(None,None))[1]
        if bool(start)!=bool(end) or (start and (start['utc_us']>end['utc_us'] or
            any(x['uncertainty_us']<=0 for x in (start,end)))):
            raise ValueError('inconsistent verified bounds')
        if report.get('clock_reversal') or (start and watermark is not None and start['utc_us']<=watermark):
            raise ValueError('clock reversal or overlapping sessions')
        # A distinct boot consumes its full uptime, including time before
        # the first card mount. A remount consumes only the increment since
        # the last observation on that boot. Include unanchored boots once.
        if start and not lo<=start['boot_us']<=end['boot_us']<=hi:
            raise ValueError('anchor outside boot bounds')
        # A lone plausible PPS constrains chronology but cannot be used
        # for interpolation or to manufacture a measured gap endpoint.
        points=report['clock_points']
        if start:
            stamps={(p['boot_us'],p['utc_us'],p['uncertainty_us']) for p in points}
            if any((x['boot_us'],x['utc_us'],x['uncertainty_us']) not in stamps for x in (start,end)):
                raise ValueError('unsupported verified endpoints')
        origin=high if key==last_boot else 0
        for point in points:
            stamp=point['boot_us']
            bound=report['clock_bound_us']
            if (type(stamp) is not int or not lo<=stamp<=hi or stamp<origin
                    or type(bound) is not int or bound<=0 or point['uncertainty_us']!=bound+250):
                raise ValueError('invalid retained PPS')
            cross=anchor is not None and key!=anchor_boot
            if anchor:
                observed+=stamp-origin
                if not cross:
                    seconds=(point['count']-anchor['count'])&0xffffffff
                    if stamp<=anchor['boot_us'] or not seconds or (
                            point['utc_us']-anchor['utc_us']!=seconds*1000000):
                        raise ValueError('inconsistent PPS across same boot')
            feasible=advance(feasible,point,observed,cross_boot=cross)
            if feasible is None:
                raise ValueError('incompatible observed elapsed ranges across boots' if cross
                                 else 'incompatible clock intervals within boot')
            anchor,anchor_boot=point,key
            origin=stamp
            observed=0
        if anchor:
            observed+=hi-origin
        if end:
            watermark=end['utc_us']
        high,last_boot=hi,key
        if previous:
            prior,left=previous
            gap=dict(before=prior,after=name,kind='missing coverage',duration_us=None,review='missing verified time',
                     uncertainty_us=None,last_verified=left,first_verified=start)
            if left and start:
                difference=start['utc_us']-left['utc_us']
                uncertainty=start['uncertainty_us']+left['uncertainty_us']
                if difference>uncertainty:
                    gap.update(duration_us=difference,uncertainty_us=uncertainty,review=None)
                else:gap['review']='interval within uncertainty'
            intervals.append(gap)
        previous=name,end
    (root/'coverage.json').write_text(json.dumps(dict(trip=trip,unit=unit,intervals=intervals),indent=2)+'\n')
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" width="940" height="{75+len(intervals)*75}" font-family="sans-serif" fill="#18344f">',
         f'<text x="20" y="30" font-size="19">{escape(trip)} • Missing coverage between verified observations</text>']
    scale=max(g['duration_us'] or 1 for g in intervals)
    for i,g in enumerate(intervals):
        y=70+75*i
        text='unknown'
        if g['duration_us']:
            width=520*g['duration_us']/scale
            text=f"{g['duration_us']/1e6:.6f} ± {g['uncertainty_us']/1e6:.6f} s"
            out.append(f'<rect x="385" y="{y-15}" width="{width:.3f}" height="15" fill="#d48239"/>')
        out.append(f'<text x="20" y="{y}">{escape(g["before"])} → {escape(g["after"])}</text>')
        out.append(f'<text x="385" y="{y+22}">{text}</text>')
    (root/'coverage.svg').write_text('\n'.join(out+['</svg>']))
    return intervals
