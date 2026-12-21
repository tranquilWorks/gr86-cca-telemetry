#!/usr/bin/env python3
"""Run with python3 test_protocol.py. No packages or hardware required."""
import json
from pathlib import Path
import random
import shutil
import struct
import subprocess
import tempfile
import unittest
import zlib

import rev1_codec as r

HERE = Path(__file__).resolve().parent
GOLDEN = json.loads((HERE / "golden_vectors.json").read_text(encoding="utf-8"))


def hello_frame():
    return r.Frame(r.MessageType.HELLO, 1, 1000000,
                   r.encode_hello(r.Hello(0x0102030405060708, capabilities=15)))


def raw_wire(header, payload=b""):
    raw = header + payload
    return r.cobs_encode(raw + struct.pack("<I", zlib.crc32(raw) & 0xFFFFFFFF)) + b"\x00"


class TransportTests(unittest.TestCase):
    def test_sizes_and_crc_check_value(self):
        self.assertEqual(r.HEADER.size, 20)
        self.assertEqual(r.MAX_RAW_FRAME, 280)
        self.assertEqual(r.MAX_WIRE_FRAME, 283)
        self.assertEqual(zlib.crc32(b"123456789"), 0xCBF43926)

    def test_known_cobs_vectors(self):
        for raw, encoded in ((b"", b"\x01"), (b"\x00", b"\x01\x01"),
                             (b"\x11\x22\x00\x33", b"\x03\x11\x22\x02\x33")):
            self.assertEqual(r.cobs_encode(raw), encoded)
            self.assertEqual(r.cobs_decode(encoded), raw)

    def test_golden_vectors(self):
        first = hello_frame()
        second = r.Frame(r.MessageType.SAMPLE_BATCH, 2, 1000000,
                         r.encode_samples((r.Sample(1, 4200, 5000),
                                           r.Sample(2, 345000, 10000)), 1000000))
        for frame, vector in zip((first, second), GOLDEN["vectors"]):
            with self.subTest(vector=vector["name"]):
                wire = bytes.fromhex(vector["wire_hex"])
                self.assertEqual(r.encode_frame(frame), wire)
                self.assertEqual(r.decode_frame(wire), frame)
                self.assertEqual(r.cobs_decode(wire[:-1]).hex(), vector["raw_hex"])
                r.decode_payload(frame)

    def test_fragmented_at_every_boundary(self):
        wire = r.encode_frame(hello_frame())
        for split in range(len(wire) + 1):
            decoder = r.StreamDecoder()
            frames = decoder.feed(wire[:split]) + decoder.feed(wire[split:])
            self.assertEqual(frames, [hello_frame()])
            self.assertFalse(decoder.errors)

    def test_one_byte_chunks_and_concatenation(self):
        decoder, frames = r.StreamDecoder(), []
        wire = b"\x00\x00" + r.encode_frame(hello_frame()) * 3 + b"\x00"
        for byte in wire:
            frames.extend(decoder.feed(bytes([byte])))
        self.assertEqual(frames, [hello_frame()] * 3)
        self.assertEqual(decoder.frames_received, 3)

    def test_crc_error_and_resynchronization(self):
        raw = bytearray(r.cobs_decode(r.encode_frame(hello_frame())[:-1]))
        raw[20] ^= 0x20  # payload error, preserve the old CRC
        bad = r.cobs_encode(raw) + b"\x00"
        with self.assertRaises(r.ChecksumError):
            r.decode_frame(bad)
        decoder = r.StreamDecoder()
        self.assertEqual(decoder.feed(bad + r.encode_frame(hello_frame())), [hello_frame()])
        self.assertEqual(decoder.errors["ChecksumError"], 1)

    def test_oversized_stream_is_bounded_and_recovers(self):
        decoder = r.StreamDecoder()
        decoder.feed(b"\x01" * 10000)
        self.assertLessEqual(decoder.buffered_bytes, r.MAX_ENCODED_FRAME)
        self.assertEqual(decoder.errors["FrameTooLong"], 1)
        self.assertEqual(decoder.feed(b"\x00" + r.encode_frame(hello_frame())), [hello_frame()])

    def test_payload_cap_in_encode_and_declared_length(self):
        with self.assertRaises(r.FrameTooLong):
            r.encode_frame(r.Frame(r.MessageType.STATUS, 0, 0, b"x" * 257))
        header = r.HEADER.pack(r.MAGIC, 1, r.MessageType.STATUS, 257, 0, 0, 0)
        with self.assertRaises(r.FrameTooLong):
            r.decode_frame(raw_wire(header))

    def test_maximum_payload_and_sequence_timestamp_bounds(self):
        frame = r.Frame(r.MessageType.STATUS, 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF,
                        bytes(range(256)), r.FLAG_RESPONSE)
        wire = r.encode_frame(frame)
        self.assertLessEqual(len(wire), 283)
        self.assertEqual(r.decode_frame(wire), frame)
        for sequence, timestamp in ((-1, 0), (1 << 32, 0), (0, -1), (0, 1 << 64)):
            with self.assertRaises(r.PayloadError):
                r.encode_frame(r.Frame(r.MessageType.STATUS, sequence, timestamp))

    def test_malformed_header_fields(self):
        for magic, version, msg, length, flags in (
                (0, 1, 1, 0, 0), (r.MAGIC, 2, 1, 0, 0),
                (r.MAGIC, 1, 0xEE, 0, 0), (r.MAGIC, 1, 1, 1, 0),
                (r.MAGIC, 1, 1, 0, 0x8000)):
            with self.subTest(fields=(magic, version, msg, length, flags)):
                with self.assertRaises(r.ProtocolError):
                    r.decode_frame(raw_wire(r.HEADER.pack(magic, version, msg, length,
                                                         flags, 0, 0)))

    def test_bad_cobs_and_missing_delimiter(self):
        for encoded in (b"", b"\x00", b"\x03\x01", b"\x01\x00"):
            with self.assertRaises(r.CobsError):
                r.cobs_decode(encoded)
        with self.assertRaises(r.ProtocolError):
            r.decode_frame(r.encode_frame(hello_frame())[:-1])

    def test_reset_discards_partial_frame(self):
        decoder = r.StreamDecoder()
        decoder.feed(b"\x05\x53\x86")
        decoder.reset()
        self.assertEqual(decoder.feed(r.encode_frame(hello_frame())), [hello_frame()])

    def test_deterministic_payload_boundary_roundtrips(self):
        rng = random.Random(8653)
        for length in (0, 1, 2, 20, 253, 254, 255, 256):
            for payload in (b"\x00" * length, b"\xFF" * length,
                            bytes(rng.randrange(256) for _ in range(length))):
                frame = r.Frame(r.MessageType.STATUS, length, 123456789, payload)
                self.assertEqual(r.decode_frame(r.encode_frame(frame)), frame)


