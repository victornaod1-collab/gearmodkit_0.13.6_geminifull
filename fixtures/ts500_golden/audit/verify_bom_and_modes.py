from collections import Counter, defaultdict
import csv
from pathlib import Path
import re

bundle = Path(__file__).resolve().parents[1]
pin_rows = []
instances = {}
nets = defaultdict(set)
for line in (bundle / 'netlist/TS500.net').read_text().splitlines():
    if not line.strip() or line.startswith('#'):
        continue
    if line.startswith('.section '):
        _, board, page = line.split()
        continue
    ref, kind, value, *terminals = line.split()
    key = board, ref
    assert key not in instances, key
    assert terminals, key
    pins = {}
    for terminal in terminals:
        pin, node = terminal.split('=')
        assert pin and node and pin not in pins, (key, pin)
        pins[pin] = node
        status = 'open_throw' if node == '-' else 'unshown' if node.startswith('?') else 'connected'
        pin_rows.append((board, page, ref, kind, value, pin, node, status))
        if status == 'connected':
            nets[node].add(f'{board}.{ref}.{pin}')
    instances[key] = (kind, value, pins)

assert all(len(endpoints) >= 2 for endpoints in nets.values())
assert len(nets) == 134
assert len(pin_rows) == 629
assert Counter(row[-1] for row in pin_rows) == {'connected': 610, 'open_throw': 7, 'unshown': 12}

def check_net(node, *expected):
    assert nets[node] == set(expected), (node, sorted(nets[node] ^ set(expected)))

def main_net(node, endpoints):
    check_net(node, *(f'MAIN.{pin}' for pin in endpoints.split()))

main_net('DRIVE_OUT', 'U1.1 R4.2 R5.2 TP1.1 SW2a.HI')
main_net('BYPASS', 'R1.2 R2.1 SW2b.LO')
main_net('SAT_ZK', 'D1.K D2.K')
main_net('SAT_D3_K', 'D2.A D3.K SW1b.HI')
main_net('VU1_A', 'U2.1 R8.2 C5.2 SW1a.LO R9.1 R45.1')
main_net('VU2', 'U3.7 U3.3 U4.3 U4.5 U5.3 U5.5 R13.2 R47.1')
main_net('HEAD_DRV_U4A', 'U4.1 U4.2 TP2.1 R16.1')
main_net('HEAD_NODE', 'R14.2 R15.2 R16.2 R17.2 R18.2 HD1.TOP C8.HI')
main_net('PLAYBACK_OUT', 'U2.7 R20.2 C19.2 C20.2 C21.2 C22.2 R25.1 TP3.1')
main_net('HB_A_BOTTOM', 'C23.2 C24.2 C25.2 C26.1 C27.1 C28.1 R28.1')
main_net('HB_B_BOTTOM', 'C29.2 C30.2 C31.2 C32.1 C33.1 C34.1 R31.1')
main_net('HBE', 'R52.2 SW3b.C U6.1 U6.16')
main_net('HB1', 'R55.2 R58.2 C62.1 D8.K U7.1 U7.8 U8.1 U8.8')
main_net('HB2', 'R57.2 R59.1 C63.1 D9.K U7.9 U7.16 U8.9 U8.16')
main_net('LP1', 'D8.A R56.2 U6.9')
main_net('LP2', 'D9.A R54.2 U6.8')
main_net('LP_C36_RETURN', 'C36.2 U6.11 RN2.TOP2')
main_net('LP_C37_RETURN', 'C37.2 U6.6 RN2.TOP1')
main_net('EQ_OUT', 'U10.1 R32.2 R33.1 TP4.1')
main_net('C', 'U10.6 U10.7 C38.2 R35.1 TP5.1')
main_net('OUTPUT_AMP_IN', 'SW2b.C TP6.1 R38.1 U12.3')
main_net('OUTPUT_FB_SUM', 'R39.1 R40.1 C54.1 C64.1 U12.2')
main_net('T2_DRIVE', 'R40.2 R41.2 C54.2 U13.IN TP7.1 T2.P1_TOP T2.P2_TOP R44.1')
main_net('T2_SERIES', 'T2.S1_BOTTOM T2.S2_TOP')
main_net('OUT_HOT', 'T2.S1_TOP R43.1 J500.2')
main_net('OUT_COLD', 'T2.S2_BOTTOM R43.2 J500.4')
main_net('CHASSIS', 'C65.2 J500.1')
main_net('METER_ENV', 'D4.K D5.K R49.1 C55.1 U14.2 U14.6 U11.5')
check_net('METER_SIGNAL', 'MAIN.U11.6', 'MAIN.U11.7', 'MAIN.CN1.GR', 'METER.CN1.GR', 'METER.P1.HI')
check_net('M_REF16', 'METER.C3.2', 'METER.R16.2', 'METER.R17.1', 'METER.U4.4')

