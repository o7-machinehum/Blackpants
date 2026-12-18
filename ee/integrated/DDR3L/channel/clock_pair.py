"""Coupled CK and CK# loads with independent pin and mounting parasitics.

Frequencies run along the last axis. A 2 by 2 admittance or transfer
matrix relates voltages and currents on the positive and negative lines.
All passive transfer matrices go from source towards the receivers.
"""

import math
import numpy as np
from scipy.fft import rfft, irfft
from driver import solve, driver


def inverse(x):
    a, b = x[0]
    c, d = x[1]
    return np.array([[d, -b], [-c, a]]) / (a * d - b * c)


def mv(mat, vec):
    return np.einsum("ijf,jf->if", mat, vec)


def mm(a, b):
    return np.einsum("ijf,jkf->ikf", a, b)


def modes(even, odd):
    # Vcommon = (Vp+Vn)/2, Vodd = (Vp-Vn)/2.
    a = (even + odd) * 0.5
    b = (even - odd) * 0.5
    return np.array([[a, b], [b, a]])


class Line:
    """Chain matrix of a path. Prepend segments from sink to source."""

    def __init__(self, w, loss):
        self.w = w
        self.loss = loss
        self.a = self.d = np.ones_like(w, dtype=complex)
        self.b = self.c = 0j * w

    def prepend(self, a, b, c):
        # All individual RLC sections and uniform lines here have A == D.
        self.a, self.b, self.c, self.d = (
            a * self.a + b * self.c,
            a * self.b + b * self.d,
            c * self.a + a * self.c,
            c * self.b + a * self.d,
        )
        return self

    def series(self, r=0, l_nh=0):
        return self.prepend(1, r + 1j * self.w * 1000 * l_nh, 0)

    def shunt(self, c_pf=0, r=math.inf, g=0):
        return self.prepend(1, 0, 1 / r + 1j * self.w * c_pf + g)

    def wire(self, z, td, mm):
        return self.prepend(*self.loss.segment(self.w, td, z, mm))

    def package(self, r, inductance, c):
        return self.shunt(c).series(r, inductance)


def feed(p, n, load):
    """Resolve Vin=(A+B Yload)Vout, Iin=(C+D Yload)Vout."""
    a, b, c, d = [np.stack([getattr(p, k), getattr(n, k)]) for k in "abcd"]
    eye = np.eye(2)[:, :, None]
    v = inverse(a[:, None] * eye + b[:, None] * load)
    y = mm(c[:, None] * eye + d[:, None] * load, v)
    return y, v


class Clock:
    def __init__(self, w):
        self.w = w
        self.y = np.zeros((2, 2, len(w)), dtype=complex)
        self.branches = []

    def branch(self, lines, even, odd):
        if even.t.keys() != odd.t.keys():
            raise ValueError("Different probes in clock modes")
        self.add_load(
            lines, modes(even.y, odd.y), {k: modes(even.t[k], odd.t[k]) for k in even.t}
        )

    def add_load(self, lines, admittance, probes):
        y, transfer = feed(*lines, admittance)
        self.y += y
        self.branches.append((transfer, probes))

    def drive(self, leads, middle, trunks, parts):
        # The capacitor pads sit 0.320 mm upstream of the rank splits.
        self.y, self.to_fork = feed(*leads, self.y)
        pad = 1j * self.w * parts.cap_pad_pf
        self.y += modes(pad, pad + 2 * parts.cap_y(self.w))
        # L306 and L307 carry both ranks. Preserve separate leg impedances
        # through the matrix operations at the two shunt capacitors.
        self.y, self.to_split_cap = feed(*middle, self.y)
        self.y += modes(pad, pad + 2 * parts.cap_y(self.w, source=True))
        self.y, self.to_source_cap = feed(*trunks, self.y)

    def norton(self, g):
        v = inverse(self.y + g * np.eye(2)[:, :, None])
        return lambda current: mv(v, current)

    def wave(self, die, n):
        upstream = mv(self.to_source_cap, die)
        pad = mv(self.to_split_cap, upstream)
        tee = mv(self.to_fork, pad)
        waves = {
            "C339": irfft(upstream, n=n),
            "C338": irfft(pad, n=n),
            "tee": irfft(tee, n=n),
        }
        for transfer, probes in self.branches:
            branch = mv(transfer, tee)
            for k, sensor in probes.items():
                if k in waves:
                    raise ValueError(f"Duplicate clock probe {k}")
                waves[k] = irfft(mv(sensor, branch), n=n)
        return waves

    def transient(self, opt, bits, ui, nstep, report):
        dev = driver("CA", opt.drive, opt.corner)
        p = dev.states(bits, ui, nstep)
        n = dev.states(1 - np.asarray(bits), ui, nstep)
        if opt.die_skew_ps:
            n = irfft(rfft(n) * np.exp(-1j * self.w * opt.die_skew_ps), n=n.shape[-1])
        return solve(
            self,
            dev,
            bits,
            ui,
            nstep,
            opt.vdd,
            opt.scale,
            maxtol=1e-6,
            report=report,
            states=np.stack((p, n), axis=1),
        )
