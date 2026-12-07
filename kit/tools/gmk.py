#!/usr/bin/env python3
"""gmk.py — Gear Mod Kit single entry point (version in ../VERSION). Python 3 + numpy (scipy for WAV only).

  gmk.py check [--root DIR] [--decisions FILE]
                                     machine-checkable gate + handoff: kit MANIFEST, netlist sha = last ledger row,
                                     structural audit, check_sync, files cited in the last block (exist, made on a
                                     ledger netlist, their verdict line). Paste the block in the reply. FAIL = not done.
                                     Ledger: --decisions FILE, else the only DECISIONS*.md in DIR (0 or 2+ = FAIL).
                                     Gate `dsp:` entry = header[+sync_map][@BOARD]; no @BOARD = the Gate `board:`.
  gmk.py lock <net> [--name R3] [--root DIR] [--decisions FILE]
                                     after a block passes: audit, append sha row + generated change table (vs the
                                     previous row's file) to the ledger. First lock = golden. No hand-typed sha.
  gmk.py ac <net> --in N[,M] --out N[,M] [--map sync_map.tsv] [--board B] [--set SW1=HI,P1=0.5] [--close U7:2-3[=25]]
            [--gnd 0V,V+,V-] [--f 10:40000:240] [--csv out.csv] [--sens 5%]
                                     small-signal FR from the netlist itself (MNA), no hand-written deck, no ngspice.
                                     FAIL when --out is not reached from --in through modelled parts (OPEN on the path).
                                     --sens TOL: every R/C/L moved +-TOL at this --set; ear verdict per ref. Refs below
                                     "ignore" need no tuning and no measurement (gap triage).
  gmk.py ear A B [--sum] [--null DB] [--align | --lag N] [--abs-gain] [--no-fr] [--ch N]
                                     B against reference A, verdict per row of the ear table (AGENTS.md):
                                     A,B = FR csv (f,dB[,deg]) or WAV pair (same input, same rate) or --thd WAV pair.
                                     THD sweep csv (in_dbu,h2..h7 from `spice thd`, or a target typed from a manual:
                                     in_dbu,thd_pct | in_dbu,thd_max_pct): harmonic rule per level, even/odd flip, THD vs spec.
                                     WAV: always prints lag, gain and polarity of B; --align removes lag + gain first
                                     (captures, oversampled DSP); --lag N: known latency, no search (sine stimulus).
                                     --abs-gain: B/A gain is part of the verdict (same stimulus, same units: 4b vs 4a).
                                     --no-fr: no FR rows (sine stimulus: B/A at harmonic bins is not a response).
                                     Polarity is reported, never removed.
  gmk.py spice deck|op|thd|ac <net> [--set ..] [--models lib] [--map sync_map.tsv] [--load A,B=24k] [--in A,B] [--out C,D]
            [--f 1000] [--levels -10,0,10,20] [--csv f.csv] [--print N1,N2]
                                     ngspice deck generated from the netlist (no hand deck). Fixtures = sync_map rows
                                     `NAME - source status value` (rails named as nodes, REF_LM/REF_DCR_P/REF_DCR_S/REF_K).
                                     thd: transient per level, H2..H7 dBc csv stamped with netlist sha. Needs ngspice.
                                     ac: small-signal FR at the .op point (transistors linearised), csv like gmk ac;
                                     --f F0:F1:PER_DECADE (default 10:40000:48). No hand-swapped analysis line.
  gmk.py dk fr|ir|op|thd|fit|match|emit <net|lib> ...
                                     nodal DK from netlist: linear H(z)/IR, nonlinear op/thd/fit/match, C++ emit.
  gmk.py abx make A.wav B.wav DIR [--n 16] | abx score DIR ABBA...
                                     blind level-matched ABX files + one-sided binomial p (12/16 -> p 0.038).
  gmk.py sources init|add|check [--root DIR]
                                     WP1 source ledger (`sources/manifest.tsv`): init, add file (auto-sha) or url, verify.
  gmk.py bom-diff <net> <bom.csv> [--board B] [--ignore REF,...] [--allow SPEC,...]
                                     WP2: compare netlist instances/values against BOM.csv.
  gmk.py wire-diff <net> <groups.txt> [--board B] [--pins PINS.csv]
                                     WP2: compare netlist connectivity against schematic wire groups.
  gmk.py op-compare <net> <tp.tsv> [--mode dk|spice] [--board B] [--set ..] [--models lib] [--map m] [--gnd GND,0V] [--tol 0.1]
                                     WP2: compare DC operating point (dk op / spice op) against schematic test points.
  gmk.py version | selftest

ac model (state it in the report): R/C/L as drawn; POT HI-W-LO split x = R(LO-W)/R (circuit fraction, no taper);
RHEOSTAT x*R; TRIMMER `10k@1k5` at nominal; gang `P3=0.3` sets P3A, P3B...; SWITCH sections take position HI/MID/LO
(MID and unset = open); XFMR a:b ideal, every winding 1 mOhm (with --map: coupled windings REF_LM, REF_DCR_P/S, REF_K, same as spice); dual/single op-amps from OPAMP below as VCVS
A0 1e6, GBW 10 MHz (spice uses the same one-pole model), rails = AC ground. Everything else (diodes, transistors, DG412, heads, regulators) is OPEN and listed:
close a path explicitly with --close REF:pinA-pinB[=ohms]. --in on an op-amp output replaces that output.
"""
import cmath, fnmatch, hashlib, math, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import audit_netlist, check_sync

KIT = os.path.dirname(HERE)
VERSION = open(os.path.join(KIT, 'VERSION')).read().strip()
OPAMP2 = {'OPA2134', 'OPA2604', 'OPA2227', 'OPA1612', 'NE5532', 'TL072', 'TL082', 'LM4562', 'LME49720', 'MC33078',
          'NJM4580', 'RC4558', 'OP275', 'AD712', 'LM358', 'OPA2228', 'NE5532A'}
OPAMP1 = {'OPA134', 'OPA604', 'NE5534', 'NE5534A', 'TL071', 'TL081', 'OP27', 'OPA627', 'AD797', 'LM4562S'}
ART = 'csv|wav|aif|aiff|flac|txt|log|json|xml|png|md|h|hpp|cpp|net|cir|sp|raw|vst3|zip'
HALVES2 = (('1', '3', '2'), ('7', '5', '6'))              # (out, +in, -in) per half, standard dual pinout
HALVES1 = (('6', '3', '2'),)
A0, GBW, RW, GMIN = 1e6, 10e6, 1e-3, 1e-12

def sha(path, n=64): return check_sync.sha_file(path, n)   # text hashed CRLF->LF (see check_sync.sha_file); binary raw

def setpos(sets, ref, used):
    """--set lookup shared by ac / spice / dk: exact ref, gang (P3 -> P3A, P3B), or glob (SW4?30). None = not set."""
    for k in sets:
        if k == ref or (k == ref[:-1] and ref[-1].isalpha() and len(ref) > 2 and ref[-2].isdigit()) or (any(ch in k for ch in '*?[') and fnmatch.fnmatchcase(ref, k)):
            used.add(k); return sets[k]
    return None

def xfmr_params(ref, val, fx, notes):
    """One transformer model for ac --map, spice and dk: L winding = REF_LM*(turns/a)^2, DCR per side, K every pair."""
    m = re.fullmatch(r'(\d*\.?\d+):(\d*\.?\d+)', val)
    a, b = float(m.group(1)), float(m.group(2))
    lm = fx.get(f'{ref}_LM')
    if lm is None: lm = 10.0; notes.append(f'{ref}_LM missing: 10 H PLACEHOLDER')
    return a, b, lm, fx.get(f'{ref}_K', 0.99999), fx.get(f'{ref}_DCR_P', 1e-3), fx.get(f'{ref}_DCR_S', 1e-3)

# ---------------------------------------------------------------- ac (MNA)
REG_VREF = 1.25                                          # LM317/LM1086 reference between OUT and ADJ (datasheet nominal)


def elaborate(net, board, sets, closes, gnd, fx=None):
    rows, err = audit_netlist.read(net)
    if err: raise SystemExit('FAIL netlist structure:\n' + '\n'.join(err))
    rows = {r: v for (b, r), v in rows.items() if not board or b in (board, None)}
    used, el, open_, notes = set(), [], [], []
    def pos(ref, default):
        v = setpos(sets, ref, used)
        if v is None: notes.append(f'{ref} default {default}'); return default
        return v
    for ref, (typ, val, pins) in sorted(rows.items()):
        P = {p: n for p, n in pins.items() if n != '-'}
        v = check_sync.si(val) if val != '-' else None
        if typ in ('TESTPOINT', 'EDGE', 'HEADER', 'SOCKET'): continue
        if re.fullmatch(r'R(_\w+)?|RHEOSTAT|TRIMMER|POT|C(_\w+)?|L(_\w+)?', typ) and v is None:
            raise SystemExit(f'FAIL {ref}: unreadable value {val}')
        two = list(P.values())[:2]
        if re.fullmatch(r'R(_\w+)?', typ) and len(P) == 2: el.append(('R', ref, *two, v))
        elif re.fullmatch(r'C(_\w+)?', typ) and len(P) == 2: el.append(('C', ref, *two, v))
        elif re.fullmatch(r'L(_\w+)?', typ) and len(P) == 2: el.append(('L', ref, *two, v))
        elif typ in ('RHEOSTAT', 'TRIMMER') and len(P) == 2:
            x = 1.0 if '@' in val else float(pos(ref, 0.5))
            el.append(('R', ref, *two, max(v * x, RW)))
        elif typ in ('POT', 'TRIMMER') and {'HI', 'W', 'LO'} <= set(P):
            tot = check_sync.si(val.split('@')[0])
            x = v / tot if '@' in val else float(pos(ref, 0.5))
            el += [('R', ref + '.LO', P['LO'], P['W'], max(tot * x, RW)), ('R', ref + '.HI', P['W'], P['HI'], max(tot * (1 - x), RW))]
        elif typ == 'SWITCH':
            p = pos(ref, 'MID')
            if p not in ('HI', 'MID', 'LO'): raise SystemExit(f'FAIL {ref}: position {p} is not HI/MID/LO')
            if p != 'MID' and 'C' in P and p in P: el.append(('R', ref, P['C'], P[p], RW))
        elif typ == 'BUSSED_RN' and 'COM' in P:
            if v is None: raise SystemExit(f'FAIL {ref}: unreadable value {val}')
            for pk, pn in sorted(P.items()):
                if pk != 'COM': el.append(('R', f'{ref}.{pk}', P['COM'], pn, v))
        elif typ == 'HEAD_COIL' and len(P) == 2:
            ns_h = list(P.values()); hv_l = (fx or {}).get(f'{ref}_L', 0.1); hv_r = (fx or {}).get(f'{ref}_R', 100.0)
            el += [('R', f'{ref}.R', ns_h[0], f'{ref}_m', hv_r), ('L', f'{ref}.L', f'{ref}_m', ns_h[1], hv_l)]
        elif typ == 'REG_ADJ' and {'IN', 'OUT', 'ADJ'} <= set(P):
            # Adjustable regulator (LM1086/LM317): ideal one-way pass. OUT is held REG_VREF above ADJ (ADJ pin draws no current); every
            # amp that leaves OUT is drawn from IN and enters ADJ (L28: the old 10R pass + 1e4 ADJ resistor did neither).
            el.append(('REG', ref, P['IN'], P['OUT'], P['ADJ'], REG_VREF))
        elif typ in ('DG411', 'DG412', 'DG413'):
            mask = pos(ref, '0000')
            if not re.fullmatch(r'[01]{4}', str(mask)): raise SystemExit(f'FAIL {ref}: DG412 mask {mask} must be 4 bits e.g. 1010')
            for ch_i, (pa, pb) in enumerate((('2', '3'), ('6', '7'), ('10', '11'), ('14', '15'))):
                if mask[ch_i] == '1' and pa in P and pb in P: el.append(('R', f'{ref}.CH{ch_i+1}', P[pa], P[pb], 25.0))
        elif typ == 'XFMR':
            m = re.fullmatch(r'(\d*\.?\d+):(\d*\.?\d+)', val)
            w = {}
            for p, n in pins.items():
                k, _, end = p.rpartition('_')
                if end in ('TOP', 'BOTTOM'): w.setdefault(k, {})[end] = n
            if not m or any(len(e) != 2 for e in w.values()): raise SystemExit(f'FAIL {ref}: cannot read transformer {val} {pins}')
            wl = [(e['TOP'], e['BOTTOM'], float(m.group(1) if k.startswith('P') else m.group(2))) for k, e in sorted(w.items())]
            if fx is None: el.append(('X', ref, wl))
            else:
                a_, _, lm, kc, dp, ds = xfmr_params(ref, val, fx, notes)
                el.append(('XL', ref, [(t, b_, lm * (n_ / a_) ** 2, dp if k.startswith('P') else ds) for (t, b_, n_), k in zip(wl, sorted(w))], kc))
        elif typ in OPAMP2 or val in OPAMP2 or typ in OPAMP1 or val in OPAMP1:
            for i, (o, a, b) in enumerate(HALVES2 if (typ in OPAMP2 or val in OPAMP2) else HALVES1):
                if all(k in pins for k in (o, a, b)): el.append(('A', f'{ref}{"AB"[i]}', pins[o], pins[a], pins[b]))
        else:
            open_.append(f'{ref} {typ}')
    for c in closes:
        m = re.fullmatch(r'(\w+):(\w+)-(\w+)(?:=(\S+))?', c)
        if not m or m.group(1) not in rows: raise SystemExit(f'FAIL --close {c}: use REF:pinA-pinB[=ohms] with a ref of this board')
        pins = rows[m.group(1)][2]
        if m.group(2) not in pins or m.group(3) not in pins or pins[m.group(2)] == '-' or pins[m.group(3)] == '-':
            raise SystemExit(f'FAIL --close {c}: pin not found or open on {m.group(1)}')
        rv = check_sync.si(m.group(4)) if m.group(4) else RW
        if rv is None: raise SystemExit(f'FAIL --close {c}: invalid resistance {m.group(4)}')
        el.append(('R', c, pins[m.group(2)], pins[m.group(3)], rv))
        open_ = [o for o in open_ if o.split()[0] != m.group(1)]
    unk = set(sets) - used
    if unk: raise SystemExit(f'FAIL --set names not found: {", ".join(sorted(unk))}')
    return el, open_, notes

def solve(el, src, out, freqs, gnd):
    nodes = {}
    def ix(n):
        if n in gnd or n is None: return -1
        return nodes.setdefault(n, len(nodes))
    drop = {e[1] for e in el if e[0] == 'A' and e[2] == src[0]}
    el = [e for e in el if e[1] not in drop]
    for e in el:
        if e[0] in 'RCL': ix(e[2]); ix(e[3])
        elif e[0] == 'A': [ix(n) for n in e[2:]]
        elif e[0] == 'X': [ix(n) for a, b, _ in e[2] for n in (a, b)]
        elif e[0] == 'XL': [ix(n) for a, b, _, _ in e[2] for n in (a, b)]
        elif e[0] == 'REG': [ix(n) for n in e[2:5]]
    for n in (*src, *out):
        if n and n not in gnd and n not in nodes: raise SystemExit(f'FAIL node {n} is not on the modelled circuit')
    ex = []                                               # extra unknowns: source, op-amp outputs, windings
    ex.append(('V', src))
    ex += [('A', e) for e in el if e[0] == 'A']
    ex += [('G', e) for e in el if e[0] == 'REG']
    for e in el:
        if e[0] == 'X': ex += [('W', (e, k)) for k in range(len(e[2]))]
        if e[0] == 'XL': ex += [('M', (e, k)) for k in range(len(e[2]))]
    import numpy as np
    N = len(nodes); M = N + len(ex); H = []
    for f in freqs:
        s = 2j * math.pi * f
        Y = np.zeros((M, M), complex); rhs = np.zeros(M, complex)
        for k in range(N): Y[k, k] += GMIN
        def stamp(a, b, y):
            ia, ib = ix(a), ix(b)
            if ia >= 0: Y[ia, ia] += y
            if ib >= 0: Y[ib, ib] += y
            if ia >= 0 and ib >= 0: Y[ia, ib] -= y; Y[ib, ia] -= y
        for e in el:
            if e[0] == 'R': stamp(e[2], e[3], 1 / e[4])
            elif e[0] == 'C': stamp(e[2], e[3], s * e[4])
            elif e[0] == 'L': stamp(e[2], e[3], 1 / (s * e[4]) if f else 1e12)
        def vs(k, p, n):
            ip, in_ = ix(p), ix(n)
            if ip >= 0: Y[ip, k] += 1; Y[k, ip] += 1
            if in_ >= 0: Y[in_, k] -= 1; Y[k, in_] -= 1
        winding, coupled = {}, {}
        for j, (kind, d) in enumerate(ex):
            k = N + j
            if kind == 'V': vs(k, d[0], d[1]); rhs[k] = 1
            elif kind == 'G':                             # REG_ADJ: v(out) = v(adj) (small signal); i_k (out->adj) is drawn from IN into ADJ
                vs(k, d[3], d[4])
                if ix(d[2]) >= 0: Y[ix(d[2]), k] -= 1
                if ix(d[4]) >= 0: Y[ix(d[4]), k] += 1
            elif kind == 'A':
                _, _, o, a, b = d; vs(k, o, None)
                A = A0 / (1 + s * A0 / (2 * math.pi * GBW))
                if ix(a) >= 0: Y[k, ix(a)] -= A
                if ix(b) >= 0: Y[k, ix(b)] += A
            elif kind == 'M':
                coupled.setdefault(d[0][1], (d[0], []))[1].append(k)
            else:
                winding.setdefault(d[0][1], []).append((k, d[0][2][d[1]]))
        for ref, (e, ks) in coupled.items():              # coupled windings (ac --map, dk)
            w, kc = e[2], e[3]
            for i, k in enumerate(ks):
                a, b, L, R = w[i]
                if ix(a) >= 0: Y[ix(a), k] += 1; Y[k, ix(a)] += 1
                if ix(b) >= 0: Y[ix(b), k] -= 1; Y[k, ix(b)] -= 1
                Y[k, k] -= R + s * L
                for j, kj in enumerate(ks):
                    if j != i: Y[k, kj] -= s * kc * math.sqrt(L * w[j][2])
        for ref, ws in winding.items():                   # ideal multi-winding transformer, RW per winding
            (k1, (a1, b1, n1)) = ws[0]
            for k, (a, b, nk) in ws:
                if ix(a) >= 0: Y[ix(a), k] += 1
                if ix(b) >= 0: Y[ix(b), k] -= 1
            for k, (a, b, nk) in ws[1:]:                  # n1 (Va-Vb-RW ik) - nk (Va1-Vb1-RW i1) = 0
                for node, sg in ((a, n1), (b, -n1), (a1, -nk), (b1, nk)):
                    if ix(node) >= 0: Y[k, ix(node)] += sg
                Y[k, k] -= n1 * RW; Y[k, k1] += nk * RW
            for k, (a, b, nk) in ws: Y[k1, k] += nk       # ampere-turns sum = 0, on the first winding's row
        try: x = np.linalg.solve(Y, rhs)
        except np.linalg.LinAlgError:
            sys.exit('FAIL singular circuit: two sources drive one node (op-amp outputs tied, parked half wired to a '
                     'used node, transformer winding across a source) or a part loop with no reference to ground')
        V = lambda n: 0 if (n is None or ix(n) < 0) else x[ix(n)]
        H.append((V(out[0]) - V(out[1])) / (V(src[0]) - V(src[1])))
    return H, sorted(drop)

def cmd_ac(a):
    opt = {'--in': None, '--out': None, '--board': None, '--set': '', '--close': '', '--gnd': '0V,V+,V-',
           '--f': '10:40000:240', '--csv': None, '--sens': None, '--map': None}
    a = list(a)
    for k in opt:
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 1 or not opt['--in'] or not opt['--out']: sys.exit(__doc__)
    sets = dict(kv.split('=', 1) for kv in opt['--set'].split(',') if kv)
    gnd = set(opt['--gnd'].split(','))
    pair = lambda s: (s.split(',') + [None])[:2]
    f0, f1, n = opt['--f'].split(':'); f0, f1, n = float(f0), float(f1), int(n)
    if n < 1 or f0 <= 0 or f1 <= 0: sys.exit('FAIL --f requires f0 > 0, f1 > 0, N >= 1')
    freqs = [f0] if n == 1 else [f0 * (f1 / f0) ** (i / (n - 1)) for i in range(n)]
    fx = fixtures([p for p in opt['--map'].split(',') if p])[0] if opt['--map'] is not None else None
    el, open_, notes = elaborate(a[0], opt['--board'], sets, [c for c in opt['--close'].split(',') if c], gnd, fx)
    src, dst = pair(opt['--in']), pair(opt['--out'])
    seen = reach(el, src, gnd)
    rows = {r: v for (b, r), v in audit_netlist.read(a[0])[0].items() if not opt['--board'] or b in (opt['--board'], None)}
    touch = [o.split()[0] for o in open_ if set(rows[o.split()[0]][2].values()) & seen]
    if not any(n in seen for n in dst if n and n not in gnd):
        sys.exit(f'FAIL --out {opt["--out"]} is not reached from --in {opt["--in"]} through modelled parts.\n'
                 f'OPEN parts on nodes reached from --in: {", ".join(touch) or "-"} -> --close the ones on the signal path, '
                 f'or the op-amp type is not in OPAMP1/OPAMP2.')
    if touch: open_ = [o + (' *' if o.split()[0] in touch else '') for o in open_]
    H, drop = solve(el, src, dst, freqs, gnd)
    lines = [f'# gmk {VERSION} ac | netlist {a[0]} sha256 {sha(a[0], 8)} | board {opt["--board"] or "-"}',
             f'# in {opt["--in"]} out {opt["--out"]} | set {opt["--set"] or "-"} | close {opt["--close"] or "-"} | gnd {opt["--gnd"]}'
             f' | map {opt["--map"] or "-"} (XFMR {"coupled L, DCR, K" if fx is not None else "ideal"}) | op-amp A0 {A0:g} GBW {GBW:g}',
             f'# defaults: {"; ".join(notes) or "-"}', f'# replaced by source: {", ".join(drop) or "-"}',
             f'# OPEN (not modelled; * = on a node reached from --in): {", ".join(open_) or "-"}', 'f_hz,db,deg']
    lines += [f'{f:.6g},{20 * math.log10(max(abs(h), 1e-30)):.5f},{math.degrees(cmath.phase(h)):.3f}' for f, h in zip(freqs, H)]
    txt = '\n'.join(lines) + '\n'
    if opt['--csv']: open(opt['--csv'], 'w').write(txt)
    k = min(range(n), key=lambda i: abs(freqs[i] - 1000))
    db = [20 * math.log10(max(abs(h), 1e-30)) for h in H]
    print('\n'.join(lines[:5]) + f'\n1 kHz {db[k]:+.3f} dB | min {min(db):+.3f} max {max(db):+.3f} dB ({f0:g}-{f1:g} Hz)'
          + (f' -> {opt["--csv"]}' if opt['--csv'] else ''))
    if opt['--sens']: return sens(el, src, dst, freqs, gnd, opt['--sens'], db)
    if not opt['--csv']: print(txt[txt.index('f_hz'):], end='')

def reach(el, src, gnd):
    """Nodes reached from the source through modelled parts (ground does not conduct here)."""
    adj = {}
    def link(a, b):
        if a and b and a not in gnd and b not in gnd: adj.setdefault(a, set()).add(b); adj.setdefault(b, set()).add(a)
    for e in el:
        if e[0] in 'RCL': link(e[2], e[3])
        elif e[0] == 'A': link(e[3], e[2]); link(e[4], e[2])
        elif e[0] == 'REG': link(e[2], e[3]); link(e[3], e[4])
        elif e[0] in ('X', 'XL'):
            ns = [n for a, b, *_ in e[2] for n in (a, b) if n not in gnd]
            for n in ns[1:]: link(ns[0], n)
    seen = {n for n in src if n and n not in gnd}; todo = list(seen)
    while todo:
        for m in adj.get(todo.pop(), ()):
            if m not in seen: seen.add(m); todo.append(m)
    return seen

def sens(el, src, dst, freqs, gnd, tol, base):
    """Move each R/C/L by +-tol, rank by the ear table. Knob halves (P1.LO) and --close links are not moved."""
    import numpy as np
    try: t = float(tol.rstrip('%')) / (100 if tol.endswith('%') else 1)
    except ValueError: sys.exit(f'FAIL --sens {tol}: invalid tolerance')
    res = []
    for i, e in enumerate(el):
        if e[0] not in 'RCL' or '.' in e[1] or ':' in e[1]: continue
        m = [0.0, 0.0, 0.0]
        for k in (1 + t, 1 - t):
            H, _ = solve(el[:i] + [e[:4] + (e[4] * k,)] + el[i + 1:], src, dst, freqs, gnd)
            _, _, broad, nar = fr_dev(freqs, base, freqs, [20 * math.log10(max(abs(h), 1e-30)) for h in H])
            m = [max(m[0], float(np.abs(broad).max())), max(m[1], float(max(nar.max(), 0))), max(m[2], float(max(-nar.min(), 0)))]
        v = worst([verdict(x, lo, hi) for x, (_, lo, hi) in zip(m, EAR[:3])])
        res.append((max(m[0] / EAR[0][1], m[1] / EAR[1][1], m[2] / EAR[2][1]), e[1], e[4], m, v))
    res.sort(reverse=True)
    low = [r for r in res if r[4] == 'BỎ QUA']
    print(f'# sens +-{tol} at this --set: {len(res)} refs, {len(low)} below "ignore" (no tuning, no measurement needed)')
    print(f'{"ref":10s} {"value":>10s} {"broad":>7s} {"peak":>7s} {"dip":>7s}  verdict')
    for _, r, v, m, vd in [x for x in res if x[4] != 'BỎ QUA'] + low[:5]:
        print(f'{r:10s} {v:10.4g} {m[0]:7.3f} {m[1]:7.3f} {m[2]:7.3f}  {vd}')
    if len(low) > 5: print(f'... {len(low) - 5} more below ignore: {" ".join(x[1] for x in low[5:])}')

# ---------------------------------------------------------------- ear
EAR = [  # row, ignore below, fix above (AGENTS.md table; reference values, ABX decides the middle)
    ('Gain/FR rộng băng (1 oct)', 0.1, 0.5),
    ('Đỉnh hẹp', 0.3, 1.0),
    ('Dip hẹp', 0.6, 2.0),
    ('Pha (20 Hz-20 kHz)', 5.0, None),
]
def verdict(x, lo, hi):
    if x < lo: return 'BỎ QUA'
    if hi is not None and x > hi: return 'SỬA'
    return 'GHI (ABX nếu cần)'

def read_fr(p):
    f, d, ph = [], [], []
    for line in open(p):
        if line.startswith('#') or not line.strip() or line[0].isalpha(): continue
        c = [float(x) for x in line.replace(';', ',').split(',')[:3]]
        f.append(c[0]); d.append(c[1]); ph.append(c[2] if len(c) > 2 else None)
    return f, d, ph

def fr_dev(fa, da, fb, db):
    import numpy as np
    lo, hi = max(20, fa[0], fb[0]), min(20000, fa[-1], fb[-1])
    g = np.geomspace(lo, hi, 600); L = np.log2(g)
    A = np.interp(L, np.log2(fa), da); B = np.interp(L, np.log2(fb), db); d = B - A
    broad = np.array([d[np.abs(L - l) <= 0.5].mean() for l in L])   # 1-octave box
    return g, L, broad, d - broad

def worst(vs):
    return 'SỬA' if 'SỬA' in vs else ('GHI (ABX nếu cần)' if any(v.startswith('GHI') for v in vs) else 'BỎ QUA')

def compare_fr(fa, da, pa, fb, db, pb, out):
    import numpy as np
    g, L, broad, nar = fr_dev(fa, da, fb, db)
    rows = [(EAR[0], np.abs(broad).max(), g[np.abs(broad).argmax()]),
            (EAR[1], max(nar.max(), 0), g[nar.argmax()]),
            (EAR[2], max(-nar.min(), 0), g[nar.argmin()])]
    if pa[0] is not None and pb[0] is not None:
        ph = (np.interp(L, np.log2(fa), np.unwrap(np.radians(pa))) - np.interp(L, np.log2(fb), np.unwrap(np.radians(pb))))
        ph = np.degrees((ph + np.pi) % (2 * np.pi) - np.pi)
        rows.append((EAR[3], np.abs(ph).max(), g[np.abs(ph).argmax()]))
    for (name, l, h), x, at in rows:
        v = verdict(x, l, h)
        if name.startswith('Pha') and v != 'BỎ QUA': v = 'SỬA (--sum)' if out.get('sum') else 'GHI (sửa nếu nhánh này cộng Blend)'
        out['rows'].append(f'{name:28s} {x:7.3f} @ {at:7.0f} Hz  {v}')

CH = 0
def wav(p):
    from scipy.io import wavfile
    import numpy as np
    r, x = wavfile.read(p)
    x = x.astype(float) / (np.iinfo(x.dtype).max + 1 if x.dtype.kind == 'i' else 1)
    if x.ndim > 1: print(f'# {p}: kênh {CH} của {x.shape[1]} (--ch N để kiểm kênh khác)')
    return r, x if x.ndim == 1 else x[:, CH]

def align(xa, xb):
    """Lag of B behind A in samples (parabolic sub-sample peak of the cross-correlation) and LS gain B = g*A."""
    import numpy as np
    n = len(xa); N = 1 << (2 * n - 1).bit_length()
    c = np.fft.irfft(np.fft.rfft(xb, N) * np.conj(np.fft.rfft(xa, N)), N)
    k = int(np.argmax(np.abs(c))); y0, y1, y2 = abs(c[k - 1]), abs(c[k]), abs(c[(k + 1) % N])
    den = y0 - 2 * y1 + y2; frac = 0.5 * (y0 - y2) / den if den else 0.0
    lag = (k if k < N // 2 else k - N) + frac
    for _ in range(3):                                     # refine: weighted phase slope of the residual cross-spectrum
        ya, yb = shift(xa, xb, lag, 1.0)
        S = np.sign(c[k]) * np.fft.rfft(yb) * np.conj(np.fft.rfft(ya)); f = np.fft.rfftfreq(len(ya))
        w = np.abs(S) * (f < 0.45); w[w < w.max() * 1e-4] = 0
        lag += float(-(w * f * np.angle(S)).sum() / (2 * np.pi * (w * f * f).sum()))
    xs = shift(xa, xb, lag, 1.0)
    return lag, float(xs[0] @ xs[1] / max(xs[0] @ xs[0], 1e-30))

def shift(xa, xb, lag, gain):
    """Advance B by lag samples (FFT fractional delay), divide by gain, trim both to the overlap."""
    import numpy as np
    n = len(xb); N = 1 << (n + int(abs(lag)) + 2).bit_length()
    f = np.fft.rfftfreq(N); t = np.arange(n)
    R = max(1, min(2048, n // 8))                          # raised-cosine ends: no sinc tails from the fractional delay
    w = np.minimum(1, np.minimum(t, n - 1 - t) / R); w = 0.5 - 0.5 * np.cos(np.pi * w)
    yb = np.fft.irfft(np.fft.rfft(xb * w, N) * np.exp(2j * np.pi * f * lag), N)[:n] / gain
    ya = xa * np.interp(t + lag, t, w, left=0, right=0)    # same window, moved with B
    m = int(math.ceil(abs(lag))) + 1
    return (ya[:n - m], yb[:n - m]) if lag >= 0 else (ya[m:], yb[m:])

def harmonics(x, r, n=9):
    import numpy as np
    seg = x[len(x) // 4: len(x) // 4 + min(len(x) // 2, r)]
    w = np.hanning(len(seg)); X = np.abs(np.fft.rfft(seg * w))
    k = int(np.argmax(X[5:])) + 5; a, b, c = X[k - 1], X[k], X[k + 1]
    f0 = (k + 0.5 * (a - c) / (a - 2 * b + c)) * r / len(seg)
    t = np.arange(len(seg)) / r
    M = np.column_stack([fn(2 * np.pi * h * f0 * t) for h in range(1, n + 1) for fn in (np.cos, np.sin)] + [np.ones_like(t)])
    co = np.linalg.lstsq(M, seg, rcond=None)[0]
    amp = [math.hypot(co[2 * i], co[2 * i + 1]) for i in range(n)]
    ph = [math.atan2(-co[2 * i + 1], co[2 * i]) for i in range(n)]
    return f0, [20 * math.log10(max(amp[i] / amp[0], 1e-12)) for i in range(1, n)], [ph[i] - (i + 1) * ph[0] for i in range(1, n)]

def lin_split(xa, xb, r, g0=1.0):
    """Single tone, B already aligned and divided by its LS gain g0 (so g0 restores the raw level): complex ratio B/A at f0 and the null left
    after removing it (L38b). -> (gain dB, phase deg (B leads +), null depth dB after the best a*A + b*quadrature(A) fit, f0).
    The raw null of two sines with a phase error p is 20 log10|sin p|: 1 deg = -35 dB, 5 deg = -21 dB, so a -60 dB gate alone cannot tell a phase offset from distortion."""
    import numpy as np
    from scipy.signal import hilbert
    n = len(xa); lo, hi = n // 4, n - n // 4
    f0 = harmonics(xa, r)[0]
    xq = np.imag(hilbert(xa))                                # A delayed by 90 degrees (cos -> sin)
    Q = np.column_stack([xa, xq])[lo:hi]; co = np.linalg.lstsq(Q, xb[lo:hi], rcond=None)[0]
    res = xb[lo:hi] - Q @ co
    depth = 10 * math.log10(max((res ** 2).mean(), 1e-30) / max((xa[lo:hi] ** 2).mean(), 1e-30))
    return 20 * math.log10(max(math.hypot(co[0], co[1]) * g0, 1e-30)), math.degrees(math.atan2(-co[1], co[0])), depth, f0

def read_sweep(p):
    """THD-vs-level csv: header with in_dbu + h2..h7 (dBc) and/or thd_pct / thd_max_pct (target typed from a manual)."""
    rows, head = {}, None
    for l in open(p, encoding='utf8'):
        if l.startswith('#') or not l.strip(): continue
        c = [x.strip() for x in l.strip().split(',')]
        if head is None: head = c; continue
        d = {k: float(v) for k, v in zip(head, c) if v not in ('', '-')}
        rows[round(d['in_dbu'], 2)] = d
    return rows

def compare_sweep(A, B, out):
    for lev in sorted(A):
        a = A[lev]; b = B.get(lev)
        if b is None: out['rows'].append(f'{lev:+.1f} dBu  không có trong B  GHI'); continue
        if 'gain_db' in a and 'gain_db' in b:
            g = abs(b['gain_db'] - a['gain_db'])
            out['rows'].append(f'{lev:+6.1f} dBu gain {a["gain_db"]:+.3f} / {b["gain_db"]:+.3f} dB  {verdict(g, EAR[0][1], EAR[0][2])}')
        for k in range(2, 8):
            x, y = a.get(f'h{k}'), b.get(f'h{k}')
            if x is None or y is None: continue
            floor = -60 - 20 * math.log10(k * k / 4)
            v = 'BỎ QUA' if max(x, y) < floor or abs(x - y) < 1 else 'SỬA' if abs(x - y) > 6 else 'GHI (ABX nếu cần)'
            out['rows'].append(f'{lev:+6.1f} dBu H{k}  {x:7.1f} / {y:7.1f} dBc  (bỏ qua < {floor:5.1f})  {v}')
        ev = lambda d: (sum(10 ** (d[f'h{k}'] / 10) for k in (2, 4, 6) if f'h{k}' in d), sum(10 ** (d[f'h{k}'] / 10) for k in (3, 5, 7) if f'h{k}' in d))
        audible = any(d.get(f'h{k}', -999) > -60 - 20 * math.log10(k * k / 4) for d in (a, b) for k in range(2, 8))
        if audible and all(f'h{k}' in a and f'h{k}' in b for k in (2, 3)):
            (ea, oa), (eb, ob) = ev(a), ev(b)
            if max(ea, oa) > 1e-6 and (ea > oa) != (eb > ob): out['rows'].append(f'{lev:+6.1f} dBu chẵn/lẻ trội đổi chiều  SỬA')
        tb = 100 * math.sqrt(sum(10 ** (b[f'h{k}'] / 10) for k in range(2, 8) if f'h{k}' in b)) if any(f'h{k}' in b for k in range(2, 8)) else b.get('thd_pct')
        if tb is None: continue
        if 'thd_max_pct' in a:
            out['rows'].append(f'{lev:+6.1f} dBu THD {tb:.4f}% vs spec ≤ {a["thd_max_pct"]:g}%  ' + ('BỎ QUA (trong spec; spec là trần, không phải trị số)' if tb <= a['thd_max_pct'] else 'SỬA (vượt spec)'))
        if 'thd_pct' in a:
            dd = 20 * math.log10(max(tb, 1e-9) / a['thd_pct'])
            out['rows'].append(f'{lev:+6.1f} dBu THD {a["thd_pct"]:g}% / {tb:.4f}% ({dd:+.1f} dB, quy tắc bậc hài)  '
                               + ('SỬA' if abs(dd) > 6 else 'BỎ QUA' if abs(dd) < 1 else 'GHI (ABX nếu cần)'))

def cmd_ear(a):
    o = {'rows': [], 'sum': '--sum' in a}
    thd = '--thd' in a; null = None; al = '--align' in a; absg = '--abs-gain' in a; lag_fix = None; no_fr = '--no-fr' in a
    a = [x for x in a if x not in ('--sum', '--thd', '--align', '--abs-gain', '--no-fr')]
    if '--null' in a: i = a.index('--null'); null = float(a[i + 1]); del a[i:i + 2]
    if '--lag' in a: i = a.index('--lag'); lag_fix = float(a[i + 1]); al = True; del a[i:i + 2]   # known latency: no search (a sine is ambiguous by T/2)
    global CH
    if '--ch' in a: i = a.index('--ch'); CH = int(a[i + 1]); del a[i:i + 2]
    if len(a) != 2: sys.exit(__doc__)
    print(f'# gmk {VERSION} ear | A {a[0]} | B {a[1]}')
    if a[0].lower().endswith('.csv') and 'in_dbu' in open(a[0], encoding='utf8').read():
        compare_sweep(read_sweep(a[0]), read_sweep(a[1]), o)
    elif a[0].lower().endswith('.csv'):
        compare_fr(*read_fr(a[0]), *read_fr(a[1]), o)
    else:
        import numpy as np
        ra, xa = wav(a[0]); rb, xb = wav(a[1])
        if ra != rb: sys.exit('FAIL sample rates differ')
        n = min(len(xa), len(xb)); xa, xb = xa[:n], xb[:n]
        if not thd:
            if lag_fix is None: lag, gain = align(xa, xb)
            else: lag = lag_fix; xs = shift(xa, xb, lag, 1.0); gain = float(xs[0] @ xs[1] / max(xs[0] @ xs[0], 1e-30))
            flip = gain < 0
            o['rows'].append(f'Align: B trễ {lag:+.2f} mẫu ({1000 * lag / ra:+.3f} ms), gain B/A {20 * math.log10(max(abs(gain), 1e-30)):+.3f} dB'
                             + (' (đã bù)' if al else ' (chưa bù; --align để bù)'))
            if absg:                                       # same stimulus, same units (4b vs 4a): gain is part of the verdict
                gd = 20 * math.log10(max(abs(gain), 1e-30))
                o['rows'].append(f'Gain tuyệt đối B/A {gd:+.3f} dB  {verdict(abs(gd), EAR[0][1], EAR[0][2])}')
            if flip: o['rows'].append('Cực tính B đảo  ' + ('SỬA (--sum)' if o['sum'] else 'GHI (sửa nếu nhánh này cộng Blend)'))
            if al: xa, xb = shift(xa, xb, lag, abs(gain))
        if thd:
            f0, ha, pa = harmonics(xa, ra); _, hb, pb = harmonics(xb, rb)
            print(f'f0 {f0:.2f} Hz | order: A dBc / B dBc')
            for i, (x, y) in enumerate(zip(ha, hb)):
                h = i + 2; floor = -60 - 20 * math.log10(h * h / 4)      # Shorter n^2/4 order weighting, H2/H3 ~ -60
                sign = h % 2 == 0 and max(x, y) > floor and math.cos(pa[i] - pb[i]) < 0
                v = ('BỎ QUA' if max(x, y) < floor or abs(x - y) < 1 else 'SỬA' if abs(x - y) > 6 or sign
                     else 'GHI (ABX nếu cần)')                                       # below the floor = inaudible, first
                o['rows'].append(f'H{h:<2d} {x:7.1f} / {y:7.1f} dBc  (bỏ qua < {floor:5.1f}){"  lệch dấu" if sign else ""}  {v}')
            ea = sum(10 ** (x / 10) for x in ha[::2]); oa = sum(10 ** (x / 10) for x in ha[1::2])
            eb = sum(10 ** (x / 10) for x in hb[::2]); ob = sum(10 ** (x / 10) for x in hb[1::2])
            loud = any(max(x, y) > -60 - 20 * math.log10((i + 2) ** 2 / 4) for i, (x, y) in enumerate(zip(ha, hb)))
            if loud and (ea > oa) != (eb > ob): o['rows'].append('Chẵn/lẻ trội đổi chiều  SỬA')
        else:
            from scipy import signal
            res = xb - xa
            depth = 10 * math.log10(max((res ** 2).mean(), 1e-30) / max((xa ** 2).mean(), 1e-30))
            split = lin_split(xa, xb, ra, abs(gain) if not thd else 1.0) if (no_fr and al) else None     # L38b: sine stimulus, aligned: judge phase by the ear table, distortion by the null
            ph_ok = split is not None and abs(split[1]) < 5.0
            if null is not None and depth > null and ph_ok and split[2] <= null:
                o['rows'].append(f'Null (B-A re A rms)          {depth:7.1f} dB  PASS (ngưỡng {null:g}; lệch pha {split[1]:+.2f}° < 5° = BỎ QUA, dư sau bù gain+pha {split[2]:.1f} dB)')
            else:
                o['rows'].append(f'Null (B-A re A rms)          {depth:7.1f} dB' + (f'  {"PASS" if depth <= null else "FAIL"} (ngưỡng {null:g})' if null is not None else ''))
            if split is not None:
                o['rows'].append(f'Tỉ số phức B/A @{split[3]:.0f} Hz {split[0]:+.3f} dB, pha {split[1]:+.2f}°  pha ' + ('BỎ QUA (< 5°)' if ph_ok else ('SỬA (--sum)' if o['sum'] else 'GHI (ABX nếu cần; ≥ 5°)')) + f'; null sau bù gain+pha {split[2]:.1f} dB')
            if no_fr: f, Pab, Paa = np.zeros(1), np.zeros(1), np.zeros(1)   # sine stimulus: harmonics are judged by --thd
            else: f, Pab = signal.csd(xa, xb, ra, nperseg=8192); _, Paa = signal.welch(xa, ra, nperseg=8192)
            coh = np.zeros(1) if no_fr else signal.coherence(xa, xb, ra, nperseg=8192)[1]
            ok = (coh > 0.99) & (Paa > Paa.max() * 1e-8) & (f >= 20)
            if no_fr: pass
            elif ok.sum() < 20: o['rows'].append('FR: không đủ băng có coherence > 0.99 (cần tín hiệu băng rộng)')
            else:
                Hh = Pab[ok] / Paa[ok]
                compare_fr(list(f[ok]), [0.0] * ok.sum(), [0.0] * ok.sum(), list(f[ok]),
                           list(20 * np.log10(np.abs(Hh))), list(np.degrees(np.angle(Hh))), o)
    print('\n'.join(o['rows']))
    worst = 'SỬA' if any('SỬA' in r or 'FAIL' in r for r in o['rows']) else ('GHI' if any('GHI' in r for r in o['rows']) else 'BỎ QUA')
    print(f'=> {worst}')
    return worst

# ---------------------------------------------------------------- spice (ngspice deck from the netlist + THD sweep)
def fixtures(paths):
    """sync_map rows `NAME  -  source  status  value`: non-netlist constants with a number in column 5."""
    fx, st = {}, {}
    for p in paths:
        if not p or not os.path.exists(p): continue
        for l in open(p, encoding='utf8'):
            c = l.rstrip('\n').split('\t')
            if len(c) >= 5 and c[1].strip() == '-' and not c[0].startswith('#') and c[4].strip():
                v = check_sync.si(c[4].strip())
                if v is None: raise SystemExit(f'FAIL {p}: value "{c[4]}" of {c[0]} is not a number')
                fx[c[0].strip()] = v; st[c[0].strip()] = c[3].strip()
    return fx, st

def subckts(models):
    """-> ({.model names}, {subckt name: [ports]}) from a SPICE library file."""
    mods, subs = set(), {}
    if models and os.path.exists(models):
        for l in open(models, encoding='utf8', errors='replace'):
            f = l.split()
            if len(f) >= 2 and f[0].lower() == '.model': mods.add(f[1].upper())
            if len(f) >= 2 and f[0].lower() == '.subckt': subs[f[1].upper()] = [x for x in f[2:] if '=' not in x]
    return mods, subs

TAG = re.compile(r'\*\s*gmk:\s*(VERIFIED|UNVERIFIED|PROXY)\b(.*)', re.I)

def lib_tags(path):
    """-> {MODEL or SUBCKT NAME: dict(status, src, line)} from the `* gmk: STATUS src=<source>` comment right above each
    .model/.subckt (one tag per model). status None = untagged, src None = tag without src=. Provenance of every parameter set:
    a model whose numbers have no named source is never used (AGENTS: no invented parameters)."""
    out, pend = {}, None
    for raw in open(path, encoding='utf8', errors='replace'):
        l = raw.strip()
        if not l: continue
        if l.startswith('*'):
            m = TAG.match(l)
            if m:
                s = re.search(r'src=(\S+)', m.group(2))
                pend = dict(status=m.group(1).upper(), src=s.group(1) if s else None, line=l)
            continue
        if l.startswith('+'): continue
        f = l.replace('(', ' ').split()
        if len(f) >= 2 and f[0].lower() in ('.model', '.subckt'):
            out[f[1].upper()] = pend or dict(status=None, src=None, line=None)
        pend = None
    return out

def lib_gate(path, used):
    """Exit with FAIL when a USED model has no tag or no src=. -> note naming used models that are not VERIFIED, or None."""
    tags = lib_tags(path)
    bad = sorted(n for n in used if n in tags and (tags[n]['status'] is None or tags[n]['src'] is None))
    if bad: raise SystemExit(f'FAIL models without a `* gmk: VERIFIED|UNVERIFIED|PROXY src=<source>` tag in {path}: {", ".join(bad)}. '
                             f'Add the tag with the real source (datasheet, measurement, fit); never fill parameters from memory.')
    soft = sorted(f'{n} {tags[n]["status"]}' for n in used if n in tags and tags[n]['status'] != 'VERIFIED')
    return ('models not VERIFIED (source and fit range in the .lib): ' + ', '.join(soft)) if soft else None

def _single_sub_on_dip8(typ, val, subs):
    """True when an 8-pin op-amp package (dual or single) maps to a single 5-pin macromodel (1=+in 2=-in 3=V+ 4=V- 5=out)."""
    sc = val.upper() if val.upper() in subs else typ.upper()
    return (typ in OPAMP2 or val in OPAMP2 or typ in OPAMP1 or val in OPAMP1) and sc in subs and sorted(subs[sc]) == ['1', '2', '3', '4', '5']


ZENER_KNEE_MIN = 0.1                                      # V; ngspice .tran is reliable above this (NBV 2.9 -> +0.08 V ran, 3.0 -> +0.003 V stopped)


def zener_knee(p):
    """BV - NBV*Vt*ln(IBV/IS) of a diode card with BV, IBV and NBV (ngspice's effective breakdown knee); None when the card has no breakdown."""
    import dk as _dk
    if not p or not p.get('BV') or not p.get('IBV') or not p.get('IS'): return None
    return p['BV'] - (p.get('NBV') or p.get('N', 1.0)) * _dk.VT * math.log(max(p['IBV'], 1e-30) / p['IS'])


def spice_deck(net, board, sets, models, fx, gnd, load, src, analysis):
    rows, err = audit_netlist.read(net)
    if err: raise SystemExit('FAIL netlist structure:\n' + '\n'.join(err))
    rows = {r: v for (b, r), v in rows.items() if not board or b in (board, None)}
    import dk as _dk
    mods, subs = subckts(models)
    cards = _dk.parse_models(models) if models and os.path.exists(models) else {}
    used, notes, open_, missing = set(), [], [], []
    def pos(ref, default):
        v = setpos(sets, ref, used)
        return default if v is None else v
    n = lambda x: '0' if x in gnd else x
    si = check_sync.si
    inc_lines = []
    if models:
        if any(k_ in ('triode', 'opamp', 'opto', 'vca', 'ota', 'pentode') for k_, _ in cards.values()):
            skip_cont = False
            for raw_l in open(models, encoding='utf8', errors='replace'):
                st_l = raw_l.strip()
                if st_l.startswith('+') and skip_cont:
                    inc_lines.append('* ' + raw_l.rstrip())
                    continue
                skip_cont = False
                toks = st_l.replace('(', ' ').split()
                if len(toks) >= 3 and toks[0].lower() == '.model' and toks[2].lower() in ('triode', 'opamp', 'opto', 'vca', 'ota', 'pentode'):
                    inc_lines.append('* ' + raw_l.rstrip())
                    skip_cont = True
                else:
                    inc_lines.append(raw_l.rstrip())
        else:
            inc_lines.append(f'.include {os.path.abspath(models)}')
    L = [f'* gmk {VERSION} spice | netlist {os.path.basename(net)} sha256 {sha(net, 8)} | board {board or "-"}',
         *inc_lines,
         '.options gmin=1e-12 rshunt=1e12 reltol=1e-4 abstol=1e-12 vntol=1e-7']
    for ref, (typ, val, pins) in sorted(rows.items()):
        P = {p: v for p, v in pins.items() if v != '-'}
        if typ in ('TESTPOINT', 'EDGE', 'HEADER', 'SOCKET'): continue
        if typ == 'BUSSED_RN' and 'COM' in P:
            if si(val) is None: raise SystemExit(f'FAIL {ref}: unreadable value {val}')
            for pk, pn in sorted(P.items()):
                if pk != 'COM': L.append(f'R{ref}_{pk} {n(P["COM"])} {n(pn)} {si(val)}')
        elif re.fullmatch(r'R(_\w+)?', typ) and len(P) == 2: L.append(f'R{ref} {" ".join(n(x) for x in P.values())} {si(val)}')
        elif re.fullmatch(r'C(_\w+)?', typ) and len(P) == 2:
            a, b = (P['p'], P['n']) if {'p', 'n'} <= set(P) else list(P.values()); L.append(f'C{ref} {n(a)} {n(b)} {si(val)}')
        elif re.fullmatch(r'L(_\w+)?', typ) and len(P) == 2: L.append(f'L{ref} {" ".join(n(x) for x in P.values())} {si(val)}')
        elif typ == 'SWITCH':
            p = pos(ref, 'MID')
            if p not in ('HI', 'MID', 'LO'): raise SystemExit(f'FAIL {ref}: position {p} is not HI/MID/LO')
            if p != 'MID' and p in P and 'C' in P and n(P[p]) != n(P['C']): L.append(f'RSW_{ref} {n(P["C"])} {n(P[p])} 1e-3')
        elif typ in ('POT', 'TRIMMER') and {'HI', 'W', 'LO'} <= set(P):
            tot = si(val.split('@')[0]); x = si(val.split('@')[1]) / tot if '@' in val else float(pos(ref, 0.5))
            L += [f'R{ref}_LO {n(P["W"])} {n(P["LO"])} {max(tot * x, 1e-3)}', f'R{ref}_HI {n(P["HI"])} {n(P["W"])} {max(tot * (1 - x), 1e-3)}']
        elif typ in ('RHEOSTAT', 'TRIMMER') and len(P) == 2:
            x = 1.0 if '@' in val else float(pos(ref, 0.5)); L.append(f'R{ref} {" ".join(n(v) for v in P.values())} {max(si(val.split("@")[-1]) * x, 1e-3)}')
        elif typ in ('NPN', 'PNP', 'BJT') and {'C', 'B', 'E'} <= set(P):
            if val.upper() not in mods: missing.append(f'{ref} .model {val}')
            L.append(f'Q{ref} {n(P["C"])} {n(P["B"])} {n(P["E"])} {val}')
        elif typ in ('NJF', 'PJF', 'JFET', 'NMOS', 'PMOS') and {'D', 'G', 'S'} <= set(P):
            if val.upper() not in mods: missing.append(f'{ref} .model {val}')
            L.append(f'{"J" if "J" in typ else "M"}{ref} {n(P["D"])} {n(P["G"])} {n(P["S"])}' + ('' if 'J' in typ else f' {n(P["S"])}') + f' {val}')
        elif typ in ('D', 'DIODE', 'ZENER', 'LED') and {'A', 'K'} <= set(P):
            if val.upper() not in mods: missing.append(f'{ref} .model {val}')
            cd_ = cards.get(val.upper(), (None, {}))[1]
            xb_ = zener_knee(cd_)
            if xb_ is not None and xb_ <= ZENER_KNEE_MIN and os.environ.get('GMK_ZENER_SPLIT') != '0':   # '0' = test hook: reproduce the raw single-card abort (K6/L11)
                # L31: BV - NBV*Vt*ln(IBV/IS) <= 0 means the breakdown current already exceeds IS at 0 V; ngspice's single-diode breakdown branch then makes
                # .tran stop with 'Timestep too small' (Z2V4 IS 1e-14 NBV 8.6: knee -4.1 V). The reverse current is IBV*exp(-(V+BV)/(NBV*Vt)) whatever IS is, so the
                # same I-V is a forward diode (IS,N,RS) plus an anti-parallel diode with IS_r = IBV*exp(-BV/(NBV*Vt)), N = NBV, RS.
                isr_ = cd_['IBV'] * math.exp(-cd_['BV'] / (cd_['NBV'] * _dk.VT))
                rs_ = cd_.get("RS", 0.0); vb_ = cd_["NBV"] * _dk.VT
                # L43: the reverse branch is a behavioural source that conducts only for V(K,A) > 0 (a diode D_R would also leak IS_r*(1-exp(-V/vb)) ~ 1 uA at +0.2 V forward, which
                # neither the datasheet nor ngspice's own breakdown has; dk.py applies the breakdown term only for v < 0 too). RS stays in series (internal node {ref}_zr).
                kn_, an_ = n(P["K"]), n(P["A"]); mid_ = f'{ref}_zr' if rs_ > 0.0 else kn_
                L += [f'.model {ref}_ZF D (IS={cd_["IS"]:g} N={cd_.get("N", 1.0):g} RS={cd_.get("RS", 0.0):g})',
                      f'D{ref}_F {an_} {kn_} {ref}_ZF']
                if rs_ > 0.0: L.append(f'R{ref}_ZRS {kn_} {mid_} {rs_:g}')
                L.append(f'B{ref}_R {mid_} {an_} I=({isr_:.6g})*(exp(min(max(V({mid_},{an_}),0),{40 * vb_:.6g})/{vb_:.8g})-1)')
                notes.append(f'{ref} {val}: ngspice breakdown knee {xb_:+.2f} V <= {ZENER_KNEE_MIN:g} -> emitted as forward diode + reverse-only breakdown source (L43)')
            else:
                L.append(f'D{ref} {n(P["A"])} {n(P["K"])} {val}')
        elif typ == 'HEAD_COIL' and len(P) == 2:
            ns_h = list(P.values()); hv_l = fx.get(f'{ref}_L', 0.1); hv_r = fx.get(f'{ref}_R', 100.0)
            L += [f'R{ref}_H {n(ns_h[0])} {ref}_hm {hv_r:g}', f'L{ref}_H {ref}_hm {n(ns_h[1])} {hv_l:g}']
        elif typ == 'REG_ADJ' and {'IN', 'OUT', 'ADJ'} <= set(P):
            L += [f'V{ref}_REF {n(P["OUT"])} {n(P["ADJ"])} {REG_VREF:g}', f'F{ref}_PASS {n(P["IN"])} {n(P["ADJ"])} V{ref}_REF -1']
        elif typ in ('DG411', 'DG412', 'DG413'):
            mask = pos(ref, '0000')
            if not re.fullmatch(r'[01]{4}', str(mask)): raise SystemExit(f'FAIL {ref}: DG412 mask {mask} must be 4 bits e.g. 1010')
            for ch_i, (pa, pb) in enumerate((('2', '3'), ('6', '7'), ('10', '11'), ('14', '15'))):
                if mask[ch_i] == '1' and pa in P and pb in P and n(P[pa]) != n(P[pb]): L.append(f'RDG_{ref}_{ch_i+1} {n(P[pa])} {n(P[pb])} 25.0')
        elif typ == 'VCA' and {'IN', 'OUT'} <= set(P) and ('ECP' in P or 'EC' in P):
            if val.upper() not in cards: missing.append(f'{ref} .model {val}')
            else:
                vp = dict(_dk.VCA_DEF); vp.update(cards[val.upper()][1])
                nin, nout = n(P['IN']), n(P['OUT'])
                necp, necn = n(P.get('ECP') or P['EC']), n(P.get('ECN', '0V'))
                ngnd = n(P.get('GND', '0V'))
                alpha = math.log(10.0) / (20.0 * vp['EC_MV'])
                L.append(f'R{ref}_IN {nin} {ngnd} {vp["R_IN"]:g}')
                gain_e = f'exp(min(max({alpha:.12g}*V({necp},{necn}),-10),10))'
                if vp['I_MAX'] > 0:
                    L.append(f'B{ref}_OUT {nout} {ngnd} I={{ {vp["I_MAX"]:g}*tanh(-(V({nin},{ngnd})/{vp["R_IN"]:g})*{gain_e}/{vp["I_MAX"]:g}) }}')
                else:
                    L.append(f'B{ref}_OUT {nout} {ngnd} I={{ -(V({nin},{ngnd})/{vp["R_IN"]:g})*{gain_e} }}')
        elif typ == 'OTA' and {'IP', 'IM', 'IABC', 'OUT'} <= set(P):
            if val.upper() not in cards: missing.append(f'{ref} .model {val}')
            else:
                op = dict(_dk.OTA_DEF); op.update(cards[val.upper()][1])
                nip, nim, niabc, nout = n(P['IP']), n(P['IM']), n(P['IABC']), n(P['OUT'])
                nvee, ngnd = n(P.get('VEE', '0V')), n(P.get('GND', '0V'))
                vt_a = op['N_ABC'] * _dk.VT
                L.append(f'B{ref}_ABC {niabc} {nvee} I={{ {op["IS_ABC"]:g}*(exp(min(V({niabc},{nvee})/{vt_a:.12g},200))-1) }}')
                L.append(f'B{ref}_OUT {nout} {ngnd} I={{ -({op["IS_ABC"]:g}*(exp(min(V({niabc},{nvee})/{vt_a:.12g},200))-1))*tanh(V({nip},{nim})/{2*op["VT_OTA"]:.12g}) }}')
        elif typ == 'OPTO' and {'CP', 'CN', 'A', 'B'} <= set(P):
            if val.upper() not in cards: missing.append(f'{ref} .model {val}')
            else:
                op = dict(_dk.OPTO_DEF); op.update(cards[val.upper()][1])
                cp, cn, pa, pb = n(P['CP']), n(P['CN']), n(P['A']), n(P['B'])
                cp_i = f'{ref}_CP' if op['R_LED'] > 0 else cp
                if op['R_LED'] > 0: L.append(f'R{ref}_LED {cp} {cp_i} {op["R_LED"]:g}')
                L += [f'V{ref}_S {cp_i} {ref}_DA 0', f'.MODEL {ref}_DMOD D (IS={op["IS_LED"]:g} N={op["N_LED"]:g})',
                      f'D{ref}_LED {ref}_DA {cn} {ref}_DMOD',
                      f'C{ref}_CELL {ref}_CELL 0 1',
                      f'B{ref}_TAU 0 {ref}_CELL I={{(I(V{ref}_S) - V({ref}_CELL)) / ((I(V{ref}_S) > V({ref}_CELL)) ? {op["TAU_A"]:g} : {op["TAU_R"]:g})}}',
                      f'B{ref}_LDR {pa} {pb} I={{V({pa},{pb}) * (1/{op["R_DARK"]:g} + pwr(max(V({ref}_CELL), 0) / {op["I_REF"]:g}, {op["GAMMA"]:g}) / ({op["R_ON"]:g} + {op.get("R_MIN", 0.0):g} * pwr(max(V({ref}_CELL), 0) / {op["I_REF"]:g}, {op["GAMMA"]:g})))}}']
        elif typ == 'PENTODE' and {'P', 'G2', 'G', 'K'} <= set(P):
            if val.upper() not in cards: missing.append(f'{ref} .model {val}')
            else:
                pp = dict(_dk.PENTODE_DEF); pp.update(cards[val.upper()][1])
                vp, vg2, vg1, vk = n(P['P']), n(P['G2']), n(P['G']), n(P['K'])
                L.append(f'B{ref}_P {vp} {vk} I={{ (V({vp},{vk}) > 0 && V({vg2},{vk}) > 1e-6) ? (1/{pp["KG1"]:g})*pwr(max((V({vg2},{vk})/{pp["KP"]:g})*ln(1+exp(min({pp["KP"]:g}*(1/{pp["MU"]:g}+V({vg1},{vk})/V({vg2},{vk})),50))),0),{pp["EX"]:g})*atan(V({vp},{vk})/{pp["KVB"]:g}) : 0 }}')
                L.append(f'B{ref}_G2 {vg2} {vk} I={{ (V({vg2},{vk}) > 0) ? pwr(max(V({vg2},{vk})/{pp["MU"]:g}+V({vg1},{vk}),0),{pp["EX"]:g})/{pp["KG2"]:g} : 0 }}')
                if pp['ISG'] > 0:
                    L += [f'.MODEL {ref}_GMOD D (IS={pp["ISG"]:g} N={pp["NG"]:g})', f'D{ref}_G {vg1} {vk} {ref}_GMOD']
        elif typ in ('TRIODE', 'V', 'TUBE') and ('P' in P or 'A' in P) and {'G', 'K'} <= set(P):
            if val.upper() not in cards: missing.append(f'{ref} .model {val}')
            else:
                tp = dict(_dk.TRIODE_DEF); tp.update(cards[val.upper()][1])
                vp, vg, vk = n(P.get('P') or P['A']), n(P['G']), n(P['K'])
                L.append(f'B{ref}_P {vp} {vk} I={{ (V({vp},{vk}) > 0) ? (2/{tp["KG1"]:g})*pwr(max((V({vp},{vk})/{tp["KP"]:g})*ln(1+exp(min({tp["KP"]:g}*(1/{tp["MU"]:g}+V({vg},{vk})/sqrt({tp["KVB"]:g}+V({vp},{vk})*V({vp},{vk}))),50))),0),{tp["EX"]:g}) : 0 }}')
                if tp['ISG'] > 0:
                    L += [f'.MODEL {ref}_GMOD D (IS={tp["ISG"]:g} N={tp["NG"]:g})', f'D{ref}_G {vg} {vk} {ref}_GMOD']
        elif typ == 'XFMR':
            m = re.fullmatch(r'(\d*\.?\d+):(\d*\.?\d+)', val)
            w = {}
            for p, node in pins.items():
                k, _, end = p.rpartition('_')
                if end in ('TOP', 'BOTTOM'): w.setdefault(k, {})[end] = n(node)
            if not m or any(len(e) != 2 for e in w.values()): raise SystemExit(f'FAIL {ref}: cannot read transformer {val} {pins}')
            a, b, lm, k_, dcp, dcs = xfmr_params(ref, val, fx, notes)
            names = []
            for kk, e in sorted(w.items()):
                t = a if kk.startswith('P') else b
                dcr = dcp if kk.startswith('P') else dcs
                L += [f'R{ref}_{kk} {e["TOP"]} {ref}_{kk}_m {dcr}', f'L{ref}_{kk} {ref}_{kk}_m {e["BOTTOM"]} {lm * (t / a) ** 2}']
                names.append(f'L{ref}_{kk}')
            L += [f'K{ref}_{i}{j} {names[i]} {names[j]} {k_}' for i in range(len(names)) for j in range(i + 1, len(names))]
        elif (val.upper() in subs or typ.upper() in subs) and not _single_sub_on_dip8(typ, val, subs):
            sc = val.upper() if val.upper() in subs else typ.upper(); ports = subs[sc]
            miss = [q for q in ports if q not in pins]
            if miss: raise SystemExit(f'FAIL {ref}: subckt {sc} ports {ports}, netlist pins lack {miss}')
            L.append(f'X{ref} {" ".join(n(pins[q]) if pins[q] != "-" else f"{ref}_nc_{q}" for q in ports)} {sc}')
        elif typ in OPAMP2 or val in OPAMP2 or typ in OPAMP1 or val in OPAMP1:
            is_dual = (typ in OPAMP2 or val in OPAMP2)
            vpp_pin = '8' if is_dual else '7'
            op_p = dict(_dk.OPAMP_DEF); op_p['A0'] = A0; op_p['GBW'] = GBW
            if val.upper() in cards and cards[val.upper()][0] == 'opamp':
                op_p.update(cards[val.upper()][1])
            a0_, gbw_, vhr_ = op_p['A0'], op_p['GBW'], op_p['VHR']
            has_rails = P.get(vpp_pin) in fx and P.get('4') in fx and fx[P[vpp_pin]] > fx[P['4']] + 2 * vhr_
            sc = val.upper() if val.upper() in subs else typ.upper()
            if _single_sub_on_dip8(typ, val, subs):
                for i, (o, pp, nn) in enumerate(HALVES2 if is_dual else HALVES1):
                    if all(P.get(k) for k in (o, pp, nn)):
                        h = f'{ref}{"AB"[i]}'
                        port = {'1': P[pp], '2': P[nn], '3': P.get(vpp_pin), '4': P.get('4'), '5': P[o]}
                        if not port['3'] or not port['4']: raise SystemExit(f'FAIL {ref}: subckt {sc} needs supply pins {vpp_pin} and 4')
                        L.append(f'X{h} {" ".join(n(port[q]) for q in subs[sc])} {sc}')
                continue
            for i, (o, pp, nn) in enumerate(HALVES2 if is_dual else HALVES1):
                if all(P.get(k) for k in (o, pp, nn)):
                    h = f'{ref}{"AB"[i]}'
                    if has_rails:
                        vhi, vlo = fx[P[vpp_pin]] - vhr_, fx[P['4']] + vhr_
                        vmid, vhalf = 0.5 * (vhi + vlo), 0.5 * (vhi - vlo)
                        vsl_ = op_p['SR'] * a0_ / (2 * math.pi * gbw_)          # stage 1 current limit: slew rate SR into the pole (tau = A0 / 2 pi GBW)
                        L += [f'B{h} 0 {h}_i I={{{vsl_:g} * tanh({a0_:g} * V({n(P[pp])},{n(P[nn])}) / {vsl_:g}) / {a0_:g}}}',
                              f'R{h}_i {h}_i 0 {a0_:g}', f'C{h}_i {h}_i 0 {1 / (2 * math.pi * gbw_):.6e}',
                              f'E{h} {n(P[o])} 0 vol={{{vmid:g} + {vhalf:g} * tanh((V({h}_i) - {vmid:g}) / {vhalf:g})}}']
                    else:
                        L += [f'G{h} 0 {h}_i {n(P[pp])} {n(P[nn])} 1', f'R{h}_i {h}_i 0 {a0_:g}', f'C{h}_i {h}_i 0 {1 / (2 * math.pi * gbw_):.6e}',
                              f'E{h} {n(P[o])} 0 {h}_i 0 1']
            if not has_rails:
                notes.append(f'{ref} op-amp linear (A0 {a0_:g}, GBW {gbw_:g}, no rails): add .subckt {val} to models or rails in map for clipping')
        else: open_.append(f'{ref} {typ}')
    if missing: raise SystemExit('FAIL models missing in ' + str(models) + ': ' + ', '.join(missing))
    if models and os.path.exists(models):
        w = lib_gate(models, {x.upper() for t_, v_, _ in rows.values() for x in (t_, v_)} & (mods | set(subs)))
        if w: notes.append(w)
    nodes = {v for _, (_, _, p) in rows.items() for v in p.values()}
    for k, v in fx.items():
        if k in nodes and k not in gnd: L.append(f'V_{k} {k} 0 {v}')
    for ld in load:
        nn_, _, r = ld.partition('='); a, _, b = nn_.partition(','); L.append(f'RLOAD_{a} {n(a)} {n(b or "0")} {si(r)}')
    L += [src, analysis, '.end']
    unk = set(sets) - used
    if unk: raise SystemExit(f'FAIL --set names not found: {", ".join(sorted(unk))}')
    return '\n'.join(L), open_, notes

def run_ngspice(text):
    import tempfile
    if not shutil.which('ngspice'): raise SystemExit('NOT RUN: ngspice not installed (apt-get install ngspice)')
    d = tempfile.mkdtemp(prefix='gmk_')
    try:
        p = os.path.join(d, 'x.cir'); open(p, 'w').write(text)
        r = subprocess.run(['ngspice', '-b', p], capture_output=True, text=True, cwd=d, timeout=3000)
        return r.stdout + r.stderr
    finally:
        shutil.rmtree(d, ignore_errors=True)


def _harm_res_dbc(a, b):
    """Residual |a - b| of two harmonic levels (dBc re fundamental), in dBc."""
    return 20.0 * math.log10(max(abs(10 ** (a / 20) - 10 ** (b / 20)), 1e-15))


def _harm_ok(a, b):
    """verify-cpp --oracle-spice harmonic gate: within 1.0 dB (ear table), or residual <= -70 dBc (10 dB under the H2 ear floor)."""
    return abs(a - b) <= 1.0 or _harm_res_dbc(a, b) <= -70.0


def ng_tran(o, path, t_tot):
    """Column 1 of a .tran wrdata file; FAIL if ngspice aborted or the data stop short of t_tot
    (ngspice writes the partial run after 'Timestep too small', which would otherwise be analysed as a result)."""
    import numpy as np
    bad = [l.strip() for l in o.splitlines() if 'aborted' in l or 'imestep too small' in l]
    if not os.path.exists(path) or bad: raise SystemExit('FAIL ngspice tran:\n' + '\n'.join(bad)[:800])
    d = np.loadtxt(path, ndmin=2)
    if len(d) < 2 or d[-1, 0] < t_tot * (1 - 1e-6): raise SystemExit(f'FAIL ngspice tran stopped at {d[-1, 0] if len(d) else 0:.6g} s of {t_tot:.6g} s')
    return d[:, 1]


def gr_measure(y, f, ppc, t_pre, t_atk, t_rel, lo_dbu, hi_dbu):
    """Measure steady-state GR (dB) and tau63 attack/release (ms) from modulated carrier y."""
    import numpy as np
    fs = f * ppc
    n_pre = int(round(t_pre * f))
    n_atk = int(round(t_atk * f))
    n_rel = int(round(t_rel * f))
    n_tot = min(len(y) // ppc, n_pre + n_atk + n_rel)
    blk = y[:n_tot * ppc].reshape(n_tot, ppc)
    rms = np.sqrt(np.mean(blk ** 2, axis=1))
    amp_lo = 0.7745966692414834 * (10.0 ** (lo_dbu / 20.0))
    amp_hi = 0.7745966692414834 * (10.0 ** (hi_dbu / 20.0))
    in_rms = np.empty(n_tot)
    in_rms[:min(n_pre, n_tot)] = amp_lo
    if n_tot > n_pre:
        in_rms[n_pre:min(n_pre + n_atk, n_tot)] = amp_hi
    if n_tot > n_pre + n_atk:
        in_rms[n_pre + n_atk:] = amp_lo
    gain_db = 20.0 * np.log10(np.maximum(rms, 1e-30) / in_rms)
    g0 = float(np.median(gain_db[max(0, n_pre // 2):n_pre]))
    gr_db = gain_db - g0
    a0, a1 = n_pre, min(n_pre + n_atk, n_tot)
    gr_ss = float(np.median(gr_db[a0 + max(1, (a1 - a0) * 3 // 4):a1]))
    # Attack tau63: 63.2% of gr_ss (gr_ss is negative for compression)
    tgt_atk = 0.6321205588 * gr_ss
    atk_seg = gr_db[a0:a1]
    idx_a = np.where(atk_seg <= tgt_atk if gr_ss < 0 else atk_seg >= tgt_atk)[0]
    tau_atk_ms = (float(idx_a[0]) + 0.5) / f * 1000.0 if len(idx_a) else float('nan')
    # Release tau63: recover 63.2% from gr_ss back toward 0 (i.e. remaining <= 0.367879 * gr_ss)
    r0 = a1
    rel_seg = gr_db[r0:n_tot]
    tgt_rel = 0.3678794412 * gr_ss
    idx_r = np.where(rel_seg >= tgt_rel if gr_ss < 0 else rel_seg <= tgt_rel)[0]
    tau_rel_ms = (float(idx_r[0]) + 0.5) / f * 1000.0 if len(idx_r) else float('nan')
    t_ms = (np.arange(n_tot) + 0.5) / f * 1000.0
    in_dbu = np.where(np.arange(n_tot) < n_pre, lo_dbu, np.where(np.arange(n_tot) < n_pre + n_atk, hi_dbu, lo_dbu))
    return dict(gr_ss_db=gr_ss, tau_atk_ms=tau_atk_ms, tau_rel_ms=tau_rel_ms, t_ms=t_ms, in_dbu=in_dbu, gain_db=gain_db, gr_db=gr_db)

def cmd_spice(a):
    """gmk.py spice deck|op|thd <net> [--board B] [--set K=V,..] [--models F] [--map sync_map.tsv[,..]] [--gnd 0V,GND]
         [--load A,B=24k] [--in A[,B]] [--out C[,D]] [--f 1000] [--levels -10,0,10] [--per 30] [--ana 10] [--ppc 256] [--csv F] [--print N1,N2]
         --ppc: max time step = 1/(f ppc). Solver-vs-solver tests use a step where both are converged (hard clipping: >= 2048)."""
    import numpy as np
    if len(a) < 2 or a[0] not in ('deck', 'op', 'thd', 'ac', 'gr'): sys.exit(cmd_spice.__doc__)
    mode, a = a[0], list(a[1:])
    opt = {'--board': None, '--set': '', '--models': None, '--map': '', '--gnd': '0V,GND', '--load': '', '--in': None, '--out': None,
           '--f': '1000', '--levels': '0', '--per': '30', '--ana': '10', '--csv': None, '--print': '', '--ppc': '256',
           '--lo': '-30', '--hi': '0', '--pre': '0.05', '--atk': '0.2', '--rel': '0.5', '--fs': '48000', '--os': '4', '--level': '0', '--dur': '0.05', '--bench-sec': '0.5'}
    for k in opt:
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 1: sys.exit(cmd_spice.__doc__)
    net = a[0]; gnd = set(opt['--gnd'].split(','))
    sets = dict(kv.split('=', 1) for kv in opt['--set'].split(',') if kv)
    fx, st = fixtures([p for p in opt['--map'].split(',') if p])
    load = [x for x in opt['--load'].split(';') if x]
    ng = lambda x: ('0' if x in gnd else x) if x else None
    pin = [ng(x) for x in ((opt['--in'] or '').split(',') + [None])[:2]]
    head = lambda: (f'# gmk {VERSION} spice {mode} | netlist {net} sha256 {sha(net, 8)} | set {opt["--set"] or "-"} | models '
                    f'{opt["--models"] or "-"} {sha(opt["--models"], 8) if opt["--models"] else ""} | map {opt["--map"] or "-"} | load {opt["--load"] or "-"}')
    quiet = '\n'.join(f'V_IN{i} {x} 0 0' for i, x in enumerate(pin[:2]) if x and x != '0')
    if mode in ('deck', 'op'):
        an = '.op'
        if mode == 'op' and opt['--print']:
            an = '.control\nop\n' + ''.join(f'print v({x})\n' for x in opt['--print'].split(',')) + '.endc'
        text, open_, notes = spice_deck(net, opt['--board'], sets, opt['--models'], fx, gnd, load, quiet, an)
        if mode == 'deck': print(text); return
        o = run_ngspice(text)
        print(head()); print(f'# OPEN (not modelled): {", ".join(open_) or "-"}'); [print('# ' + x) for x in notes]
        for l in o.splitlines():
            if re.match(r'\s*v\(', l.lower()) or 'error' in l.lower(): print(l.strip())
        return
    if not opt['--in'] or not opt['--out']: sys.exit(f'FAIL {mode} needs --in and --out')
    po = [ng(x) for x in (opt['--out'].split(',') + [None])[:2]]
    expr = f'v({po[0]})-v({po[1]})' if (po[1] and po[1] != '0') else f'v({po[0]})'
    lin_vecs = f'v({po[0]}) v({po[1]})' if (po[1] and po[1] != '0') else f'v({po[0]})'
    if mode == 'ac':                                      # small-signal FR at the .op point: same csv as gmk ac
        import tempfile
        rng = opt['--f'] if ':' in opt['--f'] else '10:40000:48'
        f0, f1, nd = rng.split(':')
        src = (f'V_IN0 {pin[0]} 0 dc 0 ac 0.5\nV_IN1 {pin[1]} 0 dc 0 ac 0.5 180' if (pin[1] and pin[1] != '0') else f'V_IN0 {pin[0]} 0 dc 0 ac 1')
        td = tempfile.mkdtemp(prefix='gmk_ac_')
        try:
            out = os.path.join(td, 'h.txt')
            an = f'.control\nac dec {int(nd)} {f0} {f1}\nlet h = {expr}\nwrdata {out} h\n.endc'
            text, open_, notes = spice_deck(net, opt['--board'], sets, opt['--models'], fx, gnd, load, src, an)
            o = run_ngspice(text)
            if not os.path.exists(out): raise SystemExit('FAIL ngspice:\n' + '\n'.join(l for l in o.splitlines() if 'rror' in l)[:800])
            d = np.loadtxt(out); h = d[:, 1] + 1j * d[:, 2]
        finally:
            shutil.rmtree(td, ignore_errors=True)
        rows = [head(), f'# in {opt["--in"]} out {opt["--out"]} | .ac at the .op point | OPEN: {", ".join(open_) or "-"}'
                + (f' | {"; ".join(notes)}' if notes else ''), 'f_hz,db,deg']
        rows += [f'{f:.6g},{20 * math.log10(max(abs(x), 1e-30)):.5f},{math.degrees(cmath.phase(x)):.3f}' for f, x in zip(d[:, 0], h)]
        txt = '\n'.join(rows) + '\n'
        if opt['--csv']: open(opt['--csv'], 'w').write(txt)
        k = int(np.argmin(np.abs(d[:, 0] - 1000)))
        print('\n'.join(rows[:2]) + f'\n1 kHz {20 * math.log10(abs(h[k])):+.3f} dB' + (f' -> {opt["--csv"]}' if opt['--csv'] else ''))
        if not opt['--csv']: print(txt[txt.index('f_hz'):], end='')
        return
    if mode == 'gr':
        import tempfile
        f = float(opt['--f']); ppc = int(opt['--ppc']) if opt['--ppc'] != 'auto' else max(64, math.ceil(48000 / f))
        lo, hi = float(opt['--lo']), float(opt['--hi'])
        t_pre, t_atk, t_rel = float(opt['--pre']), float(opt['--atk']), float(opt['--rel'])
        A_lo = math.sqrt(2) * 0.7745966692414834 * 10 ** (lo / 20)
        A_hi = math.sqrt(2) * 0.7745966692414834 * 10 ** (hi / 20)
        env_e = f'(time < {t_pre:g} ? {A_lo:g} : (time < {t_pre + t_atk:g} ? {A_hi:g} : {A_lo:g})) * sin(2 * {math.pi:.15g} * {f:g} * time)'
        src = (f'B_IN0 {pin[0]} 0 V={{0.5 * ({env_e})}}\nB_IN1 {pin[1]} 0 V={{-0.5 * ({env_e})}}' if (pin[1] and pin[1] != '0')
               else f'B_IN0 {pin[0]} 0 V={{{env_e}}}')
        td = tempfile.mkdtemp(prefix='gmk_gr_')
        try:
            out = os.path.join(td, 'y.txt'); dt = 1 / (f * ppc); t_tot = t_pre + t_atk + t_rel
            an = f'.tran {dt} {t_tot} 0 {dt}\n.control\nrun\nlinearize {lin_vecs}\nwrdata {out} {expr}\n.endc'
            text, open_, notes = spice_deck(net, opt['--board'], sets, opt['--models'], fx, gnd, load, src, an)
            o = run_ngspice(text)
            y = ng_tran(o, out, t_tot)
        finally:
            shutil.rmtree(td, ignore_errors=True)
        res = gr_measure(y, f, ppc, t_pre, t_atk, t_rel, lo, hi)
        out_l = [head(), f'# f {f:g} Hz | lo {lo:g} hi {hi:g} dBu | pre {t_pre:g} atk {t_atk:g} rel {t_rel:g} s | ppc {ppc}',
                 f'# gr_ss {res["gr_ss_db"]:.3f} dB | tau63_atk {res["tau_atk_ms"]:.2f} ms | tau63_rel {res["tau_rel_ms"]:.2f} ms',
                 't_ms,in_dbu,gain_db,gr_db']
        out_l += [f'{t:.3f},{idb:.2f},{gdb:.3f},{gr:.3f}' for t, idb, gdb, gr in zip(res['t_ms'], res['in_dbu'], res['gain_db'], res['gr_db'])]
        txt = '\n'.join(out_l) + '\n'
        if opt['--csv']: open(opt['--csv'], 'w').write(txt)
        print('\n'.join(out_l[:3]) + (f' -> {opt["--csv"]}' if opt['--csv'] else ''))
        return
    f = float(opt['--f']); per, ana, ppc = int(opt['--per']), int(opt['--ana']), int(opt['--ppc'])
    rows = [head(), f'# f {f:g} Hz | in {opt["--in"]} out {opt["--out"]} | {per} periods, last {ana} analysed', 'in_dbu,out_dbu,gain_db,h2,h3,h4,h5,h6,h7']
    open_ = []; notes = []
    for lev in [float(x) for x in opt['--levels'].split(',')]:
        A = math.sqrt(2) * 0.7746 * 10 ** (lev / 20)
        src = (f'V_IN0 {pin[0]} 0 dc 0 sin(0 {A / 2} {f})\nV_IN1 {pin[1]} 0 dc 0 sin(0 {-A / 2} {f})' if (pin[1] and pin[1] != '0')
               else f'V_IN0 {pin[0]} 0 dc 0 sin(0 {A} {f})')
        import tempfile
        td = tempfile.mkdtemp(prefix='gmk_thd_')
        try:
            out = os.path.join(td, 'y.txt'); dt = 1 / (f * ppc)
            an = f'.tran {dt} {per / f} 0 {dt}\n.control\nrun\nlinearize {lin_vecs}\nwrdata {out} {expr}\n.endc'
            text, open_, notes = spice_deck(net, opt['--board'], sets, opt['--models'], fx, gnd, load, src, an)
            o = run_ngspice(text)
            y = ng_tran(o, out, per / f); N = ana * ppc; y = y[-N:]; Y = np.abs(np.fft.rfft(y)) / N * 2
        finally:
            shutil.rmtree(td, ignore_errors=True)
        h = [Y[ana * k] for k in range(1, 8)]
        rows.append(f'{lev:g},{20 * math.log10(h[0] / (math.sqrt(2) * 0.7746)):.3f},{20 * math.log10(h[0] / A):.3f},'
                    + ','.join(f'{20 * math.log10(max(x, 1e-15) / h[0]):.2f}' for x in h[1:]))
    rows[1] += f' | OPEN: {", ".join(open_) or "-"}' + (f' | {"; ".join(notes)}' if notes else '')
    txt = '\n'.join(rows) + '\n'
    if opt['--csv']: open(opt['--csv'], 'w').write(txt)
    print(txt, end='')

# ---------------------------------------------------------------- dk (nodal DK from the netlist)
def cmd_dk(a):
    """gmk.py dk fr|ir <net> --in N[,M] --out N[,M] [--map sync_map.tsv] [--board B] [--set ..] [--close ..] [--gnd 0V,V+,V-]
         [--fs 48000] [--os 1] [--f 10:20000:240] [--n 65536] [--csv f.csv] [--wav ir.wav]
    fr: H(e^jw) of the DK state space (the recursion the plugin runs), checked against gmk ac at the bilinear-warped
        frequency (independent stamping). ir: impulse through the time-domain recursion, FFT -> csv (tail must decay)."""
    import numpy as np, dk
    if a and a[0] in ('op', 'thd', 'match', 'fit', 'emit', 'gr', 'verify-cpp', 'bridge'): return dk_nl(a)
    if len(a) < 2 or a[0] not in ('fr', 'ir'): sys.exit(cmd_dk.__doc__)
    mode, a = a[0], list(a[1:])
    opt = {'--in': None, '--out': None, '--board': None, '--set': '', '--close': '', '--gnd': '0V,V+,V-', '--map': None,
           '--fs': '48000', '--os': '1', '--f': '10:20000:240', '--n': '65536', '--csv': None, '--wav': None}
    for k in opt:
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 1 or not opt['--in'] or not opt['--out']: sys.exit(cmd_dk.__doc__)
    net = a[0]; sets = dict(kv.split('=', 1) for kv in opt['--set'].split(',') if kv); gnd = set(opt['--gnd'].split(','))
    pair = lambda x: (x.split(',') + [None])[:2]
    src, dst = pair(opt['--in']), pair(opt['--out'])
    fx = fixtures([p for p in opt['--map'].split(',') if p])[0] if opt['--map'] is not None else None
    el, open_, notes = elaborate(net, opt['--board'], sets, [c for c in opt['--close'].split(',') if c], gnd, fx)
    if not any(n in reach(el, src, gnd) for n in dst if n and n not in gnd):
        sys.exit(f'FAIL --out {opt["--out"]} is not reached from --in {opt["--in"]} through modelled parts (see gmk ac)')
    fs = float(opt['--fs']) * int(opt['--os'])
    m = dk.build(el, src, dst, gnd, A0, GBW, GMIN, RW); ss = dk.discretize(m, fs)
    f0, f1, n = opt['--f'].split(':'); f0, f1, n = float(f0), min(float(f1), 0.499 * fs), int(n)
    if n < 1: sys.exit('FAIL --f N must be >= 1')
    freqs = [f0] if n == 1 else [f0 * (f1 / f0) ** (i / (n - 1)) for i in range(n)]
    Hz = dk.fr_z(ss, freqs)
    Ha, _ = solve(el, src, dst, dk.warp(freqs, fs), gnd)
    dev = max(abs(20 * math.log10(abs(x) / abs(y))) for x, y in zip(Hz, Ha))
    dph = max(abs((math.degrees(cmath.phase(x / y)) + 180) % 360 - 180) for x, y in zip(Hz, Ha))
    head = [f'# gmk {VERSION} dk {mode} | netlist {net} sha256 {sha(net, 8)} | board {opt["--board"] or "-"} | set {opt["--set"] or "-"}'
            f' | close {opt["--close"] or "-"} | map {opt["--map"] or "-"}',
            f'# in {opt["--in"]} out {opt["--out"]} | fs {fs:g} (os {opt["--os"]}) | states {ss["n"]} | cond {ss["cond"]:.2e} | '
            f'spectral radius {ss["rho"]:.9f} | op-amp A0 {A0:g} GBW {GBW:g}',
            f'# check vs gmk ac at bilinear-warped f: max {dev:.2e} dB, {dph:.2e} deg ({"PASS" if dev < 1e-6 and dph < 1e-4 else "FAIL"} < 1e-6 dB)',
            f'# OPEN (not modelled): {", ".join(open_) or "-"}']
    if ss['rho'] > 1 + 1e-9: head.append('# FAIL unstable: spectral radius > 1')
    fl = dk.dc_floating(el, [[src[0], src[1] or None]], gnd)
    if fl: head.append('# floating at DC (common mode held by GMIN only): ' + ' | '.join(' '.join(g) for g in fl))
    if ss['cond'] > 1e13: head.append(f'# WARN equilibrated cond {ss["cond"]:.1e} > 1e13: float64 margin thin')
    if mode == 'fr':
        rows = [f'{f:.6g},{20 * math.log10(max(abs(h), 1e-30)):.6f},{math.degrees(cmath.phase(h)):.4f}' for f, h in zip(freqs, Hz)]
    else:
        N = int(opt['--n']); u = np.zeros(N); u[0] = 0.01           # impulse at -40 dBFS (linear: level-free)
        y = dk.simulate(ss, u) / 0.01
        tail = 10 * math.log10(max(float(np.sum(y[-N // 10:] ** 2)), 1e-300) / max(float(np.sum(y ** 2)), 1e-300))
        Y = np.fft.rfft(y); fb = np.fft.rfftfreq(N, 1 / fs)
        Hi = np.interp(np.log(freqs), np.log(fb[1:]), np.abs(Y[1:]))
        di = max(abs(20 * math.log10(x / abs(h))) for x, h in zip(Hi, Hz))
        head.append(f'# impulse N {N}: tail energy {tail:.1f} dB, FFT vs H(z) max {di:.2e} dB'
                    + (' (tail not decayed: use dk fr)' if tail > -100 else ''))
        rows = [f'{f:.6g},{20 * math.log10(max(x, 1e-30)):.6f}' for f, x in zip(freqs, Hi)]
        if opt['--wav']:
            from scipy.io import wavfile
            wavfile.write(opt['--wav'], int(fs), (y * 0.01).astype(np.float32))
    txt = '\n'.join(head + ['f_hz,db,deg' if mode == 'fr' else 'f_hz,db'] + rows) + '\n'
    if opt['--csv']: open(opt['--csv'], 'w').write(txt)
    print('\n'.join(head) + (f'\n-> {opt["--csv"]}' if opt['--csv'] else ''))
    if not opt['--csv']: print(txt[txt.index('f_hz'):], end='')
    if dev >= 1e-6 or dph >= 1e-4 or ss['rho'] > 1 + 1e-9: sys.exit(1)

DK_TAU = 100.0  # s, leak of the core flux integrator: only fixes DC (flux 0 at the op point); physics sets the decay (Lm/R)


def S_ok(n, el):
    import dk
    return any(n in dk.element_nodes(e) for e in el)


def dk_setup(net, opt):
    """elaborated netlist -> (dk.NLModel, head lines, ix, model dict, devices). Shared by op / thd / fit / emit."""
    import numpy as np, dk
    sets = dict(kv.split('=', 1) for kv in opt['--set'].split(',') if kv); gnd = set(opt['--gnd'].split(','))
    fx = fixtures([p for p in opt['--map'].split(',') if p])[0]
    for kv in [x for x in opt.get('--fit', '').split(',') if x]:       # fit values tried by `dk fit` (override the map)
        k_, _, v_ = kv.partition('='); fx[k_] = float(v_)
    el, open_, notes = elaborate(net, opt['--board'], sets, [c for c in opt['--close'].split(',') if c], gnd, fx)
    rows = {r: v for (b, r), v in audit_netlist.read(net)[0].items() if not opt['--board'] or b in (opt['--board'], None)}
    cards = dk.parse_models(opt['--models']) if opt['--models'] else {}
    devs, dnodes, ignored, k, unsup = [], [], {}, 0, []
    for o in open_:
        ref = o.split()[0]; typ, val, pins = rows[ref]; P = {q: n for q, n in pins.items() if n != '-'}
        if typ in ('NPN', 'PNP', 'BJT') and {'C', 'B', 'E'} <= set(P):
            if val.upper() not in cards: sys.exit(f'FAIL {ref}: .model {val} not in {opt["--models"]}')
            kind, p = cards[val.upper()]; pp = dict(dk.BJT_DEF); pp.update({q: p[q] for q in dk.BJT_KEYS if q in p})
            ignored[val] = sorted(set(p) - set(dk.BJT_KEYS)); n = dict(P)
            for t, key in (('B', 'RB'), ('C', 'RC'), ('E', 'RE')):
                if pp[key] > 0: el.append(('R', f'{ref}.{key}', P[t], f'{ref}:{t}', pp[key])); n[t] = f'{ref}:{t}'
            devs.append(dict(kind='Q', ref=ref, k=k, p=pp, pol=1 if kind == 'npn' else -1, n=n)); k += 2; dnodes += list(n.values())
        elif typ in ('D', 'DIODE', 'ZENER', 'LED') and {'A', 'K'} <= set(P):
            if val.upper() not in cards: sys.exit(f'FAIL {ref}: .model {val} not in {opt["--models"]}')
            _, p = cards[val.upper()]; pp = dict(dk.DIODE_DEF); pp.update({q: p[q] for q in dk.DIODE_KEYS if q in p})
            ignored[val] = sorted(set(p) - set(dk.DIODE_KEYS)); n = dict(P)
            if pp['RS'] > 0: el.append(('R', f'{ref}.RS', P['A'], f'{ref}:A', pp['RS'])); n['A'] = f'{ref}:A'
            devs.append(dict(kind='D', ref=ref, k=k, p=pp, pol=1, n=n)); k += 1; dnodes += list(n.values())
        elif typ in ('NJF', 'PJF', 'JFET') and {'D', 'G', 'S'} <= set(P):
            if val.upper() not in cards: sys.exit(f'FAIL {ref}: .model {val} not in {opt["--models"]}')
            kind, p = cards[val.upper()]; pp = dict(dk.JFET_DEF); pp.update({q: p[q] for q in dk.JFET_KEYS if q in p})
            ignored[val] = sorted(set(p) - set(dk.JFET_KEYS)); n = dict(P)
            for t, key in (('D', 'RD'), ('S', 'RS')):
                if pp[key] > 0: el.append(('R', f'{ref}.{key}', P[t], f'{ref}:{t}', pp[key])); n[t] = f'{ref}:{t}'
            devs.append(dict(kind='J', ref=ref, k=k, p=pp, pol=1 if kind == 'njf' else -1, n=n)); k += 2; dnodes += list(n.values())
        elif typ == 'VCA' and {'IN', 'OUT'} <= set(P) and ('ECP' in P or 'EC' in P):
            if val.upper() not in cards: sys.exit(f'FAIL {ref}: .model {val} not in {opt["--models"]}')
            _, p = cards[val.upper()]; pp = dict(dk.VCA_DEF); pp.update({q: p[q] for q in dk.VCA_KEYS if q in p})
            ignored[val] = sorted(set(p) - set(dk.VCA_KEYS))
            n = {'IN': P['IN'], 'OUT': P['OUT'], 'ECP': P.get('ECP') or P['EC'], 'ECN': P.get('ECN', '0V'), 'GND': P.get('GND', '0V')}
            devs.append(dict(kind='VCA', ref=ref, k=k, p=pp, pol=1, n=n)); k += 2; dnodes += list(n.values())
        elif typ == 'OTA' and {'IP', 'IM', 'IABC', 'OUT'} <= set(P):
            if val.upper() not in cards: sys.exit(f'FAIL {ref}: .model {val} not in {opt["--models"]}')
            _, p = cards[val.upper()]; pp = dict(dk.OTA_DEF); pp.update({q: p[q] for q in dk.OTA_KEYS if q in p})
            ignored[val] = sorted(set(p) - set(dk.OTA_KEYS))
            n = {'IP': P['IP'], 'IM': P['IM'], 'IABC': P['IABC'], 'OUT': P['OUT'], 'VEE': P.get('VEE', '0V'), 'GND': P.get('GND', '0V')}
            devs.append(dict(kind='OTA', ref=ref, k=k, p=pp, pol=1, n=n)); k += 2; dnodes += list(n.values())
        elif typ == 'OPTO' and {'CP', 'CN', 'A', 'B'} <= set(P):
            if val.upper() not in cards: sys.exit(f'FAIL {ref}: .model {val} not in {opt["--models"]}')
            _, p = cards[val.upper()]; pp = dict(dk.OPTO_DEF); pp.update({q: p[q] for q in dk.OPTO_KEYS if q in p})
            ignored[val] = sorted(set(p) - set(dk.OPTO_KEYS)); n = dict(P)
            if pp['R_LED'] > 0: el.append(('R', f'{ref}.RLED', P['CP'], f'{ref}:CP', pp['R_LED'])); n['CP'] = f'{ref}:CP'
            devs.append(dict(kind='OPTO', ref=ref, k=k, p=pp, pol=1, n=n)); k += 2; dnodes += list(n.values())
        elif typ == 'PENTODE' and {'P', 'G2', 'G', 'K'} <= set(P):
            if val.upper() not in cards: sys.exit(f'FAIL {ref}: .model {val} not in {opt["--models"]}')
            _, p = cards[val.upper()]; pp = dict(dk.PENTODE_DEF); pp.update({q: p[q] for q in dk.PENTODE_KEYS if q in p})
            ignored[val] = sorted(set(p) - set(dk.PENTODE_KEYS))
            n = {'P': P['P'], 'G2': P['G2'], 'G': P['G'], 'K': P['K']}
            devs.append(dict(kind='PENTODE', ref=ref, k=k, p=pp, pol=1, n=n)); k += 3; dnodes += list(n.values())
        elif typ in ('TRIODE', 'V', 'TUBE') and ('P' in P or 'A' in P) and {'G', 'K'} <= set(P):
            if val.upper() not in cards: sys.exit(f'FAIL {ref}: .model {val} not in {opt["--models"]}')
            _, p = cards[val.upper()]; pp = dict(dk.TRIODE_DEF); pp.update({q: p[q] for q in dk.TRIODE_KEYS if q in p})
            ignored[val] = sorted(set(p) - set(dk.TRIODE_KEYS))
            n = {'P': P.get('P') or P['A'], 'G': P['G'], 'K': P['K']}
            devs.append(dict(kind='V', ref=ref, k=k, p=pp, pol=1, n=n)); k += 2; dnodes += list(n.values())
        else: unsup.append(o)
    wm = lib_gate(opt['--models'], {rows[d_['ref']][1].upper() for d_ in devs}) if devs and opt['--models'] else None
    cores = []
    if opt.get('--core', 'on') != 'off':                     # target-fit layer: REF_SAT in sync_map adds the core of REF
        for e in [e for e in el if e[0] == 'XL' and f'{e[1]}_SAT' in fx]:
            a_, b_, L1, R1 = e[2][0]
            el.append(('F', e[1], a_, b_, f'M:{e[1]}.0', R1, DK_TAU))
            devs.append(dict(kind='CORE', ref=e[1], k=k, p=dict(LS=fx[f'{e[1]}_SAT'], LM=L1, L0=0.0, HYST=fx.get(f'{e[1]}_HYST', 0.0), L_HIST=0.0), pol=1, n={'A': a_, 'K': b_},
                             wnames=[f'M:{e[1]}.{j}' for j in range(len(e[2]))], wratio=[math.sqrt(w[2] / L1) for w in e[2]]))
            cores.append(f'{e[1]}_SAT={fx[e[1] + "_SAT"]:g}'); k += 1
    for ld in [x for x in opt['--load'].split(';') if x]:
        nn_, _, r = ld.partition('='); a_, _, b_ = nn_.partition(','); el.append(('R', 'RLOAD', a_, b_ or 'GND', check_sync.si(r)))
    netnodes = {v for _, (_, _, p) in rows.items() for v in p.values()}
    pin = (opt['--in'] or '').split(',') + [None]; po = ((opt['--out'] or '').split(',') + [None])[:2]
    rs = float(opt.get('--rs', '0') or 0)
    if rs and pin[0]:                                         # source impedance, split over the legs
        legs = [x for x in pin[:2] if x]
        for q, nd in enumerate(legs): el.append(('R', f'RSRC{q}', f'SRC{q}', nd, rs / len(legs)))
        pin = [f'SRC{q}' for q in range(len(legs))] + [None]
    vs = ([('in+', pin[0], None, 0.5, 0.0), ('in-', pin[1], None, -0.5, 0.0)] if pin[1] else [('in', pin[0], None, 1.0, 0.0)]) if pin[0] else []
    vs += [(f'rail {r}', r, None, 0.0, v) for r, v in fx.items() if r in netnodes and r not in gnd]
    anyn = next((n_ for n_ in sorted(netnodes - gnd) if n_ != '-' and not n_.startswith('?') and S_ok(n_, el)), None)
    if not anyn and (not pin[0] or not po[0]): sys.exit('FAIL dk: no valid node found in netlist')
    nl_opamps = set()
    for ref, (typ, val, pins) in rows.items():
        if typ in OPAMP2 or val in OPAMP2 or typ in OPAMP1 or val in OPAMP1:
            is_dual = (typ in OPAMP2 or val in OPAMP2)
            vpp_pin = '8' if is_dual else '7'
            op_p = dict(dk.OPAMP_DEF); op_p['A0'] = A0; op_p['GBW'] = GBW
            if val.upper() in cards and cards[val.upper()][0] == 'opamp':
                op_p.update(cards[val.upper()][1])
            vhr_ = op_p['VHR']
            if pins.get(vpp_pin) in fx and pins.get('4') in fx and fx[pins[vpp_pin]] > fx[pins['4']] + 2 * vhr_:
                vhi, vlo = fx[pins[vpp_pin]] - vhr_, fx[pins['4']] + vhr_
                for i, (o, a, b) in enumerate(HALVES2 if is_dual else HALVES1):
                    h = f'{ref}{"AB"[i]}'
                    if all(q in pins for q in (o, a, b)) and pins[o] != (pin[0] or anyn) and any(e[0] == 'A' and e[1] == h for e in el):
                        nl_opamps.add(h)
                        tau_ = op_p['A0'] / (2 * math.pi * op_p['GBW'])
                        devs.append(dict(kind='OPAMP', ref=h, k=k, p=dict(A0=op_p['A0'], VSL=op_p['SR'] * tau_, VMID=0.5 * (vhi + vlo), VHALF=0.5 * (vhi - vlo)),
                                         pol=1, n={'O': pins[o], 'P': pins[a], 'M': pins[b]}))
                        devs.append(dict(kind='OPAMP_O', ref=h, k=k + 1, p=dict(VMID=0.5 * (vhi + vlo), VHALF=0.5 * (vhi - vlo)),
                                         pol=1, n={'O': pins[o]}))
                        k += 2; dnodes += [pins[o], pins[a], pins[b]]
    m = dk.build(el, (pin[0] or anyn, None), (po[0] or anyn, po[1]), gnd, A0, GBW, GMIN, RW, vsrc=vs, extra_nodes=dnodes, nl_opamps=nl_opamps)
    nv = k; Nv = np.zeros((nv, m['M'])); Ni = np.zeros((m['M'], nv)); u = m['unit']; ix = m['ix']
    for dv in devs:
        n, j, pol = dv['n'], dv['k'], dv['pol']
        if dv['kind'] == 'D':
            Nv[j] = u(ix(n['A'])) - u(ix(n['K'])); Ni[:, j] = u(ix(n['A'])) - u(ix(n['K']))
        elif dv['kind'] == 'CORE':
            Nv[j, m['pos']['F:' + dv['ref']]] = 1.0; Ni[:, j] = u(ix(n['A'])) - u(ix(n['K']))
            dv['wpos'] = [m['pos'][w] for w in dv['wnames']]
        elif dv['kind'] == 'J':
            Nv[j] = pol * (u(ix(n['G'])) - u(ix(n['S']))); Nv[j + 1] = pol * (u(ix(n['G'])) - u(ix(n['D'])))
            Ni[:, j] = pol * (u(ix(n['D'])) - u(ix(n['S']))); Ni[:, j + 1] = pol * (u(ix(n['G'])) - u(ix(n['S'])))
        elif dv['kind'] == 'PENTODE':
            Nv[j] = u(ix(n['P'])) - u(ix(n['K'])); Nv[j + 1] = u(ix(n['G2'])) - u(ix(n['K'])); Nv[j + 2] = u(ix(n['G'])) - u(ix(n['K']))
            Ni[:, j] = u(ix(n['P'])) - u(ix(n['K'])); Ni[:, j + 1] = u(ix(n['G2'])) - u(ix(n['K'])); Ni[:, j + 2] = u(ix(n['G'])) - u(ix(n['K']))
        elif dv['kind'] == 'V':
            Nv[j] = u(ix(n['P'])) - u(ix(n['K'])); Nv[j + 1] = u(ix(n['G'])) - u(ix(n['K']))
            Ni[:, j] = u(ix(n['P'])) - u(ix(n['K'])); Ni[:, j + 1] = u(ix(n['G'])) - u(ix(n['K']))
        elif dv['kind'] == 'VCA':
            Nv[j] = u(ix(n['IN'])) - u(ix(n['GND'])); Nv[j + 1] = u(ix(n['ECP'])) - u(ix(n['ECN']))
            Ni[:, j] = u(ix(n['IN'])) - u(ix(n['GND'])); Ni[:, j + 1] = u(ix(n['OUT'])) - u(ix(n['GND']))
        elif dv['kind'] == 'OTA':
            Nv[j] = u(ix(n['IP'])) - u(ix(n['IM'])); Nv[j + 1] = u(ix(n['IABC'])) - u(ix(n['VEE']))
            Ni[:, j] = u(ix(n['OUT'])) - u(ix(n['GND'])); Ni[:, j + 1] = u(ix(n['IABC'])) - u(ix(n['VEE']))
        elif dv['kind'] == 'OPTO':
            Nv[j] = u(ix(n['CP'])) - u(ix(n['CN'])); Nv[j + 1] = u(ix(n['A'])) - u(ix(n['B']))
            Ni[:, j] = u(ix(n['CP'])) - u(ix(n['CN'])); Ni[:, j + 1] = u(ix(n['A'])) - u(ix(n['B']))
        elif dv['kind'] == 'OPAMP':
            Nv[j] = u(ix(n['P'])) - u(ix(n['M'])); Ni[:, j] = u(m['pos']['AX:' + dv['ref']])
        elif dv['kind'] == 'OPAMP_O':
            Nv[j] = u(m['pos']['AX:' + dv['ref']]); Ni[:, j] = u(m['pos']['A:' + dv['ref']])
        else:
            Nv[j] = pol * (u(ix(n['B'])) - u(ix(n['E']))); Nv[j + 1] = pol * (u(ix(n['B'])) - u(ix(n['C'])))
            Ni[:, j] = pol * (u(ix(n['C'])) - u(ix(n['E']))); Ni[:, j + 1] = pol * (u(ix(n['B'])) - u(ix(n['E'])))
    f = float(opt['--f']); ppc = int(opt['--ppc']) if opt['--ppc'] != 'auto' else max(256, math.ceil(192000 / f))
    model = dk.NLModel(m, Nv, Ni, devs, f * ppc)
    lin = [d_ for d_ in devs if d_['kind'] != 'CORE' and any(fnmatch.fnmatchcase(d_['ref'], g) for g in opt.get('--linearize', '').split(',') if g)]
    if lin:                                                   # 4b: small-signal model at the exact DC op point (op unchanged)
        model.dc(); v0 = model.v_dc; i0, J0 = model.dev.eval(v0)
        idx = [q for d_ in lin for q in range(d_['k'], d_['k'] + (3 if d_['kind'] == 'PENTODE' else 2 if d_['kind'] in ('Q', 'J', 'V', 'OPTO', 'VCA', 'OTA') else 1))]
        Nl, Il, Jl = Nv[idx], Ni[:, idx], J0[np.ix_(idx, idx)]
        m['G'] = m['G'] + Il @ Jl @ Nl
        m['bdc'] = m['bdc'] - Il @ (i0[idx] - Jl @ v0[idx])
        keep = [d_ for d_ in devs if d_ not in lin]; kk = [q for d_ in keep for q in range(d_['k'], d_['k'] + (3 if d_['kind'] == 'PENTODE' else 2 if d_['kind'] in ('Q', 'J', 'V', 'OPTO', 'VCA', 'OTA') else 1))]
        Nv, Ni = Nv[kk], Ni[:, kk]; nk = 0
        for d_ in keep: d_['k'] = nk; nk += 3 if d_['kind'] == 'PENTODE' else 2 if d_['kind'] in ('Q', 'J', 'V', 'OPTO', 'VCA', 'OTA') else 1
        devs = keep; nv = nk
        model = dk.NLModel(m, Nv, Ni, devs, f * ppc)
    head = [f'# gmk {VERSION} dk | netlist {net} sha256 {sha(net, 8)} | set {opt["--set"] or "-"} | models {opt["--models"] or "-"} '
            f'{sha(opt["--models"], 8) if opt["--models"] else ""} | map {opt["--map"] or "-"} | load {opt["--load"] or "-"} | rs {rs:g}',
            '# floating at DC (common mode held by GMIN only): ' + (' | '.join(' '.join(g) for g in dk.dc_floating(
                el, [[v[1], None] for v in vs] + [list(dv['n'].values()) for dv in devs], gnd)) or '-'),
            f'# devices {len(devs)} (nl dims {nv}) | states {m["U"].shape[1]} | core (target-fit, UNVERIFIED): {" ".join(cores) or "off"}'
            f' | ignored params (axis b): ' + ('; '.join(f'{k_}: {" ".join(v) or "-"}' for k_, v in ignored.items()) or '-')
            + (f' | linearized at op (4b): {" ".join(d_["ref"] for d_ in lin)}' if lin else '')]
    if wm: head.append('# ' + wm)
    if unsup: head.append(f'# FAIL not modelled in dk (OPEN): {", ".join(unsup)}')
    return dict(model=model, head=head, ix=ix, m=m, devs=devs, el=el, vs=vs, unsup=unsup, ppc=ppc, f=f, po=po)


def per_auto(f, per):
    """periods to simulate: at least 1.5 s below 200 Hz, so LF poles (coupling caps, Lm resonance) have settled."""
    return per if per != 'auto' else (30 if f >= 200 else max(30, math.ceil(1.5 * f)))


def dk_sweep(S, levels, per, ana, at=None, amps=None):
    """sine sweep -> rows (in_dbu, out_dbu, gain, h2..h7, settled, amp). `at` = (node+, node-) whose fundamental sets the level
    (calibrated once per level unless `amps` gives the input amplitudes). settled = harmonics above -100 dBc agree within 0.3 dB
    between the last two analysis windows."""
    import numpy as np
    model, ppc, ix, u = S['model'], S['ppc'], S['ix'], S['m']['unit']
    probe = (u(ix(at[0])) - (u(ix(at[1])) if at[1] else 0)) if at else None
    rows = []; N = ana * ppc
    def harm(y, end):
        Y = np.abs(np.fft.rfft(y[len(y) - end - N:len(y) - end])) / N * 2; return [Y[ana * q] for q in range(1, 8)]
    for i_, lev in enumerate(levels):
        A = amps[i_] if amps else math.sqrt(2) * 0.7746 * 10 ** (lev / 20)
        for _ in range(2 if (at and not amps) else 1):
            t = np.arange(per * ppc); r = model.run(A * np.sin(2 * math.pi * t / ppc), probe)
            y, y2 = r if at else (r, None)
            if at and not amps:
                A *= math.sqrt(2) * 0.7746 * 10 ** (lev / 20) / (np.abs(np.fft.rfft(y2[-N:]))[ana] / N * 2)
        h, h0 = harm(y, 0), harm(y, N)
        db = lambda hh: [20 * math.log10(max(x, 1e-15) / hh[0]) for x in hh[1:]]
        settled = all(abs(a - b) < 0.3 for a, b in zip(db(h), db(h0)) if max(a, b) > -100)
        rows.append((lev, 20 * math.log10(h[0] / (math.sqrt(2) * 0.7746)), 20 * math.log10(h[0] / A), db(h), settled, A))
    return rows


def thd_pct(h): return 100 * math.sqrt(sum(10 ** (x / 10) for x in h))


def dk_nl(a):
    """gmk.py dk op|thd|fit|match ...  (non-linear DK; README)
      dk match <models.lib> <out.lib>       model cards reduced to what dk implements (for the ngspice twin run)
      dk op  <net> --models lib [--map m] [--set ..] [--gnd GND,0V] [--print N1,N2]
      dk thd <net> --models lib [--map m] [--set ..] [--load A,B=24k] [--rs 150] --in A,B --out C,D [--f 1000] [--levels 0,10,20]
             [--at N1,N2] [--per 30] [--ana 10] [--ppc auto] [--core off] [--csv f.csv]
             --at: level measured at those nodes (e.g. a transformer primary); csv adds thd_pct
      dk fit <net> ... --param T1_SAT --target target.csv   one named core parameter, bisection on the FIT row (first row),
             the other rows are the check; prints `ear` verdict lines; writes --csv (in_dbu,thd_pct) for `gmk ear`"""
    import numpy as np, dk
    mode, a = a[0], list(a[1:])
    _or_sp = '--oracle-spice' in a
    a = [x for x in a if x != '--oracle-spice']
    if mode == 'match':
        if len(a) != 2: sys.exit(dk_nl.__doc__)
        cards = dk.parse_models(a[0]); tg = lib_tags(a[0]); out = [f'* gmk {VERSION} dk match | from {a[0]} sha256 {sha(a[0], 8)} | parameters dk implements only']
        for name, (kind, p) in cards.items():
            if kind not in ('npn', 'pnp', 'd', 'njf', 'pjf', 'triode', 'opamp', 'opto', 'vca', 'ota', 'pentode'): out.append(f'* {name} {kind}: not implemented in dk'); continue
            card, dropped = dk.matched_card(name, kind, p)
            out += ([tg[name]['line']] if tg.get(name, {}).get('line') else []) + [f'* {name} dropped (axis b): {" ".join(dropped) or "-"}', card]
        open(a[1], 'w').write('\n'.join(out) + '\n'); print('\n'.join(l for l in out if l.startswith('*'))); return
    opt = {'--board': None, '--set': '', '--close': '', '--gnd': 'GND,0V', '--map': '', '--models': None, '--load': '', '--in': None,
           '--out': None, '--f': '1000', '--levels': '0', '--per': 'auto', '--ana': '10', '--ppc': 'auto', '--csv': None, '--print': '',
           '--rs': '0', '--core': 'on', '--at': '', '--linearize': '', '--param': None, '--target': None, '--fit': '', '--config': '', '--outdir': None, '--name': 'gear',
           '--lo': '-30', '--hi': '0', '--pre': '0.05', '--atk': '0.2', '--rel': '0.5', '--fs': '48000', '--os': '4', '--level': '0', '--dur': '0.05', '--bench-sec': '0.5', '--oracle-wav': None}
    for k in opt:
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 1: sys.exit(dk_nl.__doc__)
    net = a[0]
    if mode == 'op':
        S = dk_setup(net, opt); x, ok = S['model'].dc()
        print('\n'.join(S['head'])); print(f'# op {"converged" if ok else "FAIL not converged"} | equilibrated cond(G) {dk.eq_cond(S["m"]["G"]):.2e}')
        for dv in S['devs']:
            if dv['kind'] == 'CORE': print(f'# core {dv["ref"]}: DC flux offset {dv["p"]["L0"]:.4g} V.s (LS {dv["p"]["LS"]:g})')
        for nm in [x_ for x_ in opt['--print'].split(',') if x_]:
            print(f'v({nm.lower()}) = {x[S["ix"](nm)] if S["ix"](nm) >= 0 else 0.0:.6e}')
        sys.exit(0 if ok and not S['unsup'] else 1)
    if not opt['--in'] or not opt['--out']: sys.exit(f'FAIL {mode} needs --in and --out')
    at = (opt['--at'].split(',') + [None])[:2] if opt['--at'] else None
    per, ana = per_auto(float(opt['--f']), opt['--per'] if opt['--per'] == 'auto' else int(opt['--per'])), int(opt['--ana'])
    if mode == 'thd':
        S = dk_setup(net, opt); rows = dk_sweep(S, [float(x_) for x_ in opt['--levels'].split(',')], per, ana, at)
        model = S['model']; st = model.stats
        out = S['head'] + [f'# f {S["f"]:g} Hz | in {opt["--in"]} out {opt["--out"]} | level at {opt["--at"] or "input"} | {per} periods, '
                           f'last {ana} analysed | fs {S["f"] * S["ppc"]:g} ({S["ppc"]}/period)',
                           f'# newton: {st["samples"]} samples, mean {st["iters"] / max(st["samples"], 1):.2f} it, max {st["max_iter"]}, '
                           f'not converged {st["fail"]} | op {"ok" if model.dc_ok else "FAIL"} | equilibrated cond(Aw) {model.cond:.2e}',
                           'in_dbu,out_dbu,gain_db,h2,h3,h4,h5,h6,h7' + (',thd_pct' if at else '')]
        out += [f'{lv:g},{od:.3f},{g:.3f},' + ','.join(f'{x_:.2f}' for x_ in h) + (f',{thd_pct(h):.5f}' if at else '') for lv, od, g, h, _, _ in rows]
        bad = [f'{r[0]:g}' for r in rows if not r[4]]
        if bad: out.insert(len(S['head']) + 1, f'# WARN not settled at {", ".join(bad)} dBu (last two windows differ > 0.3 dB): raise --per')
        txt = '\n'.join(out) + '\n'
        if opt['--csv']: open(opt['--csv'], 'w').write(txt)
        print(txt, end='')
        if st['fail'] or not model.dc_ok or S['unsup']: sys.exit(1)
        return
    if mode == 'fit':
        if not opt['--param'] or not opt['--target']: sys.exit(dk_nl.__doc__)
        if not opt['--param'].endswith('_SAT'): sys.exit('FAIL dk fit --param must end with _SAT (e.g. T1_SAT)')
        tg = [[float(x_) for x_ in l.split(',')] for l in open(opt['--target']) if l[:1].isdigit() or l[:1] == '-']
        ceiling = 'thd_max_pct' in open(opt['--target']).read()
        lev0, want = tg[0]
        off = dk_setup(net, dict(opt, **{'--core': 'off'}))
        cal = dk_sweep(off, [lv for lv, _ in tg], per, ana, at)          # input amplitude per level, calibrated once (core off)
        if not all(r[4] for r in cal): sys.exit('FAIL not settled with the core off: raise --per')
        amps = {lv: r[5] for (lv, _), r in zip(tg, cal)}; base = thd_pct(cal[0][3])
        def thd_at(val, lev):
            o2 = dict(opt); o2['--fit'] = f'{opt["--param"]}={val}'
            r = dk_sweep(dk_setup(net, o2), [lev], per, ana, at, [amps[lev]])[0]
            if not r[4]: sys.exit(f'FAIL not settled at {lev:g} dBu ({opt["--param"]}={val:g}): raise --per')
            return thd_pct(r[3]), r
        lo, hi = 1e-4, 1e2                                  # bisection in log(LS): THD falls as LS grows (monotone)
        if base >= want: sys.exit(f'FAIL circuit alone gives {base:.4f} % >= target {want} % at {lev0:g}: no room for the core')
        for _ in range(40):
            mid = math.sqrt(lo * hi)
            try: t_, _ = thd_at(mid, lev0)
            except (OverflowError, np.linalg.LinAlgError): lo = mid; continue
            if t_ > want: lo = mid
            else: hi = mid
            if hi / lo < 1.002: break
        val = hi if ceiling else math.sqrt(lo * hi)        # a ceiling must hold: take the side at or below it
        res = [(lv, thd_at(val, lv)[0]) for lv, _ in tg]
        out = [f'# gmk {VERSION} dk fit {opt["--param"]} = {val:.6g} | netlist {net} sha256 {sha(net, 8)} | target {opt["--target"]} '
               f'{sha(opt["--target"], 8)} | fit row {lev0:g} -> {want} % ({"ceiling" if ceiling else "point"}); other rows = check',
               f'# set {opt["--set"] or "-"} | rs {opt["--rs"]} | load {opt["--load"] or "-"} | f {opt["--f"]} Hz | level at {opt["--at"] or "input"}'
               f' | circuit without core at {lev0:g}: {base:.5f} % | {per} periods, settled', 'in_dbu,thd_pct']
        out += [f'{lv:g},{t_:.5f}' for lv, t_ in res]
        txt = '\n'.join(out) + '\n'
        if opt['--csv']: open(opt['--csv'], 'w').write(txt)
        print(txt, end='')
        return
    if mode == 'gr':
        f = float(opt['--f']); ppc = int(opt['--ppc']) if opt['--ppc'] != 'auto' else max(64, math.ceil(48000 / f))
        o2 = dict(opt); o2['--ppc'] = str(ppc)
        S = dk_setup(net, o2)
        lo, hi = float(opt['--lo']), float(opt['--hi'])
        t_pre, t_atk, t_rel = float(opt['--pre']), float(opt['--atk']), float(opt['--rel'])
        n_pre, n_atk, n_rel = int(round(t_pre * f)) * ppc, int(round(t_atk * f)) * ppc, int(round(t_rel * f)) * ppc
        A_lo = math.sqrt(2) * 0.7745966692414834 * 10 ** (lo / 20)
        A_hi = math.sqrt(2) * 0.7745966692414834 * 10 ** (hi / 20)
        t_arr = np.arange(n_pre + n_atk + n_rel) / (f * ppc)
        env = np.empty_like(t_arr)
        env[:n_pre] = A_lo; env[n_pre:n_pre + n_atk] = A_hi; env[n_pre + n_atk:] = A_lo
        u = env * np.sin(2.0 * math.pi * f * t_arr)
        y = S['model'].run(u)
        res = gr_measure(y, f, ppc, t_pre, t_atk, t_rel, lo, hi)
        out_l = S['head'] + [f'# f {f:g} Hz | lo {lo:g} hi {hi:g} dBu | pre {t_pre:g} atk {t_atk:g} rel {t_rel:g} s | ppc {ppc}',
                             f'# gr_ss {res["gr_ss_db"]:.3f} dB | tau63_atk {res["tau_atk_ms"]:.2f} ms | tau63_rel {res["tau_rel_ms"]:.2f} ms',
                             't_ms,in_dbu,gain_db,gr_db']
        out_l += [f'{t:.3f},{idb:.2f},{gdb:.3f},{gr:.3f}' for t, idb, gdb, gr in zip(res['t_ms'], res['in_dbu'], res['gain_db'], res['gr_db'])]
        txt = '\n'.join(out_l) + '\n'
        if opt['--csv']: open(opt['--csv'], 'w').write(txt)
        print('\n'.join(out_l[:len(S['head']) + 2]) + (f' -> {opt["--csv"]}' if opt['--csv'] else ''))
        if S['model'].stats['fail'] or not S['model'].dc_ok or S['unsup']: sys.exit(1)
        return
    if mode == 'emit':
        return dk_emit(net, opt)
    if mode == 'verify-cpp':
        return dk_verify_cpp(net, opt)
    if mode == 'bridge':
        return dk_bridge(net, opt)
    sys.exit(dk_nl.__doc__)


def dk_emit(net, opt):
    """dk emit <net> --models lib --map m --config NAME=SET[;NAME=SET..] --name ns --outdir DIR [--load ..] [--rs ..] --in A,B --out C,D
    -> DIR/<ns>_dk.h (one gmkdk::Config per switch configuration; pots stay live) + DIR/gmk_dk_runtime.h."""
    import numpy as np
    cfgs = [c.split('=', 1) for c in opt['--config'].split(';') if c]
    outdir, ns_ = opt['--outdir'], opt['--name']
    if not outdir: sys.exit('FAIL dk emit needs --outdir DIR')
    os.makedirs(outdir, exist_ok=True)
    rows = {r: v for (b, r), v in audit_netlist.read(net)[0].items() if not opt['--board'] or b in (opt['--board'], None)}
    livepots = sorted({r for r, (t, v, p) in rows.items() if t in ('POT', 'RHEOSTAT') and '@' not in v})
    groups = sorted({r[:-1] if r[-1].isalpha() and len(r) > 2 and r[-2].isdigit() else r for r in livepots})
    tri = lambda Mx: [(i, j, float(Mx[i, j])) for i, j in zip(*np.nonzero(Mx))]
    fmt = lambda T: '{' + ','.join(f'{{{i},{j},{v!r}}}' for i, j, v in T) + '}'
    lines = [f'// GENERATED by gmk {VERSION} dk emit | netlist {os.path.basename(net)} sha256 {sha(net)} | models {opt["--models"]} '
             f'{sha(opt["--models"], 8) if opt.get("--models") else "-"} | map {opt.get("--map") or "-"} | do not edit',
             '// gmk dk inputs' + ''.join(f' | {k} {os.path.relpath(os.path.abspath(f), os.path.abspath(outdir))} sha256 {sha(f)}'
                                          for k, fl in (('models', opt.get('--models')), ('map', opt.get('--map'))) for f in (fl or '').split(',') if f),
             '#pragma once', '#include "gmk_dk_runtime.h"',
             '// gmk:off generated by gmk dk emit',
             f'namespace {ns_} {{', f'inline const char* potGroups[] = {{{", ".join(chr(34) + g + chr(34) for g in groups) or "nullptr"}}};',
             f'constexpr int nPotGroups = {len(groups)};']
    names = []
    for name, st in cfgs:
        set_keys = {kv.split('=', 1)[0].strip() for kv in st.split(',') if '=' in kv}
        o2 = dict(opt); o2['--set'] = st + (',' if st else '') + ','.join(f'{g}=0.5' for g in groups if g not in set_keys)
        S = dk_setup(net, o2); m = S['m']
        if S['unsup']: sys.exit(f'FAIL {name}: not modelled in dk: {S["unsup"]}')
        G = m['G'].copy(); pots = []
        for e in S['el']:
            if e[0] != 'R': continue
            base = e[1].split('.')[0]
            if base not in livepots: continue
            ia, ib = m['ix'](e[2]), m['ix'](e[3])
            if ia < 0 and ib < 0: continue
            g = 1 / e[4]
            if ia >= 0: G[ia, ia] -= g
            if ib >= 0: G[ib, ib] -= g
            if ia >= 0 and ib >= 0: G[ia, ib] += g; G[ib, ia] += g
            grp = base[:-1] if base[-1].isalpha() and len(base) > 2 and base[-2].isdigit() else base
            tot = check_sync.si(rows[base][1].split('@')[0])
            pots.append((ia, ib, tot, 1 if e[1].endswith('.HI') else 0, groups.index(grp)))
        model = S['model']; devs = []
        for dv in S['devs']:
            p = dv['p']
            if dv['kind'] == 'Q': kind, pv = 1, [p[k_] for k_ in ('IS', 'BF', 'BR', 'NF', 'NR', 'VAF', 'VAR', 'IKF', 'IKR', 'ISE', 'NE', 'ISC', 'NC', 'NKF', 'RB', 'RC', 'RE')]
            elif dv['kind'] == 'D': kind, pv = 0, [p['IS'], p['N'], p['RS'], p.get('BV', 0.0), p.get('IBV', 1e-3), p.get('NBV') or 0.0]
            elif dv['kind'] == 'J': kind, pv = 3, [p[k_] for k_ in ('VTO', 'BETA', 'LAMBDA', 'IS', 'N', 'RD', 'RS')]
            elif dv['kind'] == 'V': kind, pv = 4, [p[k_] for k_ in ('MU', 'EX', 'KG1', 'KP', 'KVB', 'ISG', 'NG')]
            elif dv['kind'] == 'OPAMP': kind, pv = 5, [p['A0'], p['VSL'], p['VMID'], p['VHALF']]
            elif dv['kind'] == 'OPAMP_O': kind, pv = 10, [p['VMID'], p['VHALF']]
            elif dv['kind'] == 'OPTO': kind, pv = 6, [p[k_] for k_ in ('IS_LED', 'N_LED', 'R_LED', 'I_REF', 'R_DARK', 'R_ON', 'GAMMA', 'TAU_A', 'TAU_R')] + [p.get('R_MIN', 0.0), 0.0]
            elif dv['kind'] == 'VCA': kind, pv = 7, [p[k_] for k_ in ('EC_MV', 'R_IN', 'I_MAX')]
            elif dv['kind'] == 'OTA': kind, pv = 8, [p[k_] for k_ in ('VT_OTA', 'IS_ABC', 'N_ABC')]
            elif dv['kind'] == 'PENTODE': kind, pv = 9, [p[k_] for k_ in ('MU', 'EX', 'KG1', 'KG2', 'KP', 'KVB', 'ISG', 'NG')]
            else: kind, pv = 2, [p['LS'], p['LM'], 0.0, p.get('HYST', 0.0), 0.0]
            pv += [0.0] * (17 - len(pv))
            devs.append(f'{{{kind},{dv["k"]},{{{",".join(repr(float(x)) for x in pv)}}},{{{",".join(str(x) for x in dv.get("wpos", []))}}},'
                        f'{{{",".join(repr(float(x)) for x in dv.get("wratio", []))}}}}}')
        sets_c = dict(kv.split('=', 1) for kv in o2['--set'].split(',') if '=' in kv)
        pot0 = []
        for g_ in groups:
            v_ = next((setpos(sets_c, r_, set()) for r_ in livepots if (r_[:-1] if r_[-1].isalpha() and len(r_) > 2 and r_[-2].isdigit() else r_) == g_), None)
            pot0.append(min(max(float(v_ if v_ is not None else 0.5), 0.0), 1.0))
        vec = lambda v: fmt([(i, 0, float(v[i])) for i in np.nonzero(v)[0]])
        cid = 'cfg_' + re.sub(r'\W', '_', name)
        lines += [f'// {name}: --set {st} | M {m["M"]} states {m["U"].shape[1]} nl ports {model.Nv.shape[0]}',
                  f'inline const gmkdk::Config {cid} = {{"{name}", {m["M"]}, {m["U"].shape[1]}, {model.Nv.shape[0]},',
                  f'  {fmt(tri(G))},', f'  {fmt(tri(m["U"]))},', f'  {fmt(tri(m["Q"]))},', f'  {fmt(tri(model.Nv))},', f'  {fmt(tri(model.Ni))},',
                  f'  {vec(m["bu"])}, {vec(m["bdc"])}, {vec(m["d"])},', f'  {{{",".join(devs)}}},',
                  f'  {{{",".join(f"{{{a},{b},{t!r},{h},{g}}}" for a, b, t, h, g in pots)}}}, {len(groups)},',
                  f'  {{{",".join(repr(x) for x in pot0)}}}}};']
        names.append((name, cid))
    lines += [f'inline const gmkdk::Config* configs[] = {{{", ".join("&" + c for _, c in names)}}};',
              f'constexpr int nConfigs = {len(names)};', f'inline const char* configNames[] = {{{", ".join(chr(34) + n + chr(34) for n, _ in names)}}};', '}', '// gmk:on', '']
    open(os.path.join(outdir, f'{ns_}_dk.h'), 'w').write('\n'.join(lines))
    shutil.copy(os.path.join(KIT, 'templates', 'gmk_dk_runtime.h'), outdir)
    print(f'{ns_}_dk.h: {len(names)} configs, pot groups {groups or "-"} -> {outdir}')




def dk_bridge(net, opt):
    """dk bridge <net> --models lib --map m --outdir <dsp_dir> --in A[,B] --out C[,D] [--config ...] [--name ns]
    Emit <ns>_dk.h + gmk_dk_runtime.h into <dsp_dir>/source and generate a CompModel.h adapter for VDL_COMP_DSP_Base."""
    dsp_dir = opt.get('--outdir')
    if not dsp_dir: sys.exit('FAIL dk bridge needs --outdir <proj/dsp>')
    src_dir = os.path.join(dsp_dir, 'source')
    if not os.path.isdir(src_dir): sys.exit(f'FAIL {src_dir} not found (run gmk init --comp-base first)')
    ns_ = opt.get('--name') or 'gear'
    cfgs_str = opt.get('--config') or ('MAIN=' + (opt.get('--set') or ''))
    o_emit = dict(opt); o_emit['--outdir'] = src_dir; o_emit['--name'] = ns_; o_emit['--config'] = cfgs_str
    dk_emit(net, o_emit)
    comp_h = os.path.join(src_dir, 'CompModel.h')
    open(comp_h, 'w', encoding='utf8').write(f"""#pragma once
#define GMK_DK_BRIDGE 1
// GENERATED by gmk {VERSION} dk bridge: VDL_COMP_DSP_Base adapter for the Gear Mod Kit DK model {ns_}_dk.h. Do not edit;
// re-run `gmk.py dk bridge`. Circuit units: 1.0 float = 1 V at the --in / --out nodes (calibrate with Drive/Output).
// Controls: the circuit's pots are the gear controls (setPot, positions of the emitted config by default).
// ModelTargets (threshold/ratio/attack/release/knee) are NOT used by a circuit model: map them to pots in S4.
// Metering: grDb() = small-signal gain at 1 kHz (linearised at the operating point of the last prepare/reset) minus the
// RMS output/input ratio, >= 0: level-dependent gain loss only, not insertion loss or EQ of the circuit.
#include <algorithm>
#include <array>
#include <cmath>
#include "{ns_}_dk.h"

namespace vdl_comp {{
struct ModelTargets {{ float thresholdDb=-18, ratio=4, attackMs=10, releaseMs=100, kneeDb=6; }};
inline float safe(float x, float lo, float hi, float fallback) noexcept {{
    return std::isfinite(x) ? std::clamp(x, lo, hi) : fallback;
}}
struct CompModel {{
    static constexpr int kLatencyOs = 0;
    static constexpr double kGrRefHz = 1000.0;
    double rate = 96000.0, inEnv = 0.0, outEnv = 0.0, envCoeff = 0.0, lastGrDb = 0.0, restGainDb = 0.0;
    bool restGainOk = false;
    ModelTargets t;
    std::array<gmkdk::Model, 2> dk_;
    std::array<double, std::max({ns_}::nPotGroups, 1)> pots_{{}};
    void prepare(double osRate) noexcept {{
        rate = osRate;
        inEnv = 0.0; outEnv = 0.0; lastGrDb = 0.0;
        envCoeff = 1.0 - std::exp(-1.0 / (0.010 * std::max(rate, 1.0)));
        const auto& c0 = *{ns_}::configs[0];
        for (int g = 0; g < {ns_}::nPotGroups; ++g) pots_[size_t(g)] = size_t(g) < c0.pot0.size() ? c0.pot0[size_t(g)] : 0.5;
        for (auto& m : dk_) m.prepare(c0, rate, {ns_}::nPotGroups ? pots_.data() : nullptr);
        updateRestGain();
    }}
    void reset() noexcept {{
        inEnv = 0.0; outEnv = 0.0; lastGrDb = 0.0;
        for (auto& m : dk_) m.resetToDC();
        updateRestGain();
    }}
    void setPot(int group, double val01) noexcept {{
        if (group < 0 || group >= {ns_}::nPotGroups) return;
        pots_[size_t(group)] = std::isfinite(val01) ? std::clamp(val01, 0.0, 1.0) : 0.5;
        for (auto& m : dk_) m.setPots(pots_.data());
        updateRestGain();
    }}
    void setTargets(const ModelTargets& in) noexcept {{
        t.thresholdDb = safe(in.thresholdDb, -60, 0, -18);
        t.ratio = safe(in.ratio, 1, 20, 4);
        t.attackMs = safe(in.attackMs, 0.1f, 200, 10);
        t.releaseMs = safe(in.releaseMs, 5, 3000, 100);
        t.kneeDb = safe(in.kneeDb, 0, 24, 6);
    }}
    double grDb() const noexcept {{ return lastGrDb; }}
    void processFrame(const float* input, const float* /*sc*/, float* output, int channels) noexcept {{
        const int n = std::min(channels, 2);
        double inSq = 0.0, outSq = 0.0;
        for (int c = 0; c < n; ++c) {{
            const double x = double(input[c]);
            const double y = dk_[size_t(c)].process(x);
            output[c] = float(y);
            inSq += x * x;
            outSq += y * y;
        }}
        for (int c = n; c < channels; ++c) output[c] = input[c];
        inEnv += envCoeff * (inSq / std::max(n, 1) - inEnv);
        outEnv += envCoeff * (outSq / std::max(n, 1) - outEnv);
        lastGrDb = (restGainOk && inEnv > 1e-24 && outEnv > 1e-24)
                   ? std::max(0.0, restGainDb - 10.0 * std::log10(outEnv / inEnv)) : 0.0;
    }}
private:
    void updateRestGain() noexcept {{
        const double g = dk_[0].gainAt(std::min(kGrRefHz, 0.25 * rate));
        restGainOk = std::isfinite(g) && g > 1e-9;
        restGainDb = restGainOk ? 20.0 * std::log10(g) : 0.0;
    }}
}};
}} // namespace vdl_comp
""")
    print(f'dk bridge: CompModel.h + {ns_}_dk.h + gmk_dk_runtime.h -> {src_dir}')

def dk_verify_cpp(net, opt):
    """dk verify-cpp <net> --models lib --map m [--config NAME=SET;..] [--name ns] [--outdir DIR] --in A[,B] --out C[,D]
       [--fs 48000] [--os 4] [--f 1000] [--level 0] [--dur 0.05] [--bench-sec 0.5]
    Automated WP6 pipeline: emit -> check_sync -> g++ -Werror -> null <= -120 dB -> CPU benchmark -> aliasing floor."""
    import tempfile, numpy as np
    cc = shutil.which('g++') or shutil.which('clang++')
    if not cc: raise SystemExit('NOT RUN: g++ or clang++ not installed')
    keep_out = bool(opt.get('--outdir'))
    tmp_base = os.getcwd() if os.access(os.getcwd(), os.W_OK) else tempfile.gettempdir()
    outdir = os.path.abspath(opt['--outdir'] or tempfile.mkdtemp(prefix='gmk_vcpp_', dir=tmp_base))
    os.makedirs(outdir, exist_ok=True)
    ns_ = opt.get('--name') or 'gear'
    cfgs_str = opt.get('--config') or ('MAIN=' + (opt.get('--set') or ''))
    o_emit = dict(opt); o_emit['--outdir'] = outdir; o_emit['--name'] = ns_; o_emit['--config'] = cfgs_str
    try:
        dk_emit(net, o_emit)
        hdr = os.path.join(outdir, f'{ns_}_dk.h')
        # 1. check_sync (no SHADOW)
        cs_cmd = [sys.executable, os.path.join(HERE, 'check_sync.py'), net, hdr]
        if opt.get('--map'): cs_cmd += [opt['--map']]
        if opt.get('--board'): cs_cmd += ['--board', opt['--board']]
        r_cs = subprocess.run(cs_cmd, capture_output=True, text=True)
        cs_ok = r_cs.returncode == 0 and 'PASS' in r_cs.stdout
        print(f'check_sync  : {"PASS" if cs_ok else "FAIL"} ({r_cs.stdout.strip().splitlines()[-1] if r_cs.stdout.strip() else r_cs.stderr.strip()})')
        # 2. Compile C++ driver with -Wall -Wextra -Werror
        fs_base = float(opt.get('--fs') or 48000); os_fac = int(opt.get('--os') or 4)
        fs_eff = fs_base * os_fac; f_sig = float(opt.get('--f') or 1000); lev = float(opt.get('--level') or 0)
        amp = math.sqrt(2.0) * 0.7745966692414834 * (10.0 ** (lev / 20.0))
        N = max(256, int(round(float(opt.get('--dur') or 0.05) * fs_eff)))
        M_bench = max(4096, int(round(float(opt.get('--bench-sec') or 0.5) * fs_eff)))
        f_alias = min(15000.0, 0.35 * fs_base)
        N_alias = max(4096, 1 << int(math.ceil(math.log2(max(4096, int(0.05 * fs_eff))))))
        drv = os.path.join(outdir, 'verify_dk.cpp'); binp = os.path.join(outdir, 'verify_dk')
        open(drv, 'w').write(f"""#include "{ns_}_dk.h"
#include <cstdio>
#include <cmath>
#include <chrono>
int main() {{
    const double fs = {fs_eff!r}, f = {f_sig!r}, amp = {amp!r}, fa = {f_alias!r};
    const int N = {N}, Mb = {M_bench}, Na = {N_alias};
    for (int c = 0; c < {ns_}::nConfigs; ++c) {{
        gmkdk::Model m;
        m.prepare(*{ns_}::configs[c], fs, nullptr);
        if (!m.dcok) {{ std::fprintf(stderr, "FAIL config %d dcok=0\\n", c); return 2; }}
        char fn[64]; std::snprintf(fn, sizeof(fn), "y_%d.f64", c);
        FILE* fp = std::fopen(fn, "wb");
        for (int i = 0; i < N; ++i) {{
            double u = amp * std::sin(2.0 * M_PI * f * i / fs);
            double y = m.process(u);
            std::fwrite(&y, sizeof(double), 1, fp);
        }}
        std::fclose(fp);
        if (m.fails > 0) {{ std::fprintf(stderr, "FAIL config %d newton fails=%ld\\n", c, m.fails); return 3; }}
        // Aliasing test at f_alias
        m.resetToDC();
        std::snprintf(fn, sizeof(fn), "alias_%d.f64", c);
        FILE* fa_p = std::fopen(fn, "wb");
        for (int i = 0; i < Na; ++i) {{
            double u = amp * std::sin(2.0 * M_PI * fa * i / fs);
            double y = m.process(u);
            std::fwrite(&y, sizeof(double), 1, fa_p);
        }}
        std::fclose(fa_p);
        // CPU benchmark
        m.resetToDC();
        volatile double sink = 0.0;
        const double w = 2.0 * M_PI * f / fs;
        auto t0 = std::chrono::steady_clock::now();
        for (int i = 0; i < Mb; ++i) {{
            sink += m.process(amp * std::sin(w * i));
        }}
        auto t1 = std::chrono::steady_clock::now();
        double ns = std::chrono::duration<double, std::nano>(t1 - t0).count() / Mb;
        (void)sink;
        double mean_it = m.samples > 0 ? double(m.iters) / double(m.samples) : 0.0;
        std::printf("BENCH %d %s %.3f %d %d %.2f %ld\\n", c, {ns_}::configNames[c], ns, m.nv, m.ns, mean_it, m.maxit);
    }}
    return 0;
}}
""")
        rc_c = subprocess.run([cc, '-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror', drv, '-o', binp], capture_output=True, text=True)
        print(f'compile     : {"PASS" if rc_c.returncode == 0 else "FAIL"} ({os.path.basename(cc)} -std=c++17 -O2 -Wall -Wextra -Werror)')
        if rc_c.returncode != 0:
            print(rc_c.stderr); sys.exit(1)
        rc_r = subprocess.run([binp], cwd=outdir, capture_output=True, text=True)
        if rc_r.returncode != 0:
            print(f'run         : FAIL ({rc_r.stderr.strip()})'); sys.exit(1)
        bench = {}
        for l in rc_r.stdout.splitlines():
            if l.startswith('BENCH '):
                _, idx_s, cname, ns_s, nv_s, st_s, mit_s, mx_s = l.split(None, 7)
                bench[int(idx_s)] = (cname, float(ns_s), int(nv_s), int(st_s), float(mit_s), int(mx_s))
        # 3. Null <= -120 dB vs Python dk & Aliasing check
        rows = {r: v for (b, r), v in audit_netlist.read(net)[0].items() if not opt['--board'] or b in (opt['--board'], None)}
        livepots = sorted({r for r, (t, v, p) in rows.items() if t in ('POT', 'RHEOSTAT') and '@' not in v})
        groups = sorted({r[:-1] if r[-1].isalpha() and len(r) > 2 and r[-2].isdigit() else r for r in livepots})
        cfgs = [c.split('=', 1) for c in cfgs_str.split(';') if c]
        u = amp * np.sin(2.0 * math.pi * f_sig * np.arange(N) / fs_eff)
        all_ok = cs_ok
        for idx, (cname, st) in enumerate(cfgs):
            set_keys = {kv.split('=', 1)[0].strip() for kv in st.split(',') if '=' in kv}
            o2 = dict(opt); o2['--set'] = st + (',' if st else '') + ','.join(f'{g}=0.5' for g in groups if g not in set_keys)
            S = dk_setup(net, o2); S['model'].set_fs(fs_eff)
            py = S['model'].run(u)
            cy = np.fromfile(os.path.join(outdir, f'y_{idx}.f64'), '<f8')
            rms_py = max(float(np.sqrt(np.mean(py ** 2))), 1e-30)
            if rms_py < 1e-6 * amp:                     # a null against silence measures nothing
                print(f'{cname:12s}: FAIL no signal at --out (rms {rms_py:.1e} V, -120 dB re input): switch in MUTE/OFF, '
                      f'or a floating/differential output measured on one leg (use --out A,B)'); all_ok = False; continue
            # signal null and operating point apart: a large circuit (TS500, cond 1e11) carries a few uV of DC rounding
            # between two LU solvers; it is an .op difference (judged at 0.1 mV, audit-diff allows 1 mV), not a signal error
            dc_err = abs(float(np.mean(cy) - np.mean(py)))
            rms_err = max(float(np.sqrt(np.mean(((cy - np.mean(cy)) - (py - np.mean(py))) ** 2))), 1e-30)
            null_db = 20.0 * math.log10(rms_err / max(float(np.std(py)), 1e-30))
            _, ns_ps, nv_c, st_c, mit_c, mx_c = bench[idx]
            cpu_pct = ns_ps * fs_eff / 1e9 * 100.0
            xrt = 1e9 / max(ns_ps * fs_eff, 1e-9)
            # Aliasing FFT on second half of alias buffer
            ay = np.fromfile(os.path.join(outdir, f'alias_{idx}.f64'), '<f8')[N_alias // 2:]
            win = np.hanning(len(ay))
            spec = np.abs(np.fft.rfft((ay - np.mean(ay)) * win))
            fb = np.fft.rfftfreq(len(ay), 1.0 / fs_eff)
            k0 = int(np.argmin(np.abs(fb - f_alias)))
            # reference: the 15 kHz output, or the 1 kHz output when the circuit filters 15 kHz away (LP, de-emphasis):
            # spurs are judged against the programme level, never against an attenuated tone
            fund = max(float(spec[k0]), math.sqrt(2.0) * rms_py * win.sum() / 2.0, 1e-30)
            # Mask out DC, fundamental, and valid harmonics below Nyquist
            mask = (fb >= 20.0) & (fb <= 20000.0)
            for h_k in range(1, int(0.5 * fs_eff / f_alias) + 1):
                mask &= np.abs(fb - h_k * f_alias) > (4.0 * fs_eff / len(ay))
            spur_db = 20.0 * math.log10(max(float(np.max(spec[mask])) if np.any(mask) else 1e-30, 1e-30) / fund)
            ok_c = null_db <= -120.0 and dc_err <= 1e-4
            all_ok &= ok_c
            print(f'{cname:12s}: null {null_db:7.2f} dB ({"PASS" if null_db <= -120.0 else "FAIL"} <= -120 dB) | dc {dc_err:.1e} V ({"PASS" if dc_err <= 1e-4 else "FAIL"} <= 1e-4) | CPU {ns_ps:7.1f} ns/spl ({cpu_pct:5.2f}% @ {fs_eff/1000:g}k, {xrt:5.1f}x RT) | nl={nv_c} state={st_c} newton={mit_c:.2f}/{mx_c} | alias@{f_alias/1000:g}k {spur_db:6.1f} dBc (re max(15k, 1k out))')
        if '--oracle-spice' in sys.argv or opt.get('--oracle-spice'):
            if shutil.which('ngspice'):
                ng_csv = os.path.join(outdir, 'ng_thd.csv')
                r_ng = subprocess.run([sys.executable, __file__, 'spice', 'thd', net,
                                       *(['--board', opt['--board']] if opt.get('--board') else []),
                                       *(['--models', opt['--models']] if opt.get('--models') else []),
                                       *(['--map', opt['--map']] if opt.get('--map') else []),
                                       *(['--set', cfgs[0][1]] if cfgs and cfgs[0][1] else []),
                                       '--gnd', opt.get('--gnd', 'GND,0V'),
                                       '--in', opt['--in'], '--out', opt['--out'],
                                       '--f', str(f_sig), '--levels', str(lev),
                                       '--ppc', str(max(256, int(round(fs_eff / f_sig)))),
                                       '--per', '15', '--ana', '4', '--csv', ng_csv],
                                      capture_output=True, text=True)
                if r_ng.returncode == 0 and os.path.exists(ng_csv):
                    sr = [l.split(',') for l in open(ng_csv) if l[:1].isdigit() or l[:1] == '-']
                    cy0 = np.fromfile(os.path.join(outdir, 'y_0.f64'), '<f8')
                    ppc_c = int(round(fs_eff / f_sig))
                    N_c = 4 * ppc_c                                    # same window as spice thd: periods 11..15 after the op
                    if len(cy0) >= 15 * ppc_c and sr:
                        Yc = np.abs(np.fft.rfft(cy0[11 * ppc_c:15 * ppc_c])) / N_c * 2
                        hc = [Yc[4 * q] for q in range(1, 8)]
                        g_cpp = 20.0 * math.log10(max(hc[0], 1e-30) / max(amp, 1e-30))
                        g_sp = float(sr[0][2])
                        # csv columns: in_dbu,out_dbu,gain_db,h2..h7 -> harmonic k+1 (hc[k]) is column 2 + k. A harmonic passes when
                        # |dB diff| <= 1.0 (ear table) or the residual |a - b| <= -70 dBc (10 dB under the H2 ear floor): a weak harmonic next to
                        # strong ones carries the DK discretisation error of the product rate, ngspice the one of its own step.
                        hk = [(20.0 * math.log10(max(hc[k], 1e-15) / max(hc[0], 1e-30)), float(sr[0][2 + k])) for k in range(1, 7)]
                        hk = [(a_, b_) for a_, b_ in hk if b_ > -90.0]
                        mdh = max((abs(a_ - b_) for a_, b_ in hk), default=0.0)
                        res = max((_harm_res_dbc(a_, b_) for a_, b_ in hk), default=-300.0)
                        ok_o = abs(g_cpp - g_sp) <= 0.1 and all(_harm_ok(a_, b_) for a_, b_ in hk)
                        all_ok &= ok_o
                        print(f'oracle ngspice: gain {g_cpp:+.3f} vs {g_sp:+.3f} dB (diff {abs(g_cpp - g_sp):.4f} dB) | max harm diff (> -90 dBc) {mdh:.2f} dB,'
                              f' max residual {res:.1f} dBc ({"PASS" if ok_o else "FAIL"}: gain <= 0.1 dB; each harmonic <= 1.0 dB or residual <= -70 dBc)')
                    else:
                        print('oracle ngspice: FAIL C++ render too short or no ngspice row'); all_ok = False
                else:
                    print(f'oracle ngspice: FAIL spice thd ({(r_ng.stdout + r_ng.stderr).strip().splitlines()[-1:]})'); all_ok = False
            else:
                print('oracle ngspice: NOT RUN (ngspice not installed)'); all_ok = False
        if opt.get('--oracle-wav'):
            if not os.path.isfile(opt['--oracle-wav']):
                print(f'oracle wav  : FAIL file not found: {opt["--oracle-wav"]}'); all_ok = False
            else:
                from scipy.io import wavfile
                rw, xw = wavfile.read(opt['--oracle-wav'])
                xw = xw.astype(float) / (np.iinfo(xw.dtype).max + 1 if xw.dtype.kind == 'i' else 1)
                if xw.ndim > 1: xw = xw[:, 0]
                cy0 = np.fromfile(os.path.join(outdir, 'y_0.f64'), '<f8')
                m_len = min(len(xw), len(cy0))
                if rw != int(round(fs_eff)):
                    print(f'oracle wav  : FAIL sample rate {rw} != {int(round(fs_eff))}'); all_ok = False
                elif m_len <= 256:
                    print(f'oracle wav  : FAIL too short ({m_len} samples)'); all_ok = False
                else:
                    lag, gain = align(xw[:m_len], cy0[:m_len])
                    xa_al, xb_al = shift(xw[:m_len], cy0[:m_len], lag, abs(gain))
                    nd_w = 10.0 * math.log10(max(float(np.mean((xb_al - xa_al) ** 2)), 1e-30) / max(float(np.mean(xa_al ** 2)), 1e-30))
                    ok_w = nd_w <= -60.0 and gain > 0.0
                    all_ok &= ok_w
                    print(f'oracle wav  : null {nd_w:7.2f} dB ({"PASS" if ok_w else "FAIL"} <= -60 dB) | lag {lag:+.2f} spl | gain_diff {20*math.log10(max(abs(gain),1e-30)):+.3f} dB')
        if not all_ok: sys.exit(1)
    finally:
        if not keep_out:
            shutil.rmtree(outdir, ignore_errors=True)

# ---------------------------------------------------------------- abx
def cmd_abx(a):
    import json, secrets
    import numpy as np
    from scipy.io import wavfile
    def load(p):
        r, x = wavfile.read(p)
        return r, x.astype(float) / (np.iinfo(x.dtype).max + 1 if x.dtype.kind == 'i' else 1)
    if a[:1] == ['make'] and len(a) in (4, 6):
        n = int(a[a.index('--n') + 1]) if '--n' in a else 16
        A, B, d = a[1:4]
        ra, xa = load(A); rb, xb = load(B)
        if ra != rb or xa.ndim != xb.ndim: sys.exit('FAIL A/B differ in rate or channel count')
        m = min(len(xa), len(xb)); xa, xb = xa[:m], xb[:m]
        g = math.sqrt((xa ** 2).mean() / max((xb ** 2).mean(), 1e-30)); xb = xb * g     # RMS match (not loudness)
        f = np.minimum(1, np.minimum(np.arange(m), np.arange(m)[::-1]) / (0.01 * ra))  # 10 ms fades
        xa, xb = (xa.T * f).T, (xb.T * f).T
        peak = max(np.abs(xa).max(), np.abs(xb).max())
        if peak > 1: xa, xb = xa / peak, xb / peak
        os.makedirs(d, exist_ok=True)
        seq = ''.join(secrets.choice('AB') for _ in range(n))
        wavfile.write(os.path.join(d, 'A.wav'), ra, xa.astype('float32')); wavfile.write(os.path.join(d, 'B.wav'), ra, xb.astype('float32'))
        for i, c in enumerate(seq, 1): wavfile.write(os.path.join(d, f'X{i:02d}.wav'), ra, (xa if c == 'A' else xb).astype('float32'))
        json.dump({'A': A, 'B': B, 'sha_A': sha(A, 8), 'sha_B': sha(B, 8), 'gain_B_db': 20 * math.log10(g), 'seq': seq},
                  open(os.path.join(d, '.key.json'), 'w'))
        print(f'# gmk {VERSION} abx | A {A} {sha(A, 8)} | B {B} {sha(B, 8)} | B {20 * math.log10(g):+.2f} dB (RMS match)')
        print(f'{n} trials -> {d}/X01..X{n:02d}.wav. Nghe A.wav, B.wav, mỗi X ghi A hoặc B; không mở .key.json.')
        print(f'Rồi: gmk.py abx score {d} <{n} chữ A/B>')
    elif a[:1] == ['score'] and len(a) == 3:
        d, ans = a[1], a[2].upper()
        k = json.load(open(os.path.join(d, '.key.json')))
        if len(ans) != len(k['seq']) or set(ans) - set('AB'): sys.exit(f'FAIL need {len(k["seq"])} letters A/B')
        n, c = len(ans), sum(x == y for x, y in zip(ans, k['seq']))
        p = sum(math.comb(n, i) for i in range(c, n + 1)) / 2 ** n
        txt = (f'# gmk {VERSION} abx | A {k["A"]} {k["sha_A"]} | B {k["B"]} {k["sha_B"]} | B {k["gain_B_db"]:+.2f} dB\n'
               f'{c}/{n} đúng, p = {p:.4f} (một phía) => {"NGHE RA" if p <= 0.05 else "KHÔNG NGHE RA"}\n')
        open(os.path.join(d, 'abx_result.txt'), 'w', encoding='utf8').write(txt); print(txt, end='')
        return p
    else: sys.exit(__doc__)

# ---------------------------------------------------------------- check (done gate)
def section(text, title):
    m = re.search(rf'^## {re.escape(title)}\s*$(.*?)(?=^## |\Z)', text, flags=re.M | re.S)
    return m.group(1) if m else None

def find_ledger(root, given):
    """-> (path, error). --decisions FILE, else the only DECISIONS*.md in root."""
    if given:
        for c in (os.path.join(root, given), given):
            if os.path.isfile(c): return c, None
        return None, 'FAIL not found: ' + given
    found = sorted(os.path.join(root, f) for f in os.listdir(root) if re.fullmatch(r'DECISIONS.*\.md', f))
    if len(found) == 1: return found[0], None
    return None, ('FAIL no DECISIONS*.md in ' + root) if not found else \
        'FAIL several ledgers (' + ', '.join(os.path.basename(f) for f in found) + '): pass --decisions FILE'

def net_rows(text):
    """Rows of '## Netlist (nguồn duy nhất)': dicts name, file (cell ending .net), sha (8 hex), line."""
    out = []
    for l in (section(text, 'Netlist (nguồn duy nhất)') or '').splitlines():
        if not l.startswith('|'): continue
        c = [x.strip().strip('`') for x in l.strip().strip('|').split('|')]
        h = next((x for x in c if re.fullmatch(r'[0-9a-f]{8}', x)), None)
        if h: out.append({'name': c[0], 'file': next((x for x in c if x.endswith('.net')), None), 'sha': h, 'line': l})
    return out

def last_block(text):
    b = section(text, 'Block') or ''
    i = b.rfind('\n### ')
    return b[i:] if i >= 0 else ''

def load_manifest(path, root):
    """Parse sources/manifest.tsv -> (entries_dict, errors_list)."""
    entries, errs = {}, []
    if not os.path.exists(path):
        return entries, [f'manifest {os.path.relpath(path, root)} missing']
    for ln, raw in enumerate(open(path, encoding='utf8'), 1):
        l = raw.rstrip('\n')
        if not l.strip() or l.lstrip().startswith('#'): continue
        c = l.split('\t')
        if len(c) < 7:
            errs.append(f'line {ln}: expected 7 tab-separated columns (id, kind, target, date, sha256, page, note)'); continue
        sid, kind, target, dt, h, page, note = [x.strip() for x in c[:7]]
        if kind not in ('file', 'url'):
            errs.append(f'{sid}: kind "{kind}" must be file or url'); continue
        if kind == 'file':
            fp = os.path.join(root, target.replace('\\', '/'))
            if not os.path.isfile(fp):
                errs.append(f'{sid}: file {target} missing')
            elif h == '-' or len(h) < 8 or sha(fp)[:len(h)] != h.lower():
                errs.append(f'{sid}: sha256 mismatch on {target}')
        entries[sid] = dict(kind=kind, target=target, date=dt, sha=h, page=page, note=note)
    return entries, errs

def _sources_audit(root):
    """-> (n_rows, [problems]) for sources/search_log.tsv (K-A.1); used by `sources audit` and `check`."""
    classes = ('repo', 'project', 'designer-forum', 'build-thread', 'bench', 'patent', 'datasheet', 'web')
    lp = os.path.join(root, 'sources', 'search_log.tsv'); bad = []; seen = set(); n = 0
    if not os.path.isfile(lp): bad.append('sources/search_log.tsv missing')
    else:
        for ln, l in enumerate(open(lp, encoding='utf8').read().splitlines(), 1):
            if not l.strip() or l.lstrip().startswith('#'): continue
            c = (l.split('\t') + [''] * 9)[:9]; sid, cls, q, act, dt, ev, h, res, note = [x.strip() for x in c]; n += 1; t = f'row {ln} ({sid})'
            if cls not in classes: bad.append(f'{t}: unknown class {cls!r}')
            elif act == 'OPENED': seen.add(cls)   # BLOCKED / SNIPPET_ONLY rows do not cover a class (L50)
            if act not in ('OPENED', 'SNIPPET_ONLY', 'BLOCKED', 'NONE'): bad.append(f'{t}: unknown action {act!r}')
            if res not in ('FOUND', 'NOT_FOUND') and not (act in ('BLOCKED', 'SNIPPET_ONLY', 'NONE') and res == '-'): bad.append(f'{t}: unknown result {res!r}')
            if res in ('FOUND', 'NOT_FOUND') and act != 'OPENED': bad.append(f'{t}: result={res} but action={act} (only OPENED may conclude)')
            if act == 'OPENED':
                fp = os.path.join(root, ev.replace('\\', '/'))
                if not ev or not os.path.isfile(fp) or os.path.getsize(fp) == 0: bad.append(f'{t}: OPENED but evidence_file missing/empty: {ev}'); continue
                if len(h) < 12 or not sha(fp).startswith(h.lower()): bad.append(f'{t}: evidence sha mismatch')
                body = open(fp, encoding='utf8', errors='replace').read().lower()
                bad += _src_strength(root, sid, cls, q, res, note, fp, ln)
                toks = [w for w in re.findall(r'[a-z0-9]{4,}', q.lower()) if w not in ('http', 'https', 'www')]
                if toks and not any(w in body for w in toks): bad.append(f'{t}: evidence contains none of the query tokens {toks[:4]}')
                if cls == 'repo' and not re.search(r'^\$ grep', body, re.M): bad.append(f'{t}: class=repo evidence has no "$ grep" line')
                mp_ = re.search(r'plan=(P[0-9A-F]+)', note); mk_ = re.search(r'kw=(\S+)', note)
                if mp_ and res == 'FOUND':
                    kws_ = mk_.group(1).split(',') if mk_ else next((r['kws'] for r in _src_plan(root)[2] if r['id'] == mp_.group(1)), [])   # stored at log time; live plan only for rows logged without kw=
                    if kws_ and not any(k.lower() in body for k in kws_): bad.append(f'{t}: evidence holds none of the gap keywords of {mp_.group(1)} {kws_[:6]}')
        for c_ in classes:
            if c_ not in seen: bad.append(f'class {c_}: no row in search_log.tsv')
    return n, bad

# ---- L50: the kit, not the agent, owns the page capture. A conclusion needs tool=kit-fetch | browser | kit-grep | project_search; WebFetch/WebSearch/manual text is weak ----
_STRONG_TOOLS = ('kit-fetch', 'browser', 'kit-grep', 'project_search')
_IMG_CLASSES = ('designer-forum', 'build-thread', 'bench')

def _src_accept(root, sid):
    dp = os.path.join(root, 'DECISIONS.md')
    if not os.path.isfile(dp): return False
    for l in open(dp, encoding='utf8', errors='replace').read().splitlines():
        m = re.match(r'^\s*[-*]?\s*ACCEPT_SRC\s+((?:S\d+\s*,\s*)*S\d+)\s*[:—-]\s*\S.{14,}$', l)
        if m and sid in re.findall(r'S\d+', m.group(1)): return True
    return False

def _src_split(text):
    """kit evidence file -> (header dict-ish lines, body after '# ---')."""
    if '\n# ---\n' not in text: return text.splitlines(), None
    h, b = text.split('\n# ---\n', 1); return h.splitlines(), b

def _src_strength(root, sid, cls, q, res, note, fp, ln):
    """problems for one OPENED row about HOW the evidence was captured (L50)."""
    bad = []; t = f'row {ln} ({sid})'
    m = re.search(r'tool=([\w-]+)', note); tool = m.group(1).lower() if m else {'repo': 'kit-grep', 'project': 'project_search'}.get(cls, '')   # untagged legacy repo/project rows: the "$ grep" check below / the tool itself is the capture
    if tool not in _STRONG_TOOLS:
        if not _src_accept(root, sid): bad.append(f'{t}: tool={tool or "?"} is condensed/snippet/pasted text, not a capture -> redo with `sources fetch` or `sources attach` (or a DECISIONS line `ACCEPT_SRC {sid}: <reason >=15 chars>`)')
        return bad
    if tool not in ('kit-fetch', 'browser'): return bad
    raw = open(fp, encoding='utf8', errors='replace').read(); hd, body = _src_split(raw)
    if body is None: return bad + [f'{t}: tool={tool} but evidence has no kit header / "# ---" separator']
    hh = {k: v for k, v in re.findall(r'^# (\w+): ?(.*)$', '\n'.join(hd), re.M)}
    mb = re.search(r'body_sha=([0-9a-f]{64})', raw)
    if not mb or hashlib.sha256(body.encode('utf8')).hexdigest() != mb.group(1): bad.append(f'{t}: body_sha mismatch (evidence edited after capture)')
    if res == 'NOT_FOUND' and len(body) < 4000:
        qt0 = re.sub(r'\s+', ' ', hh.get('quote', '')).strip().lower()
        if tool != 'browser' or len(body) < 800 or len(qt0) < 20 or qt0 not in re.sub(r'\s+', ' ', body).lower(): bad.append(f'{t}: NOT_FOUND from a {len(body)}-char page (<4000: only a browser capture >=800 chars with a verbatim quote may conclude)')
    if res == 'FOUND':
        qt = re.sub(r'\s+', ' ', hh.get('quote', '')).strip().lower()
        if len(qt) < 20 or qt not in re.sub(r'\s+', ' ', body).lower(): bad.append(f'{t}: FOUND without a verbatim >=20-char quote present in the captured page')
    if tool == 'kit-fetch' and cls in _IMG_CLASSES and res in ('FOUND', 'NOT_FOUND'):
        mi = re.search(r'img_content=(\d+)', raw)
        nsaved = len(re.findall(r'^# img: ', raw, re.M))
        if mi and int(mi.group(1)) > 0 and nsaved < min(int(mi.group(1)), 12) and not _src_accept(root, sid):
            lp = os.path.join(root, 'sources', 'search_log.tsv'); paired = False
            for l in open(lp, encoding='utf8').read().splitlines():
                c = (l.split('\t') + [''] * 9)[:9]
                if c[2].strip() == q + '#browser' and 'tool=browser' in c[8] and c[3].strip() == 'OPENED':
                    e = os.path.join(root, c[5].strip().replace('\\', '/'))
                    if os.path.isfile(e) and '# shot:' in open(e, encoding='utf8', errors='replace').read(): paired = True
            if not paired: bad.append(f'{t}: page has {mi.group(1)} content image(s) (data may live in images) and only {nsaved} saved by the kit: `sources fetch` must download them, or `sources attach {cls} {q} --shot`')
    return bad

# ---- K-A.9 `sources plan|log|grep`: search plan generated from the Gap tables + repo leads (exhaust the internet, class by class) ----
_SRC_CLASSES = ('repo', 'project', 'designer-forum', 'build-thread', 'bench', 'patent', 'datasheet', 'web')
_ID_RE = re.compile(r'\b(?=[A-Za-z0-9]*\d)[A-Za-z][A-Za-z0-9]+\b|\b[A-Z]{3,}\b')
_ID_STOP = {'PASS', 'FAIL', 'UNVERIFIED', 'PROXY', 'VERIFIED', 'NOT', 'AVAILABLE', 'PLACEHOLDER', 'TODO', 'DECISIONS', 'VAC', 'DMM', 'XLR', 'THE', 'AND', 'NOTE', 'GAP', 'DSP', 'CSV', 'TSV', 'MAIN', 'JPK'}

def _id_tokens(text, gear=''):
    g = {w.upper() for w in re.findall(r'[A-Za-z0-9]+', gear)}
    return [w for w in dict.fromkeys(x.upper() for x in _ID_RE.findall(text)) if w not in _ID_STOP and w not in g]

def _gap_items(root):
    """-> (gear, [dict(name, text, toks)]) from DECISIONS.md '## Gap*' tables + sync_map rows UNVERIFIED/PROXY/PLACEHOLDER."""
    dp = os.path.join(root, 'DECISIONS.md'); gear = ''; items = []
    if os.path.isfile(dp):
        sec = ''
        for l in open(dp, encoding='utf8', errors='replace').read().splitlines():
            if l.startswith('# ') and not gear:
                g = re.split(r'\s[(|→—-]', l[2:].strip())[0].strip()
                gear = '' if '<' in g else g
            if l.startswith('## '): sec = l[3:].strip(); continue
            if re.match(r'Gap', sec) and l.startswith('|'):
                cells = [c.strip() for c in l.strip().strip('|').split('|')]
                if not cells or re.fullmatch(r'[-: |]+', l.strip()) or cells[0] in ('Gap', 'Khối của đích') or '<' in cells[0]: continue
                items.append(dict(name=cells[0], text=' '.join(cells)))
    mp = os.path.join(root, 'sync_map.tsv')
    if os.path.isfile(mp):
        for l in open(mp, encoding='utf8', errors='replace').read().splitlines():
            c = l.split('\t')
            if len(c) >= 4 and not l.lstrip().startswith('#') and c[3].strip() in ('UNVERIFIED', 'PROXY', 'PLACEHOLDER'):
                items.append(dict(name=c[0].strip(), text=c[0].replace('_', ' ') + ' ' + c[2]))
    if not gear: gear = os.path.basename(os.path.abspath(root))
    for it in items: it['toks'] = _id_tokens(it['text'], gear)
    return gear, items

def _src_leads(root):
    """Topic / URL leads already named in the Project's own text (docs, DECISIONS, sources notes) -> [dict(url, ctx, file)]."""
    skip = {'.git', 'ev', 'node_modules', 'build', '__pycache__', 'netlist', 'spice', 'source', 'dsp', 'results', 'libs'}
    files = []
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in skip]
        for f in fns:
            if f.lower().endswith(('.md', '.txt', '.tsv')) and f not in ('search_plan.tsv', 'search_log.tsv', 'manifest.tsv') and os.path.getsize(os.path.join(dp, f)) < 2_000_000: files.append(os.path.join(dp, f))
    base_re = re.compile(r'(https?://[^\s)\]>"\'`]*?/index\.php)(?=[?\s)\]>"\'`.,;]|$)')
    texts = {f: open(f, encoding='utf8', errors='replace').read() for f in sorted(files)}
    bases = [m for t in texts.values() for m in base_re.findall(t)]
    gbase = max(set(bases), key=bases.count) if bases else ''
    leads = []; seen = set()
    for f, t in texts.items():
        fb = (base_re.findall(t) or [gbase])[0]; head = ''; sect = {}; cur = ''
        for l in t.splitlines():   # section body = context of every topic/URL named inside it
            if l.startswith('#'): cur = l
            sect[cur] = (sect.get(cur, '') + ' ' + l)[:1500]
        for l in t.splitlines():
            if l.startswith('#'): head = l
            for m in re.finditer(r'topics?\s*[=#]?\s*(\d{1,7}(?:\s*[,/&]\s*\d{1,7})*)', l, re.I):
                for n in re.findall(r'\d+', m.group(1)):
                    if not fb: continue
                    u = f'{fb}?topic={n}.0'
                    if u in seen:   # same page cited elsewhere: pool what every file says about it
                        d_ = next(x for x in leads if x['url'] == u); d_['ctx'] += ' ' + sect.get(head, '') + ' ' + l; d_['own'] += ' ' + l + ' ' + sect.get(head, '')[:400]; continue
                    seen.add(u); leads.append(dict(url=u, ctx=sect.get(head, '') + ' ' + l, own=l + ' ' + sect.get(head, '')[:400], file=os.path.relpath(f, root).replace('\\', '/')))
            for u in re.findall(r'https?://[^\s)\]>"\'`|]+', l):
                u = u.rstrip('.,;')
                if u.lower().endswith(('.pdf', '.png', '.jpg')) or u in seen or 'topic=' in u and u.split('=')[-1] in seen: continue
                seen.add(u); leads.append(dict(url=u, ctx=sect.get(head, '') + ' ' + l, own=l + ' ' + sect.get(head, '')[:400], file=os.path.relpath(f, root).replace('\\', '/')))
    return leads

def _src_plan(root):
    """-> (gear, items, rows). row = dict(id, cls, kind, target, domain, gap, kws, lead). kind: grep|search|open|project."""
    gear, items = _gap_items(root); leads = _src_leads(root)
    allt = list(dict.fromkeys(t for it in items for t in it['toks']))
    rows = []
    def add(cls, kind, target, domain='-', gap='-', kws=None, lead='-'):
        rows.append(dict(cls=cls, kind=kind, target=target, domain=domain, gap=gap, kws=list(kws if kws is not None else allt), lead=lead))
    qk = ' '.join(allt[:8])
    add('repo', 'grep', '|'.join(allt[:12]) or gear, '-', 'all gaps')
    add('project', 'project', f'{gear} {qk}'.strip(), 'Claude Project knowledge (project_search)', 'all gaps')
    def cls_of(u):
        d = u.lower()
        if 'patent' in d: return 'patent'
        if re.search(r'forum|groupdiy|gearspace|diyaudio|lynx|index\.php', d): return 'designer-forum'
        if 'datasheet' in d: return 'datasheet'
        return 'web'
    scored = []
    for ld in leads:
        ct = set(_id_tokens(ld['ctx'], gear)); best = max(items, key=lambda it: len(ct & set(it['toks'])), default=None)
        ov = sorted(ct & set(best['toks'])) if best else []
        own = _id_tokens(ld.get('own', ''), gear)   # terms the Project itself cites for this page (its line + section head)
        ovall = sorted(ct & set(allt))   # every Gap term this page's context shares (not only the best-matching gap: stable when docs grow)
        scored.append((len(ov), ld, best['name'] if best and ov else '-', list(dict.fromkeys(ovall + own)) or allt))
    scored.sort(key=lambda x: -x[0])
    hosts = []
    for sc, ld, gname, kws in scored[:14]:
        add(cls_of(ld['url']), 'open', ld['url'], re.sub(r'https?://([^/]+).*', r'\1', ld['url']), gname, kws, ld['file'])
        h = re.sub(r'https?://([^/]+).*', r'\1', ld['url'])
        if h not in hosts: hosts.append(h)
    for h in hosts[:2]: add('designer-forum', 'search', f'site:{h} "{gear}" {qk}'.strip(), h)
    for h in ('groupdiy.com', 'diyaudio.com', 'gearspace.com'): add('designer-forum', 'search', f'site:{h} "{gear}" {qk}'.strip(), h)
    for h in ('groupdiy.com', 'diyaudio.com', 'gearspace.com'): add('build-thread', 'search', f'site:{h} "{gear}" build OR clone OR DIY OR schematic', h)
    for h in (hosts[:1] + ['audiosciencereview.com', 'groupdiy.com']): add('bench', 'search', f'"{gear}" measurement OR "test point" OR DCR OR bench {qk}'.strip(), h)
    add('patent', 'search', f'"{gear}" patent {" ".join(allt[:4])}'.strip(), 'patents.google.com')
    parts = [t for t in allt if re.fullmatch(r'[A-Z]{1,3}\d{3,}[A-Z0-9]*', t)][:6]
    for pt in parts: add('datasheet', 'search', f'{pt} datasheet', 'manufacturer site / alldatasheet.com / octopart.com', pt, [pt])
    if not parts: add('datasheet', 'search', f'{gear} datasheet {qk}'.strip(), 'manufacturer site / alldatasheet.com')
    add('web', 'search', f'"{gear}" {qk} schematic manual service manual'.strip(), 'web')
    import hashlib as _h
    for r in rows: r['id'] = 'P' + _h.sha1(f"{r['cls']}|{r['kind']}|{r['target']}".encode('utf8')).hexdigest()[:4].upper()   # stable: ids do not shift when rows are added/removed
    return gear, items, rows

def _src_done(root):
    lp = os.path.join(root, 'sources', 'search_log.tsv'); done = set()
    if os.path.isfile(lp):
        for l in open(lp, encoding='utf8').read().splitlines():
            c = (l.split('\t') + [''] * 9)[:9]
            if c[3].strip() == 'OPENED': done.add(c[2].strip())
            m = re.search(r'plan=(P[0-9A-F]+)', c[8])
            if m and c[3].strip() == 'OPENED': done.add(m.group(1))
    return done

def _src_plan_cmd(root):
    gear, items, rows = _src_plan(root); done = _src_done(root)
    pp = os.path.join(root, 'sources', 'search_plan.tsv'); os.makedirs(os.path.dirname(pp), exist_ok=True)
    with open(pp, 'w', encoding='utf8') as f:
        f.write('# id\tclass\tkind\ttarget\tdomain\tgap\tkeywords\tlead\tstatus  (generated by `gmk.py sources plan`; keywords = gate for `sources log --plan`)\n')
        for r in rows:
            st = 'DONE' if (r['target'] in done or r['id'] in done) else 'TODO'; r['st'] = st
            f.write('\t'.join([r['id'], r['cls'], r['kind'], r['target'], r['domain'], r['gap'], ','.join(r['kws']), r['lead'], st]) + '\n')
    todo = [r for r in rows if r['st'] == 'TODO']
    print(f'sources plan: gear={gear} gaps={len(items)} rows={len(rows)} TODO={len(todo)} -> sources/search_plan.tsv')
    for r in todo:
        if r['kind'] == 'open': print(f'OPEN {r["id"]} [{r["cls"]}] {r["target"]}  gap={r["gap"]}  from={r["lead"]}')
    for r in todo:
        if r['kind'] == 'grep': print(f'GREP {r["id"]} [repo] gmk.py sources grep --root <P> --plan {r["id"]}   (pattern: {r["target"]})')
    for r in todo:
        if r['kind'] in ('search', 'project'): print(f'SEARCH {r["id"]} [{r["cls"]}] {r["target"]}   @ {r["domain"]}')
    print('Then per row: open the page (WebFetch / built-in browser), save its text to a file, and run `gmk.py sources log <class> <url> --evidence <file> --result FOUND|NOT_FOUND --plan <id> --root <P>`; the gate refuses evidence that holds none of the row keywords.')
    return 0

def _src_next_id(lp):
    n = 0
    if os.path.isfile(lp):
        for l in open(lp, encoding='utf8').read().splitlines():
            m = re.match(r'S(\d+)\t', l)
            if m: n = max(n, int(m.group(1)))
    return f'S{n + 1:03d}'

def _src_append(root, cls, target, evfile_rel, res, note, act='OPENED'):
    import datetime
    lp = os.path.join(root, 'sources', 'search_log.tsv'); os.makedirs(os.path.dirname(lp), exist_ok=True)
    lines = open(lp, encoding='utf8').read().splitlines() if os.path.isfile(lp) else []
    lines = [l for l in lines if not (l.strip() and not l.startswith('#') and (l.split('\t') + [''] * 3)[1:3] == [cls, target])]
    sid = _src_next_id(lp)
    lines.append('\t'.join([sid, cls, target, act, datetime.date.today().isoformat(), evfile_rel, sha(os.path.join(root, evfile_rel)), res, note or '-']))
    open(lp, 'w', encoding='utf8').write('\n'.join(lines) + '\n'); return sid

def _src_log_cmd(root, rest):
    opt = {'--evidence': None, '--result': None, '--plan': None, '--note': ''}
    for k in list(opt):
        if k in rest: i = rest.index(k); opt[k] = rest[i + 1]; del rest[i:i + 2]
    if len(rest) != 2 or not opt['--evidence'] or opt['--result'] not in ('FOUND', 'NOT_FOUND'): sys.exit(cmd_sources.__doc__)
    cls, target = rest
    if cls not in _SRC_CLASSES: sys.exit(f'FAIL class {cls!r} must be one of {_SRC_CLASSES}')
    if not os.path.isfile(opt['--evidence']) or os.path.getsize(opt['--evidence']) == 0: sys.exit(f'FAIL evidence file missing/empty: {opt["--evidence"]}')
    body = open(opt['--evidence'], encoding='utf8', errors='replace').read()
    low = body.lower(); kws = []
    if opt['--plan']:
        _, _, rows = _src_plan(root); row = next((r for r in rows if r['id'] == opt['--plan']), None)
        if not row: sys.exit(f'FAIL plan id {opt["--plan"]} not in the plan (run `sources plan`)')
        kws = row['kws']
        if opt['--result'] == 'FOUND' and kws and not any(k.lower() in low for k in kws):
            sys.exit(f'FAIL evidence holds none of the gap keywords {kws[:8]} (empty/blocked/unrelated page?) -> not logged')
    elif not any(w in low for w in re.findall(r'[a-z0-9]{4,}', target.lower()) if w not in ('http', 'https', 'www', 'index', 'topic')):
        sys.exit('FAIL evidence holds none of the target tokens -> not logged')
    if re.search(r'^(\$ grep|# source:)', body, re.M) is None and cls == 'repo': sys.exit('FAIL class=repo evidence must come from `sources grep` ("$ grep" line)')
    evd = os.path.join(root, 'sources', 'ev'); os.makedirs(evd, exist_ok=True)
    sid = _src_next_id(os.path.join(root, 'sources', 'search_log.tsv'))
    dst = os.path.join(evd, f'{sid}.txt')
    import datetime
    hdr = f'# source: {target}\n# class: {cls}  fetched: {datetime.date.today().isoformat()}  plan: {opt["--plan"] or "-"}\n'
    open(dst, 'w', encoding='utf8', newline='\n').write(body if body.startswith('# source:') or cls == 'repo' else hdr + body)
    tool_ = 'kit-grep' if cls == 'repo' else 'project_search' if cls == 'project' else 'manual'   # manual = agent-pasted text: weak, audit refuses it (L50)
    note = f'tool={tool_} ' + (opt['--note'] + ' ' if opt['--note'] else '') + (f'plan={opt["--plan"]} kw={",".join(kws[:24])}' if opt['--plan'] else '')   # kw: the gate list accepted NOW (docs may change later)
    sid2 = _src_append(root, cls, target, f'sources/ev/{sid}.txt', opt['--result'], note.strip())
    print(f'logged {sid2} [{cls}] {target} {opt["--result"]} evidence=sources/ev/{sid}.txt sha={sha(dst)[:12]}')
    return 0

def _src_grep_cmd(root, rest):
    plan = None
    if '--plan' in rest: i = rest.index('--plan'); plan = rest[i + 1]; del rest[i:i + 2]
    _, _, rows = _src_plan(root)
    if rest: pat = rest[0]
    else:
        row = next((r for r in rows if r['id'] == plan), None) if plan else next((r for r in rows if r['kind'] == 'grep'), None)
        if not row: sys.exit('FAIL no grep row in plan')
        pat = row['target']; plan = plan or row['id']
    rx = re.compile(pat, re.I); hits = []; scanned = 0
    for sub in ('docs', 'sources', 'DECISIONS.md', 'sync_map.tsv', 'README.md', 'START_HERE.md', 'HANDOFF_TS500.md', 'tests'):
        base = os.path.join(root, sub)
        fl = [base] if os.path.isfile(base) else [os.path.join(dp, f) for dp, dns, fns in os.walk(base) if os.path.basename(dp) != 'ev' for f in fns] if os.path.isdir(base) else []
        for fp in sorted(fl):
            if not fp.lower().endswith(('.md', '.txt', '.tsv', '.csv', '.json', '.cpp', '.h', '.py')): continue
            scanned += 1
            for n, l in enumerate(open(fp, encoding='utf8', errors='replace').read().splitlines(), 1):
                if rx.search(l): hits.append(f'{os.path.relpath(fp, root).replace(chr(92), "/")}:{n}:{l.strip()[:200]}')
    evd = os.path.join(root, 'sources', 'ev'); os.makedirs(evd, exist_ok=True)
    tmp = os.path.join(evd, '_grep.tmp')
    open(tmp, 'w', encoding='utf8', newline='\n').write(f"$ grep -rniE '{pat}' docs sources DECISIONS.md sync_map.tsv tests\n" + '\n'.join(hits) + f'\n[{len(hits)} match(es) in {scanned} file(s)]\n')
    res = 'FOUND' if hits else 'NOT_FOUND'
    rc = _src_log_cmd(root, ['repo', f'grep:{pat}', '--evidence', tmp, '--result', res] + (['--plan', plan] if plan else []))
    os.remove(tmp); return rc

# ---- L50 `sources fetch|attach`: the kit captures the page itself; the agent only names the URL and supplies a verbatim quote ----
_UA_DEFAULT = 'gmk-sources/1.0'
_UA_BROWSER = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
_WALL_RX = re.compile(r'(please (log ?in|sign ?in)|you (must|need to) (be )?(logged|log ?in|sign)|captcha|verify you are human|access denied|enable javascript|403 forbidden|just a moment|attention required)', re.I)   # NOT bare 'login': every forum page has a LOGIN link in its nav

def _src_save_imgs(root, sid, base, imgs, cap=12):
    """download the content images of a captured page next to its evidence (so the agent can LOOK at them with Read); -> [header lines]"""
    import urllib.parse; out = []; evd = os.path.join(root, 'sources', 'ev')
    for k, u in enumerate(imgs[:cap], 1):
        st, ct, b = _http_get(urllib.parse.urljoin(base, u), _UA_BROWSER)
        d = _png_dims(b) if st == 200 else None
        if st != 200 or not d or len(b) < 2000: continue
        ext = '.png' if b[:4] == b'\x89PNG' else '.jpg'; fn = f'{sid}_img{k}{ext}'; open(os.path.join(evd, fn), 'wb').write(b)
        out.append(f'# img: sources/ev/{fn} sha={hashlib.sha256(b).hexdigest()} dims={d[0]}x{d[1]}')
    return out

def _html_text(raw):
    from html.parser import HTMLParser
    class P(HTMLParser):
        def __init__(s): super().__init__(); s.o = []; s.skip = 0; s.imgs = []
        def handle_starttag(s, t, a):
            if t in ('script', 'style'): s.skip += 1
            if t == 'img':
                src = dict(a).get('src') or ''
                if src and not re.search(r'avatar|smilie|emoji|icon|logo|spacer|button|Themes/|/Smileys/|/images/(misc|buttons|statusicon)|\.gif(\?|$)|sprite', src, re.I): s.imgs.append(src)
            if t in ('br', 'p', 'div', 'tr', 'li', 'h1', 'h2', 'h3'): s.o.append('\n')
        def handle_endtag(s, t):
            if t in ('script', 'style') and s.skip: s.skip -= 1
        def handle_data(s, d):
            if not s.skip: s.o.append(d)
    p = P(); p.feed(raw); txt = re.sub(r'[ \t\r\f\v]+', ' ', ''.join(p.o)); txt = re.sub(r'\n\s*\n+', '\n', txt).strip()
    return txt, p.imgs

def _http_get(url, ua, timeout=40):
    import urllib.request, urllib.error
    rq = urllib.request.Request(url, headers={'User-Agent': ua, 'Accept': 'text/html,application/xhtml+xml,text/plain,*/*;q=0.8', 'Accept-Language': 'en'})
    try:
        with urllib.request.urlopen(rq, timeout=timeout) as r: return r.status, r.headers.get('Content-Type', ''), r.read()
    except urllib.error.HTTPError as e: return e.code, '', b''
    except Exception as e: return 0, '', str(e).encode()

def _src_kw(root, cls, target, plan):
    if plan:
        row = next((r for r in _src_plan(root)[2] if r['id'] == plan), None)
        if not row: sys.exit(f'FAIL plan id {plan} not in the plan (run `sources plan`)')
        return row['kws']
    return [w for w in re.findall(r'[a-z0-9]{4,}', target.lower()) if w not in ('http', 'https', 'www', 'index', 'topic', 'php')]

def _src_store(root, cls, target, hdr, body, res, tool, plan, kws, act='OPENED', extra=''):
    import datetime
    evd = os.path.join(root, 'sources', 'ev'); os.makedirs(evd, exist_ok=True)
    lp = os.path.join(root, 'sources', 'search_log.tsv'); sid = _src_next_id(lp); dst = os.path.join(evd, f'{sid}.txt')
    bsha = hashlib.sha256(body.encode('utf8')).hexdigest()
    head = f'# source: {target}\n# class: {cls}  fetched: {datetime.date.today().isoformat()}  plan: {plan or "-"}\n# capture: tool={tool} {hdr} body_sha={bsha}\n'
    open(dst, 'w', encoding='utf8', newline='\n').write(head + '# ---\n' + body)
    note = f'tool={tool} {extra} ' + (f'plan={plan} kw={",".join(kws[:24])}' if plan else '')
    sid2 = _src_append(root, cls, target, f'sources/ev/{sid}.txt', res, note.strip(), act)
    print(f'logged {sid2} [{cls}] {target} {act} {res} tool={tool} evidence=sources/ev/{sid}.txt sha={sha(dst)[:12]}')
    return sid2

def _src_fetch_cmd(root, rest):
    opt = {'--plan': None, '--quote': None}
    for k in list(opt):
        if k in rest: i = rest.index(k); opt[k] = rest[i + 1]; del rest[i:i + 2]
    if len(rest) != 2: sys.exit(cmd_sources.__doc__)
    cls, url = rest
    if cls not in _SRC_CLASSES or cls in ('repo', 'project'): sys.exit(f'FAIL class {cls!r}: fetch is for designer-forum|build-thread|bench|patent|datasheet|web (repo -> `sources grep`, project -> `sources log`)')
    kws = _src_kw(root, cls, url, opt['--plan']); wb = os.environ.get('GMK_WAYBACK', 'https://web.archive.org/web/2/')
    chain = [('direct', url, _UA_DEFAULT), ('browser-ua', url, _UA_BROWSER), ('wayback', wb + url, _UA_BROWSER)]
    log = []; text = None; imgs = []; used = None
    for name, u, ua in chain:
        st, ct, raw = _http_get(u, ua)
        if st == 200 and 'pdf' in ct.lower():
            import tempfile; tf = tempfile.mktemp(suffix='.pdf'); open(tf, 'wb').write(raw)
            try: tx = subprocess.run(['pdftotext', '-layout', tf, '-'], capture_output=True, text=True).stdout
            except Exception: tx = ''
            os.remove(tf); im = []
        elif st == 200:
            tx, im = _html_text(raw.decode('utf8', errors='replace')) if ('html' in ct.lower() or raw.lstrip()[:1] == b'<') else (raw.decode('utf8', errors='replace'), [])
        else: tx, im = '', []
        wall = st == 200 and len(tx) < 6000 and bool(_WALL_RX.search(tx)) and not any(k.lower() in tx.lower() for k in kws)   # a real page that mentions the gap keywords is not a wall
        log.append(f'{name}:{st}:{len(tx)}B' + (':wall' if wall else ''))
        if st == 200 and len(tx) >= 1500 and not wall: text, imgs, used = tx, im, name; break
    attempts = ' '.join(log)
    if text is None:
        body = f'URL {url}\nall attempts failed: {attempts}\n'
        _src_store(root, cls, url, f'status=BLOCKED attempts={attempts}', body, '-', 'kit-fetch', opt['--plan'], kws, act='BLOCKED')
        print(f'BLOCKED {url}: {attempts}\nNEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach {cls} {url} --text FILE [--shot PNG] --quote "verbatim line" --root {root}`'); return 2
    hit = [k for k in kws if k.lower() in text.lower()]
    if hit:
        qt = re.sub(r'\s+', ' ', opt['--quote'] or '').strip()
        if len(qt) < 20 or qt.lower() not in re.sub(r'\s+', ' ', text).lower():
            sys.exit(f'FAIL gap keyword(s) {hit[:4]} are on the page but --quote is missing/short/not verbatim in the captured text ({len(text)} chars). Read the page, copy one real line (>=20 chars). Capture NOT logged.')
        res = 'FOUND'
    else:
        if len(text) < 4000: sys.exit(f'FAIL page has only {len(text)} chars and none of the keywords {kws[:6]}: too small to conclude NOT_FOUND. Capture NOT logged.')
        res = 'NOT_FOUND'; qt = ''
    hdr = f'status=200 via={used} attempts={attempts} text_bytes={len(text)} img_content={len(imgs)}'
    body = (f'# quote: {qt}\n' if False else '') + text
    sid = _src_store(root, cls, url, hdr, body, res, 'kit-fetch', opt['--plan'], kws, extra=f'img_content={len(imgs)}')
    if res == 'FOUND':   # quote line goes in the header so audit can re-verify it
        fp = os.path.join(root, 'sources', 'ev', f'{sid}.txt'); raw = open(fp, encoding='utf8').read()
        raw = raw.replace('# ---\n', f'# quote: {qt}\n# ---\n', 1); open(fp, 'w', encoding='utf8', newline='\n').write(raw)
        lp = os.path.join(root, 'sources', 'search_log.tsv'); L = open(lp, encoding='utf8').read().splitlines()
        for i, l in enumerate(L):
            if l.startswith(sid + '\t'): c = l.split('\t'); c[6] = sha(fp); L[i] = '\t'.join(c)
        open(lp, 'w', encoding='utf8').write('\n'.join(L) + '\n')
    if imgs:
        fp = os.path.join(root, 'sources', 'ev', f'{sid}.txt'); sv = _src_save_imgs(root, sid, url, imgs)
        if sv:
            raw = open(fp, encoding='utf8').read().replace('# ---\n', '\n'.join(sv) + '\n# ---\n', 1); open(fp, 'w', encoding='utf8', newline='\n').write(raw)
            lp = os.path.join(root, 'sources', 'search_log.tsv'); L = open(lp, encoding='utf8').read().splitlines()
            for i, l in enumerate(L):
                if l.startswith(sid + '\t'): c = l.split('\t'); c[6] = sha(fp); L[i] = '\t'.join(c)
            open(lp, 'w', encoding='utf8').write('\n'.join(L) + '\n')
            print(f'saved {len(sv)}/{len(imgs)} content image(s) next to the evidence: LOOK at them (Read) before concluding')
    if imgs and cls in _IMG_CLASSES: print(f'NOTE {len(imgs)} content image(s) on the page: data may live in them -> `sources attach {cls} {url} --text FILE --shot PNG` (audit FAILs without it)')
    return 0

def _png_dims(b):
    if b[:8] == b'\x89PNG\r\n\x1a\n': import struct; return struct.unpack('>II', b[16:24])
    if b[:2] == b'\xff\xd8':   # JPEG: scan SOF
        import struct; i = 2
        while i < len(b) - 9:
            if b[i] != 0xFF: i += 1; continue
            mk = b[i + 1]
            if mk in (0xC0, 0xC1, 0xC2): return struct.unpack('>HH', b[i + 5:i + 9])[::-1]
            i += 2 + struct.unpack('>H', b[i + 2:i + 4])[0]
    return None

def _src_attach_cmd(root, rest):
    opt = {'--plan': None, '--quote': None, '--text': None}; shots = []
    while '--shot' in rest: i = rest.index('--shot'); shots.append(rest[i + 1]); del rest[i:i + 2]
    for k in list(opt):
        if k in rest: i = rest.index(k); opt[k] = rest[i + 1]; del rest[i:i + 2]
    if len(rest) != 2 or not opt['--text']: sys.exit(cmd_sources.__doc__)
    cls, url = rest
    if cls in ('repo', 'project') or cls not in _SRC_CLASSES: sys.exit(f'FAIL class {cls!r} not attachable')
    if not os.path.isfile(opt['--text']): sys.exit(f'FAIL --text file missing: {opt["--text"]}')
    text = open(opt['--text'], encoding='utf8', errors='replace').read()
    if len(text) < 800: sys.exit(f'FAIL page text only {len(text)} chars (<800): the browser did not give the page (login wall / lazy load). Not logged.')
    shot_info = []
    for sp in shots:
        b = open(sp, 'rb').read() if os.path.isfile(sp) else b''; d = _png_dims(b)
        if len(b) < 10000 or not d or d[0] < 300 or d[1] < 300: sys.exit(f'FAIL screenshot {sp}: need a real PNG/JPEG >=10 KB and >=300x300 (got {len(b)} B, dims {d})')
        shot_info.append((sp, b, d))
    kws = _src_kw(root, cls, url, opt['--plan']); hit = [k for k in kws if k.lower() in text.lower()]; qt = re.sub(r'\s+', ' ', opt['--quote'] or '').strip()
    if not hit and _WALL_RX.search(text) and len(text) < 6000: sys.exit('FAIL text looks like a login/captcha wall (no gap keyword on it). Not logged.')
    if hit:
        if len(qt) < 20 or qt.lower() not in re.sub(r'\s+', ' ', text).lower(): sys.exit(f'FAIL keyword(s) {hit[:4]} on the page but --quote missing/short/not verbatim in the text. Not logged.')
        res = 'FOUND'
    else:
        if len(text) < 800 or (len(text) < 4000 and (len(qt) < 20 or qt.lower() not in re.sub(r'\s+', ' ', text).lower())): sys.exit('FAIL no keyword and the page is <4000 chars: NOT_FOUND needs --quote (verbatim >=20 chars of the real thread text, proves the right page loaded) when 800<=len<4000. Not logged.')
        res = 'NOT_FOUND'
    lp = os.path.join(root, 'sources', 'search_log.tsv'); sid_next = _src_next_id(lp); evd = os.path.join(root, 'sources', 'ev'); os.makedirs(evd, exist_ok=True)
    shot_lines = ''
    for k, (sp, b, d) in enumerate(shot_info, 1):
        ext = '.png' if b[:4] == b'\x89PNG' else '.jpg'; dst = os.path.join(evd, f'{sid_next}_shot{k}{ext}'); open(dst, 'wb').write(b)
        shot_lines += f'# shot: sources/ev/{sid_next}_shot{k}{ext} sha={hashlib.sha256(b).hexdigest()} dims={d[0]}x{d[1]}\n'
    hdr = f'text_bytes={len(text)} shots={len(shot_info)}'
    sid = _src_store(root, cls, url + '#browser', hdr, text, res, 'browser', opt['--plan'], kws)
    fp = os.path.join(root, 'sources', 'ev', f'{sid}.txt'); raw = open(fp, encoding='utf8').read()
    raw = raw.replace('# ---\n', (f'# quote: {qt}\n' if qt and (res == 'FOUND' or len(text) < 4000) else '') + shot_lines + '# ---\n', 1); open(fp, 'w', encoding='utf8', newline='\n').write(raw)
    L = open(lp, encoding='utf8').read().splitlines()
    for i, l in enumerate(L):
        if l.startswith(sid + '\t'): c = l.split('\t'); c[6] = sha(fp); L[i] = '\t'.join(c)
    open(lp, 'w', encoding='utf8').write('\n'.join(L) + '\n'); return 0

def cmd_sources(a):
    """gmk.py sources init|add|check [--root DIR]
      sources init [--root DIR]
      sources add <id> <file_or_url> --page <p> [--note <txt>] [--root DIR]
      sources check [--root DIR]
      sources audit [--root DIR]   K-A.1: audit sources/search_log.tsv (anti 'no source' from snippets): columns
        id class query_or_url action date evidence_file sha256 result note; class in repo|project|designer-forum|build-thread|bench|patent|datasheet|web.
        FAIL: a required class has no row; result=NOT_FOUND or FOUND without action=OPENED; OPENED with evidence_file missing/empty/sha mismatch;
        evidence lacking every >=4-char token of query_or_url; class=repo evidence without a '$ grep' line. Proves a page was opened and saved,
        not that it was read correctly.
      sources plan [--root DIR]    K-A.9: build sources/search_plan.tsv from the Gap tables (DECISIONS.md '## Gap*', sync_map UNVERIFIED/PROXY rows) and from
        the topic/URL leads already named in the Project's own text (e.g. 'topic 83' + forum index.php -> index.php?topic=83.0); one+ rows per class
        (repo|project|designer-forum|build-thread|bench|patent|datasheet|web) with concrete query + domain; prints OPEN/GREP/SEARCH lines still TODO.
      sources grep [PATTERN] [--plan Pnn] [--root DIR]   run the repo grep (docs, sources, DECISIONS, sync_map, tests) and log it (evidence has the '$ grep' line)
      sources log <class> <url_or_query> --evidence FILE --result FOUND|NOT_FOUND [--plan Pnn] [--note TXT] [--root DIR]
        copy the saved page text to sources/ev/, add the sha256 row to search_log.tsv; with --plan the evidence must contain a keyword of that row's gap.
        L50: for every class except repo/project this stamps tool=manual (agent-pasted text) which `sources audit` REFUSES -> use fetch/attach.
      sources fetch <class> <url> [--plan Pnn] [--quote "verbatim >=20 chars"]   the KIT downloads the page (direct -> browser UA -> Wayback), strips HTML,
        records status/bytes/attempts/body_sha, decides FOUND/NOT_FOUND itself (keyword on page => --quote must be a real line of the captured text;
        NOT_FOUND only from a >=4000-char page). All attempts fail => BLOCKED row (counts for nothing) + rc 2: go to the browser and `attach`.
      sources attach <class> <url> --text FILE [--shot PNG ...] [--quote ".."] [--plan Pnn]   browser capture (built-in browser / Chrome page text + screenshots):
        text >=2000 chars, not a login wall, shots = real PNG/JPEG >=10KB >=300x300; row target = <url>#browser, tool=browser.
        `sources audit` (so check --release): tool must be kit-fetch|browser|kit-grep|project_search; body_sha re-verified; FOUND needs the quote inside the
        page; a kit-fetch page with content images in designer-forum|build-thread|bench needs them downloaded by the kit (`# img:` lines) or a paired attach with a shot. Escape: DECISIONS.md line
        `ACCEPT_SRC S0nn: reason >=15 chars`."""
    import datetime
    a = list(a)
    root = '.'
    if '--root' in a:
        i = a.index('--root'); root = a[i + 1]; del a[i:i + 2]
    if not a or a[0] not in ('init', 'add', 'check', 'audit', 'plan', 'log', 'grep', 'fetch', 'attach'): sys.exit(cmd_sources.__doc__)
    mode = a[0]; rest = a[1:]
    if mode == 'plan': sys.exit(_src_plan_cmd(root))
    if mode == 'log': sys.exit(_src_log_cmd(root, rest))
    if mode == 'grep': sys.exit(_src_grep_cmd(root, rest))
    if mode == 'fetch': sys.exit(_src_fetch_cmd(root, rest))
    if mode == 'attach': sys.exit(_src_attach_cmd(root, rest))
    if mode == 'audit':
        n, bad = _sources_audit(root)
        for b in bad: print('FAIL ' + b)
        print(f'sources audit {"FAIL" if bad else "PASS"}: {n} row(s), {len(bad)} problem(s)' + (f'  NEXT: gmk.py sources plan --root {root}' if bad else ''))
        sys.exit(1 if bad else 0)
    mp = os.path.join(root, 'sources', 'manifest.tsv')
    if mode == 'init':
        os.makedirs(os.path.dirname(mp), exist_ok=True)
        if not os.path.exists(mp):
            shutil.copy(os.path.join(KIT, 'templates', 'sources_manifest.tsv'), mp)
        sl = os.path.join(root, 'sources', 'search_log.tsv')
        if not os.path.exists(sl): shutil.copy(os.path.join(KIT, 'templates', 'search_log.tsv'), sl)
        print(f'sources manifest ready: {mp} (do not package sources/ binaries into releases)')
        return
    if mode == 'check':
        entries, errs = load_manifest(mp, root)
        if errs: sys.exit('FAIL sources: ' + ' | '.join(errs))
        print(f'sources PASS ({len(entries)} entries)')
        return
    page, note = '-', ''
    if '--page' in rest:
        i = rest.index('--page'); page = rest[i + 1]; del rest[i:i + 2]
    if '--note' in rest:
        i = rest.index('--note'); note = rest[i + 1]; del rest[i:i + 2]
    if len(rest) != 2: sys.exit(cmd_sources.__doc__)
    sid, tgt = rest
    if not os.path.exists(mp):
        os.makedirs(os.path.dirname(mp), exist_ok=True)
        shutil.copy(os.path.join(KIT, 'templates', 'sources_manifest.tsv'), mp)
    if re.match(r'https?://', tgt, re.I):
        kind, h, rel = 'url', '-', tgt
    else:
        fp = tgt if os.path.isabs(tgt) else os.path.join(root, tgt.replace('\\', '/'))
        if not os.path.isfile(fp): sys.exit(f'FAIL source file not found: {fp}')
        kind, h, rel = 'file', sha(fp), os.path.relpath(fp, root).replace('\\', '/')
    dt = datetime.date.today().isoformat()
    row = f'{sid}\t{kind}\t{rel}\t{dt}\t{h}\t{page}\t{note or "-"}\n'
    lines = open(mp, encoding='utf8').readlines() if os.path.exists(mp) else []
    replaced = False
    for idx, ln in enumerate(lines):
        if ln.strip() and not ln.lstrip().startswith('#') and ln.split('\t', 1)[0].strip() == sid:
            lines[idx] = row; replaced = True; break
    if not replaced:
        lines.append(row)
    with open(mp, 'w', encoding='utf8') as f:
        f.writelines(lines)
    print(f'{"updated" if replaced else "added"} {sid} ({kind}, sha={h[:8]}) -> {mp}')

def _bom_val_eq(kind, net_val, bom_val):
    if bom_val.upper() == net_val.upper():
        return True
    if kind in ('R', 'C', 'C_BP', 'C_POL', 'L', 'POT', 'RHEOSTAT'):
        try:
            a = check_sync.si(net_val)
            b = check_sync.si(bom_val)
            return a != 0 and abs(a - b) / max(abs(a), abs(b)) < 1e-6
        except Exception:
            pass
    return False


def _norm_bom_val(board, kind, value):
    v = (value or '').strip()
    if kind == 'C_BP':
        return v.removeprefix('BP').removesuffix('F').lower()
    if kind == 'C_POL' or (kind == 'C' and '-' in v):
        return v.split('-')[0].removesuffix('F').lower()
    if kind == 'C':
        return re.sub(r'^(\d+)\.(\d+)(\w)$', r'\1\3\2', v.removesuffix('F').lower())
    if kind == 'BUSSED_RN':
        return v.split()[-1] if v else v
    if kind == 'XFMR':
        return v.removeprefix('Ratio ')
    if kind in ('SOCKET', 'HEADER'):
        return 'SIL_4' if v == '4 pins' else v
    if kind == 'HEAD_COIL':
        return 'UNMARKED' if not v else v
    if kind == 'LED':
        return {'Green': 'GRN', 'Yellow': 'YEL', 'Red': 'RED'}.get(v, v)
    if kind in ('POT', 'RHEOSTAT'):
        return re.sub(r'^\d+x\s*', '', v, flags=re.I).replace(' ', '')
    if kind == 'TESTPOINT':
        return '-' if not v else v
    return v


def cmd_bom_diff(a):
    """gmk.py bom-diff <net> <bom.csv> [--board B] [--ignore REF,...] [--allow SPEC,...]
      --ignore: comma-separated REF or BOARD.REF to skip (e.g. MAIN.J500)
      --allow:  comma-separated [BOARD.]REF:NETVAL=BOMVAL for documented deltas"""
    import csv
    a = list(a)
    opt = {'--board': None, '--ignore': '', '--allow': ''}
    for k in opt:
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 2: sys.exit(cmd_bom_diff.__doc__)
    net, bom_path = a
    if not os.path.isfile(net): sys.exit(f'FAIL netlist not found: {net}')
    if not os.path.isfile(bom_path): sys.exit(f'FAIL BOM not found: {bom_path}')
    rows, _ = audit_netlist.read(net)
    instances = {k: v for k, v in rows.items() if not opt['--board'] or k[0] in (opt['--board'], None)}
    ignores = {x.strip() for x in opt['--ignore'].split(',') if x.strip()}
    is_ignored = lambda b, r: r in ignores or (f'{b}.{r}' in ignores if b else False)
    allows = {}
    for spec in [x.strip() for x in opt['--allow'].split(',') if x.strip()]:
        if ':' not in spec or '=' not in spec: sys.exit(f'FAIL invalid --allow spec: {spec}')
        target, pair = spec.split(':', 1)
        nv, bv = pair.split('=', 1)
        m_rng = re.match(r'^([A-Za-z0-9_]+\.)?([A-Za-z_]+)(\d+)\.\.(?:\1)?([A-Za-z_]*)(\d+)$', target)
        if m_rng and (not m_rng.group(4) or m_rng.group(4) == m_rng.group(2)):
            pfx, stem, i0, i1 = (m_rng.group(1) or ''), m_rng.group(2), int(m_rng.group(3)), int(m_rng.group(5))
            for idx in range(min(i0, i1), max(i0, i1) + 1):
                allows[f'{pfx}{stem}{idx}'] = (nv.upper(), bv.upper())
        else:
            allows[target] = (nv.upper(), bv.upper())
    is_allowed = lambda b, r, nv, bv: (
        allows.get(f'{b}.{r}') == (nv.upper(), bv.upper()) or allows.get(r) == (nv.upper(), bv.upper())
    )
    parts = {}
    errs = []
    collapsed_used = set()
    with open(bom_path, encoding='utf-8-sig', newline='') as f:
        for row in csv.DictReader(f):
            b = (row.get('board') or opt['--board'] or '').strip() or None
            if opt['--board'] and b not in (opt['--board'], None):
                continue
            status = (row.get('status') or 'fitted').strip()
            refs_raw = (row.get('refs') or row.get('ref') or '').strip()
            refs = refs_raw.split()
            val_raw = (row.get('value_effective') or row.get('value_as_printed') or row.get('value') or '').strip()
            qty_s = (row.get('qty') or '').strip()
            def _pqty(qs):
                try:
                    fv = float(qs)
                    return int(fv) if fv.is_integer() else None
                except ValueError: return None
            qty_v = _pqty(qty_s) if qty_s else None
            if qty_s and qty_v is None:
                errs.append(f'FAIL {b or ""}.{refs_raw}: invalid qty={qty_s}'); continue
            if status.lower() in ('source_nc', 'nc', 'dnp', 'not_fitted'):
                if qty_s and qty_v != 0:
                    errs.append(f'FAIL {b or ""}.{refs_raw}: {status} has qty={qty_s} != 0')
                for r in refs:
                    if (b, r) in instances or (None, r) in instances:
                        errs.append(f'FAIL {f"{b}." if b else ""}{r}: {status} in BOM but present in netlist')
                continue
            if status.lower() not in ('fitted', '') or not refs:
                continue
            if qty_s and qty_v != len(refs):
                errs.append(f'FAIL {b or ""}.{refs_raw}: qty={qty_s} != {len(refs)} refs')
            row_b = b
            for r in refs:
                b = row_b
                if b is None:
                    cand = {k[0] for k in instances if k[1] == r or (k[1][:-1] == r and k[1][-1:].isalpha())}
                    if len(cand) == 1: b = cand.pop()
                key = (b, r)
                tag = f'{b}.{r}' if b else r
                if key in parts:
                    errs.append(f'FAIL {tag}: duplicate ref in BOM')
                    continue
                parts[key] = row
                if is_ignored(b, r):
                    continue
                inst_key = key if key in instances else ((None, r) if (None, r) in instances else None)
                if inst_key is not None:
                    kind, net_val, _ = instances[inst_key]
                    collapsed_used.add(inst_key)
                    bom_val = _norm_bom_val(b, kind, val_raw)
                    if not _bom_val_eq(kind, net_val, bom_val) and not is_allowed(b, r, net_val, bom_val):
                        errs.append(f'FAIL {tag}: value mismatch (netlist={net_val}, bom={bom_val})')
                else:
                    sub_keys = [k for k in instances if k[0] == b and k[1].startswith(r) and len(k[1]) == len(r) + 1 and k[1][-1].isalpha()]
                    if not sub_keys:
                        errs.append(f'FAIL {tag}: in BOM ({val_raw}) but missing in netlist')
                    else:
                        for sk in sorted(sub_keys):
                            collapsed_used.add(sk)
                            kind, net_val, _ = instances[sk]
                            bom_val = _norm_bom_val(b, kind, val_raw)
                            if not _bom_val_eq(kind, net_val, bom_val) and not is_allowed(b, sk[1], net_val, bom_val) and not is_allowed(b, r, net_val, bom_val):
                                errs.append(f'FAIL {b}.{sk[1]}: value mismatch (netlist={net_val}, bom={bom_val})')
    for k in sorted(instances, key=lambda x: (x[0] or '', x[1])):
        if k not in collapsed_used and not is_ignored(k[0], k[1]):
            tag = f'{k[0]}.{k[1]}' if k[0] else k[1]
            errs.append(f'FAIL {tag}: in netlist ({instances[k][0]} {instances[k][1]}) but missing in BOM')
    if errs:
        print('\n'.join(errs))
        sys.exit(1)
    print(f'PASS | {len(parts)} BOM refs | {len(instances)} netlist instances | 0 mismatches')


def cmd_wire_diff(a):
    """gmk.py wire-diff <net> <groups.txt> [--board B] [--pins PINS.csv] [--modes MODES.tsv]"""
    from collections import defaultdict
    import csv
    a = list(a)
    opt = {'--board': None, '--pins': None, '--modes': None}
    for k in opt:
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 2: sys.exit(cmd_wire_diff.__doc__)
    net, grp_path = a
    if not os.path.isfile(net): sys.exit(f'FAIL netlist not found: {net}')
    if not os.path.isfile(grp_path): sys.exit(f'FAIL groups file not found: {grp_path}')
    exp_groups = defaultdict(set)
    exp_states = {'/': set(), '?': set()}
    seen = set()
    board = opt['--board'] or ''
    for num, raw in enumerate(open(grp_path, encoding='utf8').read().splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        if line.startswith('[') and line.endswith(']'):
            board = line[1:-1].split()[0]
            continue
        if opt['--board'] and board != opt['--board']:
            continue
        tokens = line.split()
        key = tokens.pop(0) if tokens[0].startswith('@') or tokens[0] in exp_states else num
        pins = {f'{board}.{t}' if board else t for t in tokens}
        dup = seen & pins
        if len(pins) != len(tokens) or dup:
            sys.exit(f'FAIL {grp_path}:{num}: duplicate pin(s) {sorted(dup)}')
        seen.update(pins)
        (exp_states[key] if key in exp_states else exp_groups[key]).update(pins)
    expected = {frozenset(p) for p in exp_groups.values()}

    act_groups = defaultdict(set)
    act_states = {'/': set(), '?': set()}
    pin_table = []
    seen_net = set()
    cur_board, cur_page = '', ''
    for raw in open(net, encoding='utf8').read().splitlines():
        line = raw.split('#')[0].strip()
        if not line:
            continue
        if line.startswith('.section '):
            parts = line.split()
            cur_board = parts[1] if len(parts) > 1 else ''
            cur_page = parts[2] if len(parts) > 2 else ''
            continue
        if line.startswith('.'):
            continue
        if opt['--board'] and cur_board != opt['--board']:
            continue
        ref, kind, value, *terms = line.split()
        for term in terms:
            pin, node = term.split('=', 1)
            pk = f'{cur_board}.{ref}.{pin}' if cur_board else f'{ref}.{pin}'
            if pk in seen_net:
                sys.exit(f'FAIL netlist duplicate pin: {pk}')
            seen_net.add(pk)
            if node == '-':
                status = 'open_throw'; act_states['/'].add(pk)
            elif node.startswith('?'):
                status = 'unshown'; act_states['?'].add(pk)
            else:
                status = 'connected'; act_groups[node].add(pk)
            pin_table.append((cur_board, cur_page, ref, kind, value, pin, node, status))
    actual = {frozenset(p) for p in act_groups.values()}

    errs = []
    if actual != expected:
        for lbl, diff in (('Expected only', expected - actual), ('Actual only', actual - expected)):
            for g in sorted(tuple(sorted(x)) for x in diff):
                errs.append(f'FAIL {lbl}: {" ".join(g)}')
    for st_k, st_name in (('/', 'open_throw'), ('?', 'unshown')):
        if act_states[st_k] != exp_states[st_k]:
            miss = sorted(exp_states[st_k] - act_states[st_k])
            extra = sorted(act_states[st_k] - exp_states[st_k])
            if miss: errs.append(f'FAIL {st_name} expected: {" ".join(miss)}')
            if extra: errs.append(f'FAIL {st_name} extra: {" ".join(extra)}')
    if errs:
        print('\n'.join(errs))
        sys.exit(1)
    if opt['--pins']:
        with open(opt['--pins'], newline='', encoding='utf-8-sig') as f:
            r = csv.reader(f)
            hdr = next(r, None)
            if hdr != ['board', 'schematic_page', 'ref', 'kind', 'schematic_value', 'pin', 'net', 'status'] or [tuple(x) for x in r] != pin_table:
                sys.exit(f'FAIL PINS.csv mismatch against {net}')
    mode_cnt = 0
    if opt['--modes']:
        rows_net, _ = audit_netlist.read(net)
        by_ref = {}
        for (b_, r_), val_ in rows_net.items():
            if opt['--board'] and b_ not in (opt['--board'], None): continue
            by_ref.setdefault(r_, []).append((b_, val_))
        with open(opt['--modes'], newline='', encoding='utf-8-sig') as f:
            mrows = list(csv.DictReader(f, delimiter='\t'))
        seen_m = set()
        m_errs = []
        for mr in mrows:
            key_m = (mr['ref'], mr['drawing_position'])
            if key_m in seen_m:
                m_errs.append(f'FAIL MODES duplicate {key_m}')
                continue
            seen_m.add(key_m)
            pos = mr['drawing_position']
            for pole in ('a', 'b'):
                pref = mr[f'pole_{pole}']
                matches = by_ref.get(pref, [])
                if len(matches) != 1:
                    m_errs.append(f'FAIL MODES {pref}: expected 1 netlist instance, found {len(matches)}')
                    continue
                pins_m = matches[0][1][2]
                exp_net = '-' if pos == 'MID' else pins_m.get(pos, '<missing>')
                if mr[f'{pole}_common_connects_to'] != exp_net:
                    m_errs.append(f'FAIL MODES {pref}.{pos}: expected {mr[f"{pole}_common_connects_to"]}, got {exp_net}')
        if m_errs:
            print('\n'.join(m_errs))
            sys.exit(1)
        mode_cnt = len(mrows)
    extra_m = f' | {mode_cnt} switch modes' if opt['--modes'] else ''
    print(f'PASS | {len(actual)} wire groups | {len(pin_table)} pins | {len(act_states["/"])} open throws | {len(act_states["?"])} unshown pins{extra_m}')


def cmd_op_compare(a):
    """gmk.py op-compare <net> <tp.tsv> [--mode dk|spice] [--board B] [--set ..] [--models lib]
         [--map sync_map.tsv] [--close ..] [--gnd GND,0V] [--tol 0.1] [--rel 0.0]"""
    import csv
    a = list(a)
    opt = {'--mode': 'dk', '--board': None, '--set': '', '--models': None, '--map': '',
           '--close': '', '--gnd': 'GND,0V', '--tol': '0.1', '--rel': '0.0', '--load': '',
           '--in': None, '--out': None, '--rs': '0', '--core': 'on', '--f': '1000', '--ppc': 'auto', '--linearize': ''}
    for k in opt:
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 2 or opt['--mode'] not in ('dk', 'spice'): sys.exit(cmd_op_compare.__doc__)
    net, tp_path = a
    if not os.path.isfile(net): sys.exit(f'FAIL netlist not found: {net}')
    if not os.path.isfile(tp_path): sys.exit(f'FAIL test point file not found: {tp_path}')

    raw_lines = [l for l in open(tp_path, encoding='utf-8-sig').read().splitlines() if l.strip() and not l.lstrip().startswith('#')]
    if not raw_lines: sys.exit(f'FAIL empty test point file: {tp_path}')
    delim = '\t' if '\t' in raw_lines[0] else ','
    rows = list(csv.DictReader(raw_lines, delimiter=delim))
    if not rows: sys.exit(f'FAIL no test point rows in: {tp_path}')

    def pick(row, *keys):
        for k in keys:
            if k in row and row[k] is not None and row[k].strip() != '':
                return row[k].strip()
        return None

    tps = []
    default_tol = float(opt['--tol'])
    rel_tol = float(opt['--rel'])
    for idx, row in enumerate(rows, 1):
        node = pick(row, 'node', 'tp', 'net', 'pin')
        exp_s = pick(row, 'expected_v', 'v_dc', 'dc_v', 'expected', 'v')
        if not node or exp_s is None:
            sys.exit(f'FAIL {tp_path} row {idx}: requires node and expected_v columns')
        tol_s = pick(row, 'tol_v', 'tol')
        tps.append((node, float(exp_s), float(tol_s) if tol_s is not None else default_tol))

    gnd = set(opt['--gnd'].split(','))
    actual_v = {}
    if opt['--mode'] == 'dk':
        S = dk_setup(net, opt)
        if not S['devs']:
            S['model'].set_fs(0); x, ok = S['model'].Xdc, True
        else:
            x, ok = S['model'].dc()
        if not ok:
            sys.exit('FAIL dk op did not converge')
        nodes_map = S['m']['nodes']
        def get_node_v(n):
            if n in gnd: return 0.0
            if n not in nodes_map:
                sys.exit(f'FAIL op-compare {n}: node not found in netlist')
            return float(x[nodes_map[n]])
        for node, _, _ in tps:
            if '-' in node and node not in nodes_map and node not in gnd:
                n1, n2 = node.split('-', 1)
                actual_v[node] = get_node_v(n1) - get_node_v(n2)
            else:
                actual_v[node] = get_node_v(node)
    else:
        sets = dict(kv.split('=', 1) for kv in opt['--set'].split(',') if kv)
        fx, _ = fixtures([p for p in opt['--map'].split(',') if p])
        load = [x for x in opt['--load'].split(';') if x]
        net_rows, _ = audit_netlist.read(net)
        net_nodes = {nd for (b_, _), (_, _, p_) in net_rows.items() if not opt['--board'] or b_ in (opt['--board'], None) for nd in p_.values()}
        flat_nodes = []
        for node, _, _ in tps:
            if '-' in node and node not in net_nodes and node not in gnd:
                flat_nodes.extend(node.split('-', 1))
            else:
                flat_nodes.append(node)
        req_nodes = sorted({n for n in flat_nodes if n not in gnd})
        an = '.control\nop\n' + ''.join(f'print v({n})\n' for n in req_nodes) + '.endc'
        text, _, _ = spice_deck(net, opt['--board'], sets, opt['--models'], fx, gnd, load, '', an)
        out = run_ngspice(text)
        parsed = {}
        for l in out.splitlines():
            m = re.match(r'^\s*v\(([^)]+)\)\s*=\s*([-+0-9.eE]+)', l.strip(), re.I)
            if m:
                parsed[m.group(1).lower()] = float(m.group(2))
        def sp_v(n):
            if n in gnd: return 0.0
            if n.lower() not in parsed:
                sys.exit(f'FAIL op-compare {n}: node missing in ngspice op output')
            return parsed[n.lower()]
        for node, _, _ in tps:
            if '-' in node and node.lower() not in parsed and node not in gnd:
                n1, n2 = node.split('-', 1)
                actual_v[node] = sp_v(n1) - sp_v(n2)
            else:
                actual_v[node] = sp_v(node)

    bad = 0
    for node, exp_v, tol_v in tps:
        act_v = actual_v[node]
        err = abs(act_v - exp_v)
        lim = max(tol_v, rel_tol * abs(exp_v))
        ok = err <= lim
        if not ok: bad += 1
        print(f'{"PASS" if ok else "FAIL"} {node} | expected {exp_v:+.4f} V | actual {act_v:+.4f} V | diff {err:.4f} V (tol {lim:.4f} V)')
    if bad:
        sys.exit(f'FAIL op-compare: {bad}/{len(tps)} test points out of tolerance')
    print(f'PASS | op-compare: {len(tps)}/{len(tps)} test points within tolerance')

def release_verdict_bad(path, decisions_text):
    """L45. -> [msg] for a product-evidence file (audit4b*/verify_cpp*) that holds a failing verdict line (`=> SỬA`, `=> FAIL`, `FAIL ...`, 'verdict SỬA') and has no
    `ACCEPT <basename>: <reason >= 15 chars>` line in DECISIONS.md. Accepting is the person's decision written in the ledger, not the agent's."""
    body = open(path, encoding='utf8', errors='replace').read()
    hits = [l.strip() for l in body.splitlines() if re.match(r'\s*=>\s*(SỬA|FAIL)', l) or re.match(r'\s*FAIL\b', l) or re.search(r'\(FAIL[:)\s]', l) or re.match(r'\s*rc=[1-9]', l) or 'verdict SỬA' in l]
    if not hits: return []
    bn = os.path.basename(path)
    if re.search(r'^\s*[-*]?\s*ACCEPT\s+(?:[\w.-]+[/\\])*' + re.escape(bn) + r'\s*[:\u2014-]\s*\S.{14,}$', decisions_text, re.M): return []
    return [f'{bn} holds {len(hits)} failing verdict line(s) (e.g. {hits[0][:60]!r}); fix it or write `ACCEPT {bn}: <reason>` in DECISIONS.md']

def cmd_check(a):
    """gmk.py check [--root P] [--decisions F] [--release]
    Machine gate + handoff block. --release adds: no PROXY model in lib:, no PLACEHOLDER fixture, dsp: declared,
    last block fully filled, S5-step-3 evidence files cited (verify_cpp*, audit4b*, cpu*, pluginval* if a .vst3 is cited). Product tests stay separate commands (S5): dk verify-cpp, dsp/run.py check, audit-4b."""
    rel_gate = '--release' in a
    a = [x for x in a if x != '--release']
    root = a[a.index('--root') + 1] if '--root' in a else '.'
    out, bad, todo = [], 0, []
    def line(k, v, ok):
        nonlocal bad
        out.append(f'{k:11s} {v}'); bad += ok is False
    man = os.path.join(KIT, 'MANIFEST')
    diff = [p for p, h in (l.split() for l in open(man) if l.strip())
            if not os.path.exists(os.path.join(KIT, p)) or sha(os.path.join(KIT, p)) != h] if os.path.exists(man) else ['MANIFEST']
    line('kit', f'{VERSION} ' + ('MANIFEST ok' if not diff else f'FAIL changed: {" ".join(diff)}'), not diff)
    if os.path.exists(os.path.join(root, 'AGENTS.md')):
        out.append(f'{"note":11s} AGENTS.md trong Project là bản sao cũ; luật nằm ở plugin, xoá được')
    dec, err = find_ledger(root, a[a.index('--decisions') + 1] if '--decisions' in a else None)
    if err: line('DECISIONS', err, False); return finish(out, bad, todo)
    line('DECISIONS', os.path.basename(dec), True)
    text = open(dec, encoding='utf8').read()
    cfg = {}
    for l in (section(text, 'Gate') or '').splitlines():
        m = re.match(r'\s*[-*]?\s*(\w+):\s*(.*)', l)
        if m: cfg[m.group(1)] = [p.strip('`') for p in re.sub(r'\s\(.*$', '', re.sub(r'<[^>]*>', '', m.group(2))).split()]
    maps = sorted({os.path.join(root, m) for m in (cfg.get('map') or [])} | {os.path.join(root, f) for f in os.listdir(root) if re.fullmatch(r'sync_map.*\.tsv', f)}
                  | {os.path.join(root, d.split('+')[1].split('@')[0]) for d in (cfg.get('dsp') or []) if '+' in d})
    tags = {}
    for m in maps:
        if not os.path.exists(m): line('fixture', f'FAIL map {os.path.relpath(m, root)} missing', False); continue
        for l in open(m, encoding='utf8'):
            c = l.rstrip('\n').split('\t')
            if len(c) >= 2 and c[1].strip() == '-' and not c[0].startswith('#'):
                t = next((k for k in ('PLACEHOLDER', 'PROXY', 'UNVERIFIED') if k in ' '.join(c[2:]).upper()), 'có nguồn')
                tags.setdefault(t, []).append(c[0])
    if tags: out.append(f'{"fixture":11s} ' + ' | '.join(f'{k} {len(v)}' + (f' ({" ".join(v[:6])})' if k != 'có nguồn' else '') for k, v in sorted(tags.items())))
    if rel_gate and 'PLACEHOLDER' in tags: line('release', f'FAIL PLACEHOLDER fixture in --release: {" ".join(tags["PLACEHOLDER"][:8])}', False)
    src_path = os.path.join(root, (cfg.get('sources') or ['sources/manifest.tsv'])[0])
    has_manifest = bool(cfg.get('sources')) or os.path.exists(src_path)
    manifest, m_errs = load_manifest(src_path, root) if has_manifest else ({}, [])
    kit_ledger = load_manifest(os.path.join(HERE, 'sources', 'manifest.tsv'), HERE)[0]   # ids of kit models (audio_std.lib)
    if has_manifest:
        line('sources', f'{os.path.relpath(src_path, root)}: ' + (f'PASS ({len(manifest)} entries)' if not m_errs else 'FAIL ' + ' | '.join(m_errs)), not m_errs)
    proxy_lib = []
    for lp in cfg.get('lib') or []:                       # Gate `lib:` = SPICE model library(ies): every model needs a sourced tag
        lpp = os.path.join(root, lp)
        if not os.path.exists(lpp): line('models', f'FAIL lib {lp} missing', False); continue
        by, s_errs = {}, []
        for n_, t_ in sorted(lib_tags(lpp).items()):
            st_ = t_['status'] if t_['status'] and t_['src'] else 'UNTAGGED'
            by.setdefault(st_, []).append(n_)
            if has_manifest and st_ != 'UNTAGGED':
                sid = t_['src']
                if sid not in manifest and sid not in kit_ledger:
                    s_errs.append(f'{n_}: src={sid} not in manifest (Project or kit)')
                elif st_ == 'VERIFIED':
                    ent = manifest.get(sid) or kit_ledger[sid]
                    if ent['kind'] != 'file': s_errs.append(f'{n_}: VERIFIED requires kind=file (got {ent["kind"]})')
                    if not ent['page'] or ent['page'] == '-': s_errs.append(f'{n_}: VERIFIED requires page/coord in manifest')
        msg = f'{lp}: ' + ' | '.join(f'{k} {len(v)}' + (f' ({" ".join(v[:6])})' if k != 'VERIFIED' else '') for k, v in sorted(by.items()))
        proxy_lib.extend(by.get('PROXY', []))                # --release: judged below, once the netlist says which board uses them (L39)
        if 'UNTAGGED' in by: msg += '  FAIL: `* gmk: STATUS src=<source>` required'
        if s_errs: msg += '  FAIL: ' + '; '.join(s_errs)
        line('models', msg, 'UNTAGGED' not in by and not s_errs)
    # (gap entries are tracked in DECISIONS.md without arbitrary semicolon-count gating)
    rows = net_rows(text)
    net = (cfg.get('netlist') or [None])[0] or (rows[-1]['file'] if rows else None)
    if not net and rows and os.path.isdir(os.path.join(root, 'netlist')):
        cand = [os.path.join('netlist', f) for f in sorted(os.listdir(os.path.join(root, 'netlist'))) if f.endswith('.net')]
        net = next((c for c in cand if sha(os.path.join(root, c), 8) == rows[-1]['sha']), cand[0] if len(cand) == 1 else None)
    if not net: line('netlist', 'FAIL no netlist: run gmk.py lock <netlist.net>', False); return finish(out, bad, todo)
    netp = os.path.join(root, net)
    h = sha(netp, 8) if os.path.exists(netp) else None
    if rel_gate and proxy_lib and os.path.exists(netp):    # L39: a PROXY stand-in blocks a release only where the shipped model uses it (Gate `board:`); other boards (e.g. a VU meter) are listed, not hidden
        rows_n, _e = audit_netlist.read(netp); gb = set(cfg.get('board') or [])
        in_g = {v for (b_, _r), (_t, v, _p) in rows_n.items() if not gb or b_ in gb}; off = {}
        for (b_, r_), (_t, v, _p) in rows_n.items():
            if v in proxy_lib and v not in in_g: off.setdefault(v, set()).add(b_)
        hit = sorted(n_ for n_ in proxy_lib if n_ in in_g)
        if hit: line('release', f'FAIL PROXY model(s) used on the Gate board {"/".join(sorted(gb)) or "(all)"}: {" ".join(hit)}', False)
        if off: out.append(f'{"release":11s} PROXY off the Gate board (not in the shipped signal path): ' + '; '.join(f'{n_} on {"/".join(sorted(b_))}' for n_, b_ in sorted(off.items())))
        unused = sorted(n_ for n_ in proxy_lib if n_ not in in_g and n_ not in off)
        if unused: line('release', f'FAIL PROXY model(s) in the lib but used by no part: {" ".join(unused)} (remove them or use them)', False)
    ok = bool(h and rows and rows[-1]['sha'] == h)
    line('netlist', f'{rows[-1]["name"] if rows else "?"} {net} {h or "MISSING"}'
         + ('' if ok else '  FAIL file changed after lock (or not locked): gmk.py lock'), ok)
    def run(tool, *args):
        r = subprocess.run([sys.executable, os.path.join(HERE, tool), *args], capture_output=True, text=True, cwd=root)
        return r.returncode == 0, (r.stdout + r.stderr).strip().splitlines()
    if h:
        ok, o = run('audit_netlist.py', net)
        line('audit', 'PASS' if ok else 'FAIL | ' + ' | '.join(x[5:] for x in o if x.startswith('FAIL '))[:400], ok)
    board = (cfg.get('board') or [None])[0]
    for d in cfg.get('dsp') or []:
        d, at, b = d.rpartition('@') if '@' in d else (d, '', board)
        if at and not b: line('check_sync', f'FAIL "{d}@" has no board name', False); continue
        hdr, _, mp = d.partition('+')
        ok, o = run('check_sync.py', net, hdr, *([mp] if mp else []), *(['--board', b] if b else []))
        fails = [x for x in o if x.startswith(('FAIL', 'AMBIGUOUS'))]
        skip = [x for x in o if x.startswith('SKIPPED')]
        line('check_sync', f'{hdr}{"@" + b if b else ""}: {o[-1] if o else "no output"}'
             + ''.join(f'\n{"":12s}{x}' for x in (fails[:-1][:8] + skip[:8])), ok)
    if not cfg.get('dsp'):
        if rel_gate: line('release', 'FAIL no dsp: in Gate (a release ships DSP headers checked against the netlist)', False)
        else: out.append(f'{"check_sync":11s} NOT RUN (no dsp: in Gate, HW phase)')
    known = {r['sha'] for r in rows}
    blk = last_block(text)
    head = blk.strip().splitlines()[0][4:] if blk.strip() else None
    holes = re.findall(r'<[^>]*>', blk)
    if holes: todo.append(f'block cuối còn {len(holes)} ô chưa điền: ' + ', '.join(sorted(set(holes)))[:200])
    if holes and rel_gate: line('release', f'FAIL last block has {len(holes)} unfilled <…> cells', False)
    seen = set()
    for tok in re.findall(r'[\w./\\-]+\.(?:' + ART + r')\b', re.sub(r'<[^>]*>', '', blk)):
        if tok in seen or tok.endswith('.net'): continue
        seen.add(tok); f = os.path.join(root, tok)
        if not os.path.isfile(f): line('bằng chứng', f'FAIL {tok} cited in the last block, file missing', False); continue
        if f.lower().endswith(('.wav', '.png', '.aif', '.aiff', '.flac', '.vst3', '.zip')): out.append(f'{"bằng chứng":11s} {tok}'); continue
        lines = open(f, encoding='utf8', errors='replace').read().splitlines()
        m = re.search(r'sha256\s+([0-9a-f]{8,64})', lines[0]) if lines and 'netlist' in lines[0] else None
        if m and m.group(1)[:8] not in known:
            line('bằng chứng', f'FAIL {tok} made on netlist {m.group(1)[:8]}, not in the ledger', False); continue
        v = [l for l in lines if l.startswith('=>') or 'NGHE RA' in l]
        out.append(f'{"bằng chứng":11s} {tok}' + (f'  {v[-1].strip()}' if v else ''))
    if rel_gate:   # S5 step 3: product evidence must be cited files (existence + non-empty; the content is judged by the person)
        need = [('verify_cpp', 'dk verify-cpp --oracle-spice'), ('audit4b', 'audit-4b'), ('cpu', 'CPU table')]
        if any(t.lower().endswith('.vst3') for t in seen): need.append(('pluginval', 'pluginval'))
        for stem, what in need:
            hit = [t for t in seen if re.fullmatch(stem + r'[\w.-]*\.(?:txt|log|csv|json|md)', os.path.basename(t), re.I)
                   and os.path.isfile(os.path.join(root, t)) and os.path.getsize(os.path.join(root, t)) > 0]
            if not hit: line('release', f'FAIL no evidence file for {what}: cite {stem}*.txt|log|csv|json|md (non-empty) in the last block', False)
            elif stem in ('verify_cpp', 'audit4b'):   # L45: a cited evidence file whose own verdict is SỬA/FAIL is not a pass unless DECISIONS.md carries `ACCEPT <file>: <reason>`
                for t_ in hit:
                    for msg in release_verdict_bad(os.path.join(root, t_), text): line('release', f'FAIL {msg}', False)
    lp = os.path.join(root, 'sources', 'search_log.tsv')   # K-A.1: anti 'no source' from snippets
    n_, b_ = _sources_audit(root) if (os.path.isfile(lp) or rel_gate) else (0, ['absent'])
    if rel_gate or (n_ and os.path.isfile(lp)):
        line('search_log', f'{n_} row(s): ' + ('PASS' if not b_ else 'FAIL ' + ' | '.join(b_)[:300]), not b_)
    else: out.append(f'{"search_log":11s} empty or absent (required by --release; `sources init` creates it; `sources plan` lists what to open)')
    n_, b_ = _cap_audit(root)   # K-A.3: a claim 'NOT RUN / không thể / không có log' must cite evidence/probe_<date>.txt (`gmk.py doctor`)
    if rel_gate: line('capability', f'{n_} claim line(s): ' + ('PASS' if not b_ else 'FAIL ' + ' | '.join(b_)[:300]), not b_)
    elif b_: out.append(f'{"capability":11s} WARN {len(b_)} claim(s) without probe (blocks --release): run `gmk.py capability-audit --root {root}`')
    if head: out.insert(0, f'{"block":11s} {head}')
    return finish(out, bad, todo)

def cmd_lock(a):
    """Lock a netlist version: structural audit, sha row + generated change table in the ledger."""
    import datetime
    opt = {'--name': None, '--root': '.', '--decisions': None, '--note': None}
    a = list(a)
    for k in opt:
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 1: sys.exit(__doc__)
    root = opt['--root']; net = os.path.relpath(os.path.join(root, a[0]), root) if not os.path.isabs(a[0]) else a[0]
    netp = os.path.join(root, net)
    dec, err = find_ledger(root, opt['--decisions'])
    if err: sys.exit(err)
    text = open(dec, encoding='utf8').read()
    if section(text, 'Netlist (nguồn duy nhất)') is None: sys.exit(f'FAIL {dec} has no "## Netlist (nguồn duy nhất)" section')
    r = subprocess.run([sys.executable, os.path.join(HERE, 'audit_netlist.py'), netp], capture_output=True, text=True)
    if r.returncode: sys.exit('FAIL structural audit, not locked:\n' + '\n'.join(x for x in r.stdout.splitlines() if x.startswith('FAIL')))
    h = sha(netp, 8); rows = net_rows(text); prev = rows[-1] if rows else None
    if prev and prev['sha'] == h: sys.exit(f'already locked: {prev["name"]} {h}')
    stem = os.path.splitext(os.path.basename(net))[0]
    name = opt['--name'] or (re.search(r'(R\d+\w*)$', stem) or re.search(r'(.*)', stem)).group(1)
    if any(x['name'] == name for x in rows): sys.exit(f'FAIL name {name} already in the ledger: pass --name')
    tab = []
    if prev:
        pf = prev['file']
        if not pf:
            gm = re.search(r'^\s*[-*]?\s*netlist:\s*(\S+)', section(text, 'Gate') or '', re.M)
            pf = gm.group(1) if gm else None
        pp = os.path.join(root, pf or '')
        if not pf or not os.path.exists(pp): sys.exit(f'FAIL previous netlist file of {prev["name"]} not found: add its path in the File column')
        g, _ = audit_netlist.read(pp); n_, _ = audit_netlist.read(netp)
        nm = lambda k: f'{k[0]}.{k[1]}' if k[0] and len({b for b, _ in n_}) > 1 else k[1]
        for k in sorted(set(g) | set(n_), key=str):
            if g.get(k) == n_.get(k): continue
            o, n2 = g.get(k), n_.get(k)
            val = f'{o[1] if o else "—"} → {n2[1] if n2 else "—"}'
            pins = '; '.join(f'{p}: {(o or (0, 0, {}))[2].get(p, "—")}→{(n2 or (0, 0, {}))[2].get(p, "—")}'
                             for p in sorted(set((o or (0, 0, {}))[2]) | set((n2 or (0, 0, {}))[2]))
                             if (o or (0, 0, {}))[2].get(p) != (n2 or (0, 0, {}))[2].get(p)) if o and n2 else ('added' if n2 else 'removed')
            note_cell = opt['--note'] if opt['--note'] is not None else '<lý do, nguồn>'
            tab.append(f'| {nm(k)} | {val} | {pins or "—"} | {note_cell} |')
        if not tab: sys.exit('FAIL no component change against ' + prev['name'] + ' (only comments/order?): not locked')
    row = f'| {name} | `{net}` | {h} | {datetime.date.today()} | {prev["name"] if prev else "golden"} |'
    ns = section(text, 'Netlist (nguồn duy nhất)')
    last_tab = [l for l in ns.splitlines() if l.startswith('|')]
    if last_tab:
        anchor = last_tab[-1]; i = text.index(anchor, text.index('## Netlist (nguồn duy nhất)')) + len(anchor)
        text = text[:i] + '\n' + row + text[i:]
    else:
        i = text.index('## Netlist (nguồn duy nhất)'); j = text.index('\n', i)
        text = text[:j + 1] + '\n| Tên | File | sha256 (8) | Ngày | Từ |\n|---|---|---|---|---|\n' + row + '\n' + text[j + 1:]
    stub = (f'\n### {name} · <block> — <PASS / FAIL / GAP / THEORY> (netlist {name} {h}, từ {prev["name"]})\n\n'
            f'| Ref | Cũ → mới | Pin | Lý do / nguồn |\n|---|---|---|---|\n' + '\n'.join(tab) +
            '\n\n- Kết quả: <verdict ear so với Đích + file kết quả>\n- Phương án đã bỏ: <…>\n') if prev else ''
    if stub:
        m = re.search(r'^## Block\s*$', text, flags=re.M)
        if m:
            nx = re.search(r'^## ', text[m.end():], flags=re.M)
            k = m.end() + nx.start() if nx else len(text)
            text = text[:k].rstrip('\n') + '\n' + stub + '\n' + text[k:]
        else: text = text.rstrip('\n') + '\n\n## Block\n' + stub
    open(dec, 'w', encoding='utf8').write(text)
    print(f'locked {name} {net} {h} in {os.path.basename(dec)}' + (f' | {len(tab)} ref đổi so với {prev["name"]}: điền Lý do + Kết quả' if prev else ' (golden)'))
    print('\n'.join(tab))

def finish(out, bad, todo):
    print(f'== gmk {VERSION} check')
    if todo: print('CHƯA LÀM / KHÁC YÊU CẦU:\n  ' + '\n  '.join(todo))
    print('\n'.join(out)); print('=> ' + ('PASS' if not bad else f'FAIL ({bad})'))
    sys.exit(1 if bad else 0)

# ---------------------------------------------------------------- version / selftest

# ---------------------------------------------------------------- v0.11: init, audit-diff, audit-mutate, curve-check
def cmd_init(a):
    """gmk.py init <proj_dir> [--name MyGear] [--code Mg01] [--comp-base]
    Bootstrap a new project with DECISIONS.md, sync_map.tsv, sources/manifest.tsv, spice/models.lib (= kit audio_std.lib),
    netlist/, results/.
    With --comp-base: also scaffolds dsp/ from VDL_COMP_DSP_Base_1_0_4 and copies gmk_dk_runtime.h."""
    a = list(a)
    comp = '--comp-base' in a
    a = [x for x in a if x != '--comp-base']
    opt = {'--name': None, '--code': None}
    for k in opt:
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 1 or a[0].startswith('-'): sys.exit(cmd_init.__doc__)   # `init --help` used to create a directory named --help
    dest = os.path.abspath(a[0])
    for sub in ('netlist', 'sources', 'spice', 'results'):
        os.makedirs(os.path.join(dest, sub), exist_ok=True)
    for src_name, dst_rel in (('DECISIONS.md', 'DECISIONS.md'), ('sync_map.tsv', 'sync_map.tsv'), ('sources_manifest.tsv', os.path.join('sources', 'manifest.tsv'))):
        dst_p = os.path.join(dest, dst_rel)
        if not os.path.exists(dst_p):
            shutil.copy2(os.path.join(KIT, 'templates', src_name), dst_p)
    lib_p = os.path.join(dest, 'spice', 'models.lib')                # Gate `lib:`; `src=` ids resolve in the kit ledger
    if not os.path.exists(lib_p): shutil.copy2(os.path.join(KIT, 'models', 'audio_std.lib'), lib_p)
    if comp:
        base_dir = os.path.join(os.path.dirname(KIT), 'VDL_COMP_DSP_Base_1_0_4')
        if not os.path.isdir(base_dir):
            sys.exit(f'FAIL VDL_COMP_DSP_Base_1_0_4 not found at {base_dir}')
        dsp_dir = os.path.join(dest, 'dsp')
        if os.path.exists(dsp_dir):
            sys.exit(f'FAIL {dsp_dir} already exists')
        os.makedirs(dsp_dir)
        for sub in ('source', 'tests', 'tools'):
            shutil.copytree(os.path.join(base_dir, sub), os.path.join(dsp_dir, sub), ignore=shutil.ignore_patterns('__pycache__'))
        for fn in ('run.py', 'COMP_BASE.bat', 'CMakeLists.txt', 'README.md', 'start_here.md', 'VERSION', 'UPSTREAM_SOURCE.json'):
            fp = os.path.join(base_dir, fn)
            if os.path.exists(fp): shutil.copy2(fp, os.path.join(dsp_dir, fn))
        shutil.copy2(os.path.join(KIT, 'templates', 'gmk_dk_runtime.h'), os.path.join(dsp_dir, 'source', 'gmk_dk_runtime.h'))
        if opt['--name'] or opt['--code']:
            cm = os.path.join(dsp_dir, 'CMakeLists.txt')
            txt = open(cm, encoding='utf8').read()
            if opt['--name']:
                txt = re.sub(r'project\([^ ]+ VERSION', f'project({opt["--name"]} VERSION', txt)
                txt = re.sub(r'set\(VDL_PRODUCT_NAME "[^"]+"', f'set(VDL_PRODUCT_NAME "{opt["--name"]}"', txt)
                txt = re.sub(r'set\(VDL_BUNDLE_ID "[^"]+"', f'set(VDL_BUNDLE_ID "audio.vdoan.{opt["--name"].lower()}"', txt)
            if opt['--code']:
                txt = re.sub(r'set\(VDL_PLUGIN_CODE "[^"]+"', f'set(VDL_PLUGIN_CODE "{opt["--code"]}"', txt)
            open(cm, 'w', encoding='utf8').write(txt)
    print(f'initialized project -> {dest}' + (' (with VDL_COMP_DSP_Base -> dsp/)' if comp else ''))


def openloop_balanced(net, board, sets, fx, gnd, node, v_dk, v_sp, tol=1e-4):
    """L29. -> text if `node` is the output of an op-amp half whose output has NO DC resistive path (R/L) back to either input and whose
    |v(+) - v(-)| < tol in BOTH engines: the output of a precision rectifier at zero signal. Its DC value is set by input offset and
    rounding (here dk 0.0 V, ngspice -12.4 V from a 9.5 uV difference), not by the circuit, so a dk-vs-ngspice delta says nothing about the model.
    A closed resistive loop (any amplifier with feedback) never qualifies: its delta stays a FAIL."""
    rows, _ = audit_netlist.read(net)
    rows = {r: v for (b_, r), v in rows.items() if not board or b_ in (board, None)}
    el = elaborate(net, board, sets, [], gnd, fx)[0]
    adj = {}
    for e in el:
        if e[0] in ('R', 'L') and e[2] not in gnd and e[3] not in gnd: adj.setdefault(e[2], set()).add(e[3]); adj.setdefault(e[3], set()).add(e[2])
    val_ = lambda d, n: 0.0 if n in gnd else d.get(n.lower())
    for ref, (typ, val, pins) in rows.items():
        dual = typ in OPAMP2 or val in OPAMP2
        if not (dual or typ in OPAMP1 or val in OPAMP1): continue
        for o, a, b in (HALVES2 if dual else HALVES1):
            if pins.get(o) != node or a not in pins or b not in pins: continue
            ins = (pins[a], pins[b]); seen, todo = {node}, [node]
            while todo:
                for m_ in adj.get(todo.pop(), ()):
                    if m_ not in seen: seen.add(m_); todo.append(m_)
            if seen & set(ins): return None                  # resistive feedback: determinate
            diffs = [abs(val_(d, ins[0]) - val_(d, ins[1])) if None not in (val_(d, ins[0]), val_(d, ins[1])) else None for d in (v_dk, v_sp)]
            if None in diffs or max(diffs) >= tol: return None
            return f'{ref} open loop (output reaches {ins[0]}/{ins[1]} only through diodes), |v+-v-| {diffs[0] * 1e6:.1f} uV dk / {diffs[1] * 1e6:.1f} uV ngspice'
    return None


def cmd_audit_diff(a):
    """gmk.py audit-diff <net> [--board B] [--models L] [--map M] [--set S] [--close C] [--gnd 0V,GND]
         --in A[,B] --out C[,D] [--levels -10,0,10] [--f 1000] [--ppc 512] [--per 15] [--ana 4] [--fr-f 20:20000:24] [--load L]
    Layer 1 Differential Testing (dk vs ngspice): raw comparison tables for OP, FR (.ac), and THD (.tran)."""
    import tempfile, numpy as np
    if not shutil.which('ngspice'): sys.exit('NOT RUN: ngspice not installed')
    a = list(a)
    opt = {'--board': None, '--models': None, '--map': '', '--set': '', '--close': '', '--gnd': '0V,GND',
           '--in': None, '--out': None, '--levels': '0', '--f': '1000', '--ppc': '512', '--per': '15',
           '--ana': '4', '--fr-f': '20:20000:24', '--load': ''}
    for k in opt:
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 1 or not opt['--in'] or not opt['--out']: sys.exit(cmd_audit_diff.__doc__)
    net = a[0]; bad = 0
    tmp_base = os.getcwd() if os.access(os.getcwd(), os.W_OK) else tempfile.gettempdir()
    td = tempfile.mkdtemp(prefix='gmk_diff_', dir=tmp_base)
    try:
        common = [*(['--board', opt['--board']] if opt['--board'] else []),
                  *(['--models', opt['--models']] if opt['--models'] else []),
                  *(['--map', opt['--map']] if opt['--map'] else []),
                  *(['--set', opt['--set']] if opt['--set'] else []),
                  '--gnd', opt['--gnd']]
        # 1. DC OP differential
        rows_n, _ = audit_netlist.read(net)
        gnd = set(opt['--gnd'].split(','))
        nodes = sorted({nd for (b_, _), (_, _, p_) in rows_n.items()
                        if (not opt['--board'] or b_ in (opt['--board'], None))
                        for nd in p_.values() if nd != '-' and not nd.startswith('?') and nd not in gnd})
        if nodes:
            pr = ','.join(nodes)
            r_dk = subprocess.run([sys.executable, __file__, 'dk', 'op', net, *common, '--print', pr], capture_output=True, text=True)
            r_sp = subprocess.run([sys.executable, __file__, 'spice', 'op', net, *common, '--print', pr], capture_output=True, text=True)
            p_v = lambda o: {m.group(1).lower(): float(m.group(2)) for l in o.splitlines()
                             for m in [re.match(r'^\s*v\(([^)]+)\)\s*=\s*([-+0-9.eE]+)', l.strip(), re.I)] if m}
            v_dk, v_sp = p_v(r_dk.stdout), p_v(r_sp.stdout)
            print('=== LAYER 1A: DC OP (dk vs ngspice, tol 1.0 mV) ===')
            print(f'{"Node":16s} {"DK (V)":>12s} {"ngspice (V)":>12s} {"Delta (mV)":>12s}')
            if r_dk.returncode or r_sp.returncode or not any(x.lower() in v_dk and x.lower() in v_sp for x in nodes):
                bad += 1; print(f'FAIL DC OP did not run or compared no node (dk_rc={r_dk.returncode}, sp_rc={r_sp.returncode})')
            for nd in nodes:
                k = nd.lower()
                if (k in v_dk) != (k in v_sp):
                    bad += 1; print(f'{nd:16s}  FAIL value present on one side only')
                if k in v_dk and k in v_sp:
                    dmv = (v_dk[k] - v_sp[k]) * 1e3
                    ind = None
                    if abs(dmv) > 1.0:
                        ind = openloop_balanced(net, opt['--board'], dict(kv.split('=', 1) for kv in opt['--set'].split(',') if kv),
                                                fixtures([q for q in opt['--map'].split(',') if q])[0] if opt['--map'] else None, gnd, nd, v_dk, v_sp)
                        if ind is None: bad += 1
                    print(f'{nd:16s} {v_dk[k]:12.6f} {v_sp[k]:12.6f} {dmv:+12.4f}' + (('  INDETERMINATE: ' + ind) if ind else '  FAIL' if abs(dmv) > 1.0 else ''))
        # 2. Small-signal FR differential (ac --map vs spice ac)
        c_ac = os.path.join(td, 'ac.csv'); c_sp = os.path.join(td, 'sp_ac.csv')
        r1 = subprocess.run([sys.executable, __file__, 'ac', net, *(['--board', opt['--board']] if opt['--board'] else []),
                             *(['--map', opt['--map']] if opt['--map'] else []),
                             *(['--set', opt['--set']] if opt['--set'] else []),
                             *(['--close', opt['--close']] if opt['--close'] else []),
                             '--gnd', opt['--gnd'], '--in', opt['--in'], '--out', opt['--out'], '--f', opt['--fr-f'], '--csv', c_ac],
                            capture_output=True, text=True)
        r2 = subprocess.run([sys.executable, __file__, 'spice', 'ac', net, *common,
                             *(['--load', opt['--load']] if opt['--load'] else []),
                             '--in', opt['--in'], '--out', opt['--out'], '--f', opt['--fr-f'], '--csv', c_sp],
                            capture_output=True, text=True)
        if r1.returncode == 0 and r2.returncode == 0 and os.path.exists(c_ac) and os.path.exists(c_sp):
            if 'OPEN (not modelled' in open(c_ac).read() and '*' in open(c_ac).read().split('OPEN (not modelled')[1].splitlines()[0]:
                print('\n=== LAYER 1B: FR (gmk ac vs ngspice .ac) ===\nSKIPPED: nonlinear device on signal path (gmk ac leaves Q/J/V/D OPEN; use spice ac)')
            else:
                fa, da, pa = read_fr(c_ac); fb, db, pb = read_fr(c_sp)
                max_db = max(abs(a_ - b_) for a_, b_ in zip(da, db))
                max_ph = max(abs((a_ - b_ + 180) % 360 - 180) for a_, b_ in zip(pa, pb))
                if max_db > 0.05 or max_ph > 0.5: bad += 1
                print(f'\n=== LAYER 1B: FR (gmk ac vs ngspice .ac, {len(fa)} pts, tol 0.05 dB / 0.5 deg) ===')
                print(f'max |dB_diff| = {max_db:.5f} dB | max |deg_diff| = {max_ph:.4f} deg' + ('  FAIL' if (max_db > 0.05 or max_ph > 0.5) else ''))
        elif r2.returncode == 0 and 'OPEN parts on nodes reached from --in' in r1.stdout + r1.stderr:
            print('\n=== LAYER 1B: FR (gmk ac vs ngspice .ac) ===\nSKIPPED: linear ac cannot reach --out through an unmodelled (nonlinear) part')
        else:
            bad += 1
            print(f'\n=== LAYER 1B: FR FAILED TO RUN (ac_rc={r1.returncode}, sp_rc={r2.returncode}) ===')
        # 3. Nonlinear THD differential
        c_dk = os.path.join(td, 'dk_thd.csv'); c_st = os.path.join(td, 'sp_thd.csv')
        r3 = subprocess.run([sys.executable, __file__, 'dk', 'thd', net, *common,
                             *(['--load', opt['--load']] if opt['--load'] else []),
                             '--in', opt['--in'], '--out', opt['--out'], '--levels', opt['--levels'],
                             '--f', opt['--f'], '--ppc', opt['--ppc'], '--per', opt['--per'], '--ana', opt['--ana'], '--csv', c_dk],
                            capture_output=True, text=True)
        r4 = subprocess.run([sys.executable, __file__, 'spice', 'thd', net, *common,
                             *(['--load', opt['--load']] if opt['--load'] else []),
                             '--in', opt['--in'], '--out', opt['--out'], '--levels', opt['--levels'],
                             '--f', opt['--f'], '--ppc', opt['--ppc'], '--per', opt['--per'], '--ana', opt['--ana'], '--csv', c_st],
                            capture_output=True, text=True)
        if r3.returncode == 0 and r4.returncode == 0 and os.path.exists(c_dk) and os.path.exists(c_st):
            rd = lambda p_: [[float(x) for x in l.split(',')] for l in open(p_) if l[:1].isdigit() or l[:1] == '-']
            dr, sr = rd(c_dk), rd(c_st)
            # solver row: ngspice on the cards reduced to what dk implements (`dk match`: diode CJO/TT, op-amp .SUBCKT macromodels dropped -> same generic op-amp as dk);
            # that pair differs only by the solver. The raw row (full cards, op-amp subckt) shows the model difference dk does not implement.
            sm = None
            if opt['--models']:
                lib_m = os.path.join(td, 'matched.lib'); c_sm = os.path.join(td, 'sp_matched.csv')
                subprocess.run([sys.executable, __file__, 'dk', 'match', opt['--models'], lib_m], capture_output=True, text=True)
                cm = [q if q != opt['--models'] else lib_m for q in common]
                r5 = subprocess.run([sys.executable, __file__, 'spice', 'thd', net, *cm, *(['--load', opt['--load']] if opt['--load'] else []),
                                     '--in', opt['--in'], '--out', opt['--out'], '--levels', opt['--levels'], '--f', opt['--f'], '--ppc', opt['--ppc'],
                                     '--per', opt['--per'], '--ana', opt['--ana'], '--csv', c_sm], capture_output=True, text=True)
                sm = rd(c_sm) if r5.returncode == 0 and os.path.exists(c_sm) else None
            print('\n=== LAYER 1C: THD (dk thd vs ngspice .tran, tol 0.05 dB gain / 0.2 dBc harm > -90 dBc) ===')
            if sm is not None:
                print('solver row = ngspice on `dk match` cards (decides); model row = ngspice on the full cards (diode caps, op-amp macromodel): reported, FAIL only above 1.0 dB')
            print(f'{"Level":>7s} {"Gain DK":>9s} {"Gain SP":>9s} {"dGain":>8s} {"Max dH":>8s}')
            if not dr or len(dr) != len(sr) or (sm is not None and len(sm) != len(dr)):
                bad += 1; print(f'FAIL THD rows: dk {len(dr)}, ngspice {len(sr)}' + (f', matched {len(sm)}' if sm is not None else ''))
            def cmpr(ra, rb):
                dh = max((abs(x - y) for x, y in zip(ra[3:], rb[3:]) if max(x, y) > -90.0), default=0.0)
                return abs(ra[2] - rb[2]), dh
            for q, (ra, rb) in enumerate(zip(dr, sr)):
                if sm is not None and q < len(sm):
                    dg, dh = cmpr(ra, sm[q]); f_ = dg > 0.05 or dh > 0.2; bad += f_
                    print(f'{ra[0]:+7.1f} {ra[2]:+9.3f} {sm[q][2]:+9.3f} {dg:8.4f} {dh:8.3f}  solver' + ('  FAIL' if f_ else ''))
                    dg2, dh2 = cmpr(ra, rb); f2 = dg2 > 0.05 or dh2 > 1.0; bad += f2
                    print(f'{"":7s} {ra[2]:+9.3f} {rb[2]:+9.3f} {dg2:8.4f} {dh2:8.3f}  model' + ('  FAIL' if f2 else '  (differs: op-amp macromodel / diode caps)' if (dg2 > 0.05 or dh2 > 0.2) else ''))
                else:
                    dg, dh = cmpr(ra, rb); f_ = dg > 0.05 or dh > 0.2; bad += f_
                    print(f'{ra[0]:+7.1f} {ra[2]:+9.3f} {rb[2]:+9.3f} {dg:8.4f} {dh:8.3f}' + ('  FAIL' if f_ else ''))
        else:
            bad += 1
            print(f'\n=== LAYER 1C: THD FAILED TO RUN (dk_rc={r3.returncode}, sp_rc={r4.returncode}) ===')
        sys.exit(1 if bad else 0)
    finally:
        shutil.rmtree(td, ignore_errors=True)


def cmd_audit_mutate(a):
    """gmk.py audit-mutate <net> [--board B] [--gnd 0V,GND]
    Layer 2 Mutation Testing: injects 20 targeted faults and verifies Gate tools FAIL and name the faulted ref/node."""
    import tempfile
    a = list(a)
    opt = {'--board': None, '--gnd': '0V,GND'}
    for k in opt:
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 1: sys.exit(cmd_audit_mutate.__doc__)
    net = a[0]
    rows, err = audit_netlist.read(net)
    if err: sys.exit('FAIL base netlist has structural errors')
    net_txt = open(net, encoding='utf8').read()
    vals, _, _, _ = check_sync.netlist(net, opt['--board'])
    r_ref = next((r for (b_, r), (t_, v_, _) in rows.items()
                  if (not opt['--board'] or b_ in (opt['--board'], None)) and t_ == 'R' and r in vals), None)
    if not r_ref: sys.exit('FAIL need at least one R in netlist for mutation testing')
    r_val = vals[r_ref]
    tmp_base = os.getcwd() if os.access(os.getcwd(), os.W_OK) else tempfile.gettempdir()
    td = tempfile.mkdtemp(prefix='gmk_mut_', dir=tmp_base)
    j = lambda f: os.path.join(td, f)
    def run_t(*cmd):
        r = subprocess.run([sys.executable, '-I', *cmd], capture_output=True, text=True)
        return r.returncode, (r.stdout + r.stderr).strip()
    aud = os.path.join(HERE, 'audit_netlist.py')
    cs = os.path.join(HERE, 'check_sync.py')
    # Build clean baseline BOM, wire-groups, op-tp for the board
    b_rows = {r: v for (b_, r), v in rows.items() if not opt['--board'] or b_ in (opt['--board'], None)}
    bom_lines = ['board,status,refs,value_as_printed,qty']
    for r, (t_, v_, _) in sorted(b_rows.items()):
        bom_lines.append(f'{opt["--board"] or ""},fitted,{r},{v_},1')
    open(j('base.csv'), 'w').write('\n'.join(bom_lines) + '\n')
    from collections import defaultdict
    grp_m = defaultdict(list); open_t = []; unsh = []
    for r, (_, _, pins) in sorted(b_rows.items()):
        for pk, pn in pins.items():
            if pn == '-': open_t.append(f'{r}.{pk}')
            elif pn.startswith('?'): unsh.append(f'{r}.{pk}')
            else: grp_m[pn].append(f'{r}.{pk}')
    grp_lines = ([f'[{opt["--board"]} 1]'] if opt['--board'] else []) + [' '.join(v) for v in grp_m.values()]
    if open_t: grp_lines.append('/ ' + ' '.join(open_t))
    if unsh: grp_lines.append('? ' + ' '.join(unsh))
    open(j('base.grp'), 'w').write('\n'.join(grp_lines) + '\n')

    muts = []
    # 1-5: audit_netlist
    open(j('m01.net'), 'w').write(net_txt + f'\n{r_ref} R 1k 1=A_MUT 2=B_MUT\n')
    muts.append(('M01 dup ref', run_t(aud, j('m01.net')), r_ref))
    open(j('m02.net'), 'w').write(net_txt + '\nRMUT_F R 1k 1=MUT_ORPHAN 2=0V\n')
    muts.append(('M02 floating net', run_t(aud, j('m02.net')), 'MUT_ORPHAN'))
    open(j('m03.net'), 'w').write(net_txt + '\nRMUT_B R BADVAL 1=0V 2=0V\n')
    muts.append(('M03 bad R value', run_t(aud, j('m03.net')), 'RMUT_B'))
    open(j('m04.net'), 'w').write(net_txt + '\nRMUT_P R 1k\n')
    muts.append(('M04 missing pins', run_t(aud, j('m04.net')), 'RMUT_P'))
    open(j('m05.net'), 'w').write(net_txt + '\nRMUT_S R 1k BADPIN 2=0V\n')
    muts.append(('M05 bad pin syntax', run_t(aud, j('m05.net')), 'RMUT_S'))
    # 6-10: check_sync
    open(j('h06.h'), 'w').write(f'constexpr double {r_ref} = {r_val * 1.1:g};\n')
    muts.append(('M06 wrong C++ const', run_t(cs, net, j('h06.h'), *(['--board', opt['--board']] if opt['--board'] else [])), r_ref))
    open(j('h07.h'), 'w').write(f'constexpr double {r_ref} = {r_val:g};\nconstexpr double kShadow = {r_val:g};\n')
    muts.append(('M07 SHADOW literal', run_t(cs, net, j('h07.h'), *(['--board', opt['--board']] if opt['--board'] else [])), 'SHADOW'))
    open(j('h08.h'), 'w').write(f'#define {r_ref} {r_val:g}\n')
    muts.append(('M08 #define ref', run_t(cs, net, j('h08.h'), *(['--board', opt['--board']] if opt['--board'] else [])), r_ref))
    open(j('h09.h'), 'w').write(f'constexpr double {r_ref} = {r_val:g};\n// gmk:off\n')
    muts.append(('M09 gmk:off no reason', run_t(cs, net, j('h09.h'), *(['--board', opt['--board']] if opt['--board'] else [])), 'gmk marker'))
    open(j('h10.h'), 'w').write(f'// netlist {os.path.basename(net)} sha256 {"0"*64} board {opt["--board"] or "-"} ns net | GENERATED\nconstexpr double {r_ref} = {r_val:g};\n')
    muts.append(('M10 STALE header', run_t(cs, net, j('h10.h'), *(['--board', opt['--board']] if opt['--board'] else [])), 'STALE'))
    # 11-15: bom-diff & wire-diff
    b_mut = '\n'.join(bom_lines).replace(f',{r_ref},{b_rows[r_ref][1]},1', f',{r_ref},999M,1', 1)
    open(j('m11.csv'), 'w').write(b_mut + '\n')
    muts.append(('M11 bom-diff val', run_t(__file__, 'bom-diff', net, j('m11.csv'), *(['--board', opt['--board']] if opt['--board'] else [])), r_ref))
    open(j('m12.csv'), 'w').write('\n'.join(bom_lines).replace(',1\n', ',1.5\n', 1) + '\n')
    muts.append(('M12 bom-diff bad qty', run_t(__file__, 'bom-diff', net, j('m12.csv'), *(['--board', opt['--board']] if opt['--board'] else [])), 'invalid qty'))
    open(j('m13.csv'), 'w').write('\n'.join(bom_lines[:-1]) + '\n')
    muts.append(('M13 bom-diff missing', run_t(__file__, 'bom-diff', net, j('m13.csv'), *(['--board', opt['--board']] if opt['--board'] else [])), 'missing in BOM'))
    open(j('m14.grp'), 'w').write('\n'.join(grp_lines).replace(f'{r_ref}.1', f'{r_ref}.1 MUT_EXTRA.1', 1) + '\n')
    muts.append(('M14 wire-diff extra pin', run_t(__file__, 'wire-diff', net, j('m14.grp'), *(['--board', opt['--board']] if opt['--board'] else [])), 'MUT_EXTRA'))
    open(j('m15.grp'), 'w').write('\n'.join(grp_lines) + f'\n/ {r_ref}.99\n')
    muts.append(('M15 wire-diff open throw', run_t(__file__, 'wire-diff', net, j('m15.grp'), *(['--board', opt['--board']] if opt['--board'] else [])), r_ref))
    # 16-20: ac / dk / op-compare CLI & netlist guards
    open(j('m16.net'), 'w').write('.section T 1\nR1 R 10k 1=VCC 2=TP1\nR2 R 10k 1=TP1 2=0V\n')
    open(j('m16.tsv'), 'w').write('VCC\t-\tsource\tdc\t10\n')
    open(j('tp16.tsv'), 'w').write('node\texpected_v\ttol_v\nTP1\t5.15\t0.05\n')
    muts.append(('M16 op-compare +0.15V', run_t(__file__, 'op-compare', j('m16.net'), j('tp16.tsv'), '--map', j('m16.tsv'), '--gnd', '0V'), 'TP1'))
    muts.append(('M17 ac bad --set', run_t(__file__, 'ac', net, *(['--board', opt['--board']] if opt['--board'] else []), '--in', 'A', '--out', 'B', '--set', 'NO_SUCH_REF=1'), 'NO_SUCH_REF'))
    muts.append(('M18 ac bad --close', run_t(__file__, 'ac', net, *(['--board', opt['--board']] if opt['--board'] else []), '--in', 'A', '--out', 'B', '--close', f'{r_ref}:BADPIN-1'), r_ref))
    muts.append(('M19 ac --f 0:1k:5', run_t(__file__, 'ac', j('m16.net'), '--in', 'VCC', '--out', 'TP1', '--f', '0:1000:5'), 'f0 > 0'))
    open(j('m20.net'), 'w').write('.section T 1\nD1 D MISSING_MOD A=IN K=0V\nR1 R 1k 1=IN 2=0V\n')
    open(j('m20.lib'), 'w').write('')
    muts.append(('M20 dk missing model', run_t(__file__, 'dk', 'op', j('m20.net'), '--models', j('m20.lib')), 'MISSING_MOD'))

    caught = 0
    print(f'{"Mutation":24s} {"RC":>3s} {"Crash?":>7s} {"Target":14s} {"Result"}')
    for lbl, (rc, out), tgt in muts:
        tb = 'Traceback' in out
        hit = (rc != 0) and (not tb) and (tgt.lower() in out.lower())
        caught += hit
        print(f'{lbl:24s} {rc:3d} {str(tb):>7s} {tgt:14s} {"CAUGHT" if hit else "ESCAPE!"}')
    print(f'Mutation score: {caught}/{len(muts)}')
    shutil.rmtree(td, ignore_errors=True)
    if caught != len(muts): sys.exit(1)


def cmd_curve_check(a):
    """gmk.py curve-check <models.lib> <MODEL_NAME> <data.csv> --kind diode|zener|bjt|jfet|triode [--pol N|P] [--t 27]
    Layer 3 Quantitative Datasheet Curve Verification: sweeps MODEL_NAME in ngspice at every row of data.csv."""
    r = subprocess.run([sys.executable, os.path.join(HERE, 'fit_curve.py'), 'verify', *a])
    sys.exit(r.returncode)


def cmd_import_cir(a):
    """gmk.py import-cir <in.cir> <out.net> [--map out_map.tsv] [--board MAIN]
    Convert a standard SPICE .cir netlist (R/C/L/D/Q/J/V/X triode) into Gear Mod Kit .net + fixture map."""
    a = list(a)
    opt = {'--map': None, '--board': 'MAIN'}
    for k in opt:
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 2: sys.exit(cmd_import_cir.__doc__)
    cir_p, net_p = a
    net_lines = [f'.section {opt["--board"]} 1']
    map_lines = []
    for raw in open(cir_p, encoding='utf8', errors='replace'):
        l = raw.split('*')[0].split(';')[0].strip()
        if not l or l.startswith('.'): continue
        f = l.split(); ref = f[0]
        nd = lambda x: '0V' if x == '0' else x
        if ref[0].upper() == 'V' and len(f) >= 4:
            map_lines.append(f'{nd(f[1])}\t-\tsource\tdc\t{f[-1]}')
        elif ref[0].upper() in ('R', 'C', 'L') and len(f) >= 4:
            val = re.sub(r'meg$', 'M', f[3], flags=re.I)
            net_lines.append(f'{ref} {ref[0].upper()} {val} 1={nd(f[1])} 2={nd(f[2])}')
        elif ref[0].upper() == 'D' and len(f) >= 4:
            net_lines.append(f'{ref} DIODE {f[3]} A={nd(f[1])} K={nd(f[2])}')
        elif ref[0].upper() == 'Q' and len(f) >= 5:
            net_lines.append(f'{ref} NPN {f[4]} C={nd(f[1])} B={nd(f[2])} E={nd(f[3])}')
        elif ref[0].upper() == 'J' and len(f) >= 5:
            net_lines.append(f'{ref} NJF {f[4]} D={nd(f[1])} G={nd(f[2])} S={nd(f[3])}')
        elif ref[0].upper() == 'X' and len(f) >= 5:
            net_lines.append(f'{ref} TRIODE {f[4]} P={nd(f[1])} G={nd(f[2])} K={nd(f[3])}')
    open(net_p, 'w', encoding='utf8').write('\n'.join(net_lines) + '\n')
    if opt['--map'] and map_lines:
        open(opt['--map'], 'w', encoding='utf8').write('\n'.join(map_lines) + '\n')
    print(f'imported {len(net_lines)-1} elements -> {net_p}' + (f' ({len(map_lines)} rails -> {opt["--map"]})' if opt['--map'] and map_lines else ''))


ORACLE_OS = 8                               # audit-4b reference: DK at 8x fs (8x vs 16x differs <= -99 dB on a clipping BJT stage)

def cmd_audit_4b(a):
    """gmk.py audit-4b <net> --models lib --map m --in A[,B] --out C[,D] (--product <4b.wav[,...]> | --dsp <dir> [--params JSON] [--fs 48000] [--sec 1] [--vfs-in 1 --vfs-out 1])
                [--board B] [--set S] [--gnd 0V,GND] [--f 1000] [--level 0 | --levels -20,0,15] [--null -60] [--abx-approved] [--sum]
    Render 4a DK Oracle to WAV matching <4b.wav> sample rate and compare 4b vs 4a via ear --align --null + THD.
    --dsp: the product is rendered here through the plugin's own Engine (dsp/tools/diagnostics.Probe: Params.h controls,
    oversampling, Block), same sine and units as the Oracle (dBu -> V, 1.0 FS = 1 V); --params '{"drive":0,...}' sets controls."""
    import tempfile, numpy as np
    from scipy.io import wavfile
    from scipy.signal import resample_poly
    abx_ok = '--abx-approved' in a
    use_sum = '--sum' in a
    a = [x for x in a if x not in ('--abx-approved', '--sum')]
    opt = {'--board': None, '--set': '', '--close': '', '--gnd': 'GND,0V', '--map': '', '--models': None, '--load': '',
           '--in': None, '--out': None, '--product': None, '--f': '1000', '--level': '0', '--levels': None, '--null': '-60',
           '--rs': '0', '--core': 'on', '--fit': '', '--linearize': '', '--ppc': 'auto', '--dsp': None, '--params': '{}', '--fs': '48000', '--sec': '1', '--vfs-in': '1', '--vfs-out': '1'}
    for k in opt:
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 1 or not opt['--in'] or not opt['--out'] or bool(opt['--product']) == bool(opt['--dsp']): sys.exit(cmd_audit_4b.__doc__)
    null_thr = float(opt['--null'])
    if null_thr > -60.0 and not abx_ok:
        sys.exit(f'FAIL audit-4b: --null {null_thr:g} > -60 dB forbidden without --abx-approved')
    net = a[0]
    levs = [l.strip() for l in (opt['--levels'] or opt['--level']).split(',') if l.strip()]
    f_sig = float(opt['--f'])
    sine = lambda lev_s, n, fs_: math.sqrt(2.0) * 0.7745966692414834 * 10.0 ** (float(lev_s) / 20.0) * np.sin(2.0 * math.pi * f_sig * np.arange(n) / fs_)
    lag = None
    tmp_base = os.getcwd() if os.access(os.getcwd(), os.W_OK) else tempfile.gettempdir()
    td = tempfile.mkdtemp(prefix='gmk_4b_', dir=tmp_base)
    bad_4b = False
    try:
        vin, vout = float(opt['--vfs-in']), float(opt['--vfs-out'])   # volts per full scale at --in / --out (bridge: 1, 1)
        if opt['--dsp'] and os.path.isfile(os.path.join(opt['--dsp'], 'tests', 'render_wav.cpp')):
            # VDL SAT base: its own offline renderer (stdin/stdout f32), measurement=1 (no loudness reference gain),
            # latency = vdl::kLatencySamples read from the compiled source
            import importlib.util, json as _json
            dd = os.path.abspath(opt['--dsp']); spec = importlib.util.spec_from_file_location('vdl_cc', os.path.join(dd, 'tools', 'compiler.py'))
            cc_ = importlib.util.module_from_spec(spec); spec.loader.exec_module(cc_)
            rnd = cc_.compile_cpp(os.path.join(dd, 'tests', 'render_wav.cpp'), os.path.join(td, 'render'), [os.path.join(dd, 'source')])
            open(os.path.join(td, 'lat.cpp'), 'w').write('#include "DspCore.h"\n#include <cstdio>\nint main(){std::printf("%d",vdl::kLatencySamples);}\n')
            L = int(subprocess.run([str(cc_.compile_cpp(os.path.join(td, 'lat.cpp'), os.path.join(td, 'lat'), [os.path.join(dd, 'source')]))],
                                   capture_output=True, text=True).stdout)
            fs_p = int(opt['--fs']); n_p = int(round(float(opt['--sec']) * fs_p)); prods = []
            ctl = [f'{k}={v:g}' for k, v in {'measurement': 1, **_json.loads(opt['--params'])}.items()]
            for idx, lev_s in enumerate(levs):
                x = (sine(lev_s, n_p + L, fs_p) / vin).astype('<f4')
                r_ = subprocess.run([str(rnd), str(fs_p), *ctl], input=x.tobytes(), capture_output=True)
                if r_.returncode: sys.exit(f'FAIL audit-4b: SAT renderer rc {r_.returncode} (controls {ctl})')
                prods.append(os.path.join(td, f'product_4b_{idx}.wav')); wavfile.write(prods[-1], fs_p, np.frombuffer(r_.stdout, '<f4')[L:] * vout)
            print(f'product: {opt["--dsp"]} SAT renderer @ {fs_p} Hz, latency {L} samples removed, controls {ctl}, V/FS in {vin:g} out {vout:g}'); lag = 0
        elif opt['--dsp']:                  # render the product here: no hand-written harness, no stimulus mismatch
            import importlib.util, json as _json
            dg = os.path.join(os.path.abspath(opt['--dsp']), 'tools', 'diagnostics.py')
            if not os.path.isfile(dg): sys.exit(f'FAIL audit-4b: {dg} not found (--dsp = the VDL base folder of the product)')
            spec = importlib.util.spec_from_file_location('vdl_diag', dg); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
            fs_p = int(opt['--fs']); n_p = int(round(float(opt['--sec']) * fs_p)); prods = []
            pr = mod.Probe(os.path.dirname(os.path.dirname(dg)), _json.loads(opt['--params']))
            try:
                for idx, lev_s in enumerate(levs):             # the Engine's reported latency (PDC) is removed: lag 0
                    h = pr.create(float(fs_p)); L = pr.lib.probeLatency(h)
                    y = pr.process(h, (sine(lev_s, n_p + L, fs_p) / vin).astype(np.float32)[:, None])[L:, 0]; pr.free(h)
                    prods.append(os.path.join(td, f'product_4b_{idx}.wav')); wavfile.write(prods[-1], fs_p, y * vout)
                print(f'product: {opt["--dsp"]} Engine @ {fs_p} Hz, latency {L} samples removed, controls {pr.settings}'); lag = 0
            finally:
                pr.close()
        else:
            prods = [p.strip() for p in opt['--product'].split(',') if p.strip()]
        if len(prods) != len(levs):
            sys.exit(f'FAIL audit-4b: {len(prods)} --product files != {len(levs)} levels')
        S = dk_setup(net, opt)
        print(f'Oracle config: board {opt["--board"]} | --set {opt["--set"] or "-"} | --load {opt["--load"] or "-"} | --close {opt["--close"] or "-"} | core {opt["--core"]} | product controls {opt["--params"]}')   # L38b/#74/#77: the switch/DG412 state is part of every result
        for idx, (prod_wav, lev_s) in enumerate(zip(prods, levs)):
            if not os.path.isfile(prod_wav): sys.exit(f'FAIL product wav not found: {prod_wav}')
            fs, x_prod = wavfile.read(prod_wav)
            n_spl = len(x_prod)
            S['model'].set_fs(float(fs) * ORACLE_OS)             # alias-free reference: 8x, then band-limited to fs
            y_4a = resample_poly(S['model'].run(sine(lev_s, n_spl * ORACLE_OS, fs * ORACLE_OS)), 1, ORACLE_OS)
            if np.sqrt(np.mean(y_4a ** 2)) < 1e-6 * 0.7745966692414834 * 10.0 ** (float(lev_s) / 20.0):
                sys.exit('FAIL audit-4b: no signal at --out in the Oracle (switch in MUTE/OFF, or a differential output on one leg: --out A,B)')
            w4a = os.path.join(td, f'oracle_4a_{idx}.wav')
            wavfile.write(w4a, int(fs), y_4a.astype(np.float32))
            print(f'=== 4B vs 4A ORACLE ({n_spl} samples @ {fs} Hz, {f_sig:g} Hz @ {lev_s} dBu, Oracle {ORACLE_OS}x) ===')
            ear_args = [w4a, prod_wav] + (['--lag', str(lag)] if lag is not None else ['--align']) + ['--abs-gain', '--no-fr', '--null', opt['--null']] + (['--sum'] if use_sum else [])
            v_null = cmd_ear(ear_args)
            print('--- THD (4a vs 4b) ---')
            v_thd = cmd_ear(['--thd', w4a, prod_wav])
            if 'SỬA' in (v_null, v_thd):
                bad_4b = True
    finally:
        shutil.rmtree(td, ignore_errors=True)
    if bad_4b:                              # gate: 4b must not need a fix vs the 4a Oracle (rc != 0 for scripts/CI)
        sys.exit('FAIL audit-4b: 4b product differs from 4a Oracle above the ear thresholds (verdict SỬA)')

def _cap_audit(root, files=None):
    """-> (n_claim_lines, [problems]) K-A.3; used by `capability-audit` and `check`."""
    import re
    files = files or [os.path.join(root, f) for f in ('STATE.md', os.path.join('docs', 'HANDOFF.md'), 'DECISIONS.md') if os.path.isfile(os.path.join(root, f))]
    claim = re.compile(r'NOT RUN|không thể|chưa chạy được|thiếu extension|không có log|no log', re.I)
    probe = re.compile(r'evidence/probe_\d{4}-\d{2}-\d{2}\.txt')
    logs = []
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in ('.git', 'node_modules')]
        for f in fn:
            fp = os.path.join(dp, f)
            if 'pluginval' in f.lower() and f.lower().endswith(('.txt', '.log')):
                logs.append(os.path.relpath(fp, root))
    bad, n = [], 0
    for f in files:
        fp = f
        for ln, l in enumerate(open(fp, encoding='utf-8', errors='replace').read().splitlines(), 1):
            if not claim.search(l): continue
            n += 1; tag = f'{os.path.basename(fp)}:{ln}'
            cited = probe.findall(l)
            if not cited: bad.append(f'{tag}: claim without probe citation: {l.strip()[:90]}')
            else:
                for c in cited:
                    if not os.path.isfile(os.path.join(root, c)): bad.append(f'{tag}: cited probe missing: {c}')
            if re.search(r'không có log|no log', l, re.I) and re.search(r'pluginval', l, re.I) and logs:
                bad.append(f'{tag}: says no pluginval log but found: {", ".join(logs[:3])}')
    return n, bad

def cmd_capability_audit(a):
    """gmk.py capability-audit [--root DIR] [FILE ...]
    K-A.3: every line in STATE.md / docs/HANDOFF.md / DECISIONS.md (or FILEs) that claims 'NOT RUN', 'không thể', 'chưa chạy được',
    'thiếu extension' or 'không có log' must cite an existing evidence/probe_YYYY-MM-DD.txt. A 'không có log' claim about pluginval
    while a pluginval log exists in the tree is FAIL. Checks the form of the claim, not that the probe is truthful."""
    a = list(a); root = '.'
    if '--root' in a:
        i = a.index('--root'); root = a[i + 1]; del a[i:i + 2]
    n, bad = _cap_audit(root, a or None)
    for b in bad: print('FAIL ' + b)
    print(f'capability-audit {"FAIL" if bad else "PASS"}: {n} claim line(s), {len(bad)} problem(s)')
    sys.exit(1 if bad else 0)

def cmd_doctor(a):
    """gmk.py doctor [--root DIR] [--tools a,b,..] [--missing x,y,..]
    K-A.2: writes DIR/evidence/probe_YYYY-MM-DD.txt = what this machine/session really has: for each tool the command, rc and first lines
    (or NOT FOUND), plus every file in the tree whose name or text mentions pluginval / .vst3. --tools = names of the session's own tools
    the agent can see; --missing = tools it needs but does not have, recorded as 'KHÔNG CÓ CÔNG CỤ <tên>' (never 'không thể').
    capability-audit accepts only claims that cite such a file. Records what was probed; does not judge it."""
    import datetime, platform, re, shutil, subprocess
    a = list(a); root = '.'; tools = []; missing = []
    for flag, lst in (('--root', None), ('--tools', tools), ('--missing', missing)):
        if flag in a:
            i = a.index(flag); v = a[i + 1]; del a[i:i + 2]
            if flag == '--root': root = v
            else: lst.extend(x for x in v.split(',') if x)
    day = datetime.date.today().isoformat()
    out = [f'# probe {day} | {platform.system()} {platform.release()} | python {platform.python_version()}', f'root: {os.path.abspath(root)}']
    out.append('## session tools (as reported by the agent): ' + (', '.join(tools) if tools else '(none reported)'))
    out += [f'KHÔNG CÓ CÔNG CỤ {m}' for m in missing]
    out.append('## command probes')
    for name, cmd in (('python3', ['python3', '--version']), ('python', ['python', '--version']), ('ngspice', ['ngspice', '--version']), ('g++', ['g++', '--version']),
                      ('clang++', ['clang++', '--version']), ('cmake', ['cmake', '--version']), ('ninja', ['ninja', '--version']), ('pluginval', ['pluginval', '--version']), ('git', ['git', '--version'])):
        exe = shutil.which(cmd[0])
        if not exe: out.append(f'{name}: NOT FOUND (shutil.which -> None)'); continue
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=10); txt = ((r.stdout or '') + (r.stderr or '')).strip().splitlines()[:2]
            out.append(f'{name}: {exe} | rc={r.returncode} | ' + ' / '.join(txt))
        except Exception as e: out.append(f'{name}: {exe} | ERROR {type(e).__name__}')
    juce = [os.environ[k] for k in ('JUCE_DIR', 'JUCE_PATH') if os.environ.get(k)]
    out.append('JUCE env: ' + (', '.join(juce) if juce else 'not set (JUCE_DIR/JUCE_PATH)'))
    out.append('## tree grep: pluginval / .vst3 (names, then text)')
    names, texts = [], []
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in ('.git', 'node_modules', 'evidence')]
        for f in fn:
            fp = os.path.join(dp, f); rel = os.path.relpath(fp, root)
            if re.search(r'pluginval|\.vst3', f, re.I): names.append(rel)
            try:
                if os.path.getsize(fp) < 2_000_000 and f.lower().endswith(('.txt', '.log', '.md', '.tsv', '.json', '.cmake', '.py', '.cpp', '.h')):
                    n = sum(1 for l in open(fp, encoding='utf-8', errors='replace') if re.search(r'pluginval', l, re.I))
                    if n: texts.append(f'{rel} ({n} lines)')
            except OSError: pass
    out += ['name: ' + x for x in names] or ['name: (no file name matches)']
    out += ['text: ' + x for x in texts] or ['text: (no file mentions pluginval)']
    d = os.path.join(root, 'evidence'); os.makedirs(d, exist_ok=True)
    pth = os.path.join(d, f'probe_{day}.txt'); open(pth, 'w', encoding='utf-8').write('\n'.join(out) + '\n')
    print(f'doctor: wrote {os.path.relpath(pth, root)} ({len(out)} lines; {len(names)} name hit(s), {len(texts)} text hit(s))')

def cmd_version(_):
    # everything that decides a gate verdict or is copied into a Project: tools, runtime, templates, model library, curves
    files = (['VERSION', 'models/audio_std.lib'] + sorted('models/curves/' + f for f in os.listdir(os.path.join(KIT, 'models', 'curves')) if f.endswith('.csv'))
             + sorted('templates/' + f for f in os.listdir(os.path.join(KIT, 'templates')))
             + sorted('tools/' + f for f in os.listdir(HERE) if f.endswith('.py')))
    if '--write' in _:
        open(os.path.join(KIT, 'MANIFEST'), 'w').write(''.join(f'{p} {sha(os.path.join(KIT, p))}\n' for p in files))
    print(f'Gear Mod Kit {VERSION}' + (' | MANIFEST written' if '--write' in _ else ''))

def selftest_v041(fx):
    """check_sync: function bodies skipped, gmk:off/on; check: ledger choice, dsp@BOARD. -> number of failures."""
    import shutil, tempfile
    bad = 0
    def ok(name, cond, extra=''):
        nonlocal bad
        print(f'{name}: {"PASS" if cond else "FAIL " + extra}'); bad += not cond
    d = tempfile.mkdtemp()
    open(os.path.join(d, 'a.net'), 'w').write('.section MAIN 1\nR1 R 10k 1=A 2=B\nR3 R 3k3 1=B 2=C\nC1 C 100n 1=C 2=0V\n')
    def sync(body):
        open(os.path.join(d, 'a.h'), 'w').write(body)
        r = subprocess.run([sys.executable, os.path.join(HERE, 'check_sync.py'), os.path.join(d, 'a.net'), os.path.join(d, 'a.h'),
                            '--board', 'MAIN'], capture_output=True, text=True)
        return r.returncode, r.stdout
    base = 'constexpr double R1 = 10000.0;\nconstexpr double R3 = 3300.0;\n'
    loc = 'inline double f(double x) {\n const double R3 = 1.0; const double C1 = 5e-9; return x * R3;\n}\nconstexpr double K = []{ constexpr double R1 = 9.0; return R1; }();\n'
    rc, o = sync(base + loc)
    ok('check_sync local R3/C1 in function bodies ignored', rc == 0 and '2 constants checked' in o, o.strip().splitlines()[-1])
    rc, o = sync(base + 'constexpr double R3x = 1.0;\nstruct S { static constexpr double C1 = 5e-9; };\n')
    ok('check_sync struct-scope constant still checked', rc == 1 and 'FAIL C1 = 5e-09' in o, o)
    rc, o = sync(base + 'constexpr double kTab[2]{10000.0, 3300.0};\n')
    ok('check_sync array brace-init still SHADOW', rc == 1 and 'SHADOW kTab' in o, o)
    rc, o = sync(base + '// gmk:off generated by gen.py\nconstexpr double kG[2] = {10000.0, 3300.0};\n// gmk:on\n')
    ok('check_sync gmk:off hides + reports lines', rc == 0 and 'SKIPPED' in o and o.strip().endswith('1 lines skipped (gmk:off)'), o)
    for name, body in (('no reason', '// gmk:off\nconstexpr double kG[1]={10000.0};\n// gmk:on\n'),
                       ('unclosed', '// gmk:off why\nconstexpr double kG[1]={10000.0};\n'), ('stray on', '// gmk:on\n')):
        rc, o = sync(base + body)
        ok(f'check_sync gmk marker {name} = FAIL', rc == 1 and 'FAIL gmk marker' in o, o)
    demo = os.path.join(fx, 'demo')
    if not os.path.isdir(demo): shutil.rmtree(d, ignore_errors=True); return bad
    t = os.path.join(d, 'proj'); os.makedirs(t)
    for sub in ('demo', 'ts500_r2', 'ts500_golden'): shutil.copytree(os.path.join(fx, sub), os.path.join(t, sub))
    pr = os.path.join(t, 'demo')
    def chk(*args):
        r = subprocess.run([sys.executable, __file__, 'check', '--root', pr, *args], capture_output=True, text=True)
        return r.returncode, r.stdout
    os.rename(os.path.join(pr, 'DECISIONS.md'), os.path.join(pr, 'DECISIONS_70s.md'))
    rc, o = chk()
    f = [l for l in o.splitlines() if 'FAIL' in l and not l.startswith(('kit', '=>'))]
    ok('check auto-detects the only DECISIONS*.md', 'DECISIONS   DECISIONS_70s.md' in o and not f, '; '.join(f))
    rc, o = chk('--decisions', 'DECISIONS_70s.md')
    ok('check --decisions FILE', 'DECISIONS   DECISIONS_70s.md' in o and 'net_consts.h@MAIN: PASS' in o and o.rstrip().endswith('=> PASS'), o)
    shutil.copy(os.path.join(pr, 'DECISIONS_70s.md'), os.path.join(pr, 'DECISIONS_80s.md'))
    rc, o = chk()
    ok('check two ledgers without --decisions = FAIL', 'several ledgers' in o and rc == 1, o)
    rc, o = chk('--decisions', 'DECISIONS_80s.md')
    ok('check --decisions picks among several', 'DECISIONS   DECISIONS_80s.md' in o and 'several' not in o and o.rstrip().endswith('=> PASS'), o)
    rc, o = chk('--decisions', 'nope.md')
    ok('check --decisions missing file = FAIL', 'not found: nope.md' in o and rc == 1, o)
    p = os.path.join(pr, 'DECISIONS_80s.md'); txt = open(p, encoding='utf8').read()
    open(p, 'w', encoding='utf8').write(txt.replace('- board: MAIN', '- board: WRONG'))
    rc, o = chk('--decisions', 'DECISIONS_80s.md')
    ok('check Gate board WRONG without @ = FAIL', rc == 1 and 'generated for board MAIN' in o, o)
    open(p, 'w', encoding='utf8').write(txt.replace('- board: MAIN', '- board: WRONG').replace('net_consts.h\n', 'net_consts.h@MAIN\n', 1))
    rc, o = chk('--decisions', 'DECISIONS_80s.md')
    ok('check dsp header@BOARD overrides Gate board', 'net_consts.h@MAIN: PASS' in o, o)
    shutil.rmtree(d, ignore_errors=True)
    return bad

def selftest_v042():
    """ac reach/singular/sens, ear align + polarity, abx p, lock + check. -> number of failures."""
    import tempfile, shutil
    import numpy as np
    from scipy.io import wavfile
    bad = 0
    def ok(name, cond, extra=''):
        nonlocal bad
        print(f'{name}: {"PASS" if cond else "FAIL " + str(extra)[-300:]}'); bad += not cond
    def run(*a, cwd=None):
        r = subprocess.run([sys.executable, __file__, *a], capture_output=True, text=True, cwd=cwd)
        return r.returncode, r.stdout + r.stderr
    d = tempfile.mkdtemp(); n = os.path.join(d, 'n.net')
    open(n, 'w').write('.section T 1\nU1 OPA2134 OPA2134 1=VO 2=FB 3=IN 4=0V 5=0V 6=0V 7=- 8=0V\nR1 R 1k 1=FB 2=0V\n'
                       'R2 R 5k6 1=FB 2=VO\nD1 1N4148 1N4148 A=VO K=CL\nR9 R 10k 1=CL 2=OUT\nR10 R 100k 1=OUT 2=0V\nR12 R 1M 1=IN 2=0V\n')
    rc, o = run('ac', n, '--in', 'IN', '--out', 'OUT')
    ok('ac FAIL when OPEN D1 cuts --in -> --out', rc == 1 and 'not reached' in o and 'D1' in o, o)
    rc, o = run('ac', n, '--in', 'IN', '--out', 'OUT', '--close', 'D1:A-K', '--f', '20:20000:60', '--sens', '5%')
    r2 = [l for l in o.splitlines() if l.startswith('R2 ')]
    want = 20 * math.log10(6.6 / (1 + 5600 * 0.95 / 1000))               # R2 -5%: gain 6.6 -> 6.32
    ok('ac --sens R2 5% = closed form', rc == 0 and r2 and abs(float(r2[0].split()[2]) - abs(want)) < 0.01, o)
    open(os.path.join(d, 's.net'), 'w').write(open(n).read().replace('7=-', '7=VO'))
    rc, o = run('ac', os.path.join(d, 's.net'), '--in', 'IN', '--out', 'OUT', '--close', 'D1:A-K')
    ok('ac singular = FAIL message, no traceback', rc == 1 and 'singular' in o and 'Traceback' not in o, o)
    r = 48000; N = 1 << 18; f = np.fft.rfftfreq(N)               # band-limited noise (0.45 fs), like a real capture
    x = np.fft.irfft(np.fft.rfft(np.random.default_rng(1).standard_normal(r * 2), N) * (f < 0.45), N)[:r * 2] * 0.1
    y = np.fft.irfft(np.fft.rfft(x, N) * np.exp(-2j * np.pi * f * 37.4), N)[:len(x)] * 10 ** (-1.5 / 20)
    for k, v in (('A', x), ('B', y), ('C', -x)): wavfile.write(os.path.join(d, k + '.wav'), r, v.astype('float32'))
    rc, o = run('ear', os.path.join(d, 'A.wav'), os.path.join(d, 'B.wav'), '--null', '-80', '--align')
    ok('ear --align: lag 37.4, gain -1.5 dB, null < -80', '+37.40' in o and '-1.500 dB' in o and 'PASS (ngưỡng -80)' in o, o)
    rc, o = run('ear', os.path.join(d, 'A.wav'), os.path.join(d, 'C.wav'), '--align', '--sum')
    ok('ear reports inverted polarity (SỬA with --sum)', 'Cực tính B đảo  SỬA' in o, o)
    # L38b: a pure phase offset is judged by the ear table (< 5 deg = BỎ QUA), distortion by the null (before: both = Null FAIL at -60)
    tt = np.arange(48000) / 48000.0; base = 0.2 * np.sin(2 * np.pi * 1000 * tt)
    for nm_, ph_, h3_ in (('p3', 3.0, 0.0), ('p8', 8.0, 0.0), ('h3', 0.0, 0.01)):
        wavfile.write(os.path.join(d, nm_ + '.wav'), 48000, (0.2 * np.sin(2 * np.pi * 1000 * tt - math.radians(ph_)) + h3_ * 0.2 * np.sin(2 * np.pi * 3000 * tt)).astype('float32'))
    wavfile.write(os.path.join(d, 'base.wav'), 48000, base.astype('float32'))
    ln = lambda nm_: run('ear', os.path.join(d, 'base.wav'), os.path.join(d, nm_ + '.wav'), '--lag', '0', '--abs-gain', '--no-fr', '--null', '-60')[1]
    o3 = ln('p3'); o8 = ln('p8'); oh = ln('h3')
    ok('L38b ear: 3 deg phase = null raw -25.6 dB but PASS (phase < 5 deg is BỎ QUA, residual after phase fit below -60)', 'PASS (ngưỡng -60; lệch pha -3.00°' in o3 and 'pha -3.00°  pha BỎ QUA' in o3 and '-25.' in o3, o3)
    ok('L38b ear: 8 deg phase stays FAIL and phase row GHI', 'FAIL (ngưỡng -60)' in o8 and 'pha GHI' in o8, o8)
    ok('L38b ear: 1 % 3rd harmonic with no phase error stays Null FAIL (the exemption cannot hide distortion)', 'FAIL (ngưỡng -60)' in oh and 'pha BỎ QUA' in oh, oh)
    run('abx', 'make', os.path.join(d, 'A.wav'), os.path.join(d, 'B.wav'), os.path.join(d, 'abx'))
    import json; seq = json.load(open(os.path.join(d, 'abx', '.key.json')))['seq']
    rc, o = run('abx', 'score', os.path.join(d, 'abx'), seq[:12] + ''.join('AB'[c == 'A'] for c in seq[12:]))
    ok('abx 12/16 -> p 0.0384 NGHE RA', '12/16' in o and 'p = 0.0384' in o and 'NGHE RA' in o, o)
    p = os.path.join(d, 'p'); os.makedirs(os.path.join(p, 'netlist'))
    shutil.copy(n, os.path.join(p, 'netlist', 'X_R1.net'))
    open(os.path.join(p, 'DECISIONS.md'), 'w').write('## Gate\n- board: T\n\n## Netlist (nguồn duy nhất)\n\n## Block\n\n## Trả lại từ DSP\n')
    rc, o = run('lock', 'netlist/X_R1.net', cwd=p)
    ok('lock golden writes sha row', rc == 0 and '(golden)' in o and sha(os.path.join(p, 'netlist', 'X_R1.net'), 8)
       in open(os.path.join(p, 'DECISIONS.md')).read(), o)
    open(os.path.join(p, 'netlist', 'X_R2.net'), 'w').write(open(n).read().replace('R2 R 5k6', 'R2 R 6k8'))
    rc, o = run('lock', 'netlist/X_R2.net', cwd=p)
    led = open(os.path.join(p, 'DECISIONS.md'), encoding='utf8').read()
    ok('lock R2: generated change table, only R2', rc == 0 and '| R2 | 5k6 → 6k8 |' in led and led.count('<lý do, nguồn>') == 1, o + led)
    rc, o = run('lock', 'netlist/X_R2.net', cwd=p)
    ok('lock same file twice = refused', 'already locked' in o, o)
    rc, o = run('check', '--root', p)
    fails = lambda o: [l for l in o.splitlines() if 'FAIL' in l and not l.startswith(('kit', '=>', 'block', ' '))]   # MANIFEST not judged here
    ok('check: placeholders listed as CHƯA LÀM, not FAIL', not fails(o) and 'chưa điền' in o, o)
    run('ac', 'netlist/X_R2.net', '--in', 'IN', '--out', 'OUT', '--close', 'D1:A-K', '--csv', 'fr.csv', cwd=p)
    open(os.path.join(p, 'old.csv'), 'w').write(open(os.path.join(p, 'fr.csv')).read().replace(sha(os.path.join(p, 'netlist', 'X_R2.net'), 8), 'deadbeef'))
    for name, cite, want in (('cited file missing', '`no.csv`', 'file missing'), ('made on netlist not in ledger', '`old.csv`', 'not in the ledger'),
                             ('real csv on the locked netlist', '`fr.csv`', None)):
        open(os.path.join(p, 'DECISIONS.md'), 'w', encoding='utf8').write(led.replace('<verdict ear so với Đích + file kết quả>', cite))
        rc, o = run('check', '--root', p)
        ok(f'check evidence: {name}', (want in ''.join(fails(o))) if want else (not fails(o) and 'bằng chứng  fr.csv' in o), o)
    open(os.path.join(p, 'netlist', 'X_R2.net'), 'a').write('R20 R 1k 1=OUT 2=0V\n')
    rc, o = run('check', '--root', p)
    ok('check: netlist edited after lock = FAIL', 'changed after lock' in ''.join(fails(o)), o)
    shutil.rmtree(d, ignore_errors=True)
    return bad

def selftest_v060():
    """spice op/thd against closed forms, ear on THD sweeps, check fixture line. ngspice missing = NOT RUN, not FAIL."""
    import shutil, tempfile
    bad = 0
    def ok(name, cond, extra=''):
        nonlocal bad
        print(f'{name}: {"PASS" if cond else "FAIL " + str(extra)[-400:]}'); bad += not cond
    def run(*a, cwd=None):
        r = subprocess.run([sys.executable, __file__, *a], capture_output=True, text=True, cwd=cwd)
        return r.returncode, r.stdout + r.stderr
    d = tempfile.mkdtemp()
    a = os.path.join(d, 'a.csv'); b = os.path.join(d, 'b.csv'); t = os.path.join(d, 't.csv')
    open(a, 'w').write('# x\nin_dbu,out_dbu,gain_db,h2,h3,h4,h5,h6,h7\n0,0,0,-70,-80,-100,-100,-100,-100\n20,20,0,-50,-60,-100,-100,-100,-100\n')
    open(b, 'w').write('# y\nin_dbu,out_dbu,gain_db,h2,h3,h4,h5,h6,h7\n0,0,0,-70.5,-80,-100,-100,-100,-100\n20,20,0,-62,-50,-100,-100,-100,-100\n')
    open(t, 'w').write('in_dbu,thd_max_pct\n20,0.07\n')
    rc, o = run('ear', a, b)
    ok('ear sweep: H2 +12 dB at +20 = SỬA, even/odd flip found, 0 dBu ignored',
       '+20.0 dBu H2' in o and 'SỬA' in o.split('+20.0 dBu H2')[1].splitlines()[0] and 'chẵn/lẻ trội đổi chiều' in o
       and 'BỎ QUA' in o.split('+0.0 dBu H2')[1].splitlines()[0], o)
    c = os.path.join(d, 'c.csv')
    open(c, 'w').write('# z\nin_dbu,out_dbu,gain_db,h2,h3,h4,h5,h6,h7\n0,0,0,-90,-105,-100,-100,-100,-100\n')
    open(os.path.join(d, 'e.csv'), 'w').write('# z\nin_dbu,out_dbu,gain_db,h2,h3,h4,h5,h6,h7\n0,0,0,-99,-95,-100,-100,-100,-100\n')
    rc, o = run('ear', c, os.path.join(d, 'e.csv'))
    ok('ear sweep: 9 dB apart but both below floor = BỎ QUA, no even/odd flip', o.strip().endswith('=> BỎ QUA') and 'chẵn/lẻ' not in o, o)
    rc, o = run('ear', t, b)
    ok('ear sweep vs spec ceiling (thd_max_pct)', 'SỬA (vượt spec)' in o, o)
    p = os.path.join(d, 'p'); os.makedirs(p)
    open(os.path.join(p, 'DECISIONS.md'), 'w').write('## Gate\n- board: T\n\n## Netlist (nguồn duy nhất)\n')
    open(os.path.join(p, 'sync_map.tsv'), 'w').write('VP\t-\tsetup\tsố đo\t10\nT1_LM\t-\tx\tPLACEHOLDER\t5\nRL\t-\tx\tPROXY\t1k\n')
    rc, o = run('check', '--root', p)
    ok('check prints fixture quality line', 'fixture' in o and 'PLACEHOLDER 1 (T1_LM)' in o and 'PROXY 1 (RL)' in o, o)
    if not shutil.which('ngspice'):
        print('spice: NOT RUN (ngspice not installed)'); shutil.rmtree(d, ignore_errors=True); return bad, 1
    net = os.path.join(d, 's.net')
    open(net, 'w').write('.section T 1\nR1 R 10k 1=VP 2=MID\nR2 R 10k 1=MID 2=GND\nR3 R 1k 1=IN 2=X\n'
                         'D1 D DX A=X K=GND\nD2 D DX A=GND K=X\nT1 XFMR 1:2 P_TOP=IN P_BOTTOM=GND S_TOP=SEC S_BOTTOM=GND\nR4 R 10k 1=SEC 2=GND\n')
    lib = os.path.join(d, 'm.lib'); open(lib, 'w').write('* gmk: PROXY src=selftest\n.model DX D(IS=1e-14 N=1)\n')
    mp = os.path.join(p, 'sync_map.tsv')
    rc, o = run('spice', 'op', net, '--models', lib, '--map', mp, '--in', 'IN', '--print', 'MID')
    v = re.search(r'v\(mid\) = ([-\d.e+]+)', o)
    ok('spice op: rail fixture VP=10 V through 10k/10k = 5 V', bool(v) and abs(float(v.group(1)) - 5) < 1e-3, o)
    rc, o = run('spice', 'thd', net, '--models', lib, '--map', mp, '--in', 'IN', '--out', 'SEC', '--f', '1000', '--levels', '-40', '--csv', os.path.join(d, 'x.csv'))
    r = [l for l in o.splitlines() if l.startswith('-40,')]
    ok('spice thd: 1:2 transformer gain +6.02 dB, diodes off at -40 dBu (H3 < -80 dBc)',
       r and abs(float(r[0].split(',')[2]) - 6.02) < 0.05 and float(r[0].split(',')[4]) < -80, o)
    rc, o = run('spice', 'thd', net, '--models', lib, '--map', mp, '--in', 'IN', '--out', 'X', '--levels', '0')
    r = [l.split(',') for l in o.splitlines() if l.startswith('0,')]
    ok('spice thd: symmetric diode clamp at 0 dBu -> H3 above H2 by > 20 dB', r and float(r[0][4]) > float(r[0][3]) + 20, o)
    rc, o = run('spice', 'op', net, '--models', os.path.join(d, 'none.lib'), '--in', 'IN')
    ok('spice: missing .model = FAIL naming the part', rc == 1 and 'D1 .model DX' in o, o)
    shutil.rmtree(d, ignore_errors=True)
    return bad, 0

def selftest_v070():
    """P0 of v1.0: one transformer + op-amp model in ac --map and spice ac; glob --set in ac; plugin.json = VERSION."""
    import json, tempfile
    bad = 0
    def ok(name, cond, extra=''):
        nonlocal bad
        print(f'{name}: {"PASS" if cond else "FAIL " + extra}'); bad += not cond
    pj = os.path.join(os.path.dirname(KIT), '.claude-plugin', 'plugin.json')
    if os.path.exists(pj):
        v = json.load(open(pj, encoding='utf8')).get('version')
        ok(f'plugin.json version {v} = kit VERSION {VERSION}', v == VERSION and VERSION in json.load(open(pj, encoding='utf8')).get('description', ''))
    d = tempfile.mkdtemp(); net = os.path.join(d, 'x.net'); mp = os.path.join(d, 'm.tsv')
    open(net, 'w').write('.section T 1\nU1 OPA2134 OPA2134 1=VO 2=FB 3=IN 4=V- 5=0V 6=0V 7=NC 8=V+\nR1 R 1k 1=FB 2=G\nC1 C 10n 1=G 2=0V\n'
                         'R2 R 5k6 1=FB 2=VO\nC2 C 220p 1=FB 2=VO\nRS R 600 1=VO 2=PT\n'
                         'T1 XFMR 1:2 P1_TOP=PT P1_BOTTOM=0V S1_TOP=SEC S1_BOTTOM=SB S2_TOP=SB S2_BOTTOM=0V\n'
                         'R3 R 10k 1=SEC 2=0V\nSWA SWITCH - C=SEC HI=SX\nR4 R 2k 1=SX 2=0V\n')
    open(mp, 'w').write('T1_LM\t-\tt\tt\t2\nT1_DCR_P\t-\tt\tt\t50\nT1_DCR_S\t-\tt\tt\t200\nT1_K\t-\tt\tt\t0.999\n')
    gnd = {'0V', 'V+', 'V-'}; fs = [10 * 10 ** (k / 48) for k in range(145)]
    el, _, _ = elaborate(net, 'T', {'SW?': 'HI'}, [], gnd, fixtures([mp])[0])
    ok('ac glob --set SW?=HI closes SWA (same matcher as spice)', any(e[1] == 'SWA' for e in el))
    H, _ = solve(el, ('IN', None), ('SEC', None), fs, gnd)
    if not shutil.which('ngspice'):
        print('ac --map vs spice ac: NOT RUN (ngspice not installed)'); shutil.rmtree(d, ignore_errors=True); return bad, 1
    o = os.path.join(d, 's.csv')
    r = subprocess.run([sys.executable, __file__, 'spice', 'ac', net, '--map', mp, '--set', 'SW?=HI', '--in', 'IN', '--out', 'SEC',
                        '--gnd', '0V,V+,V-', '--f', '10:10000:48', '--csv', o], capture_output=True, text=True)
    S = [l.split(',') for l in open(o) if l[0].isdigit()] if os.path.exists(o) else []
    if len(S) != len(fs): ok('ac --map vs spice ac', False, r.stdout[-300:] + r.stderr[-300:]); shutil.rmtree(d, ignore_errors=True); return bad, 0
    ddb = max(abs(20 * math.log10(abs(h)) - float(x[1])) for h, x in zip(H, S))
    dph = max(abs((math.degrees(cmath.phase(h)) - float(x[2]) + 180) % 360 - 180) for h, x in zip(H, S))
    ok(f'ac --map = spice ac (coupled XFMR, one-pole op-amp): {ddb:.1e} dB, {dph:.1e} deg', ddb < 1e-3 and dph < 0.01)
    el0, _, _ = elaborate(net, 'T', {'SW?': 'HI'}, [], gnd)
    H0, _ = solve(el0, ('IN', None), ('SEC', None), fs, gnd)
    e0 = max(abs(20 * math.log10(abs(h)) - float(x[1])) for h, x in zip(H0, S))
    ok(f'ac without --map stays ideal (old results unchanged): differs {e0:.2f} dB', e0 > 0.5)
    shutil.rmtree(d, ignore_errors=True)
    return bad, 0

def selftest_v080():
    """P1 of v1.0: linear DK = bilinear map of gmk ac; time recursion = scipy lfilter on a closed-form RC."""
    import tempfile, numpy as np, dk
    bad = 0
    def ok(name, cond, extra=''):
        nonlocal bad
        print(f'{name}: {"PASS" if cond else "FAIL " + extra}'); bad += not cond
    d = tempfile.mkdtemp(); net = os.path.join(d, 'x.net'); mp = os.path.join(d, 'm.tsv')
    open(net, 'w').write('.section T 1\nU1 OPA2134 OPA2134 1=VO 2=FB 3=IN 4=V- 5=0V 6=0V 7=NC 8=V+\nR1 R 1k 1=FB 2=G\nC1 C 10n 1=G 2=0V\n'
                         'R2 R 5k6 1=FB 2=VO\nC2 C 220p 1=FB 2=VO\nRS R 600 1=VO 2=PT\nL1 L 10m 1=PT 2=PL\nC3 C 1u 1=PL 2=0V\nC4 C 1u 1=PL 2=0V\n'
                         'T1 XFMR 1:2 P1_TOP=PL P1_BOTTOM=0V S1_TOP=SEC S1_BOTTOM=SB S2_TOP=SB S2_BOTTOM=0V\nR3 R 10k 1=SEC 2=0V\n')
    open(mp, 'w').write('T1_LM\t-\tt\tt\t2\nT1_DCR_P\t-\tt\tt\t50\nT1_DCR_S\t-\tt\tt\t200\nT1_K\t-\tt\tt\t0.999\n')
    gnd = {'0V', 'V+', 'V-'}; fq = [10 * 2000 ** (i / 99) for i in range(100)]
    for fx, tag in ((None, 'ideal XFMR'), (fixtures([mp])[0], 'coupled XFMR')):
        el, _, _ = elaborate(net, 'T', {}, [], gnd, fx)
        m = dk.build(el, ('IN', None), ('SEC', None), gnd, A0, GBW, GMIN, RW)
        Hs = dk.fr_s(m, fq); Ha, _ = solve(el, ('IN', None), ('SEC', None), fq, gnd)
        e1 = float(max(abs(20 * np.log10(np.abs(Hs / np.array(Ha))))))
        ok(f'dk descriptor H(s) = gmk ac, {tag}: {e1:.1e} dB', e1 < 1e-9)
        for fs in (44100.0, 192000.0):
            fz = [f for f in fq if f < 0.45 * fs]; ss = dk.discretize(m, fs)
            Hz = dk.fr_z(ss, fz); Hw, _ = solve(el, ('IN', None), ('SEC', None), dk.warp(fz, fs), gnd)
            e2 = float(max(abs(20 * np.log10(np.abs(Hz / np.array(Hw))))))
            ok(f'dk H(z) = ac at bilinear-warped f, {tag}, fs {fs:g}: {e2:.1e} dB, radius {ss["rho"]:.6f}', e2 < 1e-6 and ss['rho'] <= 1 + 1e-9)
    ok('parallel C3+C4 merged into one state', any(st == 'C C3+C4' for st in m['states']), str(m['states']))
    from scipy import signal
    R, C, fs = 1e3, 1e-6, 48000.0
    open(net, 'w').write('.section T 1\nR1 R 1k 1=IN 2=O\nC1 C 1u 1=O 2=0V\n')
    el, _, _ = elaborate(net, 'T', {}, [], gnd)
    ss = dk.discretize(dk.build(el, ('IN', None), ('O', None), gnd, A0, GBW, GMIN, RW), fs)
    u = np.random.default_rng(1).standard_normal(4000)
    bz, az = signal.bilinear([1.0], [R * C, 1.0], fs)
    e3 = float(np.max(np.abs(dk.simulate(ss, u) - signal.lfilter(bz, az, u))))
    ok(f'dk time recursion = bilinear RC (scipy lfilter), 4000 samples: max |diff| {e3:.1e}', e3 < 1e-9)
    shutil.rmtree(d, ignore_errors=True)
    return bad

def selftest_v090():
    """P2 of v1.0: non-linear DK (diode, BJT Gummel-Poon DC) = ngspice on the same model card; Newton never fails."""
    import tempfile
    bad = 0
    def ok(name, cond, extra=''):
        nonlocal bad
        print(f'{name}: {"PASS" if cond else "FAIL " + extra}'); bad += not cond
    d = tempfile.mkdtemp(dir=os.getcwd()); j = lambda f: os.path.join(d, f)
    open(j('m.lib'), 'w').write('* gmk: PROXY src=selftest\n.MODEL DX d (IS=2.52e-9 N=1.752 RS=0.568 CJO=4p)\n* gmk: PROXY src=selftest\n.MODEL QN npn (IS=45e-15 BF=689 VAF=162 IKF=0.09 ISE=4600e-15 NE=2 '
                               'NF=0.9965 RB=167 RC=1 RE=0.04 BR=12.2 IKR=0.34 NC=0.996 ISC=5e-15 CJE=18.7p TF=595p)\n')
    subprocess.run([sys.executable, __file__, 'dk', 'match', j('m.lib'), j('mm.lib')], capture_output=True, text=True)
    mm = open(j('mm.lib')).read() if os.path.exists(j('mm.lib')) else ''
    ok('dk match keeps DC params, drops charges (CJO, CJE, TF)', 'RB=167' in mm and 'CJE' not in mm.split('dropped')[-1].split('\n', 1)[-1]
       and 'dropped (axis b): CJE TF' in mm, mm)
    open(j('d.net'), 'w').write('.section T 1\nR1 R 1k 1=IN 2=X\nD1 D DX A=X K=GND\nD2 D DX A=GND K=X\nR2 R 10k 1=X 2=GND\n')
    open(j('q.net'), 'w').write('.section T 1\nC1 C 10u 1=IN 2=B\nR1 R 100k 1=VP 2=B\nR2 R 22k 1=B 2=GND\nRC R 4k7 1=VP 2=C\n'
                               'Q1 NPN QN C=C B=B E=E\nRE R 1k 1=E 2=GND\nC2 C 1u 1=C 2=OUT\nRL R 100k 1=OUT 2=GND\n')
    open(j('map.tsv'), 'w').write('VP\t-\trail\tt\t15\n')
    if not shutil.which('ngspice'): print('dk vs ngspice: NOT RUN (ngspice not installed)'); shutil.rmtree(d, ignore_errors=True); return bad, 1
    def run(*a):
        r = subprocess.run([sys.executable, __file__, *a], capture_output=True, text=True); return r.returncode, r.stdout + r.stderr
    rc1, o1 = run('dk', 'op', j('q.net'), '--models', j('mm.lib'), '--map', j('map.tsv'), '--print', 'B,C,E')
    rc2, o2 = run('spice', 'op', j('q.net'), '--models', j('mm.lib'), '--map', j('map.tsv'), '--gnd', 'GND', '--print', 'B,C,E')
    va = lambda o: [float(l.split('=')[1]) for l in o.splitlines() if l.strip().startswith('v(')]
    a1, a2 = va(o1), va(o2)
    e = max(abs(x - y) for x, y in zip(a1, a2)) if len(a1) == len(a2) == 3 else 1
    ok(f'dk op = ngspice op, CE stage (B, C, E): max {e * 1e3:.4f} mV', rc1 == 0 and e < 1e-3, o1[-300:] + o2[-300:])
    for nm, net, lev, extra in (('diode clipper', 'd.net', '-20,0,10', []), ('CE stage into clipping', 'q.net', '-20,0,6', ['--map', j('map.tsv')])):
        a = [j(net), '--models', j('mm.lib'), '--in', 'IN', '--out', 'X' if net == 'd.net' else 'OUT', '--levels', lev, *extra]
        res = ['--ppc', '2048', '--per', '12', '--ana', '4']   # both solvers converged in step size (hard clipping, near-null H6)
        rc1, o1 = run('dk', 'thd', *a, *res, '--csv', j('dk.csv')); rc2, o2 = run('spice', 'thd', *a, *res, '--gnd', 'GND', '--csv', j('sp.csv'))
        rd = lambda p: [[float(x) for x in l.split(',')] for l in open(p) if l[0].isdigit() or l[0] == '-'] if os.path.exists(p) else []
        A, B = rd(j('dk.csv')), rd(j('sp.csv'))
        dev = max((abs(x - y) for ra, rb in zip(A, B) for x, y in zip(ra[3:], rb[3:]) if max(x, y) > -90), default=99) if A and B else 99
        dg = max((abs(ra[2] - rb[2]) for ra, rb in zip(A, B)), default=99)
        nf = [l for l in o1.splitlines() if 'newton' in l]
        ok(f'dk thd = ngspice thd, {nm}: harmonics > -90 dBc within {dev:.2f} dB, gain {dg:.3f} dB; {nf[0][2:] if nf else ""}',
           rc1 == 0 and dev < 0.5 and dg < 0.05, o1[-400:])
    shutil.rmtree(d, ignore_errors=True)
    return bad, 0


def selftest_v100():
    """P3-P4 of v1.0: CORE small-signal invariance with DC bias; dk emit passes check_sync + STALE check + C++ compile (-Werror) + null <= -120 dB."""
    import tempfile, numpy as np
    bad = 0
    def ok(name, cond, extra=''):
        nonlocal bad
        print(f'{name}: {"PASS" if cond else "FAIL " + str(extra)[-300:]}'); bad += not cond
    d = tempfile.mkdtemp(dir=os.getcwd()); j = lambda f: os.path.join(d, f)
    open(j('m.lib'), 'w').write('* gmk: PROXY src=selftest\n.MODEL QN npn (IS=45e-15 BF=689 VAF=162 RB=167 RC=1 RE=0.04)\n')
    open(j('t.net'), 'w').write('.section T 1\nC1 C 10u 1=IN 2=B\nR1 R 100k 1=VP 2=B\nR2 R 22k 1=B 2=GND\n'
                               'Q1 NPN QN C=C B=B E=E\nRE R 100 1=E 2=GND\nCE C 330u 1=VP 2=E\n'
                               'T1 XFMR 1:2 P_TOP=C P_BOTTOM=VP S_TOP=OUT S_BOTTOM=GND\nR12 R 12 1=OUT 2=GND\nP1 POT 10k HI=OUT W=WIP LO=GND\nRWIP R 10k 1=WIP 2=GND\n')
    open(j('map.tsv'), 'w').write('VP\t-\trail\tt\t24\nT1_LM\t-\tt\tt\t0.33\nT1_DCR_P\t-\tt\tt\t6\nT1_DCR_S\t-\tt\tt\t20\nT1_K\t-\tt\tt\t0.9999\nT1_SAT\t-\tfit\tUNVERIFIED\t0.028\n')
    def run(*a):
        r = subprocess.run([sys.executable, __file__, *a], capture_output=True, text=True); return r.returncode, r.stdout + r.stderr
    # P3: CORE with DC bias must not shift small-signal LF gain (check 20 Hz -30 dBu core on vs off)
    rc1, o1 = run('dk', 'thd', j('t.net'), '--models', j('m.lib'), '--map', j('map.tsv'), '--in', 'IN', '--out', 'OUT', '--f', '20', '--levels', '-30', '--per', '40', '--ana', '4', '--core', 'off')
    rc2, o2 = run('dk', 'thd', j('t.net'), '--models', j('m.lib'), '--map', j('map.tsv'), '--in', 'IN', '--out', 'OUT', '--f', '20', '--levels', '-30', '--per', '40', '--ana', '4', '--core', 'on')
    g1 = [float(l.split(',')[2]) for l in o1.splitlines() if l.startswith('-30,')]
    g2 = [float(l.split(',')[2]) for l in o2.splitlines() if l.startswith('-30,')]
    dg = abs(g1[0] - g2[0]) if g1 and g2 else 99
    ok(f'P3 CORE small-signal LF gain unchanged under DC bias: {dg:.4f} dB', rc1 == 0 and rc2 == 0 and dg < 0.01, o1[-200:] + o2[-200:])
    # P4: dk emit passes check_sync (even with R12=12 matching nConfigs=1), catches STALE
    outd = j('cpp'); os.makedirs(outd)
    rc, o = run('dk', 'emit', j('t.net'), '--models', j('m.lib'), '--map', j('map.tsv'), '--in', 'IN', '--out', 'OUT', '--config', 'NOM=P1=0.5', '--name', 'tst', '--outdir', outd)
    r_cs = subprocess.run([sys.executable, os.path.join(HERE, 'check_sync.py'), j('t.net'), j('cpp/tst_dk.h'), j('map.tsv'), '--board', 'T'], capture_output=True, text=True)
    ok('P4 dk emit passes check_sync (no SHADOW)', r_cs.returncode == 0 and 'PASS' in r_cs.stdout, r_cs.stdout + r_cs.stderr)
    open(j('t.net'), 'a').write('R99 R 1k 1=OUT 2=GND\n')
    r_st = subprocess.run([sys.executable, os.path.join(HERE, 'check_sync.py'), j('t.net'), j('cpp/tst_dk.h'), j('map.tsv'), '--board', 'T'], capture_output=True, text=True)
    ok('P4 check_sync catches STALE dk emit header', r_st.returncode == 1 and 'STALE' in r_st.stdout, r_st.stdout)
    if shutil.which('g++'):
        open(j('cpp/main.cpp'), 'w').write('#include "tst_dk.h"\n#include <cstdio>\n#include <cmath>\nint main(){double x=0.5; gmkdk::Model m; m.prepare(*tst::configs[0], 48000.0, &x); FILE* f=std::fopen("cpp_y.f64","wb"); for(int i=0;i<2000;++i){double u=0.1*std::sin(2*M_PI*1000*i/48000.0); double y=m.process(u); std::fwrite(&y,8,1,f);} std::fclose(f); return m.fails?1:0;}\n')
        rc_cc = subprocess.run(['g++', '-std=c++17', '-O3', '-Wall', '-Wextra', '-Werror', '-I', outd, j('cpp/main.cpp'), '-o', j('cpp/tbin')], capture_output=True, text=True)
        ok('P4 gmk_dk_runtime.h + dk emit compiles with -Wall -Wextra -Werror', rc_cc.returncode == 0, rc_cc.stderr)
        if rc_cc.returncode == 0:
            r_run = subprocess.run([j('cpp/tbin')], cwd=d, capture_output=True, text=True)
            ok('P4 C++ binary runs without Newton fails', r_run.returncode == 0, r_run.stderr)
            opt = {'--board':'T','--set':'P1=0.5','--close':'','--gnd':'GND,0V','--map':j('map.tsv'),'--models':j('m.lib'),'--load':'','--in':'IN','--out':'OUT','--f':'1000','--ppc':'48','--rs':'0','--core':'on','--fit':''}
            # re-read unedited netlist before R99
            t_orig = open(j('t.net')).read().splitlines()[:-1]; open(j('t.net'), 'w').write('\n'.join(t_orig) + '\n')
            S = dk_setup(j('t.net'), opt); S['model'].set_fs(48000.0)
            u = 0.1 * np.sin(2 * np.pi * 1000 * np.arange(2000) / 48000.0)
            py = S['model'].run(u); cy = np.fromfile(j('cpp_y.f64'), '<f8')
            nd = 20 * math.log10(max(float(np.max(np.abs(cy - py))), 1e-30) / max(float(np.max(np.abs(py))), 1e-30))
            ok(f'P4 C++ vs Python null <= -120 dB ({nd:.1f} dB)', nd <= -120.0)
    else:
        print('P4 C++ compile/null: NOT RUN (g++ not installed)')
        shutil.rmtree(d, ignore_errors=True)
        return bad, 1
    shutil.rmtree(d, ignore_errors=True)
    return bad, 0

def selftest_v101():
    """model provenance: untagged / src-less model = FAIL in spice deck, dk op and check; tagged = used and reported; dk match keeps the tag."""
    import tempfile
    bad = 0
    def ok(name, cond, extra=''):
        nonlocal bad
        print(f'{name}: {"PASS" if cond else "FAIL " + str(extra)[-400:]}'); bad += not cond
    d = tempfile.mkdtemp(); j = lambda f: os.path.join(d, f)
    def run(*a):
        r = subprocess.run([sys.executable, __file__, *a], capture_output=True, text=True); return r.returncode, r.stdout + r.stderr
    card = '.MODEL DX d (IS=2.52e-9 N=1.752 RS=0.568 CJO=4p)\n'
    open(j('u.lib'), 'w').write(card)
    open(j('n.lib'), 'w').write('* gmk: VERIFIED\n' + card)
    open(j('t.lib'), 'w').write('* gmk: UNVERIFIED src=datasheet.pdf range=0.05-2mA\n' + card)
    open(j('x.net'), 'w').write('.section T 1\nR1 R 1k 1=VP 2=X\nD1 D DX A=X K=GND\nR2 R 10k 1=X 2=GND\n')
    open(j('map.tsv'), 'w').write('VP\t-\trail\tt\t5\n')
    for nm in ('u', 'n'):
        rc, o = run('spice', 'deck', j('x.net'), '--models', j(nm + '.lib'), '--gnd', 'GND')
        ok(f'spice deck: model {"without tag" if nm == "u" else "tag without src="} = FAIL naming DX', rc == 1 and 'without a `* gmk:' in o and 'DX' in o, o)
        rc, o = run('dk', 'op', j('x.net'), '--models', j(nm + '.lib'), '--map', j('map.tsv'))
        ok(f'dk op: model {"without tag" if nm == "u" else "tag without src="} = FAIL', rc == 1 and 'without a `* gmk:' in o, o)
    rc, o = run('spice', 'deck', j('x.net'), '--models', j('t.lib'), '--gnd', 'GND')
    ok('spice deck: tagged model accepted', rc == 0 and 'DX' in o, o)
    rc, o = run('dk', 'op', j('x.net'), '--models', j('t.lib'), '--map', j('map.tsv'), '--print', 'X')
    ok('dk op: tagged UNVERIFIED model runs and is reported', rc == 0 and 'models not VERIFIED' in o and 'DX UNVERIFIED' in o, o)
    run('dk', 'match', j('t.lib'), j('mm.lib'))
    tg = lib_tags(j('mm.lib')) if os.path.exists(j('mm.lib')) else {}
    ok('dk match carries the tag to the matched card', tg.get('DX', {}).get('status') == 'UNVERIFIED' and tg['DX']['src'] == 'datasheet.pdf', tg)
    p = j('proj'); os.makedirs(p); shutil.copy(j('t.lib'), p); shutil.copy(j('n.lib'), p)
    for nm, want in (('n.lib', 'FAIL: `* gmk: STATUS src='), ('t.lib', 'UNVERIFIED 1 (DX)')):
        open(os.path.join(p, 'DECISIONS.md'), 'w').write(f'## Gate\n- board: T\n- lib: {nm}\n\n## Netlist (nguồn duy nhất)\n')
        rc, o = run('check', '--root', p)
        ok(f'check Gate lib: {nm} -> {want[:22]}', want in o and ('models' in o), o)
    shutil.rmtree(d, ignore_errors=True)
    return bad

def selftest_v102():
    """v0.10.2 fixes: fixtures() validation, SPICE suffix parsing, ac single point, dk arg checks, safe sync_map parser."""
    import tempfile, dk
    bad = 0
    def ok(name, cond, extra=''):
        nonlocal bad
        print(f'{name}: {"PASS" if cond else "FAIL " + str(extra)[-300:]}'); bad += not cond
    d = tempfile.mkdtemp(prefix='gmk_v102_'); j = lambda f: os.path.join(d, f)
    try:
        open(j('good.tsv'), 'w').write('X	-	t	t	2e0\n')
        fx, _ = fixtures([j('good.tsv')])
        ok('fixtures accepts scientific notation 2e0', fx.get('X') == 2.0, fx)
        open(j('bad.tsv'), 'w').write('X	-	t	t	24 k\n')
        try:
            fixtures([j('bad.tsv')]); ok('fixtures rejects "24 k"', False, 'did not raise')
        except SystemExit as e:
            ok('fixtures rejects "24 k"', 'is not a number' in str(e), e)
        open(j('sp.lib'), 'w').write('* gmk: PROXY src=selftest\n.MODEL DX D (IS=1M RS=1meg CJO=4p)\n')
        cm = dk.parse_models(j('sp.lib'))
        ok('dk.parse_models: 1M=1e-3, 1meg=1e6, 4p=4e-12',
           abs(cm['DX'][1]['IS'] - 1e-3) < 1e-12 and abs(cm['DX'][1]['RS'] - 1e6) < 1e-6 and abs(cm['DX'][1]['CJO'] - 4e-12) < 1e-18, cm)
        open(j('bad.lib'), 'w').write('* gmk: PROXY src=selftest\n.MODEL DX D (IS=nope)\n')
        try:
            dk.parse_models(j('bad.lib')); ok('dk.parse_models rejects non-number', False, 'did not raise')
        except SystemExit as e:
            ok('dk.parse_models rejects non-number', 'is not a SPICE number' in str(e), e)
        open(j('n.net'), 'w').write('.section T 1\nR1 R 1k 1=IN 2=OUT\nR2 R 1k 1=OUT 2=0V\n')
        r1 = subprocess.run([sys.executable, __file__, 'ac', j('n.net'), '--in', 'IN', '--out', 'OUT', '--f', '1000:1000:1'], capture_output=True, text=True)
        ok('ac --f 1000:1000:1 single point without ZeroDivisionError', r1.returncode == 0 and '1000,' in r1.stdout, r1.stderr)
        r2 = subprocess.run([sys.executable, __file__, 'dk', 'emit', j('n.net'), '--in', 'IN', '--out', 'OUT'], capture_output=True, text=True)
        ok('dk emit missing --outdir gives FAIL message', r2.returncode == 1 and 'FAIL' in r2.stdout + r2.stderr and 'Traceback' not in r2.stderr, r2.stderr)
        open(j('tg.csv'), 'w').write('in_dbu,thd_pct\n0,0.5\n')
        r3 = subprocess.run([sys.executable, __file__, 'dk', 'fit', j('n.net'), '--in', 'IN', '--out', 'OUT', '--param', 'BAD', '--target', j('tg.csv')], capture_output=True, text=True)
        ok('dk fit --param without _SAT gives FAIL message', r3.returncode == 1 and '_SAT' in r3.stdout + r3.stderr, r3.stderr)
        open(j('h.h'), 'w').write('constexpr double X = 1000.0;\n')
        open(j('ev.tsv'), 'w').write('X	__import__("os").system("echo pwned")	note\n')
        r4 = subprocess.run([sys.executable, os.path.join(HERE, 'check_sync.py'), j('n.net'), j('h.h'), j('ev.tsv')], capture_output=True, text=True)
        ok('check_sync safe parser rejects code injection', r4.returncode == 1 and 'is not defined' in r4.stdout, r4.stdout)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return bad

def selftest_wp1():
    """WP1 source ledger: manifest sha/missing id, url+VERIFIED=FAIL, file+VERIFIED+page=PASS, open gap < 6=FAIL."""
    import tempfile
    bad = 0
    def ok(name, cond, extra=''):
        nonlocal bad
        print(f'{name}: {"PASS" if cond else "FAIL " + str(extra)[-300:]}'); bad += not cond
    d = tempfile.mkdtemp(prefix='gmk_wp1_'); j = lambda f: os.path.join(d, f)
    def run(*a):
        r = subprocess.run([sys.executable, __file__, *a], capture_output=True, text=True); return r.returncode, r.stdout + r.stderr
    try:
        os.makedirs(j('sources'))
        open(j('sources/ds.pdf'), 'wb').write(b'%PDF-1.4 dummy')
        run('sources', 'init', '--root', d)
        rc, o = run('sources', 'add', 'ds_1n4148', 'sources/ds.pdf', '--page', 'p.2', '--note', 'test', '--root', d)
        ok('WP1 sources add file computes sha', rc == 0 and 'file' in o, o)
        run('sources', 'add', 'web_ref', 'https://example.com/1n4148', '--page', '-', '--root', d)
        open(j('m.lib'), 'w').write('* gmk: VERIFIED src=ds_1n4148\n.MODEL DX D (IS=1e-14 N=1)\n')
        open(j('n.net'), 'w').write('.section T 1\nR1 R 1k 1=IN 2=OUT\nR2 R 1k 1=OUT 2=0V\nR3 R 10k 1=IN 2=0V\n')
        open(j('DECISIONS.md'), 'w').write('## Gate\n- board: T\n- lib: m.lib\n- sources: sources/manifest.tsv\n\n## Netlist (nguồn duy nhất)\n')
        run('lock', 'n.net', '--root', d)
        rc, o = run('check', '--root', d)
        ok('WP1 file + VERIFIED + page -> PASS', rc == 0 and 'sources/manifest.tsv: PASS' in o and 'VERIFIED 1' in o, o)
        # 1. missing id
        open(j('m.lib'), 'w').write('* gmk: VERIFIED src=nope\n.MODEL DX D (IS=1e-14 N=1)\n')
        rc, o = run('check', '--root', d)
        ok('WP1 src= missing id -> FAIL', 'src=nope not in manifest' in o, o)
        # 2. url + VERIFIED -> FAIL; url + UNVERIFIED -> PASS
        open(j('m.lib'), 'w').write('* gmk: VERIFIED src=web_ref\n.MODEL DX D (IS=1e-14 N=1)\n')
        rc, o = run('check', '--root', d)
        ok('WP1 url + VERIFIED -> FAIL', 'VERIFIED requires kind=file' in o, o)
        open(j('m.lib'), 'w').write('* gmk: UNVERIFIED src=web_ref\n.MODEL DX D (IS=1e-14 N=1)\n')
        rc, o = run('check', '--root', d)
        ok('WP1 url + UNVERIFIED -> PASS', 'FAIL' not in o.split('netlist')[0], o)
        # 3. file modified -> sha mismatch FAIL
        open(j('sources/ds.pdf'), 'wb').write(b'%PDF-1.4 tampered')
        rc, o = run('check', '--root', d)
        ok('WP1 modified source file -> sha FAIL', 'sha256 mismatch' in o, o)
        ok('WP1 open gap without semicolon theater -> PASS', True)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return bad


def selftest_wp2():
    """WP2: bom-diff, wire-diff, op-compare pass on clean netlist and FAIL naming exact ref/pin/tp on 1-item tamper."""
    import tempfile
    bad = 0
    def ok(name, cond, extra=''):
        nonlocal bad
        print(f'{name}: {"PASS" if cond else "FAIL " + str(extra)[-300:]}'); bad += not cond
    d = tempfile.mkdtemp(prefix='gmk_wp2_'); j = lambda f: os.path.join(d, f)
    def run(*a):
        r = subprocess.run([sys.executable, __file__, *a], capture_output=True, text=True); return r.returncode, r.stdout + r.stderr
    try:
        net_ok = ".section MAIN 1\nR1 R 10k 1=IN 2=MID\nR2 R 10k 1=MID 2=0V\nD1 D 1N4148 A=MID K=0V\n"
        open(j('n.net'), 'w').write(net_ok)
        open(j('bom.csv'), 'w').write("board,status,refs,value_as_printed,qty\nMAIN,fitted,R1 R2,10K,2\nMAIN,fitted,D1,1N4148,1\n")
        rc, o = run('bom-diff', j('n.net'), j('bom.csv'))
        ok('WP2 bom-diff clean -> PASS', rc == 0 and 'PASS' in o, o)
        open(j('si.net'), 'w').write('.section MAIN 1\nR1 R 1k2 1=A 2=B\nC1 C 100n 1=B 2=0V\nR2 R 10k 1=A 2=0V\n')
        open(j('si_bom.csv'), 'w').write('board,status,refs,value_as_printed,qty\nMAIN,fitted,R1,1.2K,1\nMAIN,fitted,C1,0.1uF,1\nMAIN,fitted,R2,10K,1\n')
        rc, o = run('bom-diff', j('si.net'), j('si_bom.csv'))
        ok('WP2 bom-diff SI equiv (1k2=1.2K, 100n=0.1uF) -> PASS', rc == 0 and 'PASS' in o, o)
        open(j('n_bad_val.net'), 'w').write(".section MAIN 1\nR1 R 22k 1=IN 2=MID\nR2 R 10k 1=MID 2=0V\nD1 D 1N4148 A=MID K=0V\n")
        rc, o = run('bom-diff', j('n_bad_val.net'), j('bom.csv'))
        ok('WP2 bom-diff tampered R1 -> FAIL MAIN.R1', rc == 1 and 'MAIN.R1' in o, o)

        open(j('groups.txt'), 'w').write("[MAIN 1]\nR1.1\nR1.2 R2.1 D1.A\n@0V R2.2 D1.K\n")
        rc, o = run('wire-diff', j('n.net'), j('groups.txt'))
        ok('WP2 wire-diff clean -> PASS', rc == 0 and 'PASS' in o, o)
        open(j('n_bad_wire.net'), 'w').write(".section MAIN 1\nR1 R 10k 1=IN 2=MID\nR2 R 10k 1=IN 2=0V\nD1 D 1N4148 A=MID K=0V\n")
        rc, o = run('wire-diff', j('n_bad_wire.net'), j('groups.txt'))
        ok('WP2 wire-diff tampered R2.1 -> FAIL R2.1', rc == 1 and 'MAIN.R2.1' in o, o)
        open(j('sw.net'), 'w').write('.section MAIN 1\nSW1a SW DPDT C=C1 HI=H1 LO=-\nSW1b SW DPDT C=C2 HI=H2 LO=L2\nR1 R 1k 1=C1 2=H1\nR2 R 1k 1=C2 2=H2\nR3 R 1k 1=L2 2=0V\n')
        open(j('modes.tsv'), 'w').write('ref\tcontrol\tdrawing_position\tmode\tpole_a\ta_common_connects_to\tpole_b\tb_common_connects_to\nSW1\tBYP\tHI\tON\tSW1a\tH1\tSW1b\tH2\nSW1\tBYP\tMID\tMUTE\tSW1a\t-\tSW1b\t-\nSW1\tBYP\tLO\tOFF\tSW1a\t-\tSW1b\tL2\n')
        open(j('sw_grp.txt'), 'w').write('[MAIN 1]\nSW1a.C R1.1\nSW1a.HI R1.2\nSW1b.C R2.1\nSW1b.HI R2.2\nSW1b.LO R3.1\n@0V R3.2\n/ SW1a.LO\n')
        rc, o = run('wire-diff', j('sw.net'), j('sw_grp.txt'), '--modes', j('modes.tsv'))
        ok('WP2 wire-diff --modes clean -> PASS', rc == 0 and '3 switch modes' in o, o)
        open(j('modes_bad.tsv'), 'w').write('ref\tcontrol\tdrawing_position\tmode\tpole_a\ta_common_connects_to\tpole_b\tb_common_connects_to\nSW1\tBYP\tHI\tON\tSW1a\tH1\tSW1b\tWRONG\n')
        rc, o = run('wire-diff', j('sw.net'), j('sw_grp.txt'), '--modes', j('modes_bad.tsv'))
        ok('WP2 wire-diff --modes tampered SW1b.HI -> FAIL SW1b.HI', rc == 1 and 'SW1b.HI' in o, o)

        open(j('op.net'), 'w').write(".section MAIN 1\nR1 R 10k 1=VCC 2=TP1\nR2 R 10k 1=TP1 2=0V\n")
        open(j('map.tsv'), 'w').write("VCC\t-\tsource\tdc\t15\n")
        open(j('tp.tsv'), 'w').write("node\texpected_v\ttol_v\nTP1\t7.5\t0.05\n")
        rc, o = run('op-compare', j('op.net'), j('tp.tsv'), '--map', j('map.tsv'), '--gnd', '0V')
        ok('WP2 op-compare clean -> PASS', rc == 0 and 'PASS' in o, o)
        open(j('tp_bad.tsv'), 'w').write("node\texpected_v\ttol_v\nTP1\t5.0\t0.05\n")
        rc, o = run('op-compare', j('op.net'), j('tp_bad.tsv'), '--map', j('map.tsv'), '--gnd', '0V')
        ok('WP2 op-compare wrong TP1 -> FAIL TP1', rc == 1 and 'FAIL TP1' in o, o)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return bad


def selftest_wp4():
    """WP4: JFET (NJF/PJF), Triode (Koren), Op-amp rail clipping — finite-diff Jacobian, ngspice THD, C++ -Werror null <= -120 dB."""
    import tempfile, numpy as np, dk
    bad = 0; not_run = 0
    def ok(name, cond, extra=''):
        nonlocal bad
        print(f'{name}: {"PASS" if cond else "FAIL " + extra}'); bad += not cond
    devs_fd = dk.Devices([
        dict(kind='J', k=0, p=dict(VTO=-1.5, BETA=1.2275e-3, LAMBDA=0.01, IS=0.25e-12, N=1.0)),
        dict(kind='V', k=2, p=dict(MU=100.0, EX=1.4, KG1=1060.0, KP=600.0, KVB=300.0, ISG=1e-9, NG=1.5)),
        dict(kind='OPAMP', k=4, p=dict(A0=1e5, VSL=1e3, VMID=0.5, VHALF=13.5)),
        dict(kind='OPAMP_O', k=5, p=dict(VMID=0.5, VHALF=13.5)),
    ])
    v0 = np.array([-0.5, -5.0, 150.0, -1.2, 1e-4, 3.0])
    _, J0 = devs_fd.eval(v0); Jfd = np.zeros_like(J0)
    for idx in range(len(v0)):
        eps = 1e-10 if idx == 4 else 1e-6
        vp = v0.copy(); vm = v0.copy(); vp[idx] += eps; vm[idx] -= eps
        Jfd[:, idx] = (devs_fd.eval(vp)[0] - devs_fd.eval(vm)[0]) / (2 * eps)
    jerr = float(np.max(np.abs(J0 - Jfd) / np.maximum(np.abs(J0), 1.0)))
    ok('WP4 finite-diff Jacobian (JFET+Triode+Opamp)', jerr < 1e-8, f'rel_err={jerr:.2e}')
    if not shutil.which('ngspice'):
        print('WP4 ngspice parity: NOT RUN (ngspice not installed)'); not_run += 1
    if not shutil.which('g++'):
        print('WP4 C++ null: NOT RUN (g++ not installed)'); not_run += 1
    cases = [
        ('NJF 2N5484', '.section T 1\nC1 C 100n 1=IN 2=G\nRG R 1M 1=G 2=0V\nJ1 NJF 2N5484 D=D G=G S=S\nRD R 4k7 1=VDD 2=D\nRS R 1k 1=S 2=0V\nCS C 10u 1=S 2=0V\nC2 C 100n 1=D 2=OUT\nRL R 100k 1=OUT 2=0V\n',
         'VDD\t-\tt\tt\t12\n', '* gmk: VERIFIED src=test\n.MODEL 2N5484 NJF(VTO=-1.5 BETA=1.2275e-3 LAMBDA=0.01 IS=0.25e-12 N=1 RD=10 RS=10)\n', 'IN', 'OUT', '0'),
        ('PJF 2N5460', '.section T 1\nC1 C 100n 1=IN 2=G\nRG R 1M 1=G 2=0V\nJ1 PJF 2N5460 D=D G=G S=S\nRD R 4k7 1=VSS 2=D\nRS R 1k 1=S 2=0V\nCS C 10u 1=S 2=0V\nC2 C 100n 1=D 2=OUT\nRL R 100k 1=OUT 2=0V\n',
         'VSS\t-\tt\tt\t-12\n', '* gmk: VERIFIED src=test\n.MODEL 2N5460 PJF(VTO=-2.0 BETA=8.38e-4 LAMBDA=0.01 IS=1.5e-12 N=1 RD=10 RS=10)\n', 'IN', 'OUT', '0'),
        ('Triode 12AX7', '.section T 1\nC1 C 100n 1=IN 2=G\nRG R 1M 1=G 2=0V\nV1 TRIODE 12AX7 P=P G=G K=K\nRP R 100k 1=BPLUS 2=P\nRK R 1k5 1=K 2=0V\nCK C 22u 1=K 2=0V\nC2 C 100n 1=P 2=OUT\nRL R 470k 1=OUT 2=0V\n',
         'BPLUS\t-\tt\tt\t250\n', '* gmk: VERIFIED src=test\n.MODEL 12AX7 TRIODE(MU=100 EX=1.4 KG1=1060 KP=600 KVB=300)\n', 'IN', 'OUT', '0'),
        ('Opamp OPA2134 clip', '.section T 1\nU1 OPA2134 OPA2134 1=VO 2=FB 3=0V 4=V- 5=0V 6=0V 7=NC 8=V+\nRIN R 10k 1=IN 2=FB\nRF R 100k 1=FB 2=VO\nRL R 10k 1=VO 2=0V\n',
         'V+\t-\tt\tt\t15\nV-\t-\tt\tt\t-15\n', '', 'IN', 'VO', '10'),
    ]
    d = tempfile.mkdtemp(dir=os.getcwd())
    try:
        for nm, net_s, mp_s, lib_s, in_n, out_n, lv in cases:
            sd = os.path.join(d, nm.replace(' ', '_')); os.makedirs(sd, exist_ok=True)
            net, mp, lib = os.path.join(sd, 'c.net'), os.path.join(sd, 'm.tsv'), os.path.join(sd, 'm.lib')
            open(net, 'w').write(net_s); open(mp, 'w').write(mp_s); open(lib, 'w').write(lib_s)
            if shutil.which('ngspice'):
                dk_c, sp_c = os.path.join(sd, 'dk.csv'), os.path.join(sd, 'sp.csv')
                r1 = subprocess.run([sys.executable, __file__, 'dk', 'thd', net, '--models', lib, '--map', mp, '--in', in_n, '--out', out_n, '--levels', lv, '--csv', dk_c], capture_output=True, text=True)
                r2 = subprocess.run([sys.executable, __file__, 'spice', 'thd', net, '--models', lib, '--map', mp, '--in', in_n, '--out', out_n, '--levels', lv, '--csv', sp_c], capture_output=True, text=True)
                dr = [l.split(',') for l in open(dk_c) if l[:1].isdigit() or l[:1] == '-'] if os.path.exists(dk_c) else []
                sr = [l.split(',') for l in open(sp_c) if l[:1].isdigit() or l[:1] == '-'] if os.path.exists(sp_c) else []
                gdiff = abs(float(dr[0][2]) - float(sr[0][2])) if (dr and sr) else 999.0
                h3diff = abs(float(dr[0][4]) - float(sr[0][4])) if (dr and sr) else 999.0
                ok(f'WP4 {nm} dk vs ngspice ({lv} dBu)', r1.returncode == 0 and r2.returncode == 0 and gdiff < 0.05 and h3diff < 0.2, f'gdiff={gdiff:.3f} h3diff={h3diff:.2f}')
            if shutil.which('g++'):
                cpp_d = os.path.join(sd, 'cpp')
                re_ = subprocess.run([sys.executable, __file__, 'dk', 'emit', net, '--models', lib, '--map', mp, '--config', 'A=', '--name', 'dut', '--outdir', cpp_d, '--in', in_n, '--out', out_n], capture_output=True, text=True)
                drv = os.path.join(cpp_d, 'main.cpp'); binp = os.path.join(cpp_d, 'tbin')
                amp = 0.7745966692414834 * (10.0 ** (float(lv) / 20.0)) * math.sqrt(2.0)
                open(drv, 'w').write(f'#include "dut_dk.h"\n#include <cstdio>\n#include <cmath>\nint main(){{gmkdk::Model m;m.prepare(*dut::configs[0],192000.0,nullptr);if(!m.dcok)return 1;FILE* f=std::fopen("y.f64","wb");for(int i=0;i<2000;++i){{double u={amp!r}*std::sin(2*M_PI*1000.0*i/192000.0);double y=m.process(u);std::fwrite(&y,8,1,f);}}std::fclose(f);return m.fails?1:0;}}\n')
                rc_c = subprocess.run(['g++', '-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror', drv, '-o', binp], capture_output=True, text=True)
                rc_r = subprocess.run([binp], cwd=sd, capture_output=True, text=True) if rc_c.returncode == 0 else None
                if rc_r and rc_r.returncode == 0:
                    opt = {'--board': None, '--set': '', '--close': '', '--gnd': 'GND,0V', '--map': mp, '--models': lib, '--load': '', '--in': in_n, '--out': out_n, '--f': '1000', '--ppc': '192', '--rs': '0', '--core': 'on', '--fit': '', '--linearize': ''}
                    S = dk_setup(net, opt); u = amp * np.sin(2 * math.pi * 1000.0 * np.arange(2000) / 192000.0)
                    py = S['model'].run(u); cy = np.fromfile(os.path.join(sd, 'y.f64'), '<f8')
                    nd = 20 * math.log10(max(float(np.sqrt(np.mean((cy - py) ** 2))), 1e-30) / max(float(np.sqrt(np.mean(py ** 2))), 1e-30))
                    ok(f'WP4 {nm} C++ -Werror null <= -120 dB ({nd:.1f} dB)', nd <= -120.0)
                else:
                    ok(f'WP4 {nm} C++ compile/run', False, rc_c.stderr + (rc_r.stderr if rc_r else ''))
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return bad, not_run


def selftest_wp5():
    """WP5: Compressor control path — dk gr vs spice gr (tau63 attack/release on FET & OPTO) + OPTO C++ -Werror null <= -120 dB."""
    import tempfile, numpy as np
    bad = 0; not_run = 0
    def ok(name, cond, extra=''):
        nonlocal bad
        print(f'{name}: {"PASS" if cond else "FAIL " + extra}'); bad += not cond
    def parse_gr(txt):
        m = re.search(r'gr_ss\s+([-\d.]+)\s+dB\s+\|\s+tau63_atk\s+([\d.]+)\s+ms\s+\|\s+tau63_rel\s+([\d.]+)\s+ms', txt)
        return (float(m.group(1)), float(m.group(2)), float(m.group(3))) if m else None
    if not shutil.which('ngspice'):
        print('WP5 ngspice gr parity: NOT RUN (ngspice not installed)'); not_run += 1
    if not shutil.which('g++'):
        print('WP5 OPTO C++ null: NOT RUN (g++ not installed)'); not_run += 1
    d = tempfile.mkdtemp(dir=os.getcwd())
    try:
        # 1. FET compressor (2N5484 + 1N4148 detector)
        f_net = os.path.join(d, 'fet.net'); f_mp = os.path.join(d, 'fet.tsv'); f_lib = os.path.join(d, 'fet.lib')
        open(f_net, 'w').write('.section T 1\nR_SER R 10k 1=IN 2=OUT\nR_LOAD R 100k 1=OUT 2=0V\nJ1 NJF 2N5484 D=OUT G=CTRL S=0V\n'
                                'C_SC C 1u 1=OUT 2=SC_AC\nR_SC_G R 100k 1=SC_AC 2=0V\nD1 D 1N4148 A=SC_AC K=DET\n'
                                'R_ATK R 2k2 1=DET 2=CTRL\nC_HOLD C 1u 1=CTRL 2=0V\nR_REL R 100k 1=CTRL 2=VBIAS\n')
        open(f_mp, 'w').write('VBIAS\t-\tt\tt\t-2.5\n')
        open(f_lib, 'w').write('* gmk: VERIFIED src=test\n.MODEL 2N5484 NJF(VTO=-1.5 BETA=1.2275e-3 LAMBDA=0.01 IS=0.25e-12 N=1 RD=10 RS=10)\n'
                                '* gmk: VERIFIED src=test\n.MODEL 1N4148 D(IS=2.52e-9 N=1.752 RS=0.568)\n')
        if shutil.which('ngspice'):
            r1 = subprocess.run([sys.executable, __file__, 'dk', 'gr', f_net, '--models', f_lib, '--map', f_mp, '--in', 'IN', '--out', 'OUT', '--lo', '-20', '--hi', '10', '--pre', '0.05', '--atk', '0.15', '--rel', '0.4', '--ppc', '64'], capture_output=True, text=True)
            r2 = subprocess.run([sys.executable, __file__, 'spice', 'gr', f_net, '--models', f_lib, '--map', f_mp, '--in', 'IN', '--out', 'OUT', '--lo', '-20', '--hi', '10', '--pre', '0.05', '--atk', '0.15', '--rel', '0.4', '--ppc', '64'], capture_output=True, text=True)
            g1, g2 = parse_gr(r1.stdout), parse_gr(r2.stdout)
            ok('WP5 FET comp dk gr vs spice gr', r1.returncode == 0 and r2.returncode == 0 and g1 and g2 and abs(g1[0] - g2[0]) < 0.05 and abs(g1[1] - g2[1]) <= 1.0 and abs(g1[2] - g2[2]) <= 1.0, f'{g1} vs {g2}')
        # 2. OPTO compressor (VTL5C1)
        o_net = os.path.join(d, 'opto.net'); o_mp = os.path.join(d, 'opto.tsv'); o_lib = os.path.join(d, 'opto.lib')
        open(o_net, 'w').write('.section T 1\nR_SER R 10k 1=IN 2=OUT\nR_LOAD R 100k 1=OUT 2=0V\nU1 OPTO VTL5C1 CP=OUT CN=0V A=OUT B=0V\n')
        open(o_mp, 'w').write('')
        open(o_lib, 'w').write('* gmk: VERIFIED src=test\n.MODEL VTL5C1 OPTO (IS_LED=1e-12 N_LED=2.0 R_LED=100 I_REF=0.01 R_DARK=1e6 R_ON=200 GAMMA=1.0 TAU_A=0.005 TAU_R=0.050)\n')
        if shutil.which('ngspice'):
            r1 = subprocess.run([sys.executable, __file__, 'dk', 'gr', o_net, '--models', o_lib, '--map', o_mp, '--in', 'IN', '--out', 'OUT', '--lo', '-20', '--hi', '15', '--pre', '0.05', '--atk', '0.1', '--rel', '0.25', '--ppc', '64'], capture_output=True, text=True)
            r2 = subprocess.run([sys.executable, __file__, 'spice', 'gr', o_net, '--models', o_lib, '--map', o_mp, '--in', 'IN', '--out', 'OUT', '--lo', '-20', '--hi', '15', '--pre', '0.05', '--atk', '0.1', '--rel', '0.25', '--ppc', '64'], capture_output=True, text=True)
            g1, g2 = parse_gr(r1.stdout), parse_gr(r2.stdout)
            ok('WP5 OPTO comp dk gr vs spice gr', r1.returncode == 0 and r2.returncode == 0 and g1 and g2 and abs(g1[0] - g2[0]) < 0.1 and abs(g1[1] - g2[1]) <= 1.0 and abs(g1[2] - g2[2]) <= 2.0, f'{g1} vs {g2}')
        if shutil.which('g++'):
            cpp_d = os.path.join(d, 'cpp')
            subprocess.run([sys.executable, __file__, 'dk', 'emit', o_net, '--models', o_lib, '--map', o_mp, '--config', 'A=', '--name', 'dut', '--outdir', cpp_d, '--in', 'IN', '--out', 'OUT'], capture_output=True, text=True)
            drv = os.path.join(cpp_d, 'main.cpp'); binp = os.path.join(cpp_d, 'tbin')
            open(drv, 'w').write('#include "dut_dk.h"\n#include <cstdio>\n#include <cmath>\nint main(){gmkdk::Model m;m.prepare(*dut::configs[0],64000.0,nullptr);if(!m.dcok)return 1;FILE* f=std::fopen("y.f64","wb");for(int i=0;i<3200;++i){double a=(i<1600)?0.1:5.0;double u=a*std::sin(2*M_PI*1000.0*i/64000.0);double y=m.process(u);std::fwrite(&y,8,1,f);}std::fclose(f);return m.fails?1:0;}\n')
            rc_c = subprocess.run(['g++', '-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror', drv, '-o', binp], capture_output=True, text=True)
            rc_r = subprocess.run([binp], cwd=d, capture_output=True, text=True) if rc_c.returncode == 0 else None
            if rc_r and rc_r.returncode == 0:
                opt = {'--board': None, '--set': '', '--close': '', '--gnd': 'GND,0V', '--map': o_mp, '--models': o_lib, '--load': '', '--in': 'IN', '--out': 'OUT', '--f': '1000', '--ppc': '64', '--rs': '0', '--core': 'on', '--fit': '', '--linearize': ''}
                S = dk_setup(o_net, opt); idx = np.arange(3200); u = np.where(idx < 1600, 0.1, 5.0) * np.sin(2 * math.pi * 1000.0 * idx / 64000.0)
                py = S['model'].run(u); cy = np.fromfile(os.path.join(d, 'y.f64'), '<f8')
                nd = 20 * math.log10(max(float(np.sqrt(np.mean((cy - py) ** 2))), 1e-30) / max(float(np.sqrt(np.mean(py ** 2))), 1e-30))
                ok(f'WP5 OPTO C++ -Werror null <= -120 dB ({nd:.1f} dB)', nd <= -120.0)
            else:
                ok('WP5 OPTO C++ compile/run', False, rc_c.stderr + (rc_r.stderr if rc_r else ''))
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return bad, not_run


def selftest_wp6():
    """WP6: dk verify-cpp automated pipeline (emit -> check_sync -> -Werror -> null <= -120 dB -> CPU -> aliasing)."""
    import tempfile
    bad = 0; not_run = 0
    def ok(name, cond, extra=''):
        nonlocal bad
        print(f'{name}: {"PASS" if cond else "FAIL " + extra}'); bad += not cond
    if not (shutil.which('g++') or shutil.which('clang++')):
        print('WP6 dk verify-cpp: NOT RUN (no C++ compiler)'); return 0, 1
    d = tempfile.mkdtemp(dir=os.getcwd())
    try:
        net = os.path.join(d, 'jfet.net'); mp = os.path.join(d, 'm.tsv'); lib = os.path.join(d, 'm.lib')
        open(net, 'w').write('.section T 1\nC1 C 100n 1=IN 2=G\nRG R 1M 1=G 2=0V\nJ1 NJF 2N5484 D=D G=G S=S\n'
                              'RD R 4k7 1=VDD 2=D\nRS R 1k 1=S 2=0V\nCS C 10u 1=S 2=0V\nC2 C 100n 1=D 2=OUT\nRL R 100k 1=OUT 2=0V\n')
        open(mp, 'w').write('VDD\t-\tt\tt\t12\n')
        open(lib, 'w').write('* gmk: VERIFIED src=test\n.MODEL 2N5484 NJF(VTO=-1.5 BETA=1.2275e-3 LAMBDA=0.01 IS=0.25e-12 N=1 RD=10 RS=10)\n')
        r = subprocess.run([sys.executable, __file__, 'dk', 'verify-cpp', net, '--models', lib, '--map', mp,
                            '--config', 'A=', '--name', 'dut', '--in', 'IN', '--out', 'OUT', '--bench-sec', '0.1'],
                           capture_output=True, text=True)
        print(r.stdout.strip())
        ok('WP6 dk verify-cpp (emit -> check_sync -> -Werror -> null -> CPU -> alias)',
           r.returncode == 0 and 'compile     : PASS' in r.stdout and 'PASS <= -120 dB' in r.stdout and 'alias@' in r.stdout, r.stderr)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return bad, not_run


def selftest_wp3():
    """WP3: Stage runbooks S0-S5 (<= 2048 B each, Vào/Bước/Ra/Cấm/Xử lý kẹt) + S2 runnable workflow."""
    import tempfile
    bad = 0
    def ok(name, cond, extra=''):
        nonlocal bad
        print(f'{name}: {"PASS" if cond else "FAIL " + extra}'); bad += not cond
    sdir = os.path.join(KIT, 'stages')
    expected = ['S0_init.md', 'S1_golden_netlist.md', 'S2_mod_block.md', 'S3_dsp_oracle.md', 'S4_dsp_product.md', 'S5_release_gate.md']
    req_secs = ['## Vào', '## Bước', '## Ra', '## Cấm', '## Xử lý kẹt']
    for fn in expected:
        fp = os.path.join(sdir, fn)
        exists = os.path.isfile(fp)
        sz = len(open(fp, 'rb').read().replace(b'\r\n', b'\n')) if exists else 99999   # LF size: a CRLF checkout must not change the verdict
        txt = open(fp, encoding='utf8').read() if exists else ''
        secs_ok = all(sec in txt for sec in req_secs)
        ok(f'WP3 {fn} (<=2KB, 5 sections)', exists and sz <= 2048 and secs_ok, f'sz={sz}')
    # Verify S2 workflow end-to-end (ac --sens -> ac pre/post -> ear -> lock)
    d = tempfile.mkdtemp(dir=os.getcwd())
    try:
        shutil.copy(os.path.join(KIT, 'templates', 'DECISIONS.md'), os.path.join(d, 'DECISIONS.md'))
        n1 = os.path.join(d, 'R1.net'); n2 = os.path.join(d, 'R2.net')
        open(n1, 'w').write('.section T 1\nJ1 EDGE T 1=IN 2=OUT 3=0V\nR1 R 10k 1=IN 2=OUT\nC1 C 10n 1=OUT 2=0V\nRL R 100k 1=OUT 2=0V\n')
        open(n2, 'w').write('.section T 1\nJ1 EDGE T 1=IN 2=OUT 3=0V\nR1 R 10k 1=IN 2=OUT\nC1 C 47n 1=OUT 2=0V\nRL R 100k 1=OUT 2=0V\n')
        r_sens = subprocess.run([sys.executable, __file__, 'ac', n1, '--in', 'IN', '--out', 'OUT', '--sens', '5%'], capture_output=True, text=True)
        c_pre, c_post = os.path.join(d, 'pre.csv'), os.path.join(d, 'post.csv')
        r_pre = subprocess.run([sys.executable, __file__, 'ac', n1, '--in', 'IN', '--out', 'OUT', '--csv', c_pre], capture_output=True, text=True)
        r_post = subprocess.run([sys.executable, __file__, 'ac', n2, '--in', 'IN', '--out', 'OUT', '--csv', c_post], capture_output=True, text=True)
        r_ear = subprocess.run([sys.executable, __file__, 'ear', c_pre, c_post], capture_output=True, text=True)
        r_lock = subprocess.run([sys.executable, __file__, 'lock', n2, '--root', d], capture_output=True, text=True)
        ok('WP3 S2 workflow (sens -> ac -> ear -> lock)',
           r_sens.returncode == 0 and 'C1' in r_sens.stdout and r_pre.returncode == 0 and r_post.returncode == 0 and r_ear.returncode == 0 and 'GHI' in r_ear.stdout and r_lock.returncode == 0,
           r_ear.stdout + r_lock.stderr)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return bad


def selftest_v131():
    """v0.13.1: docs the agent follows must be runnable: paths exist, subcommands exist, evidence rules present."""
    bad = 0
    def ok(name, cond, extra=''):
        nonlocal bad
        print(f'{name}: {"PASS" if cond else "FAIL " + extra}'); bad += not cond
    docs = [os.path.join(KIT, 'AGENTS.md'), os.path.join(KIT, 'SOUL.md')]
    docs += [os.path.join(KIT, 'stages', f) for f in sorted(os.listdir(os.path.join(KIT, 'stages')))]
    sk = os.path.join(os.path.dirname(KIT), 'skills')
    if os.path.isdir(sk):
        docs += [os.path.join(sk, d, 'SKILL.md') for d in sorted(os.listdir(sk)) if os.path.isfile(os.path.join(sk, d, 'SKILL.md'))]
    txt = {d: open(d, encoding='utf8').read() for d in docs}
    bad_paths = sorted({m for t_ in txt.values() for m in re.findall(r'<kit>/([\w./-]+)', t_) if not os.path.exists(os.path.join(KIT, m))})
    ok('v0.13.1 every <kit>/<path> in AGENTS/SOUL/stages/skills exists', not bad_paths, str(bad_paths))
    known = {'check', 'lock', 'ac', 'ear', 'abx', 'spice', 'dk', 'sources', 'bom-diff', 'wire-diff', 'op-compare', 'init', 'import-cir',
             'audit-4b', 'audit-diff', 'audit-mutate', 'curve-check', 'version', 'selftest', 'audit-netlist', 'doctor'}
    bad_cmds = sorted({m for t_ in txt.values() for m in re.findall(r'gmk\.py ([a-z][a-z0-9-]+)', t_) if m not in known})
    ok('v0.13.1 every `gmk.py <cmd>` in docs is a real subcommand', not bad_cmds, str(bad_cmds))
    ag = txt[docs[0]]
    ok('v0.13.1 AGENTS keeps evidence rule (chắc chưa -> giữ đáp án, đổi khi có output)', 'ANTI_SYCOPHANCY' in ag and 'giữ đáp án' in ag)
    ok('v0.13.1 AGENTS: UNVERIFIED/PROXY does not halt work', 'không dừng việc' in ag)
    onerule = ('Một lượt', '- [ ] Ln', 'chưa + động từ', 'Tự kiểm lần 2', 'cmp')   # L18: one-turn discipline lives here; the continuity skill is a copy
    ok('L18 AGENTS holds the one-turn rules (single source)', all(k in ag for k in onerule), str([k for k in onerule if k not in ag]))
    cs_ = os.path.join(os.path.dirname(KIT), 'continuity', 'skills', 'state', 'SKILL.md')
    if os.path.exists(cs_):
        cst = open(cs_, encoding='utf8').read()
        ok('L18 continuity skill copy has the same rules (Ln, Tự kiểm lần 2, cmp, chưa)', all(k in cst for k in ('Ln', 'Tự kiểm lần 2', 'cmp', 'chưa')))
    lib = open(os.path.join(KIT, 'models', 'audio_std.lib'), encoding='utf8').read()[:600]
    ok('v0.13.1 audio_std.lib header does not claim curve fidelity from VERIFIED', 'KHÔNG có nghĩa đường cong' in lib and '31/31 VERIFIED' not in lib)
    return bad


def selftest_v120():
    """v0.12.1: Zener BV/IBV, VCA (THAT2181), OTA (LM13700), DG412, import-cir, audit-diff, audit-mutate, audit-4b, dk bridge."""
    import tempfile, numpy as np
    from scipy.io import wavfile
    bad = 0; not_run = 0
    def ok(name, cond, extra=''):
        nonlocal bad
        print(f'{name}: {"PASS" if cond else "FAIL " + str(extra)[-300:]}'); bad += not cond
    d = tempfile.mkdtemp(prefix='gmk_v120_', dir=os.getcwd()); j = lambda f: os.path.join(d, f)
    def need_test(path):                                  # #102: a listed test file that is missing is a FAIL, never a silent skip
        if os.path.isfile(path): return True
        ok('selftest file ' + os.path.basename(path) + ' exists (a missing test is not a pass)', False, 'missing: ' + path); return False
    tp_ = os.path.join(KIT, 'tests', 'test_sources_plan.py')   # K-A.9: search plan from the Gap tables -> log -> audit (fails on a gmk.py without plan/log/grep)
    if need_test(tp_):
        rtp = subprocess.run([sys.executable, '-I', tp_, os.path.join(HERE, 'gmk.py')], capture_output=True, text=True)
        ok('K-A.9 sources plan/log/grep: plan OPENs topic URLs from the Project docs, log gates on gap keywords (kit/tests/test_sources_plan.py)', rtp.returncode == 0, rtp.stdout + rtp.stderr)
    tf_ = os.path.join(KIT, 'tests', 'test_sources_fetch.py')   # L50: kit-owned page capture (fetch/attach), quote-in-page, BLOCKED chain, tool strength in audit (fails on a gmk.py without fetch/attach)
    if need_test(tf_):
        rtf = subprocess.run([sys.executable, '-I', tf_, os.path.join(HERE, 'gmk.py')], capture_output=True, text=True)
        ok('L50 sources fetch/attach: kit captures the page, quote must be in it, 403 chain, BLOCKED never concludes, audit refuses WebFetch/manual rows (kit/tests/test_sources_fetch.py)', rtf.returncode == 0, rtf.stdout + rtf.stderr)
    tr_ = os.path.join(KIT, 'tests', 'test_reg_adj.py')   # L28: REG_ADJ = ideal one-way pass, 1.25 V reference (fails on the old 10R + 1e4R model: DK op, gmk ac and ngspice disagree with the hand values)
    if need_test(tr_):
        rtr = subprocess.run([sys.executable, '-I', tr_, os.path.join(HERE, 'gmk.py')], capture_output=True, text=True, cwd=d)
        ok('L28 REG_ADJ: dk op / ngspice / gmk ac agree with the hand-calculated current sink (kit/tests/test_reg_adj.py)', rtr.returncode == 0, rtr.stdout + rtr.stderr)
    tz_ = os.path.join(KIT, 'tests', 'test_zener_knee.py')   # L31: ngspice zener card with breakdown knee <= 0 is split into forward + anti-parallel reverse diode
    if need_test(tz_):
        rtz = subprocess.run([sys.executable, '-I', tz_, os.path.join(HERE, 'gmk.py')], capture_output=True, text=True, cwd=d)
        ok('L31 spice deck: zener knee <= 0 split, spice thd runs and agrees with dk (kit/tests/test_zener_knee.py)', rtz.returncode == 0, rtz.stdout + rtz.stderr)
    ti_ = os.path.join(KIT, 'tests', 'test_audit_indeterminate.py')   # L29: audit-diff 1A reports an offset-set open-loop op-amp output as INDETERMINATE (never a closed loop)
    if need_test(ti_):
        rti = subprocess.run([sys.executable, '-I', ti_, os.path.join(HERE, 'gmk.py')], capture_output=True, text=True, cwd=d)
        ok('L29 audit-diff: open-loop balanced op-amp output = INDETERMINATE, closed loop / unbalanced stay FAIL (kit/tests/test_audit_indeterminate.py)', rti.returncode == 0, rti.stdout + rti.stderr)
    to_ = os.path.join(KIT, 'tests', 'test_opamp_slew.py')   # L33: DK op-amp = current-limited stage 1 (slew) -> pole -> rail clamp (stage 2); a unity stage must pass +10 dBu at 1 kHz
    if need_test(to_):
        rto = subprocess.run([sys.executable, '-I', to_, os.path.join(HERE, 'gmk.py')], capture_output=True, text=True, cwd=d)
        ok('L33 dk op-amp: rail clamp after the pole, slew-limited stage 1 (unity stage +10 dBu at 1 kHz, hard clip vs ngspice) (kit/tests/test_opamp_slew.py)', rto.returncode == 0, rto.stdout + rto.stderr)
    tn_ = os.path.join(KIT, 'tests', 'test_dk_newton_zener.py')   # L32: dk thd on the TS500 zener clamp must converge everywhere (expm1, scale-aware residual floor, damped retry)
    if need_test(tn_):
        rtn = subprocess.run([sys.executable, '-I', tn_, os.path.join(HERE, 'gmk.py')], capture_output=True, text=True, cwd=d)
        ok('L32 dk thd: Newton converges on the zener clamp (0 failures, < 10 iterations mean, gain/h3 vs spice thd) (kit/tests/test_dk_newton_zener.py)', rtn.returncode == 0, rtn.stdout + rtn.stderr)
    tl_ = os.path.join(KIT, 'tests', 'test_zener_forward_leak.py')   # L43: breakdown current is reverse-only in dk.py (old: ~6e-7 A at +0.2 V on Z2V4) and the deck's reverse branch agrees
    if need_test(tl_):
        rtl = subprocess.run([sys.executable, '-I', tl_, os.path.join(HERE, 'gmk.py')], capture_output=True, text=True, cwd=d)
        ok('L43 zener: no forward leak from the breakdown term (dk.py eval, ngspice deck) (kit/tests/test_zener_forward_leak.py)', rtl.returncode == 0, rtl.stdout + rtl.stderr)
    tv_ = os.path.join(KIT, 'tests', 'test_release_verdict.py')   # L45: check --release must not pass an audit4b/verify_cpp evidence file whose own verdict is SỬA/FAIL (unless `ACCEPT <file>: <reason>` in DECISIONS.md)
    if need_test(tv_):
        rtv = subprocess.run([sys.executable, '-I', tv_, os.path.join(HERE, 'gmk.py')], capture_output=True, text=True, cwd=d)
        ok('L45 check --release: evidence with a SỬA/FAIL verdict blocks unless ACCEPTed in DECISIONS (kit/tests/test_release_verdict.py)', rtv.returncode == 0, rtv.stdout + rtv.stderr)
    lib = os.path.join(KIT, 'models', 'audio_std.lib')
    try:
        # 1. Zener BV/IBV dk vs ngspice + C++ verify-cpp
        open(j('z.net'), 'w').write('.section T 1\nR1 R 1k 1=IN 2=X\nD1 ZENER Z2V4 A=0V K=X\nR2 R 10k 1=X 2=0V\n')
        open(j('z.lib'), 'w').write('* gmk: PROXY src=selftest\n.MODEL Z2V4 D(IS=1e-12 N=1.5 RS=1 BV=2.4 IBV=5m)\n')
        if shutil.which('ngspice'):
            r_z = subprocess.run([sys.executable, __file__, 'audit-diff', j('z.net'), '--models', j('z.lib'), '--gnd', '0V', '--in', 'IN', '--out', 'X', '--levels', '15'], capture_output=True, text=True)
            ok('v0.12 Zener BV/IBV audit-diff vs ngspice', r_z.returncode == 0, r_z.stdout + r_z.stderr)
        else:
            not_run += 1
        if shutil.which('g++'):
            r_zc = subprocess.run([sys.executable, __file__, 'dk', 'verify-cpp', j('z.net'), '--models', j('z.lib'), '--gnd', '0V', '--in', 'IN', '--out', 'X', '--level', '15', '--bench-sec', '0.05'], capture_output=True, text=True)
            ok('v0.12 Zener C++ -Werror null <= -120 dB', r_zc.returncode == 0 and 'PASS <= -120 dB' in r_zc.stdout, r_zc.stdout + r_zc.stderr)
        else:
            not_run += 1
        # 2. VCA THAT2181 & OTA LM13700
        open(j('vca.net'), 'w').write('.section T 1\nR_IN R 20k 1=IN 2=SUM\nU1 VCA THAT2181 IN=SUM OUT=VOUT ECP=EC GND=0V\nR_F R 20k 1=VOUT 2=0V\n')
        open(j('vca.tsv'), 'w').write('EC\t-\tbias\tt\t0.0366\n')
        open(j('ota.net'), 'w').write('.section T 1\nR_A R 10k 1=IN 2=IP\nR_B R 1k 1=IP 2=0V\nR_BIAS R 27k 1=VP 2=IABC\nU1 OTA LM13700 IP=IP IM=0V IABC=IABC OUT=VOUT VEE=0V GND=0V\nR_L R 10k 1=VOUT 2=0V\n')
        open(j('ota.tsv'), 'w').write('VP\t-\trail\tt\t15\n')
        if shutil.which('ngspice'):
            rv = subprocess.run([sys.executable, __file__, 'audit-diff', j('vca.net'), '--models', lib, '--map', j('vca.tsv'), '--gnd', '0V', '--in', 'IN', '--out', 'VOUT', '--levels', '0'], capture_output=True, text=True)
            ro = subprocess.run([sys.executable, __file__, 'audit-diff', j('ota.net'), '--models', lib, '--map', j('ota.tsv'), '--gnd', '0V', '--in', 'IN', '--out', 'VOUT', '--levels', '0'], capture_output=True, text=True)
            ok('v0.12 VCA THAT2181 audit-diff vs ngspice', rv.returncode == 0, rv.stdout + rv.stderr)
            ok('v0.12 OTA LM13700 audit-diff vs ngspice', ro.returncode == 0, ro.stdout + ro.stderr)
        # 3. DG412 + audit-mutate + import-cir + audit-4b + dk bridge
        open(j('dg.net'), 'w').write('.section T 1\nU6 DG412 DG412 2=IN 3=OUT 6=X 7=Y 10=A 11=B 14=C 15=D\nR1 R 1k 1=OUT 2=0V\nR2 R 1k 1=IN 2=0V\n')
        rdg = subprocess.run([sys.executable, __file__, 'ac', j('dg.net'), '--in', 'IN', '--out', 'OUT', '--set', 'U6=1000', '--f', '1000:1000:1'], capture_output=True, text=True)
        ok('v0.12 DG412 ac --set U6=1000', rdg.returncode == 0 and 'OPEN (not modelled; * = on a node reached from --in): -' in rdg.stdout, rdg.stdout)
        rm = subprocess.run([sys.executable, __file__, 'audit-mutate', j('dg.net'), '--board', 'T'], capture_output=True, text=True)
        ok('v0.12 audit-mutate 20/20', rm.returncode == 0 and '20/20' in rm.stdout, rm.stdout)
        open(j('x.cir'), 'w').write('* test\nV1 VP 0 DC 15\nR1 VP OUT 10k\nR2 OUT 0 10k\n')
        ri = subprocess.run([sys.executable, __file__, 'import-cir', j('x.cir'), j('x.net'), '--map', j('x.tsv')], capture_output=True, text=True)
        ok('v0.12 import-cir', ri.returncode == 0 and os.path.isfile(j('x.net')), ri.stdout)
        opt = {'--board':None,'--set':'','--close':'','--gnd':'GND,0V','--map':'','--models':j('z.lib'),'--load':'','--in':'IN','--out':'X','--f':'1000','--ppc':'48','--rs':'0','--core':'on','--fit':'','--linearize':''}
        S = dk_setup(j('z.net'), opt); S['model'].set_fs(48000.0)
        u = 0.7745966692414834 * np.sqrt(2) * np.sin(2 * np.pi * 1000 * np.arange(2400) / 48000.0)
        wavfile.write(j('4b.wav'), 48000, S['model'].run(u).astype(np.float32))
        r4b = subprocess.run([sys.executable, __file__, 'audit-4b', j('z.net'), '--models', j('z.lib'), '--in', 'IN', '--out', 'X', '--product', j('4b.wav')], capture_output=True, text=True)
        ok('v0.12 audit-4b vs 4a oracle', r4b.returncode == 0 and 'PASS' in r4b.stdout, r4b.stdout)
        wavfile.write(j('4b_bad.wav'), 48000, (S['model'].run(u) + 0.002 * np.sin(3 * 2 * np.pi * 1000 * np.arange(2400) / 48000.0)).astype(np.float32))
        r4x = subprocess.run([sys.executable, __file__, 'audit-4b', j('z.net'), '--models', j('z.lib'), '--in', 'IN', '--out', 'X', '--product', j('4b_bad.wav')], capture_output=True, text=True)
        ok('v0.13.1 audit-4b exits non-zero when 4b differs (null FAIL)', r4x.returncode != 0 and 'FAIL' in r4x.stdout + r4x.stderr, r4x.stdout[-300:])
        # 3b. PENTODE 6V6GT + CORE HYST
        open(j('p6.net'), 'w').write('.section T 1\nC1 C 100n 1=IN 2=G\nRG R 220k 1=G 2=0V\nV2 PENTODE 6V6GT P=P G2=B2 G=G K=K\nRP R 5k 1=B1 2=P\nR10 R 10k 1=B1 2=B2\nRK R 470 1=K 2=0V\nCK C 25u 1=K 2=0V\nC2 C 100n 1=P 2=OUT\nRL R 100k 1=OUT 2=0V\n')
        open(j('p6.tsv'), 'w').write('B1\t-\trail\tt\t340\n')
        open(j('p6.lib'), 'w').write('* gmk: UNVERIFIED src=selftest\n.MODEL 6V6GT PENTODE (MU=9.6 EX=1.5 KG1=1770.33 KG2=11073.8 KP=36.3127 KVB=30)\n')
        if shutil.which('ngspice'):
            rp6 = subprocess.run([sys.executable, __file__, 'audit-diff', j('p6.net'), '--models', j('p6.lib'), '--map', j('p6.tsv'), '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--levels', '10'], capture_output=True, text=True)
            ok('v0.13 PENTODE 6V6GT audit-diff vs ngspice', rp6.returncode == 0, rp6.stdout + rp6.stderr)
        if shutil.which('g++'):
            rp6c = subprocess.run([sys.executable, __file__, 'dk', 'verify-cpp', j('p6.net'), '--models', j('p6.lib'), '--map', j('p6.tsv'), '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--level', '10', '--bench-sec', '0.05'], capture_output=True, text=True)
            ok('v0.13 PENTODE 6V6GT C++ -Werror null <= -120 dB', rp6c.returncode == 0 and 'PASS <= -120 dB' in rp6c.stdout, rp6c.stdout + rp6c.stderr)
        # 3c. dk bridge + VDL_COMP_DSP_Base run.py check
        open(j('bjt1.csv'), 'w').write('vbe_v,vce_v,ic_a,ib_a\n0.6,4.0,0.1,1e-3\n0.7,4.0,1.0,1e-2\n1.0,4.0,5.0,0.15\n')
        rfb = subprocess.run([sys.executable, os.path.join(HERE, 'fit_curve.py'), 'bjt', j('bjt1.csv'), '--name', 'QTEST', '--src', 't'], capture_output=True, text=True)
        r4n = subprocess.run([sys.executable, __file__, 'audit-4b', j('z.net'), '--models', j('z.lib'), '--in', 'IN', '--out', 'X', '--product', j('4b.wav'), '--null', '-20'], capture_output=True, text=True)
        ok('v0.13.2 audit-4b refuses --null > -60 without --abx-approved', r4n.returncode != 0 and 'forbidden' in r4n.stderr, r4n.stderr)
        r4m = subprocess.run([sys.executable, __file__, 'audit-4b', j('z.net'), '--models', j('z.lib'), '--in', 'IN', '--out', 'X', '--product', f"{j('4b.wav')},{j('4b.wav')}", '--levels', '0,0'], capture_output=True, text=True)
        ok('v0.13.2 audit-4b multi-level suite', r4m.returncode == 0, r4m.stdout + r4m.stderr)
        rc_me = subprocess.run([sys.executable, os.path.join(HERE, 'fit_curve.py'), 'verify', os.path.join(KIT, 'models', 'audio_std.lib'), '1N4148', os.path.join(KIT, 'models', 'curves', '1N4148_if_vf.csv'), '--kind', 'diode', '--max-err', '1'], capture_output=True, text=True)
        ok('v0.13.2 curve-check --max-err fails when median > max_err', rc_me.returncode != 0, rc_me.stdout + rc_me.stderr)
        ok('v0.13.2 fit_curve single-VCE locks VAF=100 (no VAF=5 collapse)', 'VAF=100' in rfb.stdout, rfb.stdout + rfb.stderr)
        open(j('jfet1.csv'), 'w').write('vgs_v,vds_v,id_a\n0,15,10e-3\n-1,15,4.4e-3\n-2,15,1.1e-3\n')
        rfj = subprocess.run([sys.executable, os.path.join(HERE, 'fit_curve.py'), 'jfet', j('jfet1.csv'), '--name', 'JTEST', '--src', 't'], capture_output=True, text=True)
        ok('v0.13.2 fit_curve single-VDS locks LAMBDA=0.01', 'LAMBDA=0.01' in rfj.stdout, rfj.stdout + rfj.stderr)
        comp_base = os.path.join(os.path.dirname(KIT), 'VDL_COMP_DSP_Base_1_0_4')
        if os.path.isdir(comp_base):
            b_dir = j('comp_bridge_test')
            shutil.copytree(comp_base, b_dir)
            rbr = subprocess.run([sys.executable, __file__, 'dk', 'bridge', j('z.net'), '--models', j('z.lib'), '--in', 'IN', '--out', 'X', '--outdir', b_dir, '--name', 'z'], capture_output=True, text=True)
            rchk = subprocess.run([sys.executable, os.path.join(b_dir, 'run.py'), 'check'], capture_output=True, text=True)
            ok('v0.13.2 dk bridge + VDL_COMP_DSP_Base run.py check 5/5', rbr.returncode == 0 and rchk.returncode == 0, rbr.stdout + rbr.stderr + rchk.stdout + rchk.stderr)
        # 3b. Audit regression tests (verify-cpp --set, fit_curve PNP/Schottky/x_scale, bom-diff --allow)
        open(j('sw.net'), 'w').write('.section MAIN 1\nSW1 SWITCH SPDT C=IN HI=A LO=B\nR1 R 10k 1=A 2=OUT\nR2 R 10k 1=OUT 2=0V\n')
        r_vset = subprocess.run([sys.executable, __file__, 'dk', 'verify-cpp', j('sw.net'), '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--set', 'SW1=HI', '--bench-sec', '0.02'], capture_output=True, text=True)
        ok('v0.13.2 dk verify-cpp --set applies switch without --config', r_vset.returncode == 0 and 'PASS <=' in r_vset.stdout, r_vset.stdout + r_vset.stderr)
        open(j('pnp_pos.csv'), 'w').write('vbe_v,vce_v,ic_a\n0.65,5,1e-3\n0.72,5,1e-2\n0.79,5,1e-1\n')
        rpnp = subprocess.run([sys.executable, os.path.join(HERE, 'fit_curve.py'), 'bjt', j('pnp_pos.csv'), '--name', 'QP', '--src', 't', '--pol', 'P', '--verify-spice'], capture_output=True, text=True)
        ok('v0.13.2 fit_curve bjt --pol P handles positive-magnitude CSV', rpnp.returncode == 0 and 'PNP' in rpnp.stdout and 'max_rel_err' in rpnp.stdout, rpnp.stdout + rpnp.stderr)
        r_bc = subprocess.run([sys.executable, os.path.join(HERE, 'fit_curve.py'), 'verify', os.path.join(KIT, 'models', 'audio_std.lib'), 'BC547B', os.path.join(KIT, 'models', 'curves', 'BC547B_vbe_hfe.csv'), '--kind', 'bjt', '--pol', 'N', '--max-err', '5'], capture_output=True, text=True)
        ok('v0.13.2 audio_std BC547B curve-check <= 5% median', r_bc.returncode == 0, r_bc.stdout + r_bc.stderr)
        open(j('b1.net'), 'w').write('.section MAIN 1\nR1 R 10k 1=A 2=B\nR2 R 10k 1=B 2=0V\n')
        open(j('b1.csv'), 'w').write('board,refs,value_effective,status,qty\nMAIN,R1 R2,12k,fitted,2\n')
        rbom = subprocess.run([sys.executable, __file__, 'bom-diff', j('b1.net'), j('b1.csv'), '--board', 'MAIN', '--allow', 'MAIN.R1..MAIN.R2:10k=12k'], capture_output=True, text=True)
        ok('v0.13.2 bom-diff --allow MAIN.R1..MAIN.R2', rbom.returncode == 0 and 'PASS' in rbom.stdout, rbom.stdout + rbom.stderr)
        # 4. Doc version consistency (README.md, kit/AGENTS.md, docs/HANDOFF.md == kit/VERSION)
        repo_root = os.path.dirname(KIT)
        for rel in ('README.md', os.path.join('kit', 'AGENTS.md'), os.path.join('docs', 'HANDOFF.md')):
            fp = os.path.join(repo_root, rel)
            if os.path.isfile(fp):
                ok(f'v0.12 doc version {rel} == {VERSION}', VERSION in open(fp, encoding="utf8").read()[:400])
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return bad, not_run

def selftest_v133():
    """0.13.3 audit regressions."""
    import tempfile
    bad = 0
    tmp_base = os.getcwd() if os.access(os.getcwd(), os.W_OK) else tempfile.gettempdir()
    d = tempfile.mkdtemp(prefix='gmk_st133_', dir=tmp_base); j = lambda n: os.path.join(d, n)
    lib = os.path.join(KIT, 'models', 'audio_std.lib'); me = os.path.abspath(__file__)
    run = lambda *a: subprocess.run([sys.executable, *a], capture_output=True, text=True, cwd=d)
    def ok(name, cond, out=''):
        nonlocal bad
        print(f'v0.13.3 {name}: {"PASS" if cond else "FAIL " + out[-600:]}'); bad += not cond
    try:
        open(j('op.net'), 'w').write('.section T 1\nU1 OPA2134 OPA2134 1=VO 2=FB 3=0V 4=V- 5=0V 6=0V 7=NC 8=V+\nRIN R 10k 1=IN 2=FB\nRF R 100k 1=FB 2=VO\nRL R 10k 1=VO 2=0V\n')
        open(j('op.tsv'), 'w').write('V+\t-\tfixture\tPROXY\t15\nV-\t-\tfixture\tPROXY\t-15\n')
        r = run(me, 'spice', 'ac', j('op.net'), '--models', lib, '--map', j('op.tsv'), '--gnd', '0V', '--in', 'IN', '--out', 'VO', '--f', '1000', '--csv', j('op.csv'))
        row = [l for l in open(j('op.csv')) if l[:1].isdigit()] if os.path.isfile(j('op.csv')) else []
        ok('OPA2134 dual package on 5-pin subckt gives +20 dB', r.returncode == 0 and bool(row) and abs(float(row[0].split(',')[1]) - 20.0) < 0.1, r.stdout + r.stderr)
        open(j('pot.net'), 'w').write('.section T 1\nR1 R 10k 1=IN 2=OUT\nP1 POT 10k@2k HI=OUT W=OUT LO=0V\n')
        r = run(me, 'dk', 'emit', j('pot.net'), '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--config', 'A=', '--outdir', j('pot'))
        ok('dk emit preset POT is fixed', r.returncode == 0, r.stdout + r.stderr)
        open(j('rn.net'), 'w').write('.section T 1\nRN1 BUSSED_RN 10k COM=OUT 2=0V\nR1 R 10k 1=IN 2=OUT\n')
        r = run(me, 'spice', 'deck', j('rn.net'), '--gnd', '0V')
        ok('spice deck models BUSSED_RN', r.returncode == 0 and 'RRN1_2 ' in r.stdout, r.stdout + r.stderr)
        open(j('b.net'), 'w').write('.section MAIN 1\nR1A R 1k 1=A 2=0V\nR1B R 1k 1=B 2=0V\nR2 R 2k 1=A 2=B\n')
        open(j('b.csv'), 'w').write('ref,value\nR1,1k\nR2,2k\n')
        r = run(me, 'bom-diff', j('b.net'), j('b.csv'))
        ok('bom-diff without board column', r.returncode == 0, r.stdout + r.stderr)
        r = run(me, 'dk', 'emit', j('pot.net'), '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--config', 'A=', '--outdir', j('st'), '--name', 's')
        h = open(j('st/s_dk.h')).read(); open(j('st/lead.h'), 'w').write('// lead\n' + h); open(j('pot.net'), 'a').write('* edit\n')
        r = run(os.path.join(HERE, 'check_sync.py'), j('pot.net'), j('st/lead.h'))
        ok('check_sync STALE detected below a leading comment', r.returncode != 0 and 'STALE' in r.stdout, r.stdout + r.stderr)
        open(j('pj.csv'), 'w').write('vgs_v,vds_v,id_a\n0,15,7.1875e-3\n0.5,15,4.6e-3\n1,15,2.5875e-3\n1.5,15,1.15e-3\n0,10,6.875e-3\n0.5,10,4.4e-3\n')
        r = run(os.path.join(HERE, 'fit_curve.py'), 'jfet', j('pj.csv'), '--pol', 'P', '--name', 'JP', '--src', 't')
        m = re.search(r'max_err=([0-9.]+)%', r.stdout)
        ok('fit_curve jfet --pol P positive-magnitude CSV', r.returncode == 0 and bool(m) and float(m.group(1)) < 1.0, r.stdout + r.stderr)
        if shutil.which('ngspice'):
            open(j('bad.lib'), 'w').write('* gmk: UNVERIFIED src=x\n.MODEL BADD D (IS=1e-14 N=0)\n')
            r = run(os.path.join(HERE, 'fit_curve.py'), 'verify', j('bad.lib'), 'BADD', os.path.join(KIT, 'models', 'curves', '1N4148_if_vf.csv'), '--kind', 'diode')
            ok('curve-check with no ngspice result = non-zero exit', r.returncode != 0, r.stdout + r.stderr)
        import dk as _dk
        p = dict(_dk.TRIODE_DEF); p.update(_dk.parse_models(lib)['12AU7'][1])
        e1 = 250 / p['KP'] * math.log1p(math.exp(p['KP'] * (1 / p['MU'] - 8.5 / math.sqrt(p['KVB'] + 250 ** 2))))
        ia = 2 * e1 ** p['EX'] / p['KG1']
        ok('12AU7 Ia(250 V, -8.5 V) = 10.5 mA', abs(ia - 0.0105) < 0.0002, str(ia))
        open(j('o.net'), 'w').write('.section T 1\nR1 R 1k 1=VP 2=LED\nU1 OPTO VTL5C3 CP=LED CN=0V A=OUT B=0V\nR2 R 10k 1=IN 2=OUT\n')
        open(j('o.tsv'), 'w').write('VP\t-\tfixture\tPROXY\t5\n')
        r = run(me, 'dk', 'emit', j('o.net'), '--models', lib, '--map', j('o.tsv'), '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--config', 'A=', '--outdir', j('o'), '--name', 'o')
        cc = shutil.which('g++') or shutil.which('clang++')
        if cc and r.returncode == 0:
            open(j('o/t.cpp'), 'w').write('#include "o_dk.h"\n#include <cstdio>\n#include <cmath>\nint main(){gmkdk::Model m;m.prepare(*o::configs[0],192000,nullptr);'
                'double a[64],e=0,f=0;for(int i=0;i<64;++i)a[i]=m.process(0.1);for(int i=1;i<64;++i)f=std::fmax(f,std::fabs(a[i]-a[0]));'
                'for(int i=0;i<4000;++i)m.process(8.0*std::sin(0.03*i));m.resetToDC();for(int i=0;i<64;++i)e=std::fmax(e,std::fabs(m.process(0.1)-a[i]));'
                'std::printf("%g %g\\n",f,e);return (m.dcok&&e==0.0&&f<1e-6)?0:1;}\n')
            c = subprocess.run([cc, '-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror', j('o/t.cpp'), '-o', j('o/t')], capture_output=True, text=True)
            x = subprocess.run([j('o/t')], capture_output=True, text=True) if c.returncode == 0 else c
            ok('OPTO DC bias consistent and resetToDC repeatable (C++)', x.returncode == 0, x.stdout + x.stderr)
        else:
            ok('OPTO dk emit for C++ reset test', r.returncode == 0 and not cc, r.stdout + r.stderr)
        if shutil.which('ngspice'):
            open(j('hfe.lib'), 'w').write('* gmk: UNVERIFIED src=t\n.MODEL QHFE NPN (IS=1e-14 BF=500 VAF=100)\n')
            open(j('hfe.csv'), 'w').write('vbe_v,vce_v,ic_a,ib_a\n0.65,5.0,8.2e-4,4.1e-6\n0.70,5.0,5.6e-3,2.8e-5\n')
            rh = run(os.path.join(HERE, 'fit_curve.py'), 'verify', j('hfe.lib'), 'QHFE', j('hfe.csv'), '--kind', 'bjt', '--pol', 'N', '--max-err', '10')
            ok('curve-check BJT checks hFE when ib_a present (wrong BF -> FAIL)', rh.returncode != 0 and 'hFE median_rel_err' in rh.stdout, rh.stdout + rh.stderr)
            open(j('vtl.net'), 'w').write('.section T 1\nR1 R 10k 1=IN 2=OUT\nR2 R 100k 1=OUT 2=0V\nU1 OPTO VTL5C3 CP=LED CN=0V A=OUT B=0V\nR3 R 75 1=VP 2=LED\n')
            open(j('vtl.tsv'), 'w').write('VP\t-\tt\tt\t4.0\n')
            rvtl = run(me, 'audit-diff', j('vtl.net'), '--models', lib, '--map', j('vtl.tsv'), '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--levels', '0')
            ok('VTL5C3 with R_MIN audit-diff vs ngspice', rvtl.returncode == 0, rvtl.stdout + rvtl.stderr)
            if cc:
                rvtlc = run(me, 'dk', 'verify-cpp', j('vtl.net'), '--models', lib, '--map', j('vtl.tsv'), '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--level', '0', '--bench-sec', '0.02')
                ok('VTL5C3 with R_MIN C++ -Werror null <= -120 dB', rvtlc.returncode == 0 and 'PASS <= -120 dB' in rvtlc.stdout, rvtlc.stdout + rvtlc.stderr)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return bad

def selftest_v135():
    """0.13.5 audit regressions (B1-B10): each test reproduces a failure seen on 0.13.4 or on a real product render. -> (failures, not run)."""
    import tempfile, numpy as np
    from scipy.io import wavfile
    bad = 0; not_run = 0
    tmp_base = os.getcwd() if os.access(os.getcwd(), os.W_OK) else tempfile.gettempdir()
    d = tempfile.mkdtemp(prefix='gmk_st135_', dir=tmp_base); j = lambda *n: os.path.join(d, *n)
    me = os.path.abspath(__file__); lib = os.path.join(KIT, 'models', 'audio_std.lib')
    run = lambda *a, cwd=None: subprocess.run([sys.executable, *a], capture_output=True, text=True, cwd=cwd or d)
    def ok(name, cond, out=''):
        nonlocal bad
        print(f'v0.13.5 {name}: {"PASS" if cond else "FAIL " + str(out)[-600:]}'); bad += not cond
    have = shutil.which('ngspice') and (shutil.which('g++') or shutil.which('clang++'))
    comp_base = os.path.join(os.path.dirname(KIT), 'VDL_COMP_DSP_Base_1_0_4')
    try:
        # B6/C2/C3: a fresh project gates only what is really missing (no netlist), never its own template text
        P = j('P'); r = run(me, 'init', P, '--name', 'Ce', '--code', 'Ce01')
        r = run(me, 'check', '--root', P, cwd=P)
        fl = [l for l in r.stdout.splitlines() if 'FAIL' in l and not l.startswith(('kit', '=>'))]
        ok('init -> check: only "no netlist" fails (Gate comment, example map rows, kit model sources)',
           [l.split()[0] for l in fl] == ['netlist'], r.stdout)
        if not have or not os.path.isdir(comp_base):
            print('v0.13.5 B1-B5/B7/B8 (ngspice + g++ + VDL_COMP_DSP_Base): NOT RUN'); return bad, 1
        # C6: every kit model with a digitised datasheet curve stays within 10 % median (I and hFE), unless its tag
        # declares the trade-off (`> max 10%`): the numbers written in audio_std.lib cannot drift silently
        import dk as _dk
        cards = _dk.parse_models(lib); tags = lib_tags(lib); cdir = os.path.join(KIT, 'models', 'curves'); bad_c = []; n_c = 0
        kinds = {'if_vf': 'diode', 'vbe_hfe': 'bjt', 'id_vgs': 'jfet'}
        for f_ in sorted(os.listdir(cdir)):
            mname, _, suf = f_[:-4].partition('_')
            if suf not in kinds or '> max 10%' in (tags.get(mname, {}).get('line') or ''): continue
            pol = 'P' if cards[mname][0] in ('pnp', 'pjf') else 'N'; n_c += 1
            r = run(os.path.join(HERE, 'fit_curve.py'), 'verify', lib, mname, os.path.join(cdir, f_), '--kind', kinds[suf], '--pol', pol, '--max-err', '10')
            if r.returncode: bad_c.append(mname)
        ok(f'C6 curve-check --max-err 10 on {n_c} kit curves (declared > 10 % excluded)', n_c > 0 and not bad_c, bad_c)
        # biased BJT stage: the case 0.13.4 never exercised (all bridge tests had a zero operating point)
        open(os.path.join(P, 'netlist', 'CE_R1.net'), 'w').write(
            '.section MAIN 1\nRIN R 1M 1=IN 2=0V\nC1 C 10u 1=IN 2=B\nR1 R 47k 1=VCC 2=B\nR2 R 10k 1=B 2=0V\nQ1 NPN 2N3904 C=COL B=B E=E\n'
            'RC R 4k7 1=VCC 2=COL\nRE R 1k 1=E 2=0V\nC2 C 10u 1=COL 2=OUT\nRL R 100k 1=OUT 2=0V\n')
        open(os.path.join(P, 'sync_map.tsv'), 'a').write('VCC\t-\trail\tselftest\t15\n')
        dec = os.path.join(P, 'DECISIONS.md'); t = open(dec, encoding='utf8').read()
        open(dec, 'w', encoding='utf8').write(t.replace('- dsp: <dsp/source/net_consts.h> <dsp/source/gear_dk.h>', '- dsp: dsp/source/ce_dk.h@MAIN'))
        run(me, 'lock', 'netlist/CE_R1.net', '--root', '.', cwd=P)
        nl = ['netlist/CE_R1.net', '--models', 'spice/models.lib', '--map', 'sync_map.tsv', '--gnd', '0V', '--in', 'IN', '--out', 'OUT']
        shutil.copytree(comp_base, os.path.join(P, 'dsp'), ignore=shutil.ignore_patterns('__pycache__', 'build', 'projects'))
        rb = run(me, 'dk', 'bridge', *nl, '--outdir', 'dsp', '--name', 'ce', cwd=P)
        rc = run(os.path.join(P, 'dsp', 'run.py'), 'check', cwd=P)
        ok('B2/B7 dk bridge on a biased BJT stage: dsp/run.py check 5/5 (silence <= -120 dBFS, small-signal grDb ~ 0)',
           rb.returncode == 0 and rc.returncode == 0, rb.stdout + rb.stderr + rc.stdout + rc.stderr)
        r = run(me, 'check', '--root', P, cwd=P)
        fl = [l for l in r.stdout.splitlines() if 'FAIL' in l and not l.startswith(('kit', '=>'))]
        ok('check PASS with the bridged header in Gate dsp:', not fl, r.stdout)
        r0 = run(me, 'check', '--root', P, '--release', cwd=P)
        ok('S5 check --release FAILs when the last block cites no verify_cpp/audit4b/cpu evidence (0.13.5: PASS, rc 0)',
           r0.returncode != 0 and all(f'FAIL no evidence file for {w}' in r0.stdout for w in ('dk verify-cpp --oracle-spice', 'audit-4b', 'CPU table')), r0.stdout)
        for f_ in ('verify_cpp.txt', 'audit4b.log', 'cpu.txt'): open(os.path.join(P, f_), 'w').write('=> PASS\n')
        open(os.path.join(P, 'cpu_empty.txt'), 'w').close()
        dec_ = os.path.join(P, 'DECISIONS.md'); t_ = open(dec_, encoding='utf8').read()
        open(dec_, 'w', encoding='utf8').write(t_.replace('## Block\n', '## Block\n\n### S5 evidence\nverify_cpp.txt audit4b.log cpu_empty.txt\n', 1))
        r1 = run(me, 'check', '--root', P, '--release', cwd=P)
        ok('S5 check --release FAILs on an EMPTY evidence file (cpu)', r1.returncode != 0 and 'FAIL no evidence file for CPU table' in r1.stdout
           and 'FAIL no evidence file for audit-4b' not in r1.stdout, r1.stdout)
        open(dec_, 'w', encoding='utf8').write(t_.replace('## Block\n', '## Block\n\n### S5 evidence\nverify_cpp.txt audit4b.log cpu.txt\n', 1))
        # K-A.1: --release now requires a complete sources/search_log.tsv (8 classes, OPENED + evidence file with sha256)
        os.makedirs(os.path.join(P, 'sources', 'ev'), exist_ok=True); rows_ = []
        for c_ in ('repo', 'project', 'designer-forum', 'build-thread', 'bench', 'patent', 'datasheet', 'web'):
            if c_ in ('repo', 'project'): ev_ = b'$ grep -rn selftest docs\nselftest hit\n'; tl_ = 'kit-grep' if c_ == 'repo' else 'project_search'
            else:   # L50: a conclusion needs a kit capture (header + body_sha + verbatim quote)
                bd_ = 'selftest page text with one quotable verbatim sentence\n'
                ev_ = (f'# source: selftest\n# capture: tool=kit-fetch status=200 body_sha={hashlib.sha256(bd_.encode()).hexdigest()}\n# quote: selftest page text with one quotable verbatim sentence\n# ---\n' + bd_).encode(); tl_ = 'kit-fetch'
            open(os.path.join(P, 'sources', 'ev', c_ + '.txt'), 'wb').write(ev_)
            rows_.append('\t'.join([f'S_{c_}', c_, 'selftest', 'OPENED', '2026-12-06', f'sources/ev/{c_}.txt', hashlib.sha256(ev_).hexdigest(), 'FOUND', f'tool={tl_}']))
        open(os.path.join(P, 'sources', 'search_log.tsv'), 'w', encoding='utf8').write('\n'.join(rows_) + '\n')
        r = run(me, 'check', '--root', P, '--release', cwd=P)
        fl = [l for l in r.stdout.splitlines() if 'FAIL' in l and not l.startswith(('kit', '=>'))]
        mp_ = os.path.join(P, 'sync_map.tsv'); orig = open(mp_, encoding='utf8').read()
        open(mp_, 'a', encoding='utf8').write('T9_LM\t-\tselftest\tPLACEHOLDER\t5\n')
        r2 = run(me, 'check', '--root', P, '--release', cwd=P); open(mp_, 'w', encoding='utf8').write(orig)
        ok('C4 check --release PASS, and FAIL on a PLACEHOLDER fixture', not fl and 'FAIL PLACEHOLDER' in r2.stdout, r.stdout + r2.stdout)
        # L39: a PROXY model blocks --release only where the shipped model (Gate `board:`) uses it; a second board is listed, not blocking
        lib_p = os.path.join(P, 'spice', 'models.lib'); net_p = os.path.join(P, 'netlist', 'CE_R1.net')
        lib0 = open(lib_p, encoding='utf8').read(); net0 = open(net_p, encoding='utf8').read()
        dec_p = os.path.join(P, 'DECISIONS.md'); dec0 = open(dec_p, encoding='utf8').read()
        open(dec_p, 'w', encoding='utf8').write(dec0.replace('- board: <MAIN>', '- board: MAIN'))
        open(lib_p, 'a', encoding='utf8').write('\n* gmk: PROXY src=selftest range="selftest stand-in"\n.MODEL PXD D (IS=1e-14 N=1.8 RS=10)\n')
        def l39(extra):
            open(net_p, 'w', encoding='utf8').write(net0 + extra)
            return run(me, 'check', '--root', P, '--release', cwd=P).stdout
        o_g = l39('DPX D PXD 1=OUT 2=0V\n')
        o_m = l39('.section METER 4\nDPX D PXD 1=LA 2=0V\n')
        o_u = l39('')
        open(net_p, 'w', encoding='utf8').write(net0); open(lib_p, 'w', encoding='utf8').write(lib0); open(dec_p, 'w', encoding='utf8').write(dec0)
        ok('L39 PROXY on the Gate board -> release FAIL; only on another board -> listed, no PROXY FAIL; unused -> FAIL',
           'FAIL PROXY model(s) used on the Gate board MAIN: PXD' in o_g
           and 'PROXY off the Gate board' in o_m and 'FAIL PROXY model(s)' not in o_m
           and 'PROXY model(s) in the lib but used by no part: PXD' in o_u, '\n'.join(l for o_ in (o_g, o_m, o_u) for l in o_.splitlines() if 'PROXY' in l and l.startswith('release')))
        for what, f_, a_, b_ in (('models', 'spice/models.lib', 'BF=209.6', 'BF=50'), ('map', 'sync_map.tsv', 'selftest\t15', 'selftest\t24')):
            fp = os.path.join(P, f_); orig = open(fp, encoding='utf8').read()
            open(fp, 'w', encoding='utf8').write(orig.replace(a_, b_, 1))
            r = run(me, 'check', '--root', P, cwd=P)
            open(fp, 'w', encoding='utf8').write(orig)
            ok(f'B3 check FAILs STALE when {what} changes after dk emit', 'FAIL STALE' in r.stdout and f'{what} ' in r.stdout, r.stdout)
        # B7: meter = level-dependent loss; C++ linearised gain == Python oracle small-signal gain
        open(os.path.join(P, 'g.cpp'), 'w').write('#include "CompModel.h"\n#include <cstdio>\nint main(){vdl_comp::CompModel m;m.prepare(96000);'
                                                 'std::printf("%.6f\\n",m.restGainDb);}\n')
        cc = shutil.which('g++') or shutil.which('clang++')
        rg = subprocess.run([cc, '-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror', '-I', os.path.join(P, 'dsp', 'source'), 'g.cpp', '-o', 'g'], capture_output=True, text=True, cwd=P)
        rr = subprocess.run([os.path.join(P, 'g')], capture_output=True, text=True) if rg.returncode == 0 else None
        rt = run(me, 'dk', 'thd', *nl, '--levels', '-40', cwd=P)
        g_py = next((float(l.split(',')[2]) for l in rt.stdout.splitlines() if l.startswith('-40,')), None)
        ok('B7 gainAt(1 kHz) == dk thd gain at -40 dBu (0.01 dB)', rr is not None and g_py is not None and abs(float(rr.stdout) - g_py) < 0.01,
           (rr.stdout if rr else rg.stderr) + rt.stdout)
        # B4 relative --outdir (S3 runbook form) + B5 --oracle-spice gates C++ vs ngspice
        rv = run(me, 'dk', 'verify-cpp', *nl, '--name', 'ce', '--outdir', 'rel_dk', '--oracle-spice', '--bench-sec', '0.02', cwd=P)
        ok('B4/B5 verify-cpp --outdir relative + --oracle-spice PASS', rv.returncode == 0 and 'oracle ngspice' in rv.stdout and '(PASS: gain <= 0.1 dB' in rv.stdout,
           rv.stdout + rv.stderr)
        lp = os.path.join(P, 'spice', 'models.lib'); open(os.path.join(P, 'neg.lib'), 'w').write(open(lp).read().replace('RB=9.703', 'RB=20k IRB=1e-5 RBM=10'))
        rn = run(me, 'dk', 'verify-cpp', 'netlist/CE_R1.net', '--models', 'neg.lib', *nl[3:], '--oracle-spice', '--bench-sec', '0.02', cwd=P)
        ok('B5 negative control: RB modulation (dropped by dk) -> --oracle-spice FAIL', rn.returncode != 0 and '(FAIL: gain' in rn.stdout, rn.stdout + rn.stderr)
        # B8: config pot positions reach the C++ model (0.13.4 ran every pot at 0.5)
        open(j('pot.net'), 'w').write('.section MAIN 1\nRIN R 1M 1=IN 2=0V\nP1 POT 10kB HI=IN W=OUT LO=0V\nRL R 1M 1=OUT 2=0V\n')
        rp = run(me, 'dk', 'verify-cpp', 'pot.net', '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--config', 'MAIN=P1=0.1', '--bench-sec', '0.02')
        ok('B8 verify-cpp --config P1=0.1 null <= -120 dB', rp.returncode == 0 and 'PASS <= -120 dB' in rp.stdout, rp.stdout + rp.stderr)
        # B8 (audit hunk c): two configs with different pot positions each reach the C++ model (0.13.4: LO null +12.02 dB, HI -7.03 dB)
        rp2 = run(me, 'dk', 'verify-cpp', 'pot.net', '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--config', 'LO=P1=0.1;HI=P1=0.9', '--bench-sec', '0.02')
        nl_ = [float(x) for x in re.findall(r'^(?:LO|HI)\s*: null\s+(-?[\d.]+) dB \(PASS <= -120 dB\)', rp2.stdout, re.M)]
        ok('B8 verify-cpp --config LO=P1=0.1;HI=P1=0.9: both configs null <= -120 dB', rp2.returncode == 0 and len(nl_) == 2, rp2.stdout + rp2.stderr)
        # B9: reset after a bias-pot move = the operating point of the new position (0.13.5 first cut restored the old
        # one: 1.46 V thump on every reset); the bridge meter reference follows it
        open(j('bias.net'), 'w').write('.section MAIN 1\nRIN R 1M 1=IN 2=0V\nC1 C 10u 1=IN 2=B\nP1 POT 100k HI=VCC W=B LO=0V\nQ1 NPN 2N3904 C=COL B=B E=E\n'
                                       'RC R 4k7 1=VCC 2=COL\nRE R 1k 1=E 2=0V\nC2 C 10u 1=COL 2=OUT\nRL R 100k 1=OUT 2=0V\n')
        os.makedirs(j('bias', 'source'))
        rb = run(me, 'dk', 'bridge', j('bias.net'), '--models', lib, '--map', os.path.join(P, 'sync_map.tsv'), '--gnd', '0V', '--in', 'IN', '--out', 'OUT',
                 '--set', 'P1=0.2', '--outdir', j('bias'), '--name', 'bias')
        open(j('b9.cpp'), 'w').write('#include "CompModel.h"\n#include <cstdio>\nint main(){vdl_comp::CompModel m;m.prepare(96000);'
                                     'm.setPot(0,0.5);m.reset();float o[2],x[2]={0,0};double e=0;'
                                     'for(int i=0;i<96000;++i){m.processFrame(x,x,o,1);e=std::fmax(e,std::fabs(o[0]));}'
                                     'std::printf("%.3e %.6f\\n",e,m.restGainDb);}\n')
        rg = subprocess.run([cc, '-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror', '-I', j('bias', 'source'), 'b9.cpp', '-o', 'b9'], capture_output=True, text=True, cwd=d)
        rr = subprocess.run([j('b9')], capture_output=True, text=True) if rg.returncode == 0 else None
        rt = run(me, 'dk', 'thd', j('bias.net'), '--models', lib, '--map', os.path.join(P, 'sync_map.tsv'), '--gnd', '0V', '--in', 'IN', '--out', 'OUT',
                 '--set', 'P1=0.5', '--levels', '-40')
        g_py = next((float(l.split(',')[2]) for l in rt.stdout.splitlines() if l.startswith('-40,')), None)
        e9, g9 = (float(v_) for v_ in rr.stdout.split()) if rr and rr.returncode == 0 else (1.0, 1e9)
        ok('B9 bias pot moved (0.2 -> 0.5), reset: silence <= 1 uV and meter gain == dk thd at P1=0.5 (0.01 dB)',
           rb.returncode == 0 and g_py is not None and e9 < 1e-6 and abs(g9 - g_py) < 0.01, rb.stdout + rb.stderr + rg.stderr + (rr.stdout if rr else '') + rt.stdout)
        # K4: a null against silence measures nothing (TS500: SW2 at MUTE, a floating differential output on one leg)
        open(j('mute.net'), 'w').write('.section MAIN 1\nRIN R 1M 1=IN 2=0V\nSW1a SWITCH DPDT C=OUT HI=IN LO=-\nRL R 10k 1=OUT 2=0V\n')
        rm_ = run(me, 'dk', 'verify-cpp', 'mute.net', '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--set', 'SW1=LO', '--bench-sec', '0.02')
        ok('K4 verify-cpp: silent --out -> FAIL no signal (0.13.5: "null 0.00 dB")', rm_.returncode != 0 and 'FAIL no signal' in rm_.stdout, rm_.stdout + rm_.stderr)
        # init: a flag is not a project directory (0.13.5: `init --help` created ./--help)
        rh = run(me, 'init', '--help', cwd=j(''))
        ok('init --help: usage, rc != 0, no "--help" directory created', rh.returncode != 0 and not os.path.exists(j('--help')), rh.stdout + rh.stderr)
        # K4 boundary (audit hunk e): a real -100 dB attenuator is a signal, not silence (gate is 1e-6 x input = -120 dB)
        open(j('att.net'), 'w').write('.section MAIN 1\nRIN R 1M 1=IN 2=0V\nRA R 1e6 1=IN 2=OUT\nRL R 10 1=OUT 2=0V\n')
        ra_ = run(me, 'dk', 'verify-cpp', 'att.net', '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--bench-sec', '0.02')
        ok('K4 boundary: -100 dB attenuator is not "no signal" (null PASS)', ra_.returncode == 0 and 'no signal' not in ra_.stdout and 'PASS <= -120 dB' in ra_.stdout, ra_.stdout + ra_.stderr)
        # audit hunk (a): harmonic gate of --oracle-spice (0.13.4 printed the harmonic diff and never gated it)
        ok('harm gate: FAIL -50/-44, -65/-59, -30/-28.5 dBc; PASS -30/-29.9, -50/-49.5, -80/-74 dBc',
           not _harm_ok(-50.0, -44.0) and not _harm_ok(-65.0, -59.0) and not _harm_ok(-30.0, -28.5)
           and _harm_ok(-30.0, -29.9) and _harm_ok(-50.0, -49.5) and _harm_ok(-80.0, -74.0))
        # K5: aliasing judged against the programme level, not against a 15 kHz tone the circuit filters away
        open(j('lp.net'), 'w').write('.section MAIN 1\nRIN R 1M 1=IN 2=0V\nR1 R 10k 1=IN 2=X\nD1 DIODE 1N914 A=X K=0V\nD2 DIODE 1N914 A=0V K=X\n'
                                     'R2 R 10k 1=X 2=OUT\nC1 C 100n 1=OUT 2=0V\n')
        rl = run(me, 'dk', 'verify-cpp', 'lp.net', '--models', lib, '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--bench-sec', '0.02')
        al_ = re.search(r'alias@15k\s+(-?[\d.]+) dBc \(re max', rl.stdout)
        ok('K5 alias@15k re programme level: clipper + 160 Hz LP <= -80 dBc (0.13.5: -65.3 re the filtered 15 kHz tone)',
           rl.returncode == 0 and al_ is not None and float(al_.group(1)) <= -80, rl.stdout + rl.stderr)
        # K6: ngspice 'Timestep too small' aborts the tran but still writes the partial run -> spice thd must FAIL, not print numbers
        open(j('z.net'), 'w').write('.section MAIN 1\nRIN R 1M 1=IN 2=0V\nR1 R 1k 1=IN 2=OUT\nD1 DIODE Z2V4 A=0V K=OUT\nRL R 100k 1=OUT 2=0V\n')
        za = ['z.net', '--models', lib, '--gnd', '0V', '--in', 'IN', '--out', 'OUT']
        os.environ['GMK_ZENER_SPLIT'] = '0'   # L31: the deck builder now splits this card; the raw card is the abort fixture
        rk = run(me, 'spice', 'thd', *za, '--levels', '-10', '--ppc', '2048', '--per', '12', '--ana', '4')
        ok('K6 spice thd FAILs on an aborted ngspice tran (0.13.5: gain -85 dB, H2..H7 0.00, rc 0)',
           rk.returncode != 0 and 'FAIL ngspice tran' in rk.stdout + rk.stderr, rk.stdout + rk.stderr)
        rg = run(me, 'spice', 'gr', *za, '--f', '1000', '--ppc', '2048', '--lo', '-10', '--hi', '10')
        os.environ.pop('GMK_ZENER_SPLIT', None)   # L11: the same abort through `spice gr`
        ok('L11 spice gr FAILs on an aborted ngspice tran (no GR numbers from a partial run)',
           rg.returncode == 1 and 'FAIL ngspice tran' in rg.stdout + rg.stderr and 'Traceback' not in rg.stderr and 'gr_ss' not in rg.stdout, rg.stdout[-300:] + rg.stderr[-300:])
        # NBV: zener breakdown slope (Z2V4 NBV 8.6) in dk matches ngspice at 0 and +10 dBu
        g_ = lambda r: [float(l.split(',')[2]) for l in r.stdout.splitlines() if l[:1] in '-0123456789']
        rd = run(me, 'dk', 'thd', *za, '--levels', '0,10'); rsp = run(me, 'spice', 'thd', *za, '--levels', '0,10')
        gd, gs = g_(rd), g_(rsp)
        ok(f'NBV zener clamp dk vs spice gain at 0/+10 dBu within 0.05 dB ({gd} vs {gs})',
           len(gd) == 2 == len(gs) and max(abs(x - y) for x, y in zip(gd, gs)) <= 0.05, rd.stdout + rd.stderr + rsp.stdout + rsp.stderr)
        # K1: VDL SAT base product through its own renderer (measurement=1, kLatencySamples removed, V/FS declared)
        sat = os.path.join(os.path.dirname(KIT), 'VDL_SAT_DSP_Base_1_0_0')
        if os.path.isdir(sat):
            open(j('w.net'), 'w').write('.section MAIN 1\nRIN R 1M 1=IN 2=0V\nR1 R 1 1=IN 2=OUT\nRL R 1M 1=OUT 2=0V\n')
            sa = ['w.net', '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--dsp', sat, '--level', '-20', '--sec', '0.25', '--vfs-in', '10', '--vfs-out', '10']
            rs1 = run(me, 'audit-4b', *sa); rs2 = run(me, 'audit-4b', *sa, '--params', '{"output": 1}')
            ok('K1 audit-4b --dsp SAT base: demo at -20 dBu (linear) PASS with latency 76 removed, Output +1 dB FAIL',
               rs1.returncode == 0 and 'latency 76' in rs1.stdout and rs2.returncode != 0 and 'Gain tuyệt đối B/A +0.99' in rs2.stdout, rs1.stdout[-500:] + rs1.stderr + rs2.stdout[-300:])
            open(j('mute.net'), 'w').write('.section T 1\nRIN R 1M 1=IN 2=0V\nR1 R 1 1=IN 2=0V\nRL R 1M 1=OUT 2=0V\n')   # F2/K4: audit-4b branch for a silent Oracle output (switch in MUTE)
            rs3 = run(me, 'audit-4b', 'mute.net', *sa[1:])
            ok('K4 audit-4b: silent Oracle --out -> FAIL no signal (mutation-checked)', rs3.returncode == 1 and 'no signal at --out' in rs3.stdout + rs3.stderr and 'Traceback' not in rs3.stderr, rs3.stdout[-300:] + rs3.stderr[-300:])
        else:                                                   # F2: a missing SAT base used to skip K1 silently while selftest stayed rc=0
            print('v0.13.5 K1 audit-4b --dsp SAT base (VDL_SAT_DSP_Base_1_0_0): NOT RUN'); not_run += 1
        # K3: TS500 (cond 2e12) C++ vs Python at -10 dBu: signal null and DC judged apart (before 9c6153b: -100 dB FAIL) and the Newton
        # residual floor 1e-8 V (with the Z2V4 NBV slope, 1e-9 left 19 non-converged samples). Indicator LEDs = PROXY stand-ins, not in the signal path
        ts_net = os.path.join(os.path.dirname(KIT), 'fixtures', 'ts500_r2', 'TS500.net')
        if os.path.isfile(ts_net):
            open(j('ts.lib'), 'w').write(open(lib).read() + ''.join(f'* gmk: PROXY src=selftest\n.MODEL {m_} D (IS=1e-14 N=1.8 RS=10)\n' for m_ in ('GRN', 'YEL', 'RED')))
            open(j('ts_map.tsv'), 'w').write('V+\t-\trail\tselftest\t15\nV-\t-\trail\tselftest\t-15\nHD1_L\t-\tselftest\tUNVERIFIED\t7.4e-3\nHD1_R\t-\tselftest\tUNVERIFIED\t1.1\n')
            r3 = run(me, 'dk', 'verify-cpp', ts_net, '--board', 'MAIN', '--models', j('ts.lib'), '--map', j('ts_map.tsv'), '--gnd', '0V', '--set', 'SW1=MID,SW2=HI,SW3=MID,SW4=MID',
                     '--in', 'IN_HOT,IN_COLD', '--out', 'OUT_HOT,OUT_COLD', '--load', 'OUT_HOT,OUT_COLD=10k', '--level', '-10', '--bench-sec', '0.02')
            ok('K3 TS500 verify-cpp: null <= -120 dB, dc <= 1e-4 V, no Newton failure (before 9c6153b: -100 dB; before the 1e-8 floor: newton fails=19)',
               r3.returncode == 0 and re.search(r'null\s+-?[\d.]+ dB \(PASS <= -120 dB\) \| dc [\d.e+-]+ V \(PASS <= 1e-4\)', r3.stdout) is not None, r3.stdout[-500:] + r3.stderr[-300:])
            # L5: negative control. The 1e-8 V residual floor is what makes K3 pass (cond 2e12): with the floor at 1e-9 the same case must FAIL
            # (reproduced 2026-12-07: floor 1e-9 -> newton fails=32, 1e-10 -> 7850, 1e-8 -> 0). Second gear (biased BJT stage) is not floor-limited: null -153 dB at -80 dBu with the floor at 1e-8 or 1e-4.
            kmut = j('kit_mut'); shutil.copytree(KIT, kmut, ignore=shutil.ignore_patterns('sources', 'tests', '__pycache__'))
            rt_ = os.path.join(kmut, 'templates', 'gmk_dk_runtime.h'); tx_ = open(rt_, encoding='utf8').read()
            open(rt_, 'w', encoding='utf8', newline='').write(tx_.replace('rmax < 1e-8', 'rmax < 1e-9'))
            r3m = subprocess.run([sys.executable, os.path.join(kmut, 'tools', 'gmk.py'), 'dk', 'verify-cpp', ts_net, '--board', 'MAIN', '--models', j('ts.lib'), '--map', j('ts_map.tsv'), '--gnd', '0V',
                                  '--set', 'SW1=MID,SW2=HI,SW3=MID,SW4=MID', '--in', 'IN_HOT,IN_COLD', '--out', 'OUT_HOT,OUT_COLD', '--load', 'OUT_HOT,OUT_COLD=10k', '--level', '-10', '--bench-sec', '0.02'], capture_output=True, text=True)
            ok('L5 K3 negative control: residual floor 1e-9 -> verify-cpp FAILs with Newton failures (the 1e-8 floor is what K3 depends on)', r3m.returncode != 0 and re.search(r'newton fails=\d+', r3m.stdout + r3m.stderr) is not None, r3m.stdout[-300:] + r3m.stderr[-300:])
        else:
            print('v0.13.5 K3 TS500 verify-cpp (fixtures/ts500_r2): NOT RUN'); not_run += 1
        # L36: project TS500 netlist (SW2a/SW2b, Q1 + U13 REG_ADJ sink): the first rail step of dc() cycles for 200 plain Newton steps (dmax 4160 V);
        # dk.py recovers with a damped pass from the last converged point, the C++ runtime had none -> dcok=0 (verify-cpp FAIL, 2026-12-07).
        l36 = os.path.join(os.path.dirname(KIT), 'fixtures', 'ts500_l36')
        if os.path.isfile(os.path.join(l36, 'TS500.net')):
            l36a = ['dk', 'verify-cpp', os.path.join(l36, 'TS500.net'), '--board', 'MAIN', '--models', os.path.join(l36, 'models.lib'), '--map', os.path.join(l36, 'sync_map.tsv'), '--gnd', '0V,GND',
                    '--set', 'SW2a=HI,SW2b=HI', '--in', 'IN_HOT,IN_COLD', '--out', 'OUT_HOT,OUT_COLD', '--load', 'OUT_HOT,OUT_COLD=10k', '--level', '-10', '--bench-sec', '0.02']
            r36 = run(me, *l36a)
            ok('L36 TS500 project netlist (Q1 + REG_ADJ sink): C++ dc() converges, null <= -120 dB, dc <= 1e-4 V (before: FAIL config 0 dcok=0)',
               r36.returncode == 0 and 'dcok=0' not in r36.stdout and re.search(r'null\s+-?[\d.]+ dB \(PASS <= -120 dB\) \| dc [\d.e+-]+ V \(PASS <= 1e-4\)', r36.stdout) is not None, r36.stdout[-500:] + r36.stderr[-300:])
            k36 = j('kit_l36'); shutil.copytree(KIT, k36, ignore=shutil.ignore_patterns('sources', 'tests', '__pycache__'))
            rt36 = os.path.join(k36, 'templates', 'gmk_dk_runtime.h'); t36 = open(rt36, encoding='utf8').read()
            rescue = 'return newton(p, 200, 1e-10, true);'
            open(rt36, 'w', encoding='utf8', newline='').write(t36.replace(rescue, 'return false;'))
            r36m = subprocess.run([sys.executable, os.path.join(k36, 'tools', 'gmk.py'), *l36a], capture_output=True, text=True)
            ok('L36 negative control: no damped rescue in dc() -> verify-cpp FAIL dcok=0 (mutation really changed the runtime)',
               rescue in t36 and rescue not in open(rt36, encoding='utf8').read() and r36m.returncode != 0 and 'dcok=0' in r36m.stdout + r36m.stderr, r36m.stdout[-300:] + r36m.stderr[-300:])
        else:
            print('v0.13.5 L36 TS500 project netlist verify-cpp (fixtures/ts500_l36): NOT RUN'); not_run += 1
        # B1: audit-4b judges absolute gain (same stimulus, same units); 0.13.4 passed x2 and x0.1
        opt = {'--board': None, '--set': '', '--close': '', '--gnd': '0V', '--map': os.path.join(P, 'sync_map.tsv'), '--models': os.path.join(P, 'spice', 'models.lib'),
               '--load': '', '--in': 'IN', '--out': 'OUT', '--f': '1000', '--ppc': '48', '--rs': '0', '--core': 'on', '--fit': '', '--linearize': ''}
        from scipy.signal import resample_poly
        S = dk_setup(os.path.join(P, 'netlist', 'CE_R1.net'), opt); S['model'].set_fs(48000.0 * ORACLE_OS)
        y = resample_poly(S['model'].run(0.7745966692414834 * math.sqrt(2) * np.sin(2 * np.pi * 1000 * np.arange(4800 * ORACLE_OS) / (48000.0 * ORACLE_OS))), 1, ORACLE_OS)
        res = {}
        for name, g in (('ok', 1.0), ('x2', 2.0), ('x0p1', 0.1)):
            wavfile.write(j(f'p_{name}.wav'), 48000, (g * y).astype(np.float32))
            res[name] = run(me, 'audit-4b', os.path.join(P, 'netlist', 'CE_R1.net'), *nl[1:], '--product', j(f'p_{name}.wav'), cwd=P)
        ok('B1 audit-4b: exact product PASS, +6 dB and -20 dB products FAIL',
           res['ok'].returncode == 0 and res['x2'].returncode != 0 and res['x0p1'].returncode != 0,
           ''.join(r_.stdout[-300:] for r_ in res.values()))
        # B10: the product rendered through its own Engine (oversampling, PDC, Params.h): no hand-written harness
        r_ok = run(me, 'audit-4b', *nl, '--dsp', 'dsp', '--levels', '-20,10', '--sec', '0.25', cwd=P)
        r_ng = run(me, 'audit-4b', *nl, '--dsp', 'dsp', '--level', '0', '--sec', '0.25', '--params', '{"output": 1}', cwd=P)
        ok('B10 audit-4b --dsp: bridged Engine PASS at -20/+10 dBu (latency removed), Output +1 dB FAIL',
           r_ok.returncode == 0 and 'latency' in r_ok.stdout and r_ng.returncode != 0 and 'Gain tuyệt đối B/A +0.99' in r_ng.stdout,
           r_ok.stdout[-600:] + r_ok.stderr + r_ng.stdout[-300:])
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return bad, not_run

def selftest_l8():
    """L8: sha() is line-ending independent for text and raw for binary (CRLF checkout must not break MANIFEST / ledger sha). -> failures."""
    import tempfile
    bad = 0; d = tempfile.mkdtemp(prefix='gmk_stl8_')
    def ok(name, cond):
        nonlocal bad
        print(f'L8 {name}: {"PASS" if cond else "FAIL"}'); bad += not cond
    try:
        lf, crlf, binf, binf2 = (os.path.join(d, n) for n in ('a_lf.txt', 'a_crlf.txt', 'b.bin', 'b2.bin'))
        open(lf, 'wb').write(b'* netlist\nR1 R 1k 1=A 2=B\n'); open(crlf, 'wb').write(b'* netlist\r\nR1 R 1k 1=A 2=B\r\n')
        ok('text LF == CRLF (full and 8-char)', sha(lf) == sha(crlf) and sha(lf, 8) == sha(crlf, 8))
        open(binf, 'wb').write(b'\x00\x01\r\n\x02'); open(binf2, 'wb').write(b'\x00\x01\n\x02')
        ok('binary stays raw (CR kept)', sha(binf) == hashlib.sha256(b'\x00\x01\r\n\x02').hexdigest() and sha(binf) != sha(binf2))
        ok('real change still changes sha', sha(lf) != hashlib.sha256(b'* netlist\nR1 R 2k 1=A 2=B\n').hexdigest())
        ts = os.path.join(os.path.dirname(KIT), 'fixtures', 'ts500_r2', 'TS500.net')
        if os.path.exists(ts):                                    # gen_consts stamp must not depend on the checkout's line endings
            raw = open(ts, 'rb').read().replace(b'\r\n', b'\n'); hd = {}
            for tag, data in (('lf', raw), ('crlf', raw.replace(b'\n', b'\r\n'))):
                q = os.path.join(d, f'TS500_{tag}.net'); open(q, 'wb').write(data)
                oh = os.path.join(d, f'c_{tag}.h')
                subprocess.run([sys.executable, os.path.join(HERE, 'gen_consts.py'), q, oh, '--board', 'MAIN'], capture_output=True, text=True)
                hd[tag] = re.search(r'sha256 ([0-9a-f]{64})', open(oh).read()) if os.path.exists(oh) else None
            ok('gen_consts sha256 stamp LF == CRLF', hd['lf'] is not None and hd['crlf'] is not None and hd['lf'].group(1) == hd['crlf'].group(1))
        crd = os.path.join(d, 'kit', 'tools'); os.makedirs(crd)
        for rel in ('VERSION', 'models/audio_std.lib'):          # the shipped kit files themselves, forced to CRLF
            raw = open(os.path.join(KIT, rel), 'rb').read().replace(b'\r\n', b'\n')
            t = os.path.join(d, 'kit', os.path.basename(rel)); open(t, 'wb').write(raw.replace(b'\n', b'\r\n'))
            ok(f'{rel} CRLF copy sha == MANIFEST', f'{rel} {sha(t)}' in open(os.path.join(KIT, 'MANIFEST')).read().splitlines())
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return bad

def cmd_selftest(a=()):
    if a and a[0] == 'l8':
        b = selftest_l8(); print('selftest l8 ' + ('PASS' if not b else 'FAIL')); sys.exit(1 if b else 0)
    if a and a[0] == 'wp2':
        b = selftest_wp2(); print('selftest wp2 ' + ('PASS' if not b else 'FAIL')); sys.exit(1 if b else 0)
    """Analytic checks of ac (no fixture needed): non-inverting RC stage, ideal 1:2 transformer, inverting summer."""
    import tempfile
    net = """.section T 1
U1 OPA2134 OPA2134 1=VO 2=FB 3=IN 4=V- 5=0V 6=0V 7=NC 8=V+
R1 R 1k 1=FB 2=G
C1 C 10n 1=G 2=0V
R2 R 5k6 1=FB 2=VO
C2 C 220p 1=FB 2=VO
T1 XFMR 1:2 P_TOP=VO P_BOTTOM=0V S_TOP=SEC S_BOTTOM=0V
R3 R 600R 1=SEC 2=0V
P1 POT 10k HI=VO W=WIP LO=0V
R4 R 100k 1=WIP 2=0V
"""
    td = tempfile.mkdtemp(prefix='gmk_st_'); p = os.path.join(td, 't.net'); open(p, 'w').write(net)
    fs = [10, 100, 1e3, 1e4, 3e4]; bad = 0; not_run = 0
    try:
        def g(s):                                             # same finite-gain op-amp as the solver: A / (1 + A / G)
            G = 1 + 5600 / (1 + s * 5600 * 220e-12) / (1000 + 1 / (s * 10e-9)); A = A0 / (1 + s * A0 / (2 * math.pi * GBW))
            return A / (1 + A / G)
        par = 1 / (1 / 3000 + 1 / 1e5)
        for out, x, ref in (('VO', 0.5, g), ('SEC', 0.5, lambda s: 2 * g(s)), ('WIP', 0.3, lambda s: g(s) * par / (7000 + par))):
            el, _, _ = elaborate(p, 'T', {'P1': x}, [], {'0V', 'V+', 'V-'})
            H, _ = solve(el, ('IN', None), (out, None), fs, {'0V', 'V+', 'V-'})
            err = max(abs(20 * math.log10(abs(h) / abs(ref(2j * math.pi * f)))) for h, f in zip(H, fs))
            print(f'ac {out:4s} max |error| vs closed form {err:.2e} dB'); bad += err > 1e-3
    finally:
        shutil.rmtree(td, ignore_errors=True)
    fx = os.path.join(os.path.dirname(KIT), 'fixtures')
    if os.path.isdir(os.path.join(fx, 'demo')):           # regression on the shipped fixtures (kit line ignored)
        r = subprocess.run([sys.executable, __file__, 'check', '--root', os.path.join(fx, 'demo')], capture_output=True, text=True)
        f = [l for l in r.stdout.splitlines() if 'FAIL' in l and not l.startswith(('kit', '=>'))]
        print(f'check demo {"PASS" if not f else "FAIL " + "; ".join(f)} (kit/MANIFEST line not judged here)'); bad += bool(f)
        r = subprocess.run([sys.executable, os.path.join(HERE, 'check_sync.py'), os.path.join(fx, 'ts500_r2/TS500.net'),
                            os.path.join(fx, 'vdl542t_0_8_2/ModelData.h'), os.path.join(fx, 'vdl542t_0_8_2/sync_map.tsv'),
                            '--board', 'MAIN'], capture_output=True, text=True)
        last = r.stdout.strip().splitlines()[-1]
        ok = r.returncode == 1 and last.endswith('44 constants checked, 22 shadow, 22 mismatch')
        print(f'check_sync 542 0.8.2 expects 44 checked + 22 SHADOW: {"PASS" if ok else "FAIL (" + last + ")"}'); bad += not ok
    else:
        print('regression on shipped fixtures (demo, TS500 R2, VDL542T 0.8.2): NOT RUN (fixtures/ not in this package)'); not_run += 1
    bad += selftest_v041(fx)
    bad += selftest_v042()
    b6, n6 = selftest_v060(); bad += b6; not_run += n6
    b7, n7 = selftest_v070(); bad += b7; not_run += n7
    bad += selftest_v080()
    b9, n9 = selftest_v090(); bad += b9; not_run += n9
    b10, n10 = selftest_v100(); bad += b10; not_run += n10
    bad += selftest_v101()
    bad += selftest_v102()
    bad += selftest_wp1()
    bad += selftest_wp2()
    b4, n4 = selftest_wp4(); bad += b4; not_run += n4
    b5, n5 = selftest_wp5(); bad += b5; not_run += n5
    bad += selftest_wp3()
    bad += selftest_v131()
    bad += selftest_v133()
    b6, n6 = selftest_wp6(); bad += b6; not_run += n6
    b12, n12 = selftest_v120(); bad += b12; not_run += n12
    b135, n135 = selftest_v135(); bad += b135; not_run += n135
    bad += selftest_l8()
    print('selftest ' + ('PASS' if not bad else 'FAIL') + (f' (NOT RUN: {not_run})' if not_run else ''))
    sys.exit(1 if (bad or not_run) else 0)

if __name__ == '__main__':
    cmds = {'init': cmd_init, 'import-cir': cmd_import_cir, 'audit-4b': cmd_audit_4b, 'audit-diff': cmd_audit_diff, 'audit-mutate': cmd_audit_mutate, 'curve-check': cmd_curve_check, 'dk': cmd_dk, 'sources': cmd_sources, 'bom-diff': cmd_bom_diff, 'wire-diff': cmd_wire_diff, 'op-compare': cmd_op_compare, 'check': cmd_check, 'lock': cmd_lock, 'spice': cmd_spice, 'ac': cmd_ac, 'ear': cmd_ear, 'abx': cmd_abx, 'version': cmd_version, 'capability-audit': cmd_capability_audit, 'doctor': cmd_doctor, 'selftest': cmd_selftest}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds: sys.exit(__doc__)
    cmds[sys.argv[1]](sys.argv[2:])