for index in range(1, 17):
    kind, value, pins = instances['METER', f'D{index}']
    assert pins == {'A': f'M_LED{index}', 'K': 'V-' if index in (8, 16) else f'M_LED{index+1}'}
    cmp_package = f'U{(index-1)//4+1}'
    cmp_pins = instances['METER', cmp_package][2]
    j = (index-1) % 4
    assert cmp_pins[('13', '14', '1', '2')[j]] == f'M_LED{index}'
    assert cmp_pins[('10', '8', '6', '4')[j]] == f'M_REF{index}'
    assert cmp_pins[('11', '9', '7', '5')[j]] == 'M_LEVEL'

def normalize_bom(board, kind, value):
    if kind == 'C_BP':
        return value.removeprefix('BP').removesuffix('F').lower()
    if kind == 'C_POL' or (kind == 'C' and board == 'METER'):
        return value.split('-')[0].removesuffix('F').lower()
    if kind == 'C':
        return re.sub(r'^(\d+)\.(\d+)(\w)$', r'\1\3\2', value.removesuffix('F').lower())
    if kind == 'BUSSED_RN':
        return value.split()[-1]
    if kind == 'XFMR':
        return value.removeprefix('Ratio ')
    if kind in ('SOCKET', 'HEADER'):
        return 'SIL_4' if value == '4 pins' else value
    if kind == 'HEAD_COIL':
        return 'UNMARKED' if not value else value
    if kind == 'LED':
        return {'Green': 'GRN', 'Yellow': 'YEL', 'Red': 'RED'}[value]
    if kind == 'TESTPOINT':
        return '-' if not value else value
    return value

parts = {}
exceptions = []
with (bundle / 'BOM.csv').open(encoding='utf-8-sig', newline='') as src:
    for part in csv.DictReader(src):
        board, status = part['board'], part['status']
        refs = part['refs'].split()
        qty = int(part['qty'])
        if status == 'source_NC':
            assert qty == 0 and all((board, ref) not in instances for ref in refs)
        if status != 'fitted':
            continue
        assert qty == len(refs)
        for ref in refs:
            key = board, ref
            assert key not in parts, key
            parts[key] = part
            if ref in ('SW1', 'SW2', 'SW3', 'SW4'):
                assert board == 'MAIN'
                assert instances[board, ref+'a'][1] == instances[board, ref+'b'][1] == part['value_as_printed']
                continue
            kind, schematic_value, pins = instances[key]
            bom_value = normalize_bom(board, kind, part['value_as_printed'])
            if bom_value.upper() != schematic_value.upper():
                exceptions.append((key, schematic_value, bom_value))

assert exceptions == [(('METER','P1'), '20k', '22k'), (('METER','U1'), 'LM339', 'LM339N'),
                      (('METER','U2'), 'LM339', 'LM339N'), (('METER','U3'), 'LM339', 'LM339N'),
                      (('METER','U4'), 'LM339', 'LM339N')], exceptions
collapsed = {(b, r[:-1] if b == 'MAIN' and r.startswith('SW') else r) for b,r in instances}
assert collapsed - set(parts) == {('MAIN', 'J500')}
assert not set(parts) - collapsed
assert Counter(board for board, ref in parts) == {'MAIN': 171, 'METER': 46}

with (bundle / 'netlist/MODES.tsv').open(newline='') as src:
    mode_rows = list(csv.DictReader(src, delimiter='\t'))
assert len({(r['ref'], r['drawing_position']) for r in mode_rows}) == len(mode_rows) == 12
for row in mode_rows:
    for pole in ('a','b'):
        position = row['drawing_position']
        instance = instances['MAIN', row[f'pole_{pole}']]
        assert row[f'{pole}_common_connects_to'] == ('-' if position == 'MID' else instance[2][position])

with (bundle / 'netlist/PINS.csv').open(newline='') as src:
    reader = csv.reader(src)
    assert next(reader) == ['board','schematic_page','ref','kind','schematic_value','pin','net','status']
    assert [tuple(r) for r in reader] == pin_rows

print(f'PASS | {len(parts)} fitted BOM refs | {len(instances)} netlist rows')
print(f'PASS | {len(nets)} named nets | {len(pin_rows)} pin rows | 7 open throws | 12 unshown pins')
print('PASS | 12 mechanical modes, 30 source junction checks, 16 comparator/LED routes')
print('Documented value deltas:', exceptions)
