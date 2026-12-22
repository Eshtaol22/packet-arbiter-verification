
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
