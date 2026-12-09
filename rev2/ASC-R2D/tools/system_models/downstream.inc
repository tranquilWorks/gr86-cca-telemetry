ASC-R2B downstream power, supervisor and switched reservoirs
* I32 isolation/enable/bulk network adapted to the fitted components.
* The 5 V Thevenin source is an explicit boundary at U121 output.
.include "averaged-buck.lib"
Vlogic one 0 1
V5 drive 0 PWL(0 0 2m 0 7m {rail} 620m {rail} 621m 0 940m 0 941m {rail})
Rout5 drive source5 {rsource}
R128 source5 rail5 .005
* Controlled reverse-blocking load switch, NOT its vendor transistor model.
* 5V PGOOD: min/max crossings swept separately. 100us fall lag is allocation.
R151 rail5 feediso .005
Sgood5 one good5 iso_en_pin 0 good5model
Rgood5 good5 0 1k
.model good5model SW(Ron=.01 Roff=1e12 Vt=0.6499999999999999 Vh=0.04999999999999999)
Bgooddelay 0 gooddelay I={(v(good5)-v(gooddelay))/(v(good5)>v(gooddelay) ? 0.0001442695416700931 : 0.0003606738541752327)}
Cgooddelay gooddelay 0 1 IC=0
Bage 0 ageiso I={v(switchon)>.5 ? 1 : -v(ageiso)/1u}
Cageiso ageiso 0 1 IC=0
Rageiso ageiso 0 1e12
Bvslew slewiso 0 V={min(max((v(ageiso)-0.0005)/0.01157,0),max(v(feediso),0))}
* Conductance servo only models slew-limited turn-on. It has no artificial current limit.
Vpass feediso feedpass 0
Bpass feedpass vin I={v(switchon)>.5 ? v(feediso,vin)*(v(feediso,vin)<0 ? 1/0.04 : min(1/0.04,max(v(slewiso,vin),0)*1e6)) : -0.0001*clip(v(vin),0,1)}
Bbias feediso 0 I={50u*clip(v(feediso),0,1)}


R160 vin snsiso 6340.0
R161 snsiso 0 1000.0
Bic151 vin 0 I={10u*clip(v(vin),0,1)}
* Reserve additional leakage for both MLCC banks and board, independent of switch allocation.
Bcapleak vin 0 I={0.0094*clip(v(vin),0,1)}
Sgoodlocal one localgood snsiso 0 snsmodel
Rgoodlocal localgood 0 1k
.model snsmodel SW(Ron=.01 Roff=1e12 Vt=0.485 Vh=0.03)

