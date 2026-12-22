VERILATOR ?= verilator
PYTHON ?= python3

.PHONY: all lint grade-local
all: grade-local

lint:
	$(VERILATOR) --lint-only --timing --assert --Wall --top-module packet_rr_arbiter rtl/packet_rr_arbiter.sv

grade-local:
	cd .. && $(PYTHON) verifier/report.py --root .
