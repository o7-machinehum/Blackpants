"""D3-01 2D quasi-static cross-sections. Distances in millimetres.

Finite-volume electrostatic extraction of Maxwell capacitance matrices.
Compute the series inductance matrix from another solution with epsilon_r=1.
Vertical copper walls, nominal dielectrics and continuous reference planes.
"""

from functools import lru_cache
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import splu

EPS = 8.8541878128e-3  # pF/mm
T0 = 1e9 / 299792458  # ps/mm


def grid(keys, step):
    """Grade towards a coarser grid in open space."""
    seq = np.unique(np.round(keys, 10))
    out = [seq[0]]
    for a, b in zip(seq, seq[1:]):
        d = b - a
        weights = [1]
        while sum(weights) * step < d:
            n = len(weights) + 1
            weights = [1.21 ** min(i, n - 1 - i) for i in range(n)]
        out.extend((a + np.cumsum(weights) * d / sum(weights)).tolist())
        out[-1] = b
    return np.array(out)


def capacitance(xs, ys, cond, eps):
    n = len(xs) * len(ys)
    idx = np.arange(n, dtype=int).reshape(len(ys), len(xs))
    dx = np.diff(xs)
    dy = np.diff(ys)
    # Each face is the sum of two half-faces adjacent to the edge.
    gx = (eps * dy[:, None]) * 0.5 / dx[None, :]
    gy = (eps * dx[None, :]) * 0.5 / dy[:, None]
    hx = gx[:-1, :] + gx[1:, :]
    hy = gy[:, :-1] + gy[:, 1:]
    row = np.r_[idx[1:-1, :-1].ravel(), idx[:-1, 1:-1].ravel()]
    col = np.r_[idx[1:-1, 1:].ravel(), idx[1:, 1:-1].ravel()]
    vals = np.r_[hx.ravel(), hy.ravel()]
    mat = coo_matrix(
        (
            np.r_[vals, vals, -vals, -vals],
            (np.r_[row, col, row, col], np.r_[row, col, col, row]),
        ),
        shape=(n, n),
    ).tocsc()
    (free,) = np.where(cond.ravel() < 0)
    # Eliminate non-electrode nodes then sum charge on each conductor.
    f = cond.ravel()
    drive = np.equal.outer(f, np.arange(1, f.max() + 1)).astype(float)
    k = mat @ drive
    inner = splu(mat[free, :][:, free])
    drive[free] = -inner.solve(k[free])
    return (k.T @ drive) * EPS


@lru_cache(maxsize=512)
def lines(
    inner,
    widths,
    gaps,
    step=0.003,
    second_plane=True,
    *,
    dielectric_scale=1.0,
    dk_shift=0.0,
):
    """Return L and C per mm. Scale the insulation only when exploring tolerances."""
    if (
        dielectric_scale <= 0
        or dk_shift <= -3
        or not np.isfinite([dielectric_scale, dk_shift]).all()
    ):
        raise ValueError("Check dielectric thickness and relative permittivity")
    if len(widths) != len(gaps) + 1 or min(*widths, *gaps, step) <= 0:
        raise ValueError("One more width than gap required")
    edge = [0.0]
    for i, w in enumerate(widths):
        if i:
            edge.append(edge[-1] + gaps[i - 1])
        edge.append(edge[-1] + w)
    h, t, eps = (0.1016, 0.01524, 4.2) if inner else (0.07366, 0.04064, 4.0)
    h *= dielectric_scale
    eps += dk_shift
    high = h + t
    wrap = 0.0127
    xleft, xright = -2.0, edge[-1] + 2.0
    xs = grid(
        [
            xleft,
            xright,
            *edge,
            *[a + (-1) ** (i + 1) * wrap for i, a in enumerate(edge)],
        ],
        step,
    )
    yr = [0, h, h + wrap, high]
    if inner:
        yr.append(high + 0.1778 * dielectric_scale)
        if not second_plane:
            yr.append(2.0)
    else:
        yr.extend([high + wrap, 2.0])
    ys = grid(yr, step)
    cond = np.full((len(ys), len(xs)), -1)
    cond[[0, -1], :] = 0
    cond[:, [0, -1]] = 0
    x = (xs[:-1] + xs[1:])[None, :] * 0.5
    y = (ys[:-1] + ys[1:])[:, None] * 0.5
    er = np.where(y < h, eps, 4.0 + dk_shift if inner else 1.0) + 0.0 * x
    if not inner:
        er[(y >= h)[:, 0] & (y < h + wrap)[:, 0], :] = 3.6
    for i, (a, b) in enumerate(zip(edge[::2], edge[1::2])):
        cond[
            (xs[None, :] >= a - 1e-9)
            & (xs[None, :] <= b + 1e-9)
            & (ys[:, None] >= h - 1e-9)
            & (ys[:, None] <= high + 1e-9)
        ] = i + 1
        if not inner:
            er[(x > a - wrap) & (x < b + wrap) & (y > h) & (y < high + wrap)] = 3.6
    cap = capacitance(xs, ys, cond, er)
    air = capacitance(xs, ys, cond, np.ones_like(er))
    # L in pH/mm, C in pF/mm, sqrt(L*C) in ps/mm.
    inductance = T0 * T0 * np.linalg.inv(air)
    return inductance, cap


def modes(inner, width, gap, step=0.003, second_plane=True):
    L, C = lines(inner, (width, width), (gap,), step, second_plane)

    def mode(h):
        a = L[0, 0] + h * L[0, 1]
        b = C[0, 0] + h * C[0, 1]
        return ((a / b) ** 0.5, (a * b) ** 0.5)

    return (*mode(1), *mode(-1), L[0, 1] / L[0, 0], -C[0, 1] / C[0, 0])
