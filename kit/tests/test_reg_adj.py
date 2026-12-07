#!/usr/bin/env python3
"""L28 test (rebuilt 07/12 after the original was lost, #102). Usage: test_reg_adj.py <gmk.py>. REG_ADJ (LM317/LM1086) = ideal one-way pass: OUT = ADJ + 1.25 V, the ADJ pin draws no net
current. Hand values for R1 240 (OUT-ADJ), R2 720 (ADJ-0V): V(ADJ) = 1.25*R2/R1 = 3.750 V, V(OUT) = 1.25*(1+R2/R1) = 5.000 V, independent of the load (100 ohm and 10 ohm). dk op, spice op
and gmk ac (small signal ADJ -> OUT = 0 dB) must agree with those numbers within 1 mV / 0.01 dB. The old model (10 ohm pass + 1e4 ohm on ADJ) does not hold 1.25 V: FAIL; ideal pass: PASS."""
import os, re, subprocess, sys, tempfile
G = os.path.abspath(sys.argv[1]); fails = []
def chk(n, ok):
    if not ok: fails.append(n)
t = tempfile.mkdtemp()
def net(rl): return '# reg adj\n.section MAIN 1\nU1 REG_ADJ LM1086 IN=V+ OUT=OUT ADJ=ADJ\nR1 R 240 1=OUT 2=ADJ\nR2 R 720 1=ADJ 2=0V\nR3 R %s 1=OUT 2=0V\n' % rl
open(t + '/map.tsv', 'w').write('V+\t-\trails\tsố đo hãng\t9\n')
def run(*a):
    r = subprocess.run([sys.executable, '-I', G, *a], capture_output=True, text=True, cwd=t); return r.returncode, r.stdout + r.stderr
def volt(o, n):
    m = re.search(r'^v\(%s\) = (\S+)' % n, o, re.M); return float(m.group(1)) if m else float('nan')
for rl in ('100', '10'):
    open(t + '/ra.net', 'w').write(net(rl))
    for tool in ('dk', 'spice'):
        rc, o = run(tool, 'op', 'ra.net', '--map', 'map.tsv', '--gnd', '0V,GND', '--print', 'OUT,ADJ')
        chk('%s op load %s: rc 0' % (tool, rl), rc == 0)
        chk('%s op load %s: V(OUT) = %.4f (hand 5.000)' % (tool, rl, volt(o, 'out')), abs(volt(o, 'out') - 5.0) < 1e-3)
        chk('%s op load %s: V(ADJ) = %.4f (hand 3.750)' % (tool, rl, volt(o, 'adj')), abs(volt(o, 'adj') - 3.75) < 1e-3)
open(t + '/ra.net', 'w').write(net('100'))
rc, o = run('ac', 'ra.net', '--map', 'map.tsv', '--gnd', '0V,GND,V+', '--in', 'ADJ', '--out', 'OUT', '--f', '100:1000:2')
m = re.search(r'min ([+-][\d.]+) max ([+-][\d.]+) dB', o)
chk('gmk ac ADJ -> OUT = 0 dB (got %s)' % (str(m.groups() if m else o[-120:]),), rc == 0 and bool(m) and abs(float(m.group(1))) < 0.01 and abs(float(m.group(2))) < 0.01)
print('FAIL: ' + '; '.join(fails) if fails else 'PASS'); sys.exit(1 if fails else 0)