Bsnsfilter 0 snsfiltered I={(v(localgood)-v(snsfiltered))/7.213477083504654e-06}
Csnsfilter snsfiltered 0 1 IC=0
Bsnsprev 0 snsprev I={(v(snsfiltered)-v(snsprev))/1u}
Csnsprev snsprev 0 1 IC=0
Bsnsevent snsevent 0 V={clip((v(snsprev)-v(snsfiltered)-.02)/.01,0,1)*clip((.5-v(snsfiltered))/.01,0,1)}
Brestart 0 restartage I={-v(snsevent)*v(restartage)/10n + (1-v(snsevent))*clip((.1-v(restartage))/.001,0,1)}
Crestart restartage 0 1 IC=0
Rrestart restartage 0 1e12
Bswitchon switchon 0 V={v(gooddelay)>.5 && v(restartage)>0.002 ? 1 : 0}
Bpgwant pgwant 0 V={min(v(localgood),v(switchon))}
Bpgdelay 0 pgdelay I={(v(pgwant)-v(pgdelay))/(v(pgwant)>v(pgdelay) ? 0.0001442695416700931 : 7.213477083504654e-06)}
Cpgdelay pgdelay 0 1 IC=0
Bpgsink en151 0 I={(1-clip(v(pgdelay),0,1))*v(en151)/400}
R159pull rail5 en151 47000
C165en en151 0 2.2e-07
Benleak actual_en151 0 I={300n*clip(v(en151),0,1)}
S151en one enable_ctrl actual_en151 0 en151model
R151en enable_ctrl 0 1k
.model en151model SW(Ron=.01 Roff=1e12 Vt=1.22 Vh=0.28)
C151 vin C151_esr {22u*ceramic}
R_C151 C151_esr 0 .01
C152 vin 0 2.2e-07
* Other 5V consumers and known decoupling aggregate, enabled by available voltage.
C502 rail5 0 100n
R401 rail5 gps_in .005
C401 gps_in 0 {22u*ceramic}
Bother5 rail5 0 I={.0792*clip(v(rail5)/4.5,0,1)}
* shared 1V computational logic reference
Suv one enable enable_ctrl 0 uv_sw
Ruv enable 0 1k
.model uv_sw SW(Ron=.01 Roff=1e12 Vt=.5 Vh=.01)
XU151 vin sw source fb enable U151_DERIV PARAMS: VREF={ref3} TSS={soft3} TDELAY=0.001
+ TFPWM=0.008 KP={gain3} FZ=1000 FP=80000 TI=3e-06 LNOM=6.8u IPOS=3.18 INEG=0.75
L151 sw winding {6.8u*lscale}
R_L151 winding source {.0295*dcrscale}
C155 source C155_ESR {22u*ceramic}
R_C155 C155_ESR 0 0.01
C156 source C156_ESR {22u*ceramic}
R_C156 C156_ESR 0 0.01
C157 source C157_ESR {22u*ceramic}
R_C157 C157_ESR 0 0.01
C158 source C158_ESR 1e-07
R_C158 C158_ESR 0 0.01
C201 main C201_ESR {load_cap_u*1u*ceramic}
R_C201 C201_ESR 0 0.01
C204 main C204_ESR {load_cap_u*1u*ceramic}
R_C204 C204_ESR 0 0.01
C202 main C202_ESR 1e-07
R_C202 C202_ESR 0 0.01
C205 main C205_ESR 1e-07
R_C205 C205_ESR 0 0.01
C301 main C301_ESR 1e-07
R_C301 C301_ESR 0 0.01
C302 main C302_ESR 1e-06
R_C302 C302_ESR 0 0.01
C404 main C404_ESR 1e-07
R_C404 C404_ESR 0 0.01
R906 rail5 analog5 1
C531 analog5 C531_ESR 1e-07
R_C531 C531_ESR 0 0.01
VR158 main branch_sense 0
Rbranch branch_sense branch_l 0.11
Lbranch branch_l branch_r 2e-07
R158 bulksw_out damped 0.3
C206 damped C206_ESR {680u*bulk}
R_C206 C206_ESR 0 {esr}
R155 source fb {11800*fbscale}
R156 fb trim 4990
R180 trim 0 {trim_ohm}
R153 source main_feed 0.01
Rmainfeed main_feed main_l 0.075
Lmainfeed main_l main 3e-07
R154 main 0 1000
Vload requested 0 PWL(0 .15 550m .15 550.01m .75 580m .75 580.01m .15)
Bload main 0 I={(v(ready)>.5 ? v(requested) : 0.02)*clip(v(main)/2.7,0,1)}
* TPS3808E G33 with CT high via fitted R204. Prescribed release-delay and threshold corners.
Svalid one valid main 0 valid_sw
Rvalid valid 0 1k
.model valid_sw SW(Ron=.01 Roff=1e12 Vt={trip+hyst/2} Vh={hyst/2})
Btimer 0 timer I={v(valid)>.5 ? (v(timer)<1.01 ? 1u : 0) : -v(timer)}
Ctimer timer 0 {resetdelay*1u} IC=0
Rtimer timer 0 1e12
Bready ready 0 V={v(valid)>.5 && v(timer)>1 ? 1 : 0}
Breset reset_ctl 0 V={1-v(ready)}
Vlow low 0 .4
Sreset reset_raw low reset_ctl 0 reset_sw
.model reset_sw SW(Ron=.05 Roff=1e12 Vt=.5 Vh=.01)
R203 reset_raw en 1k
R201 main en 10k
Cen en 0 20p
.options method=gear maxord=2 reltol=0.0002 abstol=1n vntol=1u
R164gate vin disg 4700
Cdisg disg 0 2e-09
Bq152gate disg 0 I={2e-05*clip(v(disg),0,1)}
Bq153gate en151 0 I={2e-05*clip(v(en151),0,1)}
Bq153 disg 0 I={v(disg)*clip((v(en151)-2.5)/.1,0,1)/0.3}
VR165 source disfeed 0
R165 disfeed disdrain 4.7
Bq152 disdrain 0 I={v(disdrain)*clip((v(disg)-2.5)/.1,0,1)/0.3}
Dq152body 0 disdrain body_diode

