"""Check the clock reduction by solving for every node in CK and CK#.

The production calculation reduces a pair of coupled two-ports in even and
odd modes. This reference stamps the physical capacitors and resistor
between pins directly and solves Kirchhoff's current equations. It uses
the same loss, parasitics, IBIS and card dimensions. Agreement tests the
network algebra and branch order, without validating those assumptions.
"""

from dataclasses import replace
from collections import defaultdict
import os
import unittest
import numpy as np
from scipy.fft import irfft, rfft

import driver
import network as net


class Node:
    def __init__(self, circuit, position=None):
        self.c = circuit
        self.pos = circuit.new() if position is None else position

    def shunt(self, c_pf=0.0, r=np.inf, g=0.0):
        self.c.y[self.pos, self.pos] += 1j * self.c.w * c_pf + 1 / r + g
        return self

    def series(self, r=0.0, l_nh=0.0):
        step = self.c.new()
        self.c.between(self.pos, step, 1 / (r + 1j * self.c.w * 1000 * l_nh))
        self.pos = step
        return self

    def wire(self, z, td, mm=None):
        # Convert each lossy line segment into an equivalent pi section.
        a, b, _ = self.c.cfg.loss.segment(
            self.c.w, td, z, mm if mm is not None else td / 6.2
        )
        return self.shunt(g=(a - 1) / b).series(b).shunt(g=(a - 1) / b)

    def tap(self, name):
        self.c.probes[name].append(self.pos)
        return self


