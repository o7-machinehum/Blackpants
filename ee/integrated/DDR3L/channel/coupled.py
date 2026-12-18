"""Selected multiconductor sections from the plotted D3-01 layout.

All DC resistances stay diagonal. Off-diagonal L and C come from the actual
projected spacing of straight runs. The return paths are ideal planes.
Bends, barrels, package and module nets are uncoupled.
"""

import numpy as np
from scipy.fft import irfft, rfft
import network as net
from driver import Tree, solve, driver
from clock_pair import Line
from cross_section import lines


class Feed(Line):
    def fork(self, branch):
        return self.shunt(g=branch.y)

    def short_branch(self, z, td, mm, c_pf=0, r=np.inf):
        return self.fork(Tree(self.w, self.loss).shunt(c_pf, r).wire(z, td, mm))


def sides(opt, w, kind, key, index):
    """Return separate ABCD source side and scalar output load for each net."""
    load = Tree(w, opt.loss)
    feed = Feed(w, opt.loss)
    path = net.paths()[key]
    prefix, suffix = path["trunk"][:index], path["trunk"][index + 1 :]
    pin = next(iter(path["out"].values()))["pin"]
    offsets = {}
    if kind == "read":
        c, r, _ = net.host_termination(opt.odt_soc, opt.corner)
        load.shunt(c, r).probe("rx").series(path["r"], path["l"]).shunt(
            path["c"] + 0.028
        )
        net.board(opt, load, prefix[::-1], False)
        net.board(opt, feed, suffix[::-1], False)
        delay = (opt.socket_odd_ps if pin % 2 else opt.socket_even_ps) * opt.td_sock
        feed.shunt(opt.socket_cap).series(0.02).wire(
            opt.socket_z, delay, delay / 5.3
        ).shunt(0.08)
        z, first, link, stub = net.module_segments(opt, key)
        feed.wire(z, first * opt.m_t, first * opt.m_t / 6.2).shunt(0.07).series(
            opt.series, opt.series_l
        ).shunt(0.07).wire(z, link * opt.m_t, link * opt.m_t / 6.2)
        if opt.ranks == 2:
            feed.short_branch(z, stub * opt.m_t, stub, opt.m_cdq, opt.rd_extra)
        feed.wire(z, stub * opt.m_t, stub * opt.m_t / 6.2).shunt(opt.m_cdq)
        offsets = {"rx": net.read_network(opt, key, w[:1])[1]}
    else:
        for tag, leg in path["out"].items():
            q = Tree(w, opt.loss)
            if kind == "write":
                net.write_load(q, opt, key, tag)
            elif kind == "CA":
                net.module_bus(q, opt, key, tag)
            else:
                raise ValueError("Unknown channel type")
            net.contact(opt, q, leg["pin"])
            if key == "CKE":
                net.enable_branch(opt, leg, q)
            else:
                net.board(opt, q, leg["branch"], False)
            load.fork(q)
        net.board(opt, load, suffix, False)
        if key == "CKE":
            net.enable_trunk(w, opt, prefix, feed)
        else:
            net.board(opt, feed, prefix, False)
        feed.package(path["r"], path["l"], path["c"] + 0.028)
    return feed, load, offsets


def factors(opt, group, span, step, second_plane):
    """Calibrate diagonal parameters against the isolated single traces."""
    inner = group.layer.startswith("In")
    if inner and group.width != 0.11 or not inner and group.width != 0.1143:
        raise ValueError("Review the cross-section for this width")
    z, td = (48.62, 6.759) if inner else (49.716, 5.823)
    z *= opt.out_z
    td *= opt.td_host
    l0, c0 = lines(inner, (group.width,), (), step, second_plane)
    inductance, cap = lines(
        inner, (group.width,) * len(span.ports), span.gaps, step, second_plane
    )
    return inductance * ((z * td) / l0[0, 0]), cap * ((td / z) / c0[0, 0])


def coupled(w, loss, ind, cap, mm):
    """ABCD by matrix functions of ZY. No modal-impedance assumption.

    State is column vectors V and I at the far end. A=cosh(sqrt(ZY)),
    B=sinhc(sqrt(ZY)) Z, C=Y sinhc(sqrt(ZY)), D=A^T for reciprocal lines.
    """
    omega = w[:, None, None]
    z = mm * (
        1j * omega * ind
        + np.eye(len(ind))
        * (loss.dc + (1 + 1j) * loss.skin * np.sqrt(500 / np.pi * omega))
    )
    y = mm * omega * (1j + loss.tan) * cap
    vals, basis = np.linalg.eig(z @ y)
    inv = np.linalg.inv(basis)
    prop = np.sqrt(vals.astype(complex))
    a = (basis * np.cosh(prop)[:, None, :]) @ inv
    f = np.ones_like(prop)
    np.divide(np.sinh(prop), prop, out=f, where=prop != 0)
    f = (basis * f[:, None, :]) @ inv
    return a, f @ z, y @ f, a.transpose(0, 2, 1)


def diag(items):
    return np.stack(items, axis=1)[:, :, None] * np.eye(len(items))


