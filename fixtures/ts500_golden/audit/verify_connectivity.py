#!/usr/bin/env python3
"""Check every schematic pin against independently transcribed connected groups."""
import argparse
from collections import defaultdict
import csv
from pathlib import Path
import re
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


def schematic_reference():
    groups = defaultdict(set)
    states = {'/': set(), '?': set()}
    seen = set()
    for number, line in enumerate((ROOT/'audit/SCHEMATIC_NET_GROUPS.txt').read_text().splitlines(), 1):
        if not line or line.startswith('#'):
            continue
        if line.startswith('['):
            board, _ = line[1:-1].split()
            continue
        tokens = line.split()
        key = tokens.pop(0) if tokens[0].startswith('@') or tokens[0] in states else number
        pins = {f'{board}.{pin}' for pin in tokens}
        assert len(pins) == len(tokens) and seen.isdisjoint(pins), (number, tokens)
        seen.update(pins)
        (states[key] if key in states else groups[key]).update(pins)
    return {frozenset(pins) for pins in groups.values()}, states


def read_netlist(path):
    groups = defaultdict(set)
    states = {'/': set(), '?': set()}
    pin_table = []
    seen = set()
    for line in path.read_text().splitlines():
        if not line or line.startswith('#'):
            continue
        if line.startswith('.section '):
            _, board, page = line.split()
            continue
        ref, kind, value, *pins = line.split()
        for terminal in pins:
            pin, net = terminal.split('=')
            key = f'{board}.{ref}.{pin}'
            assert key not in seen
            seen.add(key)
            if net == '-':
                status = 'open_throw'
                states['/'].add(key)
            elif net.startswith('?'):
                status = 'unshown'
                states['?'].add(key)
            else:
                status = 'connected'
                groups[net].add(key)
            pin_table.append((board,page,ref,kind,value,pin,net,status))
    return {frozenset(pins) for pins in groups.values()}, states, pin_table


def check_pdf_vector():
    # Optional independent check of exact wire geometry at the junctions on p.2.
    import fitz
    pdf = fitz.open(ROOT/'sources/ts500-schematic-04.pdf')
    page = pdf[1]
    drawn = defaultdict(list)
    for path in page.get_drawings():
        for item in path['items']:
            if item[0] != 'l':
                continue
            a, b = (q * page.rotation_matrix for q in item[1:])
            if abs(a.x-b.x) <= .01:
                drawn[round(a.x, 2)].append(tuple(sorted((round(a.y, 2),round(b.y, 2)))))
    chain = [266.28,273.48,302.16,330.96,366.84,395.64]
    for x in (209.15,446.27):
        assert set(zip(chain,chain[1:])) <= set(drawn[x]), (x,drawn[x])
        # The gap from y=256.92 to 261.24 between the capacitor plates must
        # remain open. An uninterrupted vertical strip here would short C23/C29.
        assert not any(a <= 257 and b >= 261 for a,b in drawn[x]), x
    print('PASS | PDF page 2 vector wire chains and capacitor gaps (C23 / C29)')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--netlist',type=Path,default=ROOT/'netlist/TS500.net')
    p.add_argument('--vector',action='store_true',help='also check the PDF vector geometry with PyMuPDF')
    p.add_argument('--source-zip',type=Path,help='also compare the six enclosed PDF files against input ZIP')
    a=p.parse_args()
    expected, expected_states=schematic_reference()
    actual, actual_states, pins=read_netlist(a.netlist)
    if actual!=expected:
        for label,diff in [('Expected',expected-actual),('Actual',actual-expected)]:
            for group in sorted(tuple(sorted(g)) for g in diff):
                print(label, *group)
        raise SystemExit('FAIL | disconnected or joined schematic wire groups')
    assert actual_states==expected_states
    assert len(pins)==629 and len(actual)==134 and min(map(len,actual))>=2
    with (ROOT/'netlist/PINS.csv').open(newline='') as src:
        reader=csv.reader(src)
        assert next(reader)==['board','schematic_page','ref','kind','schematic_value','pin','net','status']
        assert [tuple(row) for row in reader]==pins
    print('PASS | 134 wire groups, all 629 pin states, and PINS.csv')
    if a.vector:
        check_pdf_vector()
    if a.source_zip:
        with ZipFile(a.source_zip) as z:
            assert len(z.namelist())==6
            assert all(z.read(name)==(ROOT/'sources'/name).read_bytes() for name in z.namelist())
        print('PASS | all six PDFs byte-identical to input ZIP')


if __name__=='__main__':
    main()
