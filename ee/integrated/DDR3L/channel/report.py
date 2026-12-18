"""Tabulate the full simulate.py sweep for the two assembly options."""

import argparse
import csv
from pathlib import Path


def read(path):
    with path.open(newline="") as f:
        yield from csv.DictReader(f)


def summarize(folder):
    cmd = [a for a in read(folder / "command.csv") if a["kind"] == "all"]
    data = [
        a
        for a in read(folder / "data.csv")
        if a["drive"] == "34"
        and float(a["rtt"]) == 60
        and a["r2"] == "inf"
        and a["odt"] == "120"
        and a["rd_extra"] == "inf"
    ]
    for ranks, links in [(1, "omit"), (1, "fit"), (2, "fit")]:
        for clock in (312, 324, 336, 348, 360, 372, 396, 528, 648, 792):

            def same(v):
                return int(v["ranks"]) == ranks and int(v["mhz"]) == clock

            ca = [a for a in cmd if same(a) and a["ck1_links"] == links]
            dq = [a for a in data if same(a)]
            if len(ca) != 30 or len(dq) != 204:
                raise ValueError(
                    "Expected a complete sweep. Rerun simulate.py without --quick."
                )
            nominal = [
                a
                for a in ca
                if int(a["corner"]) == 0
                and float(a["clk_pf"]) == 1.10
                and float(a["ca_pf"]) == 0.975
                and float(a["ck_cap"]) == 3.3
            ]
            if len(nominal) != 1:
                raise ValueError("Missing nominal case")
            weak = min(ca, key=lambda a: float(a["ck_v"]))
            out = dict(
                ranks=ranks,
                l304_l305=links,
                MHz=clock,
                passive_model=weak["passive_model"],
                ac_margin_ps=round(min(float(a["ck_ac_margin"]) for a in ca), 1),
                ringback_mV=round(1000 * max(float(a["ck_ringback"]) for a in ca), 2),
                duty_error_pct=round(100 * max(float(a["ck_duty_err"]) for a in ca), 2),
                ck_nom_mV=round(1000 * float(nominal[0]["ck_v"]), 1),
                ck_min_mV=round(1000 * float(weak["ck_v"]), 1),
                ck_tap=weak["ck_min_tap"],
                ck_terminal_pF=weak["ck_cap"],
                ck_die_pF=weak["clk_pf"],
                ck_vdd=weak["vdd"],
                ck_diff_min_mV=round(1000 * min(float(a["ck_diff"]) for a in ca), 1),
                ck_slew_min_V_ns=round(min(float(a["ck_slew"]) for a in ca), 2),
                ck_cross_max_mV=round(
                    1000 * max(float(a["ck_cross_offset"]) for a in ca), 1
                ),
                ck_extra_edges=any(a["ck_extra_edges"] != "False" for a in ca),
                ca_min_ps=round(min(float(a[k]) for k in ("set", "hold") for a in ca)),
            )
            for key in ("write", "read"):
                sel = [a for a in dq if a["op"] == key]
                out[key + "_min_mV"] = round(min(float(a["v"]) for a in sel) * 1000)
                out[key + "_min_ps"] = round(min(float(a["minslack"]) for a in sel))
                out[key + "_strobe_mV"] = round(
                    min(float(a["dqs_m"]) for a in sel) * 1000
                )
            yield out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "output", type=Path, help="directory containing the complete channel sweep"
    )
    args = p.parse_args()
    rows = list(summarize(args.output))
    with (args.output / "summary.csv").open("w", newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    cols = "ranks l304_l305 MHz ck_nom_mV ck_min_mV ca_min_ps write_min_mV write_min_ps read_min_mV read_min_ps".split()
    for row in rows:
        print("| " + " | ".join(str(row[k]) for k in cols) + " |")


if __name__ == "__main__":
    main()
