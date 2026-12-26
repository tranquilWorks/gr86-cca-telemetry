"""Rev1 logger wire protocol reference. Python 3.8+, standard library only.

This implements host-side serialization and validation, not device firmware.
See README.md for units, scheduling, command policy and session handling.
"""

from collections import Counter
from dataclasses import dataclass
from enum import IntEnum
import math
import struct
import zlib

MAGIC = 0x8653
VERSION = 1
SCHEMA_ID = 0x00008601
SCHEMA_REVISION = 1
MAX_PAYLOAD = 256
HEADER = struct.Struct("<HBBHHIQ")
CRC = struct.Struct("<I")
MAX_RAW_FRAME = HEADER.size + MAX_PAYLOAD + CRC.size  # 280
MAX_ENCODED_FRAME = MAX_RAW_FRAME + MAX_RAW_FRAME // 254 + 1  # 282
MAX_WIRE_FRAME = MAX_ENCODED_FRAME + 1  # delimiter included
AGE_UNKNOWN = 0xFFFFFFFF
FLAG_RESPONSE = 0x0001
FLAG_REQUEST_REPLY = 0x0002
FLAG_MASK = FLAG_RESPONSE | FLAG_REQUEST_REPLY
RS485_BAUD = 250000
RS485_GUARD_US = 200


class MessageType(IntEnum):
    HELLO = 1
    CHANNEL_CATALOG = 2
    SAMPLE_BATCH = 3
    STATUS = 4
    MONITOR_LAP = 5
    COMMAND = 0x20
    ACK = 0x21
    STORAGE = 0x30
    FILE_REQUEST = 0x31
    FILE_REPLY = 0x32


class Unit(IntEnum):
    RPM = 1
    PASCAL = 2
    CELSIUS = 3
    PERCENT = 4
    DEGREE = 5
    METRE_PER_SECOND = 6
    VOLT = 7
    METRE = 8
    DIMENSIONLESS = 9
    COUNT = 10
    METRE_PER_SECOND_SQUARED = 11
    RADIAN_PER_SECOND = 12
    SECOND = 13
    BITMASK = 14


class Source(IntEnum):
    OEM_CAN = 1
    ADC = 2
    GNSS = 3
    FLEX = 4
    SYSTEM = 5
    IMU = 6


class Validity(IntEnum):
    UNAVAILABLE = 0
    VALID = 1
    STALE = 2
    SENSOR_FAULT = 3
    CONFIG_ERROR = 4


class LoggingState(IntEnum):
    STOPPED = 0
    RECORDING = 1
    ERROR = 2


class SdState(IntEnum):
    ABSENT = 0
    READY = 1
    FULL = 2
    IO_ERROR = 3


class Opcode(IntEnum):
    GET_STATUS = 1
    SUBSCRIBE = 2
    GET_CATALOG = 3
    READ_FILE = 4
    LIST_FILES = 5
    MARK_EVENT = 0x10
    SET_CONFIG = 0x11
    POLL = 0x7F


class AckCode(IntEnum):
    OK = 0
    BAD_REQUEST = 1
    BAD_STATE = 2
    NOT_FOUND = 3
    UNSUPPORTED = 4
    BUSY = 5
    DENIED = 6
    RANGE = 7
    INTERNAL = 8


class ConfigKey(IntEnum):
    DISPLAY_BRIGHTNESS_PERCENT = 1
    DISPLAY_PAGE = 2


class ProtocolError(ValueError):
    pass


class CobsError(ProtocolError):
    pass


class ChecksumError(ProtocolError):
    pass


class FrameTooLong(ProtocolError):
    pass


class PayloadError(ProtocolError):
    pass


class CommandPolicyError(ProtocolError):
    pass


def _pack(fmt, *values):
    try:
        return struct.pack(fmt, *values)
    except (struct.error, TypeError, OverflowError) as exc:
        raise PayloadError(str(exc)) from exc


def _exact(fmt, payload):
    if len(payload) != struct.calcsize(fmt):
        raise PayloadError("wrong payload length")
    return struct.unpack(fmt, payload)


def _enum(cls, value):
    try:
        return cls(value)
    except (ValueError, TypeError) as exc:
        raise PayloadError("unknown {}: {}".format(cls.__name__, value)) from exc


def _check(condition, text):
    if not condition:
        raise PayloadError(text)


