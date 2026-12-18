"""SO-DIMM sensitivity model for the A523 carrier. See README.md for limitations."""

import json
import math
import re
from dataclasses import dataclass, replace, asdict
from clock_pair import Clock, Line
from card_pair import card
from passives import ClockParts
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.fft import rfft
from scipy.optimize import brentq
from scipy.signal import max_len_seq

from driver import RLGC, Tree, angular_grid, curve, driver, ibis_text, num, solve


# All dimensions are specific to the board snapshot. The reference module is a
# proxy and must be replaced by the exact module revision before release.
@lru_cache
def paths():
    return json.loads(Path(__file__).with_name("routes.json").read_text())


@dataclass(frozen=True)
class ClockLoad:
    """Independent CK1 component values for a dual-rank module.

    Each delta is the positive-leg value minus its complement.
    CK0 continues to use the fields on Channel.
    """

    m_cclk: float
    ck_delta_pf: float
    ck_r: float
    ck_delta_r: float
    ck_cap: float
    ck_bypass_pf: float = 100_000.0
    ck_bypass_nh: float = 0.60
    ck_bypass_ohm: float = 0.06

    def __post_init__(self):
        if (
            not all(math.isfinite(v) for v in asdict(self).values())
            or self.ck_r <= abs(self.ck_delta_r) / 2
            or self.m_cclk <= abs(self.ck_delta_pf) / 2
            or min(self.ck_cap, self.ck_bypass_nh) < 0
            or min(self.ck_bypass_pf, self.ck_bypass_ohm) <= 0
        ):
            raise ValueError("Check clock resistors and capacitors on CK1")


@dataclass(frozen=True)
class Channel:
    ranks: int = 2
    vdd: float = 1.380
    drive: int = 34
    corner: int = 0
    die_skew_ps: float = 0.0
    ck_parts: ClockParts = ClockParts()
    link_l: float = 0.405
    zck: float = 1.0
    tck: float = 1.0
    cke_res: float = 0.05
    cke_pf: float = 3.9
    cke_mount_nh: float = 0.36
    cke_pad_pf: float = 0.075
    cke_pull: float = 4700.0
    cke_r309_pf: float = 0.32
    ck_cap: float = 3.30
    ck_r: float = 30.0
    # Shared midpoint of the two far-end resistors. None fixes the
    # potential at VDD/2 to reproduce the ideal midpoint comparison.
    ck_bypass_pf: float | None = 100_000.0
    ck_bypass_nh: float = 0.60
    ck_bypass_ohm: float = 0.06
    ck_second: ClockLoad | None = None
    ck_read_tail: bool = False
    ck_hold: tuple[
        float, ...
    ] = ()  # DC bias during a short clock burst, V relative to VDD/2
    ck_delta_pf: float = 0.0  # C(CK) minus C(CK#), each input
    ck_delta_r: float = 0.0  # R(CK) minus R(CK#), far end
    ca_r: float = 36.0
    ck_1r_load: float = 75.0
    ck2: str = "as_built"
    out_z: float = 1.0
    td_host: float = 1.0
    td_sock: float = 1.0
    socket_z: float = 58.0
    socket_cap: float = 0.325
    socket_odd_ps: float = 44.0
    socket_even_ps: float = 28.0
    m_t: float = 6.97
    m_z: float = 1.0
    m_zck: float = 44.0
    m_zca: float = 55.0
    m_cclk: float = 1.10
    m_cca: float = 0.975
    m_cdq: float = 1.80
    via_z: float = 57.0
    via_cap: float = 0.140
    scale: float = 1.0
    loss: RLGC = RLGC()

    def __post_init__(self):
        if self.ck_second is not None and (
            self.ranks != 2 or self.ck_bypass_pf is None
        ):
            raise ValueError(
                "Independent CK1 requires both ranks and a physical midpoint on CK0"
            )

    def for_clock(self, index):
        if not 0 <= index < self.ranks:
            raise ValueError("No such populated clock input")
        if index == 1 and self.ck_second is not None:
            return replace(self, ck_second=None, **asdict(self.ck_second))
        return self


