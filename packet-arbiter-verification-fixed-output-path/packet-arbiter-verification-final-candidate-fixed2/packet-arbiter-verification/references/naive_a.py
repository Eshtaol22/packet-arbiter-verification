
#!/usr/bin/env python3
"""Common mistake A: missing output stability assertion."""

import os
import re
from pathlib import Path

# Use the same output directory as the golden generator.
OUT = Path(os.environ.get("VERIF_OUT", "/app/data/verif"))
OUT.mkdir(parents=True, exist_ok=True)

# Import the golden generator. It creates the complete reference files.
# gold.py must remain in the same references folder.
import gold

# Start with the complete golden verification sources.
TB = gold.TB
SVA = gold.SVA
README = gold.README

# Intentionally remove only the output-stability assertion.
pattern = (
    r"\n  property p_stall_stable;"
    r".*?"
    r"\n    else \$error\(\"output changed while stalled\"\);"
)

SVA, removed = re.subn(pattern, "", SVA, count=1, flags=re.DOTALL)

if removed != 1:
    raise SystemExit(
        "ERROR: Could not find and remove the output-stability assertion."
    )

# Write the intentionally incomplete verification solution.
(OUT / "tb_packet_arbiter.sv").write_text(TB)
(OUT / "packet_arbiter_sva.sv").write_text(SVA)
(OUT / "README.md").write_text(README)

print(f"Naive A files written to {OUT}")
print("Intentional mistake: output stability during backpressure is not checked.")
