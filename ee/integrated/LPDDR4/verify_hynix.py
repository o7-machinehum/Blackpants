#!/usr/bin/env python3
"""Check U301 from manufacturer drawings, CSV and optional KiCad XML export.

Usage: python3 verify_hynix.py [export.xml] [--rayson PDF] [--micron PDF]
                              [--one-gb PDF]
The optional PDFs are the exact revisions linked in sourcing.md. This is a
static ball map and supply-net check. No KiCad source files are opened.
"""
import argparse
import csv
import re
import subprocess
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROWS = [*'ABCDEFGHJKLMNPRTUVWY', 'AA', 'AB']
COLUMNS = (1, 2, 3, 4, 5, 8, 9, 10, 11, 12)
PART = 'H9HCNNNBKUMLXR-NEE'


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def normalize(name):
    for a, b in [('ZQ0', 'ZQ'), ('CS0_', 'CS_'), ('CKE0_', 'CKE_'),
                 ('CK_c_', 'CK_N_'), ('CK_t_', 'CK_P_')]:
        name = name.replace(a, b)
    name = re.sub(r'^ODT_(?!CA_)', 'ODT_CA_', name)
    name = re.sub(r'DQS(\d)_t', r'DQS_P\1', name)
    name = re.sub(r'DQS(\d)_c', r'DQS_N\1', name)
    # The Hynix ball table uses RESET. Its pin description specifies active LOW.
    if name in ('RESET', 'RESET_n'):
        return 'RESET_N'
    return name.replace('_A', '_a').replace('_B', '_b')


def pdf_page(pdf, number, mode='-layout'):
    return subprocess.check_output(
        ['pdftotext', mode, '-f', str(number), '-l', str(number), str(pdf), '-'])


def hynix(pdf, small=False):
    # Origin at A1, PDF points. On these drawings the channel letter and
    # strobe polarity are separate words stacked inside the same ball cell.
    x0, y0, dx, dy, xaxis = (197.75, 198.02, 18.30, 15.37, 171.56) if small else (
        206.1, 173.5, 18.3, 15.36, 180)
    table = ET.fromstring(pdf_page(pdf, 6, '-bbox'))
    words = defaultdict(list)
    axes = {}
    for word in table.iterfind('.//{*}word'):
        x = (float(word.get('xMin')) + float(word.get('xMax'))) / 2
        y = (float(word.get('yMin')) + float(word.get('yMax'))) / 2
        if abs(x - xaxis) < 2 and word.text in ROWS:
            axes[word.text] = y
        col, row = round((x - x0) / dx), round((y - y0) / dy)
        if 0 <= col < 12 and 0 <= row < len(ROWS):
            check(abs(x0 + col * dx - x) < 3, ('unexpected PDF column', x, word.text))
            words[ROWS[row] + str(col + 1)].append((y, word.text))
    for i, r in enumerate(ROWS):
        check(r in axes and abs(axes[r] - y0 - i * dy) < 1, ('PDF row', r))
    return {ball: normalize('_'.join(w for _, w in sorted(parts)))
            for ball, parts in words.items()}


def single_rank(pdf, page):
    text = pdf_page(pdf, page).decode()
    check('Dual-Channel, Single-Rank Discrete FBGA' in text, 'wrong package drawing')
    balls = {}
    for line in text.splitlines():
        fields = line.split()
        if len(fields) == 11 and fields[0] in ROWS:
            for col, label in zip(COLUMNS, fields[1:]):
                key = fields[0] + str(col)
                check(key not in balls, ('duplicate', key))
                balls[key] = normalize(label)
    return balls


def compare(cells, mapping, label):
    mismatch = [(k, mapping.get(k), cells.get(k)) for k in sorted(set(mapping) | set(cells))
                if mapping.get(k) != cells.get(k)]
    check(len(mapping) == len(cells) == 200 and not mismatch, (label, len(cells), mismatch))
    print(label, '— all 200 ball assignments agree')


def check_map(base=BASE):
    pdf = base.parents[2] / 'docs/a523' / (PART + '_LPDDR4_V1.0.pdf')
    with (base / 'pinout.csv').open(newline='') as handle:
        pins = list(csv.DictReader(handle))
    mapping = {r['ball']: r['name'] for r in pins}
    check(len(pins) == 200 and set(mapping) == {r + str(c) for r in ROWS if r not in ('L', 'M') for c in COLUMNS},
          'missing or duplicate package positions')
    cells = hynix(pdf)
    compare(cells, mapping, PART)
    return cells


def check_export(cells, export):
    root = ET.parse(export)
    ram = root.find('components/comp[@ref="U301"]')
    check(ram is not None and ram.findtext('value') == PART, 'U301 value')
    check(ram.findtext('fields/field[@name="MPN"]') == PART, 'U301 order code')
    name = ram.find('libsource').get('part')
    spec = root.find('libparts/libpart[@lib="LPDDR4"][@part="' + name + '"]')
    check(spec is not None, 'missing U301 symbol')
    compare({q.get('num'): q.get('name') for q in spec.findall('pins/pin')},
            cells, 'Exported symbol')
    rails = {'VDD1': 'VDD18_LPDDR', 'VDD2': 'VCC_DRAM', 'VDDQ': 'VCC_DRAM', 'VSS': 'GND'}
    control = {'H4': 'DDR_CS0', 'R4': 'DDR_CS1', 'J4': 'DDR_CKE0', 'P4': 'DDR_CKE1'}
    seen = set()
    for net in root.findall('nets/net'):
        name = net.get('name')
        for pad in net.findall('node[@ref="U301"]'):
            ball = pad.get('pin')
            check(ball not in seen, ('repeated pin', ball))
            seen.add(ball)
            signal = cells[ball]
            if signal in ('DNU', 'NC'):
                check(len(net.findall('node')) == 1 and name.startswith('unconnected-'),
                      ('reserved ball connected', ball, name))
            elif signal in rails:
                check(name == rails[signal], (ball, signal, name))
            else:
                check(not name.startswith('unconnected-'), ('open ball', ball))
            if ball in control:
                check(name.split('/')[-1] == control[ball], (ball, name))
    check(set(cells) == seen, ('missing netlist pins', sorted(set(cells) - seen)))
    print('Checked U301 assembly, supplies, selects, enables and reserved balls')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('export', nargs='?')
    parser.add_argument('--rayson')
    parser.add_argument('--micron')
    parser.add_argument('--one-gb')
    opts = parser.parse_args()
    found = check_map()
    if opts.export:
        check_export(found, opts.export)
    if opts.rayson:
        compare(single_rank(opts.rayson, 6), found, 'Rayson RS512M32LX4D2BNR-53BT')
    if opts.micron:
        compare(single_rank(opts.micron, 31), found, 'Micron MT53E1G32D2FW-046 IT:C')
    if opts.one_gb:
        compare(hynix(opts.one_gb, True), found, 'SK hynix H9HCNNN8KUMLHR-NME')
