"""Keep the D3-02 high-current paths and the U502 return visible in artwork checks."""

import os
from pathlib import Path
import unittest

import shapely as sh
from ground_access import copper, features, read_drills


def pieces(fills, holes, margin):
    """Count barrels reached by each eroded pre-drill patch, then cut holes.

    Use barrel centres to check the annular lands. Separately check that
    removing the plotted holes leaves the power sheet continuous.
    """
    for patch in sh.get_parts(sh.union_all(fills)):
        inscribed = sh.get_parts(patch.buffer(-margin))
        for u in inscribed:
            drills = [p for p in holes if u.contains(p.centroid)]
            if len(drills) < 2:
                continue
            metal = u.difference(sh.union_all(drills))
            for piece in sh.get_parts(metal):
                yield [p for p in drills if piece.distance(p) < 1e-6]


class Connectivity(unittest.TestCase):
    def test_breaks_and_slots(self):
        pads = [sh.Point(i, 0).buffer(0.4) for i in range(3)]
        holes = [sh.Point(i, 0).buffer(0.15) for i in range(3)]

        def groups(data, drills=holes):
            return sorted(len(x) for x in pieces(data, drills, 0.06))

        self.assertEqual(groups(pads), [])
        self.assertEqual(groups(pads + [sh.box(0, -0.2, 2, 0.2)]), [3])
        self.assertEqual(groups(pads + [sh.box(0, -0.05, 2, 0.05)]), [])
        self.assertEqual(
            groups(
                pads + [sh.box(0, -0.2, 2, 0.2)],
                holes + [sh.box(0.45, -0.2, 0.55, 0.2)],
            ),
            [2, 3],
        )


@unittest.skipUnless(
    os.getenv("GERBER_JOB_DIR"), "Requires D3-02 X2 copper and drill files"
)
class Plots(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = Path(os.environ["GERBER_JOB_DIR"])
        files, _ = copper.read_job(folder)
        cls.plated = [g for g, p, *_ in read_drills(folder) if p]
        cls.copper = {}
        for i, nets in [(5, ("VDD_CPUL", "VDD_CPUB")), (7, ("VDD_SYS", "GND"))]:
            for n, g, _ in features(files[i].read_text(), i + 1, lambda k: k in nets):
                cls.copper.setdefault(n, []).append(g)

    def test_system_and_both_clusters(self):
        for net, x, y, count in (
            ("VDD_CPUL", 66.2, 54.2, 5),
            ("VDD_CPUB", 64.909, 55.334, 9),
            ("VDD_SYS", 61.05, 69.6, 5),
            ("VDD_SYS", 108.835, 63.02, 6),
        ):
            with self.subTest(net=net, x=x):
                anchor = sh.Point(x, -y)
                selected = [
                    s
                    for s in pieces(self.copper[net], self.plated, 0.06)
                    if any(h.contains(anchor) for h in s)
                ]
                self.assertEqual(list(map(len, selected)), [count])

    def test_ground_above_aux_pmic(self):
        # The lower edge of VDD_SYS previously isolated the exposed pad
        # from the rest of B.Cu, although it still had five ground barrels.
        line = sh.LineString([(64.8, -72.68), (69.65, -72.68)])
        section = line.buffer(0.14)
        ground = sh.union_all([g for g in self.copper["GND"] if g.intersects(section)])
        self.assertTrue(ground.covers(section))
        self.assertFalse(any(h.intersects(section) for h in self.plated))


if __name__ == "__main__":
    unittest.main()
