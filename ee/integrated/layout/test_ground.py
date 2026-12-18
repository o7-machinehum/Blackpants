"""Check the raster edges against a direct graph search and D3-01 plots."""

import heapq
import os
import unittest
from pathlib import Path

import numpy as np
from shapely import box
import ground_access as ga


def reference(grid):
    dist = np.where(grid > 0, ga.NO_PATH, 0)
    heap = []
    for i, j in np.argwhere(grid == 2):
        dist[i, j] = 1
        heapq.heappush(heap, (1, i, j))
    while heap:
        c, i, j = heapq.heappop(heap)
        if c != dist[i, j]:
            continue
        for k in (-1, 1):
            for d in (-1, 1):
                side = grid[i + k, j]
                end = grid[i, j + d]
                corner = grid[i + k, j + d]
                steps = [(k, 0, 10), (0, d, 10)]
                if side or end:
                    steps.append((k, d, 14))
                if corner and side:
                    steps.append((2 * k, d, 22))
                if corner and end:
                    steps.append((k, 2 * d, 22))
                for u, v, w in steps:
                    if c + w < dist[i + u, j + v]:
                        dist[i + u, j + v] = c + w
                        heapq.heappush(heap, (c + w, i + u, j + v))
    return dist


class Ground(unittest.TestCase):
    def test_nearest_wall(self):
        data = np.zeros((19, 27), np.uint8)
        data[3:-3, 3:-3] = 1
        data[4, 4] = data[-5, -5] = 2
        q = ga.shortest(data)
        self.assertEqual(q[4, 4], 1)
        self.assertEqual(q[6, 5], 23)
        self.assertEqual(q[10, 13], 22 * 4 + 10 + 1)
        data[3:11, 8:18] = 0
        data[13, 13] = 2
        data[10:13, 21] = 0
        np.testing.assert_equal(ga.shortest(data), reference(data))

    def test_no_corner_cutting(self):
        data = np.zeros((12, 15), np.uint8)
        data[3:5, 3:5] = 2
        data[5:8, 5:8] = 1
        with self.assertRaisesRegex(ValueError, "isolated"):
            ga.shortest(data)
        data[5, 4] = 1
        np.testing.assert_equal(ga.shortest(data), reference(data))
        data[:3, :] = 1
        with self.assertRaisesRegex(ValueError, "border"):
            ga.shortest(data)

    def test_plated_hole_in_each_region(self):
        area = box(0, 0, 1, 1).union(box(3, 0, 4, 1))
        holes = [(box(x + 0.4, 0.4, x + 0.6, 0.6), x == 0, False, 0.2) for x in (0, 3)]
        with self.assertRaisesRegex(ValueError, "No ground barrel"):
            ga.connections(area, holes)
        holes[1] = (holes[1][0], True, False, 0.2)
        self.assertEqual(ga.connections(area, holes)[0], 2)

    @unittest.skipUnless(
        os.getenv("GERBER_JOB_DIR"), "Requires D3-01 X2 and both drill files"
    )
    def test_all_ground(self):
        rows = list(ga.measurements(ga.inspect(Path(os.environ["GERBER_JOB_DIR"]))))
        self.assertEqual(len(rows), 6)
        for row in rows:
            self.assertEqual(row["face_regions"], 31 if row["layer"] == "F.Cu" else 40)
            self.assertEqual(row["face_barrels"], 744)
            self.assertGreater(row["longest_mm"], 0)
            self.assertLess(
                row["longest_mm"],
                {"Near DQ8": 6.4, "Near DSI": 9.1}.get(row["area"], 14.25),
            )


if __name__ == "__main__":
    unittest.main()
