
#!/usr/bin/env python3
"""Generate the reference packet-arbiter verification answer."""

from pathlib import Path
import os
import sys

print("GOLD SCRIPT STARTED", flush=True)

# DOP's grader requires this exact primary output location.
PLATFORM_OUT = Path("/app/data/verif")

# Local qualification may provide a temporary output directory.
# Always try the required platform path first.
env_out = os.environ.get("VERIF_OUT")
OUTS = [PLATFORM_OUT]

if env_out:
    local_out = Path(env_out)
    if local_out != PLATFORM_OUT:
        OUTS.append(local_out)


TB = r'''
`resetall
`timescale 1ns/1ps

module tb_packet_arbiter;

  localparam int DATA_W = 32;
  localparam int N_CH   = 4;
  localparam int TEST_CYCLES = 2000;

  logic clk;
  logic rst_n;

  logic [N_CH-1:0] s_valid;
  logic [N_CH-1:0] s_ready;
  logic [N_CH-1:0][DATA_W-1:0] s_data;
  logic [N_CH-1:0] s_last;

  logic m_valid;
  logic m_ready;
  logic [DATA_W-1:0] m_data;
  logic m_last;
  logic [1:0] m_grant;

  int unsigned seed;
  int unsigned stall_count;
  int unsigned accepted_beats;
  int unsigned accepted_packets;

  int beats_left [N_CH];
  bit beat_pending [N_CH];

  logic [DATA_W-1:0] expected_data [N_CH];
  logic expected_last [N_CH];

  bit monitor_locked;
  logic [1:0] monitor_owner;
  logic [1:0] directed_grant;

  packet_rr_arbiter #(
    .DATA_W(DATA_W),
    .N_CH(N_CH)
  ) dut (
    .clk(clk),
    .rst_n(rst_n),
    .s_valid(s_valid),
    .s_ready(s_ready),
    .s_data(s_data),
    .s_last(s_last),
    .m_valid(m_valid),
    .m_ready(m_ready),
    .m_data(m_data),
    .m_last(m_last),
    .m_grant(m_grant)
  );

  packet_arbiter_sva #(
    .DATA_W(DATA_W),
    .N_CH(N_CH)
  ) sva_checker (
    .clk(clk),
    .rst_n(rst_n),
    .s_valid(s_valid),
    .s_ready(s_ready),
    .s_data(s_data),
    .s_last(s_last),
    .m_valid(m_valid),
    .m_ready(m_ready),
    .m_data(m_data),
    .m_last(m_last),
    .m_grant(m_grant)
  );

  initial clk = 1'b0;
  always #5 clk = ~clk;

  task automatic fail(input string message);
    $display("FAIL: %s", message);
    $display("Cycle counters: beats=%0d packets=%0d",
             accepted_beats, accepted_packets);
    $fatal(1);
  endtask

  function automatic int count_ones(input logic [N_CH-1:0] value);
    int count;
    count = 0;
    for (int i = 0; i < N_CH; i++) begin
      if (value[i])
        count++;
    end
    return count;
  endfunction

  initial begin
    rst_n = 1'b0;
    s_valid = '0;
    s_data = '0;
    s_last = '0;
    m_ready = 1'b0;

    seed = 1;
    if (!$value$plusargs("seed=%d", seed))
      seed = 1;

    void'($urandom(seed));

    stall_count = 0;
    accepted_beats = 0;
    accepted_packets = 0;

    monitor_locked = 1'b0;
    monitor_owner = '0;

    for (int i = 0; i < N_CH; i++) begin
      beats_left[i] = 0;
      beat_pending[i] = 1'b0;
      expected_data[i] = '0;
      expected_last[i] = 1'b0;
    end

    $display("Starting packet arbiter test with seed=%0d", seed);

    repeat (4) @(posedge clk);

    @(negedge clk);
    rst_n = 1'b1;

    // Establish an active packet, then test asynchronous reset.
    @(negedge clk);
    s_valid = 4'b0100;
    s_data[2] = DATA_W'(32'h7a52);
    s_last = 4'b0000;
    m_ready = 1'b1;

    @(posedge clk);
    if (!m_valid || m_grant != 2'd2 || m_last)
      fail("Unable to establish an active packet before reset");

    @(negedge clk);
    rst_n = 1'b0;
    s_valid = '0;
    s_last = '0;
    m_ready = 1'b0;

    #1;
    if (m_valid || s_ready != '0)
      fail("Outputs were not cleared immediately by asynchronous reset");

    repeat (2) @(posedge clk);

    @(negedge clk);
    rst_n = 1'b1;

    @(posedge clk);
    if (m_valid || s_ready != '0)
      fail("A stale beat appeared after reset release");

    // First four-way contention must select channel zero.
    @(negedge clk);
    s_valid = 4'b1111;
    s_last = 4'b1111;
    m_ready = 1'b1;

    for (int ch = 0; ch < N_CH; ch++) begin
      s_data[ch] = DATA_W'(32'h5100 + ch);
      expected_data[ch] = s_data[ch];
      expected_last[ch] = 1'b1;
    end

    for (int grant_no = 0; grant_no < N_CH; grant_no++) begin
      @(posedge clk);

      if (!m_valid)
        fail("No output valid during directed four-way contention");

      if ((grant_no == 0) && (m_grant != 2'd0))
        fail("Initial priority after reset was not channel 0");

      if (m_data !== s_data[m_grant] || !m_last)
        fail("Directed contention payload/last mismatch");

      if (s_ready != (4'b0001 << m_grant))
        fail("Directed contention accepted the wrong source");

      directed_grant = m_grant;

      @(negedge clk);
      s_valid[directed_grant] = 1'b0;
    end

    s_valid = '0;
    s_last = '0;

    // Sustained contention checks rotating service.
    @(negedge clk);
    s_valid = 4'b1111;
    s_last = 4'b1111;
    m_ready = 1'b1;

    for (int ch = 0; ch < N_CH; ch++) begin
      s_data[ch] = DATA_W'(32'h6200 + ch);
      expected_data[ch] = s_data[ch];
      expected_last[ch] = 1'b1;
    end

    begin
      int grant_count [N_CH];

      for (int ch = 0; ch < N_CH; ch++)
        grant_count[ch] = 0;

      for (int transfer_no = 0; transfer_no < 16; transfer_no++) begin
        @(posedge clk);

        if (!m_valid || !m_ready)
          fail("Bubble or missing transfer during sustained contention");

        if (s_ready != (4'b0001 << m_grant))
          fail("Sustained contention accepted an incorrect source");

        directed_grant = m_grant;
        grant_count[directed_grant]++;

        @(negedge clk);
        s_data[directed_grant] = s_data[directed_grant] + DATA_W'(1);
        expected_data[directed_grant] = s_data[directed_grant];

        if ((transfer_no % N_CH) == (N_CH - 1)) begin
          for (int ch = 0; ch < N_CH; ch++) begin
            if (grant_count[ch] != (transfer_no / N_CH) + 1)
              fail("A continuously pending channel exceeded the four-packet service bound");
          end
        end
      end

      for (int ch = 0; ch < N_CH; ch++) begin
        if (grant_count[ch] != 4)
          fail("Rotating-priority service was not balanced under contention");
      end
    end

    // Drain directed traffic.
    for (int drain_no = 0; drain_no < N_CH; drain_no++) begin
      @(posedge clk);

      if (!m_valid || !m_ready)
        fail("Unable to drain directed contention traffic");

      directed_grant = m_grant;

      @(negedge clk);
      s_valid[directed_grant] = 1'b0;
    end

    s_valid = '0;
    s_last = '0;

    // Seeded randomized traffic.
    for (int cycle = 0; cycle < TEST_CYCLES; cycle++) begin
      @(negedge clk);

      if (stall_count >= 12)
        m_ready = 1'b1;
      else
        m_ready = ($urandom_range(0, 3) != 0);

      for (int ch = 0; ch < N_CH; ch++) begin
        if (beats_left[ch] == 0) begin
          s_valid[ch] = 1'b0;
          s_last[ch] = 1'b0;

          if ($urandom_range(0, 3) != 0) begin
            beats_left[ch] = $urandom_range(1, 8);
            beat_pending[ch] = 1'b0;
          end
        end

        if ((beats_left[ch] > 0) && !beat_pending[ch]) begin
          s_valid[ch] = 1'b1;
          s_data[ch] = $urandom;
          s_last[ch] = (beats_left[ch] == 1);
          expected_data[ch] = s_data[ch];
          expected_last[ch] = s_last[ch];
          beat_pending[ch] = 1'b1;
        end
      end

      @(posedge clk);

      if (!rst_n) begin
        monitor_locked = 1'b0;
        monitor_owner = '0;
      end
      else begin
        if (m_ready)
          stall_count = 0;
        else
          stall_count++;

        if (count_ones(s_ready) > 1)
          fail("More than one source was accepted in one cycle");

        if (!m_valid && (s_ready != '0))
          fail("Source ready asserted while output valid was low");

        if (m_valid) begin
          if (!s_valid[m_grant])
            fail("Output valid asserted for a source that is not valid");

          if (m_data !== expected_data[m_grant])
            fail("Output data does not match the expected transaction scoreboard");

          if (m_last !== expected_last[m_grant])
            fail("Output last does not match the expected transaction scoreboard");

          if (m_data !== s_data[m_grant] || m_last !== s_last[m_grant])
            fail("Output payload does not match the live granted source");

          if (monitor_locked && (m_grant != monitor_owner))
            fail("Packet ownership changed before the last beat");

          if (m_ready) begin
            if (count_ones(s_ready) != 1)
              fail("Output transfer did not produce exactly one source handshake");

            if (!s_ready[m_grant])
              fail("Ready was asserted for a source other than the grant");
          end
          else begin
            if (s_ready != '0)
              fail("A source was accepted while output ready was low");
          end
        end

        if (m_valid && m_ready) begin
          accepted_beats++;

          if (m_last) begin
            accepted_packets++;
            monitor_locked = 1'b0;
          end
          else if (!monitor_locked) begin
            monitor_locked = 1'b1;
            monitor_owner = m_grant;
          end

          for (int ch = 0; ch < N_CH; ch++) begin
            if (s_ready[ch] && s_valid[ch]) begin
              if (s_last[ch]) begin
                beats_left[ch] = 0;
                beat_pending[ch] = 1'b0;
                s_valid[ch] = 1'b0;
                s_last[ch] = 1'b0;
              end
              else begin
                beats_left[ch]--;
                beat_pending[ch] = 1'b0;
              end
            end
          end
        end
      end
    end

    if (accepted_beats < 100)
      fail("Too few beats were accepted; randomized traffic was insufficient");

    if (accepted_packets < 20)
      fail("Too few packets completed");

    $display("----------------------------------------");
    $display("RANDOMIZED TEST PASS");
    $display("TB_RESULT PASS");
    $display("Seed:             %0d", seed);
    $display("Cycles:           %0d", TEST_CYCLES);
    $display("Accepted beats:   %0d", accepted_beats);
    $display("Completed packets:%0d", accepted_packets);
    $display("----------------------------------------");

    $finish;
  end

endmodule

`resetall
'''


