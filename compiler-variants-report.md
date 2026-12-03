# BISICLES compiler and flag comparison: GCC vs Intel oneAPI on Cascade

*3 December 2026. Runs: PBS jobs 7988152 (GCC) and 7989427 (oneAPI), both on node `xd225v300`.*

## Summary

- **The Intel oneAPI build is faster than any GCC build.** oneAPI with its container-default flags runs the
  benchmark in 36.4 s, compared with 48.0 s for GCC defaults (1.32×) and 40.2 s for the best GCC flags (1.10×).
- **The fastest build overall is oneAPI with `-O3 -march=znver4 -fp-model=fast=2 -funroll-loops`:** 35.0 s,
  1.37× faster than GCC defaults.
- **Compiler flags matter much more for GCC than for oneAPI.** For GCC, `-O3 -march=znver4` gives 13% and
  `-Ofast` brings that to 19%. For oneAPI, every variant is within about 4% of the default.
- **All 10 builds produce the same answer to rounding level.** The largest relative L2 difference of any field
  against its baseline is below 1e-13, including GCC default against oneAPI default (1.4e-14). The AMR grids are
  identical in every case.

**Recommendation:** use the oneAPI container with `-O3 -march=znver4`, optionally with `-fp-model=fast=2`. If GCC
must be used, build with `-Ofast -march=znver4` (v3). On this case it is 19% faster than the GCC defaults and
gives the same results.

## Setup

| | GCC container | oneAPI container |
|---|---|---|
| Compilers | GCC / GFortran 16.2.0 | icpx / ifx 2026.2.0 |
| MPI | Open MPI 5.0.11 | Intel MPI 2021.19 |
| Default C++ / Fortran flags | `-fPIC -O2` / `-fPIC -O3 -funroll-loops` | `-fPIC -O2` / `-fPIC -O3` |
| Rank placement | Open MPI default (`--map-by core --bind-to core`) | `I_MPI_PIN_DOMAIN=core` |

- **Hardware:** one exclusive Cascade node with 2× AMD EPYC 9654 (Genoa / znver4) and SMT on. The job requested
  `ncpus=32`, which PBS provides as 16 whole physical cores.
- **Case:** MISMIP3D P075, L1L2 stress model, AMR to level 3, 40 time steps (to t = 5 a), 16 MPI ranks.
- **Method:** each of the 5 variants per compiler was run 3 times. The run order was rotated every repeat to spread
  any drift in node performance across the variants. The tables report wall-clock time for the whole `mpirun`
  call, startup and I/O included.
- **Accuracy check:** `compare_chk.py` compares every field on every AMR level of the final checkpoint (step 40)
  against the baseline. That covers 22 field components on 4 levels, 88 comparisons per pair.
- **Rank placement:**
  - **oneAPI:** the Intel MPI pin map shows rank *k* on CPUs `{k, 192+k}`, the two hyperthreads of physical core
    *k*. That is one rank per physical core, with no two ranks sharing a core.
  - **GCC:** placement was not printed for this run (`--report-bindings` was added afterwards). Open MPI's default
    of one rank per core, together with the whole-core allocation, means the GCC run should be placed the same way.

## Flag variants

| | GCC (C++ flags; Fortran adds `-funroll-loops -fallow-argument-mismatch`) | oneAPI (same for C++ and Fortran) |
|---|---|---|
| v0 | container default | container default |
| v1 | `-O3 -march=znver4` | `-O3 -march=znver4` |
| v2 | v1 + `-fno-math-errno -fno-trapping-math -fno-signed-zeros` | v1 + `-fp-model=precise` |
| v3 | `-Ofast -ffast-math -march=znver4` | v1 + `-fp-model=fast=2` |
| v4 | v3 + `-funroll-loops -fipa-pta -fprefetch-loop-arrays` | v3 + `-funroll-loops` |

All builds use `-fPIC`. The flag sets are not mirror images of each other because the two compilers start from
different places:
- **Intel already uses fast FP math by default** (`-fp-model=fast`), so oneAPI v2 goes the other way, to strict
  FP, as a reference point.
- **`-Ofast` is deprecated in icpx.** `-fp-model=fast=2` is the supported equivalent.
- **The oneAPI builds use `-march=znver4`, not `-x<CODE>`.** The `-x` flags make the executable refuse to run on
  non-Intel CPUs. `-march=znver4` produces AVX-512 code with both icpx and ifx (checked in the generated
  assembly).

## Run time

Median, minimum and maximum of 3 runs, in seconds. The speedup is relative to the GCC default build.