def board(opt, t, segments, odd):
    for e in segments[::-1]:
        if e[0] == "via":
            h = e[1]
            t.shunt(0.5 * opt.via_cap)
            if h < 1.50:
                extra = 1.53396 - h
                t.short_branch(opt.via_z, extra * 6.7, extra)
            t.wire(opt.via_z, 6.70 * h, h).shunt(opt.via_cap * 0.5)
        elif e[0] == "trace":
            _, layer, width, mm = e
            inner = layer.startswith("In")
            if inner:
                z, td = (42.45, 6.755) if odd else (48.62, 6.759)
            elif odd and width == 0.127:
                z, td = 43.136, 5.628
            elif odd and width == 0.12:
                z, td = 42.818, 5.588
            elif width == 0.0762:
                z, td = 58.83, 5.752
            else:
                z, td = 49.716 - 196 * (width - 0.1143), 5.823
            t.wire(
                z * opt.out_z * (opt.zck if odd and mm > 15 else 1.0),
                td * mm * opt.td_host * (opt.tck if odd and mm > 15 else 1.0),
                mm,
            )
        elif e[0] == "res":
            # 0402 mounting. Each land over its own reference.
            t.shunt(0.108).series(opt.cke_res, opt.link_l).shunt(0.108)
        else:
            raise KeyError(e)
    return t


def contact(opt, t, pin):
    delay = (opt.socket_odd_ps if pin % 2 else opt.socket_even_ps) * opt.td_sock
    # Approximate the spring and mating region. No connector S parameters available.
    return (
        t.shunt(0.08)
        .wire(opt.socket_z, delay, delay / 5.3)
        .series(0.02, 0.00)
        .shunt(opt.socket_cap)
    )


def termination(w, opt, common):
    """Input admittance per leg at the card tail, ps, pF, nH and ohms."""
    if not common or opt.ck_bypass_pf is None:
        return 1.0 / opt.ck_r
    # Both legs drive the same bypass. In phase, each sees R + 2 Zb.
    # With equal and opposite currents the midpoint is a virtual ground.
    yc = 1j * w * opt.ck_bypass_pf
    z = opt.ck_bypass_ohm + 1j * w * 1000 * opt.ck_bypass_nh
    return yc / (2 + (opt.ck_r + 2 * z) * yc)


def module_bus(t, opt, key, nm, *, common=False):
    ck = key in ["CKP", "CKN"]
    addr = key.startswith(("A", "BA", "CAS", "RAS", "WE"))
    tag = (
        nm.replace("CK0P", "ck0")
        .replace("CK0N", "ck0")
        .replace("CK1P", "ck1")
        .replace("CK1N", "ck1")
    )
    Z = (opt.m_zck if ck else opt.m_zca) * opt.m_z
    cap = opt.m_cclk if ck else opt.m_cca
    # R/C F (2 ranks) and R/C B (1 rank) from JEDEC 21-C 4.20.18 R18A.
    # Intervals based on reference fly-by. Nodes are successive loading points only.
    if opt.ranks == 2:
        spac = [30.05, 14.65, 24.25, 27.50, 24.25, 14.65, 30.05]
        count = 2 if addr else 1
        # Node arrival including the stub is about 28.15 mm equivalent stripline.
        leg, tail = (2.05, 17.21) if ck else (2.8, 13.5) if addr else (0.58, 17.4)
        first = 28.15 - leg / 1.1
    else:
        if (ck and nm[2] == "1") or (key == "CKE" and nm.endswith("1")):
            return t.shunt(r=opt.ck_1r_load * 0.5 if ck else math.inf, c_pf=0.15)
        spac = [15.2, 20.05, 15.2]
        count = 2
        leg = 2.55 if ck else 3.65 if addr else 3.8
        first = 76.9 - leg / 1.1
        tail = 16.1 if ck else 12.2 if addr else 14.0
    if ck:
        t.shunt(g=termination(t.w, opt, common))
    else:
        t.shunt(r=opt.ca_r)
    t.wire(Z, tail * opt.m_t, tail)
    for i in reversed(range(len(spac) + 1)):
        for j in range(count):
            t.short_branch(
                Z,
                leg * opt.m_t / 1.1,
                leg,
                cap,
                name=tag + "." + str(i) if j == 0 else "",
            )
        if i:
            t.wire(Z, spac[i - 1] * opt.m_t, spac[i - 1])
    if ck:
        t.wire(Z, (first - 2.84) * opt.m_t, first - 2.84)
        if opt.ck_cap:
            t.shunt(2 * opt.ck_cap)
        t.wire(Z, 2.84 * opt.m_t, 3.15)
    else:
        t.wire(Z, first * opt.m_t, first)
    return t


