# Standalone SVA harness

`tb_sva_harness.sv` is grader-owned legal stimulus for compiling and exercising
`packet_arbiter_sva.sv` independently of the solver's scoreboard. It uses
four-way sustained contention followed by seeded 1..8-beat packet traffic.
Each source holds valid/data/last until acceptance, and output backpressure is
limited to twelve consecutive cycles. The harness accepts `+seed=%d`.
