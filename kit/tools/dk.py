#!/usr/bin/env python3
"""dk.py — nodal DK model from the elaborated netlist (Gear Mod Kit, version in ../VERSION). Used by `gmk.py dk`.

Linear part (v0.8 / P1). Same element list and same element models as `gmk.py ac` (elaborate()):
  R, C, L, switch/pot halves as R, op-amp = A0 / (1 + s A0 / (2 pi GBW)), XFMR ideal or coupled (--map).
Descriptor MNA:  G x + Cd dx/dt = b u,   Cd = U Q  (one column of U / row of Q per reactive element).
Trapezoidal companion per reactive element (K = 2 fs):
  x_n = Ainv (b u_n + U s_{n-1}),   s_n = 2K Q x_n - s_{n-1},   y_n = d x_n,   Ainv = (G + K Cd)^-1
State space:  s_n = A s_{n-1} + B u_n,  y_n = C s_{n-1} + D u_n,  H(z) = D + C (zI - A)^-1 B  =  H_ac(s = K (z-1)/(z+1)).
Parallel capacitors on the same node pair are merged (one state). Capacitor loops leave unexcited modes at z = -1.
"""
import math
import numpy as np


def build(el, src, out, gnd, A0, GBW, GMIN, RW, vsrc=None, extra_nodes=(), nl_opamps=()):
    """-> dict with G, Cd, U, Q, b, d, n (unknowns), states (names). Stamps written independently of gmk.solve."""
    nodes = {}

    def ix(n):
        if n is None or n in gnd: return -1
        return nodes.setdefault(n, len(nodes))

    drop = {e[1] for e in el if e[0] == 'A' and e[2] == src[0]}
    el = [e for e in el if e[1] not in drop]
    el, islands = prune(el, [n for v in (vsrc or [('src', src[0], src[1], 0, 0)]) for n in v[1:3]] + list(extra_nodes), gnd)
    caps = {}
    for e in el:                                          # merge parallel capacitors (same unordered node pair)
        if e[0] == 'C':
            k = tuple(sorted((e[2], e[3])))
            caps.setdefault(k, [0.0, []]); caps[k][0] += e[4]; caps[k][1].append(e[1])
    el = [e for e in el if e[0] != 'C'] + [('C', '+'.join(v[1]), k[0], k[1], v[0]) for k, v in caps.items()]
    for e in el:
        if e[0] in 'RCL': ix(e[2]); ix(e[3])
        elif e[0] == 'A': [ix(n) for n in e[2:5]]
        elif e[0] == 'X': [ix(n) for a, b, _ in e[2] for n in (a, b)]
        elif e[0] == 'XL': [ix(n) for a, b, _, _ in e[2] for n in (a, b)]
        elif e[0] == 'F': ix(e[2]); ix(e[3])
        elif e[0] == 'REG': [ix(n) for n in e[2:5]]
    vs = vsrc or [('src', src[0], src[1], 1.0, 0.0)]
    for _, p_, n_, _, _ in vs: ix(p_); ix(n_)
    for n in extra_nodes: ix(n)
    for n in (*src, *out):
        if n and n not in gnd and n not in nodes: raise SystemExit(f'FAIL node {n} is not on the modelled circuit')
    N = len(nodes); extra = [f'V:{v[0]}' for v in vs]
    for e in el:
        if e[0] == 'A':
            extra.append('A:' + e[1])
            if e[1] in nl_opamps: extra.append('AX:' + e[1])     # internal pole node x: stage 1 (slew limit) -> pole -> stage 2 (rail clamp) -> output
        elif e[0] == 'X': extra += [f'W:{e[1]}.{k}' for k in range(len(e[2]))]
        elif e[0] == 'XL': extra += [f'M:{e[1]}.{k}' for k in range(len(e[2]))]
        elif e[0] == 'L': extra.append('L:' + e[1])
        elif e[0] == 'F': extra.append('F:' + e[1])
        elif e[0] == 'REG': extra.append('G:' + e[1])
    M = N + len(extra); pos = {name: N + i for i, name in enumerate(extra)}
    G = np.zeros((M, M)); b = np.zeros(M); bdc = np.zeros(M); Ucols, Qrows, states = [], [], []
    for k in range(N): G[k, k] += GMIN

    def g2(a, c, y):
        ia, ic = ix(a), ix(c)
        if ia >= 0: G[ia, ia] += y
        if ic >= 0: G[ic, ic] += y
        if ia >= 0 and ic >= 0: G[ia, ic] -= y; G[ic, ia] -= y

    def branch(k, a, c):                                  # current unknown k leaves a, enters c; row k gets Va - Vc
        ia, ic = ix(a), ix(c)
        if ia >= 0: G[ia, k] += 1; G[k, ia] += 1
        if ic >= 0: G[ic, k] -= 1; G[k, ic] -= 1

    def unit(i):
        v = np.zeros(M)
        if i >= 0: v[i] = 1.0
        return v

    for name, p_, n_, cu, dc in vs:
        k = pos[f'V:{name}']; branch(k, p_, n_); b[k] = cu; bdc[k] = dc
    wind = {}
    for e in el:
        t = e[0]
        if t == 'R': g2(e[2], e[3], 1.0 / e[4])
        elif t == 'C':
            u = unit(ix(e[2])) - unit(ix(e[3]))
            Ucols.append(u); Qrows.append(e[4] * u); states.append(f'C {e[1]}')
        elif t == 'L':
            k = pos['L:' + e[1]]; branch(k, e[2], e[3])     # row: Va - Vb - L di/dt = 0
            Ucols.append(unit(k)); Qrows.append(-e[4] * unit(k)); states.append(f'L {e[1]}')
        elif t == 'A':
            k = pos['A:' + e[1]]; o, p, m = e[2], e[3], e[4]
            io = ix(o)
            if io >= 0: G[io, k] += 1; G[k, io] += 1        # output current unknown; row: v_o (1 + s tau) - A0 v_d = 0
            if e[1] not in nl_opamps:
                if ix(p) >= 0: G[k, ix(p)] -= A0
                if ix(m) >= 0: G[k, ix(m)] += A0
                Ucols.append(unit(k)); Qrows.append(A0 / (2 * math.pi * GBW) * unit(io)); states.append(f'opamp pole {e[1]}')
            else:                                         # row k: v_o = g(x) (device OPAMP_O); row kx: x (1 + s tau) = f1(v_d) (device OPAMP); pole on x, not on the output
                kx = pos['AX:' + e[1]]; G[kx, kx] += 1.0
                Ucols.append(unit(kx)); Qrows.append(A0 / (2 * math.pi * GBW) * unit(kx)); states.append(f'opamp pole {e[1]}')
        elif t == 'F':                                    # core flux of winding 0: lam' + lam/tau = Va - Vb - R i_w
            k = pos['F:' + e[1]]; ia, ib = ix(e[2]), ix(e[3])
            if ia >= 0: G[k, ia] -= 1
            if ib >= 0: G[k, ib] += 1
            G[k, pos[e[4]]] += e[5]; G[k, k] += 1.0 / e[6]
            Ucols.append(unit(k)); Qrows.append(unit(k)); states.append(f'flux {e[1]}')
        elif t == 'REG':                                  # ideal LDO: v(out) - v(adj) = vref (DC only); -i_k leaves IN and enters ADJ
            k = pos['G:' + e[1]]; branch(k, e[3], e[4]); bdc[k] = e[5]
            if ix(e[2]) >= 0: G[ix(e[2]), k] -= 1
            if ix(e[4]) >= 0: G[ix(e[4]), k] += 1
        elif t == 'X':
            for j, w in enumerate(e[2]): wind.setdefault(e[1], []).append((pos[f'W:{e[1]}.{j}'], w))
        elif t == 'XL':
            ks = [pos[f'M:{e[1]}.{j}'] for j in range(len(e[2]))]
            Lm = np.array([[w[2] if i == j else e[3] * math.sqrt(w[2] * v[2]) for j, v in enumerate(e[2])] for i, w in enumerate(e[2])])
            for kk, (a, c, L, R) in zip(ks, e[2]): branch(kk, a, c); G[kk, kk] -= R
            for i, kk in enumerate(ks):
                Ucols.append(unit(kk)); Qrows.append(-sum(Lm[i, j] * unit(kj) for j, kj in enumerate(ks))); states.append(f'XFMR {e[1]}.{i}')
    for ref, ws in wind.items():                          # ideal multi-winding transformer, same equations as gmk.solve
        (k1, (a1, b1, n1)) = ws[0]
        for k, (a, c, nk) in ws:
            if ix(a) >= 0: G[ix(a), k] += 1
            if ix(c) >= 0: G[ix(c), k] -= 1
        for k, (a, c, nk) in ws[1:]:
            for node, sg in ((a, n1), (c, -n1), (a1, -nk), (b1, nk)):
                if ix(node) >= 0: G[k, ix(node)] += sg
            G[k, k] -= n1 * RW; G[k, k1] += nk * RW
        for k, (a, c, nk) in ws: G[k1, k] += nk
    U = np.array(Ucols).T if Ucols else np.zeros((M, 0)); Q = np.array(Qrows) if Qrows else np.zeros((0, M))
    d = unit(ix(out[0])) - unit(ix(out[1]))
    return dict(G=G, U=U, Q=Q, Cd=U @ Q, b=b, bu=b, bdc=bdc, d=d, M=M, states=states, drop=sorted(drop), nodes=nodes, unit=unit,
                ix=ix, islands=islands, pos=pos)


