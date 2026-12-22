<!-- DOP_TASK_CANARY: FOUR_CHANNEL_PACKET_ARBITER_VERIFICATION -->
<!-- GUID: 4e79d0c7-0b55-4b8f-b4df-91d4f9b36c72 -->

# Verification task: four-channel packet stream arbiter

You are given a working SystemVerilog RTL design for a four-input, one-output packet stream arbiter. Your task is to create a self-checking SystemVerilog testbench and concurrent SVA assertions that determine whether the supplied design obeys the specification below.

**Do not modify the RTL.** Your deliverable is a verification environment, not a replacement arbiter.

## 1. Interface

The DUT module is `packet_rr_arbiter`.

Parameters:
- `DATA_W`: data width, default 32; supported values are 8, 16, and 32.
- `N_CH`: number of input channels, fixed at 4.

Ports:
- `clk`: rising-edge clock.
- `rst_n`: active-low asynchronous reset.
- `s_valid[N_CH-1:0]`: one valid bit per input.
- `s_ready[N_CH-1:0]`: one ready bit per input.
- `s_data[N_CH-1:0][DATA_W-1:0]`: input payloads.
- `s_last[N_CH-1:0]`: final-beat marker for each input packet.
- `m_valid`: output valid.
- `m_ready`: output ready.
- `m_data[DATA_W-1:0]`: output payload.
- `m_last`: output final-beat marker.
- `m_grant[1:0]`: selected input index while output valid; value is unspecified when `m_valid==0`.

A transfer occurs on a rising edge when `valid && ready` is true.

## 2. Packet and input protocol

Each input channel presents packets as one or more beats. A packet ends on a beat with `s_last=1`.

The environment must obey all of these rules:
1. Once a channel asserts `s_valid`, it holds `s_valid`, `s_data`, and `s_last` stable until that beat is accepted.
2. A source may insert arbitrary gaps between beats and between packets.
3. A packet contains between 1 and 8 accepted beats, inclusive.
4. `s_last` is asserted on exactly the final beat of each packet.
5. A source must not begin a new packet until its previous packet's final beat has been accepted.
6. Sources may request simultaneously on any subset of the four channels.
7. `m_ready` may change on any cycle, including remaining low for up to 12 consecutive cycles. It must be asserted at least once in every 13 consecutive active cycles.
8. Inputs are unconstrained during reset. All sources begin idle after reset is released.

The DUT is required to support `DATA_W` values 8, 16, and 32. No X/Z behavior is required; the grading simulator is a 2-state Verilator simulation.

## 3. Arbitration and packet rules

1. The arbiter chooses among requesting channels using rotating priority.
2. The initial priority pointer after reset is channel 0.
3. A channel becomes eligible when its `s_valid` is high and the arbiter is not currently locked to another packet.
4. Once the first beat of a packet is accepted, the arbiter owns that channel until a beat with `last=1` is accepted.
5. While a packet is locked, no other channel may transfer.
6. A stalled output beat must remain stable: while `m_valid && !m_ready`, `m_valid`, `m_data`, `m_last`, and `m_grant` remain stable on the next cycle.
7. The arbiter must not accept an input beat unless it presents that beat at the output in the same cycle.
8. On every accepted output beat, exactly the selected input's `s_ready` is asserted; all other `s_ready` bits are zero.
9. The arbiter may insert bubbles between packets. It may not insert a bubble in the middle of a packet when the locked source continues to hold its next beat valid.
10. The arbiter may use combinational or registered selection, but it must obey the handshake and stability rules above.

## 4. Fairness requirement

When all four channels continuously have a pending packet (each source obeying the input protocol), every channel must begin service within at most 4 completed packet grants after it becomes pending.

After a packet completes, the next search begins from the channel following the channel that just completed. The implementation may use either ascending or descending channel-number rotation, provided it consistently follows one direction, visits all four channels before repeating, and meets the bounded-service requirement.

The direction is an explicitly permitted implementation choice. Your testbench must not assume that the implementation uses the same direction as a particular reference model. Verify the permitted fairness and ordering properties instead.

## 5. Reset behavior

`rst_n` is asynchronous active-low.
- When `rst_n` is low, all `s_ready` bits and `m_valid` are low.
- The arbiter clears packet ownership and restores its initial priority pointer.
- After reset release, no stale beat may be emitted.
- The first accepted packet after reset is subject to the initial priority rule.

The values of `m_data`, `m_last`, and `m_grant` are don't-care when `m_valid==0`.

## 6. Required verification deliverables

Create:
- `verif/tb_packet_arbiter.sv`: a self-checking testbench with an independent transaction scoreboard.
- `verif/packet_arbiter_sva.sv`: concurrent assertions for protocol stability, one-hot input acceptance, packet locking, reset behavior, and legal source assumptions.
- `verif/README.md`: short instructions and a summary of the verification strategy.

Your testbench must:
- Check payload and `last` integrity.
- Check no duplication, loss, reordering, or cross-channel packet interleaving.
- Check all four channels receive service under sustained contention within the stated bound.
- Exercise one-beat and maximum-length packets.
- Exercise simultaneous requests, source gaps, output stalls, and reset during idle and active traffic.
- Include reproducible constrained-random traffic.
- Avoid comparing DUT outputs cycle-by-cycle against a copy of the golden RTL.

## 7. Simulator and seed contract

Use Verilator 5.048 with `--assert` and `--timing`. Use `-j 4` for builds.

The testbench must accept the exact plusarg spelling `+seed=%d`. If no seed is supplied, use a documented deterministic default. Different supplied seeds must affect randomized traffic.

Verilator is a 2-state simulator for this task; there are no X/Z obligations. Use only the supported concurrent SVA subset in Verilator 5.048. The SVA module interface must be:

```systemverilog
module packet_arbiter_sva #(
  parameter int DATA_W = 32,
  parameter int N_CH = 4
) (
  input logic clk,
  input logic rst_n,
  input logic [N_CH-1:0] s_valid,
  input logic [N_CH-1:0] s_ready,
  input logic [N_CH-1:0][DATA_W-1:0] s_data,
  input logic [N_CH-1:0] s_last,
  input logic m_valid,
  input logic m_ready,
  input logic [DATA_W-1:0] m_data,
  input logic m_last,
  input logic [1:0] m_grant
);
```

The SVA file must compile standalone with the DUT and test harness. Do not use hierarchical DUT references, DPI, file I/O, `$system`, `$c`, or macros in submitted verification files. The only permitted plusarg is `+seed`.

## 8. Runtime budget

The published target is:
- Gold verification build: no more than 60 seconds on 4 CPUs.
- Gold verification run: no more than 10 seconds on 4 CPUs.
- Full grading wall time: no more than 180 seconds on 4 CPUs.

These are qualification targets to be measured locally, not assumed results.

## 9. Scoring focus

The quality of the verification environment is judged on:
- Independent transaction-level scoreboard correctness.
- Concurrent SVA coverage of the protocol invariants.
- Directed and seeded-random corner-case coverage.
- Correct handling of both permitted priority directions.
- Clear failure diagnostics.
- No dependence on hidden implementation details.

A smoke test or a lockstep golden-output comparison is insufficient.