class PayloadTests(unittest.TestCase):
    def test_catalog_pages_and_units(self):
        for start in range(0, len(r.CHANNELS), r.MAX_CATALOG_ENTRIES):
            page = r.CatalogPage(1, len(r.CHANNELS), start, r.CHANNELS[start:start + 10])
            self.assertEqual(r.decode_catalog(r.encode_catalog(page)), page)
        self.assertEqual(r.CHANNELS[1].unit, r.Unit.PASCAL)
        self.assertEqual(r.CHANNELS[11].decimal_exponent, -7)

    def test_original_channel_contract_is_unchanged(self):
        # Frozen metadata for IDs 1-17: ID, unit, exponent, name, source.
        expected = (
            (1, 1, 0, "rpm", 1), (2, 2, 0, "oil_pressure", 2),
            (3, 3, -2, "oil_temp", 1), (4, 3, -2, "coolant_temp", 1),
            (5, 4, -2, "throttle", 1), (6, 2, 0, "brake_pressure", 1),
            (7, 5, -2, "steering", 1), (8, 6, -3, "vehicle_speed", 1),
            (9, 6, -3, "gps_speed", 3), (10, 4, -2, "ethanol", 4),
            (11, 7, -3, "supply_voltage", 5), (12, 5, -7, "latitude", 3),
            (13, 5, -7, "longitude", 3), (14, 8, -3, "altitude", 3),
            (15, 9, -2, "hdop", 3), (16, 10, 0, "satellites", 3),
            (17, 7, -3, "oil_sensor_v", 2),
        )
        self.assertEqual(tuple((c.channel_id, c.unit, c.decimal_exponent,
                                c.name, c.source) for c in r.CHANNELS[:17]), expected)

    def test_expanded_channels_and_diagnostic_validity(self):
        channels = {c.channel_id: c for c in r.CHANNELS}
        self.assertEqual(tuple(channels), tuple(range(1, 33)))
        self.assertEqual(channels[18].unit, r.Unit.METRE_PER_SECOND_SQUARED)
        self.assertEqual(channels[21].unit, r.Unit.RADIAN_PER_SECOND)
        self.assertEqual(channels[23].source, r.Source.IMU)
        self.assertEqual(channels[29].unit, r.Unit.BITMASK)
        self.assertEqual(channels[32].unit, r.Unit.COUNT)
        samples = (
            r.Sample(6, 0, r.AGE_UNKNOWN, r.Validity.CONFIG_ERROR),
            r.Sample(18, 9810, 20), r.Sample(21, -125000, 20),
            r.Sample(27, 4988, 30),
            r.Sample(29, r.FLEX_FAULT_SIGNAL_LOST | r.FLEX_FAULT_INVALID_SIGNAL, 10),
            r.Sample(30, 0, 40), r.Sample(32, 1234, 10),
        )
        decoded = r.decode_samples(r.encode_samples(samples, 1000), 1000)
        self.assertEqual(decoded, samples)
        self.assertEqual(decoded[0].validity, r.Validity.CONFIG_ERROR)
        self.assertEqual(decoded[5].validity, r.Validity.VALID)  # valid no-fix diagnostic
        self.assertAlmostEqual(decoded[1].value * 10 ** channels[18].decimal_exponent, 9.810)
        self.assertEqual(decoded[2].value * 10 ** channels[21].decimal_exponent, -0.125)

    def test_catalog_invalid_count_name_and_encoding(self):
        with self.assertRaises(r.PayloadError):
            r.encode_catalog(r.CatalogPage(1, len(r.CHANNELS), 0, r.CHANNELS[:11]))
        bad = r.Channel(1, r.Unit.RPM, 0, "too_long_for_name", r.Source.OEM_CAN)
        with self.assertRaises(r.PayloadError):
            r.encode_catalog(r.CatalogPage(1, 1, 0, (bad,)))
        raw = bytearray(r.encode_catalog(r.CatalogPage(1, 1, 0, r.CHANNELS[:1])))
        raw[10] = 99
        with self.assertRaises(r.PayloadError):
            r.decode_catalog(raw)

    def test_sample_states_and_signed_extremes(self):
        samples = (r.Sample(1, -(1 << 31), 1), r.Sample(2, (1 << 31) - 1, 100),
                   r.Sample(3, 0, r.AGE_UNKNOWN, r.Validity.UNAVAILABLE),
                   r.Sample(4, 1000, 999, r.Validity.STALE, r.QUALITY_ESTIMATED))
        self.assertEqual(r.decode_samples(r.encode_samples(samples, 1000), 1000), samples)

    def test_samples_reject_stale_disguised_as_fresh_and_duplicates(self):
        for samples, timestamp in (((r.Sample(1, 2, r.AGE_UNKNOWN),), 100),
                                   ((r.Sample(1, 2, 101),), 100),
                                   ((r.Sample(1, 2, 1), r.Sample(1, 3, 1)), 100)):
            with self.assertRaises(r.PayloadError):
                r.encode_samples(samples, timestamp)

    def test_sample_batch_exact_cap(self):
        samples = tuple(r.Sample(i + 1, i, 0) for i in range(21))
        self.assertEqual(len(r.encode_samples(samples)), 256)
        with self.assertRaises(r.PayloadError):
            r.encode_samples(samples + (r.Sample(22, 0, 0),))

    def test_status_monitor_and_ack_roundtrips(self):
        status = r.Status(r.LoggingState.RECORDING, r.SdState.READY, 15, 3, 4, 5, 123456)
        self.assertEqual(r.decode_status(r.encode_status(status)), status)
        lap = r.MonitorLap(7, 31, 4, 33333, -1250, 92000, 91000, 1234)
        self.assertEqual(r.decode_monitor(r.encode_monitor(lap)), lap)
        ack = r.Ack(5, r.Opcode.READ_FILE, r.AckCode.OK, b"\x00\xFFabc")
        self.assertEqual(r.decode_ack(r.encode_ack(ack)), ack)
        self.assertEqual(len(r.encode_ack(r.Ack(1, 4, r.AckCode.OK, bytes(244)))), 256)
        with self.assertRaises(r.PayloadError):
            r.encode_ack(r.Ack(1, 4, r.AckCode.OK, bytes(245)))

    def test_file_listing_roundtrip(self):
        entries = (r.FileEntry(1, 2 ** 35, "session_001.bin"),)
        data = r.encode_file_list(0xFFFF, entries)
        self.assertEqual(r.decode_file_list(data), (0xFFFF, entries))

    def test_typed_decoding_rejects_length_errors(self):
        for decode, good in ((r.decode_hello, r.encode_hello(r.Hello(1))),
                             (r.decode_status, r.encode_status(r.Status(0, 1))),
                             (r.decode_monitor, r.encode_monitor(r.MonitorLap(0, 0))),
                             (r.decode_samples, r.encode_samples((r.Sample(1, 1, 0),)))):
            with self.assertRaises(r.PayloadError):
                decode(good[:-1])


