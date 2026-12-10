"""Position-dependent averaged MOSFET channel losses, ordered high side then low side."""
ACTIVE = ('BUK9M43-100EX', 'BUK9M120-100EX')
CHANNELS = {.15:(.035,.100), .25:(.043,.120), .4:(.121,.340)}

def resistance(parts, axis):
    pair = tuple(parts[r][1] for r in ('Q121','Q122'))
    if pair == ('BUK9M60-100LX',)*2:
        return {.15:.04,.25:.07,.4:.16}[axis]
    if pair != ACTIVE or parts['Q121'][2]['5']!='5V_VIN_BLOCKED' or parts['Q122'][2]['5']!='5V_SW':
        raise ValueError('uncharacterized MOSFETs or power-channel assignment')
    hi,lo=CHANNELS[axis]
    return f'R={{ {lo}+({hi}-{lo})*v(act) }}'
