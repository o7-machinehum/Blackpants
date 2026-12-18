"""D3-01 representative cross sections, nominal stack and sensitivity trials.

Uses the same finite-volume model as the DDR3L replay. Entries describe
the main parallel runs. No pads, discontinuities, meanders or vias.
"""

import argparse
import csv
import math
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "DDR3L" / "channel"))
from cross_section import lines

# Interface, inner signal layer, nominal width, pair gap, target ohms
SECTIONS = (
    ("DDR3L single", False, 0.1143, None, 50),
    ("DDR3L single", True, 0.110, None, 50),
    ("DDR3L pair", False, 0.120, 0.140, 85),
    ("DDR3L pair", False, 0.127, 0.173, 85),
    ("DDR3L pair", True, 0.127, 0.1651, 85),
    ("BGA escape", False, 0.0762, None, 50),
    ("SD and SDIO", False, 0.11, None, 50),
    ("RF", False, 0.105, None, 50),
    ("USB 2.0", False, 0.110, 0.152, 90),
    ("DSI CK escape", False, 0.0762, 0.1238, 100),
    ("DSI D1 diagonal", False, 0.0875, 0.1625, 100),
    ("DSI", False, 0.095, 0.205, 100),
)


def section(inner, width, gap=None, step=0.002, guard=None, edge=0, **kwargs):
    """Symmetric traces with optional ideal grounded strips on both sides.

    edge is a finished width change in mm. Keep trace centres and the inner
    edge of each guard at their original coordinates. Ground strips are
    finite-width and continuous, so the estimate assumes ideal stitching.
    """
    widths = (width + edge,) * (1 if gap is None else 2)
    gaps = () if gap is None else (gap - edge,)
    if guard is not None:
        widths = (0.50, *widths, 0.50)
        gaps = (guard - edge / 2, *gaps, guard - edge / 2)
    inductance, cap = lines(inner, widths, gaps, step, **kwargs)
    if guard is not None:
        # Ground strips have zero longitudinal voltage drop. Eliminate
        # their currents from L. Fixed zero potential selects the block of C.
        p = np.arange(1, len(widths) - 1)
        a = np.ix_(p, p)
        g = [0, len(widths) - 1]
        b = np.ix_(p, g)
        d = np.ix_(g, g)
        inductance = inductance[a] - inductance[b] @ np.linalg.solve(
            inductance[d], inductance[b].T
        )
        cap = cap[a]
    mode = np.array([1.0] if gap is None else [1.0, -1.0])

    def project(matrix):
        return mode @ matrix @ mode / len(mode)

    l, c = map(project, (inductance, cap))
    return len(mode) * math.sqrt(l / c), math.sqrt(l * c)


def study(step=0.002):
    for name, inner, w, g, z in SECTIONS:

        def evaluate(**kw):
            return section(inner, w, g, step, **kw)

        nominal, td = evaluate()

        def ohms(**kw):
            return round(evaluate(**kw)[0], 3)

        yield dict(
            interface=name,
            layer="In2/In5" if inner else "outer",
            width_mm=w,
            gap_mm=g,
            target_ohm=z,
            nominal_ohm=round(nominal, 3),
            nominal_ps_mm=round(td, 4),
            with_ground_150um_ohm=ohms(guard=0.15),
            narrower_10um_ohm=ohms(edge=-0.010),
            wider_10um_ohm=ohms(edge=0.010),
            dielectric_thinner_10pct_ohm=ohms(dielectric_scale=0.9),
            dielectric_thicker_10pct_ohm=ohms(dielectric_scale=1.1),
            dk_minus_0p2_ohm=ohms(dk_shift=-0.2),
            dk_plus_0p2_ohm=ohms(dk_shift=0.2),
            distant_power_plane_ohm=ohms(second_plane=False) if inner else None,
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mesh", type=float, default=0.002, help="nominal mesh in mm")
    args = p.parse_args()
    if not 0.0005 <= args.mesh <= 0.01:
        p.error("choose a mesh between 0.0005 and 0.01 mm")
    rows = list(study(args.mesh))
    out = csv.DictWriter(sys.stdout, rows[0], lineterminator="\n")
    out.writeheader()
    out.writerows(rows)


if __name__ == "__main__":
    main()