SVA = r'''
`resetall
`timescale 1ns/1ps

/* verilator lint_off SYNCASYNCNET */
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

  logic lock_active;
  logic [1:0] lock_owner;
  int unsigned fairness_age [N_CH];
  bit contention_seen;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      contention_seen <= 1'b0;
      for (int i = 0; i < N_CH; i++)
        fairness_age[i] <= 0;
    end
    else begin
      if ((&s_valid) && (&s_last) && m_valid && m_ready)
        contention_seen <= 1'b1;

      if (!( (&s_valid) && (&s_last) )) begin
        for (int i = 0; i < N_CH; i++)
          fairness_age[i] <= 0;
      end
      else if (m_valid && m_ready) begin
        for (int i = 0; i < N_CH; i++) begin
          if (m_grant == 2'(i))
            fairness_age[i] <= 0;
          else begin
            assert (fairness_age[i] < 3)
              else $error("four-way contention fairness bound violated");
            fairness_age[i] <= fairness_age[i] + 1;
          end
        end
      end
    end
  end

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      lock_active <= 1'b0;
      lock_owner <= '0;
    end
    else if (m_valid && m_ready) begin
      if (m_last)
        lock_active <= 1'b0;
      else if (!lock_active) begin
        lock_active <= 1'b1;
        lock_owner <= m_grant;
      end
    end
  end

  property p_onehot_ready;
    @(posedge clk) disable iff (!rst_n) $onehot0(s_ready);
  endproperty

  a_onehot_ready: assert property (p_onehot_ready)
    else $error("more than one source ready");

  property p_no_ready_without_valid;
    @(posedge clk) disable iff (!rst_n) !m_valid |-> (s_ready == '0);
  endproperty

  a_no_ready_without_valid: assert property (p_no_ready_without_valid)
    else $error("ready asserted without output valid");

  property p_grant_valid;
    @(posedge clk) disable iff (!rst_n) m_valid |-> s_valid[m_grant];
  endproperty

  a_grant_valid: assert property (p_grant_valid)
    else $error("grant does not identify a valid source");

  property p_handshake_matches_grant;
    @(posedge clk) disable iff (!rst_n)
      (m_valid && m_ready) |-> (s_ready == ({{(N_CH-1){1'b0}},1'b1} << m_grant));
  endproperty

  a_handshake_matches_grant: assert property (p_handshake_matches_grant)
    else $error("handshake does not match grant");

  property p_payload_matches_source;
    @(posedge clk) disable iff (!rst_n)
      m_valid |-> ((m_data == s_data[m_grant]) && (m_last == s_last[m_grant]));
  endproperty

  a_payload_matches_source: assert property (p_payload_matches_source)
    else $error("output payload differs from selected source");

  property p_no_ready_while_stalled;
    @(posedge clk) disable iff (!rst_n)
      (m_valid && !m_ready) |-> (s_ready == '0);
  endproperty

  a_no_ready_while_stalled: assert property (p_no_ready_while_stalled)
    else $error("source ready asserted while output is stalled");

  property p_initial_contention_priority;
    @(posedge clk) disable iff (!rst_n)
      (!contention_seen && (&s_valid) && (&s_last) &&
       m_valid && m_ready) |-> (m_grant == 2'd0);
  endproperty

  a_initial_contention_priority: assert property (p_initial_contention_priority)
    else $error("initial four-way contention did not select channel zero");

  property p_stall_stable;
    @(posedge clk) disable iff (!rst_n)
      (m_valid && !m_ready) |=> (m_valid && $stable({m_data,m_last,m_grant}));
  endproperty

  a_stall_stable: assert property (p_stall_stable)
    else $error("output changed while stalled");

  property p_packet_owner;
    @(posedge clk) disable iff (!rst_n)
      (lock_active && m_valid) |-> (m_grant == lock_owner);
  endproperty

  a_packet_owner: assert property (p_packet_owner)
    else $error("packet owner changed before final accepted beat");

  generate
    for (genvar g = 0; g < N_CH; g++) begin : g_source_stability
      property p_source_stable_while_stalled;
        @(posedge clk) disable iff (!rst_n)
          (s_valid[g] && !s_ready[g]) |=>
            (s_valid[g] && $stable({s_data[g],s_last[g]}));
      endproperty

      a_source_stable_while_stalled:
        assert property (p_source_stable_while_stalled)
        else $error("source changed a stalled beat");
    end
  endgenerate

  property p_reset_outputs;
    @(posedge clk) (!rst_n) |-> ((s_ready == '0) && !m_valid);
  endproperty

  a_reset_outputs: assert property (p_reset_outputs)
    else $error("outputs active during reset");

endmodule
/* verilator lint_on SYNCASYNCNET */
`resetall
'''


