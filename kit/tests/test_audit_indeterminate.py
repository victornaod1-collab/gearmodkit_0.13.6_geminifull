#!/usr/bin/env python3
"""L29 test (rebuilt 07/12 after the original was lost, #102). Usage: test_audit_indeterminate.py <gmk.py>. audit-diff 1A: a dk-vs-ngspice DC delta on an op-amp output is INDETERMINATE (not a model
error) only when that output has NO R/L path back to either input and |v+ - v-| < 1e-4 V in BOTH engines (precision rectifier at zero signal: the value is set by offset/rounding). Cases through
`openloop_balanced`: (A) output -> diode -> inverting node, balanced inputs -> text containing 'open loop'; (B) the same part with a 10k feedback resistor (closed loop) -> None (stays FAIL) even with balanced
inputs; (C) the open-loop output with |v+ - v-| = 5 mV -> None (stays FAIL). FAIL (rc1) on a gmk.py that calls every delta a FAIL (A) or every open-loop output INDETERMINATE (B/C); PASS on the current one."""
import importlib.util, os, sys, tempfile
G = os.path.abspath(sys.argv[1]); fails = []
def chk(n, ok):
    if not ok: fails.append(n)
sys.path.insert(0, os.path.dirname(G))
spec = importlib.util.spec_from_file_location('gmk_under_test', G); gm = importlib.util.module_from_spec(spec); sys.modules['gmk_under_test'] = gm; spec.loader.exec_module(gm)
t = tempfile.mkdtemp()
head = '.section MAIN 1\nU1 OPA2134 OPA2134 1=OUT 2=INV 3=0V 4=V- 5=0V 6=0V 7=NC 8=V+\nR1 R 10k 1=IN 2=INV\nD1 DIODE 1N914 A=OUT K=INV\n'
open(t + '/open.net', 'w').write('# open loop\n' + head)
open(t + '/closed.net', 'w').write('# closed loop\n' + head + 'R2 R 10k 1=OUT 2=INV\n')
gnd = {'0V', 'GND'}
def run(net, vinv):
    return gm.openloop_balanced(os.path.join(t, net), 'MAIN', {}, None, gnd, 'OUT', {'out': 0.0, 'inv': vinv}, {'out': -12.4, 'inv': vinv})
a = run('open.net', 9.5e-6)
chk('A open-loop balanced -> INDETERMINATE text (got %r)' % (a,), bool(a) and 'open loop' in a)
b = run('closed.net', 9.5e-6)
chk('B closed resistive loop -> None, stays FAIL (got %r)' % (b,), b is None)
c = run('open.net', 5e-3)
chk('C open-loop but unbalanced 5 mV -> None, stays FAIL (got %r)' % (c,), c is None)
print('FAIL: ' + '; '.join(fails) if fails else 'PASS'); sys.exit(1 if fails else 0)