def eq_cond(A):
    """condition number after row/column equilibration (what an LU with scaling sees); raw cond is dominated by GMIN."""
    r = 1 / np.sqrt(np.abs(A).max(1)); c = 1 / np.sqrt(np.abs(A).max(0))
    return float(np.linalg.cond(A * r[:, None] * c[None, :]))


def dc_floating(el, groups, gnd):
    """node groups with no DC path to ground (through R, L, windings, op-amp outputs, sources, devices): their common
    mode is held only by GMIN. groups = extra node lists that conduct (sources, device terminals)."""
    par = {}
    def f(n):
        while par.setdefault(n, n) != n: par[n] = par[par[n]]; n = par[n]
        return n
    G0 = '__gnd__'; nn = lambda n: G0 if (n is None or n in gnd) else n
    links = []
    for e in el:
        if e[0] in 'RL': links.append([e[2], e[3]])
        elif e[0] == 'A': links.append([e[2], None])
        elif e[0] == 'REG': links.append([e[3], e[4]])
        elif e[0] in ('X', 'XL'): links += [[w[0], w[1]] for w in e[2]]
    for g in list(groups) + links:
        g = [nn(n) for n in g]
        for n in g[1:]: par[f(g[0])] = f(n)
    allnodes = {nn(n) for e in el for n in element_nodes(e)}
    out = {}
    for n in allnodes:
        if f(n) != f(G0): out.setdefault(f(n), []).append(n)
    return sorted(sorted(v) for v in out.values())


def element_nodes(e):
    if e[0] in 'RCL': return [e[2], e[3]]
    if e[0] == 'A': return list(e[2:5])
    if e[0] in ('X', 'XL'): return [n for w in e[2] for n in w[:2]]
    if e[0] == 'F': return [e[2], e[3]]
    if e[0] == 'REG': return [e[2], e[3], e[4]]
    return []


