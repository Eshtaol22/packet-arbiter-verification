# Packet arbiter verification

Compile the DUT, tb_packet_arbiter.sv, and packet_arbiter_sva.sv with
Verilator 5.048 using --binary --timing --assert -j 4.

Run with +seed=<integer>. The self-checking testbench maintains expected
transactions per source, checks asynchronous active reset and bounded
rotating service, then runs seeded legal randomized traffic.
