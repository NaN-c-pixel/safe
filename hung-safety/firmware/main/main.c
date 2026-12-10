#include "driver/usb_serial_jtag.h"
#include "esp_check.h"
#include "esp_heap_caps.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "hs_proto.h"

static uint16_t s_seq;

/* Only app_main sends, so no lock is needed yet. */
static void send(uint8_t type, uint16_t seq, const void *p, size_t n)
{
    uint8_t wire[HS_MAX_WIRE];
    size_t len = hs_encode(type, seq, p, n, wire, sizeof wire);
    if (len) usb_serial_jtag_write_bytes(wire, len, pdMS_TO_TICKS(20));
}

static void put32(uint8_t *p, uint32_t v)
{
    for (int i = 0; i < 4; i++) p[i] = (uint8_t)(v >> (8 * i));
}

void app_main(void)
{
    usb_serial_jtag_driver_config_t cfg = USB_SERIAL_JTAG_DRIVER_CONFIG_DEFAULT();
    cfg.rx_buffer_size = 1024;
    cfg.tx_buffer_size = 1024;
    ESP_ERROR_CHECK(usb_serial_jtag_driver_install(&cfg));

    static hs_decoder_t dec;
    static hs_frame_t f;
    uint8_t rx[64];
    int64_t next = 0;
    send(HS_HELLO, s_seq++, NULL, 0);

    for (;;) {
        int n = usb_serial_jtag_read_bytes(rx, sizeof rx, pdMS_TO_TICKS(20));
        for (int i = 0; i < n; i++) {
            if (!hs_feed(&dec, rx[i], &f)) continue;
            uint8_t ref[2] = {(uint8_t)f.seq, (uint8_t)(f.seq >> 8)};
            send(f.type == HS_PING ? HS_ACK : HS_NACK, s_seq++, ref, sizeof ref);
        }
        int64_t now = esp_timer_get_time();
        if (now >= next) {
            uint8_t hb[12];
            put32(hb, (uint32_t)(now / 1000));
            put32(hb + 4, heap_caps_get_free_size(MALLOC_CAP_INTERNAL));
            put32(hb + 8, heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
            send(HS_HEARTBEAT, s_seq++, hb, sizeof hb);
            next = now + 1000000;
        }
    }
}
