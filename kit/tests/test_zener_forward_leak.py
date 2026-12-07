#!/usr/bin/env python3
"""L43 test. Usage: test_zener_forward_leak.py <gmk.py>. A zener card's breakdown term (BV/IBV/NBV) is a REVERSE-only current. Old dk.py (and the old deck's anti-parallel diode D_R) also
conducted IS_r*(1-exp(-v/vb)) for v > 0: Z2V4 (BV 2.2 IBV 20m NBV 8.6) leaked ~6e-7 A at +0.2 V (ngspice's own breakdown: ~2e-11 A), which made the Oracle's SAT clamp generate an H2 of
-56.9 dBc at -10 dBu that the machine does not have (docs/L43/L43_FINDINGS.md). Checks dk.py Devices.eval at +0.2 V < 1e-9 A and at -1 V ~ -9e-5 A (unchanged). The deck side (reverse-only source instead of an anti-parallel diode) is
covered by test_zener_knee.py (deck structure) and test_dk_newton_zener.py (dk vs ngspice thd agree): a leak in either one alone makes them FAIL. FAIL (rc1) on the old dk.py, PASS on the new."""
import importlib.util, math, os, re, subprocess, sys, tempfile
import numpy as np
G = os.path.abspath(sys.argv[1]); fails = []
def chk(n, ok):
    if not ok: fails.append(n)
spec = importlib.util.spec_from_file_location('gmk_dk_under_test', os.path.join(os.path.dirname(G), 'dk.py')); dk = importlib.util.module_from_spec(spec); sys.modules['gmk_dk_under_test'] = dk; spec.loader.exec_module(dk)
p = dict(dk.DIODE_DEF); p.update(IS=1e-14, N=1.0, RS=0.0, BV=2.2, IBV=20e-3, NBV=8.6)
def cur(v):
    i, J = dk.Devices([dict(k=0, kind='D', p=p)]).eval(np.array([v])); return float(i[0])
i_f, i_r = cur(0.2), cur(-1.0)
chk('dk.py: zener current at +0.2 V = %.3g A (< 1e-9; old 6e-7)' % i_f, abs(i_f) < 1e-9)
chk('dk.py: zener current at -1.0 V = %.3g A stays in [-1.2e-4, -7e-5]' % i_r, -1.2e-4 < i_r < -7e-5)
t = tempfile.mkdtemp()  # sanity: the deck builder still accepts a forward-biased zener
open(t + '/z.net', 'w').write('# zener forward leak\n.section MAIN 1\nV1 V 1 1=IN 2=0V\nR1 R 1k 1=IN 2=ZK\nD1 ZENER Z2V4 A=ZK K=0V\n')
open(t + '/z.lib', 'w').write('* gmk: UNVERIFIED src=test range="Z2V4 card as in TS500 spice/models.lib"\n.MODEL Z2V4 D (IS=1e-14 N=1 RS=10 BV=2.2 IBV=20m NBV=8.6)\n')
r = subprocess.run([sys.executable, '-I', G, 'spice', 'deck', 'z.net', '--map', '/dev/null', '--gnd', '0V,GND', '--in', 'IN', '--out', 'ZK', '--models', 'z.lib'], capture_output=True, text=True, cwd=t)
chk('spice deck builds for a forward-biased zener (rc 0)', r.returncode == 0)
print('FAIL: ' + '; '.join(fails) if fails else 'PASS'); sys.exit(1 if fails else 0)
