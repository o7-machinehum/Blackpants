"""Small-signal sensitivity of the two VTT loops in vtt_step.py.

Use TI's local OPA334 model archive. U303 remains a behavioral approximation.
This cannot certify the phase margin of the actual regulator or module.
"""

import argparse
import csv
from dataclasses import asdict, dataclass, replace
from itertools import product
from multiprocessing import Pool
from pathlib import Path
import sys

import numpy as np

import vtt_step as step


@dataclass(frozen=True)
class Case:
    loop: str
    trial: step.Trial
    feedback: step.Feedback


def cases(nominal, stress):
    signs = (-1, 1) if stress else (0,)
    gains = (85, 160) if stress else (None,)
    poles = (92, 132) if stress else (None,)
    caps = (0.5, 47.0) if stress else (0.5, 1.2, 4.7, 47.0)
    flag = (False, True)
    for sign, gain, pole in product(signs, gains, poles):
        parts = step.Feedback(
            local_pF=nominal * (1 + sign * 0.05),
            trim_nF=10 * (1 - sign * 0.05),
            input_pF=6 + sign * 3,
            gain_S=gain,
            pole_ns=pole,
        )
        for card, contact, fast, full, offset, load in product(
            caps, (0.1, 60.0), flag, flag, (-30.4, 30.4), (-0.6, 0.0, 0.6)
        ):
            trial = step.Trial(card, load, contact, fast, full, offset)
            for loop in ("regulator", "trim"):
                yield Case(loop, trial, parts)


def deck(case):
    q = case.trial
    vdd = step.rails(q)[3]
    net = step.circuit(q, case.feedback).split(".control")[0].splitlines()

    def change(key, line):
        (i,) = [n for n, s in enumerate(net) if s.startswith(key + " ")]
        net[i] = key + " " + line

    # Bias on the operating plateau. The time-zero gate value in the
    # transient simulation turns the discharge switch ON.
    change("Ven", "en 0 1")
    change("Vgate", "gate 0 0")
    change("Vdd", f"dram 0 {vdd}")
    change("Iload", f"mem 0 {q.load_A}")
    if case.loop == "regulator":
        # Preserve the trim operating point but hold the non-inverting
        # input at AC ground through an isolated, very slow DC follower.
        # The pole is below 2e-8 Hz, far outside the measured band.
        net += ["Ecopy c0 0 plus 0 1", "Rcopy c0 quiet 1", "Ccopy quiet 0 1e7"]
        change("Xtrim", "op 0 quiet minus ctl sys OPA2334")
        change("Berr", "err 0 V=v(filt)-v(inj)")
        port = "fb"
    elif case.loop == "trim":
        # Retain closed regulator feedback and local R345/C344 feedback.
        change("Xtrim", "op 0 inj minus ctl sys OPA2334")
        port = "plus"
    else:
        raise ValueError("Unknown loop")
    mid = 0.5 * vdd
    net += [
        f"Vprobe {port} inj DC 0 AC 1",
        f".nodeset v(plus)={mid} v(minus)={mid} v(op)={mid+q.regulator_mV*.010}",
        f"+ v(inj)={mid} v(mem)={mid-q.load_A*.03} v(pad1)={mid} v(pad2)={mid}",
        f"+ v(out)={mid+q.load_A*.025} v(fb)={mid+q.regulator_mV*.001}",
        f"+ v(p)={mid+q.load_A*.022}",
        ".control",
        "set wr_vecnames",
        "set wr_singlescale",
        "set numdgt=11",
        "op",
        "wrdata op.dat v(mem) v(op) v(ctl) v(gate) i(L203) i(L204) v(dram)",
        "ac dec 50 1 100meg",
        f"wrdata ac.dat v({port}) v(inj)",
        "quit",
        ".endc",
        ".end",
    ]
    return "\n".join(net) + "\n"


