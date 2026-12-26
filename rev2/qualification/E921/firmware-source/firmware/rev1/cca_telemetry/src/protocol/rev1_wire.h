#ifndef GR86_REV1_WIRE_H
#define GR86_REV1_WIRE_H

/* Rev1 protocol schema: little-endian fields, no pointers on the wire.
 * Packed structs document layout; do NOT cast arbitrary/unaligned RX bytes
 * to these structs or memcpy native structs as portable serialization.
 * Use the LE helpers below. COBS is applied to header + payload + LE CRC32,
 * then one 0x00 delimiter is appended. This is not device firmware.
 */
#include <stddef.h>
#include <stdint.h>
#include <limits.h>

#define REV1_MAGIC UINT16_C(0x8653)
#define REV1_VERSION 1u
#define REV1_SCHEMA_ID UINT32_C(0x00008601)
#define REV1_SCHEMA_REVISION 1u
#define REV1_HEADER_SIZE 20u
#define REV1_MAX_PAYLOAD 256u
#define REV1_CRC_SIZE 4u
#define REV1_MAX_RAW_FRAME 280u
#define REV1_MAX_ENCODED_FRAME 282u
#define REV1_MAX_WIRE_FRAME 283u
#define REV1_MAX_SAMPLES 21u
#define REV1_MAX_SUBSCRIPTION_CHANNELS 64u
#define REV1_MAX_CATALOG_ENTRIES 10u
#define REV1_MAX_ACK_DATA 244u
#define REV1_MAX_FILE_ENTRIES 5u
#define REV1_AGE_UNKNOWN UINT32_MAX
#define REV1_RS485_BAUD 250000u
#define REV1_RS485_GUARD_US 200u