def enable_branch(opt, leg, t):
    # R309 is on the input side of R307, after the In5 split. 0.32 pF
    # includes its 1.18 mm trace and the shunt pad. Lump their DC loss
    # into the 4.7 kohm pull. C340 sits at the other end of the carrier.
    for part in reversed(leg["branch"]):
        board(opt, t, [part], False)
        if part == ["res", "R307"]:
            t.shunt(opt.cke_r309_pf, opt.cke_pull).probe("pull")


def enable_trunk(w, opt, segments, t):
    # The signal lead and top via barrel are distributed.
    admittance = opt.ck_parts.enable_y(w, opt.cke_pf, opt.cke_mount_nh)
    for part in reversed(segments):
        if part[0] != "via":
            board(opt, t, [part], False)
            continue
        h = part[1]
        if not math.isclose(h, 0.21844):
            raise ValueError("Re-extract the C340 shunt from the via on AH27")
        ext = 1.53396 - h
        branch = Tree(w, opt.loss)
        branch.shunt(opt.cke_pad_pf, g=admittance)
        board(opt, branch, [["trace", "F.Cu", 0.1143, 0.578528]], False)
        branch.shunt(opt.via_cap / 2).wire(opt.via_z, 6.7 * ext, ext)
        t.fork(branch).wire(opt.via_z, 6.7 * h, h).shunt(opt.via_cap / 2)


def link(w, opt, key, receiver=module_bus):
    if key in ("CKP", "CKN"):
        raise ValueError("Use clock_pair for the differential shunts")
    a = paths()[key]
    odd = key.startswith("DQS")
    t = Tree(w, opt.loss)
    for nm, leg in a["out"].items():
        b = receiver(Tree(w, opt.loss), opt, key, nm)
        b.probe("card" + str(leg["pin"]))
        contact(opt, b, leg["pin"])
        b.probe("tail" + str(leg["pin"]))
        if key == "CKE":
            enable_branch(opt, leg, b)
        else:
            board(opt, b, leg["branch"], odd)
        t.fork(b)
    if len(a["out"]) > 1:
        t.probe("tee")
    if key == "CKE":
        enable_trunk(w, opt, a["trunk"], t)
    else:
        board(opt, t, a["trunk"], odd)
    t.probe("ball").package(a["r"], a["l"], a["c"] + 0.028)
    return t


def clock_pair(opt, w):
    if (
        opt.ranks not in (1, 2)
        or opt.ck2 not in ("open", "as_built")
        or (opt.ck2 == "open" and opt.ranks != 1)
    ):
        raise ValueError("CK1 may only be disconnected for a single-rank card")
    if opt.ck_hold:
        from precharge import Held

        pair = Held(w, opt)
    else:
        pair = Clock(w)
    for i in range(2):
        name = f"CK{i}"
        p, n = [paths()["CK" + pol]["out"][name + pol] for pol in "PN"]
        a, b = p["branch"], n["branch"]
        index = next(j for j, x in enumerate(a) if x[0] == "L")
        if not (
            a[:index] == b[:index]
            and a[index + 1 :] == b[index + 1 :]
            and n["pin"] == p["pin"] + 2
            and a[index] == ["L", f"L{302 + 2 * i}"]
            and b[index] == ["L", f"L{303 + 2 * i}"]
        ):
            raise ValueError(f"Check {name} branch symmetry and clock links")
        lines = []
        omitted = i == 1 and opt.ck2 == "open"
        for j in range(2):
            t = Line(w, opt.loss).shunt(0.108)
            if not omitted:
                t.series(opt.ck_parts.coil_z(w, 2 * i + j)).shunt(0.108)
            lines.append(board(opt, t, a[:index], True))

        if i < opt.ranks and (
            opt.ck_delta_pf
            or opt.ck_delta_r
            or opt.ck_read_tail
            or opt.ck_hold
            or opt.ck_second is not None
        ):
            # The card mixes even and odd modes. Preserve its full
            # two-port response through the socket and branch traces.
            full = card(w, opt.for_clock(i), i)
            head = contact(opt, Line(w, opt.loss), p["pin"])
            board(opt, head, a[index + 1 :], True)
            full.prepend(head, head)
            pair.add_load(lines, full.y, full.t)
            continue
        # A load across P and N has twice its admittance in odd mode
        # and zero admittance in common mode. The far-end midpoint
        # bypass carries only common-mode current on a symmetric card.
        loads = []
        for cfg in (replace(opt, ck_cap=0.0, ck_1r_load=math.inf), opt):
            load = Tree(w, opt.loss)
            if not omitted:
                module_bus(load, cfg, "CKP", name + "P", common=not loads)
                load.probe("card" + str(i))
                contact(opt, load, p["pin"])
                board(opt, load, a[index + 1 :], True)
            loads.append(load)
        pair.branch(lines, *loads)
    leads, middle, trunks = [], [], []
    for j, key in enumerate(("CKP", "CKN")):
        path = paths()[key]
        trunk = path["trunk"]
        if trunk[-1] != ["trace", "F.Cu", 0.1143, 0.32]:
            raise ValueError(f"Check C338 on {key}")
        leads.append(board(opt, Line(w, opt.loss), trunk[-1:], True))
        index = trunk.index(["L", f"L{306 + j}"])
        if (
            index < 2
            or trunk[index - 2] != ["trace", "F.Cu", 0.1, 0.169706]
            or trunk[index - 1] != ["trace", "F.Cu", 0.105, 0.825269]
        ):
            raise ValueError(f"Check C339 on {key}")
        link = board(opt, Line(w, opt.loss), trunk[index + 1 : -1], True)
        link.shunt(0.108).series(opt.ck_parts.coil_z(w, 4 + j)).shunt(0.108)
        middle.append(board(opt, link, trunk[index - 1 : index], True))
        line = board(opt, Line(w, opt.loss), trunk[: index - 1], True)
        trunks.append(line.package(path["r"], path["l"], path["c"] + 0.028))
    pair.drive(leads, middle, trunks, opt.ck_parts)
    return pair


