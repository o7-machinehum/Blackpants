"""Generate the D3-02 population and assembly notes from KiCad schematic XML."""

import argparse
import csv
import re
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
COLUMNS = (
    "Value", "Manufacturer", "MPN", "Footprint",
    "Voltage", "Dielectric", "Tolerance", "LCSC",
)


def ref_key(ref):
    match = re.fullmatch(r"(.*?)(\d+)", ref)
    if not match:
        raise ValueError(f"Invalid reference {ref}")
    return match[1], int(match[2])


def make_bill(xml):
    groups, notes, excluded = defaultdict(list), [], set()
    seen = set()
    for part in ET.parse(xml).findall("components/comp"):
        ref = part.attrib["ref"]
        if ref in seen:
            raise ValueError(f"Duplicate schematic reference {ref}")
        seen.add(ref)
        properties = {p.get("name") for p in part.findall("property")}
        fields = {f.attrib["name"]: f.text or "" for f in part.findall("fields/field")}
        code = fields.get("LCSC")
        if code is None or (code and not re.fullmatch(r"C[1-9]\d+", code)):
            raise ValueError(f"Missing or invalid LCSC field on {ref}")
        if {"exclude_from_bom", "exclude_from_board"} & properties:
            excluded.add(ref)
            continue
        population = "DNP" if "dnp" in properties else "Fit"
        fields.update(Value=part.findtext("value"), Footprint=part.findtext("footprint"))
        if not all(fields.get(key) for key in COLUMNS[:4]):
            raise ValueError(f"Incomplete purchasing fields on {ref}")
        groups[population, *(fields.get(k, "") for k in COLUMNS)].append(ref)
        if fields.get("Assembly"):
            notes.append(
                {"Reference": ref, "Population": population, "Schematic note": fields["Assembly"]}
            )

    bill = []
    for (pop, *values), refs in groups.items():
        row = dict(Population=pop, Quantity=len(refs), References=" ".join(sorted(refs, key=ref_key)))
        row.update(zip(COLUMNS, values))
        bill.append(row)
    bill.sort(key=lambda row: (row["Population"] == "DNP", ref_key(row["References"].split()[0])))
    notes.sort(key=lambda row: ref_key(row["Reference"]))
    return bill, notes, excluded


def emit(path, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read(path):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def verify(xml, directory, write=False):
    bill, notes, excluded = make_bill(xml)
    approved = read(directory / "excluded.csv")
    if excluded != {row["Reference"] for row in approved} or len(excluded) != len(approved):
        raise ValueError("Review excluded.csv against the board features and schematic keys")
    for filename, rows in [("bom.csv", bill), ("assembly_notes.csv", notes)]:
        target = directory / filename
        if write:
            emit(target, rows)
        elif read(target) != [{k: str(v) for k, v in row.items()} for row in rows]:
            raise ValueError(f"Regenerate {filename} from this drawing")
    print(f"{sum(row['Quantity'] for row in bill)} bill references, {len(excluded)} excluded")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("netlist", type=Path)
    parser.add_argument("--write", action="store_true", help="Replace bom.csv and assembly_notes.csv")
    args = parser.parse_args()
    verify(args.netlist, HERE, args.write)
