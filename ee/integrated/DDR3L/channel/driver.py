"""Blackpants terminal model. Converts the local A523 V/T data to IBIS K coefficients.
Times in ps, capacitance pF, current A. Only for sensitivity estimates.
"""

import hashlib
import math
import re
import subprocess
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.fft import irfft, rfft, rfftfreq
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d


@lru_cache(maxsize=None)
def ibis_text():
    models = Path(__file__).resolve().parents[4] / "docs" / "a523" / "A523_hwref"
    (archive,) = models.glob("*/A523_IBIS_20230321.7z")
    raw = subprocess.check_output(
        ["7z", "x", "-so", str(archive), "A523_IBIS_20230321/a523_ddr3.ibs"]
    )
    if (
        hashlib.sha256(raw).hexdigest()
        != "99f668877d9b4b319e745e9b2c8c1e2e84fabaa9edeff01c8a7f0197190c2433"
    ):
        raise ValueError("Re-check driver extraction on the replacement A523 model")
    return raw.decode("latin1")


def num(s):
    z = re.match(r"^([-+0-9.eE]+)([pnumkGVASFeE]?)(?:[VASFs])?$", s)
    if not z:
        raise ValueError(s)
    return float(z[1]) * dict(p=1e-12, n=1e-9, u=1e-6, m=1e-3, k=1e3).get(z[2], 1)


def curve(block):
    rows = np.array(
        [
            [num(k) for k in line.split()]
            for line in block.splitlines()
            if line.strip() and line.strip()[0] in "0123456789-."
        ]
    )
    assert rows.shape[1] == 4 and np.all(np.diff(rows[:, 0]) > 0)
    return rows


class Driver:
    def __init__(self, group="CA", drive=34, corner=0, cscale=1.0):
        self.corner = corner
        self.id = group + "_" + str(drive) + "_DDR3"
        d = ibis_text().split("[Model] " + self.id)[1].split("[Model] ")[0]
        d = d.split("[End]")[0]
        self.source = d
        self.volts = num(d.split("[Voltage Range]")[1].splitlines()[0].split()[corner])
        self.C0 = 1e12 * num(d.split("C_comp ")[1].splitlines()[0].split()[corner])
        self.C = self.C0 * cscale
        self.strength = drive
        self.group = group
        self.IV = {}
        for name in ["Pulldown", "Pullup", "GND_clamp", "POWER_clamp"]:
            v = curve(d.split("[" + name + "]")[1].split("[")[0])
            self.IV[name] = v[:, 0], v[:, 1 + corner]
        self.waves = []
        for sense in ["Falling", "Rising"]:
            fxt = []
            for w in d.split("[" + sense + " Waveform]")[1:]:
                b = w.split("[")[0]
                r = num(b.split("R_fixture=")[1].split()[0])
                vb = num(
                    b.split(["V_fixture=", "V_fixture_min=", "V_fixture_max="][corner])[
                        1
                    ].split()[0]
                )
                vals = curve(b)
                fxt.append((r, vb, vals[:, 0] * 1e12, vals[:, 1 + corner]))
            assert len(fxt) == 3
            self.waves.append(fxt)
        self.ts = np.arange(0.0, 1000.0001, 1.0)
        self.k = np.array([self.extract(i) for i in range(2)])

    def iv(self, v):
        return (
            np.interp(v, *self.IV["Pulldown"]),
            np.interp(self.volts - v, *self.IV["Pullup"]),
            np.interp(v, *self.IV["GND_clamp"])
            + np.interp(self.volts - v, *self.IV["POWER_clamp"]),
        )

    def extract(self, i):
        # Use the two outer fixtures. Use VDD/2 load to cross-check the extraction.
        sample = []
        for r, vi, t, v in self.waves[i][:2]:
            x = PchipInterpolator(t, v)(self.ts)
            dx = np.gradient(gaussian_filter1d(x, 1.8), self.ts)
            pd, pu, cl = self.iv(x)
            sample.append((pd, pu, (vi - x) / r - dx * self.C - cl))
        (a, b, c), (x, y, z) = sample
        den = a * y - b * x
        assert abs(den).min() > 1e-6
        kl = (y * c - z * b) / den
        kh = (a * z - x * c) / den
        return np.array([kl, kh])

    def states(self, bits, ui, nsteps):
        # Uniform symbol grid, input transitions aligned at t=0. All symbols end in the full static state.
        bits = np.array(bits, int)
        out = np.stack((1 - bits, bits), axis=1)
        change = bits != np.roll(bits, 1)
        data = np.repeat(out[:, :, None], nsteps, 2).astype(float)
        tt = np.arange(nsteps) * (ui / nsteps)
        for direction in [0, 1]:
            u = np.stack([np.interp(tt, self.ts, y) for y in self.k[direction]])
            data[change & (bits == direction)] = u
        return data.transpose(1, 0, 2).reshape(2, -1)


@lru_cache
def driver(group="CA", drive=34, corner=0):
    return Driver(group, drive, corner)


