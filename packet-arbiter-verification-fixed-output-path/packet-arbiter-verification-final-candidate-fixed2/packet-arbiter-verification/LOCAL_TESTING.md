# Local qualification on Windows with Docker Desktop

Open PowerShell in the project root (the directory containing `environment`,
`references`, and `verifier`).

Build the pinned Verilator 5.048 image:

```powershell
docker build -t packet-arbiter-env -f environment/Dockerfile environment
```

Confirm the simulator version:

```powershell
docker run --rm packet-arbiter-env verilator --version
```

Run the complete local qualification from the project root:

```powershell
docker run --rm -v "${PWD}:/work" -w /work/environment packet-arbiter-env make grade-local
```

The grader compiles the reference testbench against the gold RTL, both legal
alternatives, ten naive designs, and five single-edit mutants. Gold and legal
alternatives are run with ten seeds. Negative designs must compile and then be
rejected by the verification environment.

A successful run must end with `QUALIFICATION PASS`. Any `SURVIVED`,
`CORRECT DUT FAIL`, build failure, or runtime-budget failure means the package
is not qualified. Do not submit until the complete command passes.

The task requires Verilator 5.048. The Dockerfile pins that release from the
official Verilator source repository. The initial image build can take several
minutes because Verilator is compiled from source.
