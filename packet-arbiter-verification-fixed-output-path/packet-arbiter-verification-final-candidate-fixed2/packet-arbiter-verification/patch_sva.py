from pathlib import Path

p = Path("references/gold.py")
s = p.read_text(encoding="utf-8")

anchor = '(OUT / "tb_packet_arbiter.sv").write_text(TB)'

if anchor not in s:
    raise SystemExit("ERROR: Could not find insertion point in gold.py")

patch = r'''
# Additional qualification assertions.
SVA = SVA.replace(
"  logic [1:0] lock_owner;",
"""  logic [1:0] lock_owner;
  int unsigned fairness_age [N_CH];
  bit contention_seen;"""
)

SVA = SVA.replace(
"  property p_stall_stable;",
"""  property p_no_ready_while_stalled;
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
  a_initial_contention_priority:
    assert property (p_initial_contention_priority)
    else $error("initial four-way contention did not select channel zero");

  property p_stall_stable;"""
)

SVA = SVA.replace(
"  always_ff @(posedge clk or negedge rst_n) begin\n    if (!rst_n) begin\n      lock_active <= 1'b0;",
"""  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      contention_seen <= 1'b0;
      for (int i = 0; i < N_CH; i++)
        fairness_age[i] <= 0;
    end else begin
      if ((&s_valid) && (&s_last) && m_valid && m_ready)
        contention_seen <= 1'b1;

      if (!( (&s_valid) && (&s_last) )) begin
        for (int i = 0; i < N_CH; i++)
          fairness_age[i] <= 0;
      end else if (m_valid && m_ready) begin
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
      lock_active <= 1'b0;"""
)

end_anchor = "endmodule\n/* verilator lint_on SYNCASYNCNET */"

if end_anchor not in SVA:
    raise SystemExit("ERROR: Could not find SVA module ending")

'''
p.write_text(s.replace(anchor, patch + "\n" + anchor), encoding="utf-8")
print("PATCH PASS: added stall, initial priority, and fairness assertions")