def differential(opt, mhz, nstep=256, bits=(1, 0), report=False):
    ui = 5.0e5 / mhz
    w = angular_grid(ui, len(bits), nstep)
    return clock_pair(opt, w).transient(opt, bits, ui, nstep, report)


def clock_voltages(opt=Channel(), mhz=400, nstep=512, report=False):
    out = differential(opt, mhz, nstep, report=report)
    return [{key: v[i] for key, v in out.items()} for i in range(2)]


def rising(z, level=0):
    # positions interpolated to fractions of a sample
    a = np.roll(z, 1)
    p = np.flatnonzero((a < level) & (z >= level))
    return (p - (z[p] - level) / (z[p] - a[p])) % len(z)


def edge(y, dt):
    """Slew and first contiguous AC interval in a single clock period.

    Micron 4 Gb DDR3L, rev Q, tables 26 and 29, AC135 and DC90.
    y is the differential voltage, positive for the edge being tested.
    """
    neg, zero, pos = [rising(y, q) for q in (-0.18, 0, 0.18)]
    if any(len(q) != 1 for q in (neg, zero, pos)):
        return 0.0, 0.0, -math.inf, math.inf
    a, b = neg[0], pos[0]
    span = (b - a) % len(y)
    if not 0 < (zero[0] - a) % len(y) < span < len(y) * 0.5:
        return 0.0, 0.0, -math.inf, math.inf
    v = y[np.arange(math.ceil(a), math.ceil(a + span)) % len(y)]
    back = float(np.max(np.maximum.accumulate(v) - v)) if len(v) else 0.0
    slew = 360.0 / (dt * span)
    up = rising(y, 0.270)
    down = rising(-y, -0.270)
    if not len(up) or not len(down):
        return slew, 0.0, -math.inf, back
    width = (min((down - b) % len(y)) - min((up - b) % len(y))) * dt
    required = np.interp(
        slew, [1, 1.2, 1.4, 1.6, 1.8, 2, 3, 4], [0, 44, 76, 100, 119, 134, 179, 201]
    )
    return slew, width, width - required, back


