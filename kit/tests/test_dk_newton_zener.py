#!/usr/bin/env python3
"""L32 test. Usage: test_dk_newton_zener.py <gmk.py>. TS500 saturation clamp (zener Z2V4 with NBV 8.6, knee soft) in `dk thd`: Newton must converge on every sample.
Old dk.py: the breakdown term ibv*(er-er0) (two ~5e-5 numbers) and IS*(e-1) near v=0 carry rounding noise that Kmat (up to 1e12 on a GMIN-only node) turns into a ~1e-9 residual
floor, and the absolute r < 1e-9 test can never hold -> 3547 of 7680 samples not converged, mean ~50 iterations (limit cycle at dv ~ 1e-10). Fix: expm1 in Devices.eval and a
residual tolerance that grows with the term size. FAIL (rc1) on the old dk.py, PASS (rc0) on the new. The numbers must also stay equal to ngspice (gain 0.05 dB, h3 0.5 dB)."""
import os, re, subprocess, sys, tempfile
G = os.path.abspath(sys.argv[1]); fails = []
def chk(n, ok):
    if not ok: fails.append(n)
t = tempfile.mkdtemp()
open(t + '/zc.net', 'w').write('# TS500 saturation clamp\n.section MAIN 1\nR9 R 10k 1=IN 2=CLAMP\nR10 R 10k 1=CLAMP 2=OUT\nR11 R 100k 1=OUT 2=0V\n'
    'D1 ZENER Z2V4 A=CLAMP K=ZK\nD2 ZENER Z2V4 A=D3K K=ZK\nD3 DIODE 1N914 A=0V K=D3K\nSW1b SWITCH DPDT C=0V HI=D3K LO=-\n')
open(t + '/zc.lib', 'w').write('* gmk: UNVERIFIED src=test range="Z2V4 card as in TS500 spice/models.lib"\n.MODEL Z2V4 D (IS=1e-14 N=1 RS=10 BV=2.2 IBV=20m NBV=8.6)\n'
    '* gmk: UNVERIFIED src=test range="1N914"\n.MODEL 1N914 D (IS=2.1922e-08 N=2.4012 RS=1.155 CJO=4p M=.4 TT=20n)\n')
open(t + '/map.tsv', 'w').write('V+\t-\trails\tsố đo hãng\t15\n')
def run(*a):
    r = subprocess.run([sys.executable, '-I', G, *a], capture_output=True, text=True, cwd=t); return r.returncode, r.stdout + r.stderr
base = ['zc.net', '--map', 'map.tsv', '--gnd', '0V,GND', '--set', 'SW1b=HI', '--in', 'IN', '--out', 'OUT', '--models', 'zc.lib', '--levels', '-6,0']
rc, dk = run('dk', 'thd', *base)
m = re.search(r'newton: (\d+) samples, mean ([\d.]+) it, max (\d+), not converged (\d+)', dk)
chk('dk thd runs and prints the newton line', rc == 0 and bool(m))
if m:
    chk('newton not converged = 0 (got %s of %s)' % (m.group(4), m.group(1)), int(m.group(4)) == 0)
    chk('mean iterations < 10 (got %s)' % m.group(2), float(m.group(2)) < 10)
rc, sp = run('spice', 'thd', *base, '--ppc', '512', '--per', '8', '--ana', '2')
def rows(o): return {float(l.split(',')[0]): [float(x) for x in l.split(',')[2:]] for l in o.splitlines() if re.match(r'^-?\d', l)}
a, b = rows(sp), rows(dk)
chk('dk and ngspice agree: gain 0.05 dB, h3 0.5 dB at -6 and 0 dBu', bool(a) and a.keys() == b.keys() and all(abs(a[k][0] - b[k][0]) < 0.05 and abs(a[k][2] - b[k][2]) < 0.5 for k in a))
print('FAIL: ' + '; '.join(fails) if fails else 'PASS'); sys.exit(1 if fails else 0)
