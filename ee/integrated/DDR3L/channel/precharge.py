"""Slow clock termination state in short, periodic CK/CK# waveform solves.

Each populated branch ends in two resistors sharing a bypass to VDD.  On
a run of tens of nanoseconds its mean capacitor voltage can differ from
that of a perpetual clock.  Hold the mean during a short measurement and
retain the full frequency response at nonzero frequencies. Bias in volts
is relative to VDD/2. Use charge conservation to estimate the slow change.
"""

from dataclasses import replace
import numpy as np
from clock_pair import Clock


class Held(Clock):
    def __init__(self, w, opt):
        if len(opt.ck_hold) != opt.ranks or not np.isfinite(opt.ck_hold).all():
            raise ValueError("Need the mean midpoint potential of each populated rank")
        if not opt.ck_bypass_pf or opt.ck_bypass_ohm <= 0 or w[0] != 0:
            raise ValueError("Require a finite bypass, positive ESR and a DC sample")
        super().__init__(w)
        self.bias = tuple(opt.ck_hold) + (0.0,) * (2 - opt.ranks)
        self.injection = np.zeros(2)

    def add_load(self, lines, admittance, probes):
        start = self.y[:, :, 0].real.copy()
        ix = len(self.branches)
        super().add_load(lines, admittance, probes)
        # At DC a branch driven at its tail potential draws no current.
        y = self.y[:, :, 0].real - start
        self.injection += y.sum(axis=1) * self.bias[ix]

    def drive(self, leads, middle, trunks, parts):
        # There are no resistive shunts in the trunk. Its no-load drop
        # is zero, so this Thevenin voltage is also seen at the die.
        source = np.linalg.solve(self.y[:, :, 0].real, self.injection)
        super().drive(leads, middle, trunks, parts)
        self.current = self.y[:, :, 0].real @ source
        self.offset = {}
        # Solve the DC probe offsets at zero die drive. All nonzero
        # harmonics retain the normal passive transfer functions.
        v = -source
        for tag, transfer in (
            ("C339", self.to_source_cap),
            ("C338", self.to_split_cap),
            ("tee", self.to_fork),
        ):
            v = transfer[:, :, 0].real @ v
            self.offset[tag] = v + source
        for (transfer, probes), bias in zip(self.branches, self.bias, strict=True):
            v = transfer[:, :, 0].real @ (self.offset["tee"] - bias)
            for name, probe in probes.items():
                self.offset[name] = probe[:, :, 0].real @ v + bias

    def transient(self, opt, bits, ui, nstep, report):
        self.n = len(bits) * nstep
        return super().transient(opt, bits, ui, nstep, report)

    def norton(self, g):
        voltage = super().norton(g)

        def transfer(current):
            z = current.copy()
            z[:, 0] += self.n * self.current
            return voltage(z)

        return transfer

    def wave(self, die, n):
        data = super().wave(die, n)
        for name, v in data.items():
            v += self.offset[name][:, None]
        return data


def means(waves, opt):
    """DC equilibrium potential of each unforced termination."""
    g, _ = loads(opt)
    v = np.stack([waves[f"tail{i}"].mean(axis=1) for i in range(opt.ranks)])
    return (v * g).sum(axis=1) / g.sum(axis=1)


def loads(opt):
    """Two tail conductances per populated rank and the corresponding ESR."""
    cfg = [opt.for_clock(i) for i in range(opt.ranks)]
    g = 1.0 / np.array(
        [[q.ck_r + q.ck_delta_r / 2, q.ck_r - q.ck_delta_r / 2] for q in cfg]
    )
    return g, np.array([q.ck_bypass_ohm for q in cfg])


def rates(waves, opt):
    """Each rank's capacitor voltage slope in volts per microsecond."""
    pf = np.array([opt.for_clock(i).ck_bypass_pf for i in range(opt.ranks)])
    return current(waves, opt) * 1.0e6 / pf


def current(waves, opt):
    """Mean charging currents, A into bypass capacitors (positive raises bias)."""
    if len(opt.ck_hold) != opt.ranks:
        raise ValueError("Use a held-bias solution")
    g, esr = loads(opt)
    return (means(waves, opt) - opt.ck_hold) / (1.0 / g.sum(axis=1) + esr)


def at_rest(opt, f, high=False, steps=128):
    from network import differential

    cfg = replace(opt, ck_hold=(), ck_read_tail=True)
    return means(differential(cfg, f, steps, bits=(int(high),) * 2), cfg)


def steady(opt, f, steps=128):
    from network import differential

    cfg = replace(opt, ck_hold=(), ck_read_tail=True)
    return means(differential(cfg, f, steps), cfg)
