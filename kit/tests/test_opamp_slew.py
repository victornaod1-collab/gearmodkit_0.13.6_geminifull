#!/usr/bin/env python3
"""L33 test (rebuilt 07/12 after the original was lost, #102). Usage: test_opamp_slew.py <gmk.py>. DK op-amp = stage 1 (current-limited gm stage, slew SR) -> pole -> stage 2 (rail clamp
v_o = VMID + VHALF tanh). Unity follower OPA2134 on +-15 V rails, `dk thd` vs `spice thd` (same one-pole + tanh model in the deck): +10 dBu @ 1 kHz passes clean (|gain| < 0.01 dB, h3 < -100 dBc
in both), 22 dBu (near the rail) h3 within 1 dB, 26 dBu hard clip: output level within 0.5 dB and h3 within 1.5 dB of ngspice. FAIL if stage 1 over-limits (unity +10 dBu not clean) or the clamp is
missing / placed before the pole (clip level and h3 differ from ngspice); PASS on the current dk.py."""
import os, re, subprocess, sys, tempfile
G = os.path.abspath(sys.argv[1]); fails = []
def chk(n, ok):
    if not ok: fails.append(n)
t = tempfile.mkdtemp()
open(t + '/f.net', 'w').write('# follower\n.section MAIN 1\nU1 OPA2134 OPA2134 1=OUT 2=OUT 3=IN 4=V- 5=0V 6=0V 7=NC 8=V+\nR1 R 100k 1=OUT 2=0V\n')
open(t + '/map.tsv', 'w').write('V+\t-\trails\tsố đo hãng\t15\nV-\t-\trails\tsố đo hãng\t-15\n')
def run(*a):
    r = subprocess.run([sys.executable, '-I', G, *a], capture_output=True, text=True, cwd=t); return r.returncode, r.stdout + r.stderr
def rows(o): return {float(l.split(',')[0]): [float(x) for x in l.split(',')[1:]] for l in o.splitlines() if re.match(r'^-?\d', l)}   # [out_dbu, gain, h2..h7]
base = ['f.net', '--map', 'map.tsv', '--gnd', '0V,GND', '--in', 'IN', '--out', 'OUT', '--levels', '10,22,26']
rc1, dk = run('dk', 'thd', *base); rc2, sp = run('spice', 'thd', *base, '--ppc', '512', '--per', '8', '--ana', '2')
a, b = rows(dk), rows(sp)
chk('dk thd and spice thd run', rc1 == 0 and rc2 == 0 and set(a) == set(b) == {10.0, 22.0, 26.0})
if set(a) == set(b) == {10.0, 22.0, 26.0}:
    chk('+10 dBu: dk gain %.3f dB, h3 %.1f dBc (clean, |gain| < 0.01, h3 < -100)' % (a[10][1], a[10][3]), abs(a[10][1]) < 0.01 and a[10][3] < -100 and b[10][3] < -100)
    chk('22 dBu: h3 dk %.2f vs spice %.2f within 1 dB' % (a[22][3], b[22][3]), abs(a[22][3] - b[22][3]) < 1.0)
    chk('26 dBu hard clip: out dk %.2f vs spice %.2f within 0.5 dB' % (a[26][0], b[26][0]), abs(a[26][0] - b[26][0]) < 0.5)
    chk('26 dBu hard clip: h3 dk %.2f vs spice %.2f within 1.5 dB' % (a[26][3], b[26][3]), abs(a[26][3] - b[26][3]) < 1.5)
print('FAIL: ' + '; '.join(fails) if fails else 'PASS'); sys.exit(1 if fails else 0)
