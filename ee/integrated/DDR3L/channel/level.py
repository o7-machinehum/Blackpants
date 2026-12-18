"""Estimate per-byte DDR3L training ranges, including clock distribution on a SO-DIMM.

Times use the driver input grids. They are relative to simultaneous ideal
launches at the controller and omit any phase offset internal to the PHY.
No register values or hardware settings are produced.
"""

import argparse
import csv
import math
from dataclasses import fields, replace
from itertools import product
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.optimize import brentq
from scipy.stats import qmc

from corners import VARIANTS, vector
from network import (
    Channel,
    DataChannel,
    data_voltages,
    edge,
    paths,
    ramp_duration,
    rising_delays,
    strobe,
)

SOCKET_BYTES = (4, 5, 3, 2)
# Hypothesis from device positions on Micron PCB 1092 and 0900, viewed
# from the keyed edge, and the fly-by on JESD21-C 4.20.18 cards B, F.
# Each physical chip has the same tap as its back-to-back partner.
TAPS = {1: (2, 2, 1, 1), 2: (7, 4, 0, 3)}
CONTACTS = (137, 154, 64, 47)
# DDR3L-800 input and return timing, Micron 4 Gb Rev Q, Table 58, note 23.
READ_SKEW = 400.0
TEN_CLOCK_JITTER = 257.0


def feedback():
    """Map the chip DQ0 examples to A523 bits, independently via contact number.

    Only the PCB revisions named here. Do not assume a mapping for an
    arbitrary module, a revision suffix or a particular SPD card ID.
    """
    contacts = {
        p["out"][n]["pin"]: n
        for n, p in paths().items()
        if n.startswith("DQ") and n[2].isdigit()
    }
    examples = {
        ("1092", 0): (141, 148, 58, 50),
        ("0900", 0): (141, 148, 58, 51),
        ("0900", 1): (132, 157, 67, 42),
    }
    rows = []
    for (pcb, rank), pins in examples.items():
        for lane, pin in enumerate(pins):
            bit = int(contacts[pin][2:])
            if (
                bit // 8 != lane
                or paths()[f"DQS{lane}P"]["out"][f"DQS{lane}P"]["pin"] != CONTACTS[lane]
            ):
                raise ValueError(
                    "Recheck the lane order before reporting feedback bits"
                )
            rows.append(
                dict(
                    pcb=pcb,
                    rank=rank,
                    lane=lane,
                    module_byte=SOCKET_BYTES[lane],
                    contact=pin,
                    cpu_dq=bit,
                    mask=f"0x{1 << bit:08x}",
                )
            )
    return rows


def write_window(clock, phase, fall_error, period):
    """Admissible additional delay of a whole output byte in ps.

    Relative to the target CK edge at zero, d is the delayed rising
    DQS and d + T/2 + fall_error is the next falling DQS. Check both
    the previous and next falling edges against tDSS and tDSH.
    """
    if period <= 0 or abs(fall_error) > 0.05 * period + 1e-9:
        raise ValueError("Outside the 45..55% strobe pulse width range")
    ideal = clock - phase
    low = max(-0.25 * period, -0.30 * period - fall_error)
    high = min(0.25 * period, 0.30 * period - fall_error)
    return ideal + low, ideal, ideal + high


def reference_crossing(opt):
    """Midpoint of the modeled read ramp on the 25-ohm reference load.

    Remove the arbitrary time origin in data_voltages before adding the
    measured input-to-clock and reference-to-controller delays.
    """
    cap = opt.m_cdq + opt.leg_cap
    p = ramp_duration(opt.vdd, opt.dram_ron, cap, opt.dram_edge)
    tau = cap / (1 / opt.dram_ron + 1 / 25)

    def offset(t):
        high = min(t, p)
        return (
            high
            - tau * (-math.expm1(-high / tau)) * math.exp(-(t - high) / tau)
            - 0.5 * p
        )

    return 245.0 - p * 0.5 + brentq(offset, 0, p + 20 * tau)


def legs(opt, f, lane, steps):
    ui = 5.0e5 / f
    a, b = [
        data_voltages(opt, f"DQS{lane}{sign}", ui, steps, pattern)["rx"]
        for sign, pattern in zip("PN", ([1, 0], [0, 1]))
    ]
    x = a - b
    e = [edge(sign * x, ui / steps) for sign in (1, -1)]
    return min(v[0] for v in e), min(v[2] for v in e), max(v[3] for v in e)