def prune(el, keep, gnd):
    """drop elements on islands: node groups joined to no source, rail, device or ground (open switch positions, unused
    taps). They only add GMIN-held nodes (cond ~1e19) and never carry signal. Returns (elements, removed refs)."""
    par = {}
    def f(n):
        while par.setdefault(n, n) != n: par[n] = par[par[n]]; n = par[n]
        return n
    G0 = '__gnd__'
    nn = lambda n: G0 if (n is None or n in gnd) else n
    for e in el:
        ns = [nn(n) for n in element_nodes(e)]
        for n in ns[1:]: par[f(ns[0])] = f(n)
    live = {f(G0)} | {f(nn(n)) for n in keep if n is not None}
    out = [e for e in el if not element_nodes(e) or f(nn(element_nodes(e)[0])) in live]
    return out, sorted(e[1] for e in el if e not in out)


def fr_s(m, freqs):
    """H(s) of the descriptor system (consistency with gmk.solve)."""
    return np.array([m['d'] @ np.linalg.solve(m['G'] + 2j * math.pi * f * m['Cd'], m['b']) for f in freqs])


def discretize(m, fs):
    K = 2.0 * fs
    Aw = m['G'] + K * m['Cd']
    try:
        Ainv_b = np.linalg.solve(Aw, m['b']); Ainv_U = np.linalg.solve(Aw, m['U']) if m['U'].shape[1] else np.zeros((m['M'], 0))
    except np.linalg.LinAlgError:
        raise SystemExit('FAIL singular circuit: two sources drive one node or a part loop has no reference to ground')
    n = m['U'].shape[1]
    A = 2 * K * m['Q'] @ Ainv_U - np.eye(n)
    B = 2 * K * m['Q'] @ Ainv_b
    C = m['d'] @ Ainv_U
    D = float(m['d'] @ Ainv_b)
    return dict(A=A, B=B, C=C, D=D, fs=fs, cond=eq_cond(Aw),
                rho=float(max(abs(np.linalg.eigvals(A)))) if n else 0.0, n=n)


def fr_z(ss, freqs):
    n = ss['A'].shape[0]; out = []
    for f in freqs:
        z = np.exp(2j * math.pi * f / ss['fs'])
        out.append(ss['D'] + (ss['C'] @ np.linalg.solve(z * np.eye(n) - ss['A'], ss['B']) if n else 0))
    return np.array(out)


def warp(freqs, fs):
    """analog frequency that the bilinear map sends to digital f: K tan(pi f / fs) / (2 pi)."""
    return [2 * fs * math.tan(math.pi * f / fs) / (2 * math.pi) for f in freqs]


def simulate(ss, u):
    """time-domain recursion, float64: y_n = C s_{n-1} + D u_n; s_n = A s_{n-1} + B u_n."""
    A, B, C, D = ss['A'], ss['B'], ss['C'], ss['D']
    s = np.zeros(A.shape[0]); y = np.empty(len(u))
    for i, x in enumerate(u):
        y[i] = C @ s + D * x
        s = A @ s + B * x
    return y


# ================================================================ non-linear part (v0.9 / P2)
# Device equations = SPICE3/ngspice DC equations (Gummel-Poon without charges, Shockley diode), so that ngspice run on
# the `matched` model card (same parameters, charges and RB modulation removed) is a pure test of this solver.
VT = 1.38064852e-23 / 1.6021766208e-19 * 300.15          # ngspice-42 constants at TNOM 27 C
BJT_KEYS = ('IS', 'BF', 'BR', 'NF', 'NR', 'VAF', 'VAR', 'IKF', 'IKR', 'ISE', 'NE', 'ISC', 'NC', 'NKF', 'RB', 'RC', 'RE')
DIODE_KEYS = ('IS', 'N', 'RS', 'BV', 'IBV', 'NBV')   # NBV: breakdown emission (ngspice); absent = N
JFET_KEYS = ('VTO', 'BETA', 'LAMBDA', 'IS', 'N', 'RD', 'RS')
TRIODE_KEYS = ('MU', 'EX', 'KG1', 'KP', 'KVB', 'ISG', 'NG')
OPAMP_KEYS = ('A0', 'GBW', 'VHR', 'SR')
OPTO_KEYS = ('IS_LED', 'N_LED', 'R_LED', 'I_REF', 'R_DARK', 'R_ON', 'GAMMA', 'TAU_A', 'TAU_R', 'R_MIN')
VCA_KEYS = ('EC_MV', 'R_IN', 'I_MAX')
OTA_KEYS = ('VT_OTA', 'IS_ABC', 'N_ABC')
PENTODE_KEYS = ('MU', 'EX', 'KG1', 'KG2', 'KP', 'KVB', 'ISG', 'NG')
BJT_DEF = dict(IS=1e-16, BF=100, BR=1, NF=1, NR=1, VAF=0, VAR=0, IKF=0, IKR=0, ISE=0, NE=1.5, ISC=0, NC=2, NKF=0.5, RB=0, RC=0, RE=0)
DIODE_DEF = dict(IS=1e-14, N=1, RS=0, BV=0, IBV=1e-3)
JFET_DEF = dict(VTO=-2.0, BETA=1e-4, LAMBDA=0.0, IS=1e-14, N=1.0, RD=0.0, RS=0.0)
TRIODE_DEF = dict(MU=100.0, EX=1.4, KG1=1060.0, KP=600.0, KVB=300.0, ISG=0.0, NG=1.5)
OPAMP_DEF = dict(A0=1e5, GBW=1e7, VHR=1.5, SR=1e7)   # SR in V/s (default 10 V/us, generic; datasheet value in the .MODEL OPAMP card)
OPTO_DEF = dict(IS_LED=1e-12, N_LED=2.0, R_LED=100.0, I_REF=0.01, R_DARK=1e6, R_ON=200.0, GAMMA=1.0, TAU_A=0.005, TAU_R=0.050, R_MIN=0.0, U_CELL=0.0)
VCA_DEF = dict(EC_MV=6.1e-3, R_IN=1.0, I_MAX=2e-3)
OTA_DEF = dict(VT_OTA=VT, IS_ABC=1e-12, N_ABC=2.0)
PENTODE_DEF = dict(MU=9.6, EX=1.5, KG1=1770.33, KG2=11073.8, KP=36.3127, KVB=30.0, ISG=0.0, NG=1.5)


