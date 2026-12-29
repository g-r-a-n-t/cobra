# The adjacent development build is optional. Override with make FE=/path/to/fe.
FE ?= $(if $(wildcard ../fe-cobra-toolchain/target/release/fe),../fe-cobra-toolchain/target/release/fe,fe)
ANVIL ?= $(if $(wildcard $(HOME)/.local/bin/anvil),$(HOME)/.local/bin/anvil,anvil)
.PHONY: all native evm defi reader test compare check fork hardening costs

all: native evm defi

native:
	$(FE) build --backend native -O 2 --out-dir out cobra

# Both contracts have independent runtime size limits.
evm:
	$(FE) build -O s --contract CobraCompiler --emit bytecode,runtime-bytecode,abi,sizes --out-dir out/evm cobra_evm
	$(FE) build -O s --contract Cobra --emit bytecode,runtime-bytecode,abi,sizes --out-dir out/evm cobra_evm

# Independent, optional contracts. The core interpreter only reads.
defi: reader
	$(FE) build -O s --contract CobraVaultAdapter --emit bytecode,runtime-bytecode,abi,sizes --out-dir out/evm cobra_defi
	$(FE) build -O s --contract CobraTrader --emit bytecode,runtime-bytecode,abi,sizes --out-dir out/evm cobra_defi
	$(FE) build -O s --contract CobraExecutor --emit bytecode,runtime-bytecode,abi,sizes --out-dir out/evm cobra_defi

reader:
	$(FE) build -O s --contract CobraShared --emit bytecode,runtime-bytecode,abi,sizes --out-dir out/evm cobra_defi
	$(FE) build -O s --contract CobraReader --emit bytecode,runtime-bytecode,abi,sizes --out-dir out/evm cobra_defi

check:
	$(FE) fmt --check ingots
	$(FE) check --backend native .
	$(FE) check .

test: check native
	$(FE) test --backend native --grouped --jobs 1 -O 0 ingots/cobra_lang ingots/cobra
	$(FE) test --backend native --grouped --jobs 1 -O 2 ingots/cobra_lang ingots/cobra
	$(FE) test --grouped --jobs 1 -O 0 ingots/cobra_lang ingots/cobra_evm ingots/cobra_defi
	$(FE) test --grouped --jobs 1 -O 2 ingots/cobra_lang ingots/cobra_evm ingots/cobra_defi
	python3 -B tests/differential.py
	python3 -B tests/docs.py

.PHONY: fixtures
fixtures:
	$(FE) build -O s --standalone --emit runtime-bytecode --out-dir out/fixtures tests/vault_fixture.fe

compare: all fixtures
	ANVIL="$(ANVIL)" python3 -B tests/modes.py
	ANVIL="$(ANVIL)" python3 -B tests/evm.py

fork: all
	ANVIL="$(ANVIL)" python3 -B tests/mainnet.py

# Build a single, offline browser file. Node is only needed to package it.
.PHONY: runner playground
playground: runner
runner: private export PATH := $(PATH):$(HOME)/.local/bin
runner: evm reader
	npm --prefix playground ci --ignore-scripts --no-fund --no-audit
	npm --prefix playground test
	npm --prefix playground run build

# Copy the self-contained page to a root suitable for the gh-pages branch.
.PHONY: pages
pages: runner
	mkdir -p out/pages
	cp out/cobra-script-runner.html out/pages/index.html
	touch out/pages/.nojekyll

# Explicit, deterministic stress checks. Keep them outside the quick test gate.
hardening: all
	ANVIL="$(ANVIL)" python3 -B tests/randomized.py --count 500
	ANVIL="$(ANVIL)" python3 -B tests/mutated.py --count 100

costs: all
	ANVIL="$(ANVIL)" python3 -B tests/costs.py
