"""J201 adapter mixin. Supply a 115200 8N1 pyserial port, timeout <=0.2 s."""
import re,time

class J201:
    def command(self,text):
        if not re.fullmatch(r'CAL (BOOT [0-9A-F]{16}|SHOW|RAW|REF [45]\.\d{6}|ADC (SIG|EXC) [01] [0-5]\.\d{6}|VERIFY (SIG|EXC) 0\.\d{6})',text):
            raise ValueError('not a fixture command')
        if self.port.timeout is None or self.port.timeout>.2 or self.port.write_timeout is None or self.port.write_timeout>1:
            raise ValueError('UART must have bounded read and write timeouts')
        self.port.reset_input_buffer()
        data=(text+'\n').encode('ascii')
        if self.port.write(data)!=len(data):raise IOError('short UART write')
        deadline=time.monotonic()+3
        lines=[]
        while time.monotonic()<deadline:
            raw=self.port.read_until(b'\n',256)
            if not raw:continue
            if not raw.endswith(b'\n'):raise IOError('incomplete response')
            line=raw.decode('ascii').removesuffix('\n').removesuffix('\r')
            if 'FAILED' in line or 'Refused:' in line:raise IOError(line)
            if text.startswith('CAL BOOT ') and line.startswith('BOOT '):
                if not re.fullmatch(r'BOOT '+text[9:]+r' [0-9A-F]{16} [0-9A-F]{16}',line):
                    raise IOError('ambiguous or stale boot reply')
                return line
            if text=='CAL SHOW':
                labels=['Device base MAC:','Oil calibration device binding:','Pressure reference:',
                        'Rev1 oil model v5:','  SIG points=','  EXC points=']
                if line.startswith(labels[len(lines)]):
                    lines.append(raw)
                    if len(lines)==len(labels):
                        if getattr(self.port,'in_waiting',0):raise IOError('extra CAL SHOW bytes')
                        return b''.join(lines).decode('ascii')
                else:raise IOError('inconsistent CAL SHOW')
            elif text.startswith('CAL REF ') and line.startswith('REF '):return line
            elif (text=='CAL RAW' or text.startswith('CAL REF ')) and line.startswith('RAW '):
                if text!='CAL RAW' and line!='RAW INVALID':raise IOError('unexpected signal during reference probe')
                return line
            elif text.startswith('CAL ADC ') and line.startswith('ADC point saved'):return line
            elif text.startswith('CAL VERIFY ') and line=='ADC measured error bound saved':return line
        raise TimeoutError('J201 response lost. Quarantine and inspect saved calibration before retry.')
