"""Connect the blocking diode, switch, PWM controller and four input MLCCs to their native copper ports."""
from extracted_output import network

CAPS = ('C121', 'C122', 'C123', 'C129')
SOURCE = 'D124.1'


def connect(deck, rows, corner):
    labels = [ref + '.1' for ref in CAPS] + ['Q121.5', 'U121.20']
    ports, copper = network(rows, labels, SOURCE, corner)
    switch = ports['Q121.5']
    controller = ports['U121.20']
    touched = set()
    result = []
    for line in deck.splitlines():
        words = line.split()
        name = words[0] if words else ''
        if name in ('Dblock', 'Rblockleak'):
            assert words[2] == 'vin'
            words[2] = ports[SOURCE]
            line = ' '.join(words)
        elif name.startswith('CinC') and name[3:] in CAPS:
            assert words[1] == 'vin'
            words[1] = ports[name[3:] + '.1']
            line = ' '.join(words)
        elif name in ('Bsw', 'Bim', 'Dreturn'):
            line = line.replace('vin', switch)
        elif name == 'Bin':
            # The original expression splits switch and controller bias currents.
            # Switch drain power and the modeled 10 mA bias now use separate ports.
            drive, bias = line.split('+.010*')
            assert drive.startswith('Bin vin ') and bias.endswith('}')
            drive = drive.replace('Bin vin ', 'Bin ' + switch + ' ') + '}'
            line = drive + '\nBctrlbias ' + controller + ' ' + words[2] + ' I={.010*' + bias.replace('vin', controller)
        elif name in ('Bcmd', '.save', 'wrdata'):
            line = line.replace('v(vin)', f'v({controller})')
        elif name == '.options':
            result.extend(copper)
        result.append(line)
        touched.add(name)
    required = {'Dblock','Rblockleak','Bsw','Bin','Bim','Dreturn','Bcmd','CinC121','CinC123','CinC129','.options'}
    if required - touched:
        raise ValueError(f'Missing native input circuit elements {required - touched}')
    return '\n'.join(result) + '\n'
