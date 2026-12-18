"""Two-line reduction for unequal clock terminations or receiver loading.

The fixed profile has a single DRAM input per tap on F and two on B.
All devices use the same signed imbalance in a given calculation.
Series lines use the reference module lengths in network.module_bus.
The probes sense the chip ends of the stubs.
"""

import numpy as np

from clock_pair import Line, feed, mm, modes
from driver import Tree


def tail(w, opt):
    """Eliminate the midpoint of a star of two resistors and a shared bypass."""
    rp = opt.ck_r + opt.ck_delta_r / 2
    rn = opt.ck_r - opt.ck_delta_r / 2
    if min(rp, rn) <= 0:
        raise ValueError("Nonpositive clock termination")
    g = np.array([1 / rp, 1 / rn])
    diag = np.diag(g)[:, :, None] * np.ones_like(w)
    if opt.ck_bypass_pf is None:
        return diag.astype(complex)
    yc = 1j * w * opt.ck_bypass_pf
    yc /= 1 + (opt.ck_bypass_ohm + 1j * w * 1000 * opt.ck_bypass_nh) * yc
    if opt.ck_hold:
        # Fix only the zero-frequency component of the capacitor voltage.
        yc[w == 0] = 1 / opt.ck_bypass_ohm
    return diag - np.outer(g, g)[:, :, None] / (sum(g) + yc)


class Load:
    def __init__(self, w, opt):
        self.y = tail(w, opt)
        self.t = {}

    def prepend(self, p, n):
        self.y, transfer = feed(p, n, self.y)
        for k in self.t:
            self.t[k] = mm(self.t[k], transfer)


def card(w, opt, rank):
    if not 0 <= rank < opt.ranks <= 2:
        raise ValueError("Use an attached rank")
    load = Load(w, opt)
    if opt.ck_read_tail or opt.ck_hold:
        load.t[f"tail{rank}"] = np.eye(2)[:, :, None] * np.ones_like(w)
    z = opt.m_zck * opt.m_z
    if opt.ranks == 2:
        stub, first, last, chips = 2.05, 28.15, 17.21, 1
        spaces = [30.05, 14.65, 24.25, 27.50, 24.25, 14.65, 30.05]
    else:
        stub, first, last, chips = 2.55, 76.9, 16.1, 2
        spaces = [15.2, 20.05, 15.2]

    def wire(length, mm=None):
        line = Line(w, opt.loss).wire(z, length * opt.m_t, length if mm is None else mm)
        load.prepend(line, line)

    # The two stubs attached to a tap of card B are identical.
    stubs = []
    for c in (opt.m_cclk + opt.ck_delta_pf / 2, opt.m_cclk - opt.ck_delta_pf / 2):
        if c <= 0:
            raise ValueError("Nonpositive clock loading")
        segment = Tree(w, opt.loss).shunt(c).probe("pin")
        stubs.append(segment.wire(z, stub * opt.m_t / 1.1, stub))
    for j in reversed(range(1 + len(spaces))):
        wire(last if j == len(spaces) else spaces[j])
        v = np.zeros_like(load.y)
        for i, leg in enumerate(stubs):
            load.y[i, i] += chips * leg.y
            v[i, i] = leg.t["pin"]
        load.t[f"ck{rank}.{j}"] = v
    wire(first - stub / 1.1 - 2.84)
    # CK to CK# capacitor, not two capacitors to ground.
    load.y += modes(0j * w, 2j * w * opt.ck_cap)
    wire(2.84, 3.15)
    load.t[f"card{rank}"] = np.eye(2)[:, :, None] * np.ones_like(w)
    return load