def cobs_encode(data):
    """Encode bytes without the terminating zero delimiter."""
    result = bytearray([0])
    code_index, code = 0, 1
    for byte in data:
        if byte == 0:
            result[code_index] = code
            code_index = len(result)
            result.append(0)
            code = 1
        else:
            result.append(byte)
            code += 1
            if code == 0xFF:
                result[code_index] = code
                code_index = len(result)
                result.append(0)
                code = 1
    result[code_index] = code
    return bytes(result)


def cobs_decode(encoded):
    """Decode one nonempty COBS packet, without a delimiter."""
    if not encoded or 0 in encoded:
        raise CobsError("empty packet or embedded zero")
    result, index = bytearray(), 0
    while index < len(encoded):
        code = encoded[index]
        index += 1
        end = index + code - 1
        if end > len(encoded):
            raise CobsError("truncated COBS block")
        result.extend(encoded[index:end])
        index = end
        if code != 0xFF and index < len(encoded):
            result.append(0)
    return bytes(result)


@dataclass(frozen=True)
class Frame:
    message_type: MessageType
    sequence: int
    mono_us: int
    payload: bytes = b""
    flags: int = 0


def encode_frame(frame):
    """Encode a transport frame; typed payload validation is separate."""
    message_type = _enum(MessageType, frame.message_type)
    payload = bytes(frame.payload)
    if len(payload) > MAX_PAYLOAD:
        raise FrameTooLong("payload exceeds 256 bytes")
    _check(frame.flags >= 0 and not frame.flags & ~FLAG_MASK, "unknown flags")
    header = _pack(HEADER.format, MAGIC, VERSION, message_type, len(payload),
                   frame.flags, frame.sequence, frame.mono_us)
    raw = header + payload
    raw += CRC.pack(zlib.crc32(raw) & 0xFFFFFFFF)
    return cobs_encode(raw) + b"\x00"


def decode_packet(encoded):
    """Decode one COBS packet without a delimiter; enforce transport bounds."""
    if len(encoded) > MAX_ENCODED_FRAME:
        raise FrameTooLong("encoded frame exceeds 282 bytes")
    raw = cobs_decode(encoded)
    if len(raw) > MAX_RAW_FRAME:
        raise FrameTooLong("decoded frame exceeds 280 bytes")
    if len(raw) < HEADER.size + CRC.size:
        raise ProtocolError("truncated frame")
    magic, version, msg, length, flags, sequence, mono_us = HEADER.unpack_from(raw)
    if length > MAX_PAYLOAD:
        raise FrameTooLong("declared payload exceeds 256 bytes")
    if len(raw) != HEADER.size + length + CRC.size:
        raise ProtocolError("declared length does not match frame")
    expected_crc = CRC.unpack_from(raw, len(raw) - CRC.size)[0]
    if expected_crc != zlib.crc32(raw[:-CRC.size]) & 0xFFFFFFFF:
        raise ChecksumError("CRC32 mismatch")
    if magic != MAGIC:
        raise ProtocolError("wrong magic")
    if version != VERSION:
        raise ProtocolError("unsupported protocol version")
    _check(not flags & ~FLAG_MASK, "unknown flags")
    return Frame(_enum(MessageType, msg), sequence, mono_us,
                 raw[HEADER.size:-CRC.size], flags)


def decode_frame(wire):
    """Decode exactly one complete wire frame, including its zero delimiter."""
    if not wire or wire[-1] != 0:
        raise ProtocolError("missing frame delimiter")
    return decode_packet(wire[:-1])


class StreamDecoder:
    """Bounded incremental parser. Corrupt frames are counted and discarded.

    A packet over the cap causes discard through the next zero delimiter;
    no suffix of that packet is accidentally accepted as another frame.
    """

    def __init__(self):
        self._buffer = bytearray()
        self._discard = False
        self.errors = Counter()
        self.frames_received = 0
        self.last_error = None

    @property
    def buffered_bytes(self):
        return len(self._buffer)

    def reset(self):
        """Clear partial input on reconnect; retain diagnostic counters."""
        self._buffer.clear()
        self._discard = False

    def _error(self, exc):
        self.errors[type(exc).__name__] += 1
        self.last_error = str(exc)

    def feed(self, chunk):
        frames = []
        for byte in chunk:
            if byte == 0:
                if self._discard:
                    self.reset()
                elif self._buffer:
                    packet = bytes(self._buffer)
                    self._buffer.clear()
                    try:
                        frame = decode_packet(packet)
                    except ProtocolError as exc:
                        self._error(exc)
                    else:
                        frames.append(frame)
                        self.frames_received += 1
                # Empty delimiters are harmless synchronization padding.
            elif not self._discard:
                if len(self._buffer) >= MAX_ENCODED_FRAME:
                    self._buffer.clear()
                    self._discard = True
                    self._error(FrameTooLong("discarding oversized packet"))
                else:
                    self._buffer.append(byte)
        return frames


