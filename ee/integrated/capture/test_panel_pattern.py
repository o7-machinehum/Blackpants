"""The test image has a one-pixel white outline on each of the four edges."""

from pathlib import Path
import unittest

from PIL import Image

import panel_pattern as panel


class PanelPattern(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.generated = panel.pattern()
        with Image.open(Path(__file__).with_name("panel-720.png")) as image:
            cls.published = image.copy()

    def test_full_frame(self):
        for image in (self.generated, self.published):
            self.assertEqual((image.mode, image.size), ("RGB", (720, 720)))
            self.assertEqual(len(image.tobytes()), 1555200)
            for r, colour in enumerate(
                (panel.WHITE, panel.BLACK, panel.CYAN, panel.BLACK, panel.YELLOW,
                 panel.BLACK, panel.BLACK, panel.BLACK, panel.MAGENTA)
            ):
                for t in range(r, 720 - r):
                    for xy in ((r, t), (719 - r, t), (t, r), (t, 719 - r)):
                        self.assertEqual(image.getpixel(xy), colour, xy)

    def test_native_pitch(self):
        for image in (self.generated, self.published):
            for i in range(64):
                for j in range(64):
                    for left, phase in ((93, i), (290, j), (487, i + j)):
                        self.assertEqual(
                            image.getpixel((left + i, 249 + j)),
                            panel.BLACK if phase % 2 else panel.WHITE,
                        )

    def test_packed_formats(self):
        swatches = Image.new("RGB", (6, 1))
        swatches.putdata((panel.RED, panel.GREEN, panel.BLUE, panel.WHITE,
                          panel.BLACK, (0x17, 0x26, 0x3f)))
        self.assertEqual(panel.packed(swatches, "RGB888"), swatches.tobytes())
        for end, layout in (("LE", "little"), ("BE", "big")):
            raw = panel.packed(swatches, "RGB565"+end)
            expected = (0xf800, 0x07e0, 0x001f, 0xffff, 0, 0x1127)
            self.assertEqual(raw, b"".join(w.to_bytes(2, layout) for w in expected))
            pix = panel.packed(panel.pattern("RGB565"+end), "RGB565"+end)
            self.assertEqual(len(pix), 720 * 1440)
            self.assertEqual(pix[1440:1446], b"\xff\xff\0\0\0\0")
        with self.assertRaises(ValueError):
            panel.packed(swatches, "RGB444")

    def test_order_and_gradients(self):
        for image in (self.generated, self.published):
            for index, colour in enumerate(panel.BARS):
                self.assertEqual(image.getpixel((94 + index * 76, 148)), colour)
            for i in range(256):
                for row, expected in enumerate(((i, 0, 0), (0, i, 0), (0, 0, i), (i, i, i))):
                    for x in (104 + i * 2, 105 + i * 2):
                        self.assertEqual(image.getpixel((x, 428 + row * 35)), expected)


if __name__ == "__main__":
    unittest.main()
