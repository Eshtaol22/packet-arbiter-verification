`resetall
`timescale 1ns/1ps

module tb_sva_harness;
  localparam int DATA_W = 32;
  localparam int N_CH = 4;
  localparam int RUN_CYCLES = 1500;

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
  int beats_left [N_CH];
  bit beat_pending [N_CH];
  logic [1:0] selected;

  packet_rr_arbiter #(.DATA_W(DATA_W), .N_CH(N_CH)) dut (
    .clk(clk), .rst_n(rst_n),
    .s_valid(s_valid), .s_ready(s_ready),
    .s_data(s_data), .s_last(s_last),
    .m_valid(m_valid), .m_ready(m_ready),
    .m_data(m_data), .m_last(m_last), .m_grant(m_grant)
  );

  packet_arbiter_sva #(.DATA_W(DATA_W), .N_CH(N_CH)) sva_inst (
    .clk(clk), .rst_n(rst_n),
    .s_valid(s_valid), .s_ready(s_ready),
    .s_data(s_data), .s_last(s_last),
    .m_valid(m_valid), .m_ready(m_ready),
    .m_data(m_data), .m_last(m_last), .m_grant(m_grant)
  );

  initial clk = 1'b0;
  always #5 clk = ~clk;

  initial begin
    rst_n = 1'b0;
    s_valid = '0;
    s_data = '0;
    s_last = '0;
    m_ready = 1'b0;
    seed = 32'd1;
    if (!$value$plusargs("seed=%d", seed))
      seed = 32'd1;
    void'($urandom(seed));
    stall_count = 0;
    selected = '0;
    for (int i = 0; i < N_CH; i++) begin
      beats_left[i] = 0;
      beat_pending[i] = 1'b0;
    end

    repeat (4) @(posedge clk);
    @(negedge clk);
    rst_n = 1'b1;

    // Directed legal all-channel contention for fairness assertions.
    @(negedge clk);
    s_valid = '1;
    s_last = '1;
    m_ready = 1'b1;
    for (int i = 0; i < N_CH; i++)
      s_data[i] = DATA_W'(32'h4400 + i);

    for (int n = 0; n < 16; n++) begin
      @(posedge clk);
      if (!m_valid)
        $fatal(1, "SVA harness: missing valid during contention");
      selected = m_grant;
      @(negedge clk);
      s_data[selected] = s_data[selected] + DATA_W'(1);
    end

    // Drain one remaining beat per source without withdrawing a stalled beat.
    for (int n = 0; n < N_CH; n++) begin
      @(posedge clk);
      if (!m_valid)
        $fatal(1, "SVA harness: unable to drain contention");
      selected = m_grant;
      @(negedge clk);
      s_valid[selected] = 1'b0;
    end
    s_valid = '0;
    s_last = '0;

    // Seeded legal source traffic with packets of 1..8 beats.
    for (int cycle = 0; cycle < RUN_CYCLES; cycle++) begin
      @(negedge clk);
      if (stall_count >= 12)
        m_ready = 1'b1;
      else
        m_ready = ($urandom_range(0, 3) != 0);

      for (int ch = 0; ch < N_CH; ch++) begin
        if (beats_left[ch] == 0) begin
          s_valid[ch] = 1'b0;
          s_last[ch] = 1'b0;
          if ($urandom_range(0, 3) != 0)
            beats_left[ch] = $urandom_range(1, 8);
        end
        if ((beats_left[ch] > 0) && !beat_pending[ch]) begin
          s_valid[ch] = 1'b1;
          s_data[ch] = $urandom;
          s_last[ch] = (beats_left[ch] == 1);
          beat_pending[ch] = 1'b1;
        end
      end

      @(posedge clk);
      if (m_ready)
        stall_count = 0;
      else
        stall_count++;

      if (m_valid && m_ready) begin
        for (int ch = 0; ch < N_CH; ch++) begin
          if (s_ready[ch] && s_valid[ch]) begin
            if (s_last[ch]) begin
              beats_left[ch] = 0;
              beat_pending[ch] = 1'b0;
              s_valid[ch] = 1'b0;
              s_last[ch] = 1'b0;
            end else begin
              beats_left[ch]--;
              beat_pending[ch] = 1'b0;
            end
          end
        end
      end
    end

    $display("SVA_HARNESS PASS seed=%0d", seed);
    $finish;
  end
endmodule

`resetall
