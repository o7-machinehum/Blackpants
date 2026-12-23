"""Offline D3-02 VTT transient sensitivity experiment, not a TPS51206 macromodel.

Supply the unmodified TI sbom272b.zip for OPA334. No network access.
See termination.md for the assumptions, sources and interpretation.
"""

import argparse
import csv
import hashlib
import os
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import asdict, dataclass
from itertools import product
from multiprocessing import Pool
from pathlib import Path

import numpy as np

SHA256 = "63a435cc5c79b58f5f9eb8a13e723f7b59117f554a0e7edcb6ad95230aafd798"


def read_model(path):
    with zipfile.ZipFile(path) as z:
        member = z.getinfo("OPA2334_TINA_AIO/OPA2334.LIB")
        if member.file_size != 6786:
            raise ValueError("unexpected TI library size")
        data = z.read(member)
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("unexpected TI library revision")
    return data


@dataclass(frozen=True)
class Trial:
    card_uF: float = 1.2
    load_A: float = 0.6
    contact_mohm: float = 0.1
    fast: bool = True
    full_cap: bool = False
    regulator_mV: float = 30.4
    edge_us: float = 1.0


def trials(stress=False):
    for t in product(
        (0.5, 1.2, 4.7, 47) if stress else (0.5, 1.2, 4.7),
        (0.39, 0.6),
        (0.1, 60.0),
        (False, True),
        (False, True),
        (-30.4, 30.4),
        (1.0, 5.0),
    ):
        yield Trial(*t)


def rails(q):
    # Regulator start after control, total rail ramp, VSYS and VCC_DRAM.
    return (33, 180, 4.5, 1.45) if q.fast else (366, 440, 3.1, 1.283)


def discharge_ohms(q):
    # R350 at 5% plus 200 ppm/K for 100 K. Allow 0 to 180 mΩ for Q301.
    return 1.5 * 1.07 + 0.180 if q.full_cap else 1.5 * 0.93


@dataclass(frozen=True)
class Feedback:
    local_pF: float = 18
    trim_nF: float = 10
    input_pF: float = 6
    gain_S: float | None = None
    pole_ns: float | None = None


def circuit(q, feedback=Feedback()):
    delay, rise, vsys, vdd = rails(q)
    # Deliberately vary U303 dynamics with capacitor population.
    # This is a pair of stress profiles, not a fitted parameter distribution.
    cap, gm, pole = (26.5, 85.0, 132) if q.full_cap else (14.3, 160.0, 92)
    if feedback.gain_S is not None:
        gm = feedback.gain_S
    if feedback.pole_ns is not None:
        pole = feedback.pole_ns
    bleed = discharge_ohms(q)
    slope = q.edge_us
    step = q.load_A
    return f"""Blackpants D3-02. VTT control model and installed OPA334
.include model.lib
.option method=gear maxord=2 itl4=70 reltol=2e-5 abstol=1e-10 vntol=1e-7
Vsys sys 0 {vsys}
Ven en 0 PWL(0 0 9.9u 0 10u 1 2220u 1 2220.1u 0)
Bcontrol ctl 0 V=v(sys)*v(en)
Vdd dram 0 PWL(0 0 {10 + delay}u 0 {10 + delay + rise}u {vdd} 2785u {vdd} 2825u 0)

* Behavioral source / sink. Offset and gain are independent, so a
* loaded error may exceed the manufacturer's stated DC tolerance.
Btarget ref 0 V=v(en)*(.5*v(dram)+({q.regulator_mV}m))
Rgm ref filt 1k
Cfilt filt 0 100p
Berr err 0 V=v(filt)-v(fb)
Rerr err e 1k
Cerr e 0 {pole}p
* Smooth current limits over 0.1 mA. Include output pin capacitance.
.func pos(x) {{.5*(x+sqrt(x*x+1e-8))}}
.func small(x,y) {{x-pos(x-y)}}
.func large(x,y) {{y+pos(x-y)}}
Breg request 0 V=v(en)*small(pos(v(dram,out)/.145),large(-pos(v(out)/.145),2*tanh({gm * 0.5}*v(e))))-(1-v(en))*small(.007,pos(v(out)*.1))
Rdrive request drive 100
Cdrive drive 0 30p
Greg 0 out drive 0 1
Rpkg out internal 1
Cpkg internal 0 85p

* DC tree fit to the 85 C copper transfer resistances. Illustrative
* loop inductances. C329 and C330 each get their own mounting branch.
Rpin out x 1.873m
Lpin x y .35n
Rcap1 y c1 3.056m
Lcap1 c1 c329 .45n
C329 c329 0 {cap}u
Rcommon y z .223m
Lcommon z p .15n
Rcap2 p c2 3.82m
Lcap2 c2 c330 .55n
C330 c330 0 {cap}u
Rfork p f 2.572423m
Lfork f fork .9n
Rleg1 fork a1 2.052481m
Lleg1 a1 a .8n
Rleg2 fork q2 1.324m
Lleg2 q2 q .5n
Rleg3 q b2 .734117m
Lleg3 b2 b .3n
Vgate gate 0 PWL(0 1 9.9u 1 10.1u 0 2220.1u 0 2220.3u 1)
Rtrace q dis 9.515m
Bpull dis 0 I=v(dis)*v(gate)/{bleed}

* 10 and 25 milliohm PE shunts. Pair low resistance extremes with
* the lower contact resistance. Include 0.6015 milliohm between shunts.
R336 a u1 9.825m
Ra u1 mid1 .300737m
Rc331 mid1 e1 7m
Lc331 e1 i1 .55n
C331 i1 0 {cap}u
Rb mid1 u2 .300737m
R346 u2 u3 24.5625m
Rv1 u3 u4 3.141753m
Lv1 u4 pad1 1n
R337 b v1 10.175m
Rc v1 mid2 .300737m
Rc336 mid2 e2 7m
Lc336 e2 i2 .55n
C336 i2 0 {cap}u
Rd mid2 v2 .300737m
R347 v2 v3 25.4375m
Rv2 v3 v4 2.961112m
Lv2 v4 pad2 1n
R203 pad1 aa {q.contact_mohm}m
L203 aa mem 2n
R204 pad2 ab 60m
L204 ab mem 2n
Rcard mem c3 9m
Lcard c3 c4 .45n
Ccard c4 0 {q.card_uF}u
Iload mem 0 PWL(0 0 920u 0 {920 + slope}u {step} 1120u {step} {1120 + slope}u {-step} 1500u {-step} {1500 + slope}u {step} 1900u {step} {1900 + slope}u 0)

* Feedback. TI supplies a one-channel model for both OPA334 and OPA2334.
R338 pad1 fb 2200
R339 pad2 fb 2200
C342 p fb {feedback.local_pF}p
Cpin fb 0 {feedback.input_pF}p
R340 op fb 10k
R341 pad1 plus 2200
R342 pad2 plus 2200
C343 plus 0 1n
R343 dram minus 2000
R344 minus 0 2000
C344 op minus {feedback.trim_nF}n
R345 op minus 1Meg
Xtrim op 0 plus minus ctl sys OPA2334
.control
set wr_vecnames
set wr_singlescale
tran .05u 3200u 0 .05u
wrdata tr.dat v(mem) v(dram) v(out) v(op) i(L203) i(L204) v(dis) v(gate)
quit
.endc
.end
"""