R166en en151 actual_en151 330000
R167en actual_en151 0 330000
Cen151 actual_en151 0 2e-11
R162phys rail5 iso_en_pin 4700.0
R163phys iso_en_pin 0 1000.0
Biso_en_leak iso_en_pin 0 I={1e-07*clip(v(iso_en_pin),0,1)}
Bsns_leak snsiso 0 I={1e-07*clip(v(snsiso),0,1)}

Rhold vin hold_l 0.06
Lhold hold_l hold_bus 3e-07
R_C162 hold_bus c162 {esr}
C162 c162 0 {470u*bulk}

C161phys feediso 0 100n
R169 bulk_en_in bulk_en_pin 3010.0
R170 bulk_en_pin 0 1000.0
Rbulk_en_in main bulk_en_in .001
Bbulk_en_leak bulk_en_pin 0 I={1e-07*clip(v(bulk_en_pin),0,1)}
Sbulk_en one bulk_want bulk_en_pin 0 bulk_enmodel
Rbulk_want bulk_want 0 1k
.model bulk_enmodel SW(Ron=.01 Roff=1e12 Vt=0.6499999999999999 Vh=0.04999999999999999)
Bbulk_delay 0 bulk_enabled I={(v(bulk_want)-v(bulk_enabled))/0.0001442695416700931}
Cbulk_delay bulk_enabled 0 1 IC=0
Bbulk_age 0 bulk_age I={v(bulk_enabled)>.5 ? 1 : -v(bulk_age)/1u}
Cbulk_age bulk_age 0 1 IC=0
Rbulk_age bulk_age 0 1e12
Bbulk_slew bulk_slew 0 V={min(max((v(bulk_age)-.0005)/0.023819999999999997,0),max(v(branch_r),0))}
Vbulkpass branch_r bulk_feed 0
Bbulkpass bulk_feed bulksw_out I={v(bulk_enabled)>.5 ? v(bulk_feed,bulksw_out)*(v(bulk_feed,bulksw_out)<0 ? 1/0.06 : min(1/0.06,max(v(bulk_slew,bulksw_out),0)*1e6)) : -100u*clip(v(bulksw_out),0,1)}
Bbulk_bias main 0 I={50u*clip(v(main),0,1)}
Rbulk_localcap branch_r bulk_localcap .01
C167phys bulk_localcap 0 1e-06
R168bleed damped 0 1000
Bbulk_capleak damped 0 I={0.008568*clip(v(damped),0,1)}


Bnomlow norm_low 0 V={v(ready)<.5 ? 1 : 0}
Bbelow below 0 V={v(main)<trip ? 1 : 0}
.meas tran normal_reset_low_s INTEG v(norm_low) FROM=.549 TO=.619
.meas tran normal_dwell_below_trip_s INTEG v(below) FROM=.549 TO=.619
.meas tran normal_en_min MIN v(en) FROM=.549 TO=.619
.meas tran normal_reset_raw_min MIN v(reset_raw) FROM=.549 TO=.619
.meas tran normal_rail_max MAX v(main) FROM=.549 TO=.619
.meas tran off_ready FIND v(ready) AT=.93
.tran 8u 1.49 0 8u
.meas tran first_ready WHEN v(ready)=.5 RISE=1
.meas tran reset_drop WHEN v(ready)=.5 FALL=1
.meas tran second_ready WHEN v(ready)=.5 RISE=2
.meas tran load_min MIN v(main) FROM=.55 TO=.58
.meas tran release_max MAX v(main) FROM=.58 TO=.62
.meas tran low5 MIN v(source5) FROM=.55 TO=.58
.meas tran input_peak MAX i(Vpass)
.meas tran coil_peak MAX i(L151)
.meas tran final3 FIND v(main) AT=1.48
.meas tran keyoff3 FIND v(main) AT=.93
.meas tran ready_after FIND v(ready) AT=1.48
.end
