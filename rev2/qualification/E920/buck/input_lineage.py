"""Use U1402 as the only 3.07 V sensor and U202.MR as downstream reset."""
from inlet import require


def adapt(program):
    def edit(a,b,n=1):
        nonlocal program
        require(program.count(a)==n,('arm overlay',a))
        program=program.replace(a,b)
    first=program.index('        // MR follows the original CORE level.')
    last=program.index('        oilAge=excite?',first)
    program=program[:first]+program[last:]
    edit('static int tracker;', '''static int tracker;
// Deliberate historical attachment, isolated operator, and SENSE glitch.
static int oilPolicy=1;
static bool viaSense=true;
static double oilPower=.48000;''')
    edit('        cpuage=three>3.11605?cpuage+T:0.;','''        // Timed U1402.3 follows RUN. U1402 senses the local
        // rail. No sensor re-start caused only by a withdrawn PG or
        // a held storage veto. The converter may switch before port
        // power is permitted. U501.7 now follows SENSOR_REG through R531/2.
        if(!viaSense || !run || three<3.11605 || (!oilPolicy && !core)){
            oilGate=0.;oilArmed=false;
        }else if(three>=3.19395125 || oilArmed){
            if(oilArmed)oilGate+=T;
            oilArmed=true;
        }
        if(oilArmed && oilGate==0.)event("OIL_ARM",true,v);
        bool good1402=oilArmed && oilGate>=max(oilDelay,0.);
        bool excite=oilDelay<0?cpu:good1402;
        bool bootGate=oilPolicy==1?good1402:three>3.11605;
        cpuage=bootGate && three>=2.43814?cpuage+T:0.;
        // Include the existing SENSE-to-release endpoint, now as two
        // intervals. Independent analog charge limits are checked
        // separately. Never award the sensor timer to the MCU delay.
        double minDelay=180000.;
        double maxDelay=420000.-(oilPolicy==1?max(oilDelay,0.):0.);''')
    edit('(c.late?420000.:180000.)','(c.late?maxDelay:minDelay)')
    edit('(c.late?420000:180000)','(c.late?maxDelay:minDelay)')
    edit('double oil=.42870*','double oil=oilPower*')
    edit('if(core && oilDelay>0. &&','if(oilArmed && oilDelay>0. &&')
    # When the initial ramp has ended retain the full U501 and sensor
    # port budget during idle. Do not charge the same port a second time
    # in an active write. Separate mechanical controls overlay persistent
    # and larger loads in input_rearm.
    edit('double sensorLoad=ix+(!settling)*active*sensor*core*norm(w.X/4.5);',
          '''double port=(settling?0.:max(active,excite && oilAge>1900.?norm((oilAge-1900.)/400.):0.));
                double sensorLoad=ix+port*sensor*(core||excite)*norm(w.X/4.5);''')
    edit('sensor*(settling?1.:active*core*norm(w.X/4.5))','sensor*(settling?1.:port*(core||excite)*norm(w.X/4.5))')
    # Q1401 sinks the R1408 load while enabled. Include all 160 uA from
    # X even when off and 225 uA extra for the RUN network. R164 pressure adds 100 uA to Y independently of
    # the former modeled digital losses and throughout collapse.
    edit('double ix=(c.currentError+.026+local','double ix=(c.currentError+.026+.000385+local')
    edit('w.iSense=oil*norm','w.iSense=(oil+.00016)*norm')
    edit('double iy=xLoss+', 'double iy=xLoss+.0001*norm(w.Y/.1)+')
    return program

