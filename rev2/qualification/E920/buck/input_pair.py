"""Two-terminal warning and cut dividers with explicit high-arm midpoint."""
from inlet import require

# KOA 0.05% at 25 C plus 5 ppm/K over 125 K. RNCF 0.01%, 2 ppm/K.
# Both get an independent installed 2,000 ppm and 50 mOhm for each termination pair.
# KOA adds 50 mOhm for each of two environmental tests or 200 mOhm
# in the higher-ageing control.
KOA=.0005+.000005*125
RNCF=.0001+.000002*125


def errors(age=.002):
    return (33200*(KOA+age)+(.30 if age>=.0045 else .25 if age>=.0035 else .15),10000*(RNCF+.002)+.05)


def spread(age=.002):
    return sum(errors(age))/43200.


def divider(s,branch,mid,A,B,C):
    """Norton elimination of R133, R185 and the midpoint capacitance."""
    edits={'double sense=0,':'double midUV=0,sense=0,',
        branch: f'''const double gaUV=1./({A}),gbUV=1./({B}),gmUV=({C})/h;
        const double rhsUV=gaUV*v+gmUV*midUV,allUV=gaUV+gbUV+gmUV;
        b.g=gbUV*(gaUV+gmUV)/allUV; b.b=gbUV*rhsUV/allUV;
        {mid}''',
        'sense=b.node(release,1/g);':'''sense=b.node(release,1/g);
        midUV=(rhsUV+gbUV*sense)/allUV;'''}
    for key,value in edits.items():
        require(s.count(key)==1,'midpoint solver '+key)
        s=s.replace(key,value)
    return s


def simple(s,reference=.0050999999999999995):
    """Nominal midpoint. 1 pF coupled to GND on the installed split."""
    return divider(s,
        f'b.g=1/43200.+1/2870.+{reference}/h; b.b=v/43200.+sense*{reference}/h;',
        f'b.g+=1/2870.+{reference}/h; b.b+=sense*{reference}/h;',
        '33200.','10000.','1.e-6')