def summarize(q, data):
    t, mem, vdd, out, op, i1, i2, dis, gate = data
    if t[0] > 1e-9 or t[-1] < 0.003199 or not np.isfinite(data).all():
        raise RuntimeError("incomplete transient")
    t = t * 1e6
    delay, rise, _, _ = rails(q)
    err = abs(mem - 0.5 * vdd) * 1e3
    current = 1e3 * np.maximum(abs(i1), abs(i2))
    pre = t < 920
    active = (t >= 920) & (t < 2220)
    off = t >= 2220
    settled = (
        ((t >= 900) & (t < 920))
        | ((t >= 1100) & (t < 1120))
        | ((t >= 1480) & (t < 1500))
        | ((t >= 1880) & (t < 1900))
        | ((t >= 2200) & (t < 2220))
    )
    start = 10 + delay + rise
    high = t[pre & (t > start) & (err > 32.83)]
    late = max(0.0, np.max(high, initial=start) - start)
    # Record time from the start of an edge to the final crossing in each
    # interval. This is a DC reference line, not a pulse specification.
    excess = []
    for begin, end in ((920, 1120), (1120, 1500), (1500, 1900), (1900, 2220)):
        high = t[(t >= begin) & (t < end) & (err > 32.83)]
        excess.append(float(np.max(high, initial=begin) - begin))
    return dict(
        load_last_crossing_us=max(excess),
        ramp_end_mV=max(err[(t >= start) & pre]),
        start_mV=max(err[pre]),
        after_ramp_us=late,
        steady_mV=max(err[settled]),
        step_mV=max(err[active]),
        start_mA=max(current[pre]),
        step_mA=max(current[active]),
        off_mA=max(current[off]),
        residual_mV=1e3 * max(mem[t >= 2785]),
        vtt_over_vdd_mV=1e3 * max(mem - vdd),
        trim_low_mV=1e3 * min(op[active]),
        trim_high_mV=1e3 * max(op[active]),
        peak_discharge_mA=max(dis * gate) * 1e3 / discharge_ohms(q),
    )


def ngspice(model, netlist, *outputs):
    with tempfile.TemporaryDirectory() as work:
        wd = Path(work)
        (wd / "model.lib").write_bytes(model)
        (wd / "trial.cir").write_text(netlist)
        # Skip user configuration and write all temporary files locally.
        p = subprocess.run(
            ["ngspice", "-n", "-b", "trial.cir"],
            cwd=wd,
            env={**os.environ, "HOME": work},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=120,
        )
        paths = [wd / name for name in outputs]
        if p.returncode or b"aborted" in p.stdout or not all(f.exists() for f in paths):
            raise RuntimeError(f"ngspice failed {p.stdout[-480:]!r}")
        return tuple(np.loadtxt(f, skiprows=1).T for f in paths)


def simulate(args):
    q, model = args
    try:
        (data,) = ngspice(model, circuit(q), "tr.dat")
        return {**asdict(q), **summarize(q, data)}
    except RuntimeError as error:
        raise RuntimeError(f"{q} {error}") from error


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", type=Path)
    p.add_argument(
        "--sweep",
        action="store_true",
        help="192 combinations including the reference trial",
    )
    p.add_argument(
        "--stress", action="store_true", help="sweep and add 64 tests at 47 µF"
    )
    p.add_argument("--jobs", type=int, default=1)
    args = p.parse_args()
    lib = read_model(args.model)
    cases = trials(args.stress) if args.sweep or args.stress else [Trial()]
    with Pool(args.jobs) as pool:
        writer = None
        for row in pool.imap(simulate, ((q, lib) for q in cases)):
            if writer is None:
                writer = csv.DictWriter(sys.stdout, fieldnames=list(row))
                writer.writeheader()
            writer.writerow(
                {k: round(v, 5) if isinstance(v, float) else v for k, v in row.items()}
            )
            sys.stdout.flush()