HELLO_FORMAT = "<QIHH"
CATALOG_HEADER_FORMAT = "<HHHH"
CHANNEL_FORMAT = "<HBBbBH16s"
SAMPLE_HEADER_FORMAT = "<HH"
SAMPLE_FORMAT = "<HBBiI"
STATUS_FORMAT = "<BBHIIII"
MONITOR_FORMAT = "<HHiiiiiI"
COMMAND_FORMAT = "<IHH"
ACK_FORMAT = "<IHHHH"
FILE_ENTRY_FORMAT = "<IQ32s"
MAX_CATALOG_ENTRIES = 10
MAX_SAMPLE_RECORDS = 21
MAX_SUBSCRIPTION_CHANNELS = 64
MAX_ACK_DATA = MAX_PAYLOAD - struct.calcsize(ACK_FORMAT)
MAX_FILE_ENTRIES = 5
CAP_SD = 1
CAP_RACECHRONO = 2
CAP_RS485 = 4
CAP_USB = 8
CAP_CAN2 = 16
HEALTH_CAN_RX = 1
HEALTH_GNSS_FIX = 2
HEALTH_BLE_CONNECTED = 4
HEALTH_MONITOR_RESPONSIVE = 8
HEALTH_DISPLAY_POWER_FAULT = 16
MONITOR_CONNECTED = 1
MONITOR_CONFIGURED = 2
MONITOR_RESPONSIVE = 4
MONITOR_SESSION_ACTIVE = 8
QUALITY_ESTIMATED = 1
ENCODING_INT32 = 1
FLEX_FAULT_SIGNAL_LOST = 1
FLEX_FAULT_INVALID_SIGNAL = 2
FLEX_FAULT_DEVICE_REPORTED = 4


@dataclass(frozen=True)
class Hello:
    boot_id: int
    schema_id: int = SCHEMA_ID
    schema_revision: int = SCHEMA_REVISION
    capabilities: int = 0


def encode_hello(value):
    return _pack(HELLO_FORMAT, value.boot_id, value.schema_id,
                 value.schema_revision, value.capabilities)


def decode_hello(payload):
    return Hello(*_exact(HELLO_FORMAT, payload))


@dataclass(frozen=True)
class Channel:
    channel_id: int
    unit: Unit
    decimal_exponent: int
    name: str
    source: Source
    expected_period_ms: int = 0
    encoding: int = ENCODING_INT32


