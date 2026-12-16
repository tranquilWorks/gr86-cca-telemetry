    for issuer,identifier,ok in [('SIM','A',False),('SIM','A ',True),('sim','A',True)]:
        changed=read(files[1])
        for row in changed:
            row.update(issuer=issuer,allocation_id=identifier)
        write(files[1],changed)
        exercise(ok)
        print('Reused allocation',repr(issuer),repr(identifier),'accepted',ok)
