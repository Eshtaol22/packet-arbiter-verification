
#!/usr/bin/env python3
"""Local qualification runner for the packet-arbiter verification task."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

SEEDS = [
    12345, 67890, 20261208, 314159, 271828,
    424242, 8675309, 11235813, 20261209, 987654321
]


def run(cmd, cwd=None, timeout=180, env=None):
    return subprocess.run(
        cmd,
        cwd=cwd,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=timeout,
        env=env
    )


def build(verilator, dut, sva, bench, top, obj, cwd):
    cmd = [
        verilator, "--binary", "--timing", "--assert", "-j", "2",
        "-Wall", "-Wno-fatal", "--top-module", top,
        "--Mdir", str(obj), str(dut), str(sva), str(bench)
    ]
    return run(cmd, cwd=cwd, timeout=180)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[1]
    )
    args = ap.parse_args()
    root = args.root.resolve()

    verilator = shutil.which("verilator")
    if not verilator:
        print("QUALIFICATION FAIL: verilator was not found")
        return 2

    version = run([verilator, "--version"])
    print(version.stdout.strip())

    if "5.048" not in version.stdout:
        print("QUALIFICATION FAIL: this task requires Verilator 5.048")
        return 2

    with tempfile.TemporaryDirectory(prefix="packet_arbiter_qual_") as td:
        work = Path(td)
        verif = work / "verif"

        env = os.environ.copy()
        env["VERIF_OUT"] = str(verif)

        gen = run(
            [sys.executable, str(root / "references" / "gold.py")],
            env=env
        )
        print(gen.stdout, end="")

        if gen.returncode:
            print(gen.stdout)
            return 2

        tb = verif / "tb_packet_arbiter.sv"
        sva = verif / "packet_arbiter_sva.sv"
        harness = root / "verifier" / "harness" / "tb_sva_harness.sv"

        if not tb.exists() or not sva.exists() or not harness.exists():
            print(
                "QUALIFICATION FAIL: reference generator or standalone "
                "harness omitted required files"
            )
            return 2

        designs = [
            (
                "gold",
                root / "environment" / "rtl" / "packet_rr_arbiter.sv",
                "correct"
            )
        ]

        for p in sorted(
            (root / "verifier" / "duts" / "second").glob("*.sv")
        ):
            designs.append((p.stem, p, "correct"))

        for category in ("naive", "mutants"):
            for p in sorted(
                (root / "verifier" / "duts" / category).glob("*.sv")
            ):
                designs.append((p.stem, p, "wrong"))

        expected = 18
        if len(designs) != expected:
            print(
                f"QUALIFICATION FAIL: expected {expected} DUTs, "
                f"found {len(designs)}"
            )
            return 2

        failures = []
        started = time.monotonic()

        # Compile all standalone SVA executables concurrently.
        print("[BUILD] Compiling standalone SVA executables in parallel...")

        def compile_sva(item):
            index, name, dut, kind = item
            obj = work / f"sva_obj_{index}"

            result = build(
                verilator,
                dut,
                sva,
                harness,
                "tb_sva_harness",
                obj,
                root
            )

            return index, result

        with ThreadPoolExecutor(max_workers=3) as pool:
            futures = [
                pool.submit(
                    compile_sva,
                    (index, name, dut, kind)
                )
                for index, (name, dut, kind)
                in enumerate(designs, 1)
            ]

            sva_builds = dict(
                future.result() for future in futures
            )

        # Run the compiled SVA tests and scoreboard tests.
        for index, (name, dut, kind) in enumerate(designs, 1):

            sva_obj = work / f"sva_obj_{index}"
            sva_build = sva_builds[index]

            if sva_build.returncode:
                print(
                    f"[SVA BUILD FAIL] {name}\n"
                    f"{sva_build.stdout[-5000:]}"
                )
                failures.append(
                    f"{name}: standalone SVA harness did not compile"
                )
                continue

            sva_exe = sva_obj / "Vtb_sva_harness"

            if kind == "correct":
                for seed in SEEDS:
                    tested = run(
                        [str(sva_exe), f"+seed={seed}"],
                        cwd=root,
                        timeout=20
                    )

                    if (
                        tested.returncode
                        or "SVA_HARNESS PASS" not in tested.stdout
                    ):
                        print(
                            f"[CORRECT SVA FAIL] {name}, seed={seed}\n"
                            f"{tested.stdout[-5000:]}"
                        )
                        failures.append(
                            f"{name}: correct design failed standalone SVA"
                        )
                        break
                else:
                    print(
                        f"[SVA CORRECT] {name}: "
                        f"{len(SEEDS)}/{len(SEEDS)} seeds passed"
                    )

            else:
                tested = run(
                    [str(sva_exe), f"+seed={SEEDS[0]}"],
                    cwd=root,
                    timeout=20
                )

                if tested.returncode:
                    print(f"[SVA KILLED] {name}")
                else:
                    print(
                        f"[SVA SURVIVED] {name}\n"
                        f"{tested.stdout[-3000:]}"
                    )
                    failures.append(
                        f"{name}: incorrect design survived standalone SVA"
                    )

            # Compile and run the complete scoreboard for each correct DUT.
            if kind == "correct":
                tb_obj = work / f"tb_obj_{index}"

                tb_build = build(
                    verilator,
                    dut,
                    sva,
                    tb,
                    "tb_packet_arbiter",
                    tb_obj,
                    root
                )

                if tb_build.returncode:
                    print(
                        f"[TB BUILD FAIL] {name}\n"
                        f"{tb_build.stdout[-5000:]}"
                    )
                    failures.append(
                        f"{name}: scoreboard testbench did not compile"
                    )
                    continue

                tb_exe = tb_obj / "Vtb_packet_arbiter"

                for seed in SEEDS:
                    tested = run(
                        [str(tb_exe), f"+seed={seed}"],
                        cwd=root,
                        timeout=20
                    )

                    if (
                        tested.returncode
                        or "TB_RESULT PASS" not in tested.stdout
                    ):
                        print(
                            f"[CORRECT TB FAIL] {name}, seed={seed}\n"
                            f"{tested.stdout[-5000:]}"
                        )
                        failures.append(
                            f"{name}: correct design failed scoreboard testbench"
                        )
                        break
                else:
                    print(
                        f"[SCOREBOARD] {name}: "
                        f"{len(SEEDS)}/{len(SEEDS)} seeds passed"
                    )

        elapsed = time.monotonic() - started
        print(f"Qualification wall time: {elapsed:.2f}s")

        if elapsed > 180:
            failures.append(
                "full grading wall time exceeded 180 seconds"
            )

        if failures:
            print("QUALIFICATION FAIL")
            for item in failures:
                print(" - " + item)
            return 1

        print("QUALIFICATION PASS")
        print(
            "Gold and both legal alternatives passed ten seeds in both "
            "harnesses; all 15 incorrect designs were rejected by "
            "standalone SVA."
        )
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