class Nodal:
    def new(self):
        self.size += 1
        return self.size - 1

    def between(self, p, n, g):
        self.y[p, p] += g
        self.y[n, n] += g
        self.y[p, n] -= g
        self.y[n, p] -= g

    def __init__(self, cfg, w):
        self.w = w
        self.cfg = cfg
        self.y = defaultdict(lambda: np.zeros_like(w, dtype=complex))
        self.size = 0
        self.probes = defaultdict(list)
        self.forced = {}
        parts = cfg.ck_parts
        # Both routes start at the tee and are built outwards.
        for j, pol in enumerate("PN"):
            host = net.paths()["CK" + pol]
            trunk = host["trunk"]
            tee = Node(self).tap("tee")
            for rank in (0, 1):
                contact = host["out"][f"CK{rank}{pol}"]
                path = contact["branch"]
                i = path.index(["L", f"L{302 + 2 * rank + j}"])
                t = net.board(cfg, Node(self, tee.pos), path[:i][::-1], True).shunt(
                    0.108
                )
                if rank == 1 and cfg.ck2 == "open":
                    continue
                t.series(parts.coil_z(w, 2 * rank + j)).shunt(0.108)
                net.board(cfg, t, path[i + 1 :][::-1], True)
                td = (
                    cfg.socket_odd_ps if contact["pin"] % 2 else cfg.socket_even_ps
                ) * cfg.td_sock
                t.shunt(cfg.socket_cap).series(0.02).wire(
                    cfg.socket_z, td, td / 5.3
                ).shunt(0.08).tap(f"card{rank}")
                self.card(t, rank, -1 if j else 1)
            net.board(cfg, tee, trunk[9:], True).shunt(parts.cap_pad_pf).tap("C338")
            net.board(cfg, tee, trunk[6:9], True)
            tee.shunt(0.108).series(parts.coil_z(w, 4 + j)).shunt(0.108)
            net.board(cfg, tee, trunk[4:5], True).shunt(parts.cap_pad_pf).tap("C339")
            net.board(cfg, tee, trunk[:4], True)
            tee.shunt(host["c"] + 0.028).series(host["r"], host["l"]).tap("die")
        self.between(*self.probes["C338"], parts.cap_y(w))
        self.between(*self.probes["C339"], parts.cap_y(w, source=True))
        for rank in (0, 1):
            if f"shunt{rank}" in self.probes:
                self.between(
                    *self.probes[f"shunt{rank}"], 1j * w * cfg.for_clock(rank).ck_cap
                )
        if cfg.ranks == 1 and cfg.ck2 == "as_built":
            self.between(*self.probes["card1"], 1 / cfg.ck_1r_load)
        if cfg.ck_bypass_pf is not None:
            for rank in range(cfg.ranks):
                q = cfg.for_clock(rank)
                mid = Node(self)
                for sign, node in zip([1, -1], self.probes[f"tail{rank}"], strict=True):
                    self.between(node, mid.pos, 1 / (q.ck_r + sign * q.ck_delta_r / 2))
                if not (cfg.ck_read_tail or cfg.ck_hold):
                    self.probes.pop(f"tail{rank}")
                mid.series(q.ck_bypass_ohm, q.ck_bypass_nh).shunt(q.ck_bypass_pf)
                if cfg.ck_hold:
                    self.forced[mid.pos] = cfg.ck_hold[rank]
        self.solve()

    def card(self, t, rank, sign):
        q = self.cfg.for_clock(rank) if rank < self.cfg.ranks else self.cfg
        z = q.m_zck * q.m_z
        if q.ranks == 1:
            if rank == 1:
                t.shunt(0.15)
                return
            leg, first, tail, devices = 2.55, 76.9, 16.1, 2
            spaces = [15.2, 20.05, 15.2]
        else:
            leg, first, tail, devices = 2.05, 28.15, 17.21, 1
            spaces = [30.05, 14.65, 24.25, 27.50, 24.25, 14.65, 30.05]
        t.wire(z, 2.84 * q.m_t, 3.15).tap(f"shunt{rank}")
        for i, mm in enumerate([first - leg / 1.1 - 2.84, *spaces]):
            t.wire(z, mm * q.m_t, mm)
            for chip in range(devices):
                stub = (
                    Node(self, t.pos)
                    .wire(z, leg * q.m_t / 1.1, leg)
                    .shunt(q.m_cclk + sign * q.ck_delta_pf / 2)
                )
                if chip == 0:
                    stub.tap(f"ck{rank}.{i}")
        t.wire(z, tail * q.m_t, tail)
        if q.ck_bypass_pf is None:
            t.shunt(r=q.ck_r + sign * q.ck_delta_r / 2)
        else:
            t.tap(f"tail{rank}")

    def solve(self):
        ports = self.probes["die"]
        interior = sorted(set(range(self.size)) - set(ports))
        turn = np.argsort(interior + ports)
        f = len(self.w)
        self.offset = np.zeros(self.size, complex)
        self.ports = np.zeros(2, complex)
        self.input = np.empty((f, 2, 2), complex)
        self.t = np.empty((f, self.size, 2), complex)
        # Solve separately for two unit excitations. Bound peak memory.
        for i in range(0, f, 32):
            n = min(32, f - i)
            a = np.zeros((n, self.size, self.size), complex)
            for (p, q), value in self.y.items():
                a[:, turn[p], turn[q]] = value[i : i + n]
            if i == 0 and self.forced:
                # Pin the actual capacitor nodes at DC. Solve the other
                # node equations with both die ports at zero, then record
                # the supply current at each port and every node offset.
                for node in self.forced:
                    a[0, turn[node], :] = 0.0
                    a[0, turn[node], turn[node]] = 1.0
                rhs = np.zeros(len(interior))
                for node, v in self.forced.items():
                    rhs[turn[node]] = v
                bias = np.linalg.solve(a[0, :-2, :-2], rhs)
                self.offset[interior] = bias
                self.ports = -a[0, -2:, :-2] @ bias
            h = np.linalg.solve(a[:, :-2, :-2], -a[:, :-2, -2:])
            self.t[i : i + n, interior, :] = h
            self.t[i : i + n, ports, :] = np.eye(2)
            self.input[i : i + n] = a[:, -2:, :-2] @ h + a[:, -2:, -2:]

    def norton(self, g):
        z = np.linalg.inv(self.input + g[:, None, None] * np.eye(2))

        def voltage(current):
            cur = current.copy()
            cur[:, 0] += self.ports * 2 * (len(self.w) - 1)
            return np.einsum("fij,jf->if", z, cur)

        return voltage

    def wave(self, die, n):
        x = np.einsum("fij,jf->if", self.t, die)
        x[:, 0] += n * self.offset
        return {
            k: irfft(x[v], n=n)
            for k, v in self.probes.items()
            if not k.startswith("shunt")
        }


def reference(cfg, mhz, steps):
    ui = 5e5 / mhz
    w = driver.angular_grid(ui, 2, steps)
    model = Nodal(cfg, w)
    dev = driver.driver("CA", cfg.drive, cfg.corner)
    states = [dev.states([1 - i, i], ui, steps) for i in (0, 1)]
    states[1] = irfft(rfft(states[1]) * np.exp(-1j * w * cfg.die_skew_ps), n=2 * steps)
    return driver.solve(
        model,
        dev,
        [1, 0],
        ui,
        steps,
        cfg.vdd,
        cfg.scale,
        maxtol=1e-6,
        states=np.stack(states, axis=1),
    )


