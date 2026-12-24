# The adjacent development build is optional. Override with make FE=/path/to/fe.
FE ?= $(if $(wildcard ../fe-cobra-toolchain/target/release/fe),../fe-cobra-toolchain/target/release/fe,fe)
ANVIL ?= $(if $(wildcard $(HOME)/.local/bin/anvil),$(HOME)/.local/bin/anvil,anvil)
.PHONY: all native evm test compare check

all: native evm

native:
	$(FE) build --backend native -O 2 --out-dir out cobra

# Keep room for new syntax in the compiler. Replayed scripts only run Cobra.
evm:
	$(FE) build -O s --contract CobraCompiler --emit bytecode,runtime-bytecode,abi,sizes --out-dir out/evm cobra_evm
	$(FE) build -O 2 --contract Cobra --emit bytecode,runtime-bytecode,abi,sizes --out-dir out/evm cobra_evm

check:
	$(FE) fmt --check ingots
	$(FE) check --backend native .
	$(FE) check .

test: check native
	$(FE) test --backend native --grouped --jobs 1 -O 0 ingots/cobra_lang ingots/cobra
	$(FE) test --backend native --grouped --jobs 1 -O 2 ingots/cobra_lang ingots/cobra
	$(FE) test --grouped --jobs 1 -O 0 ingots/cobra_lang ingots/cobra_evm
	$(FE) test --grouped --jobs 1 -O 2 ingots/cobra_lang ingots/cobra_evm
	python3 -B tests/differential.py

compare: all
	ANVIL="$(ANVIL)" python3 -B tests/evm.py
