"""USB link with auto-reconnect and stale detection.

Run: python -m hungsafety.link /dev/serial/by-id/<your-esp32>
"""
import logging
import struct
import sys
import time

from . import protocol as p

log = logging.getLogger("link")
STALE_S = 3.0

def run(port: str) -> None:
    import serial  # pyserial
    while True:
        try:
            with serial.Serial(port, 115200, timeout=0.2, write_timeout=1) as s:
                dec, last, stale = p.Decoder(), time.monotonic(), False
                log.info("opened %s", port)
                while True:
                    for f in dec.feed(s.read(s.in_waiting or 1)):
                        last, stale = time.monotonic(), False
                        if f.type == p.HEARTBEAT and len(f.payload) == 12:
                            up, heap, psram = struct.unpack("<III", f.payload)
                            log.info("up=%dms heap=%d psram=%d bad=%d", up, heap, psram, dec.errors)
                        else:
                            log.info("frame %s", f)
                    if not stale and time.monotonic() - last > STALE_S:
                        stale = True
                        log.warning("DEVICE SILENT for %.0fs", STALE_S)
        except (serial.SerialException, OSError) as e:
            log.warning("link down: %s", e)
            time.sleep(1)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    run(sys.argv[1])
