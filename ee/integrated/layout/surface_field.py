"""Estimate Maxwell capacitance on a periodically repeated plane of copper.
Lateral FFT reduces a finite-volume mesh to vertical tridiagonal systems.
Lengths in mm, output in fF. Only uniform layers and constant copper thickness.
"""

from __future__ import annotations
from math import ceil
import numpy as np
from scipy.fft import rfft2, irfft2
from scipy.sparse.linalg import cg, LinearOperator
from scipy.ndimage import binary_erosion

EPS = 8.8541878128


def slab(
    ny,
    nx,
    step,
    h=0.07366,
    thickness=0.04064,
    dielectric=4.0,
    upper=1.0,
    *,
    metal_steps=None,
):
    """Green operator for a uniform lateral lattice. Remote top is open."""
    if not (
        min(ny, nx) >= 2
        and all(
            np.isfinite(q) and q > 0 for q in (step, h, thickness, dielectric, upper)
        )
    ):
        raise ValueError("Positive dimensions and dielectric constants required")
    if metal_steps is not None and (
        not isinstance(metal_steps, int) or metal_steps < 1
    ):
        raise ValueError("Need at least one vertical interval")
    nz = metal_steps or ceil(thickness / step)
    eig = 4 * (
        np.sin(np.pi * np.fft.rfftfreq(nx)) ** 2
        + np.sin(np.pi * np.fft.fftfreq(ny))[:, None] ** 2
    )

    def through(t, er, m):
        # Connect adjacent faces by m finite-volume cells in series.
        dz = t / m
        rate = er * step**2 / dz
        return rate + 0.5 * eig * er * dz, rate

    m = ceil(h / step)
    low, g = through(h, dielectric, m)
    load = low
    for _ in range(m - 1):
        load = low - g * g / (low + load)
    # Infinite half space above the copper. Keep the bounded root of y**2=low**2-g**2.
    air, g = through(step, upper, 1)
    hi = np.sqrt((air - g) * (air + g))
    mid, g = through(thickness, upper, nz)
    d = [load + mid] + [2 * mid] * (nz - 1) + [mid + hi]
    # LDL solve of the remaining tridiagonal matrix for each spatial frequency.
    for j in range(nz):
        d[j] = 1 / d[j]
        d[j + 1] = d[j + 1] - g * g * d[j]
    d[nz] = 1 / d[nz]

    def solve(a):
        b = rfft2(a)
        for j in range(nz):
            b[j + 1] += g * d[j] * b[j]
        b[nz] *= d[nz]
        for j in range(nz - 1, -1, -1):
            b[j] += g * b[j + 1]
            b[j] *= d[j]
        return irfft2(b, s=(ny, nx))

    return nz, solve


def extract(labels, step, sources, *, rtol=1.0e-7, **kwargs):
    """Labels are integer potentials. -1 dielectric, 0 ground, 1..N ports."""
    if labels.dtype.kind != "i" or labels.min() < -1:
        raise ValueError("Use signed integers with -1 for dielectric")
    if labels.ndim != 2 or min(labels.shape) < 2 or step <= 0:
        raise ValueError("Bad grid")
    nz, solve = slab(*labels.shape, step, **kwargs)
    island = labels >= 0
    for axis in range(2):
        prev = np.roll(labels, 1, axis=axis)
        if np.any(island & (prev >= 0) & (prev != labels)):
            raise ValueError("Short or underresolved clearance")
    # Skip the interior. Edges of the periodic cell are kept even
    # where a conductor touches its own image.
    # Interior nodes of a metal prism have identically zero charge.
    used = np.broadcast_to(island, (nz + 1, *island.shape)).copy()
    used[1:-1] &= ~binary_erosion(island)
    tags = np.broadcast_to(labels, used.shape)[used]
    where = np.flatnonzero(used)
    a = np.zeros(used.shape)

    def apply(x):
        a.ravel()[where] = x
        return solve(a).ravel()[where]

    op = LinearOperator((len(tags),) * 2, matvec=apply, dtype=float)
    for src in sources:
        if src < 1 or src not in tags:
            raise ValueError("Unknown port")
        count = 0

        def callback(x):
            nonlocal count
            count += 1

        q, rc = cg(
            op, (tags == src).astype(float), rtol=rtol, callback=callback, maxiter=300
        )
        if rc:
            raise ArithmeticError("Failed to converge")
        yield np.bincount(tags, weights=q) * EPS, count
