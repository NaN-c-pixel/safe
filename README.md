# Hùng Safety — milestone 1

## Layout
- `arm64/`    NEON port of the llm.asm Q8_0 kernel (upstream is left unmodified)
- `firmware/` ESP-IDF 5.5 project (USB heartbeat + PING/ACK)
- `pi/`       Python USB link
- `tests/`    pytest suite

## WARNING
 This isn't done yet; I still didn't check on my sys but I:

 9 protocol tests passed, 30 ARM64 tests were skipped, and ESP-IDF wasn't built.

## Dependencies
    sudo apt install git make gcc python3-venv
    # x86-64 test host only:
    sudo apt install nasm gcc-aarch64-linux-gnu libc6-dev-arm64-cross qemu-user

## Setup and test (run from this folder)
    python3 -m venv .venv && . .venv/bin/activate
    pip install -r pi/requirements.txt -r tests/requirements.txt
    git clone https://github.com/alesha-pro/llm.asm third_party/llm.asm
    git -C third_party/llm.asm checkout 6d37993
    make -C arm64 build/harness_arm64 build/harness_x86   # x86-64 host
    pytest -q tests

On the Pi (64-bit OS, check `uname -m` says aarch64): `make -C arm64`.
The parity tests skip there, because the x86 reference cannot run on ARM.

## Firmware
    cd firmware
    idf.py set-target esp32s3
    idf.py build
    idf.py -p /dev/ttyACM0 flash
Use the native USB port (GPIO19/20) for the protocol; logs are on UART0.
On N16R8, GPIO35-37 belong to the octal PSRAM: do not wire peripherals there.

## Pi link
    cd pi && python -m hungsafety.link /dev/ttyACM0

## Status
Tested on x86-64: 30 bit-exact parity cases (ARM64 under qemu-user) and 9 protocol tests.
NOT done: ESP-IDF build, flashing, any run on real hardware, Pi speed measurement.

## ARM64 port: what remains
Done: activation quantization and row dot product (fp16 scales).
Remaining: float math, transformer, tokenizer, threads, AArch64 syscalls, loader, CLI.
Q4 kernels and the GPU / bare-metal parts are out of scope for the first port.