def scatter(opt, w, group, span, step, second_plane):
    count = len(group.nets)
    paths = [Feed(w, opt.loss) for i in range(count)]
    for i, mm in enumerate(span.lengths):
        if mm > 0 and i not in span.ports:
            net.board(opt, paths[i], [["trace", group.layer, group.width, mm]], False)
    abcd = [diag([getattr(path, k) for path in paths]) for k in "abcd"]
    if span.ports:
        L, C = factors(opt, group, span, step, second_plane)
        pos = np.ix_(span.ports, span.ports)
        m = span.lengths[span.ports[0]]
        if not all(abs(span.lengths[i] - m) < 1e-7 for i in span.ports):
            raise ValueError("Unequal shared run")
        for whole, sub in zip(abcd, coupled(w, opt.loss, L, C, m)):
            whole[:, pos[0], pos[1]] = sub
    return abcd


class Multi:
    """Three nearby nets. The driver iteration works at all source pins together."""

    def __init__(
        self, opt, group, kind, w, step=0.003, second_plane=True, independent=False
    ):
        self.opt, self.group, self.kind, self.w = opt, group, kind, w
        ends = [sides(opt, w, kind, k, j) for k, j in zip(group.nets, group.index)]
        feeds, self.loads, self.offsets = zip(*ends)
        self.y = diag([v.y for v in self.loads])
        self.tr = np.eye(len(group.nets))
        if independent:
            mid = [Feed(w, opt.loss) for k in group.nets]
            for t, k, j in zip(mid, group.nets, group.index):
                net.board(opt, t, [net.paths()[k]["trunk"][j]], False)
            self.feed(*[diag([getattr(t, a) for t in mid]) for a in "abcd"])
        else:
            spans = group.spans if kind == "read" else reversed(group.spans)
            for s in spans:
                self.feed(*scatter(opt, w, group, s, step, second_plane))
        self.feed(*[diag([getattr(f, a) for f in feeds]) for a in "abcd"])
        if np.max(abs(self.y - self.y.transpose(0, 2, 1))) > 1.0e-8:
            raise ArithmeticError("Check reciprocity")
        if "CKE" in group.nets:
            self.dc = net.link(w[:1], opt, "CKE")
            i = group.nets.index("CKE")
            if not np.isclose(self.dc.y[0], self.y[0, i, i], rtol=1.0e-7):
                raise ValueError("CKE load changed")

    def feed(self, a, b, c, d):
        t = np.linalg.inv(a + b @ self.y)
        self.y = (c + d @ self.y) @ t
        self.tr = self.tr @ t

    def norton(self, g):
        extra = np.asarray(g).reshape(-1, 1, 1)
        v = np.linalg.inv(self.y + np.eye(len(self.group.nets)) * extra)
        return lambda i: np.einsum("kij,jk->ik", v, i)

    def wave(self, die, n):
        at = np.einsum("kij,jk->ik", self.tr, die)
        return {
            name: {k: irfft(at[i] * h, n=n) for k, h in self.loads[i].t.items()}
            for i, name in enumerate(self.group.nets)
        }

    def drive(self, bits, ui, steps, delay=None, vtt=0.0):
        count = len(bits)
        n = count * steps
        nets = self.group.nets
        o = self.opt
        if delay is None:
            delay = np.zeros(len(nets))
        if bits.shape != (count, len(nets)) or n // 2 + 1 != len(self.w):
            raise ValueError("Incorrect number of inputs")
        phase = np.exp(-1j * np.outer(delay, self.w))
        offsets = list(self.offsets)
        if self.kind == "read":
            ramp = net.ramp_duration(o.vdd, o.dram_ron, o.m_cdq, o.dram_edge)
            u = np.arange(steps) * ui / steps
            ratio = np.clip(0.5 + (u - 245.0) / ramp, 0.0, 1.0)
            if ratio[0] != 0 or ratio[-1] != 1:
                raise ValueError("Read slew")
            sign = (bits.T.astype(float) - 0.5)[:, :, None]
            x = o.vdd * (sign * ratio + np.roll(sign, 1, axis=1) * (1 - ratio))
            die = self.norton(1 / o.dram_ron)(
                rfft(x.reshape(len(nets), -1)) * phase / o.dram_ron
            )
            wave = self.wave(die, n)
        else:
            dev = driver("CA" if self.kind == "CA" else "DQ", o.drive, o.corner)
            source = np.stack([dev.states(seq, ui, steps) for seq in bits.T], axis=1)
            if np.any(delay):
                source = irfft(rfft(source) * phase, n=n)
            currents = np.zeros((len(nets), 1))
            if "CKE" in nets:
                i = nets.index("CKE")
                currents[i, 0], offsets[i] = net.enable_offsets(self.dc, o, vtt)
            wave = solve(
                self,
                dev,
                bits[:, 0],
                ui,
                steps,
                o.vdd,
                o.scale,
                states=source,
                dc_current=currents,
            )
        for key, shifts in zip(nets, offsets):
            for pin, off in shifts.items():
                wave[key][pin] += off
        return wave
