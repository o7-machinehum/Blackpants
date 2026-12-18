"""Reproduce the independent one-bay perturbation study in charge-sense.md.

Use ngspice 47, Python 3.10+ and NumPy 2. The model is an external input.
All voltage steps are for simulation only. No hardware is accessed.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from hashlib import sha256
from itertools import product
from pathlib import Path
import random
import subprocess
import tempfile

import numpy as np

MODEL = "56bf145104fe0d1d3978efdd8391be2a4419d8819ce32312c4e71e75baa067b1"
TRANSITIONS = (
    (4.1, -4.2, 0.44),
    (0, -4.2, 0),
    (0, 4.2, 0),
    (-4.2, 4.2, 0.44),
    (0, 3, 0.44),
    (3.9, -4.2, 0),
)


@dataclass(frozen=True)
class Case:
    start: float
    final: float
    amps: float
    contact: float
    cell_nh: int
    line_nh: int
    line_r: float
    shunt_uf: int
    output_uf: float
    damp_r: float
    damp_uf: float
    local_uf: float
    local_r: float
    edge_ns: int
    supply: float
    high_ratio: bool
    step_ns: int = 4
    tail_us: int = 32
    c_nf: float = 1
    temp: int = 25
    leak_ua: float = 0


def base(index):
    pick = random.Random(2 * index + 523).choice
    start, final, amps = TRANSITIONS[index % len(TRANSITIONS)]
    return Case(
        start,
        final,
        amps,
        pick([0.055, 0.082, 0.15, 0.3]),
        pick([20, 80, 200, 400]),
        pick([8, 40, 100, 200]),
        pick([0.01, 0.1, 0.3]),
        pick([9, 13, 23, 31]),
        pick([2.5, 6, 10]),
        pick([0.18, 0.22]),
        pick([4, 10]),
        pick([0.08, 0.12]),
        pick([0.025, 0.06]),
        pick([5, 50, 3000, 20000]),
        5.5 if amps else 0,
        bool(index % 2),
    )


def extended():
    edges = [
        (4.1, -4.2),
        (0, -4.2),
        (0, 4.2),
        (-4.2, 4.2),
        (3.95, 2.75),
        (3.85, 2.55),
        (3.80, 3.0),
        (-4.2, -4.2),
    ]
    for j, (start, final) in enumerate(edges):
        grid = product(
            [0, 1.8, 3, 4.35, 5.5], [-10, 25, 55], [0, 5], [0.7, 1.25], [5, 20000]
        )
        for k, (supply, temp, leak, c_nf, edge) in enumerate(grid):
            yield replace(
                base(j + 7 * k),
                start=start,
                final=final,
                amps=0.44 if supply >= 3 else 0,
                supply=supply,
                step_ns=7,
                tail_us=170,
                temp=temp,
                leak_ua=leak,
                c_nf=c_nf,
                edge_ns=edge,
                high_ratio=bool(leak or k % 2),
            )


def deck(c):
    top, bottom, bias = (139.3, 20.1, 140.7) if c.high_ratio else (140.7, 19.9, 139.3)
    end = c.edge_ns / 1000 + c.tail_us
    # Both readouts observe one synthetic charger. Keep its source commanded
    # so a self-maintained high reading remains observable on the old divider.
    return f"""One bay with a held charger and two passive observations
