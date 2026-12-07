#!/usr/bin/env python3
"""check_sync.py — netlist <-> DSP constant sync check (Gear Mod Kit v0.3.6).

usage: python3 check_sync.py <netlist.net> <dsp_header.h> [sync_map.tsv] [--board NAME]

1. Every `NAME=number` in the header whose NAME is a netlist ref (R60, C30, ...) must equal the netlist value.
2. sync_map.tsv (optional) lines: `NAME<TAB>expression over refs<TAB>note`, e.g. `R35\tR35+RV1\twet trim nominal`.
   Use it for derived constants. A header constant listed there is checked against the expression instead.
3. A header written by gen_consts.py must also carry the netlist's sha256 and equal a fresh run (STALE / EDITED).
4. Prints netlist sha256 (first 8) for the report header. Exit 1 on any mismatch, ambiguous ref, unreadable
   component value, ref-named constant that is not a plain number, or when nothing was checked.
5. A ref name (or sync_map name) declared in a form this script cannot read (#define, array, unknown type,
   `= expr`) is a FAIL, never skipped. Read: `const`/`constexpr` [unsigned|long|short] double|float|int|auto,
   `NAME = number` or `NAME{number}`, several per declaration.
Netlist rows: `REF TYPE VALUE pin=net ...`; values use SI suffixes (4k22, 620R, 100n, 10kA pot, 100kLOG,
10k@1k5 = nominal 1k5, transformer 1:2 = 2).
`.section BOARD ...` scopes refs; --board picks the board the DSP models (refs on other boards are ignored).
"""
import hashlib, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
EXP = {'f': -15, 'p': -12, 'n': -9, 'u': -6, 'µ': -6, 'm': -3, 'R': 0, 'k': 3, 'K': 3, 'M': 6, 'G': 9}
VALUED = re.compile(r'([RCL](_\w+)?|POT|RHEOSTAT|TRIMMER|XFMR|\w+_RN)$')   # types that must carry a number
NUM = r'[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?'
STAMP = r'// netlist (\S+)(?: (\S+))? sha256 ([0-9a-f]{64}) board (\S+) ns (\S+) \| GENERATED'

def si(v):
    v = v.split('@')[-1].strip()
    m = re.fullmatch(r'(\d*\.?\d+):(\d*\.?\d+)', v)
    if m: return float(m.group(2)) / float(m.group(1))
    v = re.sub(r'((?i:lin|log)|[ABC]|Ω|ohm|[FHV])$', '', v)
    m = re.fullmatch(r'(\d*\.?\d+)([fpnuµmRkKMG]?)(\d*)', v)
    if not m: return None
    a, s, b = m.groups()
    if b and '.' in a: return None
    return float(f"{a}{'.' + b if b else ''}e{EXP.get(s, 0)}")

def netlist(path, board=None):
    vals, raw, seen, dup, bad, cur = {}, {}, {}, set(), [], None
    for line in open(path, encoding='utf8'):
        line = line.split('#')[0].strip()
        if line.startswith('.section'):
            f = line.split(); cur = f[1] if len(f) > 1 else None; continue
        if not line or line.startswith('.'): continue
        if board and cur and cur != board: continue
        f = line.split()
        if len(f) < 3 or '=' in f[2]: continue
        x = si(f[2])
        if x is None:
            if VALUED.match(f[1]): bad.append(' '.join(f[:3]))
            continue
        if f[0] in seen and seen[f[0]] != cur: dup.add(f[0])
        seen[f[0]] = cur; vals[f[0]] = x; raw[f[0]] = f'{f[1]} {f[2]}'
    return vals, dup, bad, raw

def header(path):
    src = re.sub(r'//.*', '', re.sub(r'/\*.*?\*/', '', open(path, encoding='utf8').read(), flags=re.S))
    out = {}
    for decl in re.findall(r'\bconst(?:expr)?\s+(?:(?:unsigned|long|short)\s+)*(?:double|float|int|auto)\s+([^;]+);', src):
        for part in re.split(r',(?![^{]*\})', decl):
            m = re.fullmatch(r'\s*(\w+)\s*(?:=\s*(.+?)|\{\s*(.*?)\s*\})\s*', part, flags=re.S)
            if not m: continue
            lit = re.fullmatch(f'({NUM})[fFlLuU]*', m.group(2) if m.group(2) is not None else m.group(3))
            out[m.group(1)] = float(lit.group(1)) if lit else None
    declared = set(re.findall(r'#\s*define\s+(\w+)', src))
    declared |= set(re.findall(r'\b(\w+)\s*(?:\[[^\]]*\]\s*)*(?:=(?!=)|\{)', src))
    return out, declared

def main():
    if len(sys.argv) < 3: sys.exit(__doc__)
    args = sys.argv[1:]; board = None
    if '--board' in args:
        i = args.index('--board'); board = args[i + 1]; del args[i:i + 2]
    net, hdr = args[0], args[1]
    sha = hashlib.sha256(open(net, 'rb').read()).hexdigest()
    bad = 0
    text = open(hdr, encoding='utf8').read()
    g = re.match(STAMP, text)
    if g:
        import gen_consts
        fname, name, hsha, hboard, ns = g.groups()
        hboard = None if hboard == '-' else hboard
        if board and board != hboard:
            print(f'FAIL header was generated for board {hboard}, not {board}'); bad += 1
        board = hboard
        if hsha != sha:
            print(f'FAIL STALE {hdr}: generated from netlist sha256 {hsha[:8]}, run gen_consts.py again'); bad += 1
        elif text != gen_consts.render(net, board, name, ns, fname):
            print(f'FAIL EDITED {hdr}: differs from gen_consts.py output, run gen_consts.py again'); bad += 1
    vals, dup, unread, _ = netlist(net, board); consts, declared = header(hdr)
    mp = {}
    if len(args) > 2:
        for line in open(args[2], encoding='utf8'):
            if line.strip() and not line.startswith('#'):
                p = line.rstrip('\n').split('\t'); mp[p[0]] = p[1]
    print(f'netlist {net} sha256 {sha[:8]}' + (f' board {board}' if board else ''))
    for u in unread:
        print(f'FAIL UNREADABLE value in netlist: {u}'); bad += 1
    for name in sorted(declared - set(consts)):
        if name in vals or name in mp:
            print(f'FAIL UNREADABLE declaration of {name} in DSP header (#define, array, type or form not read)'); bad += 1
    n = 0
    for name, v in sorted(consts.items()):
        if name in mp:
            try: want = eval(mp[name], {'__builtins__': {}}, vals); src = mp[name]
            except Exception as e:
                print(f'FAIL {name}: sync_map expression "{mp[name]}" ({e})'); bad += 1; n += 1; continue
        elif name in vals:
            want = vals[name]; src = name
        else:
            continue
        n += 1
        if name in dup and name not in mp:
            print(f'AMBIGUOUS {name}: ref on several boards, add to sync_map'); bad += 1; continue
        if v is None:
            print(f'FAIL {name}: not a plain number in the DSP header, cannot be checked'); bad += 1; continue
        ok = abs(v - want) <= 1e-6 * max(abs(want), 1e-30)
        if not ok:
            print(f'FAIL {name} = {v:g} in DSP, netlist {src} = {want:g}'); bad += 1
    if not n:
        print('FAIL no constant in the header carries a netlist ref name'); bad += 1
    print(f'{"PASS" if not bad else "FAIL"} {n} constants checked, {bad} mismatch')
    sys.exit(1 if bad else 0)

if __name__ == '__main__': main()