RESID_FLOOR = 1e-8      # V: Newton residual floor, same as the C++ runtime (TS500 cond(Aw) 3e12: rounding floor of the residual is 1e-9..6e-9; ngspice VNTOL is 1e-6)
_SPICE_SCALE = {'f': 1e-15, 'p': 1e-12, 'n': 1e-9, 'u': 1e-6, 'm': 1e-3, 'k': 1e3, 'meg': 1e6, 'g': 1e9, 't': 1e12}

def _spice_num(v):
    import re as _re
    m = _re.fullmatch(r'([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)(meg|[fpnumkgt])?(?:hz|ohm|sec|v|a|f|h|s)?', v, _re.I)
    if not m: return None
    return float(m.group(1)) * (_SPICE_SCALE[m.group(2).lower()] if m.group(2) else 1.0)

def parse_models(path):
    """-> {NAME: (kind, {PARAM: value})} from .MODEL cards (+ continuation lines, * comments)."""
    import re as _re
    text, cards = [], {}
    for l in open(path, encoding='utf8', errors='replace'):
        l = l.split(';')[0].rstrip()
        if not l.strip() or l.lstrip().startswith('*'): continue
        if l.lstrip().startswith('+') and text: text[-1] += ' ' + l.lstrip()[1:]
        else: text.append(l)
    for l in text:
        f = l.replace('(', ' ').replace(')', ' ').split()
        if len(f) >= 3 and f[0].lower() == '.model':
            p = {}
            for k, v in _re.findall(r'(\w+)\s*=\s*([^\s=]+)', ' '.join(f[3:])):
                x = _spice_num(v)
                if x is None:
                    raise SystemExit(f'FAIL {path}: model {f[1]} param {k}={v} is not a SPICE number')
                p[k.upper()] = x
            cards[f[1].upper()] = (f[2].lower(), p)
    return cards


def matched_card(name, kind, p):
    if kind in ('npn', 'pnp'): keys = BJT_KEYS
    elif kind in ('njf', 'pjf'): keys = JFET_KEYS
    elif kind == 'triode': keys = TRIODE_KEYS
    elif kind == 'opamp': keys = OPAMP_KEYS
    elif kind == 'opto': keys = OPTO_KEYS
    elif kind == 'vca': keys = VCA_KEYS
    elif kind == 'ota': keys = OTA_KEYS
    elif kind == 'pentode': keys = PENTODE_KEYS
    else: keys = DIODE_KEYS
    kept = {k: p[k] for k in keys if k in p}
    return f'.MODEL {name} {kind} (' + ' '.join(f'{k}={v:g}' for k, v in kept.items()) + ')', sorted(set(p) - set(kept))


def pnjlim(vnew, vold, vt, vcrit):
    if vnew > vcrit and abs(vnew - vold) > 2 * vt:
        if vold > 0:
            arg = 1 + (vnew - vold) / vt
            return vold + vt * math.log(arg) if arg > 0 else vcrit
        return min(vcrit, vt * math.log(vnew / vt))
    return vnew