def clock_edges(opt=Channel(), mhz=400, nstep=512, report=False):
    p, n = clock_voltages(opt, mhz, nstep)
    out = {}
    for k, x in p.items():
        if not k.startswith("ck"):
            continue
        y = n[k]
        d = x - y
        c = (x + y) * 0.5
        u = rising(d)
        v = rising(-d)
        dt = 5.0e5 / (mhz * nstep)

        def ci(a):
            return np.interp(a, np.arange(len(c)), c, period=len(c))

        z = np.r_[u, v]
        ph = u[0] * dt if len(u) else float("nan")
        edges = [edge(sh, dt) for sh in (d, -d)]
        r = dict(
            vmin=min(x.max(), -x.min(), y.max(), -y.min()),
            vmax=max(abs(x).max(), abs(y).max()),
            diff=min(d.max(), -d.min()),
            t_ps=ph,
            crossings=len(z),
            vix=abs(ci(z)).max() if len(z) else float("nan"),
            duty=((v[0] - u[0]) % len(d)) / len(d) if len(u) == len(v) == 1 else 0.0,
            slew=min(q[0] for q in edges),
            ac_width=min(q[1] for q in edges),
            ac_margin=min(q[2] for q in edges),
            ringback=max(q[3] for q in edges),
        )
        if report:
            print(
                k,
                "%4.0f mV %4.0f mV diff %3.0f mV vix %1d edges duty %5.1f %% delay%6.1fps %4.2f V/ns"
                % (
                    r["vmin"] * 1e3,
                    r["diff"] * 1e3,
                    r["vix"] * 1e3,
                    r["crossings"],
                    100 * r["duty"],
                    ph,
                    r["slew"],
                ),
            )
        out[k] = r
    return out


def clock_summary(opt, mhz, nstep=256):
    s = clock_edges(opt, mhz, nstep)
    w = min(s, key=lambda k: s[k]["vmin"])
    return dict(
        low=w,
        **{
            f: min(v[f] for v in s.values())
            for f in ["vmin", "diff", "slew", "ac_width", "ac_margin"]
        },
        **{
            f: max(v[f] for v in s.values())
            for f in ["vmax", "vix", "crossings", "ringback"]
        },
        dc=max(abs(v["duty"] - 0.5) for v in s.values()),
        extra_edges=any(v["crossings"] != 2 for v in s.values()),
    )


@lru_cache(maxsize=None)
def prbs(n):
    return max_len_seq(n)[0].astype(int)


def limits(mhz, kind="CA"):
    i = sum(mhz > n for n in [400.001, 533.34, 666.67, 800.01])
    if kind == "CA":
        return [365, 290, 205, 185][i], [285, 210, 150, 130][i]
    return [140, 90, 45, 25][i], [160, 110, 75, 55][i]


def frame(x, bits, nstep, phase_ps, ui):
    # Sample TX periods in the frame of the nominal clock. The source can be shifted
    # one tap at a time (1/nstep of the interval). Interpolate fractional sample phase.
    off = phase_ps * nstep / ui
    a = int(np.floor(off))
    b = off - a
    y = np.roll(x, nstep // 2 - a)
    yy = y * (1 - b) + np.roll(y, -1) * b
    v = yy.reshape(len(bits), nstep)
    grid = np.concatenate([v, np.roll(v, -1, axis=0)], axis=1)
    sig = grid * (np.array(bits) * 2 - 1)[:, None]
    return np.min(sig, axis=0)


def interval(v, t, lo, hi):
    # largest continuous interval containing the inside of lo to hi at given voltage
    a = np.flatnonzero(v)
    if not len(a):
        return (2 * t[-1], -2 * t[-1])
    valid = np.flatnonzero((t >= lo) & (t <= hi) & v)
    if not len(valid):
        return 2 * t[-1], -2 * t[-1]
    edges = np.diff(np.r_[False, v, False].astype(int))
    p, q = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1) - 1
    good = (t[p] <= hi) & (t[q] >= lo)
    i = np.argmax(np.where(good, (q - p), -1))
    return t[p[i]], t[q[i]]


def measure_eye(v, ui, nstep, setup, hold, ac=0.135, dc=0.09):
    # Quantize inward. Positive slack denotes early setup or late hold about center.
    h = ui / nstep
    axis = np.arange(len(v)) * h - ui
    m = v[nstep]
    left, r = interval(v >= ac, axis, -ui * 0.40, ui * 0.40)
    u, b = interval(v >= dc, axis, -ui * 0.40, ui * 0.40)
    if not (left <= b and u <= r):
        left, b = ui, -ui
    return dict(
        v=m,
        setup=-left - setup,
        hold=b - hold,
        width=b - left - setup - hold,
        delay=(left + setup + b - hold) * 0.5,
        peak=max(v),
        minslack=min(-left - setup, b - hold),
    )