# IDs/units are stable; presence and actual expected cadence come from catalog.
CHANNELS = (
    Channel(1, Unit.RPM, 0, "rpm", Source.OEM_CAN),
    Channel(2, Unit.PASCAL, 0, "oil_pressure", Source.ADC),
    Channel(3, Unit.CELSIUS, -2, "oil_temp", Source.OEM_CAN),
    Channel(4, Unit.CELSIUS, -2, "coolant_temp", Source.OEM_CAN),
    Channel(5, Unit.PERCENT, -2, "throttle", Source.OEM_CAN),
    Channel(6, Unit.PASCAL, 0, "brake_pressure", Source.OEM_CAN),
    Channel(7, Unit.DEGREE, -2, "steering", Source.OEM_CAN),
    Channel(8, Unit.METRE_PER_SECOND, -3, "vehicle_speed", Source.OEM_CAN),
    Channel(9, Unit.METRE_PER_SECOND, -3, "gps_speed", Source.GNSS),
    Channel(10, Unit.PERCENT, -2, "ethanol", Source.FLEX),
    Channel(11, Unit.VOLT, -3, "supply_voltage", Source.SYSTEM),
    Channel(12, Unit.DEGREE, -7, "latitude", Source.GNSS),
    Channel(13, Unit.DEGREE, -7, "longitude", Source.GNSS),
    Channel(14, Unit.METRE, -3, "altitude", Source.GNSS),
    Channel(15, Unit.DIMENSIONLESS, -2, "hdop", Source.GNSS),
    Channel(16, Unit.COUNT, 0, "satellites", Source.GNSS),
    Channel(17, Unit.VOLT, -3, "oil_sensor_v", Source.ADC),
    # IMU native sensor axes: scaled output, not vehicle-frame fusion.
    Channel(18, Unit.METRE_PER_SECOND_SQUARED, -3, "accel_x", Source.IMU),
    Channel(19, Unit.METRE_PER_SECOND_SQUARED, -3, "accel_y", Source.IMU),
    Channel(20, Unit.METRE_PER_SECOND_SQUARED, -3, "accel_z", Source.IMU),
    Channel(21, Unit.RADIAN_PER_SECOND, -6, "gyro_x", Source.IMU),
    Channel(22, Unit.RADIAN_PER_SECOND, -6, "gyro_y", Source.IMU),
    Channel(23, Unit.RADIAN_PER_SECOND, -6, "gyro_z", Source.IMU),
    Channel(24, Unit.VOLT, -3, "aux1_v", Source.ADC),
    Channel(25, Unit.VOLT, -3, "aux2_v", Source.ADC),
    Channel(26, Unit.VOLT, -3, "aux3_v", Source.ADC),
    Channel(27, Unit.VOLT, -3, "sensor_exc_v", Source.ADC),
    Channel(28, Unit.CELSIUS, -2, "fuel_temp", Source.FLEX),
    Channel(29, Unit.BITMASK, 0, "ethanol_faults", Source.FLEX),
    Channel(30, Unit.COUNT, 0, "gnss_fix_qual", Source.GNSS),
    Channel(31, Unit.SECOND, 0, "uptime", Source.SYSTEM),
    # Optional known CAN field, before any unverified pressure conversion.
    Channel(32, Unit.COUNT, 0, "brake_raw", Source.OEM_CAN),
)


def _encode_name(name, width):
    try:
        raw = name.encode("ascii")
    except (AttributeError, UnicodeEncodeError) as exc:
        raise PayloadError("name must be ASCII") from exc
    _check(0 < len(raw) < width and all(32 <= b <= 126 for b in raw),
           "name must be printable ASCII and leave a null terminator")
    return raw.ljust(width, b"\x00")


def _decode_name(raw):
    name, sep, padding = raw.partition(b"\x00")
    _check(bool(sep) and not any(padding), "invalid name padding")
    _check(name and all(32 <= b <= 126 for b in name), "invalid ASCII name")
    return name.decode("ascii")


@dataclass(frozen=True)
class CatalogPage:
    schema_revision: int
    total_entries: int
    start_index: int
    channels: tuple


def encode_catalog(page):
    _check(len(page.channels) <= MAX_CATALOG_ENTRIES, "too many catalog entries")
    _check(0 <= page.start_index <= page.total_entries <= 65535,
           "invalid catalog page range")
    _check(page.start_index + len(page.channels) <= page.total_entries,
           "catalog page exceeds total")
    result = _pack(CATALOG_HEADER_FORMAT, page.schema_revision, page.total_entries,
                   page.start_index, len(page.channels))
    ids = set()
    for item in page.channels:
        _check(item.channel_id > 0 and item.channel_id not in ids, "invalid channel ID")
        _check(item.encoding == ENCODING_INT32, "unsupported value encoding")
        _check(-9 <= item.decimal_exponent <= 9, "invalid decimal exponent")
        ids.add(item.channel_id)
        result += _pack(CHANNEL_FORMAT, item.channel_id, item.encoding,
                        _enum(Unit, item.unit), item.decimal_exponent,
                        _enum(Source, item.source), item.expected_period_ms,
                        _encode_name(item.name, 16))
    return result


def decode_catalog(payload):
    _check(len(payload) >= 8, "truncated catalog")
    revision, total, start, count = struct.unpack_from(CATALOG_HEADER_FORMAT, payload)
    _check(count <= MAX_CATALOG_ENTRIES and len(payload) == 8 + count * 24,
           "wrong catalog count/length")
    entries = []
    for offset in range(8, len(payload), 24):
        cid, enc, unit, exponent, source, period, name = struct.unpack_from(
            CHANNEL_FORMAT, payload, offset)
        entries.append(Channel(cid, _enum(Unit, unit), exponent, _decode_name(name),
                               _enum(Source, source), period, enc))
    page = CatalogPage(revision, total, start, tuple(entries))
    encode_catalog(page)  # shared semantic validation
    return page


