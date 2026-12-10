"""Python codec, and cross-check against the firmware C codec on the host."""
import ctypes as C
import random, subprocess, sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pi"))
from hungsafety import protocol as p

class CFrame(C.Structure):
    _fields_ = [("type", C.c_uint8), ("seq", C.c_uint16), ("len", C.c_size_t),
                ("payload", C.c_uint8 * 240)]

class CDecoder(C.Structure):
    _fields_ = [("buf", C.c_uint8 * 248), ("len", C.c_size_t),
                ("overflow", C.c_bool), ("errors", C.c_uint32)]

@pytest.fixture(scope="module")
def lib(tmp_path_factory):
    so = tmp_path_factory.mktemp("c") / "hs.so"
    comp = ROOT / "firmware/components/hs_proto"
    subprocess.run(["gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-shared", "-fPIC",
                    f"-I{comp}/include", str(comp / "hs_proto.c"), "-o", str(so)], check=True)
    l = C.CDLL(str(so))
    l.hs_encode.restype = C.c_size_t
    l.hs_encode.argtypes = [C.c_uint8, C.c_uint16, C.c_char_p, C.c_size_t, C.c_char_p, C.c_size_t]
    l.hs_feed.restype = C.c_bool
    l.hs_feed.argtypes = [C.POINTER(CDecoder), C.c_uint8, C.POINTER(CFrame)]
    return l

def c_decode(lib, data):
    d, f, out = CDecoder(), CFrame(), []
    for b in data:
        if lib.hs_feed(d, b, f):
            out.append(p.Frame(f.type, f.seq, bytes(f.payload[:f.len])))
    return out, d.errors

@pytest.mark.parametrize("n", [0, 1, 2, 12, 239, 240])
def test_c_and_python_agree(lib, n):
    for payload in (bytes(n), b"\xff" * n, random.Random(n).randbytes(n)):
        out = C.create_string_buffer(248)
        size = lib.hs_encode(p.SENSOR, 0xBEEF, payload, n, out, 248)
        assert out.raw[:size] == p.encode(p.SENSOR, 0xBEEF, payload)
        want = [p.Frame(p.SENSOR, 0xBEEF, payload)]
        assert p.Decoder().feed(out.raw[:size]) == want
        assert c_decode(lib, out.raw[:size])[0] == want

def test_corruption_rejected_and_resync(lib):
    good = p.encode(p.NFC, 7, b"\x04\x00\xab\xcd")
    for i in range(len(good) - 1):
        for bit in range(8):
            bad = bytearray(good); bad[i] ^= 1 << bit
            assert p.Decoder().feed(bad) == c_decode(lib, bad)[0] == []
            assert p.Decoder().feed(bad + b"\0" + good)[-1].seq == 7

def test_random_noise_same_result(lib):
    r = random.Random(1)
    for _ in range(300):
        data = r.randbytes(r.randrange(600)) + b"\0" + p.encode(p.PING, 1)
        d = p.Decoder()
        frames = d.feed(data)
        assert (frames, d.errors) == c_decode(lib, data)
        assert frames[-1] == p.Frame(p.PING, 1, b"")

def test_oversize():
    with pytest.raises(ValueError):
        p.encode(p.SENSOR, 0, bytes(241))