@lru_cache(maxsize=130)
def rising_delays(opt, mhz):
    s = clock_edges(opt, mhz, 384)
    r = {}
    for i in range(opt.ranks):
        vals = sorted(
            (int(n.split(".")[1]), v["t_ps"])
            for n, v in s.items()
            if n.startswith("ck" + str(i))
        )
        a = np.unwrap([v for j, v in vals], period=1.0e6 / mhz)
        if mhz > 528:
            ref = rising_delays(opt, 396)[i, 0]
            period = 1.0e6 / mhz
            a += period * round((ref - a[0]) / period)
        for j, x in enumerate(a):
            r[i, j] = x
    return r


def enable_offsets(t, opt, vtt=0.0):
    """Return the die Norton current and receiver offsets, relative to VDD/2.

    At DC set every termination to the same offset vtt, then inject the
    missing current from R309's ground connection at the shunt. By
    reciprocity the fraction reaching the die is the forward transfer
    to the pull. The CKE0 receivers also share the short leg between
    the tee and R307.1 with that current.
    """
    g = t.y[0].real
    ht = t.t["tee"][0].real
    hp = t.t["pull"][0].real
    common_r = (1 - ht) / g
    leg_r = 0.0
    for s in paths()["CKE"]["out"]["CKE0"]["branch"]:
        if s == ["res", "R307"]:
            break
        leg_r += opt.loss.dc * (s[1] if s[0] == "via" else s[-1])
    else:
        raise ValueError("Missing R307 in CKE0 branch")
    current = -(0.5 * opt.vdd + vtt) / opt.cke_pull
    offsets = {}
    for name, transfer in t.t.items():
        if "." in name:
            h = transfer[0].real
            shared = common_r * hp + (leg_r if name.startswith("CKE0.") else 0)
            offsets[name] = vtt * (1 - h) + current * h * shared / ht
    return vtt * g + current * hp, offsets


def enable_wave(opt, bits, period, nstep, vtt=0.0):
    """Return receiver waveforms including non-midpoint CKE terminations."""
    w = angular_grid(period, len(bits), nstep)
    t = link(w, opt, "CKE")
    current, offsets = enable_offsets(t, opt, vtt)
    wave = solve(
        t,
        driver("CA", opt.drive, opt.corner),
        bits,
        period,
        nstep,
        opt.vdd,
        opt.scale,
        dc_current=current,
    )
    return {k: wave[k] + v for k, v in offsets.items()}


def command(opt, mhz, key, nstep=144, order=5, cycles=1, save=False):
    step = 1.0e6 / mhz
    ui = step * cycles
    bits = prbs(order)
    if key == "CKE":
        q = enable_wave(opt, bits, ui, nstep)
    else:
        w = angular_grid(ui, len(bits), nstep)
        t = link(w, opt, key)
        q = solve(
            t, driver("CA", opt.drive, opt.corner), bits, ui, nstep, opt.vdd, opt.scale
        )
    clk = rising_delays(opt, mhz)
    rows = []
    for n, v in q.items():
        if "." not in n:
            continue
        a, j = n.split(".")
        j = int(j)
        if key.startswith(("CS", "CKE", "ODT")):
            ranks = [int(next(c for c in a if c.isdigit()))]
        else:
            ranks = range(opt.ranks)
        for i in ranks:
            assert i < opt.ranks
            # At 2T use centered ideal sample. Register phase must be checked in silicon.
            shift = clk[i, j]
            z = frame(v, bits, nstep, shift, ui)
            eye = measure_eye(z, ui, nstep, *limits(mhz))
            row = dict(key=key, rank=i, tap=j, clk=shift, **eye)
            if save:
                row.update(
                    {
                        k: v0
                        for k, v0 in locals().items()
                        if k in ["v", "z", "bits", "nstep", "ui"]
                    }
                )
            rows.append(row)
    return rows


def address_pins(opt):
    return sorted(
        k
        for k in paths()
        if k.startswith(("A", "BA", "CAS", "RAS", "WE", "CKE", "CS", "ODT"))
        and (opt.ranks > 1 or k not in ("CS1_N", "ODT1"))
    )


