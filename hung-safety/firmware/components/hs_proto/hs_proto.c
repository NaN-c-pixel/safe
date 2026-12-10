#include "hs_proto.h"
#include <string.h>

static uint16_t crc16(const uint8_t *p, size_t n)   /* CCITT-FALSE */
{
    uint16_t c = 0xFFFF;
    while (n--) {
        c ^= (uint16_t)(*p++ << 8);
        for (int i = 0; i < 8; i++)
            c = (c & 0x8000) ? (uint16_t)((c << 1) ^ 0x1021) : (uint16_t)(c << 1);
    }
    return c;
}

size_t hs_encode(uint8_t type, uint16_t seq, const void *payload, size_t len,
                 uint8_t *out, size_t cap)
{
    if (len > HS_MAX_PAYLOAD || (len && !payload) || cap < HS_MAX_WIRE) return 0;
    uint8_t raw[HS_MAX_RAW] = {HS_VERSION, type, (uint8_t)seq, (uint8_t)(seq >> 8)};
    if (len) memcpy(raw + 4, payload, len);
    size_t n = 4 + len;
    uint16_t c = crc16(raw, n);
    raw[n++] = (uint8_t)c;
    raw[n++] = (uint8_t)(c >> 8);
    /* COBS; raw is < 254 bytes so no block-length overflow is possible */
    size_t code = 0, w = 1;
    for (size_t i = 0; i < n; i++) {
        if (raw[i]) {
            out[w++] = raw[i];
        } else {
            out[code] = (uint8_t)(w - code);
            code = w++;
        }
    }
    out[code] = (uint8_t)(w - code);
    out[w++] = 0;
    return w;
}

static bool parse(const uint8_t *in, size_t n, hs_frame_t *f)
{
    uint8_t raw[HS_MAX_WIRE];
    size_t r = 0, w = 0;
    while (r < n) {
        uint8_t code = in[r++];
        if (r + code - 1 > n) return false;
        for (int i = 1; i < code; i++) raw[w++] = in[r++];
        if (code < 0xFF && r < n) raw[w++] = 0;
    }
    if (w < 6 || w > HS_MAX_RAW || raw[0] != HS_VERSION) return false;
    if (crc16(raw, w - 2) != (uint16_t)(raw[w - 2] | (raw[w - 1] << 8))) return false;
    f->type = raw[1];
    f->seq = (uint16_t)(raw[2] | (raw[3] << 8));
    f->len = w - 6;
    memcpy(f->payload, raw + 4, f->len);
    return true;
}

bool hs_feed(hs_decoder_t *d, uint8_t byte, hs_frame_t *f)
{
    if (byte) {
        if (d->len < HS_MAX_RAW + 1) d->buf[d->len++] = byte;
        else d->overflow = true;
        return false;
    }
    bool had = d->len > 0;
    bool ok = had && !d->overflow && parse(d->buf, d->len, f);
    if (had && !ok) d->errors++;
    d->len = 0;
    d->overflow = false;
    return ok;
}
