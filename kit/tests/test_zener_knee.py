#!/usr/bin/env python3
"""L31 test. Usage: test_zener_knee.py <gmk.py>. A diode card whose ngspice breakdown knee BV - NBV*Vt*ln(IBV/IS) is <= 0 (TS500 Z2V4: IS 1e-14, NBV 8.6 -> -4.10 V) makes
ngspice .tran stop with 'Timestep too small' (TS500 saturation clamp D1/D2/D3; node zk). The deck builder must emit the same I-V as a forward diode + an anti-parallel
diode (IS_r = IBV*exp(-BV/(NBV*Vt)), N = NBV). FAIL (rc1) on a gmk.py that emits the single card, PASS (rc0) with the split. dk thd on the same circuit is the independent
reference for the I-V (gain and h3 at -6 and 0 dBu)."""
import importlib.util, math, os, re, subprocess, sys, tempfile
G = os.path.abspath(sys.argv[1]); fails = []
def chk(n, ok):
    if not ok: fails.append(n)
t = tempfile.mkdtemp()
open(t + '/zc.net', 'w').write('# TS500 saturation clamp: D1 + D2 (Z2V4) back to back with D3 to ground\n.section MAIN 1\nR9 R 10k 1=IN 2=CLAMP\nR10 R 10k 1=CLAMP 2=OUT\nR11 R 100k 1=OUT 2=0V\n'
    'D1 ZENER Z2V4 A=CLAMP K=ZK\nD2 ZENER Z2V4 A=D3K K=ZK\nD3 DIODE 1N914 A=0V K=D3K\nSW1b SWITCH DPDT C=0V HI=D3K LO=-\n')
def lib(nbv): return ('* gmk: UNVERIFIED src=test range="Z2V4 card as in TS500 spice/models.lib"\n.MODEL Z2V4 D (IS=1e-14 N=1 RS=10 BV=2.2 IBV=20m NBV=%s)\n'
    '* gmk: UNVERIFIED src=test range="1N914"\n.MODEL 1N914 D (IS=2.1922e-08 N=2.4012 RS=1.155 CJO=4p M=.4 TT=20n)\n' % nbv)
open(t + '/z86.lib', 'w').write(lib('8.6')); open(t + '/z29.lib', 'w').write(lib('2.0'))
open(t + '/map.tsv', 'w').write('V+\t-\trails\tsố đo hãng\t15\n')
def run(*a):
    r = subprocess.run([sys.executable, '-I', G, *a], capture_output=True, text=True, cwd=t); return r.returncode, r.stdout + r.stderr
base = ['zc.net', '--map', 'map.tsv', '--gnd', '0V,GND', '--set', 'SW1b=HI', '--in', 'IN', '--out', 'OUT']
rc, deck = run('spice', 'deck', *base, '--models', 'z86.lib')
chk('knee <= 0 card: deck has the forward model D1_ZF + reverse-only source BD1_R and no single D1 ... Z2V4 line', '.model D1_ZF' in deck and re.search(r'^BD1_R ', deck, re.M) and not re.search(r'^DD1 \S+ \S+ Z2V4', deck, re.M))
m = re.search(r'^BD1_R \S+ \S+ I=\(([\d.e+-]+)\)\*\(exp\(min\(max\(V\(\S+,\S+\),0\),\S+\)/(\S+)\)-1\)', deck, re.M); isr = 20e-3 * math.exp(-2.2 / (8.6 * 0.025852))
chk('reverse source IS_r = IBV*exp(-BV/(NBV*Vt)) (+-2 %), vb = NBV*Vt, gated max(V,0)', bool(m) and abs(float(m.group(1)) / isr - 1) < 0.02 and abs(float(m.group(2)) / (8.6 * 0.025852) - 1) < 0.01)
knee_ = lambda bv, nbv: bv - nbv * 0.025852 * math.log(20e-3 / 1e-14)
chk('fixture sanity: z86 knee <= 0.1 V and z29 (NBV 2.0) knee > 0.1 V', knee_(2.2, 8.6) <= 0.1 < knee_(2.2, 2.0))
rc, deck2 = run('spice', 'deck', *base, '--models', 'z29.lib')
chk('knee > 0 card keeps the single diode line', bool(re.search(r'^DD1 \S+ \S+ Z2V4', deck2, re.M)) and 'B_R' not in deck2 and 'BD1_R' not in deck2)
rc, sp = run('spice', 'thd', *base, '--models', 'z86.lib', '--levels', '-6,0', '--ppc', '512', '--per', '8', '--ana', '2')
chk('spice thd on the clamp runs (no Timestep too small)', rc == 0 and 'Timestep too small' not in sp)
rc, dk = run('dk', 'thd', *base, '--models', 'z86.lib', '--levels', '-6,0', '--ppc', '512', '--per', '8', '--ana', '2')
def rows(o): return {float(l.split(',')[0]): [float(x) for x in l.split(',')[2:]] for l in o.splitlines() if re.match(r'^-?\d', l)}
a, b = rows(sp), rows(dk)
chk('spice and dk give the same clamp gain (0.05 dB) and h3 (0.5 dB) at -6 and 0 dBu', bool(a) and a.keys() == b.keys() and all(abs(a[k][0] - b[k][0]) < 0.05 and abs(a[k][2] - b[k][2]) < 0.5 for k in a))
print('FAIL: ' + '; '.join(fails) if fails else 'PASS'); sys.exit(1 if fails else 0)