enum rev1_message_type {
    REV1_HELLO = 1, REV1_CHANNEL_CATALOG = 2, REV1_SAMPLE_BATCH = 3,
    REV1_STATUS = 4, REV1_MONITOR_LAP = 5,
    REV1_COMMAND = 0x20, REV1_ACK = 0x21
};
enum rev1_frame_flags {
    REV1_FLAG_RESPONSE = 0x0001, REV1_FLAG_REQUEST_REPLY = 0x0002
};
enum rev1_unit {
    REV1_UNIT_RPM = 1, REV1_UNIT_PASCAL = 2, REV1_UNIT_CELSIUS = 3,
    REV1_UNIT_PERCENT = 4, REV1_UNIT_DEGREE = 5,
    REV1_UNIT_METRE_PER_SECOND = 6, REV1_UNIT_VOLT = 7,
    REV1_UNIT_METRE = 8, REV1_UNIT_DIMENSIONLESS = 9, REV1_UNIT_COUNT = 10,
    REV1_UNIT_METRE_PER_SECOND_SQUARED = 11, REV1_UNIT_RADIAN_PER_SECOND = 12,
    REV1_UNIT_SECOND = 13, REV1_UNIT_BITMASK = 14
};
enum rev1_source {
    REV1_SOURCE_OEM_CAN = 1, REV1_SOURCE_ADC = 2, REV1_SOURCE_GNSS = 3,
    REV1_SOURCE_FLEX = 4, REV1_SOURCE_SYSTEM = 5, REV1_SOURCE_IMU = 6
};
enum rev1_validity {
    REV1_UNAVAILABLE = 0, REV1_VALID = 1, REV1_STALE = 2,
    REV1_SENSOR_FAULT = 3, REV1_CONFIG_ERROR = 4
};
enum rev1_encoding { REV1_ENCODING_INT32 = 1 };
enum rev1_quality { REV1_QUALITY_ESTIMATED = 1 };
enum rev1_flex_fault {
    REV1_FLEX_FAULT_SIGNAL_LOST = 1, REV1_FLEX_FAULT_INVALID_SIGNAL = 2,
    REV1_FLEX_FAULT_DEVICE_REPORTED = 4
};
enum rev1_logging_state {
    REV1_LOG_STOPPED = 0, REV1_LOG_RECORDING = 1, REV1_LOG_ERROR = 2
};
enum rev1_sd_state {
    REV1_SD_ABSENT = 0, REV1_SD_READY = 1, REV1_SD_FULL = 2, REV1_SD_IO_ERROR = 3
};
enum rev1_capability {
    REV1_CAP_SD = 1, REV1_CAP_RACECHRONO = 2, REV1_CAP_RS485 = 4,
    REV1_CAP_USB = 8, REV1_CAP_CAN2 = 16
};
enum rev1_health {
    REV1_HEALTH_CAN_RX = 1, REV1_HEALTH_GNSS_FIX = 2,
    REV1_HEALTH_BLE_CONNECTED = 4, REV1_HEALTH_MONITOR_RESPONSIVE = 8,
    REV1_HEALTH_DISPLAY_POWER_FAULT = 16
};
enum rev1_monitor_flags {
    REV1_MONITOR_CONNECTED = 1, REV1_MONITOR_CONFIGURED = 2,
    REV1_MONITOR_RESPONSIVE = 4, REV1_MONITOR_SESSION_ACTIVE = 8
};
enum rev1_lap_valid_mask {
    REV1_LAP_NUMBER_VALID = 1, REV1_CURRENT_LAP_VALID = 2,
    REV1_DELTA_VALID = 4, REV1_PREVIOUS_LAP_VALID = 8, REV1_BEST_LAP_VALID = 16
};
enum rev1_channel_id {
    REV1_CH_RPM = 1, REV1_CH_OIL_PRESSURE = 2, REV1_CH_OIL_TEMP = 3,
    REV1_CH_COOLANT_TEMP = 4, REV1_CH_THROTTLE = 5,
    REV1_CH_BRAKE_PRESSURE = 6, REV1_CH_STEERING = 7,
    REV1_CH_VEHICLE_SPEED = 8, REV1_CH_GPS_SPEED = 9,
    REV1_CH_ETHANOL = 10, REV1_CH_SUPPLY_VOLTAGE = 11,
    REV1_CH_LATITUDE = 12, REV1_CH_LONGITUDE = 13, REV1_CH_ALTITUDE = 14,
    REV1_CH_HDOP = 15, REV1_CH_SATELLITES = 16, REV1_CH_OIL_SENSOR_V = 17,
    REV1_CH_ACCEL_X = 18, REV1_CH_ACCEL_Y = 19, REV1_CH_ACCEL_Z = 20,
    REV1_CH_GYRO_X = 21, REV1_CH_GYRO_Y = 22, REV1_CH_GYRO_Z = 23,
    REV1_CH_AUX1_V = 24, REV1_CH_AUX2_V = 25, REV1_CH_AUX3_V = 26,
    REV1_CH_SENSOR_EXC_V = 27, REV1_CH_FUEL_TEMP = 28,
    REV1_CH_ETHANOL_FAULTS = 29, REV1_CH_GNSS_FIX_QUAL = 30,
    REV1_CH_UPTIME = 31, REV1_CH_BRAKE_RAW = 32
};
enum rev1_opcode {
    REV1_GET_STATUS = 1, REV1_SUBSCRIBE = 2, REV1_GET_CATALOG = 3,
    REV1_READ_FILE = 4, REV1_LIST_FILES = 5,
    REV1_MARK_EVENT = 0x10, REV1_SET_CONFIG = 0x11, REV1_POLL = 0x7F
};
enum rev1_ack_code {
    REV1_ACK_OK = 0, REV1_ACK_BAD_REQUEST = 1, REV1_ACK_BAD_STATE = 2,
    REV1_ACK_NOT_FOUND = 3, REV1_ACK_UNSUPPORTED = 4, REV1_ACK_BUSY = 5,
    REV1_ACK_DENIED = 6, REV1_ACK_RANGE = 7, REV1_ACK_INTERNAL = 8
};
enum rev1_config_key {
    REV1_CFG_DISPLAY_BRIGHTNESS_PERCENT = 1, REV1_CFG_DISPLAY_PAGE = 2
};