@dataclass(frozen=True)
class Sample:
    channel_id: int
    value: int
    age_us: int
    validity: Validity = Validity.VALID
    quality: int = 0


def encode_samples(samples, frame_mono_us=None):
    samples = tuple(samples)
    _check(len(samples) <= MAX_SAMPLE_RECORDS, "too many sample records")
    result = _pack(SAMPLE_HEADER_FORMAT, len(samples), 0)
    ids = set()
    for item in samples:
        state = _enum(Validity, item.validity)
        _check(item.channel_id > 0 and item.channel_id not in ids,
               "zero or duplicate channel ID")
        ids.add(item.channel_id)
        _check(item.quality >= 0 and not item.quality & ~QUALITY_ESTIMATED,
               "unknown sample quality")
        _check(0 <= item.age_us <= AGE_UNKNOWN, "invalid acquisition age")
        _check(state != Validity.VALID or item.age_us != AGE_UNKNOWN,
               "valid sample needs a known acquisition age")
        if frame_mono_us is not None and item.age_us != AGE_UNKNOWN:
            _check(item.age_us <= frame_mono_us, "sample predates logger boot")
        result += _pack(SAMPLE_FORMAT, item.channel_id, state, item.quality,
                        item.value, item.age_us)
    return result


def decode_samples(payload, frame_mono_us=None):
    _check(len(payload) >= 4, "truncated sample batch")
    count, reserved = struct.unpack_from(SAMPLE_HEADER_FORMAT, payload)
    _check(reserved == 0 and count <= MAX_SAMPLE_RECORDS,
           "invalid sample header")
    _check(len(payload) == 4 + count * 12, "wrong sample count/length")
    result = []
    for offset in range(4, len(payload), 12):
        cid, state, quality, value, age = struct.unpack_from(SAMPLE_FORMAT, payload, offset)
        result.append(Sample(cid, value, age, _enum(Validity, state), quality))
    encode_samples(result, frame_mono_us)
    return tuple(result)


@dataclass(frozen=True)
class Status:
    logging_state: LoggingState
    sd_state: SdState
    health_flags: int = 0
    can_rx_dropped: int = 0
    sd_samples_dropped: int = 0
    stream_frames_dropped: int = 0
    sd_free_kib: int = 0


def encode_status(value):
    _check(0 <= value.health_flags <= 0x1F, "unknown health flags")
    return _pack(STATUS_FORMAT, _enum(LoggingState, value.logging_state),
                 _enum(SdState, value.sd_state), value.health_flags,
                 value.can_rx_dropped, value.sd_samples_dropped,
                 value.stream_frames_dropped, value.sd_free_kib)


def decode_status(payload):
    fields = _exact(STATUS_FORMAT, payload)
    result = Status(_enum(LoggingState, fields[0]), _enum(SdState, fields[1]), *fields[2:])
    encode_status(result)
    return result


@dataclass(frozen=True)
class MonitorLap:
    monitor_flags: int
    valid_mask: int
    lap_number: int = 0
    current_ms: int = 0
    delta_ms: int = 0
    previous_ms: int = 0
    best_ms: int = 0
    refresh_age_us: int = AGE_UNKNOWN


def encode_monitor(value):
    _check(0 <= value.monitor_flags <= 0x0F, "unknown Monitor flags")
    _check(0 <= value.valid_mask <= 0x1F, "unknown lap validity bits")
    values = (value.lap_number, value.current_ms, value.delta_ms,
              value.previous_ms, value.best_ms)
    for index in (0, 1, 3, 4):
        _check(not value.valid_mask & (1 << index) or values[index] >= 0,
               "negative lap number/time")
    return _pack(MONITOR_FORMAT, value.monitor_flags, value.valid_mask,
                 *values, value.refresh_age_us)


def decode_monitor(payload):
    result = MonitorLap(*_exact(MONITOR_FORMAT, payload))
    encode_monitor(result)
    return result


@dataclass(frozen=True)
class Command:
    request_id: int
    opcode: int
    body: bytes = b""


