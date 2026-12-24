# The adjacent development build is optional. Override with make FE=/path/to/fe.
FE ?= $(if $(wildcard ../fe-cobra-toolchain/target/release/fe),../fe-cobra-toolchain/target/release/fe,fe)
ANVIL ?= $(if $(wildcard $(HOME)/.local/bin/anvil),$(HOME)/.local/bin/anvil,anvil)
.PHONY: all native evm test compare check

all: native evm

native:
	$(FE) build --backend native -O 2 --out-dir out .

# Keep room for new syntax in the compiler. Replayed scripts only run Cobra.
evm:
	$(FE) build -O s --contract CobraCompiler --emit bytecode,runtime-bytecode,abi,sizes --out-dir out/evm .
	$(FE) build -O 2 --contract Cobra --out-dir out/evm .

check:
	$(FE) fmt --check src
	$(FE) check --backend native .
	$(FE) check .

test: check native
	$(FE) test --backend native --grouped --jobs 1 -O 0 .
	$(FE) test --backend native --grouped --jobs 1 -O 2 .
	$(FE) test --grouped --jobs 1 -O 0 .
	$(FE) test --grouped --jobs 1 -O 2 .
	python3 -B tests/differential.py

compare: all
	ANVIL="$(ANVIL)" python3 -B tests/evm.py