def crossings(f, x, y):
    """Linearly interpolate y and log(f) where x goes through zero."""
    idx = np.flatnonzero((x[:-1] * x[1:] < 0) | (x[:-1] == 0))
    if np.any(x[idx + 1] == x[idx]):
        raise ValueError("Unresolved crossing")
    t = x[idx] / (x[idx] - x[idx + 1])
    return f[idx] * (f[idx + 1] / f[idx]) ** t, y[idx] + t * (y[idx + 1] - y[idx])


def margins(f, gain):
    if (
        not np.isfinite([f, gain]).all()
        or np.any(f <= 0)
        or np.any(np.diff(f) <= 0)
        or np.any(abs(gain) == 0)
        or np.any(gain == -1)
    ):
        raise ValueError("Invalid frequency response")
    db = 20 * np.log10(abs(gain))
    phase = np.degrees(np.unwrap(np.angle(gain)))
    if db[0] <= 0 or db[-1] >= 0 or abs(phase[0]) >= 100:
        raise ValueError("Check low-frequency phase and unity gain bracket")
    freq, pm = crossings(f, db, phase + 180)
    # Test all negative real-axis crossings within this frequency range.
    gm = []
    for shift in np.arange(-180.0, phase.min() - 1, -360.0):
        _, val = crossings(f, phase - shift, db)
        gm.extend(-val)
    if phase.max() >= 180:
        raise ValueError("Unexpected positive phase excursion")
    return {
        "crossings": len(freq),
        "first_Hz": freq[0],
        "min_phase_deg": min(pm),
        "min_gain_dB": min(gm) if gm else "",
        "peak_sensitivity": max(1 / abs(1 + gain)),
    }


def solve(task):
    case, model = task
    q = case.trial
    vsys, vdd = step.rails(q)[2:]
    op, ac = step.ngspice(model, deck(case), "op.dat", "ac.dat")
    _, mem, trim, ctl, gate, ia, ib, dram = op
    if (
        not np.isfinite(op).all()
        or not np.allclose((ctl, gate, dram, ia + ib), (vsys, 0, vdd, q.load_A), atol=2e-6)
        or abs(mem - vdd / 2) > 0.04
        or not 0 < trim < vsys
    ):
        raise RuntimeError(f"Check DC operating point {case}")
    f, a, b, c, d = ac
    source, sense = a + 1j * b, c + 1j * d
    if (
        len(f) != 401
        or not np.allclose(f[[0, -1]], [1, 1e8])
        or not np.allclose(source - sense, 1, rtol=1e-7)
        or np.any(sense == 0)
    ):
        raise RuntimeError(f"Incomplete AC probe sweep {case}")
    return {
        "loop": case.loop,
        **asdict(case.feedback),
        **{k: v for k, v in asdict(q).items() if k != "edge_us"},
        "trim_V": trim,
        "mem_V": mem,
        **margins(f, -source / sense),
    }


def reversal_cases(nominal, stress):
    """Bracket intermediate module capacitances missing from the long sweep."""
    if stress:
        caps = (4.7, 8.2, 10, 12, 15, 18, 22, 33)
        for c, full, gain, pole, sign, offset in product(
            caps, (False, True), (85, 160), (92, 132), (-1, 1), (-30.4, 30.4)
        ):
            q = step.Trial(card_uF=c, full_cap=full, regulator_mV=offset)
            cfg = step.Feedback(
                nominal * (1 + sign * 0.05), 10 - sign * 0.5, 6 + sign * 3, gain, pole
            )
            yield Case("trim", q, cfg)
    else:
        caps = (
            0.15, 0.3, 0.5, 1.2, 1.8, 3.3, 4.7, 5.6, 6.8, 8.2, 10, 12,
            15, 18, 22, 26, 33, 38, 47, 50, 60, 82, 100,
        )
        for c, full, contact in product(caps, (False, True), (0.1, 60.0)):
            q = step.Trial(card_uF=c, full_cap=full, contact_mohm=contact)
            yield Case("trim", q, step.Feedback(local_pF=nominal))