#if defined(_MSC_VER)
#pragma pack(push, 1)
#define REV1_PACKED
#elif defined(__GNUC__) || defined(__clang__)
#define REV1_PACKED __attribute__((__packed__))
#else
#error "Supply a packed-struct definition for this compiler"
#endif

typedef struct REV1_PACKED {
    uint16_t magic;
    uint8_t version;
    uint8_t type;
    uint16_t payload_len;
    uint16_t flags;
    uint32_t sequence;
    uint64_t mono_us;
} rev1_header_t;

typedef struct REV1_PACKED {
    uint64_t boot_id;
    uint32_t schema_id;
    uint16_t schema_revision;
    uint16_t capabilities;
} rev1_hello_t;

typedef struct REV1_PACKED {
    uint16_t schema_revision;
    uint16_t total_entries;
    uint16_t start_index;
    uint16_t count;
    /* Followed by count rev1_channel_t records. */
} rev1_catalog_header_t;

typedef struct REV1_PACKED {
    uint16_t channel_id;
    uint8_t encoding;
    uint8_t unit;
    int8_t decimal_exponent;
    uint8_t source;
    uint16_t expected_period_ms; /* 0 means unspecified, not zero period. */
    char name[16];               /* Printable ASCII, NUL-terminated/padded. */
} rev1_channel_t;

typedef struct REV1_PACKED {
    uint16_t count;
    uint16_t reserved;           /* Zero. Followed by sample records. */
} rev1_sample_batch_header_t;

typedef struct REV1_PACKED {
    uint16_t channel_id;
    uint8_t validity;
    uint8_t quality;
    int32_t value;               /* Physical value = value * 10^exponent. */
    uint32_t age_us;             /* Frame mono_us minus acquisition time. */
} rev1_sample_t;

typedef struct REV1_PACKED {
    uint8_t logging_state;
    uint8_t sd_state;
    uint16_t health_flags;
    uint32_t can_rx_dropped;
    uint32_t sd_samples_dropped;
    uint32_t stream_frames_dropped;
    uint32_t sd_free_kib;
} rev1_status_t;

typedef struct REV1_PACKED {
    uint16_t monitor_flags;
    uint16_t valid_mask;
    int32_t lap_number;
    int32_t current_ms;
    int32_t delta_ms;
    int32_t previous_ms;
    int32_t best_ms;
    uint32_t refresh_age_us;     /* Age of completed forced Monitor refresh. */
} rev1_monitor_lap_t;

typedef struct REV1_PACKED {
    uint32_t request_id;
    uint16_t opcode;
    uint16_t body_len;
    /* Followed by opcode-specific body bytes. */
} rev1_command_header_t;

typedef struct REV1_PACKED {
    uint32_t request_id;
    uint16_t opcode;
    uint16_t status;
    uint16_t data_len;
    uint16_t reserved;
    /* Followed by data bytes. */
} rev1_ack_header_t;

typedef struct REV1_PACKED { uint16_t period_ms, count; } rev1_subscribe_t;
typedef struct REV1_PACKED { uint16_t start_index, count; } rev1_get_catalog_t;
typedef struct REV1_PACKED { uint16_t cursor, count; } rev1_list_files_t;
typedef struct REV1_PACKED {
    uint32_t file_id;
    uint64_t offset;
    uint16_t length;
} rev1_read_file_t;
typedef struct REV1_PACKED { uint16_t key, reserved; int32_t value; } rev1_set_config_t;
typedef struct REV1_PACKED {
    uint32_t window_us;
    uint16_t max_reply_wire_bytes;
    uint16_t reserved;
} rev1_poll_t;
typedef struct REV1_PACKED { uint16_t next_cursor, count; } rev1_file_list_header_t;
typedef struct REV1_PACKED {
    uint32_t file_id;
    uint64_t size_bytes;
    char name[32];
} rev1_file_entry_t;

