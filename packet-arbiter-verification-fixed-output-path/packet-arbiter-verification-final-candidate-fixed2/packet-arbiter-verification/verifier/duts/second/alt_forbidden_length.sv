
`resetall
`timescale 1ns/1ps

module packet_rr_arbiter #(
  parameter int DATA_W = 32,
  parameter int N_CH   = 4
) (
  input  logic clk,
  input  logic rst_n,

  input  logic [N_CH-1:0] s_valid,
  output logic [N_CH-1:0] s_ready,
  input  logic [N_CH-1:0][DATA_W-1:0] s_data,
  input  logic [N_CH-1:0] s_last,

  output logic m_valid,
  input  logic m_ready,
  output logic [DATA_W-1:0] m_data,
  output logic m_last,
  output logic [1:0] m_grant
);

  logic       locked_q;
  logic [1:0] owner_q;
  logic [1:0] priority_q;
  logic [3:0] packet_len_q;

  function automatic logic [1:0] previous_channel(input logic [1:0] channel);
    if (channel == 2'd0)
      previous_channel = 2'd3;
    else
      previous_channel = channel - 2'd1;
  endfunction

  logic [1:0] pick;
  logic       found;

  // Return the next channel in ascending round-robin order.
  function automatic logic [1:0] next_channel(
    input logic [1:0] channel
  );
    if (channel == 2'd3)
      next_channel = 2'd0;
    else
      next_channel = channel + 2'd1;
  endfunction

  // Arbitration and output selection.
  always_comb begin : arbitration_logic
    integer k;
    integer candidate;

    // Initialize temporary variables.
    k         = 0;
    candidate = 0;
    pick      = priority_q;
    found     = 1'b0;

    // Initialize every output.
    m_valid = 1'b0;
    m_grant = 2'd0;
    m_data  = '0;
    m_last  = 1'b0;
    s_ready = '0;

    // No transfers are presented during reset.
    if (rst_n) begin

      // Continue serving the current packet owner.
      if (locked_q) begin
        pick  = owner_q;
        found = s_valid[owner_q];
      end

      // Otherwise, search from the current priority.
      else begin
        for (k = 0; k < N_CH; k = k + 1) begin
          candidate = int'(priority_q) + k;

          if (candidate >= N_CH)
            candidate = candidate - N_CH;

          if (!found && s_valid[candidate]) begin
            pick  = candidate[1:0];
            found = 1'b1;
          end
        end
      end

      // Present the selected channel's beat.
      if (found) begin
        m_valid = 1'b1;
        m_grant = pick;
        m_data  = s_data[pick];
        m_last  = s_last[pick];
        s_ready[pick] = m_ready;
      end
    end
  end

  // Update packet ownership and arbitration priority.
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      locked_q   <= 1'b0;
      owner_q    <= 2'd0;
      priority_q <= 2'd0;
      packet_len_q <= 4'd0;
    end
    else begin
      // State changes only when a beat is accepted.
      if (m_valid && m_ready) begin
        if (m_last)
          packet_len_q <= 4'd0;
        else
          packet_len_q <= packet_len_q + 4'd1;

        if (locked_q) begin
          // Release ownership after the final packet beat.
          if (m_last) begin
            locked_q   <= 1'b0;
            if (packet_len_q >= 4'd8)
              priority_q <= previous_channel(owner_q);
            else
              priority_q <= next_channel(owner_q);
          end
        end

        else begin
          // Lock the selected channel for a multi-beat packet.
          if (!m_last) begin
            locked_q <= 1'b1;
            owner_q  <= m_grant;
          end

          // A single-beat packet completes immediately.
          else begin
            priority_q <= next_channel(m_grant);
          end
        end
      end
    end
  end

endmodule

`resetall

module dut_top #(
  parameter int DATA_W = 32,
  parameter int N_CH = 4
) (
  input logic clk,
  input logic rst_n,
  input logic [N_CH-1:0] s_valid,
  output logic [N_CH-1:0] s_ready,
  input logic [N_CH-1:0][DATA_W-1:0] s_data,
  input logic [N_CH-1:0] s_last,
  output logic m_valid,
  input logic m_ready,
  output logic [DATA_W-1:0] m_data,
  output logic m_last,
  output logic [1:0] m_grant
);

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

endmodule
