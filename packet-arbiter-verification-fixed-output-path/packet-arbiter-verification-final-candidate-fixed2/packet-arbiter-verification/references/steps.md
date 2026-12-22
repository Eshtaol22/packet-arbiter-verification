# Reference engineering notes

## A. Idea
Verify a four-input, one-output packet stream arbiter. The solver must build
an independent transaction-oriented testbench and concurrent SVA. The
verification must accept either permitted round-robin direction and must not
compare the DUT cycle-by-cycle against the reference RTL.

## B. Requirements and bug-to-spec table
| Requirement | Implemented negative example | Detection mechanism |
|---|---|---|
| Output data and last match the granted source | `naive_wrong_data`, `naive_wrong_last` | Directed contention and randomized payload checks |
| Packet owner remains selected until accepted last | `naive_no_packet_lock`, `naive_early_unlock`, `mutant_unlock_on_nonlast` | Packet-owner SVA and randomized multi-beat traffic |
| One source accepted per cycle | `naive_multi_ready` | `$onehot0(s_ready)` SVA and scoreboard |
| No input accepted while output is stalled | `naive_accept_when_stalled`, `mutant_ready_ignores_backpressure` | Handshake checks and SVA |
| Reset pointer starts at channel 0 | `naive_bad_reset_pointer`, `mutant_reset_pointer_one` | Directed simultaneous request immediately after reset |
| All channels receive rotating service | `naive_fixed_priority`, `naive_drop_channel3`, `mutant_priority_skip` | Sustained four-way contention; no fixed direction assumption |
| Payload remains stable while stalled | Exercised by seeded output backpressure | Output-stability SVA |
| Source holds a beat until accepted | Legal constrained-random source driver | Per-source stability SVA |
| Randomized legal traffic | All designs | Ten reproducible seeds for correct implementations |

## C. Correct alternatives
| Alternative | Permitted difference |
|---|---|
| `alt_reverse_priority.sv` | Uses descending rather than ascending channel-number rotation. Both directions are explicitly permitted. |
| `alt_forbidden_length.sv` | Changes its next-priority choice only after a packet longer than eight beats, which is outside the legal input protocol. |

The checker does not compare the selected channel to a gold grant sequence.
It checks initial channel-0 priority, packet integrity, and balanced service
under sustained four-way contention.

## D. Anti-cheat sanity note
A lockstep gold-output comparison would reject the reverse-priority
alternative even though its behavior is legal. The second alternative agrees
with the gold on all legal packet lengths and diverges only after an illegal
packet longer than eight beats.

## E. Seed and runtime log
The local runner uses ten fixed, distinct seeds for the gold design and both
correct alternatives. It also compiles and tests all ten naive designs and
five single-edit mutants. Actual build/run times and pass/fail results must be
taken from the user's local Docker run; no results are pre-filled here.