README = """# Packet arbiter verification

Compile the DUT, tb_packet_arbiter.sv, and packet_arbiter_sva.sv with
Verilator 5.048 using --binary --timing --assert -j 4.

Run with +seed=<integer>. The self-checking testbench maintains expected
transactions per source, checks asynchronous active reset and bounded
rotating service, then runs seeded legal randomized traffic.
"""


def write_outputs():
    required_files = (
        "tb_packet_arbiter.sv",
        "packet_arbiter_sva.sv",
        "README.md",
    )

    successful_dirs = []
    errors = []

    for out_dir in OUTS:
        try:
            out_dir.mkdir(parents=True, exist_ok=True)

            (out_dir / "tb_packet_arbiter.sv").write_text(
                TB, encoding="utf-8"
            )
            (out_dir / "packet_arbiter_sva.sv").write_text(
                SVA, encoding="utf-8"
            )
            (out_dir / "README.md").write_text(
                README, encoding="utf-8"
            )

            for filename in required_files:
                output_file = out_dir / filename
                if not output_file.is_file() or output_file.stat().st_size == 0:
                    raise RuntimeError(
                        f"Required answer file missing or empty: {output_file}"
                    )

            successful_dirs.append(out_dir)
            print(f"Reference files written to {out_dir}", flush=True)

        except OSError as exc:
            errors.append(f"{out_dir}: {exc}")
            print(f"Could not write {out_dir}: {exc}", flush=True)

    # DOP's primary output is mandatory in the platform environment.
    # The VERIF_OUT fallback is only for local qualification, where /app
    # may not exist or may not be writable.
    primary = PLATFORM_OUT / "tb_packet_arbiter.sv"

    if PLATFORM_OUT not in successful_dirs:
        local_success = bool(env_out) and Path(env_out) in successful_dirs

        if not local_success:
            raise RuntimeError(
                f"DOP primary answer was not created: {primary}. "
                + "; ".join(errors)
            )

        print(
            "LOCAL QUALIFICATION FALLBACK: platform output path is unavailable.",
            flush=True,
        )

    elif not primary.is_file() or primary.stat().st_size == 0:
        raise RuntimeError(
            f"Platform primary answer was not created: {primary}"
        )

    print("GOLD GENERATION COMPLETE", flush=True)


if __name__ == "__main__":
    try:
        write_outputs()
    except Exception as exc:
        print(
            f"GOLD GENERATION FAILED: {exc}",
            file=sys.stderr,
            flush=True,
        )
        raise