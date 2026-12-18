"""Inactive DM and DQS bias sensitivity study with ngspice.

One leg with its pull towards zero. Reflect about half VDD for DM and
DQS#. The other strobe leg is complementary. Emulate one write ODT
window, followed by a read burst. The solver checks both die nodes.
"""

import argparse
import csv
import itertools
import math
import subprocess
import tempfile
from network import ramp_duration
from dataclasses import dataclass, asdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np


@dataclass(frozen=True)
class Load:
    pull: float = 100.0
    kind: str = "dqs"
    ranks: int = 2
    v: float = 1.38
    rs: float = 15.0
    z: float = 44
    rtt: float = 60
    vm: float = 0.500
    route_ps: float = 175.0
    sock_ps: float = 44.0
    odt_ps: float = 200
    cap: float = 1.8
    ron: float = 240 / 7
    edge_ps: float = 190
    rate: float = 336

    def eq(self):
        v = self.v * self.vm * self.pull / (self.rtt + self.rs + self.pull)
        return v * (self.rs + self.pull) / self.pull

    def build(self):
        # Source delay from the bias footprint to the socket includes the
        # via barrel and 2.14..2.65 mm of single-ended surface routing.
        t = 26 if self.kind == "dqs" else 28
        # Effective rising and falling conductance transitions for ODT.
        b = f"""DDR3L biased {self.kind}, {self.ranks}R
.options reltol=0.0001 abstol=1e-10 trtol=3
Rp bias 0 {self.pull}
Lp bias out 0.65n
Cpad out 0 0.18p
Tboard out 0 land 0 Z0=55 TD={t}p
Cpin land 0 0.395p
Tsocket land 0 edge 0 Z0=58 TD={self.sock_ps}p
Cedge edge 0 0.08p
Tshort edge 0 a 0 Z0={self.z} TD=20.6p
Cpa a 0 .07p
Ra a b {self.rs}
Ls b c 0.33n
Cpb c 0 .07p
Tlong c 0 end 0 Z0={self.z} TD={self.route_ps - 27.6}p
Tleg end 0 tip 0 Z0={self.z} TD=7p
C0 tip 0 {self.cap}p
Vterm mid 0 {self.v * self.vm}
Vo on 0 PWL(0 0 2n 0 {2000 + self.odt_ps}p 1 8n 1 {8000 + self.odt_ps}p 0)
Bot tip mid I='v(on)*v(tip,mid)/{self.rtt}'
"""
        if self.ranks == 2:
            b += f"Tother end 0 other 0 Z0={self.z} TD=7p\nC1 other 0 {self.cap}p\n"
        # Full BL8, ideal source, 1 tCK preamble. End the burst in the
        # same state as the external bias, falling into the postamble.
        ui = 500000 / self.rate
        start = 14000
        if self.kind == "dqs":
            fall = start + 8 * ui
            b += f"""Vread read 0 PWL(0 0 {start - 2 * ui}p 0 {start - 2 * ui + 150}p 1 {fall}p 1 {fall + 150}p 0)
Vbit bit 0 PULSE(0 {self.v} {start}p {self.edge_ps}p {self.edge_ps}p {ui - self.edge_ps}p {2 * ui}p)
Bdrv tip bit I='v(read)*v(tip,bit)/{self.ron}'
"""
        probes = "v(tip) v(out) v(bias)"
        if self.ranks == 2:
            probes += " v(other)"
        b += f""".tran 3p {start + 10 * ui if self.kind == "dqs" else 11000}p 0 3p
.control
run
set wr_singlescale
set numdgt=16
wrdata pins.dat {probes}
quit
.endc
.end
"""
        return b


def solve(load, store=None):
    with tempfile.TemporaryDirectory() as root:
        spec = load.build()
        p = subprocess.run(
            ["ngspice", "-n", "-b"],
            input=spec,
            text=True,
            capture_output=True,
            cwd=root,
            timeout=90,
        )
        data = Path(root) / "pins.dat"
        if p.returncode or "Error" in p.stderr or not data.exists():
            raise RuntimeError(str(load) + p.stderr + p.stdout[-500:])
        y = np.loadtxt(data)
        if store is not None:
            Path(store + ".cir").write_text(spec)
            np.savetxt(store + ".dat", y)
    t = y[:, 0] * 1e9
    x = y[:, 1]
    pins = y[:, [1] + ([4] if load.ranks == 2 else [])]
    expected = 14 + 5000 / load.rate if load.kind == "dqs" else 11
    if not (
        np.isfinite(y).all()
        and np.all(np.diff(t) >= 0)
        and abs(t[-1] - expected) < 1e-5
    ):
        raise ValueError(f"Invalid time samples or incomplete run at {load}")
    dc = np.mean(x[(t > 6.5) & (t < 7.95)])
    if abs(dc - load.eq()) > 0.0003:
        raise ValueError((dc, load.eq(), load))
    # During idle and the ODT window the strobe must stay in its
    # quiescent polarity. AC excursion is only relevant when switching.
    ref = load.v * (0.50 if load.kind == "dqs" else 0.49)
    m = (t >= 2) & (t <= 11)
    result = {
        **asdict(load),
        "dcbias": ref - dc,
        "minbias": ref - pins[m].max(),
        "minvol": pins[m].min(),
        "ma_rms": 1e3 * math.sqrt(np.trapezoid(y[:, 3] ** 2, t) / t[-1]) / load.pull,
        "ma_peak": 1000 * np.abs(y[:, 3]).max() / load.pull,
    }
    if load.kind == "dqs":
        ui = 500 / load.rate
        rise = t > 14
        high = (
            rise
            & ((t - 14) % (2 * ui) > 0.4 * ui)
            & ((t - 14) % (2 * ui) < 0.85 * ui)
            & (t < 14 + 8 * ui)
        )
        result.update(
            read_low=pins[rise].min(),
            read_high=pins[rise].max(),
            read_plateau=x[high].min(),
        )
    return result


