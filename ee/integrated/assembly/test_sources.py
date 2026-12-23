"""Cross-check procurement data against the dated D3-02 population."""

import unittest
from collections import Counter, defaultdict
from decimal import Decimal

from bill import HERE, read
from build import parts
from stencil import POST_REFLOW


def indexed(name):
    data = read(HERE / (name + ".csv"))
    result = {row["MPN"]: row for row in data}
    if len(data) != len(result):
        raise ValueError(f"Duplicate order code in {name}")
    return result


class Sourcing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bill = parts(read(HERE / "bom.csv"))
        cls.stock = indexed("jlc-stock")
        cls.units = indexed("sources")

    def test_purchasing_fields_and_populations(self):
        self.assertEqual(set(self.stock), set(self.units))
        self.assertEqual(set(self.stock), {r["MPN"] for r in self.bill.values()})
        code_map = {}
        by_part = defaultdict(lambda: {"Fit": set(), "DNP": set()})
        for ref, item in self.bill.items():
            mpn = item["MPN"]
            by_part[mpn][item["Population"]].add(ref)
            self.assertEqual(item["Manufacturer"], self.units[mpn]["Manufacturer"])
            code = item["LCSC"]
            self.assertEqual(code, self.units[mpn]["LCSC"], ref)
            self.assertEqual(code, self.stock[mpn]["LCSC"], ref)
            if code:
                self.assertRegex(code, r"^C[1-9]\d+$")
                self.assertEqual(code_map.setdefault(code, mpn), mpn)
        counts = Counter()
        for mpn, pop in by_part.items():
            row = self.stock[mpn]
            self.assertEqual((row["JLCPCB class"] == "External"), not row["LCSC"])
            for name, key in [("Fitted", "Fit"), ("DNP", "DNP")]:
                refs = pop[key]
                self.assertEqual(set(row[name + " references"].split()), refs)
                for src in (row, self.units[mpn]):
                    self.assertEqual(int(src[name + " per board"]), len(refs))
                counts[key] += len(refs)
        self.assertEqual(counts, {"Fit": 528, "DNP": 7})

    def test_no_conflated_ratings(self):
        by_group = {}
        for part in self.bill.values():
            key = part["Value"], part["Footprint"]
            self.assertEqual(by_group.setdefault(key, part["MPN"]), part["MPN"], key)
        for ref, code in {
            "C310": "C19702",
            "C342": "C1549",
            "C344": "C3855387",
            "L306": "C576528",
            "L307": "C576528",
            "C501": "C318563",
            "C553": "C318563",
            "C505": "C962136",
            "R501": "C25879",
            "R338": "C326602",
            "J801": "C262645",
            "J701": "C496551",
            "U919": "C20345936",
            "U1": "C88447",
            "U102": "C10425",
            "U910": "C2864845",
            "U911": "C2864845",
            "U912": "C2864845",
            "U922": "C2067172",
            "U923": "C554948",
            "R346": "C2144832",
            "R336": "C858575",
            "L302": "C7295738",
            "L501": "C48888308",
        }.items():
            self.assertEqual(self.bill[ref]["LCSC"], code)
        self.assertIn("DS801", POST_REFLOW)
        self.assertEqual(self.bill["DS801"]["MPN"], "W395HDC001-A")
        self.assertEqual(
            {r for r, row in self.bill.items() if not row["LCSC"]}, {"U201", "DS801"}
        )

    def test_five_board_assembly(self):
        lines = Counter()
        cpl = read(HERE / "jlcpcb/2r/jlc-cpl.csv")
        side = {p["Designator"]: p["Layer"] for p in cpl}
        self.assertEqual(len(cpl), len(side))
        self.assertEqual(Counter(side.values()), {"top": 279, "bottom": 242})
        self.assertEqual(side.pop("U201"), "bottom")
        cost = Decimal(0)
        shared = 0
        for mpn, row in self.stock.items():
            fitted = int(row["Fitted per board"])
            refs = set(row["Fitted references"].split())
            if not fitted:
                self.assertEqual(row["Process"], "DNP")
            elif refs == {"U201"}:
                self.assertEqual(row["Process"], "Customer supplied")
            elif refs <= POST_REFLOW:
                self.assertEqual(row["Process"], "After reflow")
            else:
                self.assertFalse(refs & POST_REFLOW, mpn)
                self.assertEqual(row["Process"], "JLC SMT")
                self.assertEqual(row["Five-board screen"], "Listed", mpn)
                placement = Counter(side.pop(ref) for ref in refs)
                shared += len(placement) == 2
                minimum = int(row["Minimum per side"])
                loss = int(row["Loss per side"])
                required = 0
                for layer in ("Top", "Bottom"):
                    count = placement[layer.lower()]
                    self.assertEqual(count, int(row[layer + " per board"]), mpn)
                    charged = max(5 * count + loss, minimum) if count else 0
                    self.assertEqual(charged, int(row[layer + " billed for five"]), mpn)
                    required += charged
                self.assertEqual(required, int(row["Total billed for five"]), mpn)
                self.assertGreaterEqual(int(row["JLCPCB stock"]), required, mpn)
                subtotal = required * Decimal(row["Tier USD with setup"])
                self.assertEqual(subtotal, Decimal(row["Lot USD with setup"]), mpn)
                cost += subtotal
                lines[row["JLCPCB class"]] += 1
        self.assertFalse(side)
        self.assertEqual(shared, 42)
        report = next(r for r in read(HERE / "price-review.csv") if r["Boards"] == "5")
        self.assertEqual(cost, Decimal(report["Updated lot USD with setup"]))
        self.assertEqual(lines, {"Basic": 26, "Preferred": 3, "Extended": 100})

    def test_quoted_shortages_and_tiers(self):
        claimed = set()
        quoted = Counter()
        savings = Decimal(0)
        for row in read(HERE / "substitutions.csv"):
            if row["Batch"] != "R1.1 quote":
                continue
            # The full cost of shared codes includes their unchanged placements.
            codes = {row["From ID"], row["To ID"]} - {""}
            self.assertFalse(codes & claimed)
            claimed.update(codes)
            before = Decimal(row["Previous related codes USD with setup"])
            after = Decimal(row["Updated related codes USD with setup"])
            self.assertEqual(after - before, Decimal(row["Delta USD for five with setup"]))
            current = sum(
                Decimal(item["Lot USD with setup"])
                for item in self.stock.values() if item["LCSC"] in codes
            )
            self.assertEqual(after, current)
            savings += before - after
            if row["Quoted shortage line units"]:
                self.assertGreaterEqual(int(row["Quoted shortage line units"]), 5 * int(row["Quantity"]))
                self.assertEqual(before, Decimal(row["Quoted shortage line USD"]))
                quoted[row["From ID"]] = before
        self.assertEqual(len(quoted), 16)
        self.assertEqual(sum(quoted.values()), Decimal("100.9405"))
        for row in read(HERE / "price-review.csv"):
            delta = Decimal(row["Previous lot USD with setup"]) - Decimal(row["Updated lot USD with setup"])
            self.assertEqual(delta, Decimal(row["Saving USD with setup"]))
            if row["Boards"] == "5":
                self.assertEqual(delta, savings)

    def test_review_exception_list(self):
        gaps = indexed("stock-gaps")
        needed = set()
        for mpn, part in self.stock.items():
            qty = int(part["Fitted per board"])
            self.assertEqual(int(part["Five boards"]), 5 * qty)
            if not qty:
                self.assertEqual(part["Five-board screen"], "DNP")
                continue
            vendor = self.units[mpn]
            if vendor["Finding"] == "Listed":
                self.assertIn(vendor["Distributor"], ("Mouser", "DigiKey", "LCSC"))
                self.assertGreaterEqual(int(vendor["Units shown"]), qty, mpn)
                self.assertTrue(vendor["Source"].startswith("https://"))
            else:
                self.assertFalse(vendor["Units shown"])
                self.assertTrue(vendor["Restriction"])
                needed.add(mpn)
            required = int(part["Total billed for five"] or 5 * qty)
            if not part["LCSC"] or int(part["JLCPCB stock"]) < required:
                needed.add(mpn)
        self.assertEqual(set(gaps), needed)
        for mpn, row in gaps.items():
            self.assertEqual(row["References"], self.stock[mpn]["Fitted references"])
            self.assertEqual(row["LCSC"], self.stock[mpn]["LCSC"])

    def test_same_device_quotes(self):
        totals = Counter()
        seen = set()
        for row in read(HERE / "buy-comparison.csv"):
            mpn, n = row["MPN"], int(row["Boards"])
            self.assertNotIn((mpn, n), seen)
            seen.add((mpn, n))
            part = self.stock[mpn]
            self.assertEqual(row["References"], part["Fitted references"])
            self.assertEqual(row["LCSC"], part["LCSC"])
            count = int(row["Lot units"])
            self.assertEqual(count, int(part["Fitted per board"]) * n)
            self.assertEqual(int(row["Cut tape tier"]), max(q for q in (1, 10, 25) if q <= count))
            self.assertIn("/" + mpn + "/", row["DigiKey source"])
            self.assertEqual(row["JLCPCB source"], part["JLCPCB listing"])
            self.assertEqual(row["JLCPCB units shown"], part["JLCPCB stock"])
            self.assertGreaterEqual(int(row["DigiKey units shown"]), count)
            if n in (1, 5):
                column = "Unit USD at 1 board" if n == 1 else "Unit USD at 5 boards"
                self.assertEqual(row["JLCPCB unit USD"], part[column])
            for seller in ("JLCPCB", "DigiKey"):
                self.assertEqual(
                    Decimal(row[seller + " unit USD"]) * count,
                    Decimal(row[seller + " lot USD"]),
                )
            diff = Decimal(row["JLCPCB lot USD"]) - Decimal(row["DigiKey lot USD"])
            self.assertEqual(diff, Decimal(row["Difference USD for lot"]))
            totals[n] += diff
        self.assertEqual(
            seen,
            {(self.bill[r]["MPN"], n) for r in ("U910", "U913") for n in (1, 5, 10, 25)},
        )
        self.assertEqual(totals[5], Decimal("29.2515"))

    def test_substitution_costs(self):
        touched = set()
        saving = Decimal(0)
        saving_five = Decimal(0)
        updated = set()
        removed = set()
        for row in read(HERE / "substitutions.csv"):
            refs = row["References"].split()
            count = int(row["Quantity"])
            if row["To"] == "Removed":
                self.assertEqual(count, 0)
                self.assertEqual(row["To ID"], "")
                self.assertEqual(Decimal(row["New unit USD"]), 0)
                self.assertEqual(row["Batch"], "R1.1 quote")
                self.assertEqual(set(refs).intersection(self.bill), set())
                self.assertTrue(set(refs).isdisjoint(removed | touched))
                removed.update(refs)
            else:
                self.assertEqual(len(refs), count)
            for ref in refs:
                if row["To"] == "Removed":
                    continue
                self.assertNotIn(ref, removed)
                self.assertNotIn(ref, touched)
                touched.add(ref)
                self.assertEqual(self.bill[ref]["MPN"], row["To"])
                self.assertEqual(self.bill[ref]["LCSC"], row["To ID"])
            old_count = int(row["Previous quantity"])
            if set(refs) == {"C501", "C553"}:
                self.assertEqual(old_count, 1)
            elif set(refs) <= {"C925", "U923"}:
                self.assertEqual(old_count, 0)
                self.assertFalse(row["From ID"])
            else:
                self.assertEqual(old_count, len(refs))
            delta = (
                Decimal(row["New unit USD"]) * count
                - Decimal(row["Old unit USD"]) * old_count
            )
            self.assertEqual(delta, Decimal(row["Delta USD per board"]))
            if row["Batch"] == "R1.1 quote":
                if count:
                    updated.update(refs)
                saving -= delta
                saving_five -= Decimal(row["Delta USD at five boards"])
            else:
                self.assertEqual(row["Batch"], "Earlier selection")
        self.assertEqual(len(updated), 51)
        self.assertEqual(removed, {"D501", "R505", "SW1", "D1"})
        self.assertEqual(len(touched), 89)
        for ref in ("C44", "C802"):
            self.assertIn(ref, touched)
            self.assertEqual(self.bill[ref]["LCSC"], "C50254")
            self.assertEqual(self.stock[self.bill[ref]["MPN"]]["JLCPCB class"], "Basic")
        for row in read(HERE / "price-review.csv"):
            n = int(row["Boards"])
            delta = Decimal(row["Previous USD per board"]) - Decimal(row["Updated USD per board"])
            self.assertEqual(delta, Decimal(row["Saving USD per board"]))
            self.assertEqual(n * delta, Decimal(row["Saving USD for lot"]))
            if n == 1:
                self.assertEqual(delta, saving)
            if n == 5:
                self.assertEqual(n * delta, saving_five)
                self.assertEqual(int(row["Previous short codes with setup"]), 16)
                self.assertEqual(int(row["Updated short codes with setup"]), 0)
            if n in (1, 5):
                cost = sum(
                    int(part["Fitted per board"]) * Decimal(part[f"Unit USD at {n} board" + ("s" if n > 1 else "")])
                    for part in self.stock.values() if part["Process"] == "JLC SMT"
                )
                self.assertEqual(cost, Decimal(row["Updated USD per board"]))


if __name__ == "__main__":
    unittest.main()