def bus_summary(rows):
    lo = min(rows, key=lambda r: r["setup"])
    hi = min(rows, key=lambda r: r["hold"])

    def tag(row):
        return row["key"] + "." + str(row["rank"]) + "." + str(row["tap"])

    return dict(
        early=tag(lo),
        late=tag(hi),
        set=lo["setup"],
        hold=hi["hold"],
        center=0.5 * (hi["hold"] - lo["setup"]),
        aperture=lo["setup"] + hi["hold"],
        amp=min(r["v"] for r in rows),
        peak=min(r["peak"] for r in rows),
        length=len(rows),
    )


@dataclass(frozen=True)
class DataChannel(Channel):
    which: str = "write"
    dram_ron: float = 34.285714
    dram_edge: float = 3.2
    rtt_selected: float = 60.0
    rtt_other: float = math.inf
    odt_soc: int = 120
    rd_extra: float = math.inf
    series: float = 15.0
    series_l: float = 0.33
    leg_cap: float = 0.0


@lru_cache(maxsize=18)
def host_termination(odt, corner):
    # Input loading estimated from the local slope about VREF in the A523 ODT table.
    s = ibis_text().split("[Model] DQ_ODT_%d_DDR3" % odt)[1].split("[Model] ")[0]
    c = 1e12 * num(s.split("C_comp ")[1].splitlines()[0].split()[corner])
    supply = num(s.split("[Voltage Range]")[1].splitlines()[0].split()[corner])
    v = np.linspace(-0.18, 0.18, 81) + supply / 2
    val = np.zeros_like(v)
    for n in ["GND_clamp", "POWER_clamp"]:
        z = curve(s.split("[" + n + "]")[1].split("[")[0])
        val += np.interp(
            v if n.startswith("G") else supply - v, z[:, 0], z[:, 1 + corner]
        )
    g, dc = np.polyfit(v - supply / 2, val, 1)
    assert 0 < g < 0.1
    return c, 1 / g, -dc / g


def lane_index(key):
    return int(re.search("[0-9]+", key)[0]) // (
        8 if key[:2] == "DQ" and key[2].isdigit() else 1
    )


def module_segments(opt, key):
    # Compensated lengths per SO-DIMM reference B and F. Includes both sides of Rs.
    x = lane_index(key)
    z = (44.0 if key.startswith("DQS") else 60.0) * opt.m_z
    source = 3.25 / 1.1
    leg = 1.1 / 1.1
    length = (
        [15.60, 19.70, 15.70, 20.0] if opt.ranks == 1 else [24.45, 29.45, 24.45, 29.40]
    )[x]
    return z, source, length - source - leg, leg


def write_load(t, opt, key, tag):
    z, a, b, stub = module_segments(opt, key)
    cap = opt.m_cdq + (opt.leg_cap if key.startswith("DQS") else 0.0)
    t.shunt(cap, opt.rtt_selected).probe("rx").wire(z, stub * opt.m_t)
    if opt.ranks == 2:
        t.short_branch(z, stub * opt.m_t, stub, cap, opt.rtt_other)
    t.wire(z, b * opt.m_t).shunt(0.07).series(opt.series, opt.series_l).shunt(
        0.07
    ).wire(z, a * opt.m_t)
    return t


def read_network(opt, key, w):
    a = paths()[key]
    pin = a["out"][key]["pin"]
    t = Tree(w, opt.loss)
    c, r, off = host_termination(opt.odt_soc, opt.corner)
    t.shunt(c, r).probe("rx").series(a["r"], a["l"]).shunt(a["c"] + 0.028).probe("ball")
    assert not a["out"][key]["branch"]
    board(opt, t, a["trunk"][::-1], key.startswith("DQS"))
    delay = (opt.socket_odd_ps if pin % 2 else opt.socket_even_ps) * opt.td_sock
    t.probe("tail").shunt(opt.socket_cap).series(0.02).wire(
        opt.socket_z, delay, delay / 5.3
    ).shunt(0.08).probe("card")
    z, first, link, stub = module_segments(opt, key)
    cap = opt.m_cdq + (opt.leg_cap if key.startswith("DQS") else 0.0)
    t.wire(z, first * opt.m_t).shunt(0.07).series(opt.series, opt.series_l).shunt(
        0.07
    ).wire(z, link * opt.m_t)
    # DC resistance to the junction before adding the second chip and driver.
    to_junction = 1 / t.y[0].real - r
    to_driver = opt.dram_ron + opt.loss.dc * stub * opt.m_t / 6.2
    if opt.ranks == 2:
        to_driver = 1 / (1 / to_driver + 1 / (opt.rd_extra + opt.loss.dc * stub))
        t.short_branch(z, stub * opt.m_t, stub, cap, opt.rd_extra)
    t.wire(z, stub * opt.m_t).shunt(cap).probe("tx")
    # Use a constant VTT equivalent adjusted for the IBIS midpoint offset.
    resistance = to_junction + to_driver
    scale = opt.vdd / (1.500, 1.425, 1.575)[opt.corner]
    return t, scale * off * resistance / (r + resistance)