class ClockNodes(unittest.TestCase):
    def test_held(self):
        for ranks, mode in [(1, "open"), (1, "as_built"), (2, "as_built")]:
            opt = net.Channel(
                vdd=1.283,
                corner=1,
                ranks=ranks,
                ck2=mode,
                ck_delta_pf=-0.15,
                ck_delta_r=3.0,
                ck_hold=(-0.030, 0.022)[:ranks],
                die_skew_ps=12.0,
                ck_parts=net.ClockParts(
                    archive_dir=os.environ.get("MURATA_MODELS", "")
                ),
            )
            wave = net.differential(opt, 336, 128)
            check = reference(opt, 336, 128)
            self.assertEqual(set(wave), set(check))
            for k in wave:
                np.testing.assert_allclose(
                    wave[k], check[k], rtol=0, atol=2.0e-7, err_msg=k
                )

    def test_separate_clock_inputs(self):
        for bias in [(), (-0.038, 0.017)]:
            opt = net.Channel(
                vdd=1.283,
                corner=1,
                ck_delta_pf=-0.15,
                ck_delta_r=3.0,
                ck_hold=bias,
                die_skew_ps=11.0,
                ck_read_tail=True,
                ck_second=net.ClockLoad(
                    0.925, 0.15, 29, -1.0, 3.55, 52000.0, 1.45, 0.13
                ),
                ck_parts=net.ClockParts(
                    archive_dir=os.environ.get("MURATA_MODELS", "")
                ),
            )
            wave = net.differential(opt, 336, 128)
            check = reference(opt, 336, 128)
            self.assertEqual(set(wave), set(check))
            for k in wave:
                np.testing.assert_allclose(
                    wave[k], check[k], rtol=0, atol=2.0e-7, err_msg=k
                )

    def test_unbalanced_card(self):
        for ranks, mode, sense in [
            (1, "open", -1),
            (1, "as_built", 1),
            (2, "as_built", -1),
        ]:
            opt = net.Channel(
                vdd=1.355,
                corner=1,
                ranks=ranks,
                ck2=mode,
                ck_delta_pf=0.15 * sense,
                ck_delta_r=-3 * sense,
                m_cclk=1.325,
                die_skew_ps=12,
                ck_parts=net.ClockParts(
                    archive_dir=os.environ.get("MURATA_MODELS", "")
                ),
            )
            f = 336 if ranks == 2 else 324
            wave = net.differential(opt, f, 128)
            check = reference(opt, f, 128)
            self.assertEqual(set(wave), set(check))
            for key in check:
                np.testing.assert_allclose(
                    wave[key], check[key], rtol=0.0, atol=2e-7, err_msg=key
                )
            # Both reductions should agree at zero mismatch.
            z = replace(opt, ck_delta_pf=1.0e-12, ck_delta_r=0)
            y = net.differential(z, f, 128)
            w = net.differential(replace(z, ck_delta_pf=0), f, 128)
            for key in y:
                np.testing.assert_allclose(
                    y[key], w[key], rtol=0.0, atol=2.0e-10, err_msg=key
                )

    def test_every_receiver(self):
        for ranks, links, skew in [
            (1, "open", 0),
            (1, "as_built", 12),
            (2, "as_built", -12),
        ]:
            with self.subTest(ranks=ranks, links=links):
                parts = net.ClockParts(archive_dir=os.getenv("MURATA_MODELS", ""))
                if skew:
                    parts = replace(
                        parts, inductors=(6.664, 6.936, 7.65, 7.35, 6.3, 6.1)
                    )
                cfg = net.Channel(
                    vdd=1.283,
                    corner=1,
                    ranks=ranks,
                    ck2=links,
                    ck_parts=parts,
                    die_skew_ps=skew,
                )
                f = 324 if ranks == 1 else 336
                result = net.differential(cfg, f, 128)
                check = reference(cfg, f, 128)
                self.assertEqual(set(result), set(check))
                for name, wave in result.items():
                    np.testing.assert_allclose(
                        wave, check[name], rtol=0.0, atol=2e-7, err_msg=name
                    )
