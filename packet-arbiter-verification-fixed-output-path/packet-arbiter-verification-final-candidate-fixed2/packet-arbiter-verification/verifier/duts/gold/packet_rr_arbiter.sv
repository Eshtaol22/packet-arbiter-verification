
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

  // Remember the selected channel during output backpressure.
  logic       stalled_q;
  logic [1:0] stalled_owner_q;

  logic [1:0] pick;
  logic       found;

  function automatic logic [1:0] next_channel(input logic [1:0] channel);
    if (channel == 2'd3)
      next_channel = 2'd0;
    else
      next_channel = channel + 2'd1;
  endfunction

  always_comb begin : arbitration_logic
    integer k;
    integer candidate;

    k = 0;
    candidate = 0;

    pick = priority_q;
    found = 0;

    m_valid = 0;
    m_grant = 0;
    m_data = '0;
    m_last = 0;
    s_ready = '0;

    if (rst_n) begin
      if (locked_q) begin
        pick = owner_q;
        found = s_valid[owner_q];
      end
      else if (stalled_q) begin
        pick = stalled_owner_q;
        found = s_valid[stalled_owner_q];
      end
      else begin
        for (k = 0; k < N_CH; k = k + 1) begin
          candidate = int'(priority_q) + k;
          if (candidate >= N_CH)
            candidate = candidate - N_CH;

          if (!found && s_valid[candidate]) begin
            pick = candidate[1:0];
            found = 1;
          end
        end
      end

      if (found) begin
        m_valid = 1;
        m_grant = pick;
        m_data = s_data[pick];
        m_last = s_last[pick];
        s_ready[pick] = m_ready;
      end
    end
  end

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      locked_q <= 0;
      owner_q <= 0;
      priority_q <= 0;

      stalled_q <= 0;
      stalled_owner_q <= 0;
    end
    else begin

      // Hold the selected channel while the output is stalled.
      if (m_valid && !m_ready) begin
        stalled_q <= 1;
        stalled_owner_q <= m_grant;
      end
      else if (m_valid && m_ready) begin
        stalled_q <= 0;
      end

      // Update packet ownership and round-robin priority
      // only when an output beat is accepted.
      if (m_valid && m_ready) begin
        if (locked_q) begin
          if (m_last) begin
            locked_q <= 0;
            priority_q <= next_channel(owner_q);
          end
        end
        else begin
          if (!m_last) begin
            locked_q <= 1;
            owner_q <= m_grant;
          end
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
