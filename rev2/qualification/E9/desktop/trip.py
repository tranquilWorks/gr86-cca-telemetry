"""User-attested ordering of separate recording families, with no clock extrapolation."""
import json
from html import escape

def coverage(root,manifest):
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
    for item in manifest['sessions']:
        name=item['folder']
        if item['trip']!=trip or name not in available:
            raise ValueError('unrelated trip or unknown family')
        report=json.loads((root/name/'manifest.json').read_text())
        identity=report.get('identity',{})
        if (available[name].get('review') or available[name].get('identity')!=identity or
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
        if lo is None or hi is None or hi<lo:raise ValueError('missing boot bounds')
        if key in boots:
            high,prior=boots[key]
            if lo<=high:raise ValueError('same boot overlap')
            if prior and start:
                boot=start['boot_us']-prior['boot_us']
                elapsed=start['utc_us']-prior['utc_us']
                if abs(elapsed-boot)>boot/4000+start['uncertainty_us']+prior['uncertainty_us']:
                    raise ValueError('inconsistent clock across same boot')
        boots[key]=hi,end or boots.get(key,(None,None))[1]
        if bool(start)!=bool(end) or (start and (start['utc_us']>end['utc_us'] or
            any(x['uncertainty_us']<=0 for x in (start,end)))):
            raise ValueError('inconsistent verified bounds')
        if report.get('clock_reversal') or (start and watermark is not None and start['utc_us']<=watermark):
            raise ValueError('clock reversal or overlapping sessions')
        if end:watermark=end['utc_us']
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
