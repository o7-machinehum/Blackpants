"""Cross-check the J301 resistance ranges against nodal and carrier results."""

from itertools import product
import csv
import unittest
import numpy as np
from contacts import HERE, Rail, combined


class Shares(unittest.TestCase):
    def test_pads_and_loads(self):
        power, ground = (Rail.read(s) for s in (True, False))
        self.assertEqual(power.cases, ground.cases)
        with (HERE / "rail_offsets.csv").open() as f:
            expected = [r for r in csv.reader(f) if r[0] == "85"]
        self.assertEqual(power.cases, tuple(tuple(r[1:5]) for r in expected))
        self.assertNotIn("J301.197", ground.pads)
        self.assertNotIn("J301.201", ground.pads)
        self.assertEqual(
            set(power.pads), {f"J301.{v}" for v in range(75, 125) if (v - 75) % 6 < 2}
        )
        for i, (vtt, _, ret, _) in enumerate(power.cases):
            self.assertAlmostEqual(power.load[i], 2.4)
            self.assertAlmostEqual(
                ground.load[i], 2.4 + 4 * 0.0053 + (float(vtt) if ret == "J301" else 0)
            )

    def test_offset_reconstruction(self):
        """Force equal shares to recover the original land-by-land sweep."""
        with (HERE / "rail_offsets.csv").open() as f:
            rows = list(csv.DictReader(f))
        for temp in (70, 85, 105):

            def offsets(rail):
                n = len(rail.pads)
                v = rail.fixed + rail.transfer @ (
                    np.broadcast_to(rail.load, (n, 24)) / n
                )
                return v[:n] - (rail.taps @ v)[0]

            p, g = (offsets(Rail.read(s, temp)) for s in (True, False))
            lo = (p.min(axis=0) - g.max(axis=0)) * 0.5
            hi = (p.max(axis=0) - g.min(axis=0)) * 0.5
            group = [r for r in rows if int(r["copper_C"]) == temp]
            for i, r in enumerate(group):
                self.assertAlmostEqual(lo[i], float(r["servo_min_mV"]), delta=1.0e-6)
                self.assertAlmostEqual(hi[i], float(r["servo_max_mV"]), delta=1.0e-6)

    def test_small_network(self):
        # Shared sheet, unequal spokes and a case with return current reversal.
        n = 5
        m = np.diag([2.0, 3.0, 2.5, 0.5, 1.0]) + np.ones((n, n))
        model = Rail(
            tuple(map(str, range(n))),
            (("A",), ("B",)),
            np.array([1.0, 0.09]),
            m,
            np.array([[0.0, x] for x in (0.0, 9.0, 1.0, 2.0, 19.0)]),
            np.zeros((3, n)),
        )
        for a, b in ((0, 2), (1, 30), (5, 5)):
            lo, hi = model.bounds(a, b)
            brute = np.array(
                [np.vstack(model.measure(r)) for r in product((a, b), repeat=n)]
            )
            self.assertLess(lo[:n, 1].min(), 0)
            np.testing.assert_allclose(lo, brute.min(axis=0), atol=1.0e-9)
            np.testing.assert_allclose(hi, brute.max(axis=0), atol=1.0e-9)

    def test_random_interiors(self):
        rng = np.random.default_rng(163)
        for rail in (Rail.read(True), Rail.read(False)):
            for a, b in ((0, 60), (15, 60), (5, 20)):
                lo, hi = rail.bounds(a, b)
                for _ in range(12):
                    r = rng.uniform(a, b, len(rail.pads))
                    x = np.vstack(rail.measure(r))
                    self.assertTrue(np.all(x >= lo - 1e-9))
                    self.assertTrue(np.all(x <= hi + 1e-9))

    def test_sharing(self):
        for temp, plating in product((0, 85, 105), (18, 25)):
            power, ground = (Rail.read(s, temp, plating) for s in (True, False))
            for box in ((5, 20), (15, 60)):
                p0, p1 = power.bounds(*box)
                g0, g1 = ground.bounds(*box)
                for x in (p0, p1, g0, g1):
                    self.assertLess(abs(x[:-3]).max(), 0.45)
                drop = combined(p1, g1)
                self.assertLess(drop[0].max(), 24.0)
                self.assertLess(drop[1].max(), 17.0)
                for x, y in ((p0, g1), (p1, g0)):
                    self.assertLess(abs(combined(x, y)[2]).max(), 4.5)
            for target in (power, ground):
                _, peak = target.bounds(5, 60)
                self.assertGreater(peak[:-3].max(), 0.5)

    def test_invalid(self):
        p = Rail.read(True)
        for r in ([0.1], [-1.0] * 18, [np.inf] * 18, [np.nan] * 18):
            with self.assertRaises(ValueError):
                p.measure(r)
        for a, b in ((20, 10), (-1, 5), (0, np.inf), (np.nan, 0)):
            with self.assertRaises(ValueError):
                p.bounds(a, b)


if __name__ == "__main__":
    unittest.main()
