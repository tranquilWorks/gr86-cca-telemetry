"""Exercise the real station port with protocol traffic on a Linux pseudoterminal."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
import struct
import time

from service import display_status
from read_live import Link,wire


def transaction(busy):
    master,slave=os.openpty()
    def logger():
        time.sleep(.05)
        def emit(kind,body,flags):
            os.write(master,wire.encode_frame(wire.Frame(kind,7,0,body,flags)))
        grant=wire.Command(77,wire.Opcode.POLL,struct.pack("<IHH",12000,wire.MAX_WIRE_FRAME,0))
        emit(wire.MessageType.COMMAND,wire.encode_command(grant),wire.FLAG_REQUEST_REPLY)
        frame,cmd=Link(master).receive(time.monotonic()+2)
        assert frame.flags==wire.FLAG_REQUEST_REPLY and cmd.opcode==wire.Opcode.GET_STATUS
        if busy:
            ack=wire.Ack(cmd.request_id,cmd.opcode,wire.AckCode.BUSY)
            emit(wire.MessageType.ACK,wire.encode_ack(ack),wire.FLAG_RESPONSE)
        else:
            status=wire.Status(wire.LoggingState.RECORDING,wire.SdState.READY,15,3,4,5,123456)
            emit(wire.MessageType.STATUS,wire.encode_status(status),wire.FLAG_RESPONSE)
    try:
        with ThreadPoolExecutor(1) as pool:
            peer=pool.submit(logger)
            try:result=display_status(os.ttyname(slave))
            except ValueError as e:
                if not busy:raise
                result=str(e)
            peer.result()
        return result
    finally:
        os.close(master);os.close(slave)


if __name__=="__main__":
    healthy=transaction(False);fault=transaction(True)
    assert healthy["sd_free_kib"]==123456 and fault=="J705 rejected fixture request"
    print(json.dumps(dict(scope="Linux PTY at configured bus speed; physical transceiver and cable timing require a scope.",
                          direct_status=healthy,deliberate_busy_response=fault),indent=2))