| compiler | variant | median | min | max | speedup vs GCC v0 |
|---|---|---:|---:|---:|---:|
| GCC | v0-default | 48.0 | 47.5 | 48.9 | 1.00× |
| GCC | v1-O3-znver4 | 42.4 | 41.7 | 42.6 | 1.13× |
| GCC | v2-O3-znver4-relaxedmath | 41.6 | 41.0 | 41.6 | 1.15× |
| GCC | v3-Ofast-znver4 | 40.4 | 39.9 | 40.6 | 1.19× |
| GCC | v4-Ofast-znver4-aggressive | 40.2 | 39.6 | 41.8 | 1.19× |
| oneAPI | v0-default | 36.4 | 36.4 | 36.7 | 1.32× |
| oneAPI | v1-O3-znver4 | 35.7 | 35.2 | 35.8 | 1.34× |
| oneAPI | v2-O3-znver4-precise | 37.1 | 36.8 | 39.2 | 1.29× |
| oneAPI | v3-O3-znver4-fast2 | 35.4 | 35.1 | 35.5 | 1.36× |
| oneAPI | v4-O3-znver4-fast2-unroll | 35.0 | 35.0 | 35.1 | 1.37× |

Most variants varied by about 1 s or less between repeats; two varied by 2.2–2.4 s. That makes these
differences meaningful:
- GCC defaults against GCC with `-march=znver4` (about 6 s)
- GCC against oneAPI (4–12 s)

These differences are within the run-to-run variation:
- GCC v3 against v4
- oneAPI v1, v3 and v4 against each other

Intel's strict-FP build (oneAPI v2) is only about 2% slower than its default.

## Accuracy

Worst relative L2 difference of the step-40 checkpoint against the baseline, over all fields and levels:

| comparison | worst rel. L2 | thickness | x-velocity | y-velocity | AMR grids |
|---|---:|---:|---:|---:|---|
| GCC v0 vs GCC v1 | 2.0e-14 | 8.6e-16 | 3.4e-15 | 2.0e-14 | identical |
| GCC v0 vs GCC v2 | 8.1e-14 | 8.6e-16 | 3.8e-15 | 8.1e-14 | identical |
| GCC v0 vs GCC v3 | 3.7e-14 | 9.0e-16 | 3.8e-15 | 3.7e-14 | identical |
| GCC v0 vs GCC v4 | 3.7e-14 | 9.0e-16 | 3.8e-15 | 3.7e-14 | identical |
| oneAPI v0 vs oneAPI v1 | 8.9e-14 | 8.3e-16 | 3.4e-15 | 8.9e-14 | identical |
| oneAPI v0 vs oneAPI v2 | 7.3e-14 | 8.3e-16 | 3.8e-15 | 7.3e-14 | identical |
| oneAPI v0 vs oneAPI v3 | 8.9e-14 | 8.0e-16 | 3.4e-15 | 8.9e-14 | identical |
| oneAPI v0 vs oneAPI v4 | 8.9e-14 | 8.0e-16 | 3.4e-15 | 8.9e-14 | identical |
| **GCC v0 vs oneAPI v0** | **1.4e-14** | 8.9e-16 | 3.4e-15 | 1.4e-14 | identical |

Every difference is at double-precision rounding level. The largest is always in the y-velocity, the smallest
velocity component in this problem. The ice-volume totals in the run logs (`pout.0`) also agree to every digit
printed. On this case, neither the aggressive FP flags (GCC `-Ofast`, Intel `fp-model=fast=2`) nor the change of
compiler moves the solution measurably.

## Caveats

- **The case is short and covers one configuration only:** 40 steps, AMR level 3, 16 ranks, one node. The FP
  differences may grow over long runs, and the speed ranking may change with more ranks, multiple nodes, deeper
  AMR or the SSA stress model. Repeat the comparison for the target production configuration before switching.
- **Both benchmarks ran on the same node (`xd225v300`), about an hour apart, not side by side.** The GCC and oneAPI
  comparison is therefore between separate jobs. Within each job, the variants were interleaved.
- **The times include MPI startup and checkpoint I/O,** which are the same for every variant and make the relative
  differences in compute time look smaller.
- **The gcc and oneapi containers build the same BISICLES and Chombo sources, with different PETSc and MPI
  stacks.** The speedup is for the whole toolchain, not the compiler alone.

## Reproducing

From the repository root:

```bash
B=$(qsub build-gcc-variants.pbs);    qsub -W depend=afterok:$B bench-gcc-variants.pbs
B=$(qsub build-oneapi-variants.pbs); qsub -W depend=afterok:$B bench-oneapi-variants.pbs
```

The flag sets are in `gcc-variants.sh` and `oneapi-variants.sh`. Results go to `results-gcc-variants/` and
`results-oneapi-variants/`: `timings.txt`, `compare.txt`, `worst.txt`, and per variant the final checkpoint,
`pout.0`, `run.out` and `flags.txt`.

Compute nodes have no `h5py`, so the checkpoint comparison was run on the login node:

```bash
uv run --no-project --with h5py --with numpy python compare_chk.py results-<compiler>-variants/v0-default results-<compiler>-variants/<variant>
```