class Devices:
    """Junction voltages v (2 per BJT: vbe, vbc; 1 per diode) -> device currents i (2 per BJT: Ic, Ib; 1 per diode), Jacobian."""

    def __init__(self, devs, gmin=1e-12):
        self.d = devs; self.gmin = gmin

    def eval(self, v):
        nv = len(v); i = np.zeros(nv); J = np.zeros((nv, nv)); g = self.gmin
        for dv in self.d:
            k, p = dv['k'], dv['p']
            if dv['kind'] == 'CORE':                      # excess magnetising current beyond linear Lm + optional HYST
                ls, L, l0 = p['LS'], p['LM'], p['L0']; a = (v[k] + l0) / ls
                a0 = max(-50.0, min(50.0, l0 / ls)); c0 = math.cosh(a0); s0 = math.sinh(a0); ac = max(-50.0, min(50.0, a)); sh = math.sinh(ac) + (a - ac) * math.cosh(ac); ch = math.cosh(ac)
                ik = ls / L * (sh - s0) - c0 * v[k] / L; gk = (ch - c0) / L
                hyst = p.get('HYST', 0.0)
                if hyst > 0.0:
                    lh = p.get('L_HIST', 0.0); th = math.tanh((v[k] - lh) / ls)
                    ik += hyst * th; gk += hyst * (1.0 - th * th) / ls
                i[k], J[k, k] = ik, gk
                continue
            if dv['kind'] == 'D':
                vt = p['N'] * VT; e = math.exp(min(v[k] / vt, 200.0))
                ik = p['IS'] * (math.expm1(v[k] / vt) if v[k] / vt < 200.0 else e - 1.0) + g * v[k]; gk = p['IS'] * e / vt + g
                bv = p.get('BV', 0.0)
                if bv > 0.0 and v[k] < 0.0:
                    ibv = p.get('IBV', 1e-3); vb = (p.get('NBV') or p['N']) * VT
                    er = math.exp(min(-(v[k] + bv) / vb, 200.0))
                    er0 = math.exp(max(-bv / vb, -200.0))
                    ik -= ibv * (er0 * math.expm1(-v[k] / vb) if -(v[k] + bv) / vb < 200.0 and -bv / vb > -200.0 else er - er0); gk += ibv * er / vb
                i[k], J[k, k] = ik, gk
                continue
            if dv['kind'] == 'J':
                vgs, vgd = v[k], v[k + 1]
                vt = p['N'] * VT
                egs = math.exp(min(vgs / vt, 200.0)); egd = math.exp(min(vgd / vt, 200.0))
                iggs = p['IS'] * (egs - 1.0) + g * vgs; ggs = p['IS'] * egs / vt + g
                iggd = p['IS'] * (egd - 1.0) + g * vgd; ggd = p['IS'] * egd / vt + g
                vds = vgs - vgd; vto, beta, lam = p['VTO'], p['BETA'], p['LAMBDA']
                if vds >= 0.0:
                    vgst = vgs - vto
                    if vgst <= 0.0: cd, dcd_gs, dcd_gd = 0.0, 0.0, 0.0
                    else:
                        lmod = 1.0 + lam * vds
                        if vgst <= vds:
                            cd = beta * vgst * vgst * lmod
                            dcd_gs = 2.0 * beta * vgst * lmod + beta * vgst * vgst * lam
                            dcd_gd = -beta * vgst * vgst * lam
                        else:
                            cd = beta * vds * (2.0 * vgst - vds) * lmod
                            dcd_gs = beta * (2.0 * vgst * lmod + vds * (2.0 * vgst - vds) * lam)
                            dcd_gd = -beta * ((2.0 * vgst - 2.0 * vds) * lmod + vds * (2.0 * vgst - vds) * lam)
                else:
                    vgdt = vgd - vto
                    if vgdt <= 0.0: cd, dcd_gs, dcd_gd = 0.0, 0.0, 0.0
                    else:
                        lmod = 1.0 - lam * vds; va = -vds
                        if vgdt <= va:
                            cd = -beta * vgdt * vgdt * lmod
                            dcd_gs = beta * vgdt * vgdt * lam
                            dcd_gd = -2.0 * beta * vgdt * lmod - beta * vgdt * vgdt * lam
                        else:
                            cd = -beta * va * (2.0 * vgdt - va) * lmod
                            dcd_gs = beta * ((2.0 * vgdt - 2.0 * va) * lmod + va * (2.0 * vgdt - va) * lam)
                            dcd_gd = -beta * (2.0 * vgdt * lmod + va * (2.0 * vgdt - va) * lam)
                i[k], i[k + 1] = cd - iggd, iggs + iggd
                J[k, k], J[k, k + 1] = dcd_gs, dcd_gd - ggd
                J[k + 1, k], J[k + 1, k + 1] = ggs, ggd
                continue
            if dv['kind'] == 'V':
                vpk, vgk = v[k], v[k + 1]
                mu_, ex_, kg1_, kp_, kvb_ = p['MU'], p['EX'], p['KG1'], p['KP'], p['KVB']
                if vpk <= 0.0:
                    i[k], J[k, k], J[k, k + 1] = g * vpk, g, 0.0
                else:
                    sv = math.sqrt(kvb_ + vpk * vpk)
                    a = kp_ * (1.0 / mu_ + vgk / sv)
                    if a > 50.0:
                        ea = math.exp(-a); l1p = a + math.log1p(ea); sig = 1.0 / (1.0 + ea)
                    elif a < -50.0:
                        ea = math.exp(a); l1p = ea; sig = ea / (1.0 + ea)
                    else:
                        ea = math.exp(a); l1p = math.log1p(ea); sig = ea / (1.0 + ea)
                    e1 = (vpk / kp_) * l1p
                    if e1 <= 1e-30:
                        i[k], J[k, k], J[k, k + 1] = g * vpk, g, 0.0
                    else:
                        de1_pk = l1p / kp_ - (vpk * vpk * vgk / (sv * sv * sv)) * sig
                        de1_gk = (vpk / sv) * sig
                        coef = (2.0 / kg1_) * (e1 ** ex_)
                        dcoef = (2.0 * ex_ / kg1_) * (e1 ** (ex_ - 1.0))
                        i[k] = coef + g * vpk
                        J[k, k] = dcoef * de1_pk + g
                        J[k, k + 1] = dcoef * de1_gk
                if p['ISG'] > 0.0:
                    vt = p['NG'] * VT; eg = math.exp(min(vgk / vt, 200.0))
                    i[k + 1] = p['ISG'] * (eg - 1.0) + g * vgk
                    J[k + 1, k + 1] = p['ISG'] * eg / vt + g
                else:
                    i[k + 1] = g * vgk; J[k + 1, k + 1] = g
                continue
            if dv['kind'] == 'OPTO':
                vctrl, vab = v[k], v[k + 1]
                vt = p['N_LED'] * VT; e = math.exp(min(vctrl / vt, 200.0))
                i[k] = p['IS_LED'] * (e - 1.0) + g * vctrl
                J[k, k] = p['IS_LED'] * e / vt + g
                xc = (max(p['U_CELL'], 0.0) / p['I_REF']) ** p['GAMMA']; gldr = 1.0 / p['R_DARK'] + xc / (p['R_ON'] + p.get('R_MIN', 0.0) * xc)
                i[k + 1] = gldr * vab; J[k + 1, k + 1] = gldr
                continue
            if dv['kind'] == 'VCA':
                ec_mv, r_in, i_max = p['EC_MV'], p['R_IN'], p['I_MAX']
                alpha = math.log(10.0) / (20.0 * ec_mv)
                arg = max(-10.0, min(10.0, alpha * v[k + 1])); gain = math.exp(arg)
                iin = v[k] / r_in; iraw = -iin * gain
                i[k] = iin; J[k, k] = 1.0 / r_in
                if i_max > 0.0:
                    th = math.tanh(iraw / i_max); sech2 = 1.0 - th * th
                    i[k + 1] = i_max * th
                    J[k + 1, k] = -(gain / r_in) * sech2
                    J[k + 1, k + 1] = (-iin * gain * alpha) * sech2 if -10.0 < alpha * v[k + 1] < 10.0 else 0.0
                else:
                    i[k + 1] = iraw; J[k + 1, k] = -gain / r_in
                    J[k + 1, k + 1] = (-iin * gain * alpha) if -10.0 < alpha * v[k + 1] < 10.0 else 0.0
                continue
            if dv['kind'] == 'OTA':
                vt_o, is_a, n_a = p['VT_OTA'], p['IS_ABC'], p['N_ABC']
                vt_a = n_a * VT; ea = math.exp(min(v[k + 1] / vt_a, 200.0))
                i_abc = is_a * (ea - 1.0) + g * v[k + 1]; g_abc = is_a * ea / vt_a + g
                arg = max(-50.0, min(50.0, v[k] / (2.0 * vt_o))); th = math.tanh(arg); sech2 = 1.0 - th * th
                i[k] = -i_abc * th; i[k + 1] = i_abc
                J[k, k] = -i_abc * sech2 / (2.0 * vt_o); J[k, k + 1] = -g_abc * th
                J[k + 1, k + 1] = g_abc
                continue
            if dv['kind'] == 'PENTODE':
                vpk, vg2k, vg1k = v[k], v[k + 1], v[k + 2]
                mu_, ex_, kg1_, kg2_, kp_, kvb_ = p['MU'], p['EX'], p['KG1'], p['KG2'], p['KP'], p['KVB']
                if vpk <= 0.0 or vg2k <= 1e-6:
                    i[k] = g * vpk; J[k, k] = g
                else:
                    a = kp_ * (1.0 / mu_ + vg1k / vg2k)
                    if a > 50.0: ea = math.exp(-a); l1p = a + math.log1p(ea); sig = 1.0 / (1.0 + ea)
                    elif a < -50.0: ea = math.exp(a); l1p = ea; sig = ea / (1.0 + ea)
                    else: ea = math.exp(a); l1p = math.log1p(ea); sig = ea / (1.0 + ea)
                    e1 = (vg2k / kp_) * l1p
                    if e1 <= 1e-30:
                        i[k] = g * vpk; J[k, k] = g
                    else:
                        at = math.atan(vpk / kvb_); dat = (kvb_ / (kvb_ * kvb_ + vpk * vpk))
                        base = (e1 ** ex_) / kg1_; dbase = (ex_ * (e1 ** (ex_ - 1.0))) / kg1_
                        de1_g2 = l1p / kp_ - (vg1k / vg2k) * sig
                        de1_g1 = sig
                        i[k] = base * at + g * vpk
                        J[k, k] = base * dat + g
                        J[k, k + 1] = dbase * de1_g2 * at
                        J[k, k + 2] = dbase * de1_g1 * at
                if vg2k <= 0.0 or (vg2k / mu_ + vg1k) <= 1e-30:
                    i[k + 1] = g * vg2k; J[k + 1, k + 1] = g
                else:
                    u2 = vg2k / mu_ + vg1k
                    i[k + 1] = (u2 ** ex_) / kg2_ + g * vg2k
                    du2 = ex_ * (u2 ** (ex_ - 1.0)) / kg2_
                    J[k + 1, k + 1] = du2 / mu_ + g; J[k + 1, k + 2] = du2
                if p['ISG'] > 0.0:
                    vt = p['NG'] * VT; eg = math.exp(min(vg1k / vt, 200.0))
                    i[k + 2] = p['ISG'] * (eg - 1.0) + g * vg1k; J[k + 2, k + 2] = p['ISG'] * eg / vt + g
                else:
                    i[k + 2] = g * vg1k; J[k + 2, k + 2] = g
                continue
            if dv['kind'] == 'OPAMP':                     # stage 1: current-limited gm stage into the pole (slew rate = VSL / tau)
                a0, vsl = p['A0'], p['VSL']
                th = math.tanh(max(-50.0, min(50.0, a0 * v[k] / vsl)))
                i[k] = -vsl * th
                J[k, k] = -a0 * (1.0 - th * th)
                continue
            if dv['kind'] == 'OPAMP_O':                   # stage 2: output swing limit after the pole, v_o = VMID + VHALF tanh((x - VMID) / VHALF)
                vmid, vhalf = p['VMID'], p['VHALF']
                th = math.tanh(max(-50.0, min(50.0, (v[k] - vmid) / vhalf)))
                i[k] = -(vmid + vhalf * th)
                J[k, k] = -(1.0 - th * th)
                continue
            vbe, vbc = v[k], v[k + 1]
            ef = math.exp(min(vbe / (p['NF'] * VT), 200)); er = math.exp(min(vbc / (p['NR'] * VT), 200))
            cbe = p['IS'] * (ef - 1) + g * vbe; gbe = p['IS'] * ef / (p['NF'] * VT) + g
            cbc = p['IS'] * (er - 1) + g * vbc; gbc = p['IS'] * er / (p['NR'] * VT) + g
            if p['ISE']:
                en = math.exp(min(vbe / (p['NE'] * VT), 200)); cben = p['ISE'] * (en - 1); gben = p['ISE'] * en / (p['NE'] * VT)
            else: cben = gben = 0.0
            if p['ISC']:
                en = math.exp(min(vbc / (p['NC'] * VT), 200)); cbcn = p['ISC'] * (en - 1); gbcn = p['ISC'] * en / (p['NC'] * VT)
            else: cbcn = gbcn = 0.0
            ova = 1 / p['VAF'] if p['VAF'] else 0.0; ovb = 1 / p['VAR'] if p['VAR'] else 0.0
            den = 1 - ova * vbc - ovb * vbe
            if abs(den) < 1e-12: den = 1e-12 if den >= 0 else -1e-12
            q1 = 1 / den; dq1be = q1 * q1 * ovb; dq1bc = q1 * q1 * ova
            oik = 1 / p['IKF'] if p['IKF'] else 0.0; oikr = 1 / p['IKR'] if p['IKR'] else 0.0
            q2 = oik * cbe + oikr * cbc
            arg = max(1 + 4 * q2, 1e-30); sq = arg ** p['NKF']
            qb = q1 * (1 + sq) / 2
            dsq = p['NKF'] * 4 * arg ** (p['NKF'] - 1) if 1 + 4 * q2 > 0 else 0.0
            dqbbe = dq1be * (1 + sq) / 2 + q1 * dsq * oik * gbe / 2
            dqbbc = dq1bc * (1 + sq) / 2 + q1 * dsq * oikr * gbc / 2
            it = (cbe - cbc) / qb
            ic = it - cbc / p['BR'] - cbcn
            ib = cbe / p['BF'] + cben + cbc / p['BR'] + cbcn
            dic_be = gbe / qb - it / qb * dqbbe
            dic_bc = -gbc / qb - it / qb * dqbbc - gbc / p['BR'] - gbcn
            dib_be = gbe / p['BF'] + gben
            dib_bc = gbc / p['BR'] + gbcn
            # polarity: v already multiplied by pol; currents returned in the device's own sign (pol applied by the incidence)
            i[k], i[k + 1] = ic, ib
            J[k, k], J[k, k + 1], J[k + 1, k], J[k + 1, k + 1] = dic_be, dic_bc, dib_be, dib_bc
        return i, J

    def limit(self, vnew, vold):
        out = vnew.copy()
        for dv in self.d:
            k, p = dv['k'], dv['p']
            if dv['kind'] == 'CORE': continue
            if dv['kind'] == 'D':
                vt = p['N'] * VT; is_ = max(p['IS'], 1e-30)
                vn = pnjlim(vnew[k], vold[k], vt, vt * math.log(vt / (math.sqrt(2) * is_)))
                bv = p.get('BV', 0.0)
                if bv > 0.0 and vn < -bv:
                    ibv = max(p.get('IBV', 1e-3), 1e-30); vb = (p.get('NBV') or p['N']) * VT
                    vn = -bv - pnjlim(-(vn + bv), -(vold[k] + bv), vb, vb * math.log(vb / (math.sqrt(2) * ibv)))
                out[k] = vn
            elif dv['kind'] == 'J':
                vt = p['N'] * VT; vc = vt * math.log(vt / (math.sqrt(2) * max(p['IS'], 1e-30)))
                out[k] = pnjlim(vnew[k], vold[k], vt, vc); out[k + 1] = pnjlim(vnew[k + 1], vold[k + 1], vt, vc)
            elif dv['kind'] == 'V':
                if p['ISG'] > 0.0:
                    vt = p['NG'] * VT; out[k + 1] = pnjlim(vnew[k + 1], vold[k + 1], vt, vt * math.log(vt / (math.sqrt(2) * p['ISG'])))
            elif dv['kind'] == 'OPTO':
                vt = p['N_LED'] * VT; out[k] = pnjlim(vnew[k], vold[k], vt, vt * math.log(vt / (math.sqrt(2) * max(p['IS_LED'], 1e-30))))
            elif dv['kind'] == 'VCA': continue
            elif dv['kind'] == 'OTA':
                vt = p['N_ABC'] * VT; out[k + 1] = pnjlim(vnew[k + 1], vold[k + 1], vt, vt * math.log(vt / (math.sqrt(2) * max(p['IS_ABC'], 1e-30))))
            elif dv['kind'] == 'PENTODE':
                if p['ISG'] > 0.0:
                    vt = p['NG'] * VT; out[k + 2] = pnjlim(vnew[k + 2], vold[k + 2], vt, vt * math.log(vt / (math.sqrt(2) * max(p['ISG'], 1e-30))))
            elif dv['kind'] == 'OPAMP':
                vc = p['VMID'] / p['A0']; vw = 2.0 * p['VHALF'] / p['A0']      # Newton guard: jump across the rail-clamp transition of stage 2 (VMID/VHALF are stage 2's)
                if (vold[k] - vc) * (vnew[k] - vc) < 0.0 and abs(vnew[k] - vold[k]) > 5.0 * vw:
                    out[k] = vc
            elif dv['kind'] == 'OPAMP_O': continue
            else:
                for j, n in ((k, p['NF']), (k + 1, p['NR'])):
                    vt = n * VT; out[j] = pnjlim(vnew[j], vold[j], vt, vt * math.log(vt / (math.sqrt(2) * max(p['IS'], 1e-30))))
        return out


