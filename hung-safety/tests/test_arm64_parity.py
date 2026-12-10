"""Bit-exact comparison: NEON port against the original x86-64 AVX2 kernel."""
import platform, random, shutil, struct, subprocess
from pathlib import Path
import pytest

BUILD = Path(__file__).resolve().parents[1] / "arm64" / "build"
ARM, X86 = BUILD / "harness_arm64", BUILD / "harness_x86"
QEMU = [] if platform.machine() == "aarch64" else [shutil.which("qemu-aarch64") or "qemu-aarch64"]

def case(seed, k, rows):
    r = random.Random(seed)
    x = [r.uniform(-4, 4) for _ in range(k)]
    x[:32] = [0.0] * 32                       # all-zero block
    w = b""
    for _ in range(rows):
        w += bytes(r.randrange(-127, 128) & 255 for _ in range(k))
        w += struct.pack(f"<{k // 32}e", *(r.uniform(1e-4, 0.05) for _ in range(k // 32)))
    return struct.pack(f"<II{k}f", k, rows, *x) + w

@pytest.mark.skipif(not (ARM.exists() and X86.exists()), reason="build both harnesses first")
@pytest.mark.parametrize("k", [32, 96, 128, 160, 1024, 2048])
@pytest.mark.parametrize("seed", range(5))
def test_bit_exact(k, seed):
    data = case(seed * 10000 + k, k, 37)
    run = lambda cmd: subprocess.run(cmd, input=data, capture_output=True, check=True).stdout
    a, b = run(QEMU + [str(ARM)]), run([str(X86)])
    assert len(a) == 37 * 4 and a == b
