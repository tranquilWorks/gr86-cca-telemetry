    p=folder/'display_wire'
    before=p.read_text()
    # Preserve valid 20/second presentation. Advance batch 40 by 11 ms crossing 2 second boundary.
    adj=before.replace('2010000,40,'+str(stimulus(40))+',2000000', '1999000,40,'+str(stimulus(40))+',1989000')
    assert adj!=before
    p.write_text(adj)
    run['measured_bounds']['presentation_latency_ms']=41.008
    run['artifacts']['display_wire']['sha256']=digest(p)
    print("wire buckets",sum(1000000<=int(r['t_us'])<2000000 for r in csv.DictReader(p.open())),sum(2000000<=int(r['t_us'])<3000000 for r in csv.DictReader(p.open())))
    print(review())
    cli(True,'MANUAL REVIEW REQUIRED')