def solve_case(task):
    f, load, i, opt, extras, steps = task
    # Use the same module and PCB variables for each lane and the clock.
    c = opt.corner
    params = {
        key.name: getattr(opt, key.name)
        for key in fields(Channel)
        if key.name != "m_cdq"
    }
    dq = DataChannel(
        **params,
        m_cdq=(1.8, 2.2, 1.4)[c],
        dram_ron=(1.0, 1.15, 0.90)[c] * 240 / 7,
        dram_edge=(3.2, 1.75, 4.8)[c],
        series=15 + 3 * extras[0],
        rtt_selected=60 * (1 + 0.10 * extras[1]),
    )
    rd = replace(dq, which="read")
    tck = 1.0e6 / f
    ck = rising_delays(opt, f)
    out = []
    for lane, k in enumerate(TAPS[opt.ranks]):
        wr = strobe(dq, f, lane, steps)
        r = strobe(rd, f, lane, steps)
        slope, margin, back = legs(dq, f, lane, steps)
        for rank in range(opt.ranks):
            group = [v for (rr, _), v in ck.items() if rr == rank]
            cp = ck[rank, k]
            lw, delay, hi = write_window(cp, wr["phase"], wr["fall_err"], tck)
            ret = cp + r["phase"] - reference_crossing(rd)
            bounds = READ_SKEW + TEN_CLOCK_JITTER
            out.append(
                dict(
                    MHz=f,
                    ranks=opt.ranks,
                    CK1=opt.ck2,
                    cap_pF=load,
                    corner=c,
                    sample=i,
                    lane=lane,
                    slot_byte=SOCKET_BYTES[lane],
                    rank=rank,
                    assumed_tap=k,
                    ck_ps=cp,
                    write_dqs_ps=wr["phase"],
                    rise_skew_ps=-delay,
                    target_delay_ps=delay,
                    min_delay_ps=lw,
                    max_delay_ps=hi,
                    all_taps_min_target_ps=min(group) - wr["phase"],
                    all_taps_max_target_ps=max(group) - wr["phase"],
                    write_mv=1000 * wr["amp"],
                    slew_V_ns=slope,
                    ac_margin_ps=margin,
                    reversal_mV=1000 * back,
                    duty=0.5 + wr["dc"],
                    return_ps=ret,
                    early_ps=ret - bounds,
                    late_ps=ret + bounds,
                    read_mv=1000 * r["amp"],
                )
            )
    return out


def cases(samples, archive, steps):
    base = np.zeros(28)
    # Other variables follow the clock study. Last two vary module DQ
    # series resistance and effective single-rank write termination.
    v = qmc.LatinHypercube(28, seed=1222).random(samples) * 2 - 1
    for i, x in [(-1, base), *enumerate(v)]:
        for (r, links), cap, corner, f in product(
            VARIANTS, (3.3, 0.0), range(3), (324, 336)
        ):
            opt = vector(x[:26], r, links, cap, archive, corner)
            yield f, cap, i, opt, x[26:], steps


def emit(path, chunks):
    with path.open("x", newline="") as f:
        writer = None
        for chunk in chunks:
            if writer is None:
                writer = csv.DictWriter(f, list(chunk[0]), lineterminator="\n")
                writer.writeheader()
            for row in chunk:
                if any(
                    isinstance(x, float) and not math.isfinite(x) for x in row.values()
                ):
                    raise ValueError(f"Invalid timing or strobe transition in {row}")
                writer.writerow(
                    {
                        k: round(float(v), 5) if isinstance(v, float) else v
                        for k, v in row.items()
                    }
                )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--models", default="", help="Murata model folder")
    p.add_argument("--steps", type=int, default=288)
    p.add_argument("--samples", type=int, default=128)
    p.add_argument("--jobs", type=int, default=4)
    a = p.parse_args()
    if a.samples < 0 or a.steps < 96 or a.jobs < 1:
        p.error("Use nonnegative sample count, >=96 steps and >=1 worker")
    a.folder.mkdir(exist_ok=True, parents=True)
    emit(a.folder / "feedback.csv", [feedback()])
    with Pool(a.jobs) as procs:
        emit(
            a.folder / "level.csv",
            procs.imap(solve_case, cases(a.samples, a.models, a.steps), chunksize=2),
        )


if __name__ == "__main__":
    main()