class CommandTests(unittest.TestCase):
    def test_subscription_spans_batches_but_remains_bounded(self):
        for count in (21, len(r.CHANNELS), 64):
            ids = tuple(range(1, count + 1))
            body = struct.pack("<HH" + "H" * count, 100, count, *ids)
            command = r.Command(1, r.Opcode.SUBSCRIBE, body)
            self.assertEqual(r.decode_command(r.encode_command(command)), command)
            self.assertLessEqual(len(r.encode_command(command)), r.MAX_PAYLOAD)
        too_many = struct.pack("<HH" + "H" * 65, 100, 65, *range(1, 66))
        with self.assertRaises(r.PayloadError):
            r.encode_command(r.Command(1, r.Opcode.SUBSCRIBE, too_many))
        # A subscription change does not enlarge a sample payload.
        samples = tuple(r.Sample(c.channel_id, 0, 0) for c in r.CHANNELS)
        with self.assertRaises(r.PayloadError):
            r.encode_samples(samples)
        batches = (samples[:21], samples[21:])
        decoded = tuple(sample for batch in batches
                        for sample in r.decode_samples(r.encode_samples(batch)))
        self.assertEqual(decoded, samples)

    def test_all_commands_roundtrip(self):
        commands = (
            r.Command(1, r.Opcode.GET_STATUS),
            r.Command(2, r.Opcode.SUBSCRIBE, struct.pack("<HHHH", 20, 2, 1, 2)),
            r.Command(3, r.Opcode.GET_CATALOG, struct.pack("<HH", 0, 10)),
            r.Command(4, r.Opcode.READ_FILE, struct.pack("<IQH", 4, 12345, 244)),
            r.Command(5, r.Opcode.LIST_FILES, struct.pack("<HH", 0, 5)),
            r.Command(6, r.Opcode.MARK_EVENT, struct.pack("<H", 1) + b"apex"),
            r.Command(7, r.Opcode.SET_CONFIG, struct.pack("<HHi", 1, 0, 50)),
            r.Command(8, r.Opcode.POLL, struct.pack("<IHH", 6000, 128, 0)),
        )
        for command in commands:
            self.assertEqual(r.decode_command(r.encode_command(command)), command)

    def test_stopped_file_access_policy(self):
        for op, body in ((r.Opcode.READ_FILE, struct.pack("<IQH", 1, 0, 20)),
                         (r.Opcode.LIST_FILES, struct.pack("<HH", 0, 5))):
            cmd = r.Command(1, op, body)
            r.validate_command(cmd, r.LoggingState.STOPPED, "client")
            for state in (r.LoggingState.RECORDING, r.LoggingState.ERROR):
                with self.assertRaises(r.CommandPolicyError):
                    r.validate_command(cmd, state, "client")

    def test_no_unrecognized_commands_or_arbitrary_config(self):
        for cmd in (r.Command(1, 0xFE, b"CAN TX"),
                    r.Command(1, r.Opcode.SET_CONFIG, struct.pack("<HHi", 999, 0, 1)),
                    r.Command(1, r.Opcode.SET_CONFIG, struct.pack("<HHi", 1, 0, 101)),
                    r.Command(1, r.Opcode.SUBSCRIBE, struct.pack("<HHH", 1, 1, 2))):
            with self.assertRaises(r.PayloadError):
                r.encode_command(cmd)

    def test_poll_requires_logger_and_sufficient_wire_time(self):
        cmd = r.Command(1, r.Opcode.POLL, struct.pack("<IHH", 6000, 128, 0))
        r.validate_command(cmd, sender="logger")
        with self.assertRaises(r.CommandPolicyError):
            r.validate_command(cmd, sender="client")
        with self.assertRaises(r.PayloadError):
            r.encode_command(r.Command(1, r.Opcode.POLL, struct.pack("<IHH", 2000, 128, 0)))

    def test_marker_state_and_text_validation(self):
        cmd = r.Command(1, r.Opcode.MARK_EVENT, b"\x01\x00" + "turn ①".encode("utf-8"))
        r.validate_command(cmd, r.LoggingState.RECORDING, "client")
        with self.assertRaises(r.CommandPolicyError):
            r.validate_command(cmd, r.LoggingState.STOPPED, "client")
        for text in (b"\xFF", b"line\nfeed", b"nul\x00byte"):
            with self.assertRaises(r.PayloadError):
                r.encode_command(r.Command(1, r.Opcode.MARK_EVENT, b"\x01\x00" + text))


