# Design Context — Four-Channel Packet Arbiter

The design is a four-channel packet stream arbiter with a default data width of 32 bits.

### Interface

The design uses ready/valid handshaking.

- Inputs: `clk`, `rst_n`, `s_valid`, `s_data`, `s_last`, `m_ready`
- Outputs: `s_ready`, `m_valid`, `m_data`, `m_last`, `m_grant`
- `rst_n` is an active-low asynchronous reset.
- `m_grant` identifies the selected input channel.
- A transfer occurs when valid and ready are both high at the active clock edge.

### Arbitration and packet handling

The arbiter uses round-robin arbitration. It selects an eligible requester according to its current priority.

Once a multi-beat packet starts, the selected channel retains ownership until its final beat is accepted. The `last` signal identifies the final beat.

Single-beat packets complete immediately when accepted.

The specification allows either ascending or descending priority rotation. Both behaviors must be accepted as correct.

### Verification background

Important scenarios include:

- Requests from all four channels.
- Simultaneous requests.
- Single-beat and multi-beat packets.
- Packet ownership and packet completion.
- Ready/valid handshaking and backpressure.
- Data and grant correctness.
- Reset during idle and active traffic.
- Back-to-back packets and sustained contention.
- Fairness and forward progress.

Verify externally observable behavior rather than relying on internal state encoding or implementation details.