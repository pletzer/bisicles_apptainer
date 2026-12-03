# Compiler-flag variants for the oneapi container (icpx/ifx 2026.2), sourced by the
# build jobs. Ordered from conservative to aggressive. All target AMD Genoa (znver4).
# Notes:
#  - Use -march=znver4, NOT -x<CODE> (e.g. -xCORE-AVX512): -x adds an Intel-CPU check
#    and the executable refuses to run on AMD. -march=znver4 emits AVX-512 (zmm) code
#    with both icpx and ifx.
#  - Intel compilers default to -fp-model=fast (value-unsafe FP opts already on at -O2),
#    so v2 tests the opposite direction (precise) as an accuracy/speed reference.
#  - -Ofast is deprecated in icpx; -fp-model=fast=2 is the aggressive-FP equivalent.
#  - Keep -fPIC (Chombo/BISICLES build shared-style objects).
VARIANTS=(v0-default v1-O3-znver4 v2-O3-znver4-precise v3-O3-znver4-fast2 v4-O3-znver4-fast2-unroll)
declare -A CXXF FCF

CXXF[v0-default]=""        # empty = container default (cxxoptflags -fPIC -O2 / foptflags -fPIC -O3)
FCF[v0-default]=""

CXXF[v1-O3-znver4]="-fPIC -O3 -march=znver4"
FCF[v1-O3-znver4]="-fPIC -O3 -march=znver4"

CXXF[v2-O3-znver4-precise]="-fPIC -O3 -march=znver4 -fp-model=precise"
FCF[v2-O3-znver4-precise]="-fPIC -O3 -march=znver4 -fp-model=precise"

CXXF[v3-O3-znver4-fast2]="-fPIC -O3 -march=znver4 -fp-model=fast=2"
FCF[v3-O3-znver4-fast2]="-fPIC -O3 -march=znver4 -fp-model=fast=2"

CXXF[v4-O3-znver4-fast2-unroll]="-fPIC -O3 -march=znver4 -fp-model=fast=2 -funroll-loops"
FCF[v4-O3-znver4-fast2-unroll]="-fPIC -O3 -march=znver4 -fp-model=fast=2 -funroll-loops"