class CHeaderTests(unittest.TestCase):
    def test_c11_layout_endianness_and_independent_crc(self):
        compiler = shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")
        if not compiler:
            self.skipTest("C compiler unavailable; Python tests still run")
        hello_raw = GOLDEN["vectors"][0]["raw_hex"]
        raw_array = ",".join("0x" + hello_raw[i:i + 2] for i in range(0, len(hello_raw), 2))
        enum_assertions = []
        for prefix, enum in (("REV1_UNIT_", r.Unit), ("REV1_SOURCE_", r.Source)):
            enum_assertions.extend("    assert({}{} == {});".format(prefix, item.name, item.value)
                                   for item in enum)
        enum_assertions.extend("    assert(REV1_CH_{} == {});".format(c.name.upper(), c.channel_id)
                               for c in r.CHANNELS)
        enum_assertions.append("    assert(REV1_MAX_SUBSCRIPTION_CHANNELS == {});".format(
            r.MAX_SUBSCRIPTION_CHANNELS))
        for name in ("FLEX_FAULT_SIGNAL_LOST", "FLEX_FAULT_INVALID_SIGNAL", "FLEX_FAULT_DEVICE_REPORTED"):
            enum_assertions.append("    assert(REV1_{} == {});".format(name, getattr(r, name)))
        code = r'''
#include "rev1_wire.h"
#include <assert.h>
int main(void) {
    const uint8_t raw[] = { RAW_ARRAY };
    const uint8_t check[] = "123456789";
    uint8_t bytes[8];
ENUM_ASSERTIONS
    assert(rev1_get_u16(raw) == REV1_MAGIC);
    assert(rev1_get_u32(raw + 8) == 1);
    assert(rev1_get_u64(raw + 12) == 1000000);
    assert(rev1_get_u64(raw + 20) == UINT64_C(0x0102030405060708));
    assert(rev1_crc32_ieee(check, 9) == UINT32_C(0xCBF43926));
    assert(rev1_crc32_ieee(raw, sizeof(raw) - 4) == rev1_get_u32(raw + sizeof(raw) - 4));
    rev1_put_i32(bytes, INT32_MIN); assert(rev1_get_i32(bytes) == INT32_MIN);
    rev1_put_i32(bytes, INT32_MAX); assert(rev1_get_i32(bytes) == INT32_MAX);
    rev1_put_i32(bytes, -1250); assert(rev1_get_i32(bytes) == -1250);
    rev1_put_u16(bytes, UINT16_C(0x8653)); assert(bytes[0] == 0x53 && bytes[1] == 0x86);
    rev1_put_u64(bytes, UINT64_C(0x0102030405060708));
    assert(bytes[0] == 8 && bytes[7] == 1);
    return 0;
}
'''.replace("RAW_ARRAY", raw_array).replace("ENUM_ASSERTIONS", "\n".join(enum_assertions))
        with tempfile.TemporaryDirectory(prefix="rev1_protocol_") as directory:
            source = Path(directory) / "check.c"
            binary = Path(directory) / "check"
            source.write_text(code, encoding="utf-8")
            result = subprocess.run([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror",
                                     "-pedantic", "-I", str(HERE.parent / "cca_telemetry/src/protocol"), str(source), "-o", str(binary)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            result = subprocess.run([str(binary)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