def validate_command(command, logging_state=None, sender=None):
    """Validate the closed v1 command set and optional receiver-side context.

    Device firmware must call equivalent checks atomically at execution time.
    'sender' is 'logger' or 'client'; only the logger may issue a POLL.
    Unknown commands never map to bus transmission or arbitrary writes.
    """
    op = _enum(Opcode, command.opcode)
    body = bytes(command.body)
    _check(len(body) <= MAX_PAYLOAD - 8, "command body too long")
    if op == Opcode.GET_STATUS:
        _check(not body, "GET_STATUS has no body")
    elif op == Opcode.SUBSCRIBE:
        _check(len(body) >= 4, "truncated subscription")
        period, count = struct.unpack_from("<HH", body)
        _check(count <= MAX_SUBSCRIPTION_CHANNELS and len(body) == 4 + count * 2,
               "wrong subscription count")
        ids = struct.unpack_from("<" + "H" * count, body, 4)
        _check(len(set(ids)) == count and all(ids), "duplicate or zero subscription ID")
        _check((period == 0 and count == 0) or (20 <= period <= 5000 and count > 0),
               "subscription period must be 20..5000 ms, or empty to stop")
    elif op == Opcode.GET_CATALOG:
        start, count = _exact("<HH", body)
        _check(1 <= count <= MAX_CATALOG_ENTRIES, "invalid catalog page size")
    elif op == Opcode.LIST_FILES:
        cursor, count = _exact("<HH", body)
        _check(1 <= count <= MAX_FILE_ENTRIES, "invalid file page size")
    elif op == Opcode.READ_FILE:
        file_id, offset, length = _exact("<IQH", body)
        _check(1 <= length <= MAX_ACK_DATA, "invalid file read length")
    elif op == Opcode.MARK_EVENT:
        _check(2 <= len(body) <= 66, "marker text exceeds 64 bytes")
        _check(struct.unpack_from("<H", body)[0] == 1, "unknown marker kind")
        try:
            text = body[2:].decode("utf-8")
        except UnicodeDecodeError as exc:
            raise PayloadError("marker must be UTF-8") from exc
        _check(all(ch.isprintable() for ch in text), "marker contains control characters")
    elif op == Opcode.SET_CONFIG:
        key, reserved, value = _exact("<HHi", body)
        key = _enum(ConfigKey, key)
        _check(reserved == 0, "reserved config field must be zero")
        maximum = 100 if key == ConfigKey.DISPLAY_BRIGHTNESS_PERCENT else 15
        _check(0 <= value <= maximum, "configuration value out of range")
    elif op == Opcode.POLL:
        window_us, reply_bytes, reserved = _exact("<IHH", body)
        _check(reserved == 0 and 40 <= reply_bytes <= MAX_WIRE_FRAME,
               "invalid reply byte limit")
        required_us = 2 * RS485_GUARD_US + reply_bytes * 40  # 10 bits / 250 kbaud
        _check(required_us <= window_us <= 20000, "reply does not fit window")
    if sender is not None:
        _check(sender in ("logger", "client"), "invalid sender role")
        if (op == Opcode.POLL) != (sender == "logger"):
            raise CommandPolicyError("command is not allowed from this sender")
    if logging_state is not None:
        state = _enum(LoggingState, logging_state)
        if op in (Opcode.READ_FILE, Opcode.LIST_FILES) and state != LoggingState.STOPPED:
            raise CommandPolicyError("file access requires STOPPED mode")
        if op == Opcode.MARK_EVENT and state != LoggingState.RECORDING:
            raise CommandPolicyError("markers require RECORDING mode")
    return op


def encode_command(command):
    validate_command(command)
    return _pack(COMMAND_FORMAT, command.request_id, command.opcode,
                 len(command.body)) + bytes(command.body)


def decode_command(payload):
    _check(len(payload) >= 8, "truncated command")
    request_id, op, length = struct.unpack_from(COMMAND_FORMAT, payload)
    _check(len(payload) == 8 + length, "wrong command body length")
    result = Command(request_id, op, payload[8:])
    validate_command(result)
    return result


@dataclass(frozen=True)
class Ack:
    request_id: int
    opcode: int
    status: AckCode
    data: bytes = b""


def encode_ack(ack):
    _check(len(ack.data) <= MAX_ACK_DATA, "ACK data too long")
    _enum(AckCode, ack.status)
    return _pack(ACK_FORMAT, ack.request_id, ack.opcode, ack.status,
                 len(ack.data), 0) + bytes(ack.data)


def decode_ack(payload):
    _check(len(payload) >= 12, "truncated ACK")
    request_id, op, status, length, reserved = struct.unpack_from(ACK_FORMAT, payload)
    _check(reserved == 0 and len(payload) == 12 + length, "wrong ACK length/reserved")
    result = Ack(request_id, op, _enum(AckCode, status), payload[12:])
    encode_ack(result)
    return result


