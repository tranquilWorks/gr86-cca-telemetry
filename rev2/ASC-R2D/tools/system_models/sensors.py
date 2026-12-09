"""Connector-domain DC and passive RC error propagation for the five fitted buffer paths."""
from itertools import product
from math import pi


def gain(upper, bottom, feedback, ground):
    return bottom / (upper + bottom) * (1 + feedback / ground)


def evaluate():
    rows = {}
    for name, resistor in (("oil_and_excitation", 200e3), ("auxiliary", 180e3)):
        gains = [gain(1e6*a, 4020*b, resistor*c, 1000*d)
                 for a,b,c,d in product((.999, 1.001), repeat=4)]
        rows[name] = dict(nominal=gain(1e6,4020,resistor,1000), low=min(gains), high=max(gains),
                          maximum_buffer_V_at_5p25_V=5.25*max(gains))
    oil = rows["oil_and_excitation"]
    points = []
    # Return rise and positive-leg loss sum to the allocated remote excitation loss.
    # The ECU-side signal is referenced to board GND. No key-on zero correction.
    for excitation, psi, loss in product((4.90,5.0,5.10), (0,75,150), (0,.095)):
        ratio = .1 + .8 * psi / 150
        signal = [ratio*(excitation-loss) + return_rise for return_rise in (0,loss)]
        pressures = [150*(s*gs/(excitation*ge)-.1)/.8
                     for s,gs,ge in product(signal,(oil["low"],oil["high"]),(oil["low"],oil["high"]))]
        points.append(dict(board_excitation_V=excitation, actual_psi=psi, loop_drop_V=loss,
                           indicated_min_psi_before_calibration_or_clipping=min(pressures),
                           indicated_max_psi_before_calibration_or_clipping=max(pressures)))
    resistance = 1 / (1/1e6 + 1/4020)
    return dict(gains=rows, divider_pole_Hz=1/(2*pi*resistance*220e-9),
                adc_input_RC_s=100*4.7e-9, illustrative_uncalibrated=points,
                scope="Ideal buffer and ADC. Excludes offset, bandwidth, settling, timestamp skew, ADC and sensor errors. "
                      "Calibration residuals and the distribution of cable/return drop must be measured on each setup.")


def antenna(c):
    c.pins("J401",{1:"GPS_EXT_ANT",2:"GND"})
    c.pins("D402",{1:"GPS_EXT_ANT",2:"GND"})
    c.pins("L406",{1:"GPS_ANT_RF_BIASED",2:"GPS_EXT_ANT"})
    c.pins("U401",{1:"GPS_3V3",9:"GPS_TX_RAW",10:"GPS_RX_MODULE",11:"GPS_ANT_RF_BIASED",13:"GPS_PPS_RAW"})
    c.value("L406","1.6nH 10% RF MATCH")
    return dict(series_reactance_at_L1_ohm=[2*pi*1575.42e6*1.6e-9*k for k in (.90,1,1.10)],
                scope="Direct DC path from PA1616D RF bias through L406 to J401 center, ESD shunt D402. "
                      "Reactance only; impedance, insertion loss, antenna supply and reception require a physical fixture.")


def excitation_budget(cases):
    # TI specifies 250 mOhm max only from 0.1 to 2 A. Extend it as a sensitivity.
    rows = []
    for case, current in product(cases,(.0065,.075)):
        drop = current*(.47*1.01+.25)
        for name,rail in (("step",case["step_min_V"]),("settled",case["settled_min_V"])):
            board = rail-drop
            rows.append(dict(source_V=case["source_V"], reference_V=case["reference_V"],
                             bank_ohm=case["enabled_bank_ohm"], condition=name,sensor_rail_A=current,
                             board_excitation_V=board, cable_drop_budget_to_4p75_V=board-4.75,
                             remote_V_at_95mV_drop=board-.095))
    return dict(cases=rows,scope="Assumes enabled U501, 0.25 ohm at sub-100 mA as sensitivity, worst R507, "
                "no copper or jumper drop, no reservoir dynamics, 95 mV remote loop allocation. "
                "Measure board and remote excitation simultaneously; the remote and other port loads differ.")
