"""Physical slot timing and level challenges. No route or card is approved by these proxies."""
from itertools import product
from math import log, exp, sqrt
from check import require, BASE


def screen(emit):
    levels=[]
    for v,drop,ratio,leak,ron in product((3.,3.11605,3.46),(0.,.037914,.0432,.047,.05,.1,.28623),
             (.75,.78,.8,.9),(1.,5.,20.),(2.,4.5)):
        sd=v-drop
        loss=leak*1e-6*ron
        # R818 is downstream of the CLK termination and U806. For CMD
        # and DAT use the pullup current at zero volts and maximum rail.
        clk=(3.46/22317.5+leak*1e-6)*(47*1.033+16.)
        pull=sd/9670.*ron
        high=ratio*sd-loss-.75*v
        low=.25*v-.125*sd-loss
        levels.append(dict(Vlogic=v,SD_3V3=sd,card_VOH_fraction=ratio,leak_uA=leak,
                R_on=ron,MCU_high_mV=1000*high,MCU_low_mV=1000*low,
                card_high_mV=1000*(.8*v-loss-.625*sd),card_low_mV=1000*(.25*sd-loss-pull-.1*v),
                clk_loss_mV=clk*1e3,pullup_delta_mV=pull*1e3,
                clk_high_mV=1000*(.8*v-clk-.625*sd),
                required_card_VOH_fraction=(.75*v+loss)/sd,
                required_card_VOH_for50mV_fraction=(.75*v+loss+.05)/sd,
                possible_pullup_low_uA=1e6*sd/9670,card_swing_spare_mV=1000*(sd+.3-v)))
    emit("io",levels)
    require(any(r["MCU_high_mV"]<0 for r in levels if r["card_VOH_fraction"]==.75)
            and all(min(r["MCU_high_mV"],r["MCU_low_mV"],r["card_high_mV"],r["card_low_mV"],r["clk_high_mV"])>50.
                    for r in levels if r["card_VOH_fraction"]>=.8 and
                    r["Vlogic"]-r["SD_3V3"]<=.051),"card-level sensitivities")

    # Request, host divisor, card divisor. Model both a delayed host edge
    # and falling-card-clock launch. A measured relationship is mandatory.
    rows=[]
    for (request,h,d),load,rout,skew,launch in product(
       ((320,2,125),(400,10,20),(10000,2,4),(10001,16,0),(20000,8,0)),
       (16.,24.,32.,40.,60.),(10.,22.,35.,50.,100.),(.5,2.,5.),
       ("host-quarter","card-quarter","card-half")):
        clock=160/h/(2*d or 1)
        t=1000./clock
        c=(rout+47*1.033+16.)*load*.001
        b=(rout+4.5)*load*.001
        data_delay={"host-quarter":1000*h/160/4,"card-quarter":t/4,"card-half":t/2}[launch]
        # Time in ns to each receiving threshold from the full swing.
        # Differential delay includes clock crossing, earliest onset of
        # data transition and latest settled value, for either polarity.
        cearly=c*min(-log(1-.25),-log(.625))
        clate=c*max(-log(1-.625),-log(.25))
        bearly=b*min(-log(1-.25),-log(.625))
        blate=b*max(-log(1-.625),-log(.25))
        rise=c*log(.75/.375)
        fall=c*log(.625/.25)
        ih=data_delay+bearly-clate-5-skew
        isu=t-data_delay+cearly-blate-5-skew
        # Conservative additional receive flight beyond the card's 14 ns
        # data-transfer spec into CL. Host input setup/hold is not specified.
        response=14. if clock>=1 else 50.
        rxdelay=clate+response+b*log(4)+skew
        rxnext=t-rxdelay
        rxhalf=t/2-rxdelay
        # Current after a step, assuming all capacitance downstream.
        # The 25 mA limit is continuous. Peak legality needs vendor review.
        ipeak=3.46/(rout+4.5)
        rms=ipeak*sqrt(b/t*(1-exp(-t/b)))
        avg=2*clock*1e-6*load*3.46
        rows.append(dict(request_kHz=request,host_div=h,card_div=d,actual_MHz=clock,
             phase=launch,cap_pF=load,driver_ohm=rout,skew_ns=skew,CLK_rise_ns=rise,
             CLK_fall_ns=fall,CLK_10_90_ns=log(9)*c,CLK_rise_fall_spare_ns=10-max(rise,fall),
             CLK_dwell_spare_ns=t/2-clate+cearly-10-skew,TX_setup_spare_ns=isu,
             TX_hold_spare_ns=ih,RX_half_available_ns=rxhalf,RX_next_available_ns=rxnext,
             RX_hold_before_skew_ns=cearly+b*min(-log(.75),-log(.75)),
             max_edge_mA=ipeak*1000,estimated_rms_mA=rms*1000,mean_absolute_mA=avg*1000,
             CL40_spare_pF=40-load,clock_ceiling_kHz=(400 if clock<1. else 25000)-clock*1000))
    emit("serial",rows)
    for rate in (10000,20000):
        base=[r for r in rows if r["request_kHz"]==rate and r["cap_pF"]<=40
              and r["driver_ohm"]<=50 and r["skew_ns"]<=2 and r["phase"]==("card-quarter" if rate==10000 else "card-half")]
        stamps=("CLK_rise_fall_spare_ns","CLK_dwell_spare_ns","TX_setup_spare_ns","TX_hold_spare_ns",
                "RX_next_available_ns")
        worst={m:min(r[m] for r in base) for m in stamps}
        require(min(worst.values())>0,("conditional aperture",rate,worst))
        print(rate,"kHz fitted timing spare",worst)
    require(any(r["TX_hold_spare_ns"]<0 for r in rows if r["request_kHz"]==10000
                and r["phase"]=="host-quarter") and any(r["RX_half_available_ns"]<0 for r in rows),
            "phase adverse controls")
    source=BASE.parent/"firmware-source/firmware/rev1/cca_telemetry/src/recording"
    text=(source/"recorder.cpp").read_text()
    gate=(source/"media_gate.h").read_text()
    helper=(source/"sd_dividers.h").read_text()
    require("normalClockKHz = 20000" in text and "recoveryClockKHz = 10000" in text and
            all(k in gate for k in ("programClock(slot,320)","clockPattern(slot,activeKHz)",
                 "!clockReadback(slot) || !programClock(slot,320)",
                 "host.set_card_clk=dataClock","host.do_transaction=command","clockReadback(host.slot)")) and
            all(k in helper for k in ("if(khz==400 && *host==10 && *card==20){*card=25;}",
                   "if(khz==320 && *host==2 && *card==125){*host=10;*card=25;}",
                   "if(khz==10000 && *host==2 && *card==4){*host=16;*card=0;}",
                   "if(khz==320)return h==10 && divider.div1==25;",
                   "if(khz==10000)return h==16 && divider.div1==0;",
                   "khz==20000 && h==8 && divider.div1==0","clock.phase_dout!=phase",
                   "khz==20000?4:1","clock.phase_core || clock.phase_din",
                   "clockEnable()==2 && registerPattern(khz,outputPhase(khz)) && receivePattern();",
                   "if(clockEnable() || !registerPattern(busKHz,1) || !prepareReceive())return false;",
                   "SDHOST_CCMD_IN_2_IDX==179 && SDHOST_CDATA_IN_20_IDX==213",
                   "board::sdCommand==38 && board::sdData0==41",
                   "rxMask=0x1bu;", "rxEdges=(1u<<3)|2u;", "esp_clk_apb_freq()==80000000",
                   "muxMask=MCU_SEL_M|FILTER_EN|FUN_IE;",
                   "(REG_READ(GPIO_FUNC179_IN_SEL_CFG_REG)&0xffu)==(0x80u|board::sdCommand)",
                   "(REG_READ(GPIO_FUNC213_IN_SEL_CFG_REG)&0xffu)==(0x80u|board::sdData0)",
                   "return receiveConfigured && receiveRoutes() &&",
                   "(REG_READ(GPIO_PIN38_REG)&rxMask)==rxEdges",
                   "(REG_READ(GPIO_PIN41_REG)&rxMask)==rxEdges",
                   "if(busKHz!=320 || !receiveRoutes() || !setReceiveEdges(GPIO_PIN38_REG) ||",
                   "!setReceiveEdges(GPIO_PIN41_REG))return false;",
                   "const uint32_t next=(REG_READ(reg)&~rxMask)|rxEdges;",
                   "return REG_READ(reg)==next && !clockEnable() && valid();",
                   "if((next!=ClockStep::disabled || busKHz) && !receivePattern())return clockFault();",
                   "const uint32_t word=(SDMMC.clock.val & ~7u)|4u;",
                   "if(!valid() || clockEnable())return false;",
                   "SDMMC.clock.val=word;","if(SDMMC.clock.val!=word)return false;",
                   "gr86_native_sdmmc_start(slot,cmd,arg)")),
            "actual rate and hold-register binding")

    off=[]
    for direction,line,cap,coupling,injection,pull in product(("MCU-to-SD","SD-to-MCU"),
            ("CLK","CMD","DAT0"),(5.,10.,20.,40.),(.01,.1,1.,4.),(0.,2.,10.),(9670,10330,1.e12)):
        # C_OFF to ground is not a transfer capacitance. The 4pF row
        # intentionally couples that entire value as an adverse control.
        step=(coupling*3.46+injection)/(coupling+cap)
        decay=exp(-25./(pull*(coupling+cap)*.001))
        off.append(dict(direction=direction,line=line,receiver_pF=cap,
                 assumed_transfer_pF=coupling,assumed_charge_pC=injection,bias_ohm=pull,
                 initial_step_mV=1000*step,after25ns_mV=1000*step*decay,
                 clamp_spare_mV=1000*(.3-step),injection_unknown=True))
    emit("feedthrough",off)
    require(any(r["clamp_spare_mV"]<0 for r in off) and
            any(r["clamp_spare_mV"]>0 for r in off),"off transfer unknown")
