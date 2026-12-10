UPSTREAM ?= ../third_party/llm.asm
CC_ARM ?= $(if $(filter aarch64,$(shell uname -m)),gcc,aarch64-linux-gnu-gcc)
CFLAGS = -O2 -Wall -Wextra -Werror

build/harness_arm64: harness.c q8_neon.S | build
	$(CC_ARM) $(CFLAGS) -static -o $@ $^

# x86-64 reference: the UNMODIFIED upstream kernel (x86-64 host with AVX2 only)
build/harness_x86: harness.c $(UPSTREAM)/shared/matmul.asm | build
	nasm -f elf64 -DFAST_Q8=1 -I$(UPSTREAM)/shared/ -o build/matmul.o $(UPSTREAM)/shared/matmul.asm
	gcc $(CFLAGS) -no-pie -Wl,-z,noexecstack -o $@ harness.c build/matmul.o

build:
	mkdir -p build
clean:
	rm -rf build
