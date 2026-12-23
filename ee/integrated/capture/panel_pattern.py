"""Produce an unscaled W395HDC001-A test raster. No access to display hardware."""

import argparse
import array
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont

SIZE = 720
LAST = SIZE - 1
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
RED, GREEN, BLUE = (255, 0, 0), (0, 255, 0), (0, 0, 255)
CYAN, MAGENTA, YELLOW = (0, 255, 255), (255, 0, 255), (255, 255, 0)
BARS = (WHITE, YELLOW, CYAN, GREEN, MAGENTA, RED, BLUE, BLACK)
RINGS = {0: WHITE, 2: CYAN, 4: YELLOW, 8: MAGENTA}


FORMATS = ("RGB888", "RGB565LE", "RGB565BE")


def pattern(pixel_format="RGB888"):
    """Return one RGB frame. Window and grating coordinates include both ends."""
    if pixel_format not in FORMATS:
        raise ValueError("Unsupported framebuffer format")
    image = Image.new("RGB", (SIZE, SIZE), BLACK)
    draw = ImageDraw.Draw(image)
    ink = (15, 24, 38)
    faint = (70, 95, 119)
    muted = (180, 199, 217)

    def label(x, y, value, size=17, colour=WHITE):
        font = ImageFont.load_default(size=size)
        draw.text((x, y), value, fill=colour, font=font, anchor="mm")

    for margin, colour in RINGS.items():
        draw.rectangle((margin, margin, LAST - margin, LAST - margin), outline=colour)
    draw.rectangle((14, 14, 705, 705), fill=ink)
    label(360, 41, "TOP", 18)
    draw.polygon([(359, 16), (352, 25), (367, 25)], fill=WHITE)
    label(360, 80, "Blackhat    /    W395HDC001-A", 30)
    for i, (colour, name) in enumerate(zip(BARS, "WYCGMRBK", strict=True)):
        x = 56 + i * 76
        draw.rectangle((x, 116, x + 75, 190), fill=colour)
        label(x + 38, 205, name)
    draw.rectangle((55, 115, 664, 191), outline=faint)

    # Vertical, horizontal and checker gratings. A correct frame has no scaling.
    for left, mode, legend in [(93, 0, "X"), (290, 1, "Y"), (487, 2, "X + Y")]:
        for y in range(249, 313):
            for x in range(left, left + 140):
                parity = (x - left, y - 249, x - left + y - 249)[mode]
                image.putpixel((x, y), WHITE if parity % 2 == 0 else BLACK)
        label(left + 70, 230, legend + "    /    1 px", 15, muted)

    label(60, 359, "LEFT", 20)
    label(654, 359, "RIGHT", 20)
    draw.rectangle((109, 359, 610, 360), fill=faint)
    draw.rectangle((359, 322, 360, 397), fill=WHITE)
    draw.rectangle((322, 359, 397, 360), fill=WHITE)
    draw.ellipse((333, 333, 386, 386), outline=WHITE, width=2)
    # Preserve all 256 levels. A two-pixel step makes the ramp easy to inspect.
    for row, (colour, name) in enumerate(zip((RED, GREEN, BLUE, WHITE), "RGBW", strict=True)):
        y = 415 + row * 35
        label(73, y + 13, name, 17, muted)
        for i in range(256):
            x = 104 + 2 * i
            draw.rectangle((x, y, x + 1, y + 26), fill=tuple(i if ch else 0 for ch in colour))

    label(360, 581, f"720 x 720     /     {pixel_format}     /     1:1", 20)
    label(360, 613, "EDGE DISTANCE IN PIXELS", 14, muted)
    for x, (distance, colour) in zip((234, 318, 402, 486), RINGS.items(), strict=True):
        draw.rectangle((x - 22, 636, x - 6, 642), fill=colour)
        label(x + 11, 639, str(distance), 17)
    label(360, 680, "BOTTOM", 18)
    return image


def packed(image, pixel_format):
    """Contiguous scan lines. Red occupies the most significant five bits of RGB565."""
    if image.mode != "RGB" or pixel_format not in FORMATS:
        raise ValueError("Expected RGB pixels and a supported output format")
    if pixel_format == "RGB888":
        return image.tobytes()
    rgb = image.tobytes()
    words = array.array("H", (
        ((r & 0xf8) << 8) | ((g & 0xfc) << 3) | (b >> 3)
        for r, g, b in zip(rgb[0::3], rgb[1::3], rgb[2::3], strict=True)
    ))
    if words.itemsize != 2:
        raise RuntimeError("Expected 16-bit unsigned short")
    if pixel_format.endswith("LE") != (sys.byteorder == "little"):
        words.byteswap()
    return words.tobytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("png", type=Path, help="output lossless RGB PNG")
    parser.add_argument("--raw", type=Path, help="also write a packed framebuffer without padding")
    parser.add_argument("--format", choices=FORMATS, default=FORMATS[0],
                        help="raw memory layout and on-screen label, independent of panel bus order")
    args = parser.parse_args()
    if args.raw and args.raw.resolve() == args.png.resolve():
        parser.error("Use separate paths for the PNG and raw frame.")
    image = pattern(args.format)
    image.save(args.png, format="PNG")
    if args.raw:
        args.raw.write_bytes(packed(image, args.format))


if __name__ == "__main__":
    main()
