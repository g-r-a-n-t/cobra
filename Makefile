# This branch needs the field handles in fe-exp's core::reflect.
LOCAL_FE_EXP := ../fe-exp-cobra/target/release/fe
FE ?= $(if $(wildcard $(LOCAL_FE_EXP)),$(LOCAL_FE_EXP),fe-exp)
ANVIL ?= $(if $(wildcard $(HOME)/.local/bin/anvil),$(HOME)/.local/bin/anvil,anvil)
.PHONY: all native evm test compare check compiler

all: native evm

compiler:
	@command -v "$(FE)"
	@"$(FE)" --version

native:
	"$(FE)" build --backend native -O 2 --out-dir out .

evm:
	"$(FE)" build -O 2 --contract CobraCompiler --out-dir out/evm .
	"$(FE)" build -O 2 --contract Cobra --out-dir out/evm .

check: compiler
	"$(FE)" fmt --check src
	"$(FE)" check --backend native .
	"$(FE)" check .

test: check native
	"$(FE)" test --backend native --grouped --jobs 1 -O 0 .
	"$(FE)" test --backend native --grouped --jobs 1 -O 2 .
	"$(FE)" test --grouped --jobs 1 -O 0 .
	"$(FE)" test --grouped --jobs 1 -O 2 .
	python3 -B tests/differential.py

compare: all
	ANVIL="$(ANVIL)" python3 -B tests/evm.py
