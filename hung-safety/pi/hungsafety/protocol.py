"""Python twin of firmware/components/hs_proto."""
import binascii
import struct
from typing import NamedTuple

VERSION, MAX_PAYLOAD = 1, 240
MAX_ENCODED = 4 + MAX_PAYLOAD + 2 + 1
HELLO, HEARTBEAT, SENSOR, NFC, ACK, NACK, PING = range(1, 8)

class Frame(NamedTuple):
    type: int
    seq: int
    payload: bytes

def encode(type_: int, seq: int, payload: bytes = b"") -> bytes:
    if len(payload) > MAX_PAYLOAD:
        raise ValueError("payload too long")
    raw = struct.pack("<BBH", VERSION, type_, seq & 0xFFFF) + payload
    raw += struct.pack("<H", binascii.crc_hqx(raw, 0xFFFF))
    return b"".join(bytes([len(p) + 1]) + p for p in raw.split(b"\0")) + b"\0"

def _parse(data: bytes) -> Frame | None:
    raw, i = bytearray(), 0
    while i < len(data):
        code = data[i]
        if i + code > len(data):
            return None
        raw += data[i + 1:i + code]
        i += code
        if code < 0xFF and i < len(data):
            raw.append(0)
    if not 6 <= len(raw) <= 4 + MAX_PAYLOAD + 2 or raw[0] != VERSION:
        return None
    if binascii.crc_hqx(bytes(raw[:-2]), 0xFFFF) != struct.unpack("<H", raw[-2:])[0]:
        return None
    return Frame(raw[1], struct.unpack_from("<H", raw, 2)[0], bytes(raw[4:-2]))

class Decoder:
    def __init__(self) -> None:
        self._buf = bytearray()
        self._overflow = False
        self.errors = 0

    def feed(self, data: bytes) -> list[Frame]:
        frames = []
        for b in data:
            if b:
                if len(self._buf) < MAX_ENCODED:
                    self._buf.append(b)
                else:
                    self._overflow = True
                continue
            if self._buf:
                frame = None if self._overflow else _parse(bytes(self._buf))
                if frame:
                    frames.append(frame)
                else:
                    self.errors += 1
            self._buf.clear()
            self._overflow = False
        return frames
