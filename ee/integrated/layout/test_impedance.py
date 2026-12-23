"""Regression checks for the D3-02 representative trace cross sections."""

import unittest
import math
import impedance as z
from cross_section import modes


class Sections(unittest.TestCase):
    def test_differential_mode(self):
        for inner in (True, False):
            for w, g in ((0.110, 0.152), (0.095, 0.205), (0.127, 0.1651)):
                _, _, odd, time, *_ = modes(inner, w, g, 0.002)
                pair, td = z.section(inner, w, g)
                self.assertAlmostEqual(pair, 2 * odd, places=4)
                self.assertAlmostEqual(td, time, places=5)

    def test_guard_and_corners(self):
        for layer, w, g in [(False, 0.110, 0.152), (True, 0.110, None)]:

            def extract(**kw):
                return z.section(layer, w, g, **kw)[0]

            reference = extract()
            for lower in (
                dict(guard=0.150),
                dict(edge=0.01),
                dict(dielectric_scale=0.90),
                dict(dk_shift=0.2),
            ):
                self.assertLess(extract(**lower), reference)
            for higher in (
                dict(edge=-0.010),
                dict(dielectric_scale=1.1),
                dict(dk_shift=-0.2),
            ):
                self.assertGreater(extract(**higher), reference)
            if layer:
                self.assertGreater(extract(second_plane=False), reference)

    def test_invalid(self):
        for bad in (
            dict(edge=-0.11),
            dict(edge=0.152),
            dict(dielectric_scale=0),
            dict(dk_shift=-4),
            dict(dk_shift=math.nan),
        ):
            with self.assertRaises(ValueError):
                z.section(False, 0.11, 0.152, **bad)

    def test_nominal(self):
        for name, inner, w, g, target in z.SECTIONS:
            if name == "BGA escape":
                continue
            with self.subTest(name=name, inner=inner, width=w):
                impedance, delay = z.section(inner, w, g)
                self.assertLess(abs(impedance / target - 1), 0.04)
                self.assertTrue(5.0 < delay < 7.0)
