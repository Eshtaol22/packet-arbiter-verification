# Four-Channel Packet Stream Arbiter Verification

## Package contents

This is a complete candidate task package with:
- solver-facing task prompt and task metadata;
- a supplied four-channel packet arbiter RTL;
- a self-checking testbench and parameterized concurrent SVA checker;
- a Python reference generator that writes the solver's expected artifacts;
- two legal alternative RTL implementations;
- ten deliberately incorrect RTL implementations;
- five single-edit RTL mutants;
- a local qualification runner.

## Before submission

Run the full qualification command in `LOCAL_TESTING.md` using Verilator 5.048.
This archive has not yet been qualified in the user's Docker environment. It is
not submission-ready until the local runner reports `QUALIFICATION PASS` and
the platform's own DOP checks pass.

The task's primary artifact is `/app/data/verif/tb_packet_arbiter.sv`.
The reference generator writes both the testbench and
`/app/data/verif/packet_arbiter_sva.sv`.

## Important

Upload only the files and folders required by the platform's task layout.
Keep `verifier/` and `references/` hidden from the solver. Do not expose
correct alternatives, negative designs, or the reference answer in the
solver-visible environment.