def edge_cases(nominal):
    """Probe faster edges and independent controller and capacitor extremes."""
    for gain, pole, full, card, contact, edge in product(
        (55, 70, 160, 200), (92, 162), (True, False),
        (0.5, 4.7, 12, 47), (0.1, 60), (0.1, 0.5, 1, 5),
    ):
        q = step.Trial(card_uF=card, full_cap=full, contact_mohm=contact, edge_us=edge)
        cfg = step.Feedback(local_pF=nominal, gain_S=gain, pole_ns=pole)
        yield Case("trim", q, cfg)


def bus_cases(nominal):
    """Test the 390 mA plateau estimate at both supplies and in both directions."""
    for case in edge_cases(nominal):
        for load, fast, error in product((-0.39, 0.39), (True, False), (-30.4, 30.4)):
            q = replace(case.trial, load_A=load, fast=fast, regulator_mV=error)
            yield replace(case, trial=q)


def reversal(task):
    case, model = task
    q = case.trial
    # Use the trim test fixture to keep both loops closed in transient.
    # The AC probe has zero volts in DC and transient analysis.
    if case.loop != "trim":
        raise ValueError("Both VTT loops must be active")
    net = deck(case).split(".control")[0]
    load = f"Iload mem 0 {q.load_A}"
    if net.count(load) != 1:
        raise ValueError("Check DC load")
    net = net.replace(
        load,
        f"Iload mem 0 PWL(0 {q.load_A} 1u {q.load_A} {1+q.edge_us}u {-q.load_A})",
    )
    net += """.control
set wr_vecnames
set wr_singlescale
tran {dt}u 30u 0 {dt}u
wrdata tr.dat v(mem) v(dram) i(L203) i(L204) v(gate)
quit
.endc
.end
""".format(dt=min(0.025, q.edge_us / 40))
    (data,) = step.ngspice(model, net, "tr.dat")
    t, mem, vdd, a, b, gate = data
    if (
        not np.isfinite(data).all()
        or t[0] > 1e-9
        or t[-1] < 29.99e-6
        or not np.allclose(vdd, step.rails(q)[3])
        or not np.isclose(a[0] + b[0], q.load_A, atol=2e-6)
        or np.max(abs(gate)) > 1e-6
    ):
        raise RuntimeError(f"Check reversal stimulus {case}")
    amps = np.maximum(abs(a), abs(b))
    error = abs(mem - vdd / 2)
    return {
        **asdict(case.feedback),
        **asdict(q),
        "step_mA": max(amps) * 1000,
        "at_current_us": t[np.argmax(amps)] * 1e6 - 1,
        "step_mV": max(error) * 1000,
        "at_error_us": t[np.argmax(error)] * 1e6 - 1,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("--stress", action="store_true")
    parser.add_argument("--compare", action="store_true", help="Also replay 10 nF")
    parser.add_argument("-j", "--jobs", type=int, default=1)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--reverse", action="store_true", help="Test a single 1 us load reversal"
    )
    mode.add_argument("--edges", action="store_true", help="Sweep 0.1 to 5 us reversals")
    mode.add_argument("--bus", action="store_true", help="Sweep both signs at 390 mA")
    args = parser.parse_args()
    if (args.edges or args.bus) and args.stress:
        parser.error("The edge sweep already includes stress conditions")
    solver = reversal if args.reverse or args.edges or args.bus else solve
    trials = reversal_cases if args.reverse else cases
    model = step.read_model(args.model)
    nominal = step.Feedback().local_pF
    writer = None
    with Pool(args.jobs) as pool:
        for local in ([nominal, 10000] if args.compare else [nominal]):
            if args.bus:
                series = bus_cases(local)
            elif args.edges:
                series = edge_cases(local)
            else:
                series = trials(local, args.stress)
            tasks = ((q, model) for q in series)
            for row in pool.imap(solver, tasks):
                if writer is None:
                    writer = csv.DictWriter(sys.stdout, fieldnames=list(row))
                    writer.writeheader()
                writer.writerow(row)


if __name__ == "__main__":
    main()