# RC0402 1% alternatives and the 0.1% part shared with the references.
PULLS = ((240, 0.01), (150, 0.01), (120, 0.01), (100, 0.001))


def scenarios(pulls=PULLS):
    """Small sensitivity sweep. Values are in ohms, V, pF, MHz, V/ns and ps.

    "hot" exercises a further 15% loss of effective ODT relative to the
    calibrated minimum. This is a sensitivity case and has no implied
    correspondence to a specific junction temperature.
    """
    for (r, s), (ranks, t), sock, typ, odt, rs, z in itertools.product(
        pulls,
        ((1, 108), (1, 140), (2, 165), (2, 212)),
        (28, 44),
        ("nom", "slow", "fast", "hot"),
        (60, 250),
        (12, 18),
        (0.9, 1.1),
    ):
        v, rtt, vm, ron, cap, rate, slew = {
            "nom": (1.38, 60, 0.50, 34.2857, 1.8, 324, 3.2),
            "slow": (1.283, 53.46, 0.525, 38.09, 2.3, 324, 1.75),
            "fast": (1.450, 53.46, 0.525, 30.549, 1.4, 336, 6.0),
            "hot": (1.283, 45.441, 0.525, 34.2857, 1.8, 336, 3.2),
        }[typ]
        ramp = ramp_duration(v, ron, cap, slew)
        for kind in ["dm", "dqs"]:
            yield Load(
                pull=r
                * (1 + s if typ in ("slow", "hot") else 1 - s if typ == "fast" else 1),
                kind=kind,
                ranks=ranks,
                v=v,
                rs=rs,
                z=(44 if kind == "dqs" else 60) * z,
                rtt=rtt,
                vm=vm,
                route_ps=t,
                sock_ps=sock,
                odt_ps=odt,
                cap=cap,
                ron=ron,
                edge_ps=ramp,
                rate=rate,
            )


def sweep(path, jobs, loads):
    if jobs < 1:
        raise ValueError("Expected a positive worker count")
    with path.open("x", newline="") as f, ProcessPoolExecutor(max_workers=jobs) as pool:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                *asdict(Load()),
                "dcbias",
                "minbias",
                "minvol",
                "ma_rms",
                "ma_peak",
                "read_low",
                "read_high",
                "read_plateau",
            ],
            lineterminator="\n",
        )
        writer.writeheader()
        for i, t in enumerate(pool.map(solve, loads), 1):
            writer.writerow(t)
            if i % 128 == 0:
                f.flush()
    return i


def summarize(path, expected):
    groups = {}
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            # Match the actual resistance, including tolerance, to a nominal value.
            r = min((r for r, _ in PULLS), key=lambda r: abs(float(row["pull"]) - r))
            groups.setdefault((r, row["kind"]), []).append(row)
    if set(groups) != {(r, k) for r in expected for k in ("dm", "dqs")}:
        raise ValueError("Missing signal or pull value")
    print("ohms  pin    min voltage margin in mV     peak mA")
    print("             calibrated       drift")
    for (r, key), items in groups.items():
        if len(items) != 256:
            raise ValueError("Partial sweep")
        cal = [a for a in items if float(a["rtt"]) >= 50]
        drift = [a for a in items if float(a["rtt"]) < 50]
        a, b = [min(float(q["minbias"]) for q in grp) * 1000 for grp in (cal, drift)]
        i = max(float(q["ma_peak"]) for q in items)
        print(f"{r:4}  {key:>3}    {a:10.1f}   {b:10.1f}    {i:9.2f}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--jobs", default=4, type=int)
    p.add_argument("file", type=Path, help="new CSV file in an existing folder")
    p.add_argument(
        "--as-built", action="store_true", help="only sweep the fitted 100 ohm part"
    )
    args = p.parse_args()
    pulls = PULLS[-1:] if args.as_built else PULLS
    print("Runs", sweep(args.file, args.jobs, scenarios(pulls)))
    summarize(args.file, [r for r, _ in pulls])
