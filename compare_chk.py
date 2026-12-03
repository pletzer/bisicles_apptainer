#!/usr/bin/env python3
"""Compare two BISICLES/Chombo checkpoint files field by field.

Usage: compare_chk.py DIR_A DIR_B   (each holding one chk.*.hdf5 and pout.0)

Boxes are matched by their index range (the order in which boxes are written
depends on the processor count), ghost cells are dropped, and for every
level/field/component the max abs difference, the max |value| and the
relative L2 difference are printed. Grids that differ between the two runs
(AMR regridding that diverged) are reported, and only common boxes are compared.
"""
import glob
import os
import re
import sys

import h5py
import numpy as np


def load_level(grp):
    """Return {field: (ncomp, ghost, {box: array[ncomp, nx, ny]})} for a level group."""
    boxes = grp["boxes"][()]
    names = boxes.dtype.names                       # lo_i, lo_j, hi_i, hi_j
    dim = len(names) // 2
    fields = {}
    for key in grp.keys():
        if not key.endswith(":datatype=0"):
            continue
        name = key[: -len(":datatype=0")]
        data = grp[key][()]
        offs = grp[name + ":offsets=0"][()]
        attrs = grp[name + "_attributes"].attrs
        ncomp = int(attrs["comps"])
        g = attrs["outputGhost"] if "outputGhost" in attrs else attrs.get("ghost")
        ghost = tuple(int(g[n]) for n in g.dtype.names) if g is not None else (0,) * dim
        per_box = {}
        for b, box in enumerate(boxes):
            lo = [int(box[names[d]]) for d in range(dim)]
            hi = [int(box[names[dim + d]]) for d in range(dim)]
            shape = [hi[d] - lo[d] + 1 + 2 * ghost[d] for d in range(dim)]
            chunk = data[offs[b]: offs[b + 1]]
            # Chombo FAB layout: component-major, x fastest (Fortran order)
            arr = chunk.reshape([ncomp] + shape[::-1])          # [comp, y, x]
            sl = (slice(None),) + tuple(slice(ghost[d], ghost[d] + hi[d] - lo[d] + 1)
                                        for d in reversed(range(dim)))
            per_box[tuple(lo + hi)] = arr[sl]
        fields[name] = (ncomp, per_box)
    return fields


def comp_names(f, name, ncomp):
    a = f.attrs
    out = []
    for c in range(ncomp):
        k = f"{name}component_{c}"
        out.append(a[k].decode() if k in a and isinstance(a[k], bytes) else str(a.get(k, c)))
    return out


def pout_summary(path):
    """Last time/step line and any ice-volume diagnostic from pout.0."""
    lines = open(path, errors="replace").read().splitlines()
    pick = [l for l in lines if re.search(r"AmrIce::advance.*step|Step +\d+|volume|Volume|grounded", l)]
    return pick[-4:]


def main(a_dir, b_dir):
    fa = h5py.File(sorted(glob.glob(os.path.join(a_dir, "chk.*.hdf5")))[-1], "r")
    fb = h5py.File(sorted(glob.glob(os.path.join(b_dir, "chk.*.hdf5")))[-1], "r")
    la, lb = os.path.basename(a_dir), os.path.basename(b_dir)
    print(f"\n==================== {la}  vs  {lb} ====================")
    for tag, f in ((la, fa), (lb, fb)):
        print(f"{tag:14s} step={f.attrs.get('step', '?')} time={f.attrs.get('time', '?')} "
              f"finest_level={f.attrs.get('finest_level', '?')}")
    nlev = min(int(fa.attrs.get("finest_level", 0)), int(fb.attrs.get("finest_level", 0))) + 1
    worst = 0.0
    print(f"{'level':>5} {'field/component':36s} {'max|a|':>11} {'max|a-b|':>11} {'rel L2':>10}  boxes")
    for lev in range(nlev):
        A = load_level(fa[f"level_{lev}"])
        B = load_level(fb[f"level_{lev}"])
        for name in sorted(set(A) & set(B)):
            ncomp, ba = A[name]
            _, bb = B[name]
            common = sorted(set(ba) & set(bb))
            note = "same" if set(ba) == set(bb) else f"{len(common)} common / {len(ba)} vs {len(bb)}"
            if not common:
                print(f"{lev:5d} {name:36s} {'':>11} {'':>11} {'':>10}  grids differ, nothing in common")
                continue
            xa = np.concatenate([ba[k].reshape(ncomp, -1) for k in common], axis=1)
            xb = np.concatenate([bb[k].reshape(ncomp, -1) for k in common], axis=1)
            for c, cname in enumerate(comp_names(fa, name, ncomp)):
                a, b = xa[c], xb[c]
                amax = np.max(np.abs(a))
                dmax = np.max(np.abs(a - b))
                rel = np.linalg.norm(a - b) / np.linalg.norm(a) if np.linalg.norm(a) > 0 else 0.0
                worst = max(worst, rel)
                label = name if ncomp == 1 else f"{name}[{cname}]"
                print(f"{lev:5d} {label[:36]:36s} {amax:11.4e} {dmax:11.4e} {rel:10.2e}  {note}")
    print(f"worst relative L2 difference: {worst:.2e}")
    for tag, d in ((la, a_dir), (lb, b_dir)):
        print(f"--- {tag} pout.0 (last diagnostics)")
        for l in pout_summary(os.path.join(d, "pout.0")):
            print("   ", l.strip()[:160])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