class NLModel:
    """x = Ainv (b_u u + b_dc + U s_{n-1}) - Ainv Ni i(v),  v = Nv x,  s_n = 2K Q x_n - s_{n-1}."""

    def __init__(self, m, Nv, Ni, devs, fs):
        self.m, self.Nv, self.Ni, self.dev = m, Nv, Ni, Devices(devs)
        self.stats = dict(max_iter=0, fail=0, samples=0, iters=0)
        self.set_fs(fs)

    def set_fs(self, fs):
        m = self.m; self.fs = fs; K = 2 * fs if fs else 0.0; self.K = K
        Aw = m['G'] + K * m['Cd']; self.cond = eq_cond(Aw)
        try:
            dr = np.max(np.abs(Aw), axis=1); dr = np.where(dr > 0, 1.0 / dr, 1.0)
            As = Aw * dr[:, None]
            dc_ = np.max(np.abs(As), axis=0); dc_ = np.where(dc_ > 0, 1.0 / dc_, 1.0)
            B = np.column_stack([m['bu'], m['bdc'], m['U'], self.Ni])
            S = np.linalg.solve(As * dc_[None, :], B * dr[:, None]) * dc_[:, None]
        except np.linalg.LinAlgError:
            raise SystemExit('FAIL singular circuit: two sources drive one node or a part loop has no reference to ground')
        ns = m['U'].shape[1]
        self.Xu, self.Xdc, self.XU, self.XN = S[:, 0], S[:, 1], S[:, 2:2 + ns], S[:, 2 + ns:]
        self.Kmat = self.Nv @ self.XN
        self.P = [self.Nv @ X for X in (self.Xu, self.Xdc)] + [self.Nv @ self.XU]

    def newton(self, p, v0, maxit=100, tol=1e-10, damped=False):
        """damped: halve the step until max|r| does not grow (same rule as the C++ runtime's rescue pass; used by dc() only after a plain failure)."""
        v = v0.copy(); nv = len(v)
        if nv == 0: return v, 0, True
        for it in range(1, maxit + 1):
            i, Ji = self.dev.eval(v)
            r = p - self.Kmat @ i - v
            J = -self.Kmat @ Ji - np.eye(nv)
            try: dv = np.linalg.solve(J, -r)
            except np.linalg.LinAlgError: return v, it, False
            vn = self.dev.limit(v + dv, v)
            if damped:
                rmax = np.max(np.abs(r)); lam = 1.0
                while lam > 1e-4:
                    ib, _j = self.dev.eval(vn)
                    if np.max(np.abs(p - self.Kmat @ ib - vn)) < rmax: break
                    lam *= 0.5; vn = self.dev.limit(v + lam * dv, v)
            rt = max(RESID_FLOOR, 1e-14 * float(np.max(np.abs(self.Kmat) @ np.abs(i) + np.abs(p) + np.abs(v))))
            if np.max(np.abs(vn - v)) < max(tol, rt) and np.max(np.abs(r)) < rt: return vn, it, True
            v = vn
        if not damped and maxit < 1000: return self.newton(p, v0, maxit=maxit, tol=tol, damped=True)
        return v, maxit, False

    def dc(self, steps=20):
        """operating point: capacitors open, inductors short; rails ramped (source stepping)."""
        fs = self.fs; self.set_fs(0)
        v = np.zeros(self.Nv.shape[0]); ok = True
        for dv in self.dev.d:                             # a second dc()/run() must start from the same device state
            if dv['kind'] == 'CORE': dv['p']['L0'] = 0.0; dv['p']['L_HIST'] = 0.0
            if dv['kind'] == 'OPTO': dv['p']['U_CELL'] = 0.0
        for a in np.linspace(1 / steps, 1, steps):
            p = a * self.P[1]
            vprev = v
            v, it, ok = self.newton(p, v, maxit=200)
            if not ok: v, it, ok = self.newton(p, vprev, maxit=200, damped=True)   # rescue (op-amp stage 2 saturates: plain steps stall)
        i, _ = self.dev.eval(v)
        optos = [dv for dv in self.dev.d if dv['kind'] == 'OPTO']
        settled = not optos
        for _ in range(100):                              # re-solve until the cell state matches the LED current
            if settled: break
            dm = 0.0
            for dv in optos:
                ic = max(float(i[dv['k']]), 0.0); dm = max(dm, abs(ic - dv['p']['U_CELL'])); dv['p']['U_CELL'] = ic
            if dm < 1e-12: settled = True; break
            v, it, conv = self.newton(self.P[1], v, maxit=200); ok &= conv
            i, _ = self.dev.eval(v)
        ok &= settled
        x = self.Xdc - self.XN @ i
        for dv in self.dev.d:                             # DC magnetisation of the core (e.g. class-A current in a gapped output)
            if dv['kind'] == 'CORE': dv['p']['L0'] = dv['p']['LM'] * sum(r * x[q] for q, r in zip(dv['wpos'], dv['wratio']))
        self.set_fs(fs)
        self.x_dc, self.v_dc, self.dc_ok = x, v, ok
        return x, ok

    def run(self, u, probe=None):
        """time domain from the operating point; returns y (= d x) per sample (and probe . x when probe is given)."""
        m = self.m; K = self.K
        x0, ok = self.dc()
        s = K * (m['Q'] @ x0)
        v = self.v_dc.copy(); y = np.empty(len(u)); y2 = np.empty(len(u)); Q2 = 2 * K * m['Q']
        Pu, Pdc, PU = self.P; Xu, Xdc, XU, XN = self.Xu, self.Xdc, self.XU, self.XN; d = m['d']
        for n, un in enumerate(u):
            p = Pu * un + Pdc + PU @ s
            v, it, conv = self.newton(p, v)
            st = self.stats; st['samples'] += 1; st['iters'] += it; st['max_iter'] = max(st['max_iter'], it); st['fail'] += not conv
            i, _ = self.dev.eval(v)
            x = Xu * un + Xdc + XU @ s - XN @ i
            for dv in self.dev.d:
                if dv['kind'] == 'CORE' and dv['p'].get('HYST', 0.0) > 0.0:
                    lh = dv['p'].get('L_HIST', 0.0)
                    dv['p']['L_HIST'] = lh + (1.0 - math.exp(-1.0 / (self.fs * 0.002))) * (float(v[dv['k']]) - lh)
                if dv['kind'] == 'OPTO':
                    ic = max(float(i[dv['k']]), 0.0); uc = dv['p']['U_CELL']
                    tau = dv['p']['TAU_A'] if ic > uc else dv['p']['TAU_R']
                    dv['p']['U_CELL'] = uc + (1.0 - math.exp(-1.0 / (self.fs * max(tau, 1e-9)))) * (ic - uc)
            y[n] = d @ x
            if probe is not None: y2[n] = probe @ x
            s = Q2 @ x - s
        return (y, y2) if probe is not None else y