@dataclass(frozen=True)
class RLGC:
    tan: float = 0.017
    dc: float = 0.006
    skin: float = 0.076

    def segment(self, w, delay, z, mm):
        # Thick copper, skin coefficient in ohm/mm at 1GHz. Include the skin reactance.
        zs = 1j * w * (delay * z) + mm * (
            self.dc + (1 + 1j) * self.skin * np.sqrt((500 / np.pi) * w)
        )
        ys = w * (delay / z) * (1j + self.tan)
        gamma = np.sqrt(zs * ys)
        q = np.sinh(gamma) / np.where(gamma == 0, 1.0, gamma)
        q[gamma == 0] = 1.0
        return np.cosh(gamma), zs * q, ys * q


class Tree:
    def __init__(self, w, loss=RLGC()):
        self.w = w
        self.loss = loss
        self.y = 0.0 * w + 0j
        self.t = {}

    def probe(self, name):
        assert name not in self.t
        self.t[name] = np.ones_like(self.w, dtype=complex)
        return self

    def shunt(self, c_pf=0, r=math.inf, g=0.0):
        self.y += 1 / r + g + 1j * self.w * c_pf
        return self

    def series(self, r=0.0, l_nh=0.0):
        z = r + 1j * self.w * (1000 * l_nh)
        v = 1 / (1 + z * self.y)
        self.y *= v
        for k in self.t:
            self.t[k] *= v
        return self

    def wire(self, z, td, mm=None):
        assert td > 0 and z > 0
        if mm is None:
            mm = td / 6.2
        a, b, c = self.loss.segment(self.w, td, z, mm)
        v = 1.0 / (a + b * self.y)
        self.y = (c + a * self.y) * v
        for k in self.t:
            self.t[k] *= v
        return self

    def fork(self, other):
        assert not set(other.t) & set(self.t)
        self.t.update(other.t)
        self.y += other.y
        return self

    def short_branch(self, z, td, mm, c_pf=0.0, r=math.inf, name=""):
        u = Tree(self.w, self.loss).shunt(c_pf, r)
        if name:
            u.probe(name)
        return self.fork(u.wire(z, td, mm))

    def package(self, ohm, l_nh, c_pf):
        return self.shunt(c_pf).series(ohm, l_nh)

    def norton(self, g):
        transfer = 1 / (g + self.y)
        return lambda current: current * transfer

    def wave(self, die, n):
        return {key: irfft(die * h, n=n) for key, h in self.t.items()}


def angular_grid(ui, count, nstep):
    return 2 * np.pi * rfftfreq(count * nstep, ui / nstep)


def solve(
    t,
    dev,
    bits,
    ui,
    nstep,
    vdd=1.35,
    conduct_scale=1.0,
    maxtol=0.000002,
    report=False,
    states=None,
    dc_current=0.0,
):
    n = nstep * len(bits)
    assert len(t.w) == 1 + n // 2
    kl, kh = dev.states(bits, ui, nstep) if states is None else states
    # Approximation: preserve nominal impedance, contract the IBIS voltage axis.
    ratio = vdd / dev.volts
    # Norton equivalent at die, v=0 refers to local half-supply. Linear shunt
    # cancels at the fixed point. C_comp explicitly present in the linear part.
    g = (1.0 / dev.strength) * conduct_scale * [1.0, 0.85, 1.18][dev.corner]
    voltage = t.norton(g + 1j * t.w * dev.C)
    x = irfft(voltage(rfft((kh - kl) * (0.5 * vdd) * g)), n=n)
    err = 1e3
    for j in range(160):
        il, ih, ic = dev.iv(x / ratio + dev.volts * 0.5)
        current = g * x - (conduct_scale * (kl * il + kh * ih) + ic) * ratio
        # Optional Norton source at the die, for termination voltages
        # displaced from ideal VDD/2. Recover receiver offsets separately.
        vdie = voltage(rfft(current + dc_current))
        x1 = irfft(vdie, n=n)
        norm = abs(x1 - x).max()
        if norm < maxtol:
            break
        if norm > max(2.0, 2.1 * err) or not np.isfinite(norm):
            raise ArithmeticError((dev.id, j, norm))
        x = 0.87 * x1 + 0.13 * x
        err = norm
    else:
        raise ArithmeticError(("divergence", norm))
    if report:
        print("driver", dev.id, dev.corner, j, norm, x.min(), x.max())
    out = t.wave(vdie, n)
    out["die"] = x1
    return out


def verify_fixtures(ui=1250, nstep=256, bits=(0, 1), corner=0, drive=34, group="CA"):
    m = driver(group, drive, corner)
    w = angular_grid(ui, len(bits), nstep)
    t = Tree(w).shunt(0, 50).probe("load")
    q = solve(t, m, bits, ui, nstep, m.volts)["load"] + m.volts / 2
    for i in [0, 1]:
        r, vi, ts, v = m.waves[i][2]
        err = q[i * nstep : (i + 1) * nstep] - np.interp(
            np.arange(nstep) * ui / nstep, ts, v
        )
        assert abs(err).max() < 0.008


def verify_solver():
    for corner in (0, 1, 2):
        for group in ("CA", "DQ"):
            for drive in (34, 40):
                verify_fixtures(corner=corner, drive=drive, group=group)
    # Lossless terminated line, edge propagates by time of flight and amplitude is unchanged.
    w = angular_grid(1000, 2, 256)
    line = Tree(w, RLGC(0, 0, 0)).shunt(r=50).probe("u").wire(50, 50).wire(50, 200)
    assert (
        abs(line.y - 1 / 50).max() < 1e-12
        and abs(line.t["u"] - np.exp(-250j * w)).max() < 1e-10
    )
