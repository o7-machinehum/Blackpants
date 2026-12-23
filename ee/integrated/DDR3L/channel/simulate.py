#!/usr/bin/env python3
"""Reproduce the clock, command and data sensitivity tables from saved board paths.
Writes to the folder passed on the command line. Requires NumPy, SciPy and 7z.
"""

import argparse
import csv
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

from driver import verify_solver
from network import (
    Channel,
    DataChannel,
    address_pins,
    bus_summary,
    clock_summary,
    command,
    data_eye,
    paths,
)


# Nominal at the loads (1.391 V set point minus 11 mV modeled DC
# loss), followed by the low and high ends of the DDR3L envelope.
VDD = (Channel().vdd, 1.283, 1.450)


def command_case(kw):
    opt, mhz = kw
    z = clock_summary(opt, mhz, nstep=512)
    a = [row for k in address_pins(opt) for row in command(opt, mhz, k)]
    cke = [row for row in a if row["key"] == "CKE"]
    ret = []
    for key, rows in [
        ("all", a),
        ("cmd", [i for i in a if i["key"] != "CKE"]),
        ("cke", cke),
    ]:
        ret.append(
            dict(
                ranks=opt.ranks,
                mhz=mhz,
                vdd=opt.vdd,
                drive=opt.drive,
                corner=opt.corner,
                clk_pf=opt.m_cclk,
                ca_pf=opt.m_cca,
                ck_cap=opt.ck_cap,
                ck1_links="omit" if opt.ck2 == "open" else "fit",
                ck_v=z["vmin"],
                passive_model="Murata" if opt.ck_parts.archive_dir else "approx",
                ck_min_tap=z["low"],
                ck_diff=z["diff"],
                ck_cross_offset=z["vix"],
                ck_extra_edges=z["extra_edges"],
                ck_duty_err=z["dc"],
                ck_slew=z["slew"],
                ck_ac_margin=z["ac_margin"],
                ck_ringback=z["ringback"],
                kind=key,
                **bus_summary(rows),
            )
        )
    return ret


def command_sweep():
    for r in [1, 2]:
        for mhz in [312, 324, 336, 348, 360, 372, 384, 396, 456, 528, 648, 792]:
            for c in (0, 1, 2):
                voltage = VDD[c]
                for ck, ca in [
                    (1.10, 0.975),
                    (0.80, 0.75),
                    (1.40, 1.20),
                    (1.05, 1.20),
                    (1.4, 1.0),
                ]:
                    for cap in (0.0, 3.3):
                        opt = Channel(
                            vdd=voltage,
                            corner=c,
                            ranks=r,
                            m_cclk=ck,
                            m_cca=ca,
                            ck_cap=cap,
                        )
                        yield opt, mhz
                        if r == 1:
                            yield replace(opt, ck2="open"), mhz


def data_case(case):
    opt, mhz = case
    rows = []
    for k in sorted(paths()):
        if k.startswith("DQS") or not k.startswith(
            "DQ" if opt.which == "read" else ("DQ", "DM")
        ):
            continue
        s = data_eye(opt, mhz, k)
        rows.append(
            dict(
                op=opt.which,
                ranks=opt.ranks,
                corner=opt.corner,
                mhz=mhz,
                vdd=opt.vdd,
                drive=opt.drive,
                cap=opt.m_cdq,
                rtt=opt.rtt_selected,
                r2=opt.rtt_other,
                odt=opt.odt_soc,
                rd_extra=opt.rd_extra,
                **s,
            )
        )
    return rows


def data_sweep():
    for r in [1, 2]:
        for mhz in (312, 324, 336, 348, 360, 372, 396, 528, 648, 792):
            for i, (vdd, cd, ron, edge) in enumerate(
                zip(VDD, (1.8, 2.2, 1.4), (1.0, 1.15, 0.90), (3.2, 1.75, 4.8))
            ):
                b = DataChannel(
                    ranks=r,
                    corner=i,
                    vdd=vdd,
                    m_cdq=cd,
                    dram_ron=ron * 240 / 7,
                    dram_edge=edge,
                )
                for d in [34, 40]:
                    yield replace(b, drive=d), mhz
                if r == 2:
                    yield replace(b, rtt_selected=120.0, rtt_other=120.0), mhz
                    yield replace(b, rtt_selected=60.0, rtt_other=60.0), mhz
                for soc in [80, 120, 240]:
                    yield replace(b, which="read", odt_soc=soc), mhz
                    if r == 2:
                        yield replace(b, which="read", odt_soc=soc, rd_extra=60.0), mhz


def run(pool, folder, title, func, cases):
    with (folder / (title + ".csv")).open("w", newline="") as stream:
        for i, rows in enumerate(pool.imap(func, cases)):
            if not i:
                w = csv.DictWriter(stream, fieldnames=list(rows[0]))
                w.writeheader()
            for row in rows:
                w.writerow(
                    {
                        k: (round(float(v), 7) if isinstance(v, float) else v)
                        for k, v in row.items()
                    }
                )
    print(f"Saved {title}.csv", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output", type=Path)
    ap.add_argument("--jobs", type=int, default=2, choices=range(1, 9))
    ap.add_argument(
        "--quick",
        action="store_true",
        help="Check just the nominal 336 MHz dual-rank example",
    )
    ap.add_argument(
        "--models",
        type=Path,
        help="Folder containing the Murata grm.zip, lqg15hn.zip and lqg15.zip archives",
    )
    args = ap.parse_args()
    verify_solver()
    args.output.mkdir(exist_ok=True, parents=True)
    with Pool(args.jobs) as pool:
        ca = [(Channel(), 336)] if args.quick else command_sweep()
        if args.models:
            ca = (
                (
                    replace(
                        x,
                        ck_parts=replace(
                            x.ck_parts, archive_dir=str(args.models.resolve())
                        ),
                    ),
                    f,
                )
                for x, f in ca
            )
        dq = (
            [(DataChannel(), 336), (DataChannel(which="read"), 336)]
            if args.quick
            else data_sweep()
        )
        run(pool, args.output, "command", command_case, ca)
        run(pool, args.output, "data", data_case, dq)


if __name__ == "__main__":
    main()