.inc ao.mod
.temp {c.temp}
vplug plug 0 dc {c.start} PWL(0 {c.start} 2u {c.start} {2000 + c.edge_ns}n {c.final})
rbat plug p {c.contact}
lbat p raw {c.cell_nh}n
resr raw x .005
cin x 0 {c.shunt_uf}u
rdamp raw xd {c.damp_r}
cdamp xd 0 {c.damp_uf}u
rline raw nline {c.line_r}
lline nline load {c.line_nh}n
rloc load loc {c.local_r}
cloc loc 0 {c.local_uf}u
rthr load pc .47
bchg 0 out I={c.amps}*limitx((4.100-v(out))/.01)
.func limitx(a) {{(0.5+0.5*tanh(a*2-4))}}
rbleed out 0 10meg
rout out ba .020
cout ba 0 {c.output_uf}u
rg load sense 100
dgat sense out DZ
.model DZ D(Is=1e-11 Rs=8 N=1.6 Cjo=100p BV=9.305 IBV=5m)
x1 gate sense out AO3401A
x2 pc gate out AO3401A
dclamp 0 gate DS
.model DS D(Is=1e-6 N=1.15 Rs=.65 Cjo=35p Bv=30 Ibv=10u)
rsense gate 0 100k
r2 pc 0 100k
rdiv raw 0 717k
vsup vdd 0 {c.supply}
dbias vdd up DZ
rbias up tap {bias}k
x3 load 0 tap AO3401A
ierr tap load {c.leak_ua}u
rhi tap level {top}k
rlo level 0 {bottom}k
cfil level 0 {c.c_nf}n
rhiold out old 200k
rloold old 0 30k
cfilold old 0 1n
rdelay level pilot 100k
cdelay pilot 0 150p
.options method=gear abstol=1e-10 chgtol=1e-14 reltol=.0002 itl4=1000 gmin=1e-12
.tran {c.step_ns}n {end}u
.control
set wr_singlescale
run
let vg1=v(out)-v(sense)
let vg2=v(out)-v(gate)
let ipath=(v(pc)-v(load))/.47
let ibias=(v(up)-v(tap))/{bias * 1000}
wrdata data v(raw) v(pc) v(out) v(gate) vg1 vg2 ipath i(vplug) v(load) v(tap) v(level) v(old) ibias
quit
.endc
.end
"""


def run(model, c):
    with tempfile.TemporaryDirectory() as work:
        folder = Path(work)
        (folder / "ao.mod").write_bytes(model)
        (folder / "check.cir").write_text(deck(c), encoding="ascii")
        subprocess.run(
            ["ngspice", "-b", "check.cir"],
            cwd=work,
            timeout=60,
            check=True,
            capture_output=True,
        )
        a = np.loadtxt(folder / "data")
        end = (c.edge_ns / 1000 + c.tail_us) * 1e-6
        if a[-1, 0] < end * 0.999 or not np.isfinite(a).all():
            raise RuntimeError(f"Incomplete pulse for {c}")
        return (
            min(a[:, 11]),
            a[-1, 11],
            a[-1, 12],
            max(abs(a[:, 8])),
            np.trapezoid(a[:, 8] ** 2, a[:, 0]),
            max(-np.diff(a[:, 1]) / np.diff(a[:, 0])) * 1e-6,
            np.abs(a[:, 5:7]).max(),
        )


def study(pool, model, cases):
    results = list(pool.map(run, [model] * len(cases), cases, chunksize=3))
    neg = [r for c, r in zip(cases, results, strict=True) if c.final < 0]
    print(f"{len(results)} runs. {len(neg)} end in reversal.")
    for on in (True, False):
        low = min(
            r[0] for c, r in zip(cases, results, strict=True) if (c.supply >= 1.8) == on
        )
        print("Minimum LEVEL (V)", "powered" if on else "off", f"{low:.6f}")
    print(
        "Reverse end maxima (V) at LEVEL and old observation",
        *(f"{max(r[i] for r in neg):.6f}" for i in (1, 2)),
    )
    print(
        "Max I (A), I²t (A²s), falling VIN (V/µs), |VGS| (V)",
        *(f"{max(r[i] for r in results):.6f}" for i in range(3, 7)),
    )
    if max(r[1] for r in neg) >= 0.387 or any(
        r[0] < (-0.3 if c.supply == 0 else 0)
        for c, r in zip(cases, results, strict=True)
    ):
        raise ValueError("Check reversal or sense range")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", type=Path)
    p.add_argument("--jobs", type=int, default=1)
    p.add_argument("--all", action="store_true", help="Run all 2760 cases")
    args = p.parse_args()
    model = args.model.read_bytes()
    if sha256(model).hexdigest() != MODEL:
        p.error("Expected the AO3401A file identified in charge-sense.md")
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        study(pool, model, [base(i) for i in range(1800 if args.all else 6)])
        if args.all:
            study(pool, model, list(extended()))


if __name__ == "__main__":
    main()
