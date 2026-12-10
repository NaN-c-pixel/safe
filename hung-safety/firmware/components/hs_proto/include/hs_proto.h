#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

/* Wire: COBS(ver, type, seq_le16, payload, crc16_le) 0x00 */
#define HS_VERSION     1
#define HS_MAX_PAYLOAD 240
#define HS_MAX_RAW     (4 + HS_MAX_PAYLOAD + 2)
#define HS_MAX_WIRE    (HS_MAX_RAW + 2)

enum { HS_HELLO = 1, HS_HEARTBEAT, HS_SENSOR, HS_NFC, HS_ACK, HS_NACK, HS_PING };

typedef struct {
    uint8_t type;
    uint16_t seq;
    size_t len;
    uint8_t payload[HS_MAX_PAYLOAD];
} hs_frame_t;

typedef struct {
    uint8_t buf[HS_MAX_WIRE];
    size_t len;
    bool overflow;
    uint32_t errors;
} hs_decoder_t;

/* Returns bytes written including the delimiter, or 0 on bad arguments. */
size_t hs_encode(uint8_t type, uint16_t seq, const void *payload, size_t len,
                 uint8_t *out, size_t cap);
/* Feed one byte; true when *f holds a valid frame. */
bool hs_feed(hs_decoder_t *d, uint8_t byte, hs_frame_t *f);