#if defined(_MSC_VER)
#pragma pack(pop)
#endif
#undef REV1_PACKED

#if defined(__cplusplus)
#define REV1_STATIC_ASSERT(c, m) static_assert((c), m)
#else
#define REV1_STATIC_ASSERT(c, m) _Static_assert((c), m)
#endif
REV1_STATIC_ASSERT(sizeof(rev1_header_t) == 20, "header size");
REV1_STATIC_ASSERT(offsetof(rev1_header_t, sequence) == 8, "sequence offset");
REV1_STATIC_ASSERT(offsetof(rev1_header_t, mono_us) == 12, "timestamp offset");
REV1_STATIC_ASSERT(sizeof(rev1_hello_t) == 16, "hello size");
REV1_STATIC_ASSERT(sizeof(rev1_catalog_header_t) == 8, "catalog header size");
REV1_STATIC_ASSERT(sizeof(rev1_channel_t) == 24, "channel size");
REV1_STATIC_ASSERT(sizeof(rev1_sample_batch_header_t) == 4, "sample header size");
REV1_STATIC_ASSERT(sizeof(rev1_sample_t) == 12, "sample size");
REV1_STATIC_ASSERT(sizeof(rev1_status_t) == 20, "status size");
REV1_STATIC_ASSERT(sizeof(rev1_monitor_lap_t) == 28, "monitor size");
REV1_STATIC_ASSERT(sizeof(rev1_command_header_t) == 8, "command header size");
REV1_STATIC_ASSERT(sizeof(rev1_ack_header_t) == 12, "ack header size");
REV1_STATIC_ASSERT(sizeof(rev1_read_file_t) == 14, "read file size");
REV1_STATIC_ASSERT(sizeof(rev1_poll_t) == 8, "poll size");
REV1_STATIC_ASSERT(sizeof(rev1_file_entry_t) == 44, "file entry size");
#undef REV1_STATIC_ASSERT

static inline uint16_t rev1_get_u16(const uint8_t *p) {
    return (uint16_t)((uint16_t)p[0] | ((uint16_t)p[1] << 8));
}
static inline uint32_t rev1_get_u32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}
static inline uint64_t rev1_get_u64(const uint8_t *p) {
    return (uint64_t)rev1_get_u32(p) | ((uint64_t)rev1_get_u32(p + 4) << 32);
}
static inline int32_t rev1_get_i32(const uint8_t *p) {
    uint32_t u = rev1_get_u32(p);
    return u <= INT32_MAX ? (int32_t)u : -1 - (int32_t)(UINT32_MAX - u);
}
static inline void rev1_put_u16(uint8_t *p, uint16_t v) {
    p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8);
}
static inline void rev1_put_u32(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8);
    p[2] = (uint8_t)(v >> 16); p[3] = (uint8_t)(v >> 24);
}
static inline void rev1_put_u64(uint8_t *p, uint64_t v) {
    rev1_put_u32(p, (uint32_t)v); rev1_put_u32(p + 4, (uint32_t)(v >> 32));
}
static inline void rev1_put_i32(uint8_t *p, int32_t v) {
    rev1_put_u32(p, (uint32_t)v);
}
/* IEEE CRC-32/ISO-HDLC: poly 04C11DB7 reflected as EDB88320;
 * init FFFFFFFF, refin/refout true, xorout FFFFFFFF. zlib compatible.
 */
static inline uint32_t rev1_crc32_ieee(const uint8_t *data, size_t length) {
    uint32_t crc = UINT32_MAX;
    size_t i;
    for (i = 0; i < length; ++i) {
        unsigned bit;
        crc ^= data[i];
        for (bit = 0; bit < 8; ++bit) {
            crc = (crc >> 1) ^ ((crc & 1u) ? UINT32_C(0xEDB88320) : 0u);
        }
    }
    return crc ^ UINT32_MAX;
}
#endif /* GR86_REV1_WIRE_H */
