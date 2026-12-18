"""Replay directed DDR3L cases with an ideal capacitive measurement load.

The tip at CK is differential. The tip at CKE is single ended. Both ignore
fixture loss, lead inductance, probe bandwidth and common-mode capacitance.
A simulated increase in swing can therefore mask a real problem.
"""

import argparse
import csv
from dataclasses import dataclass, replace
from multiprocessing import Pool
from pathlib import Path
import numpy as np

import enable
from corners import vector
from network import clock_summary
from passives import ClockParts

TIPS = (0.1, 0.2, 0.35, 0.5, 1.0, 2.0, 5.0, 10.0)


@dataclass(frozen=True)
class WithTip(ClockParts):
    pf: float = 0.0
    at_soc: bool = False

    def cap_y(self, w, source=False):
        extra = self.pf if source == self.at_soc else 0.0
        return super().cap_y(w, source) + 1j * w * extra


def clock_cases(folder, models):
    with (folder / "directions.csv").open() as f:
        for number, r in enumerate(csv.DictReader(f)):
            if r["population"] != "fit":
                continue
            x = [float(r[f"x{n}"]) for n in range(26)]
            yield (
                number,
                int(r["MHz"]),
                vector(
                    x,
                    int(r["ranks"]),
                    r["CK1"],
                    float(r["card_pF"]),
                    models,
                    int(r["corner"]),
                ),
                float(r["mV"]),
                float(r["slew"]),
            )


def clock(case):
    number, mhz, opt, level, slope = case
    out = []
    for point, tips in (("none", (0.0,)), ("C338", TIPS), ("C339", TIPS)):
        for pf in tips:
            parts = WithTip(**vars(opt.ck_parts), pf=pf, at_soc=point == "C339")
            m = clock_summary(replace(opt, ck_parts=parts), mhz, 512)
            out.append(
                dict(
                    case=number,
                    MHz=mhz,
                    ranks=opt.ranks,
                    CK1=opt.ck2,
                    point=point,
                    pF=pf,
                    mV=round(m["vmin"] * 1000, 3),
                    diff_mV=round(m["diff"] * 1000, 3),
                    slew=round(m["slew"], 4),
                    ac_margin_ps=round(m["ac_margin"], 2),
                    reversal_mV=round(m["ringback"] * 1000, 3),
                    extra_edges=m["extra_edges"],
                )
            )
    if abs(out[0]["mV"] - level) > 0.002 or abs(out[0]["slew"] - slope) > 0.0002:
        raise ValueError(
            f"Clock case {number} disagrees with directions.csv. Check the models and inputs."
        )
    return out


def enable_cases(folder, models):
    with (folder / "enable_search.csv").open() as f:
        for number, r in enumerate(csv.DictReader(f)):
            x = np.array(list(map(float, r["vector"].split())))
            opt = enable.search_option(x, models, int(r["ranks"]))
            yield (
                number,
                int(r["mhz"]),
                opt,
                int(r["cycles"]),
                int(r["sign"]),
                int(r["steps"]),
                min(float(r["margin_mv"]), float(r["min_dc_after_first_ac_mv"])),
            )


def control(case):
    number, f, opt, n, sign, steps, level = case
    out = []
    for point, tips in (("none", (0.0,)), ("C340", TIPS), ("R309", TIPS)):
        for pf in tips:
            v = (
                replace(opt, cke_pad_pf=opt.cke_pad_pf + pf)
                if point == "C340"
                else replace(opt, cke_r309_pf=opt.cke_r309_pf + pf)
            )
            r = enable.record(("replay", f, n, sign, steps, v))
            ac, dc = r["margin_mv"], r["min_dc_after_first_ac_mv"]
            out.append(
                dict(
                    case=number,
                    MHz=f,
                    ranks=opt.ranks,
                    CK1=opt.ck2,
                    cycles=n,
                    sign=sign,
                    point=point,
                    pF=pf,
                    margin_mV=ac,
                    dc_mV=dc,
                    min_mV=min(ac, dc),
                    slew=r["min_slew"],
                )
            )
    if abs(level - out[0]["min_mV"]) > 0.001:
        raise ValueError(
            f"CKE case {number} disagrees with enable_search.csv. Check the models and inputs."
        )
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "output",
        type=Path,
        help="Folder containing directions.csv and enable_search.csv",
    )
    parser.add_argument("--models", type=Path)
    parser.add_argument("--jobs", type=int, choices=range(1, 9), default=2)
    a = parser.parse_args()
    model = str(a.models.resolve()) if a.models else ""
    with Pool(a.jobs) as pool:
        for name, calc, cases in (
            ("probe_ck", clock, clock_cases),
            ("probe_cke", control, enable_cases),
        ):
            path = a.output / (name + ".csv")
            rows = (r for seq in pool.imap(calc, cases(a.output, model)) for r in seq)
            tmp = path.with_suffix(".csv.tmp")
            try:
                enable.write_rows(tmp, rows)
                if not tmp.stat().st_size:
                    raise ValueError(f"No fitted cases found for {name}")
                tmp.replace(path)
            finally:
                tmp.unlink(missing_ok=True)
            print("Saved", path)


if __name__ == "__main__":
    main()