@lru_cache(maxsize=32)
def ramp_duration(vdd, r, c, slew):
    # Solve an RC reference load with linear input ramp. Output swing ±0.09 VDDQ.
    # Integrate on a 25 ohm resistor to VTT.
    tau = c / (1 / r + 1 / 25)
    peak = vdd * 25 / (r + 25)

    def objective(period):
        def crossing(t, u):
            end = min(t, period)
            a = (
                end - tau * (-math.expm1(-end / tau)) * math.exp(-(t - end) / tau)
            ) / period
            return peak * (a - 0.5) - u

        b = 0.09 * vdd
        tm = [brentq(crossing, 0, 3000, args=(v,)) for v in [-b, b]]
        return (2 * b * 1e3) / (tm[1] - tm[0]) - slew

    return brentq(objective, 0.02, 2000.0)


def data_voltages(opt, key, ui, nstep, bits):
    w = angular_grid(ui, len(bits), nstep)
    if opt.which == "write":
        t = link(w, opt, key, write_load)
        return solve(
            t, driver("DQ", opt.drive, opt.corner), bits, ui, nstep, opt.vdd, opt.scale
        )
    t, offset = read_network(opt, key, w)
    cap = opt.m_cdq + (opt.leg_cap if key.startswith("DQS") else 0.0)
    ramp = ramp_duration(opt.vdd, opt.dram_ron, cap, opt.dram_edge)
    # Midpoint at a common shift of 245ps from the symbol start.
    u = np.arange(nstep) * ui / nstep
    period = np.clip(0.5 + (u - 245.0) / ramp, 0.0, 1.0)
    assert period[0] == 0.0 and period[-1] == 1.0
    sign = np.array(bits, dtype=float) - 0.5
    x = opt.vdd * (np.outer(sign, period) + np.outer(np.roll(sign, 1), 1 - period))
    die = rfft(x.ravel()) / (1 + t.y * opt.dram_ron)
    q = t.wave(die, x.size)
    q["rx"] += offset
    return q


@lru_cache(maxsize=24)
def strobe(opt, mhz, lane, nstep=288):
    ui = 5.0e5 / mhz
    p, n = [
        data_voltages(opt, "DQS" + str(lane) + sg, ui, nstep, bits)["rx"]
        for sg, bits in zip("PN", ([1, 0], [0, 1]))
    ]
    d = p - n
    u, v = rising(d), rising(-d)
    dt = ui / nstep
    if len(u) != 1 or len(v) != 1:
        raise ArithmeticError(("extra strobe crossings", u * dt, v * dt))
    phase = u[0] * dt
    fall = (v[0] * dt - phase) % (ui * 2) - ui
    if phase < 280:
        phase += 2 * ui
    return dict(
        phase=phase,
        fall_err=fall,
        dc=fall / (2 * ui),
        amp=min(p.max(), -p.min(), n.max(), -n.min()),
        pk_diff=min(d.max(), -d.min()),
    )


def data_eye(opt, mhz, key, nstep=144, order=5, save=False):
    assert opt.which in ["write", "read"]
    lane = lane_index(key)
    ui = 5.0e5 / mhz
    bits = prbs(order)
    q = data_voltages(opt, key, ui, nstep, bits)
    tlim = limits(mhz, "DQ") if opt.which == "write" else (0.0, 0.0)
    st = strobe(opt, mhz, lane)
    phase = st["phase"]
    # A PRBS with odd length drives every bit on each polarity over two repetitions.
    pp = [frame(q["rx"], bits, nstep, a, ui) for a in (phase, phase + st["fall_err"])]
    common = np.minimum(*pp)
    stat = measure_eye(common, ui, nstep, *tlim)
    r = dict(
        key=key, lane=lane, phase=phase, r_f_ps=st["fall_err"], dqs_m=st["amp"], **stat
    )
    if save:
        r.update(bits=bits, ui=ui, grid=nstep, detail=q, envelope=common)
    return r