@dataclass(frozen=True)
class FileEntry:
    file_id: int
    size_bytes: int
    name: str


def encode_file_list(next_cursor, entries):
    entries = tuple(entries)
    _check(len(entries) <= MAX_FILE_ENTRIES, "too many file entries")
    result = _pack("<HH", next_cursor, len(entries))
    for item in entries:
        result += _pack(FILE_ENTRY_FORMAT, item.file_id, item.size_bytes,
                        _encode_name(item.name, 32))
    return result


def decode_file_list(data):
    _check(len(data) >= 4, "truncated file list")
    cursor, count = struct.unpack_from("<HH", data)
    _check(count <= MAX_FILE_ENTRIES and len(data) == 4 + count * 44,
           "wrong file list count")
    entries = []
    for offset in range(4, len(data), 44):
        file_id, size, name = struct.unpack_from(FILE_ENTRY_FORMAT, data, offset)
        entries.append(FileEntry(file_id, size, _decode_name(name)))
    return cursor, tuple(entries)


def decode_payload(frame):
    """Typed payload decoder. Call after transport validation, catch ProtocolError."""
    handlers = {
        MessageType.HELLO: decode_hello,
        MessageType.CHANNEL_CATALOG: decode_catalog,
        MessageType.STATUS: decode_status,
        MessageType.MONITOR_LAP: decode_monitor,
        MessageType.COMMAND: decode_command,
        MessageType.ACK: decode_ack,
    }
    if frame.message_type == MessageType.SAMPLE_BATCH:
        return decode_samples(frame.payload, frame.mono_us)
    if frame.message_type==MessageType.STORAGE:
        values=_exact("<4B7I",frame.payload)
        _check(values[0]==1 and values[1]<8,"invalid storage revision or state")
        return dict(zip("version state media errno sync_age_ms dropped retries free_KiB free_age_ms restart_count progress_age_ms".split(),values))
    if frame.message_type in (MessageType.FILE_REQUEST,MessageType.FILE_REPLY):
        return frame.payload.hex()
    return handlers[frame.message_type](frame.payload)

class StorageHeartbeat:
    """One instance per BLE connection. Time arguments are monotonic seconds."""
    def __init__(self):
        self.seq=None
        self.chunks={}
        self.started=self.received=self.observed=None
        self.snapshot=None

    def _clock(self,now):
        # A regressing clock cannot renew a partial or completed heartbeat.
        # Preserve the high-water mark and reject the affected sequence.
        if (type(now) not in (float,int) or not math.isfinite(now) or now<0 or
                (self.observed is not None and now<self.observed)):
            self.snapshot=None
            self.chunks={}
            self.blocked=self.seq
            return False
        self.observed=now
        return True

    def accept(self,pid,payload,now):
        if not self._clock(now) or not 0x778<=pid<=0x77c or len(payload)!=8:
            return
        seq=payload[0]
        if self.started is not None and now-self.started>=2:
            self.seq=None
        if self.seq is None or 0<((seq-self.seq)&255)<128:
            self.seq=seq
            self.blocked=None
            self.chunks={}
            self.started=now
            self.snapshot=None
        if seq!=self.seq or self.blocked==seq or pid in self.chunks or now-self.started>.8:
            return
        self.chunks[pid]=payload[1:]
        if len(self.chunks)==5:
            p=b''.join(self.chunks[k] for k in sorted(self.chunks))
            _check(p[32:]==bytes(3),"bad status padding")
            self.snapshot=decode_payload(Frame(MessageType.STORAGE,seq,0,p[:32]))
            self.received=now

    def latest(self,now):
        # All five fragments describe the same sample. Age starts with
        # the first fragment, including time spent awaiting the other four.
        if not self._clock(now) or self.snapshot is None or not 0<=now-self.started<2:
            return None
        out=self.snapshot.copy()
        for name in ('sync_age_ms','free_age_ms','progress_age_ms'):
            out[name]=min(0xffffffff,out[name]+math.ceil(1000*(now-self.started)))
        if out['state']==2 and (out['sync_age_ms']>2500 or out['progress_age_ms']>1200 or
                                out['free_age_ms']>=65000 or out['media']!=1):
            out['state']=4
        return out
